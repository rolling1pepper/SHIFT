"""Utility map aggregates: in how many rounds, and where, each ability was used.

A context is (map, side, patch, composition). Rounds of different contexts never overlap, so the web app can filter
by any of those fields and add up both k and n. An ability belongs to one agent and a team has one of each agent, so
k can also be added up across players. Match counts add up the same way within one map and side: a series plays a map
once, with one composition.
"""
import math
from collections import defaultdict

from .abilities import ABILITIES
from .config import BIN_CM, EARLY_END, MIN_MATCHES_FOR_BINS, PHASES, SETUP_END


def phase(cast, plant):
    if cast["buy"] or cast["t"] <= SETUP_END:
        return "setup"
    if plant and plant["t"] is not None and cast["t"] >= plant["t"]:
        return "post"
    return "early" if cast["t"] <= EARLY_END else "mid"


def composition(r, team):
    return tuple(sorted(p["agent"] or "unknown" for p in r["players"].values() if p["team"] == team))


def team_utility(rounds, team, zones, patches):
    """Aggregates for one team. `rounds` are the team's rounds."""
    contexts, ctx_rounds, ctx_players, ctx_matches = {}, [], [], []
    cells = defaultdict(lambda: {"all": set(), **{p: set() for p in PHASES}, "casts": 0,
                                 "matches": {p: set() for p in PHASES}})
    bins = defaultdict(lambda: [0] * len(PHASES))
    bin_matches = defaultdict(set)
    for i, r in enumerate(rounds):
        side = "att" if r["att"] == team else "def"
        key = (r["map"], side, patches[r["game"]], composition(r, team))
        if key not in contexts:
            contexts[key] = len(contexts)
            ctx_rounds.append(0)
            ctx_players.append(defaultdict(int))
            ctx_matches.append(set())
        ctx = contexts[key]
        ctx_rounds[ctx] += 1
        ctx_matches[ctx].add(r["series"])
        for pid, p in r["players"].items():
            if p["team"] == team:
                ctx_players[ctx][(pid, p["agent"])] += 1
        for c in r["casts"]:
            if c["team"] != team or c["x"] is None:
                continue
            ph = phase(c, r["plant"])
            cell = cells[(ctx, c["pid"], c["ab"], zones[r["map"]].zone_index(c["x"], c["y"]))]
            cell["all"].add(i)
            cell[ph].add(i)
            cell["casts"] += 1
            cell["matches"][ph].add(r["series"])
            group = (r["map"], side, c["pid"], c["ab"])
            bins[(*group, math.floor(c["x"] / BIN_CM), math.floor(c["y"] / BIN_CM))][PHASES.index(ph)] += 1
            bin_matches[group].add(r["series"])
    return {
        "contexts": [{"map": m, "side": s, "patch": p, "comp": list(comp), "rounds": ctx_rounds[i],
                      "matches": len(ctx_matches[i]),
                      "players": [[pid, agent, n] for (pid, agent), n in sorted(ctx_players[i].items(), key=str)]}
                     for (m, s, p, comp), i in contexts.items()],
        "zone_fields": ["context", "player", "ability", "zone", "rounds", *(f"rounds_{p}" for p in PHASES), "casts",
                        "matches", *(f"matches_{p}" for p in PHASES)],
        "zones": [[*key, len(c["all"]), *(len(c[p]) for p in PHASES), c["casts"],
                   len(set().union(*c["matches"].values())), *(len(c["matches"][p]) for p in PHASES)]
                  for key, c in sorted(cells.items())],
        "bin_fields": ["map", "side", "player", "ability", "x", "y", *(f"casts_{p}" for p in PHASES)],
        "bins": [[*key, *counts] for key, counts in sorted(bins.items())
                 if len(bin_matches[key[:4]]) >= MIN_MATCHES_FOR_BINS],
    }


def coverage(rounds):
    dates = [r["date"][:10] for r in rounds]
    return {"matches": len({r["series"] for r in rounds}), "maps": len({r["game"] for r in rounds}),
            "rounds": len(rounds), "first": min(dates), "last": max(dates)}


def unknown_abilities(rounds):
    return {c["ab"] for r in rounds for c in r["casts"]} - set(ABILITIES)
