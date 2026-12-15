"""Floor plans drawn from our own data: the outline of every place where players stood, summed over matches.

No official map art is used. Walls, boxes and corridors appear because nobody can stand in them.
"""
import math

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from .config import FLOOR_CM

MIN_MATCHES = 3  # a cell counts as floor when players stood there in this many matches
FEW_MATCHES = 10  # below this the map is too sparse for MIN_MATCHES: take every cell and close wider gaps
MIN_AREA_M2 = 12  # smaller islands are noise
MIN_HOLE_M2 = 1.5
MAX_STRAY_CM = 3000  # islands further than this from every callout are recording errors
SITE_PLANTS = 0.98  # share of plants, nearest to the site centre, that outline the site
SITE_REACH = 2  # cells: the plant area reaches this far around the plants, never through a wall
MIN_SITE_M2 = 4
BORDER_TOLERANCE = 2.0  # cells: zone borders are straightened by up to this much (1 m)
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

    def outline(self, sigma, min_area_m2, min_hole_m2, tolerance=0.25, mask=None):
        m2 = (FLOOR_CM / 100) ** 2
        found = rings(ndimage.gaussian_filter((self.mask if mask is None else mask).astype(float), sigma))
        if not found:
            return []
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


def walking_zones(grid, points, claimed=None):
    """Zone of every grid cell: the callout nearest on foot over the floor, so that a zone never reaches through a wall.

    `claimed` maps a zone to a mask of cells that are its own whatever the distances, such as the floor where the spike
    is planted on a site: walking then starts from all of them. Cells off the floor take the zone of the nearest floor
    cell. Floor that no callout can reach is split in a straight line. With callouts at the very same point the first
    one wins, as with nearest-point zones.
    """
    mask = grid.mask
    cells = np.argwhere(mask)
    node = np.full(mask.shape, -1)
    node[tuple(cells.T)] = np.arange(len(cells))
    rows, cols, cost = [], [], []
    for di, dj in ((1, 0), (0, 1), (1, 1), (1, -1)):
        a = cells[(cells[:, 0] + di < mask.shape[0]) & (cells[:, 1] + dj >= 0) & (cells[:, 1] + dj < mask.shape[1])]
        b = a + (di, dj)
        ok = mask[tuple(b.T)]
        if di and dj:  # a diagonal step may not cut the corner of a wall
            ok &= mask[a[:, 0] + di, a[:, 1]] & mask[a[:, 0], a[:, 1] + dj]
        rows.append(node[tuple(a[ok].T)])
        cols.append(node[tuple(b[ok].T)])
        cost.append(np.full(ok.sum(), math.hypot(di, dj)))
    graph = coo_matrix((np.concatenate(cost), (np.concatenate(rows), np.concatenate(cols))),
                       shape=(len(cells), len(cells))).tocsr()
    where = (cells + grid.origin + 0.5) * FLOOR_CM
    owner = {}
    for zone, own in (claimed or {}).items():
        for n in node[own & mask]:
            owner.setdefault(int(n), zone)
    taken = np.zeros(len(cells), dtype=bool)
    taken[list(owner)] = True
    for zone, point in enumerate(points):
        away = np.hypot(*(where - point).T)
        if zone not in (claimed or {}):  # a callout inside another zone's claim starts from the nearest free floor
            away[taken] = np.inf
        if np.isfinite(away).any():
            owner.setdefault(int(np.argmin(away)), zone)
    _, _, source = dijkstra(graph, directed=False, indices=list(owner), min_only=True, return_predecessors=True)
    zone_of_node = np.array([owner.get(int(s), -1) for s in source])
    lost = zone_of_node < 0
    if lost.any():
        zone_of_node[lost] = np.argmin(np.hypot(where[lost, None, 0] - points[None, :, 0],
                                                where[lost, None, 1] - points[None, :, 1]), axis=1)
    zone = np.full(mask.shape, -1)
    zone[tuple(cells.T)] = zone_of_node
    nearest = ndimage.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return zone[tuple(nearest)]


def _douglas_peucker(pts, tolerance):
    """Douglas-Peucker on an open line; both ends stay. Written without recursion: borders can be long."""
    if len(pts) < 3:
        return list(pts)
    keep = {0, len(pts) - 1}
    todo = [(0, len(pts) - 1)]
    while todo:
        i, j = todo.pop()
        (x0, y0), (x1, y1) = pts[i], pts[j]
        length = math.hypot(x1 - x0, y1 - y0)
        best, k = 0.0, None
        for m in range(i + 1, j):
            x, y = pts[m]
            d = abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length if length else math.hypot(x - x0, y - y0)
            if d > best:
                best, k = d, m
        if k is not None and best > tolerance:
            keep.add(k)
            todo += [(i, k), (k, j)]
    return [pts[m] for m in sorted(keep)]


