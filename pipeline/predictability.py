"""How often a defender repeats the exact same placeable setup, compared with others on the same ability and map.

Setup = the set of callout zones from which a player used one placeable ability in the buy phase or the first 5 s of a
defense round. A transition is a pair of consecutive rounds of a half in which the player used that ability.
"""
import math
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from .abilities import is_placeable
from .utility import phase

TRAIN_SHARE = 0.6  # first part of a player's matches: claims are made here and scored on the rest
ALPHAS = (5, 10, 20, 40, 80, 160)  # candidate strengths of the pull toward "like everybody else"
SITE_RADIUS_CM = 3000  # a setup belongs to the site it is closest to, within this distance
HIT_RADIUS_CM = 2500  # without a plant, two attackers this close to a site at 30-40 s count as a hit


@dataclass
class Setup:
    number: int  # round number
    cells: frozenset  # zone indexes
    sites: frozenset
    won: bool
    hit: str | None  # site the attackers went for


@dataclass
class Transition:
    player: str
    ability: str
    map: str
    series: str
    date: str
    same: bool
    chance: float  # share of equal pairs in this half: what a random order of the same setups would give
    won: bool  # previous round
    hit: bool  # previous round: attackers went for the site of this setup
    hits_in_row: int


def hit_site(r, zones):
    p = r["plant"]
    if p and p["x"] is not None:
        return zones.site(p["x"], p["y"])
    for snap in ("40", "30"):
        near = Counter()
        for pid, (x, y) in (r["snaps"].get(snap) or {}).items():
            if r["players"].get(pid, {}).get("team") == r["att"]:
                site = zones.site(x, y)
                if math.dist(zones.sites[site], (x, y)) < HIT_RADIUS_CM:
                    near[site] += 1
        if near and near.most_common(1)[0][1] >= 2:
            return near.most_common(1)[0][0]
    return None


def setup_sequences(rounds, zones):
    """{(player, ability, map, series, half): [Setup]}. Sides swap, so a half is a run of consecutive defense rounds."""
    found = defaultdict(dict)
    for r in rounds:
        z = zones[r["map"]]
        used = defaultdict(list)
        for c in r["casts"]:
            if c["team"] == r["def"] and c["x"] is not None and is_placeable(c["ab"]) and phase(c, None) == "setup":
                used[(c["pid"], c["ab"])].append((c["x"], c["y"]))
        if not used:
            continue
        hit = hit_site(r, z)
        number = int(r["round"].split("-")[1])
        for (pid, ab), spots in used.items():
            sites = {s for p in spots for s in [z.site(*p)] if math.dist(z.sites[s], p) < SITE_RADIUS_CM}
            found[(pid, ab, r["map"], r["series"], r["date"], r["def"])][number] = Setup(
                number, frozenset(z.zone_index(*p) for p in spots), frozenset(sites), r["winner"] == r["def"], hit)
    return {key: half for (*key, _), by_number in found.items() for key, half in _halves(tuple(key), by_number)}


def _halves(key, by_number):
    for first, last in ((1, 12), (13, 24), (25, 10 ** 6)):
        half = [by_number[n] for n in sorted(by_number) if first <= n <= last]
        if half:
            yield (*key, first), half


def transitions(sequences):
    out = []
    for (pid, ab, m, series, date, first), half in sequences.items():
        n = len(half)
        if n < 2:
            continue
        chance = sum(c * (c - 1) for c in Counter(s.cells for s in half).values()) / (n * (n - 1))
        in_row = 0
        for before, after in zip(half, half[1:]):
            hit = before.hit is not None and before.hit in before.sites
            in_row = in_row + 1 if hit else 0
            if after.number != before.number + 1:
                in_row = 0
                continue
            out.append(Transition(pid, ab, m, series, date, before.cells == after.cells, chance, before.won, hit, in_row))
    return out


