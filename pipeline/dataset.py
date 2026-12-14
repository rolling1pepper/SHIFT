"""Load extracted rounds together with team names, player names and patches."""
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .extract import read_csv


@dataclass
class Dataset:
    rounds: list
    teams: dict  # team id -> name
    players: dict  # player id -> name
    patches: dict  # game id -> patch
    floor: dict  # map -> {cell: matches in which somebody stood there}
    map_matches: dict  # map -> matches


def load_dataset(rounds_dir, data_dir):
    rounds, floor, map_matches = [], defaultdict(Counter), Counter()
    for path in sorted(Path(rounds_dir).glob("*.json")):
        series = json.loads(path.read_text(encoding="utf-8"))
        for name, cells in series["floor"].items():
            floor[name].update(map(tuple, cells))
            map_matches[name] += 1
        for r in series["rounds"]:
            r["date"], r["event"] = series["date"], series["event"]
            rounds.append(r)
    rounds.sort(key=lambda r: (r["date"], r["series"], r["t_freeze"]))
    meta = Path(data_dir) / "meta"
    return Dataset(rounds,
                   {t["team_id"]: t["name"] for t in read_csv(meta / "teams.csv", "val")},
                   {p["player_id"]: p["name"] for p in read_csv(meta / "players.csv", "val")},
                   {g["game_id"]: g["patch"] for g in read_csv(meta / "games.csv", "val")},
                   dict(floor), dict(map_matches))
