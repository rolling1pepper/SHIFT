"""One-sided defenses: rounds that start with every gadget of an agent in the zones of a single bomb site.

Gadgets = the placeable abilities of one agent used in the buy phase or the first 5 s. The other sites then start without
them, which an attacker can plan for. A team is compared with all other teams on the same agent, map and site.
"""
from collections import Counter, defaultdict

import numpy as np

from .abilities import ABILITIES
from .predictability import calibration, hit_site, log_loss, matches, split_by_match
from .tells import zone_site
from .utility import phase

_PLACEABLES = Counter(a["agent"] for a in ABILITIES.values() if a["placement"] == "placeable")
AGENTS = {agent for agent, n in _PLACEABLES.items() if n >= 2}
MIN_ROUNDS = 15
MIN_MATCHES = 3
MIN_EARLY_MATCHES = 2  # a claim is tested on 60% of the matches, so 4 matches leave 2 to learn from
MIN_CHANCE = 0.5
MIN_LIFT = 0.1
MIN_LATER_ROUNDS = 8
MIN_RANK_ROUNDS = 25  # teams with fewer rounds are not ranked
ALPHAS = (5, 10, 20, 30, 40, 60, 80)
CAUTION = 1.005  # among strengths this close to the best one, take the most careful


class Start:
    """One defense round of one agent: `side` is the site whose zones hold every gadget, or None."""
    __slots__ = ("series", "date", "side", "player", "won", "hit", "kit")

    def __init__(self, r, side, player, hit, gadgets):
        self.series, self.date, self.side, self.player = r["series"], r["date"], side, player
        self.won, self.hit = r["winner"] == r["def"], hit
        # What the round could depend on instead of the placement: the gadgets used and what both teams could afford.
        self.kit = (frozenset(gadgets), *(min(int((r["loadout"].get(r[s]) or 0) // 5000), 5) for s in ("def", "att")))


def starts(rounds, zones):
    """{(team, map, agent): [Start]} for rounds in which at least two different gadgets were used."""
    out = defaultdict(list)
    for r in rounds:
        z = zones[r["map"]]
        used = defaultdict(lambda: (set(), set()))
        for c in r["casts"]:
            agent = ABILITIES[c["ab"]]["agent"]
            if (c["team"] == r["def"] and agent in AGENTS and ABILITIES[c["ab"]]["placement"] == "placeable"
                    and c["x"] is not None and phase(c, None) == "setup"):
                gadgets, sides = used[(agent, c["pid"])]
                gadgets.add(c["ab"])
                sides.add(zone_site(z.names[z.zone_index(c["x"], c["y"])]))
        for (agent, pid), (gadgets, sides) in used.items():
            if len(gadgets) >= 2:
                side = next(iter(sides)) if len(sides) == 1 else None
                out[(r["def"], r["map"], agent)].append(Start(r, side, pid, hit_site(r, z), gadgets))
    return dict(out)


class Others:
    def __init__(self, groups):
        self.rows = defaultdict(list)
        for (team, m, agent), rows in groups.items():
            self.rows[(m, agent)] += [(team, s.date, s.side) for s in rows]

    def share(self, team, m, agent, side, before=None):
        seen = [s == side for t, date, s in self.rows[(m, agent)] if t != team and (before is None or date < before)]
        return (sum(seen) + 3) / (len(seen) + 10)


def top_side(rows):
    """(site, rounds) used most often, or None."""
    count = Counter(s.side for s in rows if s.side)
    return min(count.items(), key=lambda kv: (-kv[1], kv[0])) if count else None


def find(groups, others, tested, inner=False):
    """(key, site, k, n, share of other teams, later k, later n) for the favourite side of each team, map and agent."""
    out = []
    for key, rows in groups.items():
        if inner:
            rows = split_by_match(rows)[0]
        train, test = split_by_match(rows) if tested else (rows, [])
        if len(train) < MIN_ROUNDS // (2 if inner else 1) or (tested and not test):
            continue
        if matches(train) < (MIN_EARLY_MATCHES if tested else MIN_MATCHES):
            continue
        top = top_side(train)
        if top:
            site, k = top
            usual = others.share(*key, site, min(s.date for s in test) if tested else None)
            out.append((key, site, k, len(train), usual, sum(s.side == site for s in test), len(test)))
    return out


def chance(k, n, usual, alpha):
    return (k + alpha * usual) / (n + alpha)


def stands_out(k, n, usual, alpha):
    p = chance(k, n, usual, alpha)
    return p >= MIN_CHANCE and p - usual >= MIN_LIFT


def fit_alpha(claims):
    def loss(alpha):
        return sum(k2 * log_loss(p, True) + (n2 - k2) * log_loss(p, False) for _, _, k, n, usual, k2, n2 in claims
                   for p in [chance(k, n, usual, alpha)])
    losses = {a: loss(a) for a in ALPHAS}
    return max(a for a, x in losses.items() if x <= CAUTION * min(losses.values()))


def payoff(groups, seed=0):
    """Does a one-sided start change the round? Rounds won, one-sided minus balanced, on the same map, agent and hit site, with the same
    gadgets and similar money on both teams. Without the last two a one-sided start looks worse than it is."""
    out = {}
    for name, picks in (("there", lambda s: s.side == s.hit), ("elsewhere", lambda s: s.side is not None and s.side != s.hit)):
        strata = defaultdict(list)
        for (_, m, agent), rows in groups.items():
            for s in rows:
                if s.hit and (s.side is None or picks(s)):
                    strata[(m, agent, s.hit, s.kit)].append((s.series, s.side is not None, s.won))
        sums, rounds = defaultdict(lambda: np.zeros(2)), 0
        for rows in strata.values():
            x, y = (np.array([r[i] for r in rows], dtype=float) for i in (1, 2))
            if 0 < x.sum() < len(x):
                rounds += int(x.sum())
                for (series, _, _), dx, dy in zip(rows, x - x.mean(), y - y.mean()):
                    sums[series] += (dx * dy, dx * dx)
        if not sums:
            continue
        table = np.array(list(sums.values()))
        picked = np.random.default_rng(seed).integers(0, len(table), (1000, len(table)))
        draws = [a / b for a, b in table[picked].sum(axis=1)]
        total = table.sum(axis=0)
        out[name] = {"change": round(float(total[0] / total[1]), 3), "low": round(float(np.percentile(draws, 2.5)), 3),
                     "high": round(float(np.percentile(draws, 97.5)), 3), "rounds": rounds}
    return out


def headlines(marked, alpha):
    """The claim each team would lead with if it had been chosen on its early matches: the largest lift over other teams
    (as on the overview screen), ties to the claim with more rounds. Choosing the most striking claim per team is itself a
    selection, so these are scored separately from all claims. Rule fixed before the result was seen (Dec 16)."""
    best = {}
    for t in marked:
        key, site, k, n, usual = t[:5]
        rank = (chance(k, n, usual, alpha) - usual, n)
        if key[0] not in best or rank > best[key[0]][0]:
            best[key[0]] = (rank, t)
    picked = [t for _, t in best.values()]
    total = sum(t[6] for t in picked)
    if not total:
        return {"tested": 0, "rounds": 0, "promised": None, "happened": None, "others": None, "above_others": 0}

    def mean(value):
        return round(sum(value(t) * t[6] for t in picked) / total, 3)

    return {"tested": len(picked), "rounds": total, "promised": mean(lambda t: chance(*t[2:5], alpha)),
            "happened": mean(lambda t: t[5] / t[6]), "others": mean(lambda t: t[4]),
            "above_others": sum(t[5] / t[6] > t[4] for t in picked)}


def build(rounds, zones):
    """(claims per team, league-wide results)"""
    groups = starts(rounds, zones)
    others = Others(groups)
    alpha = fit_alpha(find(groups, others, tested=True, inner=True))
    tests = find(groups, others, tested=True)
    marked = [t for t in tests if stands_out(*t[2:5], alpha)]
    later = {(*key, site): (round(chance(k, n, usual, alpha), 3), k2, n2) for key, site, k, n, usual, k2, n2 in marked}
    points = [(chance(k, n, usual, alpha), k2 / n2, n2) for _, _, k, n, usual, k2, n2 in tests]
    total = sum(t[6] for t in marked)

    def mean(value):
        return round(sum(value(t) * t[6] for t in marked) / total, 3) if total else None

    enough = [t for t in marked if t[6] >= MIN_LATER_ROUNDS]
    teams = defaultdict(list)
    for key, site, k, n, usual, _, _ in find(groups, others, tested=False):
        if not stands_out(k, n, usual, alpha):
            continue
        team, m, agent = key
        rows = groups[key]
        shares = [sum(s.side == site for s in v) / len(v) for (t, m2, a), v in groups.items()
                  if (m2, a) == (m, agent) and t != team and len(v) >= MIN_RANK_ROUNDS]
        order = sorted({(s.date, s.series) for s in rows})
        there, elsewhere = ([s for s in rows if s.hit and (s.hit == site) == same] for same in (True, False))
        early, k2, n2 = later.get((*key, site), (None, 0, 0))
        teams[team].append({
            "map": m, "agent": agent, "site": site, "k": k, "n": n, "matches": len(order), "chance": round(chance(k, n, usual, alpha), 3),
            "others": round(usual, 3), "teams": len(shares), "above": sum(s > k / n for s in shares),
            "players": Counter(s.player for s in rows).most_common(),
            "by_match": [[sum(s.side == site for s in rows if s.series == x), sum(s.series == x for s in rows)] for _, x in order],
            "won_there": [sum(s.won for s in there), len(there)], "won_elsewhere": [sum(s.won for s in elsewhere), len(elsewhere)],
            "early": early, "later_k": k2, "later_n": n2})
    return {t: sorted(rows, key=lambda c: c["others"] - c["chance"]) for t, rows in teams.items()}, {
        "alpha": alpha, "payoff": payoff(groups), "tested": len(marked), "rounds": total, "promised": mean(lambda t: chance(*t[2:5], alpha)),
        "happened": mean(lambda t: t[5] / t[6]), "raw": mean(lambda t: t[2] / t[3]), "others": mean(lambda t: t[4]),
        "above_others": sum(t[5] / t[6] > t[4] for t in enough), "above_others_tested": len(enough),
        "headlines": headlines(marked, alpha),
        "calibration": calibration(points, (0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.01))}
