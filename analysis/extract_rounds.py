"""One pass over every VALORANT series: write a compact per-round JSON file per series.

Per round: attacking/defending team, winner, plant (time, position), every ability cast (time, team, player,
ability, caster position, buy-phase flag), every kill (time, weapon, killer/victim positions), who started the
round with a sniper, position tracks of those snipers, snapshots of all players at 10/20/30/40 s, and the
median/p90 gap between position samples.

Usage:
  python analysis/extract_rounds.py --data ../stl-hackathon-2026-grid-starter --out derived/rounds [--limit 5] [--workers 2]

Takes ~15 min for all 857 series on 2 cores. Output is derived from licensed data: keep it in derived/ (git-ignored).
Time t is seconds after the buy phase ends (round-ended-freezetime). Buy-phase casts have buy=True and an
approximate negative t.
"""
import argparse
import csv
import json
import os
from datetime import datetime
from multiprocessing import Pool

import zstandard

SNIPERS = {"operator", "outlaw", "marshal"}
SNAP_TIMES = (10, 20, 30, 40)  # seconds after buy phase ends

ROOT = OUT = None
VALID = set()


def init(root, out, valid):
    global ROOT, OUT, VALID
    ROOT, OUT, VALID = root, out, valid


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def valid_games(root, include_invalid=False):
    ok = set()
    with open(os.path.join(root, "meta", "games.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val" and (include_invalid or r.get("session_valid") == "True"):
                ok.add(r["game_id"])
    return ok


def players_of(game_state):
    for tm in game_state.get("teams") or []:
        for p in tm.get("players") or []:
            yield tm.get("id"), p


def work(row):
    sid = row["series_id"]
    out_path = os.path.join(OUT, f"{sid}.json")
    if os.path.exists(out_path):
        return sid, "skip"
    rounds = []
    cur = None
    games_meta = {}

    def close():
        if cur is not None:
            rounds.append(cur)

    with zstandard.open(os.path.join(ROOT, row["file"]), "rt", encoding="utf-8") as f:
        for line in f:
            env = json.loads(line)
            t_abs = ts(env["occurredAt"])
            for e in env["events"]:
                et = e["type"]
                ss = e.get("seriesState") or {}
                games = ss.get("games") or []
                g = games[-1] if games else {}
                gid = g.get("id")
                if et == "round-started-freezetime" and e.get("includesFullState"):
                    close()
                    if gid not in VALID:
                        cur = None
                        continue
                    sides = {tm["id"]: tm.get("side") for tm in g["teams"]}
                    games_meta[gid] = {"map": g["map"]["name"], "teams": {tm["id"]: tm["name"] for tm in g["teams"]}}
                    cur = {
                        "series": sid, "game": gid, "map": g["map"]["name"], "round": e["actor"]["id"],
                        "att": next((k for k, v in sides.items() if v == "attacker"), None),
                        "def": next((k for k, v in sides.items() if v == "defender"), None),
                        "t_freeze": t_abs, "t0": None, "winner": None, "plant": None,
                        "casts": [], "kills": [], "snipers": {}, "tracks": {}, "snaps": {},
                        "n_pos_events": 0, "gaps": [],
                    }
                    continue
                if cur is None or (gid and gid != cur["game"]):
                    continue
                if et == "round-ended-freezetime" and e.get("includesFullState"):
                    cur["t0"] = t_abs
                    for tid, p in players_of(g):
                        items = {it["id"] for it in ((p.get("inventory") or {}).get("items") or [])}
                        sn = sorted(items & SNIPERS)
                        if sn:
                            cur["snipers"][p["id"]] = sn
                            cur["tracks"][p["id"]] = []
                    continue
                t_rel = None if cur["t0"] is None else round(t_abs - cur["t0"], 2)
                # every event carries the positions of (almost) all players: use it as a position stream
                if g.get("teams"):
                    pos = {}
                    for tid, p in players_of(g):
                        q = p.get("position")
                        if q and q.get("x") is not None:
                            pos[p["id"]] = (round(q["x"]), round(q["y"]))
                    if len(pos) >= 8 and t_rel is not None and 0 <= t_rel <= 110:
                        cur["n_pos_events"] += 1
                        cur["gaps"].append(t_rel)
                        for pid in cur["tracks"]:
                            if pid in pos:
                                cur["tracks"][pid].append((t_rel, *pos[pid]))
                        for st in SNAP_TIMES:
                            if t_rel <= st:
                                cur["snaps"][str(st)] = pos
                if et == "player-used-ability":
                    st = e["actor"].get("state") or {}
                    q = (st.get("game") or {}).get("position") or {}
                    cur["casts"].append({
                        "t": t_rel if t_rel is not None else round(t_abs - cur["t_freeze"] - 30, 2),
                        "buy": t_rel is None, "pid": e["actor"]["id"], "team": st.get("teamId"),
                        "ab": e["target"]["id"], "x": q.get("x"), "y": q.get("y"), "eid": e.get("id"),
                    })
                elif et == "player-killed-player":
                    a, tg = e["actor"], e["target"]
                    wk = list(((a.get("stateDelta") or {}).get("round") or {}).get("weaponKills") or {})
                    ap = ((a.get("state") or {}).get("game") or {}).get("position") or {}
                    vp = ((tg.get("state") or {}).get("game") or {}).get("position") or {}
                    cur["kills"].append({
                        "t": t_rel, "k": a["id"], "kt": (a.get("state") or {}).get("teamId"),
                        "v": tg["id"], "vt": (tg.get("state") or {}).get("teamId"),
                        "w": wk[0] if wk else None, "kx": ap.get("x"), "ky": ap.get("y"),
                        "vx": vp.get("x"), "vy": vp.get("y"),
                    })
                elif et == "player-completed-plantBomb":
                    q = ((e["actor"].get("state") or {}).get("game") or {}).get("position") or {}
                    cur["plant"] = {"t": t_rel, "x": q.get("x"), "y": q.get("y"), "pid": e["actor"]["id"]}
                elif et == "team-won-round":
                    cur["winner"] = e["actor"]["id"]
                elif et in ("player-pickedUp-item", "player-dropped-item") and e["target"]["id"] in SNIPERS:
                    cur.setdefault("sniper_moves", []).append((t_rel, et, e["actor"]["id"], e["target"]["id"]))
    close()
    for r in rounds:
        ts_ = r.pop("gaps")
        d = sorted(b - a for a, b in zip(ts_, ts_[1:]) if b > a)
        r["gap_med"] = d[len(d) // 2] if d else None
        r["gap_p90"] = d[int(len(d) * 0.9)] if d else None
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"series": sid, "event": row["event"], "date": row["scheduled_start"], "games": games_meta,
                   "rounds": rounds}, f)
    return sid, len(rounds)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
    ap.add_argument("--out", default="derived/rounds")
    ap.add_argument("--limit", type=int, default=0, help="only the first N series (for a quick test)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--include-invalid", action="store_true", help="also keep sessions GRID marked invalid")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.data, "val", "series.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.limit:
        rows = rows[: a.limit]
    valid = valid_games(a.data, a.include_invalid)
    with Pool(a.workers, initializer=init, initargs=(a.data, a.out, valid)) as p:
        for i, (sid, n) in enumerate(p.imap_unordered(work, rows, chunksize=2)):
            if i % 50 == 0:
                print(i, sid, n, flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
