"""Does having an Operator change how the whole team plays? Full-buy rounds with vs without an Op.

Usage: python analysis/team_op.py derived/rounds derived/buys.json [min_rounds_per_group=10]
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import pearsonr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, nearest, site_model  # noqa: E402

rounds, names = load(sys.argv[1])
buys = {(b["series"], b["game"], b["round"]): b for b in json.load(open(sys.argv[2], encoding="utf-8"))}
models = site_model(rounds)
RIFLE = {"vandal", "phantom", "operator", "guardian", "bulldog", "odin", "ares", "outlaw"}
NEAR = 2500  # 25 m from a site centre counts as "on site"
rng = np.random.default_rng(0)
MIN_N = int(sys.argv[3]) if len(sys.argv) > 3 else 10


def buy_class(team):
    prim = [w for w in team["players"].values()]
    if len(prim) < 5 or not all(w in RIFLE for w in prim):
        return None, None
    if "operator" in prim:
        op = next(p for p, w in team["players"].items() if w == "operator")
        return "op", op
    if any(w in ("outlaw",) for w in prim):
        return None, None
    return "rifle", None


def alive_at(r, t):
    dead = {k["v"] for k in r["kills"] if k["t"] is not None and k["t"] <= t}
    return dead


rows = []  # one per (round, team) with metrics
for r in rounds:
    b = buys.get((r["series"], r["game"], r["round"]))
    if not b or r["map"] not in models:
        continue
    nsites = len(models[r["map"]]["c"])
    kills = sorted([k for k in r["kills"] if k["t"] is not None], key=lambda k: k["t"])
    for side, tid in (("def", r["def"]), ("att", r["att"])):
        tm = b["teams"].get(tid)
        if not tm:
            continue
        cls, op_pid = buy_class(tm)
        if cls is None:
            continue
        mem = set(tm["players"])
        m = {"series": r["series"], "date": r["date"], "map": r["map"], "team": tid, "side": side, "cls": cls,
             "op": op_pid, "members": sorted(mem)}
        for T in ("20", "30"):
            snap = r["snaps"].get(T) or {}
            dead = alive_at(r, int(T))
            pts = {p: snap[p] for p in mem if p in snap and p not in dead}
            if len(pts) < 4:
                continue
            cnt = Counter()
            zone = {}
            for p, (x, y) in pts.items():
                s, d = nearest(models, r["map"], x, y)
                z = f"S{s}" if d < NEAR else "away"
                cnt[z] += 1
                zone[p] = z
            X = np.array(list(pts.values()), dtype=float)
            m[f"spread{T}"] = float(np.mean(np.hypot(*(X - X.mean(axis=0)).T)) / 100)
            m[f"away{T}"] = cnt["away"] / len(pts)
            m[f"maxsite{T}"] = max([cnt[f"S{s}"] for s in range(nsites)] or [0])
            m[f"zone{T}"] = zone
            m[f"formation{T}"] = tuple(sorted(cnt[f"S{s}"] for s in range(nsites))) + (cnt["away"],)
        if "spread20" not in m:
            continue
        own_k = [k for k in kills if k["kt"] == tid]
        m["first_contact"] = kills[0]["t"] if kills else None
        m["won_opening"] = float(kills[0]["kt"] == tid) if kills else None
        if side == "att":
            p = r["plant"]
            m["planted"] = float(bool(p))
            m["plant_t"] = p["t"] if p else None
            m["site"] = nearest(models, r["map"], p["x"], p["y"])[0] if p and p["x"] is not None else None
        m["won"] = float(r["winner"] == tid)
        rows.append(m)

print(f"team-rounds with a full buy: {len(rows)}; with Op {sum(x['cls']=='op' for x in rows)}, "
      f"rifles only {sum(x['cls']=='rifle' for x in rows)}")

groups = defaultdict(list)
for x in rows:
    groups[(x["team"], x["map"], x["side"])].append(x)

# ---------- sample sizes ----------
ok = {k: v for k, v in groups.items()
      if sum(x["cls"] == "op" for x in v) >= MIN_N and sum(x["cls"] == "rifle" for x in v) >= MIN_N}
print(f"team-map-side groups: {len(groups)}; with >={MIN_N} Op AND >={MIN_N} rifle full buys: {len(ok)} "
      f"(def {sum(k[2]=='def' for k in ok)}, att {sum(k[2]=='att' for k in ok)})")
nop = np.array([sum(x["cls"] == "op" for x in v) for v in ok.values()])
print(f"  in those groups, Op rounds per group: median {np.median(nop):.0f}, p90 {np.percentile(nop, 90):.0f}")

METRICS = {
    "def": ["spread20", "away20", "maxsite30", "first_contact", "won_opening", "won"],
    "att": ["spread20", "away20", "maxsite30", "first_contact", "won_opening", "planted", "plant_t", "won"],
}


def diff(v, key):
    a = [x[key] for x in v if x["cls"] == "op" and x.get(key) is not None]
    b = [x[key] for x in v if x["cls"] == "rifle" and x.get(key) is not None]
    if len(a) < 5 or len(b) < 5:
        return None
    return np.mean(a) - np.mean(b), np.mean(b)


# ---------- A. league-wide effect, matched within team-map-side ----------
print("\nA. Typical effect of having an Op (Op minus rifle full buys, averaged within team-map-side groups)")
for side in ("def", "att"):
    for key in METRICS[side]:
        ds = [(diff(v, key), len(v)) for k, v in ok.items() if k[2] == side]
        ds = [(d[0], d[1], n) for d, n in ds if d is not None]
        if not ds:
            continue
        d = np.array([x[0] for x in ds]); base = np.mean([x[1] for x in ds])
        boot = [np.mean(rng.choice(d, len(d))) for _ in range(2000)]
        print(f"  {side} {key:14s} rifle avg {base:7.2f}  Op effect {d.mean():+7.2f}  "
              f"95% CI [{np.percentile(boot, 2.5):+.2f}, {np.percentile(boot, 97.5):+.2f}]  groups {len(d)}")

# ---------- B. is a team's own Op effect real and does it repeat on later matches? ----------
print("\nB. Team-specific Op effect: significant within a team? repeats in later matches?")


def perm_p(v, key, n=500):
    xs = [(x["cls"] == "op", x[key]) for x in v if x.get(key) is not None]
    lab = np.array([a for a, _ in xs]); val = np.array([b for _, b in xs], dtype=float)
    if lab.sum() < 5 or (~lab).sum() < 5:
        return None
    obs = abs(val[lab].mean() - val[~lab].mean())
    null = [abs(val[p].mean() - val[~p].mean()) for p in (rng.permutation(lab) for _ in range(n))]
    return (np.sum(np.array(null) >= obs) + 1) / (n + 1)


for side in ("def", "att"):
    for key in METRICS[side]:
        ps = [perm_p(v, key) for k, v in ok.items() if k[2] == side]
        ps = [p for p in ps if p is not None]
        # replication: split each group's series chronologically into halves
        e1, e2 = [], []
        typical = np.mean([d[0] for k, v in ok.items() if k[2] == side for d in [diff(v, key)] if d])
        for k, v in ok.items():
            if k[2] != side:
                continue
            ser = sorted({x["series"] for x in v}, key=lambda s: next(x["date"] for x in v if x["series"] == s))
            h = set(ser[: len(ser) // 2])
            d1 = diff([x for x in v if x["series"] in h], key); d2 = diff([x for x in v if x["series"] not in h], key)
            if d1 and d2:
                e1.append(d1[0] - typical); e2.append(d2[0] - typical)
        rep = pearsonr(e1, e2) if len(e1) >= 8 else (float("nan"), float("nan"))
        print(f"  {side} {key:14s} groups significant at 5%: {np.mean(np.array(ps) < 0.05):.0%} of {len(ps)} "
              f"(5% expected by chance) | early-vs-late team effect r = {rep[0]:+.2f} (p={rep[1]:.2f}, n={len(e1)})")

# ---------- C. formation shift (how many on each site / away) ----------
print("\nC. Defensive formation at 30 s: does it shift with an Op, beyond chance? does the shift repeat?")


def tvd(a, b):
    ca, cb = Counter(a), Counter(b)
    keys = set(ca) | set(cb)
    return 0.5 * sum(abs(ca[k] / len(a) - cb[k] / len(b)) for k in keys)


sig, tot, rep_hits, rep_n = 0, 0, 0, 0
for k, v in ok.items():
    if k[2] != "def":
        continue
    xs = [(x["cls"] == "op", x["formation30"]) for x in v if "formation30" in x]
    lab = np.array([a for a, _ in xs]); f = [b for _, b in xs]
    if lab.sum() < 8 or (~lab).sum() < 8:
        continue
    tot += 1
    obs = tvd([f[i] for i in np.where(lab)[0]], [f[i] for i in np.where(~lab)[0]])
    null = []
    for _ in range(300):
        p = rng.permutation(lab)
        null.append(tvd([f[i] for i in np.where(p)[0]], [f[i] for i in np.where(~p)[0]]))
    sig += obs > np.percentile(null, 95)
    # replication: the formation most over-represented in early Op rounds — still over-represented later?
    ser = sorted({x["series"] for x in v}, key=lambda s: next(x["date"] for x in v if x["series"] == s))
    h = set(ser[: len(ser) // 2])
    early = [x for x in v if x["series"] in h and "formation30" in x]; late = [x for x in v if x["series"] not in h and "formation30" in x]
    eo = Counter(x["formation30"] for x in early if x["cls"] == "op"); er = Counter(x["formation30"] for x in early if x["cls"] == "rifle")
    lo = Counter(x["formation30"] for x in late if x["cls"] == "op"); lr = Counter(x["formation30"] for x in late if x["cls"] == "rifle")
    if sum(eo.values()) >= 4 and sum(er.values()) >= 4 and sum(lo.values()) >= 4 and sum(lr.values()) >= 4:
        best = max(set(eo) | set(er), key=lambda z: eo[z] / sum(eo.values()) - er[z] / sum(er.values()))
        rep_n += 1
        rep_hits += (lo[best] / sum(lo.values())) > (lr[best] / sum(lr.values()))
print(f"  defensive groups tested: {tot}; formation differs beyond chance (95% perm.): {sig} ({sig/max(tot,1):.0%}, 5% expected by chance)")
print(f"  'formation most boosted by the Op' in early matches is still boosted in later matches: {rep_hits}/{rep_n} "
      f"({rep_hits/max(rep_n,1):.0%}; 50% = coin flip)")

# ---------- D. role reallocation: does each player's zone change when the team has an Op? ----------
print("\nD. Role reallocation on defense: does a player's zone at 30 s change in the team's Op rounds?")
pz = defaultdict(lambda: {"op": [], "rifle": [], "ser": []})
for x in rows:
    if x["side"] != "def" or "zone30" not in x:
        continue
    for p, z in x["zone30"].items():
        role = "self_op" if p == x["op"] else x["cls"]
        key = (p, x["map"])
        pz[key]["op" if x["cls"] == "op" else "rifle"].append((x["series"], x["date"], z, role))
sig, tot, rep_hits, rep_n = 0, 0, 0, 0
self_sig, self_tot = 0, 0
for key, d in pz.items():
    for who in ("self_op", "teammate"):
        a = [z for _, _, z, role in d["op"] if (role == "self_op") == (who == "self_op")]
        b = [z for _, _, z, role in d["rifle"]]
        if len(a) < 8 or len(b) < 8:
            continue
        obs = tvd(a, b)
        allz = a + b; lab = np.array([1] * len(a) + [0] * len(b), bool)
        null = []
        for _ in range(200):
            p = rng.permutation(lab)
            null.append(tvd([allz[i] for i in np.where(p)[0]], [allz[i] for i in np.where(~p)[0]]))
        s = obs > np.percentile(null, 95)
        if who == "self_op":
            self_tot += 1; self_sig += s
        else:
            tot += 1; sig += s
        # replication for teammates and Op player alike
        rows_a = [r for r in d["op"] if (r[3] == "self_op") == (who == "self_op")]
        ser = sorted({r[0] for r in rows_a + d["rifle"]}, key=lambda s: min(r[1] for r in rows_a + d["rifle"] if r[0] == s))
        h = set(ser[: len(ser) // 2])
        ea = Counter(r[2] for r in rows_a if r[0] in h); eb = Counter(r[2] for r in d["rifle"] if r[0] in h)
        la = Counter(r[2] for r in rows_a if r[0] not in h); lb = Counter(r[2] for r in d["rifle"] if r[0] not in h)
        if min(sum(ea.values()), sum(eb.values()), sum(la.values()), sum(lb.values())) >= 4:
            z = max(set(ea) | set(eb), key=lambda z: ea[z] / sum(ea.values()) - eb[z] / sum(eb.values()))
            rep_n += 1
            rep_hits += la[z] / sum(la.values()) > lb[z] / sum(lb.values())
print(f"  the Op player himself (Op rounds vs his rifle rounds): zone shifts beyond chance for {self_sig}/{self_tot} "
      f"player-maps ({self_sig/max(self_tot,1):.0%})")
print(f"  his teammates (team Op rounds vs rifle rounds): {sig}/{tot} player-maps ({sig/max(tot,1):.0%}); 5% expected by chance")
print(f"  'zone gained in Op rounds' (early matches) still gained in later matches: {rep_hits}/{rep_n} "
      f"({rep_hits/max(rep_n,1):.0%}; 50% = coin flip)")
