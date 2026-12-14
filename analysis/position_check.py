"""Are positions carried in every event fresh? Compare event-snapshot positions with the precise
supplement position at each ability cast (same player, nearest event within 0.3 s).

Usage: python analysis/position_check.py ../stl-hackathon-2026-grid-starter 2934509
"""
import json, sys, zstandard, bisect
from datetime import datetime
import numpy as np
root, sid = sys.argv[1], sys.argv[2]
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
snaps = {}  # pid -> list of (t, x, y) from events NOT about that player
with zstandard.open(f"{root}/val/events_{sid}_grid.jsonl.zst", "rt", encoding="utf-8") as f:
    for line in f:
        env = json.loads(line); t = ts(env["occurredAt"])
        for e in env["events"]:
            g = ((e.get("seriesState") or {}).get("games") or [{}])[-1]
            involved = {e["actor"].get("id"), e["target"].get("id")}
            for tm in g.get("teams") or []:
                for p in tm.get("players") or []:
                    q = p.get("position")
                    if q and p["id"] not in involved:
                        snaps.setdefault(p["id"], []).append((t, q["x"], q["y"]))
d_ok, n = [], 0
with zstandard.open(f"{root}/val-ability-supplements/{sid}.jsonl.zst", "rt", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["quality"] != "ok" or not c["interpolated"]: continue
        t = ts(c["occurred_at"]); s = snaps.get(c["player_id"])
        if not s: continue
        times = [a[0] for a in s]; i = bisect.bisect_left(times, t)
        best = min((s[j] for j in (i - 1, i) if 0 <= j < len(s)), key=lambda a: abs(a[0] - t))
        if abs(best[0] - t) > 0.3: continue
        P = c["interpolated"]["position"]
        d_ok.append(np.hypot(best[1] - P["x"], best[2] - P["y"]) / 100)
d = np.array(d_ok)
print(f"series {sid}: casts compared {len(d)}; distance between bystander-snapshot position and precise position: "
      f"median {np.median(d):.1f} m, p75 {np.percentile(d,75):.1f} m, p90 {np.percentile(d,90):.1f} m")
