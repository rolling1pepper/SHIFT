"""Do community callout points (valorant-api.com) line up with GRID coordinates? Map plant spots to nearest callout.

Usage: python analysis/callouts_check.py derived/rounds derived/maps.json
"""
import json
import os
import sys
from collections import Counter, defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load
maps = json.load(open(sys.argv[2], encoding="utf-8"))["data"]
co = {}
for m in maps:
    if m.get("callouts") and m.get("xMultiplier"):
        co[m["displayName"].lower()] = [(c["superRegionName"], c["regionName"], c["location"]["x"], c["location"]["y"]) for c in m["callouts"]]
rounds, _ = load(sys.argv[1])
res = defaultdict(Counter); dists = defaultdict(list)
for r in rounds:
    p = r["plant"]
    if not p or p["x"] is None or r["map"] not in co: continue
    pts = co[r["map"]]
    d = [np.hypot(p["x"] - x, p["y"] - y) for _, _, x, y in pts]
    i = int(np.argmin(d)); sr, name, _, _ = pts[i]
    res[r["map"]][f"{sr} {name}"] += 1; dists[r["map"]].append(d[i] / 100)
for m in sorted(res):
    tot = sum(res[m].values()); site = sum(v for k, v in res[m].items() if "Site" in k)
    print(f"{m:9s} plants {tot:5d} | nearest callout is a '... Site' point: {site/tot:.0%} | median dist {np.median(dists[m]):.1f} m | top: {res[m].most_common(4)}")
