"""Robustness of the split-half reliabilities quoted in docs/FINDINGS.md.

1. One split (alternating matches) gives one r. Here matches are split at random many times: median r and 5-95% range.
2. The predictability index is measured per player-ability. Abilities and maps differ in how often setups repeat, which
   alone makes players correlate. "Adjusted" subtracts the average of OTHER players on the same ability and map.

Usage: python analysis/robustness.py derived/rounds derived/maps.json
"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load  # noqa: E402

PLACEABLE = {"trapwire", "spycam", "turret", "alarmbot", "nanoswarm", "trademark", "sonic-sensor",
             "razorvine", "shear", "cyber-cage", "poison-cloud"}
N_SPLITS = 300


def split_half(rows, min_each, rng):
    """rows: (unit, series, value) -> (units in the median split, median r, 5th pct, 95th pct)."""
    by = defaultdict(lambda: defaultdict(list))
    for unit, series, value in rows:
        by[unit][series].append(value)
    units = [[(len(v), sum(v)) for v in ss.values()] for ss in by.values()]
    units = [np.array(u, dtype=float) for u in units if len(u) >= 2 and sum(n for n, _ in u) >= 2 * min_each]
    rs, ns = [], []
    for _ in range(N_SPLITS):
        a, b = [], []
        for u in units:
            half = np.zeros(len(u), bool)
            half[rng.permutation(len(u))[: len(u) // 2]] = True
            (n1, s1), (n2, s2) = u[half].sum(axis=0), u[~half].sum(axis=0)
            if n1 >= min_each and n2 >= min_each:
                a.append(s1 / n1)
                b.append(s2 / n2)
        if len(a) >= 8:
            rs.append(np.corrcoef(a, b)[0, 1])
            ns.append(len(a))
    return int(np.median(ns)), np.median(rs), np.percentile(rs, 5), np.percentile(rs, 95)


def report(label, rows, min_each, rng):
    n, r, lo, hi = split_half(rows, min_each, rng)
    print(f"  {label:46s} units {n:4d}  median r = {r:+.2f}  [{lo:+.2f}, {hi:+.2f}]")


def setup_transitions(rounds, maps):
    """(player, ability, map, series, stayed) for each pair of consecutive defense rounds, exact callout zones."""
    callouts = {m["displayName"].lower(): np.array([[c["location"]["x"], c["location"]["y"]] for c in m["callouts"]])
                for m in maps if m.get("callouts") and m.get("xMultiplier")}
    seqs = defaultdict(dict)
    for r in rounds:
        pts = callouts.get(r["map"])
        if pts is None:
            continue
        per = defaultdict(set)
        for c in r["casts"]:
            if c["team"] == r["def"] and c["ab"] in PLACEABLE and c["x"] is not None and (c["buy"] or c["t"] <= 5):
                per[(c["pid"], c["ab"])].add(int(np.argmin(np.hypot(pts[:, 0] - c["x"], pts[:, 1] - c["y"]))))
        for (pid, ab), zones in per.items():
            seqs[(pid, ab, r["map"], r["series"], r["game"])][int(r["round"].split("-")[1])] = zones
    return [(pid, ab, m, series, float(zones == seq[n - 1]))
            for (pid, ab, m, series, _), seq in seqs.items() for n, zones in seq.items() if n - 1 in seq]


def adjust(trans):
    """Subtract the repeat rate of all other players on the same ability and map."""
    cell, own = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
    for pid, ab, m, _, v in trans:
        for store, key in ((cell, (ab, m)), (own, (pid, ab, m))):
            store[key][0] += 1
            store[key][1] += v
    out = []
    for pid, ab, m, series, v in trans:
        n = cell[(ab, m)][0] - own[(pid, ab, m)][0]
        if n >= 50:
            out.append((pid, ab, m, series, v - (cell[(ab, m)][1] - own[(pid, ab, m)][1]) / n))
    return out


def op_metrics(rounds):
    rows = defaultdict(list)
    for r in rounds:
        kills = sorted((k for k in r["kills"] if k["t"] is not None), key=lambda k: k["t"])
        holders = {p for p, s in r["snipers"].items() if "operator" in s}
        for p in (r["snaps"].get("10") or {}):
            rows["Op buy rate"].append((p, r["series"], float(p in holders)))
        for p in holders:
            op_kills = [k for k in kills if k["k"] == p and k["w"] == "operator"]
            death = next((k["t"] for k in kills if k["v"] == p), math.inf)
            rows["Op kills per Op round"].append((p, r["series"], float(len(op_kills))))
            if op_kills:
                rows["time of first Op kill"].append((p, r["series"], op_kills[0]["t"]))
            track = r["tracks"].get(p) or []
            a = next((q for q in track if 12 <= q[0] <= 18), None)
            b = next((q for q in track if 32 <= q[0] <= 38), None)
            if a and b and death >= 38:
                rows["movement 15 s -> 35 s"].append((p, r["series"], math.hypot(a[1] - b[1], a[2] - b[2]) / 100))
    return rows


def main():
    rng = np.random.default_rng(0)
    rounds, _ = load(sys.argv[1])
    with open(sys.argv[2], encoding="utf-8") as f:
        maps = json.load(f)["data"]
    trans = setup_transitions(rounds, maps)
    print(f"setup transitions: {len(trans)}; random splits by match: {N_SPLITS}")

    by_ability = defaultdict(list)
    for t in trans:
        by_ability[t[1]].append(t[4])
    print("\nShare of rounds repeating the exact setup, by ability (all players):")
    for ab, v in sorted(by_ability.items(), key=lambda kv: -np.mean(kv[1])):
        print(f"  {ab:14s} {np.mean(v):.0%}  n={len(v)}")

    print("\nPredictability index, >= 25 transitions per half:")
    adj = adjust(trans)
    report("raw, per player-ability", [((p, ab), s, v) for p, ab, _, s, v in trans], 25, rng)
    report("adjusted for ability + map, per player-ability", [((p, ab), s, v) for p, ab, _, s, v in adj], 25, rng)
    report("adjusted for ability + map, per player", [(p, s, v) for p, _, _, s, v in adj], 25, rng)
    for ab in sorted(by_ability):
        rows = [(p, s, v) for p, a, _, s, v in adj if a == ab]
        totals = defaultdict(int)
        for p, _, _ in rows:
            totals[p] += 1
        if sum(n >= 60 for n in totals.values()) >= 20:
            report(f"adjusted, {ab} only", rows, 25, rng)

    print("\nOperator metrics, >= 10 events per half:")
    for name, rows in op_metrics(rounds).items():
        report(name, rows, 10, rng)


if __name__ == "__main__":
    main()
