"""Operator profiler checks: sample sizes per sniper, position density after Op kills,
and whether 'habits' are stable traits (split-half reliability across matches).

Usage: python analysis/op_profile.py derived/rounds
(For "does his usual spot predict later rounds" use op_spots.py.)
"""
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import pearsonr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load  # noqa: E402

rounds, names = load(sys.argv[1])
FLASHES = {"curveball", "flashpoint", "blindside", "guiding-light", "paranoia", "leer", "nightfall",
           "flash-drive", "dizzy", "hot-hands"}  # hot-hands excluded below; kept list simple
FLASHES.discard("hot-hands")

# ---------- 1. sample sizes ----------
op_rounds = Counter(); op_kills = Counter(); op_deaths = Counter(); pname = {}
series_of = defaultdict(set)
for r in rounds:
    holders = {p for p, s in r["snipers"].items() if "operator" in s}
    for p in holders:
        op_rounds[p] += 1
        series_of[p].add(r["series"])
    for k in r["kills"]:
        if k["w"] == "operator":
            op_kills[k["k"]] += 1
        if k["v"] in holders:
            op_deaths[k["v"]] += 1
v = np.array(sorted(op_rounds.values()))
print("players who started >=1 round with an Operator:", len(v))
for th in (20, 50, 100, 200):
    print(f"  players with >= {th:3d} Op rounds: {(v >= th).sum()}")
k = np.array(sorted(op_kills.values()))
print(f"  Op kills per player: median {np.median(k):.0f}, p90 {np.percentile(k, 90):.0f}, max {k.max()}; "
      f"players with >=40 Op kills: {(k >= 40).sum()}, >=80: {(k >= 80).sum()}")
tot_r = len(rounds)
print(f"  share of rounds where >=1 Operator was bought (either team): "
      f"{sum(1 for r in rounds if any('operator' in s for s in r['snipers'].values()))/tot_r:.0%}")

# ---------- 2. position density right after Op kills ----------
gaps_after = []
events = []  # (player, series, stayed, dist)
for r in rounds:
    deaths = {k["v"]: k["t"] for k in r["kills"] if k["t"] is not None}
    for k in r["kills"]:
        if k["w"] != "operator" or k["t"] is None or k["k"] not in r["tracks"] or k["kx"] is None:
            continue
        p, tk = k["k"], k["t"]
        if p in deaths and deaths[p] < tk + 6:
            continue  # died soon after: can't observe what he did
        tr = [s for s in r["tracks"][p] if tk + 2 <= s[0] <= tk + 6]
        nxt = [s for s in r["tracks"][p] if s[0] > tk]
        if nxt:
            gaps_after.append(nxt[0][0] - tk)
        if not tr:
            continue
        t, x, y = min(tr, key=lambda s: abs(s[0] - (tk + 4)))
        d = math.hypot(x - k["kx"], y - k["ky"])
        events.append((p, r["series"], d < 300, d))
g = np.array(gaps_after)
print(f"\nAfter an Op kill, next position sample arrives: median {np.median(g):.2f}s, p90 {np.percentile(g, 90):.2f}s")
print(f"Op kills where the sniper survived 6 s and we have his position 2-6 s later: {len(events)}")
print(f"  stayed within 3 m: {np.mean([e[2] for e in events]):.0%}")


def split_half(rows, min_each=8, label=""):
    """rows: (player, series, value). Split each player's series alternately; correlate halves."""
    byp = defaultdict(lambda: defaultdict(list))
    for p, s, val in rows:
        byp[p][s].append(val)
    a, b, ns = [], [], []
    for p, ss in byp.items():
        order = sorted(ss)
        h1 = [v for i, s in enumerate(order) if i % 2 == 0 for v in ss[s]]
        h2 = [v for i, s in enumerate(order) if i % 2 == 1 for v in ss[s]]
        if len(h1) >= min_each and len(h2) >= min_each:
            a.append(np.mean(h1)); b.append(np.mean(h2)); ns.append(len(h1) + len(h2))
    if len(a) < 8:
        print(f"  {label}: only {len(a)} players with >= {min_each} events per half; can't test")
        return
    r, pval = pearsonr(a, b)
    sb = 2 * r / (1 + r) if r > -1 else float("nan")
    # shuffle null
    rng = np.random.default_rng(0)
    null = [pearsonr(a, rng.permutation(b))[0] for _ in range(500)]
    print(f"  {label}: players {len(a)} (median {int(np.median(ns))} events each), split-half r = {r:.2f} "
          f"(p={pval:.3f}, shuffled 95th pct {np.percentile(null, 95):.2f}); full-data reliability ~{sb:.2f}")


print("\nIs it a stable personal habit? (split-half reliability across a player's matches)")
split_half([(p, s, float(st)) for p, s, st, d in events], 8, "stays within 3 m after Op kill")
split_half([(p, s, float(st)) for p, s, st, d in events], 15, "same, >=15 per half")

# ---------- 3. death recipe ----------
death_rows_flash, death_rows_dist, base_flash = [], [], []
for r in rounds:
    holders = {p for p, s in r["snipers"].items() if "operator" in s}
    for k in r["kills"]:
        if k["t"] is None or k["vx"] is None or k["kx"] is None:
            continue
        pre = [c for c in r["casts"] if c["team"] == k["kt"] and not c["buy"] and c["ab"] in FLASHES
               and k["t"] - 3 <= c["t"] <= k["t"] and c["x"] is not None
               and math.hypot(c["x"] - k["vx"], c["y"] - k["vy"]) < 3000]
        flashed = float(bool(pre))
        dist = math.hypot(k["kx"] - k["vx"], k["ky"] - k["vy"]) / 100
        if k["v"] in holders:
            death_rows_flash.append((k["v"], r["series"], flashed))
            death_rows_dist.append((k["v"], r["series"], dist))
        else:
            base_flash.append(flashed)
print(f"\nOp-holder deaths: {len(death_rows_flash)}; preceded by an enemy flash cast within 3 s and 30 m: "
      f"{np.mean([x[2] for x in death_rows_flash]):.0%} (all other deaths: {np.mean(base_flash):.0%})")
split_half(death_rows_flash, 8, "death after enemy flash rate")
split_half(death_rows_dist, 8, "kill distance when he dies (m)")
