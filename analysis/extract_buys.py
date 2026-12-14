"""Per round, at the end of the buy phase: each team's loadout value and each player's primary weapon.

Usage:
  python analysis/extract_buys.py --data ../stl-hackathon-2026-grid-starter --out derived/buys.json [--limit 5]

About 5 minutes for all series (it skips JSON parsing of lines that cannot contain the event).
Join with extract_rounds output on (series, game, round).
"""
import argparse
import csv
import json
import os
from multiprocessing import Pool

import zstandard

PRIMARY = {"vandal", "phantom", "operator", "guardian", "bulldog", "odin", "ares", "outlaw", "marshal",
           "spectre", "stinger", "judge", "bucky"}
ROOT = None


def init(root):
    global ROOT
    ROOT = root


def work(row):
    sid = row["series_id"]
    res = []
    with zstandard.open(os.path.join(ROOT, row["file"]), "rt", encoding="utf-8") as f:
        for line in f:
            if '"round-ended-freezetime"' not in line:
                continue
            env = json.loads(line)
            for e in env["events"]:
                if e["type"] != "round-ended-freezetime" or not e.get("includesFullState"):
                    continue
                g = e["seriesState"]["games"][-1]
                rnd = g["segments"][-1]["id"] if g.get("segments") else None
                teams = {}
                for tm in g["teams"]:
                    pl = {}
                    for p in tm["players"]:
                        items = {it["id"] for it in ((p.get("inventory") or {}).get("items") or [])}
                        prim = sorted(items & PRIMARY)
                        pl[p["id"]] = prim[0] if prim else None
                    teams[tm["id"]] = {"loadout": tm.get("loadoutValue"), "side": tm.get("side"), "players": pl}
                res.append({"series": sid, "game": g["id"], "round": rnd, "teams": teams})
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
    ap.add_argument("--out", default="derived/buys.json")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(os.path.join(a.data, "val", "series.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.limit:
        rows = rows[: a.limit]
    out = []
    with Pool(a.workers, initializer=init, initargs=(a.data,)) as p:
        for i, r in enumerate(p.imap_unordered(work, rows, chunksize=4)):
            out.extend(r)
            if i % 100 == 0:
                print(i, len(out), flush=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print("done", len(out))


if __name__ == "__main__":
    main()
