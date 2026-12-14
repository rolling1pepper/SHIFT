"""SHIFT check: do defensive placeable setups change between rounds in response to what happened?

Usage: python analysis/shift_setups.py derived/rounds derived/maps.json [exact|overlap]
"exact": same setup = identical set of callout zones; "overlap": at least one zone in common.
"""
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import pearsonr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, nearest, site_model  # noqa: E402

rounds, _ = load(sys.argv[1])
models = site_model(rounds)
maps = json.load(open(sys.argv[2], encoding="utf-8"))["data"]
CALL = {}
for m in maps:
    if m.get("callouts") and m.get("xMultiplier"):
        CALL[m["displayName"].lower()] = np.array([[c["location"]["x"], c["location"]["y"]] for c in m["callouts"]]), \
            [f"{c['superRegionName']} {c['regionName']}" for c in m["callouts"]]
PLACEABLE = {"trapwire", "spycam", "turret", "alarmbot", "nanoswarm", "trademark", "sonic-sensor",
             "razorvine", "shear", "cyber-cage", "poison-cloud"}
rng = np.random.default_rng(0)
MODE = sys.argv[3] if len(sys.argv) > 3 else "exact"


def zone(m, x, y):
    pts, names = CALL[m]
    return names[int(np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - y)))]


def site_of(m, x, y, maxd=3000):
    s, d = nearest(models, m, x, y)
    return s if d < maxd else None


team_of = defaultdict(dict)
for r in rounds:
    for c in r["casts"]:
        if c["team"]:
            team_of[r["series"]][c["pid"]] = c["team"]


def hit_site(r):
    p = r["plant"]
    if p and p["x"] is not None:
        return site_of(r["map"], p["x"], p["y"], 10**9)
    for T in ("40", "30"):
        snap = r["snaps"].get(T) or {}
        cnt = Counter()
        for pid, (x, y) in snap.items():
            if team_of[r["series"]].get(pid) == r["att"]:
                s = site_of(r["map"], x, y, 2500)
                if s is not None:
                    cnt[s] += 1
        if cnt and cnt.most_common(1)[0][1] >= 2:
            return cnt.most_common(1)[0][0]
    return None


# ---- build per (player, ability, game) sequences of defensive setups ----
seqs = defaultdict(list)  # key -> list of (round_no, setup_zones, setup_sites, won, hit, series, date)
for r in rounds:
    if r["map"] not in CALL or r["map"] not in models:
        continue
    per = defaultdict(set)
    persite = defaultdict(set)
    for c in r["casts"]:
        if c["team"] == r["def"] and c["ab"] in PLACEABLE and c["x"] is not None and (c["buy"] or c["t"] <= 5):
            per[(c["pid"], c["ab"])].add(zone(r["map"], c["x"], c["y"]))
            persite[(c["pid"], c["ab"])].add(site_of(r["map"], c["x"], c["y"]))
    if not per:
        continue
    won = r["winner"] == r["def"]
    hs = hit_site(r)
    rn = int(r["round"].split("-")[1])
    for k, z in per.items():
        seqs[(k[0], k[1], r["game"])].append((rn, frozenset(z), persite[k], won, hs, r["series"], r["date"], r["map"]))

trans = []  # one row per consecutive pair of defense rounds
for key, seq in seqs.items():
    seq.sort()
    for i in range(1, len(seq)):
        a, b = seq[i - 1], seq[i]
        if b[0] != a[0] + 1:
            continue  # not consecutive (side swap, missing data)
        hit_mine = a[4] is not None and a[4] in a[2]
        # consecutive hits on this setup's site before round b
        k, j = 0, i - 1
        while j >= 0 and seq[j][4] is not None and seq[j][4] in seq[j][2] and (j == i - 1 or seq[j + 1][0] == seq[j][0] + 1):
            k += 1
            j -= 1
        trans.append({"player": key[0], "ab": key[1], "game": key[2], "series": a[5], "date": a[6], "map": a[7],
                      "stay": (bool(a[1] & b[1]) if MODE == "overlap" else a[1] == b[1]), "won": a[3], "hit_mine": hit_mine, "hits_in_row": k,
                      "seq_key": key, "i": i})
