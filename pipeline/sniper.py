"""The Operator: how often a team buys it, who holds it, where they stand, who gets it next, and what it changes.

The feed has no pick-up or drop events for VALORANT. Possession comes from inventories at the end of the buy phase and at
the end of the round.
"""
import math
from collections import Counter, defaultdict

import numpy as np

from .predictability import calibration, log_loss, split_by_match

WEAPON = "operator"
FULL_BUY = 20000  # team loadout value from which an Operator is affordable
TIMES = ("10", "20", "30", "40")  # seconds after the buy phase
MIN_MATCHES = 3
MIN_ROUNDS = 20
MIN_HELD = 10
MIN_LATER_ROUNDS = 10
EVEN_SHARE = 0.2  # one of five players
ALPHAS = (2, 5, 10, 20, 40, 80)
LEAN_TIMES = ("20", "30")
MIN_LEAN_CM = 100
RIFLES = {"vandal", "phantom", "operator", "guardian", "bulldog", "odin", "ares"}
NEAR_SITE_CM = 2500
HALVES = (12, 24)


class Row:
    """A dated observation, so that the chronological split of the predictability module works on it."""
    __slots__ = ("series", "date", "hit", "extra")

    def __init__(self, r, hit, extra=None):
        self.series, self.date, self.hit, self.extra = r["series"], r["date"], hit, extra


def count(rows):
    return sum(x.hit for x in rows), len(rows)


def matches(rows):
    return len({x.series for x in rows})


def members(r, team):
    return [p for p, v in r["players"].items() if v["team"] == team]


def holders(r, team, when="snipers"):
    return [p for p, weapons in (r[when] or {}).items() if WEAPON in weapons and r["players"].get(p, {}).get("team") == team]


def pulled(k, n, prior, alpha):
    return (k + alpha * prior) / (n + alpha)


def loss(tests, alpha):
    """tests: (k, n, prior, later k, later n)"""
    return sum(k2 * log_loss(p, True) + (n2 - k2) * log_loss(p, False)
               for k, n, prior, k2, n2 in tests for p in [pulled(k, n, prior, alpha)])


def fit(tests):
    return min(ALPHAS, key=lambda a: loss(tests, a))


def summary(tests, alpha, edges):
    points = [(pulled(k, n, prior, alpha), k2 / n2, n2) for k, n, prior, k2, n2 in tests]
    total = sum(p[2] for p in points)
    if not total:
        return {"tested": 0, "rounds": 0, "promised": None, "happened": None, "raw": None, "prior": None, "calibration": []}
    return {"tested": len(points), "rounds": total,
            "promised": round(sum(p[0] * p[2] for p in points) / total, 3),
            "happened": round(sum(p[1] * p[2] for p in points) / total, 3),
            "raw": round(sum(k / n * n2 for k, n, _, _, n2 in tests) / total, 3),
            "prior": round(sum(prior * n2 for _, _, prior, _, n2 in tests) / total, 3),
            "calibration": calibration(points, edges)}


# ---- how often --------------------------------------------------------------------------------------------------

def buys(rounds):
    """Full-buy rounds per (team, side, map)."""
    out = defaultdict(list)
    for r in rounds:
        for side in ("att", "def"):
            if (r["loadout"].get(r[side]) or 0) >= FULL_BUY:
                out[(r[side], side, r["map"])].append(Row(r, bool(holders(r, r[side]))))
    return out


def other_teams(groups, team, side, m, before=None):
    k = n = 0
    for (t, s, m2), rows in groups.items():
        if t != team and s == side and m2 == m:
            rows = rows if before is None else [x for x in rows if x.date < before]
            k, n = k + count(rows)[0], n + len(rows)
    return pulled(k, n, 0.23 if side == "def" else 0.05, 20)


def buy_tests(groups, inner=False):
    out = {}
    for key, rows in groups.items():
        if inner:
            rows = split_by_match(rows)[0]
        train, test = split_by_match(rows)
        if len(train) >= MIN_ROUNDS and matches(train) >= MIN_MATCHES and test:
            out[key] = (*count(train), other_teams(groups, *key, min(x.date for x in test)), *count(test))
    return out


