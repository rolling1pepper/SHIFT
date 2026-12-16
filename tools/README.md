# tools/

| Script | What it does |
|---|---|
| `build_site.py` | Builds the web app into `web/dist` and checks that it holds only aggregates. The only way to build what may be published. |
| `check_no_data.py` | Scans the whole git history for licensed data (event feeds, extracts, `derived/`). Run before every push. |
| `doc_numbers.py` | Checks every marked number in `README.md`, `docs/METHOD.md` and `AI_SHOWCASE.md` against the pipeline's output; `--write` updates them. |
| `sensitivity.py` | Scores every kind of claim again with other split points and pulls (`derived/sensitivity.json`, several minutes). |
| `smoke_site.mjs` | Opens every team, map and screen of a running site in headless Chrome and reports errors and broken text; `--phone` uses a 390 px screen. |
| `grid_check.py`, `grid_check2.py` | Check what a GRID Open Access key can see (not used by the app). |

```
python tools/build_site.py
python tools/check_no_data.py
python tools/doc_numbers.py           # after every `python -m pipeline export`
python tools/sensitivity.py           # then doc_numbers again
node tools/smoke_site.mjs http://localhost:5173/ [--teams N] [--team id] [--phone]
```

## GRID Open Access checks

Both scripts read the key from the `GRID_API_KEY` environment variable and never print it. Standard library only.
Reports are written as UTF-8 files in the current folder (git-ignored: `grid_report*.txt`).

```
# Windows PowerShell
$env:GRID_API_KEY="your-key"
python tools/grid_check.py ..\stl-hackathon-2026-grid-starter\val\series.csv    # -> grid_report.txt
python tools/grid_check2.py ..\stl-hackathon-2026-grid-starter\val\series.csv   # -> grid_report2.txt (5-8 min)
```

- `grid_check.py`: titles, list of VALORANT series since 2024 (stops at the rate limit), one Series State load, schema
  fields containing position/inventory/segments. Result so far: see docs/DATA.md §3.
- `grid_check2.py`: series per month 2024–2026 with tournament names, whether the hackathon repo's own series are
  reachable with the key, full field lists of VALORANT types, root queries (e.g. Loopfeed). Waits and retries on the
  rate limit.
