"""Does early utility tell which site a team will hit (or where defenders stack) on matches the model hasn't seen?

Usage: python analysis/tells.py derived/rounds
"""
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, nearest, site_model  # noqa: E402

rounds, names = load(sys.argv[1])
models = site_model(rounds)
print("rounds loaded:", len(rounds))
print("site clusters per map (sizes, 95th pct spread in m):")
for m, v in sorted(models.items()):
    print(f"  {m:9s} {v['n']}  {v['p95_cm']/100:.1f} m")

EARLY, GAP, CELL = 20, 10, 1500


def rnum(r):
    return int(r["round"].split("-")[1])


# ---------- labels ----------
def attack_label(r):
    p = r["plant"]
    if not p or p["x"] is None or r["map"] not in models:
        return None
    return nearest(models, r["map"], p["x"], p["y"])[0]


team_of_series = defaultdict(dict)
for r in rounds:
    for c in r["casts"]:
        if c["team"]:
            team_of_series[r["series"]][c["pid"]] = c["team"]
    for k in r["kills"]:
        team_of_series[r["series"]][k["k"]] = k["kt"]
        team_of_series[r["series"]][k["v"]] = k["vt"]


def defense_label(r):
    snap = r["snaps"].get("30")
    if not snap or r["map"] not in models:
        return None
    tmap = team_of_series[r["series"]]
    cnt = Counter()
    n = 0
    for pid, (x, y) in snap.items():
        if tmap.get(pid) == r["def"]:
            n += 1
            s, d = nearest(models, r["map"], x, y)
            if d < 2500:  # within 25 m of a site centre
                cnt[s] += 1
    if n < 4:
        return None
    top = cnt.most_common(1)
    return f"stack{top[0][0]}" if top and top[0][1] >= 3 else "spread"


# ---------- features ----------
def attack_feats(r):
    p = r["plant"]
    lim = EARLY if not p or p["t"] is None else min(EARLY, p["t"] - GAP)
    fs = set()
    for c in r["casts"]:
        if c["team"] == r["att"] and not c["buy"] and c["x"] is not None and 0 <= c["t"] <= lim:
            fs.add(f"{c['ab']}|{int(c['x'] // CELL)}|{int(c['y'] // CELL)}")
    return fs


def defense_feats(r):
    fs = set()
    for c in r["casts"]:
        if c["team"] == r["def"] and c["x"] is not None and (c["buy"] or c["t"] <= 5):
            fs.add(f"{c['ab']}|{int(c['x'] // CELL)}|{int(c['y'] // CELL)}")
    return fs


# ---------- sample sizes ----------
def sample_sizes(side, label_fn):
    g = Counter()
    for r in rounds:
        if label_fn(r) is not None:
            g[(r[side], r["map"])] += 1
    v = np.array(sorted(g.values()))
    print(f"  team-map combos: {len(v)}; rounds per combo: median {np.median(v):.0f}, "
          f"p75 {np.percentile(v, 75):.0f}, p90 {np.percentile(v, 90):.0f}, max {v.max()}; "
          f">=30: {(v >= 30).sum()}, >=60: {(v >= 60).sum()}")


