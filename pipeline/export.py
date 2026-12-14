"""Write the JSON read by the web app. Only aggregates may leave derived/: `check_aggregate` enforces it."""
import json
import re
from collections import defaultdict
from pathlib import Path

from .abilities import ABILITIES, CATEGORIES
from .config import BIN_CM, PHASES
from .utility import coverage, team_utility, unknown_abilities

FORBIDDEN_KEYS = {"series", "series_id", "game", "game_id", "round", "t", "t0", "t_freeze", "tracks", "snaps",
                  "kills", "events", "eid", "occurredat"}
GAME_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-")
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT")


def check_aggregate(obj, path="$"):
    """Raise if the object looks like event-level data: match or round ids, timestamps, raw event lists."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in FORBIDDEN_KEYS or GAME_ID.match(str(k)):
                raise ValueError(f"event-level key {path}.{k}")
            check_aggregate(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            check_aggregate(v, f"{path}[{i}]")
    elif isinstance(obj, str) and (GAME_ID.match(obj) or TIMESTAMP.match(obj)):
        raise ValueError(f"event-level value at {path}")


def _write(path, obj):
    check_aggregate(obj)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export(dataset, zones, out_dir, log=print):
    out_dir = Path(out_dir)
    unknown = unknown_abilities(dataset.rounds)
    if unknown:
        raise ValueError(f"abilities missing from pipeline/abilities.py: {sorted(unknown)}")
    _write(out_dir / "maps.json", {m: {
        "zones": [[name, round(x), round(y)] for name, (x, y) in zip(z.names, z.points)],
        "sites": {s: [round(v) for v in c] for s, c in z.sites.items()}} for m, z in zones.items()})
    by_team = defaultdict(list)
    for r in dataset.rounds:
        by_team[r["att"]].append(r)
        by_team[r["def"]].append(r)
    index = []
    for team, rounds in sorted(by_team.items()):
        entry = {"id": team, "name": dataset.teams[team], "coverage": coverage(rounds)}
        utility = team_utility(rounds, team, zones, dataset.patches)
        pids = {p[0] for c in utility["contexts"] for p in c["players"]}
        _write(out_dir / "teams" / f"{team}.json",
               {**entry, "players": {p: dataset.players.get(p, p) for p in sorted(pids)}, "utility": utility})
        index.append(entry)
    _write(out_dir / "index.json", {"teams": index, "abilities": ABILITIES, "categories": CATEGORIES,
                                    "phases": PHASES, "bin_cm": BIN_CM, "coverage": coverage(dataset.rounds)})
    log(f"  {len(index)} teams -> {out_dir}")
