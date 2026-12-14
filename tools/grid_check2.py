"""Second check of Riot Games Open Access (GRID) for VALORANT, gentler on the rate limit.

Answers three questions:
  1. Which months 2024-2026 have VALORANT series, and which tournaments (Game Changers? VCT 2026?)
  2. Are the hackathon repo's own series (VCT 2025, Game Changers 2025-26) reachable with this key?
  3. Exactly which per-round (segment) fields exist, and what root queries exist (e.g. Loopfeed)?

The key is read from GRID_API_KEY and never printed. Standard library only.
Run:  python grid_check2.py path\\to\\stl-hackathon-2026-grid-starter\\val\\series.csv
The report is written to grid_report2.txt (UTF-8). Expect about 5-8 minutes because of pauses.
"""
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from collections import Counter

CENTRAL = "https://api-op.grid.gg/central-data/graphql"
STATE = "https://api-op.grid.gg/live-data-feed/series-state/graphql"
KEY = os.environ.get("GRID_API_KEY", "").strip()
TITLE_ID = os.environ.get("GRID_TITLE_ID", "6")
PAUSE = 2.5
REPORT = "grid_report2.txt"


def gql(url, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-api-key": KEY})
    res = None
    for attempt in range(6):
        time.sleep(PAUSE)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            res = {"errors": [{"message": f"HTTP {e.code}"}]}
            if e.code != 429:
                return res
        except urllib.error.URLError as e:
            return {"errors": [{"message": f"network error: {e.reason}"}]}
        msg = " ".join(x.get("message", "") for x in res.get("errors", []) or []).lower()
        if "rate limit" in msg or "http 429" in msg:
            wait = 30 * (attempt + 1)
            print(f"  (rate limited, waiting {wait} s)", file=sys.__stdout__, flush=True)
            time.sleep(wait)
            continue
        return res
    return res


def errors(res):
    return "; ".join(e.get("message", "?") for e in (res or {}).get("errors", []) or [])


def base_name(t):
    return (t or "?").split(" (")[0]


def months():
    for y in (2024, 2025, 2026):
        for m in range(1, 13):
            a = f"{y}-{m:02d}-01T00:00:00Z"
            b = f"{y + (m == 12)}-{(m % 12) + 1:02d}-01T00:00:00Z"
            yield f"{y}-{m:02d}", a, b


def coverage():
    print("== 1. VALORANT series per month (tournament names from up to 50 series per month) ==")
    q = """query($tid: ID!, $a: String!, $b: String!) {
      allSeries(first: 50, filter: { titleId: $tid, startTimeScheduled: { gte: $a, lte: $b } }) {
        totalCount edges { node { tournament { name } } } } }"""
    for label, a, b in months():
        res = gql(CENTRAL, q, {"tid": TITLE_ID, "a": a, "b": b})
        if res.get("errors"):
            print(f"  {label}: failed: {errors(res)}")
            continue
        block = res["data"]["allSeries"]
        names = Counter(base_name((e["node"].get("tournament") or {}).get("name")) for e in block["edges"])
        shown = ", ".join(f"{n} ({c})" for n, c in names.most_common(6))
        print(f"  {label}: {block['totalCount']:4d} series | {shown}", flush=True)


def repo_probe(path):
    print("\n== 2. Can this key reach the hackathon repo's own series? ==")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    random.seed(7)
    vct = [r for r in rows if "Game Changers" not in r["event"]]
    gc = [r for r in rows if "Game Changers" in r["event"]]
    sample = random.sample(vct, min(8, len(vct))) + random.sample(gc, min(8, len(gc)))
    qc = 'query($id: ID!) { series(id: $id) { id startTimeScheduled tournament { name } } }'
    qs = 'query($id: ID!) { seriesState(id: $id) { id finished games { id } } }'
    for r in sample:
        c = gql(CENTRAL, qc, {"id": r["series_id"]})
        s = gql(STATE, qs, {"id": r["series_id"]})
        c_ok = bool((c.get("data") or {}).get("series"))
        st = (s.get("data") or {}).get("seriesState")
        s_ok = bool(st) and st.get("finished")
        print(f"  {r['series_id']}  {r['event'][:45]:45s} central={'yes' if c_ok else 'no'}"
              f"  state={'yes, ' + str(len(st.get('games') or [])) + ' maps' if s_ok else 'no (' + (errors(s) or 'empty') + ')'}",
              flush=True)


def schema():
    print("\n== 3. Schema details ==")
    intro = "{ __schema { queryType { fields { name args { name } } } types { name kind fields { name type { name kind ofType { name kind } } } } } }"
    for label, url in (("Central Data", CENTRAL), ("Series State", STATE)):
        res = gql(url, intro)
        if res.get("errors"):
            print(f"  {label}: introspection failed: {errors(res)}")
            continue
        sch = res["data"]["__schema"]
        roots = [f"{f['name']}({', '.join(a['name'] for a in f['args'])})" for f in sch["queryType"]["fields"]]
        print(f"  {label} root queries: {'; '.join(roots)}")
        if label != "Series State":
            continue
        want = ("Valorant",)
        for t in sorted(sch["types"], key=lambda t: t["name"]):
            if not t.get("fields") or not any(w in t["name"] for w in want):
                continue
            def tname(ty):
                return ty.get("name") or (ty.get("ofType") or {}).get("name") or "?"
            fields = ", ".join(f"{f['name']}:{tname(f['type'])}" for f in t["fields"])
            print(f"\n  {t['name']}:\n    {fields}")


def main():
    coverage()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        repo_probe(sys.argv[1])
    else:
        print("\n== 2. skipped (pass the path to val/series.csv to run it) ==")
    schema()


if __name__ == "__main__":
    if not KEY:
        sys.exit("Set the GRID_API_KEY environment variable first.")
    console = sys.stdout
    print(f"Working (about 5-8 minutes)... report: {os.path.abspath(REPORT)}", file=console, flush=True)
    with open(REPORT, "w", encoding="utf-8") as fh:
        sys.stdout = fh
        try:
            main()
        finally:
            sys.stdout = console
    print(f"Done: {os.path.abspath(REPORT)}", file=console)