# ---------- per-team out-of-sample test ----------
def evaluate(side, label_fn, feat_fn, min_support=4, min_conf=0.7, min_lift=1.25, alpha=2.0, min_rounds=30, min_series=1, tag=""):
    groups = defaultdict(list)
    for r in rounds:
        lab = label_fn(r)
        if lab is not None:
            groups[(r[side], r["map"])].append((r, lab))
    fired, base_hits, tell_hits, n_test, ll_base, ll_tell = [], 0, 0, 0, 0.0, 0.0
    n_groups = 0
    n_tells_total = 0
    for key, items in groups.items():
        if len(items) < min_rounds:
            continue
        items.sort(key=lambda it: (it[0]["date"], it[0]["series"], it[0]["game"], rnum(it[0])))
        series_order = []
        for r, _ in items:
            if not series_order or series_order[-1] != r["series"]:
                series_order.append(r["series"])
        if len(series_order) < 4:
            continue
        cum, cut = 0, None
        per_series = Counter(r["series"] for r, _ in items)
        for s in series_order:
            cum += per_series[s]
            if cum >= 0.6 * len(items):
                cut = series_order.index(s)
                break
        train_s = set(series_order[: cut + 1])
        train = [(r, l) for r, l in items if r["series"] in train_s]
        test = [(r, l) for r, l in items if r["series"] not in train_s]
        if len(test) < 8:
            continue
        n_groups += 1
        labels = sorted({l for _, l in items})
        prior = Counter(l for _, l in train)
        prior_p = {l: (prior[l] + 1) / (len(train) + len(labels)) for l in labels}
        fcount = defaultdict(Counter)
        fser = defaultdict(set)
        for r, l in train:
            for f in feat_fn(r):
                fcount[f][l] += 1
                fser[f].add(r["series"])
        tells = {}
        for f, c in fcount.items():
            s = sum(c.values())
            if s < min_support or len(fser[f]) < min_series:
                continue
            top, k = c.most_common(1)[0]
            conf = k / s
            if conf >= min_conf and conf / prior_p[top] >= min_lift:
                dist = {l: (c[l] + alpha * prior_p[l]) / (s + alpha) for l in labels}
                tells[f] = (top, conf, s, dist)
        n_tells_total += len(tells)
        base_pred = max(prior_p, key=prior_p.get)
        for r, l in test:
            n_test += 1
            base_hits += base_pred == l
            ll_base += -math.log(prior_p[l])
            fs = [tells[f] for f in feat_fn(r) if f in tells]
            if fs:
                top, conf, s, dist = max(fs, key=lambda t: (t[1], t[2]))
                fired.append((conf, top == l, prior_p[top], s, dist[top]))
                tell_hits += top == l
                ll_tell += -math.log(dist[l])
            else:
                tell_hits += base_pred == l
                ll_tell += -math.log(prior_p[l])
    print(f"  [{tag}]")
    print(f"  team-map groups tested: {n_groups}; tells found in train: {n_tells_total}; test rounds: {n_test}")
    print(f"  accuracy  baseline (team's own site preference): {base_hits/n_test:.3f}   with tells: {tell_hits/n_test:.3f}")
    print(f"  log-loss  baseline: {ll_base/n_test:.3f}   with tells: {ll_tell/n_test:.3f}  (lower is better)")
    if fired:
        claimed = np.mean([f[0] for f in fired])
        realized = np.mean([f[1] for f in fired])
        prior_of_claim = np.mean([f[2] for f in fired])
        print(f"  shrunk (Bayesian) claimed rate {np.mean([f[4] for f in fired]):.0%}")
        print(f"  tells fired in {len(fired)} test rounds ({len(fired)/n_test:.0%}); claimed rate {claimed:.0%}, "
              f"actually happened {realized:.0%}; baseline rate of the claimed outcome {prior_of_claim:.0%}")
        for lo in (4, 6, 8, 12):
            sub = [f for f in fired if f[3] >= lo]
            if sub:
                print(f"    support>={lo:2d} in train: n={len(sub):4d} claimed {np.mean([f[0] for f in sub]):.0%} "
                      f"realized {np.mean([f[1] for f in sub]):.0%} baseline {np.mean([f[2] for f in sub]):.0%}")


# ---------- league-level check: is there signal at all? ----------
def league_check(label_fn, feat_fn, side, cutoff="2026-03-01"):
    accs = defaultdict(list)
    for m in sorted(models):
        rs = [(r, label_fn(r)) for r in rounds if r["map"] == m]
        rs = [(r, l) for r, l in rs if l is not None]
        tr = [(r, l) for r, l in rs if r["date"] < cutoff]
        te = [(r, l) for r, l in rs if r["date"] >= cutoff]
        if len(tr) < 300 or len(te) < 100:
            continue
        vocab = {}
        for r, _ in tr:
            for f in feat_fn(r):
                vocab.setdefault(f, len(vocab))
        def X(items):
            A = np.zeros((len(items), len(vocab)), dtype=np.float32)
            for i, (r, _) in enumerate(items):
                for f in feat_fn(r):
                    if f in vocab:
                        A[i, vocab[f]] = 1
            return A
        ytr = np.array([str(l) for _, l in tr]); yte = np.array([str(l) for _, l in te])
        maj = Counter(ytr).most_common(1)[0][0]
        lr = LogisticRegression(C=0.3, max_iter=2000).fit(X(tr), ytr)
        acc = (lr.predict(X(te)) == yte).mean()
        accs["base"].append(((yte == maj).mean(), len(te)))
        accs["util"].append((acc, len(te)))
    if not accs["util"]:
        print("  league check: not enough data"); return
    w = lambda k: sum(a * n for a, n in accs[k]) / sum(n for _, n in accs[k])
    print(f"  league-wide, train before {cutoff}, test after: accuracy majority-site {w('base'):.3f} vs "
          f"utility model {w('util'):.3f} (test rounds {sum(n for _, n in accs['util'])})")


print("\n=== ATTACK: early utility (first 20 s, >=10 s before plant) -> plant site ===")
sample_sizes("att", attack_label)
evaluate("att", attack_label, attack_feats, tag="naive: >=4 rounds")
evaluate("att", attack_label, attack_feats, min_series=3, alpha=6, tag="stricter: seen in >=3 matches, strong shrinkage")
league_check(attack_label, attack_feats, "att")

print("\n=== DEFENSE: buy-phase / first 5 s utility -> stack at 30 s ===")
dl = Counter(defense_label(r) for r in rounds)
print("  label mix:", dict(dl))
sample_sizes("def", defense_label)
evaluate("def", defense_label, defense_feats, tag="naive: >=4 rounds")
evaluate("def", defense_label, defense_feats, min_series=3, alpha=6, tag="stricter: seen in >=3 matches, strong shrinkage")
league_check(defense_label, defense_feats, "def")
