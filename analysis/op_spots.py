"""Usual Operator spot, density version: a later position counts as 'his spot' if >=3 of his earlier
positions are within R. Compare with another sniper's earlier positions (same map/side, same count).

Usage: python analysis/op_spots.py derived/rounds
"""
import os
import sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load
rounds, _ = load(sys.argv[1])
team_of = defaultdict(dict)
for r in rounds:
    for k in r["kills"]:
        team_of[r["series"]][k["k"]] = k["kt"]; team_of[r["series"]][k["v"]] = k["vt"]
date_of = {r["series"]: r["date"] for r in rounds}
rng = np.random.default_rng(0)
def hit(pt, ref, R): return (np.hypot(*(ref - pt).T) < R).sum() >= 3
for W in ((15, 25), (30, 40)):
    by = defaultdict(list)
    for r in rounds:
        for p, s in r["snipers"].items():
            if "operator" not in s or p not in r["tracks"]: continue
            pts = [q for q in r["tracks"][p] if W[0] <= q[0] <= W[1]]
            if pts and team_of[r["series"]].get(p) == r["def"]:
                by[(p, r["map"])].append((r["series"], pts[0][1], pts[0][2]))
    groups = []
    for (p, m), rows in by.items():
        ser = sorted({s for s, _, _ in rows}, key=lambda s: date_of[s])
        if len(rows) < 20 or len(ser) < 4: continue
        cut = set(ser[: int(len(ser) * 0.6)])
        tr = np.array([[x, y] for s, x, y in rows if s in cut]); te = np.array([[x, y] for s, x, y in rows if s not in cut])
        if len(tr) >= 10 and len(te) >= 5: groups.append((p, m, tr, te))
    bym = defaultdict(list)
    for g in groups: bym[g[1]].append(g)
    for R in (800, 1200):
        own, oth = [], []
        for p, m, tr, te in groups:
            others = [g for g in bym[m] if g[0] != p and len(g[2]) >= len(tr)]
            if not others: continue
            o = others[rng.integers(len(others))][2]
            o = o[rng.choice(len(o), len(tr), replace=False)]
            own += [hit(pt, tr, R) for pt in te]; oth += [hit(pt, o, R) for pt in te]
        print(f"defense, {W[0]}-{W[1]} s, radius {R/100:.0f} m: groups {len(groups)}, later rounds {len(own)} | "
              f"at HIS usual spots {np.mean(own):.0%} vs at another sniper's {np.mean(oth):.0%}")
