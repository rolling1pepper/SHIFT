"""Which Operator-player stats are stable personal traits (split-half reliability across matches)?

Usage: python analysis/op_stability.py derived/rounds
"""
import os
import sys, math
from collections import defaultdict
import numpy as np
from scipy.stats import pearsonr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load
rounds, _ = load(sys.argv[1])
rows = defaultdict(list)  # metric -> (player, series, value)
for r in rounds:
    holders = {p for p, s in r["snipers"].items() if "operator" in s}
    present = set((r["snaps"].get("10") or {}).keys())
    for p in present:
        rows["Op buy rate (share of his rounds)"].append((p, r["series"], float(p in holders)))
    kills = sorted([k for k in r["kills"] if k["t"] is not None], key=lambda k: k["t"])
    first = kills[0] if kills else None
    for p in holders:
        pk = [k for k in kills if k["k"] == p and k["w"] == "operator"]
        died = next((k for k in kills if k["v"] == p), None)
        rows["Op kills per Op round"].append((p, r["series"], float(len(pk))))
        rows["Op lost: died with Op and 0 Op kills"].append((p, r["series"], float(bool(died) and not pk)))
        took_first = first is not None and p in (first["k"], first["v"])
        rows["takes the round's first duel"].append((p, r["series"], float(took_first)))
        if pk:
            rows["time of first Op kill (s)"].append((p, r["series"], pk[0]["t"]))
        tr = r["tracks"].get(p) or []
        a = [q for q in tr if 12 <= q[0] <= 18]; b = [q for q in tr if 32 <= q[0] <= 38]
        if a and b and not (died and died["t"] < 38):
            rows["moves between 15 s and 35 s (m)"].append((p, r["series"], math.hypot(a[0][1]-b[0][1], a[0][2]-b[0][2]) / 100))
def split_half(rs, min_each=10):
    byp = defaultdict(lambda: defaultdict(list))
    for p, s, v in rs: byp[p][s].append(v)
    A, B = [], []
    for p, ss in byp.items():
        o = sorted(ss)
        h1 = [v for i, s in enumerate(o) if i % 2 == 0 for v in ss[s]]
        h2 = [v for i, s in enumerate(o) if i % 2 == 1 for v in ss[s]]
        if len(h1) >= min_each and len(h2) >= min_each: A.append(np.mean(h1)); B.append(np.mean(h2))
    r, pv = pearsonr(A, B)
    return len(A), r, pv, 2 * r / (1 + r)
print(f"{'metric':42s} players  split-half r   p-value  reliability(all data)")
for m, rs in rows.items():
    n, r, pv, sb = split_half(rs)
    print(f"{m:42s} {n:6d}  {r:10.2f}  {pv:9.3g}  {sb:8.2f}")
