"""Floor plans drawn from our own data: the outline of every place where players stood, summed over matches.

No official map art is used. Walls, boxes and corridors appear because nobody can stand in them.
"""
import math

import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull

from .config import FLOOR_CM

MIN_MATCHES = 3  # a cell counts as floor when players stood there in this many matches
FEW_MATCHES = 10  # below this the map is too sparse for MIN_MATCHES: take every cell and close wider gaps
MIN_AREA_M2 = 12  # smaller islands are noise
MIN_HOLE_M2 = 1.5
MAX_STRAY_CM = 3000  # islands further than this from every callout are recording errors
SITE_PLANTS = 0.98  # share of plants, nearest to the site centre, that outline the site
PAD = 8


def _segments(field, level):
    """Marching squares: directed edges with the area above `level` on one side, as {start: end} on grid-edge keys."""
    above = field > level
    links = {}
    for i, j in zip(*np.nonzero(above[:-1, :-1] + 2 * above[1:, :-1] + 4 * above[1:, 1:] + 8 * above[:-1, 1:])):
        corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        inside = [bool(above[c]) for c in corners]
        if all(inside):
            continue
        out = [(corners[k], corners[(k + 1) % 4]) for k in range(4) if inside[k] and not inside[(k + 1) % 4]]
        into = [(corners[(k + 1) % 4], corners[k]) for k in range(4) if not inside[k] and inside[(k + 1) % 4]]
        if len(out) == 2 and inside[0]:  # saddle: keep the two corners apart
            into.reverse()
        for a, b in zip(out, into):
            links[a] = b
    return links


def rings(field, level=0.5):
    """Closed outlines of the area where `field` > `level`, in cell units. Holes come as separate rings."""
    links = _segments(field, level)

    def point(edge):
        (i0, j0), (i1, j1) = edge
        a, b = field[i0, j0], field[i1, j1]
        t = (level - a) / (b - a)
        return i0 + t * (i1 - i0), j0 + t * (j1 - j0)

    out = []
    while links:
        start, edge = links.popitem()
        ring = [start]
        while edge != start:
            ring.append(edge)
            edge = links.pop(edge)
        out.append([point(e) for e in ring])
    return out


def area(ring):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1])) / 2


def simplify(ring, tolerance):
    """Douglas-Peucker on a closed ring."""
    def walk(pts):
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        length = math.hypot(x1 - x0, y1 - y0)
        dist = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length if length else math.hypot(x - x0, y - y0)
                for x, y in pts]
        k = max(range(len(pts)), key=dist.__getitem__)
        return walk(pts[:k + 1])[:-1] + walk(pts[k:]) if dist[k] > tolerance else [pts[0], pts[-1]]

    half = max(range(len(ring)), key=lambda k: math.dist(ring[0], ring[k]))
    return walk(ring[:half + 1])[:-1] + walk(ring[half:] + ring[:1])[:-1]


class Grid:
    """Binary cells on a padded array, with conversion back to game coordinates."""

    def __init__(self, cells):
        cells = np.asarray(sorted(cells))
        self.origin = cells.min(axis=0) - PAD
        self.mask = np.zeros(cells.max(axis=0) - self.origin + PAD + 1, dtype=bool)
        self.mask[tuple((cells - self.origin).T)] = True

    def centre(self, i, j):
        return (float(i + self.origin[0]) + 0.5) * FLOOR_CM, (float(j + self.origin[1]) + 0.5) * FLOOR_CM

    def outline(self, sigma, min_area_m2, min_hole_m2, tolerance=0.25):
        m2 = (FLOOR_CM / 100) ** 2
        found = rings(ndimage.gaussian_filter(self.mask.astype(float), sigma))
        # The two kinds of ring run in opposite directions; the largest ring is always an outer one.
        outer = math.copysign(1, area(max(found, key=lambda r: abs(area(r)))))
        keep = [r for r in found if abs(area(r)) * m2 >= (min_area_m2 if area(r) * outer > 0 else min_hole_m2)]
        return [[[round(v) for v in self.centre(*p)] for p in simplify(r, tolerance)] for r in keep]


def _disk(radius):
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    return x * x + y * y <= radius * radius


def floor_grid(matches_per_cell, matches, callouts):
    sparse = matches < FEW_MATCHES
    grid = Grid([c for c, n in matches_per_cell.items() if n >= (1 if sparse else MIN_MATCHES)])
    grid.mask = ndimage.binary_closing(grid.mask, _disk(3 if sparse else 1))
    labels, _ = ndimage.label(grid.mask)
    sizes = np.bincount(labels.ravel())
    keep = sizes * (FLOOR_CM / 100) ** 2 >= MIN_AREA_M2
    for k in np.flatnonzero(keep[1:]) + 1:
        where = (np.argwhere(labels == k) + grid.origin + 0.5) * FLOOR_CM
        keep[k] = min(np.hypot(*(where - c).T).min() for c in callouts) <= MAX_STRAY_CM
    keep[0] = False
    grid.mask = keep[labels]
    return grid


def label_points(grid, points):
    """For each zone a roomy spot of its floor near the callout, so that a name does not sit on a wall.

    None when nobody ever stood in the zone.
    """
    cells = np.argwhere(grid.mask)
    where = (cells + grid.origin + 0.5) * FLOOR_CM
    nearest = np.argmin(np.hypot(where[:, None, 0] - points[None, :, 0], where[:, None, 1] - points[None, :, 1]), axis=1)
    out = []
    for zone, point in enumerate(points):
        own = np.zeros(grid.mask.shape, dtype=bool)
        own[tuple(cells[nearest == zone].T)] = True
        if not own.any():
            out.append(None)
            continue
        i, j = np.indices(own.shape)
        away = np.hypot(i - point[0] / FLOOR_CM + grid.origin[0], j - point[1] / FLOOR_CM + grid.origin[1])
        room = np.where(own, ndimage.distance_transform_edt(own) - 0.25 * away, -np.inf)
        i, j = np.unravel_index(np.argmax(room), own.shape)
        out.append([round(v) for v in grid.centre(i, j)])
    return out


def site_outline(plants):
    """Smallest convex shape around nearly all plants on one site."""
    plants = np.asarray(plants, dtype=float)
    away = np.hypot(*(plants - np.median(plants, axis=0)).T)
    near = plants[away <= np.quantile(away, SITE_PLANTS)]
    return [[round(v) for v in near[k]] for k in ConvexHull(near).vertices]


def floor_plan(zones, matches_per_cell, matches, plants):
    """Everything the app draws for one map. Coordinates are game centimetres."""
    grid = floor_grid(matches_per_cell, matches, zones.points)
    by_site = {}
    for x, y in plants:
        by_site.setdefault(zones.site(x, y), []).append((x, y))
    return {"floor": grid.outline(0.9, MIN_AREA_M2, MIN_HOLE_M2), "labels": label_points(grid, zones.points),
            "site_areas": {s: site_outline(p) for s, p in sorted(by_site.items())}, "floor_matches": matches}
