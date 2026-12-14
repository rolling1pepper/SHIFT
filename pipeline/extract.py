"""Event feeds -> one compact JSON file per series (rounds, casts, kills, plants, buys, sniper tracks).

Output contains licensed data: it stays in derived/. Time t is seconds after the buy phase ends; buy-phase casts have
buy=True and an approximate negative t.
"""
import csv
import json
import os
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import zstandard

from .config import FLOOR_CM, PRIMARY, SNAP_TIMES, SNIPERS

BUY_PHASE_SECONDS = 30


def timestamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def read_csv(path, title=None):
    with open(path, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if title is None or r["title"] == title]


def valid_games_by_series(data_dir):
    """Games from sessions GRID marks as valid. Everything else is dropped at extraction."""
    by_series = {}
    for r in read_csv(Path(data_dir) / "meta" / "games.csv", "val"):
        if r["session_valid"] == "True":
            by_series.setdefault(r["series_id"], set()).add(r["game_id"])
    return by_series


def _players(game):
    for team in game.get("teams") or []:
        for player in team.get("players") or []:
            yield team, player


def _items(player):
    return {i["id"] for i in ((player.get("inventory") or {}).get("items") or [])}


def _position(entity):
    return ((entity.get("state") or {}).get("game") or {}).get("position") or {}


def _team(entity):
    return (entity.get("state") or {}).get("teamId")


def _new_round(series_id, game, event, t_abs):
    side = {t.get("side"): t["id"] for t in game["teams"]}
    return {"series": series_id, "game": game["id"], "map": game["map"]["name"], "round": event["actor"]["id"],
            "att": side.get("attacker"), "def": side.get("defender"), "t_freeze": t_abs, "t0": None, "winner": None,
            "plant": None, "loadout": {}, "players": {}, "casts": [], "kills": [], "snipers": {}, "tracks": {},
            "snaps": {}, "snipers_end": None, "floor": set()}


def _end_buy_phase(cur, game, t_abs):
    cur["t0"] = t_abs
    for team in game["teams"]:
        cur["loadout"][team["id"]] = team.get("loadoutValue")
    for team, player in _players(game):
        if player.get("participationStatus") == "inactive":  # substitutes stay listed with the team
            continue
        items = _items(player)
        primary = sorted(items & PRIMARY)
        cur["players"][player["id"]] = {"team": team["id"], "agent": (player.get("character") or {}).get("id"),
                                        "weapon": primary[0] if primary else None}
        snipers = sorted(items & SNIPERS)
        if snipers:
            cur["snipers"][player["id"]] = snipers
            cur["tracks"][player["id"]] = []


def _end_round(cur, game):
    """Who holds a sniper rifle when the round ends. The feed has no pick-up or drop events for VALORANT."""
    cur["snipers_end"] = {p["id"]: held for _, p in _players(game) if (held := sorted(_items(p) & SNIPERS))}