class Baseline:
    """Repeat rate of all other players on the same ability and map, pulled toward the ability's overall rate."""

    PRIOR = 20

    def __init__(self, trans):
        self.cells = defaultdict(lambda: [0, 0])
        for t in trans:
            for key in ((t.ability, t.map), (t.ability, t.map, t.player), (t.ability,), (t.ability, None, t.player), ()):
                self.cells[key][0] += t.same
                self.cells[key][1] += 1

    def _others(self, whole, own):
        (k, n), (k1, n1) = self.cells.get(whole, (0, 0)), self.cells.get(own, (0, 0))
        return k - k1, n - n1

    def rate(self, player, ability, map_name):
        k, n = self.cells.get((), (0, 0))
        overall = k / n if n else 0.5
        for whole, own in (((ability,), (ability, None, player)), ((ability, map_name), (ability, map_name, player))):
            k, n = self._others(whole, own)
            overall = (k + self.PRIOR * overall) / (n + self.PRIOR)
        return overall


def split_by_match(trans, share=TRAIN_SHARE):
    """Chronological split of one player's transitions by series."""
    order = sorted({(t.date, t.series) for t in trans})
    cut = round(len(order) * share)
    early = {s for _, s in order[:cut]}
    return [t for t in trans if t.series in early], [t for t in trans if t.series not in early]


def by_player_ability(trans):
    out = defaultdict(list)
    for t in trans:
        out[(t.player, t.ability)].append(t)
    return out


def excess(trans, baseline):
    """Sum over rounds of (repeated - expected from others), and the number of rounds."""
    return sum(t.same - baseline.rate(t.player, t.ability, t.map) for t in trans), len(trans)


def clip(p):
    return min(max(p, 0.01), 0.99)


def log_loss(p, same):
    return -math.log(clip(p) if same else 1 - clip(p))


def chronological(trans, share=TRAIN_SHARE):
    """[(train, test, baseline known before the test matches)] per player-ability."""
    out = []
    ordered = sorted(trans, key=lambda t: t.date)
    cache = {}
    for group in by_player_ability(trans).values():
        train, test = split_by_match(group, share)
        if not train or not test:
            continue
        start = min(t.date for t in test)
        if start not in cache:
            cache[start] = Baseline([t for t in ordered if t.date < start])
        out.append((train, test, cache[start]))
    return out


def fit_alpha(splits):
    def loss(alpha):
        total = 0
        for train, test, base in splits:
            extra, n = excess(train, base)
            for t in test:
                total += log_loss(base.rate(t.player, t.ability, t.map) + extra / (n + alpha), t.same)
        return total
    return min(ALPHAS, key=loss)


# ---- claims shown in the app -------------------------------------------------------------------------------------

MIN_MATCHES = 3
MIN_ROUNDS = 25
MARKED = 0.05  # an index this far from zero is called a difference
MIN_LATER_ROUNDS = 15  # enough later rounds to say that a claim held or not
USUAL_ALPHAS = (2, 5, 10, 20, 40)


def index_of(trans, baseline, alpha):
    """Repeat rate above (+) or below (-) what others do, pulled toward zero when there are few rounds."""
    extra, n = excess(trans, baseline)
    return extra / (n + alpha)


def matches(rows):
    return len({r.series for r in rows})


def claim_status(early, later):
    """Only a difference that early matches already showed can be kept or broken by later ones."""
    if abs(early) < MARKED:
        return "no_claim"
    return "held" if early * later > 0 else "not_held"


def repeat_claims(trans, alpha):
    """One row per player and ability with enough rounds, including how the claim from early matches did later."""
    base = Baseline(trans)
    later = {}
    for train, test, known in chronological(trans):
        extra, n = excess(test, known)
        later[(test[0].player, test[0].ability)] = index_of(train, known, alpha), extra / n, n, matches(train)
    out = []
    for (player, ability), rows in sorted(by_player_ability(trans).items()):
        if len(rows) < MIN_ROUNDS or matches(rows) < MIN_MATCHES:
            continue
        index = index_of(rows, base, alpha)
        early, after, after_n, early_matches = later.get((player, ability), (None, None, 0, 0))
        tested = after_n >= MIN_LATER_ROUNDS and early_matches >= MIN_MATCHES
        out.append({"player": player, "ability": ability, "rounds": len(rows), "matches": matches(rows),
                    "repeats": sum(t.same for t in rows),
                    "expected": round(sum(base.rate(t.player, t.ability, t.map) for t in rows) / len(rows), 3),
                    "index": round(index, 3),
                    "status": claim_status(early, after) if tested else "untested",
                    "early": round(early, 3) if tested else None, "later": round(after, 3) if tested else None,
                    "later_rounds": after_n})
    return out


