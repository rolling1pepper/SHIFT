"""Callout zones and bomb sites.

Zones are nearest-point regions around public callout points. The "A Site" style points are often far from where the
spike is really planted (13-19 m on Pearl and Sunset), so each one is moved to the centre of that site's plants.
"""
import numpy as np
from sklearn.cluster import KMeans

from .config import THREE_SITE_MAPS


class MapZones:
    def __init__(self, name, callouts, plants):
        self.name = name
        self.names = [f"{c['superRegionName']} {c['regionName']}" for c in callouts]
        self.points = np.array([[c["location"]["x"], c["location"]["y"]] for c in callouts], dtype=float)
        self.sites = self._fit_sites(np.asarray(plants, dtype=float))
        for letter, centre in self.sites.items():
            self.points[self.names.index(f"{letter} Site")] = centre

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


def build_zones(rounds, maps_json):
    plants = plants_by_map(rounds)
    callouts = {m["displayName"].lower(): m["callouts"] for m in maps_json["data"]
                if m.get("callouts") and m.get("xMultiplier")}
    missing = set(plants) - set(callouts)
    if missing:
        raise ValueError(f"no callouts for maps: {sorted(missing)}")
    return {m: MapZones(m, callouts[m], pts) for m, pts in sorted(plants.items())}
