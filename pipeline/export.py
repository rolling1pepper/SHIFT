"""Write the JSON read by the web app. Only aggregates may leave derived/: `check_aggregate` enforces it."""
import json
import re
from collections import defaultdict
from pathlib import Path

from .abilities import ABILITIES, FUNCTIONS, PLACEMENTS
from .config import BIN_CM, PHASES
from .floor import floor_plan
from .one_side import build as build_one_side
from .predictability import build as build_predictability
from .sniper import POSSESSION
from .sniper import build as build_operator
from .tells import build as build_tells
from .utility import coverage, team_utility, unknown_abilities
from .zones import plants_by_map

GAME_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-")
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT")

# Allowlist: every key that may appear in a published file. `IDS` marks objects keyed by an id or a name.
IDS = object()
_COVERAGE = {"matches": None, "maps": None, "rounds": None, "first": None, "last": None}
_TEAM = {"id": None, "name": None, "coverage": _COVERAGE}
_BANDS = dict.fromkeys(("claims", "rounds", "promised", "happened"))
_TRACK = {**dict.fromkeys(("tested", "rounds", "promised", "happened", "raw", "prior")), "calibration": _BANDS}
SCHEMAS = {
    "maps": {IDS: {"zones": None, "sites": {IDS: None}, "floor": None, "labels": None,
                   "site_areas": {IDS: None}, "floor_matches": None}},
    "index": {"teams": _TEAM, "abilities": {IDS: {"agent": None, "label": None, "placement": None, "function": None,
                                                  "throw_origin": None, "position_note": None}},
              "placements": None, "functions": None, "phases": None, "bin_cm": None, "coverage": _COVERAGE},
    "team": {**_TEAM, "players": {IDS: None}, "utility": {
        "contexts": {"map": None, "side": None, "patch": None, "comp": None, "rounds": None, "matches": None,
                     "players": None},
        "zone_fields": None, "zones": None, "bin_fields": None, "bins": None},
        "predictability": {
            "repeat": dict.fromkeys(("player", "ability", "rounds", "matches", "repeats", "expected", "index", "status",
                                     "early", "later", "later_rounds")),
            "usual": dict.fromkeys(("player", "ability", "map", "zones", "k", "n", "matches", "promised", "early",
                                    "later_k", "later_n"))},
        "tells": {"cues": dict.fromkeys(("map", "ability", "zone", "site", "chance", "usual", "others", "k", "n",
                                         "matches", "early", "later_k", "later_n")),
                  "sites": {"map": None, "plants": {IDS: None}, "matches": None}},
        "one_side": dict.fromkeys(("map", "agent", "site", "k", "n", "matches", "chance", "others", "teams", "above",
                                   "players", "by_match", "won_there", "won_elsewhere", "early", "later_k", "later_n")),
        "operator": {
            "buys": dict.fromkeys(("map", "side", "k", "n", "matches", "chance", "others", "early", "later_k", "later_n")),
            "holders": dict.fromkeys(("player", "k", "n", "matches", "last", "agents", "chance", "early", "later_k",
                                      "later_n")),
            "leans": dict.fromkeys(("player", "cm", "samples", "matches", "early", "later")),
            "spots": None, "possession": dict.fromkeys(POSSESSION)}},
    "league": {
        **dict.fromkeys(("transitions", "marked", "min_matches", "min_rounds", "alpha", "usual_alpha", "index_held",
                         "index_tested", "usual_promised", "usual_happened", "usual_raw", "usual_tested")),
        **dict.fromkeys(("index_calibration", "usual_calibration"),
                        dict.fromkeys(("claims", "rounds", "promised", "happened"))),
        "adaptation": {IDS: dict.fromkeys(("observed", "random", "low", "high", "rounds"))},
        "tells": {
            **dict.fromkeys(("alpha", "tested", "later_rounds", "promised", "happened", "usual", "raw", "others",
                             "above_usual", "above_usual_tested")),
            "calibration": dict.fromkeys(("claims", "rounds", "promised", "happened")),
            "common": {IDS: dict.fromkeys(("ability", "zone", "site", "chance", "usual", "k", "n"))},
            "trust": {IDS: {IDS: {"right": None, "rounds": None}}}},
        "one_side": {
            **dict.fromkeys(("alpha", "tested", "rounds", "promised", "happened", "raw", "others", "above_others",
                             "above_others_tested")),
            "payoff": {IDS: dict.fromkeys(("change", "low", "high", "rounds"))}, "calibration": _BANDS},
        "operator": {
            **dict.fromkeys(("full_buy", "min_matches", "min_rounds", "min_lean_cm", "buy_alpha", "holder_alpha", "spots")),
            "buys": _TRACK, "holders": _TRACK, "possession": dict.fromkeys(POSSESSION),
            "lean": dict.fromkeys(("alpha", "tested", "held", "promised_cm", "happened_cm")),
            "effects": dict.fromkeys(("side", "metric", "without", "change", "low", "high", "groups"))}},
}


