"""Attack tells: what a team's early utility says about the site where it will plant.

Cue = one ability used from one callout zone in the first 20 s after the buy phase, at least 10 s before the plant.
Only rounds with a plant are counted. Most of the signal is shared by all teams, so a team's own counts are pulled toward
what every other team does after the same cue.
"""
import math
from collections import Counter, defaultdict
from dataclasses import dataclass

from .config import EARLY_END
from .predictability import calibration, log_loss, matches, split_by_match

BEFORE_PLANT = 10
MIN_MATCHES = 3
MIN_TRAIN_ROUNDS = 10
MIN_LIFT = 0.1  # a tell must move the chance at least this far from the team's usual split
MIN_CHANCE = 0.5  # and make the site more likely than all others together
MIN_LATER_ROUNDS = 5
MIN_COMMON_ROUNDS = 50  # cues shown for all teams together
ALPHAS = (5, 10, 20, 40, 80)
OWN_PRIOR = 6  # pulls a team's usual split toward the league's
CUE_PRIOR = 10  # pulls the league's split after a rare cue toward the map's


@dataclass
class Attack:
    team: str
    series: str
    date: str
    site: str
    cues: frozenset  # (ability, zone index)


def attacks(rounds, zones):
    """{(team, map): [Attack]} for rounds with a plant."""
    out = defaultdict(list)
    for r in rounds:
        p = r["plant"]
        if not p or p["x"] is None or p["t"] is None:
            continue
        z = zones[r["map"]]
        until = min(EARLY_END, p["t"] - BEFORE_PLANT)
        cues = {(c["ab"], z.zone_index(c["x"], c["y"])) for c in r["casts"]
                if c["team"] == r["att"] and not c["buy"] and c["x"] is not None and 0 <= c["t"] <= until}
        out[(r["att"], r["map"])].append(Attack(r["att"], r["series"], r["date"], z.site(p["x"], p["y"]), frozenset(cues)))
    return dict(out)


def zone_site(name):
    """"A Main" -> "A"; None for mid and spawn zones."""
    first = name.split()[0]
    return first if first in ("A", "B", "C") else None


class League:
    """Where all other teams plant after a cue."""

    def __init__(self, groups):
        self.rows = defaultdict(list)
        for (team, m), rounds in groups.items():
            for a in rounds:
                self.rows[(m, None)].append((a.date, team, a.site))
                for cue in a.cues:
                    self.rows[(m, cue)].append((a.date, team, a.site))

    def _count(self, m, cue, team, before):
        return Counter(site for date, t, site in self.rows.get((m, cue), ()) if t != team and (before is None or date < before))

    def split(self, m, sites, team, before=None):
        c = self._count(m, None, team, before)
        return {s: (c[s] + 1) / (c.total() + len(sites)) for s in sites}

    def after(self, m, cue, sites, team, usual, before=None):
        c = self._count(m, cue, team, before)
        return {s: (c[s] + CUE_PRIOR * usual[s]) / (c.total() + CUE_PRIOR) for s in sites}


@dataclass
class Cue:
    team: str
    map: str
    cue: tuple
    counts: Counter  # site -> rounds
    matches: int
    usual: dict  # the team's split between sites without any cue
    others: dict  # what other teams do after this cue
    later: list  # sites in later rounds with the cue

    def chance(self, alpha):
        n = self.counts.total()
        return {s: (self.counts[s] + alpha * p) / (n + alpha) for s, p in self.others.items()}

    def tell(self, alpha, zones):
        """(site, chance) if the cue moves the odds enough, else None.

        Utility from one site's zones that seems to announce another site did not hold on later matches: left out.
        """
        chance = self.chance(alpha)
        site = max(chance, key=lambda s: chance[s] - self.usual[s])
        near = zone_site(zones[self.map].names[self.cue[1]])
        if self.counts[site] / self.counts.total() <= self.usual[site]:
            return None  # only other teams do this
        if chance[site] < MIN_CHANCE or chance[site] - self.usual[site] < MIN_LIFT or near not in (None, site):
            return None
        return site, chance[site]


def find_cues(groups, league, zones, tested, inner=False):
    """Cues seen in enough matches. `tested`: learn from the first matches and keep the later ones for scoring."""
    out = []
    for (team, m), rounds in groups.items():
        if inner:
            rounds = split_by_match(rounds)[0]
        train, test = split_by_match(rounds) if tested else (rounds, [])
        if len(train) < MIN_TRAIN_ROUNDS or (tested and not test):
            continue
        before = min(a.date for a in test) if tested else None
        sites = sorted(zones[m].sites)
        everybody = league.split(m, sites, team, before)
        own = Counter(a.site for a in train)
        usual = {s: (own[s] + OWN_PRIOR * everybody[s]) / (len(train) + OWN_PRIOR) for s in sites}
        seen, later = defaultdict(list), defaultdict(list)
        for a in train:
            for cue in a.cues:
                seen[cue].append(a)
        for a in test:
            for cue in a.cues:
                later[cue].append(a.site)
        for cue, rows in sorted(seen.items()):
            if matches(rows) >= MIN_MATCHES:
                out.append(Cue(team, m, cue, Counter(a.site for a in rows), matches(rows), usual,
                               league.after(m, cue, sites, team, everybody, before), later[cue]))
    return out