T = trans
print(f"defensive placeable setups: {sum(len(s) for s in seqs.values())} player-ability-rounds; "
      f"consecutive-round transitions: {len(T)}")
pm = Counter((t["player"], t["map"]) for t in T)
v = np.array(list(pm.values()))
print(f"transitions per player-map: median {np.median(v):.0f}, p90 {np.percentile(v, 90):.0f}; "
      f"player-maps with >=40: {(v >= 40).sum()}, >=80: {(v >= 80).sum()}")


def rate(rows):
    return np.mean([t["stay"] for t in rows]) if rows else float("nan")


def stats(rows):
    return {
        "all": rate(rows),
        "won": rate([t for t in rows if t["won"]]),
        "lost": rate([t for t in rows if not t["won"]]),
        "hit_lost": rate([t for t in rows if t["hit_mine"] and not t["won"]]),
        "hit_won": rate([t for t in rows if t["hit_mine"] and t["won"]]),
        "not_hit": rate([t for t in rows if not t["hit_mine"]]),
        "hits2+": rate([t for t in rows if t["hits_in_row"] >= 2]),
        "hits0": rate([t for t in rows if t["hits_in_row"] == 0]),
    }


obs = stats(T)
# null: shuffle the order of setups inside each (player, ability, game) sequence, keep outcomes in place
null = defaultdict(list)
for _ in range(200):
    shuffled = []
    for key, seq in seqs.items():
        perm = [s[1] for s in seq]
        rng.shuffle(perm)
        idx = {s[0]: p for s, p in zip(seq, perm)}
        shuffled.append((key, seq, idx))
    rows = []
    look = {key: (seq, idx) for key, seq, idx in shuffled}
    for t in T:
        seq, idx = look[t["seq_key"]]
        a, b = seq[t["i"] - 1], seq[t["i"]]
        rows.append({**t, "stay": (bool(idx[a[0]] & idx[b[0]]) if MODE == "overlap" else idx[a[0]] == idx[b[0]])})
    for k, val in stats(rows).items():
        null[k].append(val)

print("\nShare of rounds where the setup stays EXACTLY the same as the previous round (same callout zones):")
print(f"  {'condition':42s} {'observed':>9s} {'if order were random':>22s}  n")
labels = {
    "all": "all consecutive defense rounds",
    "won": "after defenders WON the round",
    "lost": "after defenders LOST the round",
    "not_hit": "after attackers went elsewhere",
    "hit_won": "after attackers hit THIS site, defense won",
    "hit_lost": "after attackers hit THIS site, defense lost",
    "hits0": "no hit on this site last round",
    "hits2+": "after 2+ hits in a row on this site",
}
cnt = {
    "all": len(T), "won": sum(t["won"] for t in T), "lost": sum(not t["won"] for t in T),
    "not_hit": sum(not t["hit_mine"] for t in T), "hit_won": sum(t["hit_mine"] and t["won"] for t in T),
    "hit_lost": sum(t["hit_mine"] and not t["won"] for t in T), "hits0": sum(t["hits_in_row"] == 0 for t in T),
    "hits2+": sum(t["hits_in_row"] >= 2 for t in T),
}
for k in labels:
    lo, hi = np.percentile(null[k], [2.5, 97.5])
    print(f"  {labels[k]:42s} {obs[k]:9.0%} {np.mean(null[k]):10.0%} [{lo:.0%}-{hi:.0%}]  {cnt[k]}")
print(f"  'lose-shift' effect (stay after win - stay after loss): observed {obs['won']-obs['lost']:+.1%}, "
      f"random-order {np.mean(np.array(null['won'])-np.array(null['lost'])):+.1%}")
print(f"  'hit-and-lost shift' (stay if not hit - stay if hit&lost): observed {obs['not_hit']-obs['hit_lost']:+.1%}, "
      f"random-order {np.mean(np.array(null['not_hit'])-np.array(null['hit_lost'])):+.1%}")