@dataclass
class Seen:
    player: str
    date: str
    series: str
    cells: frozenset


class UsualSetups:
    """The setup a player used most often on one map, and how likely it is in a new round."""

    def __init__(self, sequences):
        self.by_player, self.by_map = defaultdict(list), defaultdict(list)
        for (pid, ab, m, series, date, _), half in sequences.items():
            rows = [Seen(pid, date, series, s.cells) for s in half]
            self.by_player[(pid, ab, m)] += rows
            self.by_map[(ab, m)] += rows

    def prior(self, player, ability, map_name, cells, before=None):
        """How often everybody else uses the very same setup."""
        others = [s.cells == cells for s in self.by_map[(ability, map_name)]
                  if s.player != player and (before is None or s.date < before)]
        return (sum(others) + 1) / (len(others) + 10)

    @staticmethod
    def top(rows):
        """(cells, k, n, matches) of the most used setup, or None if it was not seen in enough matches."""
        if not rows:
            return None
        counts = Counter(r.cells for r in rows)
        cells = min(counts, key=lambda c: (-counts[c], sorted(c)))
        seen = matches([r for r in rows if r.cells == cells])
        return (cells, counts[cells], len(rows), seen) if seen >= MIN_MATCHES else None

    def tests(self, inner=False):
        """(key, k, n, prior, later k, later n) for claims made on early matches. `inner`: use early matches only."""
        out = []
        for key, rows in self.by_player.items():
            if inner:
                rows = split_by_match(rows)[0]
            train, test = split_by_match(rows)
            top = self.top(train)
            if top and test:
                cells, k, n, _ = top
                prior = self.prior(*key, cells, min(r.date for r in test))
                out.append((key, k, n, prior, sum(r.cells == cells for r in test), len(test)))
        return out

    @staticmethod
    def fit_alpha(tests):
        def loss(alpha):
            return sum(k2 * log_loss(p, True) + (n2 - k2) * log_loss(p, False) for _, k, n, prior, k2, n2 in tests
                       for p in [(k + alpha * prior) / (n + alpha)])
        return min(USUAL_ALPHAS, key=loss)

    def claims(self, alpha, tests):
        later = {key: (round((k + alpha * prior) / (n + alpha), 3), k2, n2) for key, k, n, prior, k2, n2 in tests}
        out = []
        for key, rows in sorted(self.by_player.items()):
            top = self.top(rows)
            if not top:
                continue
            cells, k, n, seen = top
            early, k2, n2 = later.get(key, (None, 0, 0))
            out.append({"player": key[0], "ability": key[1], "map": key[2], "zones": sorted(cells), "k": k, "n": n,
                        "matches": seen, "promised": round((k + alpha * self.prior(*key, cells)) / (n + alpha), 3),
                        "early": early, "later_k": k2, "later_n": n2})
        return out


def calibration(points, edges, rates=True, seed=0, draws=1000):
    """points: (promised, happened, rounds). One row per band of promises: rounds-weighted means, and a 95% interval for
    "happened". The interval redraws the band's claims and, when `happened` is a rate, the later rounds of each claim, so a band
    of one claim or few rounds gets a wide interval."""
    rng = np.random.default_rng(seed)
    out = []
    for lo, hi in zip(edges, edges[1:]):
        band = [p for p in points if lo <= p[0] < hi]
        n = sum(p[2] for p in band)
        if n:
            rounds = np.array([p[2] for p in band])
            happened = np.array([p[1] for p in band])
            picked = rng.integers(0, len(band), (draws, len(band)))
            hits = rng.binomial(rounds[picked], happened[picked]) / rounds[picked] if rates else happened[picked]
            means = (hits * rounds[picked]).sum(axis=1) / rounds[picked].sum(axis=1)
            out.append({"claims": len(band), "rounds": n, "promised": round(sum(p[0] * p[2] for p in band) / n, 3),
                        "happened": round(sum(p[1] * p[2] for p in band) / n, 3),
                        "low": round(float(np.percentile(means, 2.5)), 3), "high": round(float(np.percentile(means, 97.5)), 3)})
    return out