def fit_alpha(cues):
    def loss(alpha):
        return sum(log_loss(c.chance(alpha)[s], True) for c in cues for s in c.later)
    return min(ALPHAS, key=loss)


def trust(groups, zones):
    """Rounds in which all site-side utility came from one site's zones: how often did they plant there?"""
    out = defaultdict(lambda: defaultdict(lambda: {"right": 0, "rounds": 0}))
    for (_, m), rounds in groups.items():
        for a in rounds:
            near = {zone_site(zones[m].names[zone]) for _, zone in a.cues} - {None}
            if len(near) == 1:
                site = near.pop()
                out[m][site]["rounds"] += 1
                out[m][site]["right"] += a.site == site
    return out


def common_cues(league, zones):
    """The same tells for all teams together, clearest first."""
    out = defaultdict(list)
    for m, cue in sorted((key for key in league.rows if key[1] is not None), key=str):
        n = len(league.rows[(m, cue)])
        if n < MIN_COMMON_ROUNDS:
            continue
        sites = sorted(zones[m].sites)
        usual = league.split(m, sites, None)
        chance = league.after(m, cue, sites, None, usual)
        site = max(sites, key=lambda s: chance[s] - usual[s])
        if chance[site] >= MIN_CHANCE and chance[site] - usual[site] >= MIN_LIFT and zone_site(zones[m].names[cue[1]]) in (None, site):
            out[m].append({"ability": cue[0], "zone": cue[1], "site": site, "chance": round(chance[site], 3),
                           "usual": round(usual[site], 3), "k": sum(r[2] == site for r in league.rows[(m, cue)]), "n": n})
    return {m: sorted(rows, key=lambda c: -c["chance"]) for m, rows in out.items()}


def build(rounds, zones):
    """(tells and site counts per team, league-wide results)."""
    groups = attacks(rounds, zones)
    league = League(groups)
    alpha = fit_alpha(find_cues(groups, league, zones, tested=True, inner=True))
    scored, early = [], {}
    for c in find_cues(groups, league, zones, tested=True):
        found = c.tell(alpha, zones)
        if found and c.later:
            site, chance = found
            hits = c.later.count(site)
            early[(c.team, c.map, c.cue, site)] = round(chance, 3), hits, len(c.later)
            scored.append((chance, hits, len(c.later), c.usual[site], c.counts[site] / c.counts.total(), c.others[site]))
    teams = defaultdict(lambda: {"cues": [], "sites": []})
    for c in find_cues(groups, league, zones, tested=False):
        found = c.tell(alpha, zones)
        if not found:
            continue
        site, chance = found
        promised, hits, n = early.get((c.team, c.map, c.cue, site), (None, 0, 0))
        teams[c.team]["cues"].append({
            "map": c.map, "ability": c.cue[0], "zone": c.cue[1], "site": site, "chance": round(chance, 3),
            "usual": round(c.usual[site], 3), "others": round(c.others[site], 3), "k": c.counts[site],
            "n": c.counts.total(), "matches": c.matches, "early": promised, "later_k": hits, "later_n": n})
    for (team, m), attacked in sorted(groups.items()):
        if matches(attacked) < MIN_MATCHES:
            continue
        count = Counter(a.site for a in attacked)
        teams[team]["sites"].append({"map": m, "plants": {s: count[s] for s in sorted(zones[m].sites)}, "matches": matches(attacked)})
    total = sum(s[2] for s in scored)

    def mean(i):
        return round(sum(s[i] * s[2] for s in scored) / total, 3) if total else None

    enough = [s for s in scored if s[2] >= MIN_LATER_ROUNDS]
    return dict(teams), {
        "alpha": alpha, "tested": len(scored), "later_rounds": total, "promised": mean(0),
        "happened": round(sum(s[1] for s in scored) / total, 3) if total else None, "usual": mean(3), "raw": mean(4),
        "others": mean(5), "above_usual": sum(s[1] / s[2] > s[3] for s in enough), "above_usual_tested": len(enough),
        "calibration": calibration([(s[0], s[1] / s[2], s[2]) for s in scored], (0.5, 0.6, 0.7, 0.8, 0.9, 1.01)),
        "common": common_cues(league, zones),
        "trust": {m: {s: dict(v) for s, v in sorted(by_site.items())} for m, by_site in sorted(trust(groups, zones).items())}}
