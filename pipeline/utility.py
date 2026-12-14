"""Utility map aggregates: in how many rounds, and where, each ability was used.

A context is (map, side, patch, composition), where an empty patch or composition means "all of them". The four kinds of
context are counted separately, because every number needs MIN_MATCHES matches behind it: small counts must not leave the
computer (the data license forbids publishing anything the matches could be rebuilt from), and they are no habits anyway.
An ability belongs to one agent and a team has one of each agent, so counts can be added up across players. So can match
counts: a series plays a map once, with one composition.
"""
import math
from collections import defaultdict

from .abilities import ABILITIES
from .config import BIN_CM, EARLY_END, MIN_MATCHES, PHASES, SETUP_END


def phase(cast, plant):
    if cast["buy"] or cast["t"] <= SETUP_END:
        return "setup"
    if plant and plant["t"] is not None and cast["t"] >= plant["t"]:
        return "post"
    return "early" if cast["t"] <= EARLY_END else "mid"


def composition(r, team):
    return tuple(sorted(p["agent"] or "unknown" for p in r["players"].values() if p["team"] == team))


class Cell:
    """Rounds and matches with at least one cast, in total and per phase."""
    __slots__ = ("rounds", "matches", "phase_casts")

    def __init__(self):
        self.rounds = {p: set() for p in PHASES}
        self.matches = {p: set() for p in PHASES}
        self.phase_casts = dict.fromkeys(PHASES, 0)

    def add(self, i, series, ph):
        self.rounds[ph].add(i)
        self.matches[ph].add(series)
        self.phase_casts[ph] += 1

    def all(self, what):
        return len(set().union(*getattr(self, what).values()))

    def per_phase(self, value, min_matches):
        """Values by phase; 0 where a phase has too few matches of its own."""
        return [value(p) if len(self.matches[p]) >= min_matches else 0 for p in PHASES]


def team_utility(rounds, team, zones, patches, min_matches=MIN_MATCHES):
    """Aggregates for one team. `rounds` are the team's rounds."""
    contexts = defaultdict(lambda: {"rounds": 0, "matches": set(), "players": defaultdict(lambda: [0, set()])})
    cells, bins = defaultdict(Cell), defaultdict(Cell)
    for i, r in enumerate(rounds):
        side, series = "att" if r["att"] == team else "def", r["series"]
        slices = [(r["map"], side, patch, comp) for patch in ("", patches[r["game"]]) for comp in ((), composition(r, team))]
        for key in slices:
            ctx = contexts[key]
            ctx["rounds"] += 1
            ctx["matches"].add(series)
            for pid, p in r["players"].items():
                if p["team"] == team:
                    ctx["players"][(pid, p["agent"])][0] += 1
                    ctx["players"][(pid, p["agent"])][1].add(series)
        for c in r["casts"]:
            if c["team"] != team or c["x"] is None:
                continue
            ph = phase(c, r["plant"])
            zone = zones[r["map"]].zone_index(c["x"], c["y"])
            for key in slices:
                cells[(key, c["pid"], c["ab"], zone)].add(i, series, ph)
            bins[(r["map"], side, c["pid"], c["ab"], math.floor(c["x"] / BIN_CM), math.floor(c["y"] / BIN_CM))].add(i, series, ph)
    # The app needs every map the team played, so contexts without a patch or composition always stay.
    kept = [k for k, c in sorted(contexts.items()) if len(c["matches"]) >= min_matches or k[2:] == ("", ())]
    at = {key: i for i, key in enumerate(kept)}
    rows = [([at[key[0]], *key[1:]], c) for key, c in cells.items() if key[0] in at and c.all("matches") >= min_matches]
    return {
        "contexts": [{"map": k[0], "side": k[1], "patch": k[2], "comp": list(k[3]), "rounds": contexts[k]["rounds"],
                      "matches": len(contexts[k]["matches"]),
                      "players": [[pid, agent, n, len(m)] for (pid, agent), (n, m) in
                                  sorted(contexts[k]["players"].items(), key=str)]} for k in kept],
        "zone_fields": ["context", "player", "ability", "zone", "rounds", *(f"rounds_{p}" for p in PHASES),
                        "matches", *(f"matches_{p}" for p in PHASES)],
        "zones": sorted([*key, c.all("rounds"), *c.per_phase(lambda p: len(c.rounds[p]), min_matches),
                         c.all("matches"), *c.per_phase(lambda p: len(c.matches[p]), min_matches)] for key, c in rows),
        "bin_fields": ["map", "side", "player", "ability", "x", "y", "casts", *(f"casts_{p}" for p in PHASES)],
        "bins": [[*key, sum(c.phase_casts.values()), *c.per_phase(c.phase_casts.get, min_matches)]
                 for key, c in sorted(bins.items()) if c.all("matches") >= min_matches],
    }


def coverage(rounds):
    dates = [r["date"][:10] for r in rounds]
    return {"matches": len({r["series"] for r in rounds}), "maps": len({r["game"] for r in rounds}),
            "rounds": len(rounds), "first": min(dates), "last": max(dates)}


def unknown_abilities(rounds):
    return {c["ab"] for r in rounds for c in r["casts"]} - set(ABILITIES)