def adaptation(sequences, trans, seed=0):
    """The five questions: observed share of rounds against the same setups in random order, with a 95% interval."""
    def pairs(rows):
        return [(t.series, t.same, 1, t.chance, 1) for t in rows]

    back = []  # after leaving the first setup of the half, is the next one the first again?
    for (_, _, _, series, _, _), half in sequences.items():
        n = len(half)
        if n < 3:
            continue
        counts = Counter(s.cells for s in half).values()
        two = sum(c * (c - 1) for c in counts) / (n * (n - 1))
        three = sum(c * (c - 1) * (c - 2) for c in counts) / (n * (n - 1) * (n - 2))
        for before, after in zip(half[1:], half[2:]):
            if after.number == before.number + 1:
                left = before.cells != half[0].cells
                back.append((series, left and after.cells == half[0].cells, left, two - three, 1 - two))
    questions = {
        "won": pairs(t for t in trans if t.won),
        "lost": pairs(t for t in trans if not t.won),
        "hit_lost": pairs(t for t in trans if t.hit and not t.won),
        "hits_in_row": pairs(t for t in trans if t.hits_in_row >= 2),
        "back_to_first": back,
    }
    rng = np.random.default_rng(seed)
    out = {}
    for name, rows in questions.items():
        if not rows:
            continue
        series, at = np.unique([r[0] for r in rows], return_inverse=True)
        sums = np.array([np.bincount(at, [float(r[i]) for r in rows]) for i in range(1, 5)])

        def rates(s):
            return s[0] / s[1], s[2] / s[3]

        seen, random = rates(sums.sum(axis=1))
        draws = [np.subtract(*rates(sums[:, pick].sum(axis=1))) for pick in rng.integers(0, len(series), (500, len(series)))]
        out[name] = {"observed": round(float(seen), 3), "random": round(float(random), 3),
                     "low": round(float(np.percentile(draws, 2.5)), 3), "high": round(float(np.percentile(draws, 97.5)), 3),
                     "rounds": int(sums[1].sum())}
    return out


def build(rounds, zones):
    """(claims per player, league-wide results). Strengths of the shrinkage are fitted on early matches only."""
    sequences = setup_sequences(rounds, zones)
    trans = transitions(sequences)
    splits = chronological(trans)
    alpha = fit_alpha(chronological([t for train, _, _ in splits for t in train]))
    points, held = [], []
    for train, test, base in splits:
        if len(train) < MIN_ROUNDS or matches(train) < MIN_MATCHES:
            continue
        early, (extra, n) = index_of(train, base, alpha), excess(test, base)
        points.append((early, extra / n, n))
        if abs(early) >= MARKED and n >= MIN_LATER_ROUNDS:
            held.append(early * extra > 0)
    usual = UsualSetups(sequences)
    tests = usual.tests()
    usual_alpha = usual.fit_alpha(usual.tests(inner=True))
    promises = [((k + usual_alpha * prior) / (n + usual_alpha), k2 / n2, n2) for _, k, n, prior, k2, n2 in tests]
    total = sum(p[2] for p in promises)
    league = {
        "transitions": len(trans), "marked": MARKED, "min_matches": MIN_MATCHES, "min_rounds": MIN_ROUNDS,
        "alpha": alpha, "usual_alpha": usual_alpha,
        "index_calibration": calibration(points, (-1, -0.1, -0.05, 0, 0.05, 0.1, 1), rates=False),
        "index_held": sum(held), "index_tested": len(held),
        "usual_calibration": calibration(promises, (0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01)),
        "usual_promised": round(sum(p[0] * p[2] for p in promises) / total, 3),
        "usual_happened": round(sum(p[1] * p[2] for p in promises) / total, 3),
        "usual_raw": round(sum(k / n * n2 for _, k, n, _, _, n2 in tests) / total, 3),
        "usual_tested": len(tests),
        "adaptation": adaptation(sequences, trans),
    }
    return {"repeat": repeat_claims(trans, alpha), "usual": usual.claims(usual_alpha, tests)}, league
