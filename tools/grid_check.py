"""Check what VALORANT data your Riot Games Open Access (GRID) key can see.

The key is read from the GRID_API_KEY environment variable and is never printed.
Only the Python standard library is used.

Run (the report is written to grid_report.txt in the current folder, UTF-8):
  macOS / Linux:  export GRID_API_KEY="your-key"     then   python3 grid_check.py
  Windows (PS):   $env:GRID_API_KEY="your-key"       then   python grid_check.py
Optional: pass the path to the hackathon repo's val/series.csv to see how many series are NEW:
  python grid_check.py path/to/stl-hackathon-2026-grid-starter/val/series.csv
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

CENTRAL = "https://api-op.grid.gg/central-data/graphql"
STATE = "https://api-op.grid.gg/live-data-feed/series-state/graphql"
KEY = os.environ.get("GRID_API_KEY", "").strip()
SINCE = "2024-01-01T00:00:00Z"
MAX_PAGES = 60  # 50 series per page
REPORT = "grid_report.txt"


def gql(url, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-api-key": KEY})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:  # rate limited: wait and retry
                time.sleep(10 * (attempt + 1))
                continue
            return {"errors": [{"message": f"HTTP {e.code}"}]}
        except urllib.error.URLError as e:
            return {"errors": [{"message": f"network error: {e.reason}"}]}
    return {"errors": [{"message": "rate limited, gave up"}]}


def errors(res):
    return "; ".join(e.get("message", "?") for e in res.get("errors", []))


def main():
    if not KEY:
        sys.exit("Set the GRID_API_KEY environment variable first (see the top of this file).")

    print("== 1. Titles visible to this key ==")
    res = gql(CENTRAL, "{ titles { id name nameShortened } }")
    title_id = None
    if res.get("errors"):
        print("titles query failed:", errors(res))
    else:
        for t in res["data"]["titles"]:
            print(f"  {t['id']:>4}  {t['name']}  ({t.get('nameShortened')})")
            if "valorant" in (t["name"] or "").lower():
                title_id = t["id"]
    title_id = title_id or os.environ.get("GRID_TITLE_ID", "6")
    print(f"  -> using VALORANT titleId {title_id}")

    print(f"\n== 2. VALORANT series since {SINCE[:10]} ==")
    q = """query($after: Cursor, $tid: ID!, $since: String!) {
      allSeries(first: 50, after: $after,
                filter: { titleId: $tid, startTimeScheduled: { gte: $since } }) {
        totalCount
        pageInfo { hasNextPage endCursor }
        edges { node { id startTimeScheduled tournament { name } teams { baseInfo { name } } } }
      } }"""
    series, after = [], None
    for _ in range(MAX_PAGES):
        res = gql(CENTRAL, q, {"after": after, "tid": title_id, "since": SINCE})
        if res.get("errors"):
            print("allSeries query failed:", errors(res))
            break
        block = res["data"]["allSeries"]
        series += [e["node"] for e in block["edges"]]
        if not block["pageInfo"]["hasNextPage"]:
            break
        after = block["pageInfo"]["endCursor"]
        time.sleep(1)
    print(f"  series found: {len(series)}")
    by_t = defaultdict(list)
    for s in series:
        by_t[(s.get("tournament") or {}).get("name") or "?"].append(s["startTimeScheduled"][:10])
    for name, dates in sorted(by_t.items(), key=lambda kv: min(kv[1])):
        print(f"  {len(dates):4d}  {min(dates)} .. {max(dates)}  {name}")

    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        have = {r["series_id"] for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
        new = [s for s in series if s["id"] not in have]
        print(f"\n  already in the hackathon repo: {len(series) - len(new)}; NEW series: {len(new)}")
        new_t = defaultdict(int)
        for s in new:
            new_t[(s.get("tournament") or {}).get("name") or "?"] += 1
        for name, n in sorted(new_t.items(), key=lambda kv: -kv[1])[:40]:
            print(f"    {n:4d}  {name}")

    print("\n== 3. Series State: does one recent finished series load? ==")
    sample = sorted(series, key=lambda s: s["startTimeScheduled"])[-30:]
    qs = """query($id: ID!) { seriesState(id: $id) {
      id started finished games { id finished map { name } teams { name won } } } }"""
    ok = None
    for s in reversed(sample):
        res = gql(STATE, qs, {"id": s["id"]})
        if not res.get("errors") and res.get("data", {}).get("seriesState", {}) and res["data"]["seriesState"].get("finished"):
            ok = res["data"]["seriesState"]
            break
        time.sleep(1)
    if ok:
        maps = [g.get("map", {}).get("name") for g in ok.get("games") or []]
        print(f"  series {ok['id']} loaded, maps: {maps}")
    else:
        print("  could not load a finished series:", errors(res) if sample else "no series to try")

    print("\n== 4. Series State schema: which detailed fields exist? ==")
    res = gql(STATE, "{ __schema { types { name kind fields { name } } } }")
    if res.get("errors"):
        print("  introspection failed:", errors(res))
        return
    keywords = ("position", "inventory", "loadout", "ability", "abilities", "segment", "round", "money",
                "weaponKills", "statusEffects", "clock")
    for t in sorted(res["data"]["__schema"]["types"], key=lambda t: t["name"]):
        if t["name"].startswith("__") or not t.get("fields"):
            continue
        if "valorant" not in t["name"].lower() and not any(k in t["name"].lower() for k in ("segment", "player", "game")):
            continue
        hits = [f["name"] for f in t["fields"] if any(k.lower() in f["name"].lower() for k in keywords)]
        if hits:
            print(f"  {t['name']}: {', '.join(sorted(hits))}")


if __name__ == "__main__":
    if not KEY:
        sys.exit("Set the GRID_API_KEY environment variable first (see the top of this file).")
    console = sys.stdout
    print(f"Working... the report will be saved to {os.path.abspath(REPORT)}", file=console)
    with open(REPORT, "w", encoding="utf-8") as fh:
        sys.stdout = fh
        try:
            main()
        finally:
            sys.stdout = console
    print(f"Done: {os.path.abspath(REPORT)}", file=console)