# ---- who --------------------------------------------------------------------------------------------------------

def holding(rounds):
    """Per (team, player): rounds in which the team had an Operator and the player was on the server."""
    out = defaultdict(list)
    for r in rounds:
        for side in ("att", "def"):
            held = holders(r, r[side])
            if held:
                for p in members(r, r[side]):
                    out[(r[side], p)].append(Row(r, p in held, r["players"][p]["agent"]))
    return out


def holder_tests(groups, inner=False):
    """Only players who already held it once: nobody asks about the others."""
    out = {}
    for key, rows in groups.items():
        if inner:
            rows = split_by_match(rows)[0]
        train, test = split_by_match(rows)
        k, n = count(train)
        if k and n >= MIN_HELD and matches(train) >= MIN_MATCHES and len(test) >= 5:
            out[key] = (k, n, EVEN_SHARE, *count(test))
    return out


# ---- where ------------------------------------------------------------------------------------------------------

def positions(rounds):
    """(round, side, team, holder, time, x, y) while the starting holder is alive."""
    for r in rounds:
        died = {k["v"]: k["t"] for k in r["kills"] if k["t"] is not None}
        for side in ("att", "def"):
            for p in holders(r, r[side]):
                for t in TIMES:
                    at = (r["snaps"].get(t) or {}).get(p)
                    if at and died.get(p, math.inf) > int(t):
                        yield r, side, r[side], p, t, *at


def spots(rounds, zones):
    """(rows per team, league shares). Row: map, side, player ("" = every holder), time, zone (-1 = all), rounds, matches."""
    cells = defaultdict(set)
    for i, (r, side, team, p, t, x, y) in enumerate(positions(rounds)):
        for zone in (zones[r["map"]].zone_index(x, y), -1):
            for who in (p, ""):
                cells[(team, r["map"], side, who, int(t), zone)].add((r["series"], i))
    teams, league = defaultdict(list), defaultdict(set)
    for (team, *key), seen in sorted(cells.items()):
        found = len({s for s, _ in seen})
        if found >= MIN_MATCHES:
            teams[team].append([*key, len(seen), found])
        m, side, who, t, zone = key
        if not who:
            league[(m, side, t, zone)] |= seen
    return teams, [[*key, len(seen)] for key, seen in sorted(league.items()) if len({s for s, _ in seen}) >= MIN_MATCHES]


def lean(rounds, zones):
    """How much closer to the attackers' spawn than other Operator players a defender stands at 20-30 s, in cm."""
    raw = []
    for r, side, _, p, t, x, y in positions(rounds):
        z = zones[r["map"]]
        ends = [z.points[i] for end in ("Defender Side Spawn", "Attacker Side Spawn") for i, n in enumerate(z.names) if n == end]
        if side == "def" and t in LEAN_TIMES and len(ends) == 2 and r["map"] != "fracture":  # attackers start on both sides there
            home, away = (math.dist(e, (x, y)) for e in ends)
            raw.append((p, (r["map"], t), r, (home - away) / 2))
    totals, own = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for p, where, _, v in raw:
        for cell in (totals[where], own[(where, p)]):
            cell[0] += v
            cell[1] += 1
    out = defaultdict(list)
    for p, where, r, v in raw:
        (s, n), (s1, n1) = totals[where], own[(where, p)]
        if n - n1 >= 20:
            out[p].append(Row(r, v - (s - s1) / (n - n1)))
    return out