def zone_shapes(grid, zone, count, tolerance=BORDER_TOLERANCE):
    """Outline of every zone, in game centimetres, as rings for an even-odd fill.

    Every border between two zones is straightened once and shared, so that neighbouring shapes meet without gaps.
    """
    lab = np.pad(zone, 1, constant_values=-1)
    edges = []  # directed corner pairs with the zone on the left, and that zone
    di = np.nonzero(lab[:, 1:] != lab[:, :-1])  # cells (a, b-1) and (a, b) differ: segment (a, b) - (a + 1, b)
    for a, b in zip(di[0], di[1] + 1):
        if lab[a, b] >= 0:
            edges.append(((a, b), (a + 1, b), lab[a, b]))
        if lab[a, b - 1] >= 0:
            edges.append(((a + 1, b), (a, b), lab[a, b - 1]))
    dj = np.nonzero(lab[1:, :] != lab[:-1, :])  # cells (a-1, b) and (a, b) differ: segment (a, b) - (a, b + 1)
    for a, b in zip(dj[0] + 1, dj[1]):
        if lab[a - 1, b] >= 0:
            edges.append(((a, b), (a, b + 1), lab[a - 1, b]))
        if lab[a, b] >= 0:
            edges.append(((a, b + 1), (a, b), lab[a, b]))
    # Corners where three zones meet, or two meet across a diagonal, are kept exactly: chains run between them.
    quad = np.stack([lab[:-1, :-1], lab[:-1, 1:], lab[1:, :-1], lab[1:, 1:]])
    kinds = 1 + (quad[1] != quad[0]) + ((quad[2] != quad[0]) & (quad[2] != quad[1])) + \
        ((quad[3] != quad[0]) & (quad[3] != quad[1]) & (quad[3] != quad[2]))
    checker = (quad[0] == quad[3]) & (quad[1] == quad[2]) & (quad[0] != quad[1])
    junction = {(a + 1, b + 1) for a, b in zip(*np.nonzero((kinds >= 3) | checker))}
    links = {}
    for p, q, _ in edges:
        links.setdefault(p, set()).add(q)
        links.setdefault(q, set()).add(p)
    kept, seen = set(junction), set()

    def follow(start, step):
        chain = [start, step]
        seen.add(frozenset((start, step)))
        while chain[-1] not in junction and chain[-1] != start:
            nxt = next((n for n in links[chain[-1]] if frozenset((chain[-1], n)) not in seen), None)
            if nxt is None:
                break
            seen.add(frozenset((chain[-1], nxt)))
            chain.append(nxt)
        return chain

    for start in sorted(junction & links.keys()):
        for step in sorted(links[start]):
            if frozenset((start, step)) not in seen:
                kept.update(_douglas_peucker(follow(start, step), tolerance))
    for start in sorted(links):  # closed borders with no junction on them
        for step in sorted(links[start]):
            if frozenset((start, step)) not in seen:
                loop = follow(start, step)
                far = max(range(len(loop)), key=lambda k: math.dist(loop[0], loop[k]))
                kept.update(_douglas_peucker(loop[:far + 1], tolerance) + _douglas_peucker(loop[far:], tolerance))
    out = [[] for _ in range(count)]
    for z in range(count):
        nxt = {}
        for p, q, owner in edges:
            if owner == z:
                nxt.setdefault(p, []).append(q)
        while nxt:
            start = min(nxt)
            ring, at = [], start
            while True:
                ring.append(at)
                ahead = nxt[at].pop()
                if not nxt[at]:
                    del nxt[at]
                at = ahead
                if at == start:
                    break
            ring = [p for p in ring if p in kept]
            if len(ring) >= 3:
                out[z].append([[int((a - 1 + grid.origin[0]) * FLOOR_CM), int((b - 1 + grid.origin[1]) * FLOOR_CM)]
                               for a, b in ring])
    return out


def label_points(grid, points, zone):
    """For each zone a roomy spot of its floor near the callout, so that a name does not sit on a wall.

    None when nobody ever stood in the zone.
    """
    out = []
    for z, point in enumerate(points):
        own = grid.mask & (zone == z)
        if not own.any():
            out.append(None)
            continue
        i, j = np.indices(own.shape)
        away = np.hypot(i - point[0] / FLOOR_CM + grid.origin[0], j - point[1] / FLOOR_CM + grid.origin[1])
        room = np.where(own, ndimage.distance_transform_edt(own) - 0.25 * away, -np.inf)
        i, j = np.unravel_index(np.argmax(room), own.shape)
        out.append([round(v) for v in grid.centre(i, j)])
    return out


def site_mask(grid, plants, reach=SITE_REACH, close=3):
    """The floor around nearly all plants on one site, as grid cells: it follows the walls and leaves out boxes.

    `reach` cells around the plants are added; with 0 only the cells with a plant count, closed over small gaps.
    """
    plants = np.asarray(plants, dtype=float)
    away = np.hypot(*(plants - np.median(plants, axis=0)).T)
    near = plants[away <= np.quantile(away, SITE_PLANTS)]
    hit = np.zeros(grid.mask.shape, dtype=bool)
    idx = np.floor(near / FLOOR_CM).astype(int) - grid.origin
    inside = (idx >= 0).all(axis=1) & (idx < grid.mask.shape).all(axis=1)
    hit[tuple(idx[inside].T)] = True
    area = (ndimage.binary_dilation(hit, _disk(reach)) if reach else hit) & grid.mask
    return ndimage.binary_closing(area, _disk(close)) & grid.mask


def site_area(grid, plants):
    return grid.outline(1.2, MIN_SITE_M2, MIN_HOLE_M2, 0.9, mask=site_mask(grid, plants))


def floor_plan(zones):
    """Everything the app draws for one map. Coordinates are game centimetres."""
    grid = zones.grid
    by_site = zones.plants_by_site()
    return {"floor": grid.outline(0.9, MIN_AREA_M2, MIN_HOLE_M2), "labels": label_points(grid, zones.points, zones.cells),
            "zone_shapes": zone_shapes(grid, zones.cells, len(zones.points)),
            "site_areas": {s: site_area(grid, p) for s, p in sorted(by_site.items())}, "floor_matches": zones.floor_matches}