def check_aggregate(obj, schema, path="$"):
    """Raise unless `obj` has only allowed keys and no match id or timestamp. New fields must be allowed on purpose."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if schema is None or (k not in schema and IDS not in schema):
                raise ValueError(f"key not allowed: {path}.{k}")
            check_aggregate(k, None, f"{path}.{k}")
            check_aggregate(v, schema[k] if k in schema else schema[IDS], f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            check_aggregate(v, schema, f"{path}[{i}]")
    elif isinstance(obj, str) and (GAME_ID.match(obj) or TIMESTAMP.match(obj)):
        raise ValueError(f"match id or timestamp at {path}")


def _write(path, obj, schema):
    check_aggregate(obj, SCHEMAS[schema])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export(dataset, zones, out_dir, log=print):
    out_dir = Path(out_dir)
    unknown = unknown_abilities(dataset.rounds)
    if unknown:
        raise ValueError(f"abilities missing from pipeline/abilities.py: {sorted(unknown)}")
    plants = plants_by_map(dataset.rounds)
    _write(out_dir / "maps.json", {m: {
        "zones": [[name, round(x), round(y)] for name, (x, y) in zip(z.names, z.points)],
        "sites": {s: [round(v) for v in c] for s, c in z.sites.items()},
        **floor_plan(z, dataset.floor[m], dataset.map_matches[m], plants[m])} for m, z in zones.items()}, "maps")
    claims, league = build_predictability(dataset.rounds, zones)
    tells, league["tells"] = build_tells(dataset.rounds, zones)
    operator, league["operator"] = build_operator(dataset.rounds, zones)
    one_side, league["one_side"] = build_one_side(dataset.rounds, zones)
    _write(out_dir / "league.json", league, "league")
    by_team = defaultdict(list)
    for r in dataset.rounds:
        by_team[r["att"]].append(r)
        by_team[r["def"]].append(r)
    index = []
    for team, rounds in sorted(by_team.items()):
        entry = {"id": team, "name": dataset.teams[team], "coverage": coverage(rounds)}
        utility = team_utility(rounds, team, zones, dataset.patches)
        pids = {p[0] for c in utility["contexts"] for p in c["players"]} | {h["player"] for h in operator[team]["holders"]}
        _write(out_dir / "teams" / f"{team}.json",
               {**entry, "players": {p: dataset.players.get(p, p) for p in sorted(pids)}, "utility": utility,
                "predictability": {k: [c for c in rows if c["player"] in pids] for k, rows in claims.items()},
                "tells": tells.get(team, {"cues": [], "sites": []}), "operator": operator[team],
                "one_side": one_side.get(team, [])}, "team")
        index.append(entry)
    _write(out_dir / "index.json", {"teams": index, "abilities": ABILITIES, "placements": PLACEMENTS,
                                    "functions": FUNCTIONS, "phases": PHASES, "bin_cm": BIN_CM,
                                    "coverage": coverage(dataset.rounds)}, "index")
    log(f"  {len(index)} teams -> {out_dir}")