def lean_claims(groups):
    def tests(inner):
        out = {}
        for p, rows in groups.items():
            if inner:
                rows = split_by_match(rows)[0]
            train, test = split_by_match(rows)
            if len(train) >= MIN_ROUNDS and matches(train) >= MIN_MATCHES and len(test) >= MIN_LATER_ROUNDS:
                out[p] = sum(x.hit for x in train), len(train), sum(x.hit for x in test) / len(test), len(test)
        return out

    def error(found, a):
        return sum(n2 * (s / (n + a) - later) ** 2 for s, n, later, n2 in found.values())

    alpha = min((10, 20, 40, 80, 160, 320), key=lambda a: error(tests(True), a))
    scored = {p: (s / (n + alpha), later, n2) for p, (s, n, later, n2) in tests(False).items()}
    marked = [(e, later, n2) for e, later, n2 in scored.values() if abs(e) >= MIN_LEAN_CM]
    total = sum(x[2] for x in marked)
    claims = {}
    for p, rows in groups.items():
        if len(rows) >= MIN_ROUNDS and matches(rows) >= MIN_MATCHES:
            early, later, n2 = scored.get(p, (None, None, 0))
            claims[p] = {"player": p, "cm": round(sum(x.hit for x in rows) / (len(rows) + alpha)), "samples": len(rows),
                         "matches": matches(rows), "early": None if early is None else round(early),
                         "later": None if later is None else round(later)}
    return claims, {
        "alpha": alpha, "tested": len(marked), "held": sum(e * later > 0 for e, later, _ in marked),
        "promised_cm": round(sum(abs(e) * n for e, _, n in marked) / total) if total else None,
        "happened_cm": round(sum(math.copysign(later, e * later) * n for e, later, n in marked) / total) if total else None}


# ---- possession -------------------------------------------------------------------------------------------------

def possession(rounds):
    """What happens to an Operator: to the holder, when they die, and between rounds when they live."""
    by_number = {(r["game"], int(r["round"].split("-")[1])): r for r in rounds}
    out = defaultdict(Counter)
    for (game, number), r in by_number.items():
        if r["snipers_end"] is None:
            continue
        dead = {k["v"] for k in r["kills"]}
        after = by_number.get((game, number + 1)) if number not in HALVES else None
        for team, enemy in ((r["att"], r["def"]), (r["def"], r["att"])):
            start, end = holders(r, team), [p for p in holders(r, team, "snipers_end") if p not in dead]
            gained = [p for p in holders(r, enemy, "snipers_end") if p not in dead and p not in holders(r, enemy)]
            if len(start) == 1:  # with two Operators nobody can tell which one moved
                holder, c = start[0], out[team]
                c["rounds"] += 1
                if holder in dead:
                    c["died"] += 1
                    c["died_mate" if end else "died_enemy" if gained else "died_lost"] += 1
            if after and len(end) == 1:
                now = holders(after, team)
                out[team]["survived"] += 1
                out[team]["next_same" if end[0] in now else "next_mate" if now else "next_none"] += 1
    return out


POSSESSION = ("rounds", "died", "died_mate", "died_enemy", "died_lost", "survived", "next_same", "next_mate", "next_none")


# ---- what it changes ---------------------------------------------------------------------------------------------

def effects(rounds, zones, min_rounds=5, seed=0):
    """Operator minus rifles only, full buys, inside the same team, map and side; mean over groups with a 95% interval.

    Every full-buy round counts. Dropping rounds with early deaths would exaggerate the change: they are rarer with an Operator.
    """
    groups = defaultdict(lambda: {True: defaultdict(list), False: defaultdict(list)})
    for r in rounds:
        kills = sorted((k for k in r["kills"] if k["t"] is not None), key=lambda k: k["t"])
        for side in ("att", "def"):
            team = r[side]
            weapons = [r["players"][p]["weapon"] for p in members(r, team)]
            if len(weapons) != 5 or not set(weapons) <= RIFLES:
                continue
            metrics = groups[(side, team, r["map"])][WEAPON in weapons]
            metrics["rounds"].append(1)
            metrics["won"].append(r["winner"] == team)
            if kills:
                metrics["first_contact"].append(kills[0]["t"])
                metrics["opening"].append(kills[0]["kt"] == team)
            if side == "att" and r["plant"] and r["plant"]["t"] is not None:
                metrics["plant"].append(r["plant"]["t"])
            dead = {k["v"] for k in kills if k["t"] <= 30}
            sites = Counter(zones[r["map"]].site(*at) for p, at in (r["snaps"].get("30") or {}).items()
                            if p not in dead and r["players"].get(p, {}).get("team") == team
                            and math.dist(zones[r["map"]].sites[zones[r["map"]].site(*at)], at) < NEAR_SITE_CM)
            metrics["stack"].append(max(sites.values(), default=0))
    rng = np.random.default_rng(seed)
    out = []
    for side, names in (("def", ("first_contact", "opening", "won")), ("att", ("plant", "opening", "stack", "won"))):
        for name in names:
            pairs = [(np.mean(g[True][name]), np.mean(g[False][name])) for (s, _, _), g in groups.items()
                     if s == side and min(len(g[True]["rounds"]), len(g[False]["rounds"])) >= min_rounds
                     and min(len(g[True][name]), len(g[False][name])) >= 5]
            if len(pairs) < 2:
                continue
            change = np.array([a - b for a, b in pairs])
            draws = rng.choice(change, (2000, len(change))).mean(axis=1)
            out.append({"side": side, "metric": name, "without": round(float(np.mean([b for _, b in pairs])), 3),
                        "change": round(float(change.mean()), 3), "low": round(float(np.percentile(draws, 2.5)), 3),
                        "high": round(float(np.percentile(draws, 97.5)), 3), "groups": len(pairs)})
    return out