# ---- return to the first setup of the half ----
ret, ret_null = [], []
for key, seq in seqs.items():
    seq = sorted(seq)
    first = seq[0][1]
    changed = False
    for s in seq[1:]:
        if s[1] != first:
            changed = True
        elif changed:
            ret.append(1)
            changed = False
    # random-order baseline for the same sequence
    for _ in range(20):
        sh = [s[1] for s in seq]
        rng.shuffle(sh)
        f0, ch = sh[0], False
        for z in sh[1:]:
            if z != f0:
                ch = True
            elif ch:
                ret_null.append(1)
                ch = False
print(f"\nReturns to the half's first setup after a change: {len(ret)} observed vs {len(ret_null)/20:.0f} with random order")

# ---- is a player's own 'lose-shift' a stable trait? ----
print("\nIs a player's own reaction stable across his matches? (split-half by alternating matches)")
for name, f in (("stays the same (overall)", lambda rows: rate(rows)),
                ("lose-shift effect", lambda rows: rate([t for t in rows if t["won"]]) - rate([t for t in rows if not t["won"]])),
                ("hit-and-lost shift", lambda rows: rate([t for t in rows if not t["hit_mine"]]) - rate([t for t in rows if t["hit_mine"] and not t["won"]]))):
    byp = defaultdict(lambda: defaultdict(list))
    for t in T:
        byp[(t["player"], t["ab"])][t["series"]].append(t)
    A, B = [], []
    for k, ss in byp.items():
        order = sorted(ss, key=lambda s: ss[s][0]["date"])
        h1 = [t for i, s in enumerate(order) if i % 2 == 0 for t in ss[s]]
        h2 = [t for i, s in enumerate(order) if i % 2 == 1 for t in ss[s]]
        if len(h1) >= 25 and len(h2) >= 25:
            a, b = f(h1), f(h2)
            if not (np.isnan(a) or np.isnan(b)):
                A.append(a); B.append(b)
    if len(A) >= 8:
        r, p = pearsonr(A, B)
        print(f"  {name:28s} player-abilities {len(A):4d}  split-half r = {r:+.2f} (p={p:.3f})")

# ---- out-of-sample: does knowing LAST round's setup predict NEXT round better than a frequency map? ----
print("\nPredicting next round's setup on later matches (trained on each player's earlier matches):")
byk = defaultdict(list)
for t in T:
    byk[(t["player"], t["ab"], t["map"])].append(t)
hits = Counter(); n = 0
for k, rows in byk.items():
    sers = sorted({t["series"] for t in rows}, key=lambda s: next(t["date"] for t in rows if t["series"] == s))
    if len(sers) < 3:
        continue
    cut = set(sers[: max(1, int(len(sers) * 0.6))])
    tr = [t for t in rows if t["series"] in cut]; te = [t for t in rows if t["series"] not in cut]
    if len(tr) < 15 or len(te) < 5:
        continue
    freq = Counter()
    for t in tr:
        seq = seqs[t["seq_key"]]
        freq[seq[t["i"]][1]] += 1
    top = freq.most_common(1)[0][0]
    stay_w = np.mean([t["stay"] for t in tr if t["won"]] or [0]); stay_l = np.mean([t["stay"] for t in tr if not t["won"]] or [0])
    ptop = freq[top] / sum(freq.values())
    for t in te:
        seq = seqs[t["seq_key"]]
        prev, nxt = seq[t["i"] - 1][1], seq[t["i"]][1]
        n += 1
        hits["frequency map (his usual setup)"] += nxt == top
        hits["repeat last round"] += nxt == prev
        s = stay_w if t["won"] else stay_l
        guess = prev if s > ptop else top
        hits["SHIFT-style: repeat or usual, by his habit after win/loss"] += nxt == guess
for k, v in hits.items():
    print(f"  {k:58s} {v/n:.0%}  (n={n})")
