"""Callout zones and bomb sites.

Zones are regions around public callout points. The "A Site" style points are often far from where the spike is
really planted (13-19 m on Pearl and Sunset), so each one is moved to the centre of that site's plants. With a floor
plan a place belongs to the callout that is nearest on foot (`floor.walking_zones`), so a zone never reaches through a
wall; without one, to the nearest callout in a straight line. The floor where the spike is planted always belongs to
its site, even where another callout is nearer: checked against the official minimaps, nearest-on-foot alone gave up to
60% of a plant area to a neighbour such as "A Hut" on Lotus or "B Boba" on Sunset.
"""
import math

import numpy as np
from sklearn.cluster import KMeans

from .config import FLOOR_CM, THREE_SITE_MAPS
from .floor import floor_grid, site_mask, walking_zones


class MapZones:
    def __init__(self, name, callouts, plants):
        self.name = name
        self.names = [f"{c['superRegionName']} {c['regionName']}" for c in callouts]
        self.points = np.array([[c["location"]["x"], c["location"]["y"]] for c in callouts], dtype=float)
        self.plants = [tuple(p) for p in plants]
        self.sites = self._fit_sites(np.asarray(plants, dtype=float))
        for letter, centre in self.sites.items():
            self.points[self.names.index(f"{letter} Site")] = centre
        self.grid = self.cells = self.floor_matches = None

    def use_floor(self, matches_per_cell, matches):
        """Switch to zones measured on foot over the floor plan traced from where players stood."""
        self.grid = floor_grid(matches_per_cell, matches, self.points)
        # Only cells where the spike was planted: a wider area reached into doorways such as C Link on Haven.
        claimed = {self.names.index(f"{s} Site"): site_mask(self.grid, p, reach=0, close=2) for s, p in self.plants_by_site().items()}
        self.cells = walking_zones(self.grid, self.points, claimed)
        self.floor_matches = matches
        return self

    def plants_by_site(self):
        by_site = {}
        for x, y in self.plants:
            by_site.setdefault(self.site(x, y), []).append((x, y))
        return dict(sorted(by_site.items()))

    def _fit_sites(self, plants):
        letters = [n.split()[0] for n in self.names if n.endswith(" Site")]
        expected = 3 if self.name in THREE_SITE_MAPS else 2
        if len(letters) != expected:
            raise ValueError(f"{self.name}: expected {expected} site callouts, found {letters}")
        if len(plants) < expected:
            raise ValueError(f"{self.name}: not enough plants to locate the sites")
        centres = KMeans(n_clusters=expected, n_init=10, random_state=0).fit(plants).cluster_centers_
        sites = {}
        for letter in letters:
            point = self.points[self.names.index(f"{letter} Site")]
            sites[letter] = centres[int(np.argmin(np.hypot(*(centres - point).T)))]
        if len({tuple(c) for c in sites.values()}) != expected:
            raise ValueError(f"{self.name}: plant clusters do not match the site callouts one to one")
        return sites

    def zone_index(self, x, y):
        if self.cells is not None:
            i, j = math.floor(x / FLOOR_CM) - self.grid.origin[0], math.floor(y / FLOOR_CM) - self.grid.origin[1]
            if 0 <= i < self.cells.shape[0] and 0 <= j < self.cells.shape[1]:
                return int(self.cells[i, j])
        return int(np.argmin(np.hypot(self.points[:, 0] - x, self.points[:, 1] - y)))

    def zone(self, x, y):
        return self.names[self.zone_index(x, y)]

    def site(self, x, y):
        return min(self.sites, key=lambda s: np.hypot(*(self.sites[s] - (x, y))))


def plants_by_map(rounds):
    plants = {}
    for r in rounds:
        p = r["plant"]
        if p and p["x"] is not None:
            plants.setdefault(r["map"], []).append((p["x"], p["y"]))
    return plants


def build_zones(rounds, maps_json, floor=None, map_matches=None):
    """Zones per map; with `floor` (cells per map, as in the dataset) they are measured on foot."""
    plants = plants_by_map(rounds)
    callouts = {m["displayName"].lower(): m["callouts"] for m in maps_json["data"]
                if m.get("callouts") and m.get("xMultiplier")}
    missing = set(plants) - set(callouts)
    if missing:
        raise ValueError(f"no callouts for maps: {sorted(missing)}")
    zones = {m: MapZones(m, callouts[m], pts) for m, pts in sorted(plants.items())}
    if floor is not None:
        for m, z in zones.items():
            z.use_floor(floor[m], map_matches[m])
    return zones