# ---- everything --------------------------------------------------------------------------------------------------

def build(rounds, zones):
    """(per team, league-wide results)"""
    bought, held = buys(rounds), holding(rounds)
    buy_alpha, held_alpha = fit(buy_tests(bought, True).values()), fit(holder_tests(held, True).values())
    bought_later, held_later = buy_tests(bought), holder_tests(held)
    where, league_spots = spots(rounds, zones)
    leans, lean_league = lean_claims(lean(rounds, zones))
    passed = possession(rounds)

    def tested(tests, key, alpha):
        if key not in tests:
            return {"early": None, "later_k": 0, "later_n": 0}
        k, n, prior, k2, n2 = tests[key]
        return {"early": round(pulled(k, n, prior, alpha), 3), "later_k": k2, "later_n": n2}

    teams = {t: {"buys": [], "holders": [], "spots": where.get(t, []), "leans": [],
                 "possession": {name: passed[t][name] for name in POSSESSION}}
             for t in {r[s] for r in rounds for s in ("att", "def")}}
    for key, rows in sorted(bought.items()):
        if matches(rows) < MIN_MATCHES:
            continue
        team, side, m = key
        (k, n), prior = count(rows), other_teams(bought, *key)
        teams[team]["buys"].append({"map": m, "side": side, "k": k, "n": n, "matches": matches(rows),
                                    "chance": round(pulled(k, n, prior, buy_alpha), 3), "others": round(prior, 3),
                                    **tested(bought_later, key, buy_alpha)})
    for (team, p), rows in sorted(held.items()):
        k, n = count(rows)
        if k and matches([x for x in rows if x.hit]) >= MIN_MATCHES:
            teams[team]["holders"].append({
                "player": p, "k": k, "n": n, "matches": matches(rows), "last": max(x.date for x in rows)[:10],
                "agents": Counter(x.extra for x in rows if x.hit).most_common(),
                "chance": round(pulled(k, n, EVEN_SHARE, held_alpha), 3), **tested(held_later, (team, p), held_alpha)})
            if p in leans:
                teams[team]["leans"].append(leans[p])
    return teams, {
        "full_buy": FULL_BUY, "min_matches": MIN_MATCHES, "min_rounds": MIN_ROUNDS, "min_lean_cm": MIN_LEAN_CM,
        "buy_alpha": buy_alpha, "holder_alpha": held_alpha,
        "buys": summary(bought_later.values(), buy_alpha, (0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 1.01)),
        "holders": summary(held_later.values(), held_alpha, (0, 0.1, 0.2, 0.4, 0.6, 0.8, 1.01)),
        "spots": league_spots, "lean": lean_league,
        "possession": {name: sum(c[name] for c in passed.values()) for name in POSSESSION},
        "effects": effects(rounds, zones)}