def _track_positions(cur, game, t):
    """Every event carries positions of almost all players: use the feed as a position stream.
    In the buy phase (t is None) only the floor plan is updated."""
    pos = {}
    for _, player in _players(game):
        q = player.get("position")
        if q and q.get("x") is not None:
            pos[player["id"]] = (round(q["x"]), round(q["y"]))
    cur["floor"].update((x // FLOOR_CM, y // FLOOR_CM) for x, y in pos.values())
    if t is None or len(pos) < 8 or not 0 <= t <= 110:
        return
    for pid, track in cur["tracks"].items():
        if pid in pos:
            track.append((t, *pos[pid]))
    for snap in SNAP_TIMES:
        if t <= snap:
            cur["snaps"][str(snap)] = pos


def _record(cur, event, t, t_abs):
    kind, actor, target = event["type"], event["actor"], event["target"]
    if kind == "player-used-ability":
        q = _position(actor)
        cur["casts"].append({"t": t if t is not None else round(t_abs - cur["t_freeze"] - BUY_PHASE_SECONDS, 2),
                             "buy": t is None, "pid": actor["id"], "team": _team(actor), "ab": target["id"],
                             "x": q.get("x"), "y": q.get("y")})
    elif kind == "player-killed-player":
        weapons = list(((actor.get("stateDelta") or {}).get("round") or {}).get("weaponKills") or {})
        a, v = _position(actor), _position(target)
        cur["kills"].append({"t": t, "k": actor["id"], "kt": _team(actor), "v": target["id"], "vt": _team(target),
                             "w": weapons[0] if weapons else None,
                             "kx": a.get("x"), "ky": a.get("y"), "vx": v.get("x"), "vy": v.get("y")})
    elif kind == "player-completed-plantBomb":
        q = _position(actor)
        cur["plant"] = {"t": t, "x": q.get("x"), "y": q.get("y"), "pid": actor["id"]}
    elif kind == "team-won-round":
        cur["winner"] = actor["id"]


def parse_rounds(lines, series_id, valid):
    """Rounds of the valid games in one feed. `lines` is any iterable of JSON envelopes."""
    rounds, cur = [], None
    for line in lines:
        envelope = json.loads(line)
        t_abs = timestamp(envelope["occurredAt"])
        for event in envelope["events"]:
            games = (event.get("seriesState") or {}).get("games") or []
            game = games[-1] if games else {}
            kind, full = event["type"], event.get("includesFullState")
            if kind == "round-started-freezetime" and full:
                cur = _new_round(series_id, game, event, t_abs) if game["id"] in valid else None
                if cur:
                    rounds.append(cur)
                continue
            if cur is None or (game.get("id") and game["id"] != cur["game"]):
                continue
            if kind == "round-ended-freezetime" and full:
                _end_buy_phase(cur, game, t_abs)
                continue
            if kind == "game-ended-round" and full:
                _end_round(cur, game)
                continue
            t = None if cur["t0"] is None else round(t_abs - cur["t0"], 2)
            if game.get("teams"):
                _track_positions(cur, game, t)
            _record(cur, event, t, t_abs)
    # A round without sides or without a buy-phase end cannot be analysed.
    usable = [r for r in rounds if r["t0"] is not None and r["att"] and r["def"]]
    # A round restarted after a stoppage appears twice: only the last attempt counts.
    return list({(r["game"], r["round"]): r for r in usable}.values())


def floor_cells(rounds):
    """Cells where anybody stood, per map. Moves them out of the rounds: they are only used as a sum over matches."""
    cells = {}
    for r in rounds:
        cells.setdefault(r["map"], set()).update(r.pop("floor"))
    return {m: sorted(c) for m, c in cells.items()}


def _work(job):
    data_dir, out_dir, row, valid = job
    with zstandard.open(os.path.join(data_dir, row["file"]), "rt", encoding="utf-8") as f:
        rounds = parse_rounds(f, row["series_id"], valid)
    if rounds:
        floor = floor_cells(rounds)
        path = Path(out_dir) / f"{row['series_id']}.json"
        tmp = path.with_suffix(".tmp")  # an interrupted run must not leave a half-written file
        tmp.write_text(json.dumps({"series": row["series_id"], "event": row["event"], "date": row["scheduled_start"],
                                   "floor": floor, "rounds": rounds}), encoding="utf-8")
        tmp.replace(path)
    return len(rounds)


def extract(data_dir, out_dir, workers=None, limit=0, log=print):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    valid = valid_games_by_series(data_dir)
    rows = read_csv(Path(data_dir) / "val" / "series.csv")[: limit or None]
    jobs = [(str(data_dir), str(out_dir), r, valid.get(r["series_id"], set())) for r in rows]
    total = 0
    with Pool(workers or max(1, (os.cpu_count() or 2) - 1)) as pool:
        for i, n in enumerate(pool.imap_unordered(_work, jobs, chunksize=2), 1):
            total += n
            if i % 100 == 0:
                log(f"  {i}/{len(jobs)} series, {total} rounds")
    log(f"  done: {len(jobs)} series, {total} rounds")
    return total
