# tools/ — check what a Riot Games Open Access (GRID) key can see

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
