# SHIFT — honest VALORANT scouting

SHIFT tells a coach how readable an opponent is — where their defensive utility will be, what their early attack
utility gives away, and how their Operator changes their tempo — and only shows conclusions that held up on matches the
model had not seen.

Entry to **Sky's The Limit 2026 — Cloud9 x JetBrains Hackathon**, Category 1 (VALORANT / Game Changers).
Built in PyCharm. Status: research done (`docs/FINDINGS.md`), product in development.

## Setup
1. Clone the hackathon data **next to** this repo (never inside it, never commit it):
   ```
   hackathon/
   ├── stl-hackathon-2026-grid-starter/   ← data (licensed, not in this repo)
   └── shift/                             ← this repo
   ```
   `git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git`
2. Python 3.11+: `pip install -r requirements.txt`
3. Optional: set `STL_DATA_DIR` if the data lives elsewhere (see `.env.example`).

## Run the pipeline
```
python analysis/fetch_callouts.py --out derived/maps.json   # map callouts, once
python -m pipeline all                                      # ~4 min: feeds -> rounds -> aggregate JSON in derived/web
```
Tests (synthetic data only): `pip install -r requirements-dev.txt`, then `python -m pytest`.

The exported JSON holds aggregates only: rounds and casts counted per callout zone, and a 3 m heatmap grid published
only where a player used the ability in at least 3 matches. `pipeline/export.py` writes only fields on an explicit allowlist and rejects match
ids and timestamps. `tools/check_no_data.py` scans the whole git history for data files and feed content.

## Run the web app
Needs Node.js 22+ and the files in `derived/web` from the pipeline (or set `SHIFT_WEB_DATA` to their folder).
```
cd web
npm install
npm run dev      # or: npm run build, npm test
```
The app opens with an overview: the strongest read on the opponent with its evidence, more reads from every screen, and how often each kind
of claim came true. For Cloud9 GC it finds that all of Cypher's gadgets start on the C side of Haven in 30 of 35 rounds, against 41% for
other teams.

The utility map opens with every repeated placeable on one floor plan (our own icons, a ring for the
share of rounds); a click opens one ability by zone, and a 3 m grid shows finer positions. Choose an opponent, map, side, time, player, patch or composition;
numbers are always "k of n rounds" with the number of matches. The floor plans are our own:
`pipeline/floor.py` traces them from where players stood, summed over matches, and no official map art is used. Spots seen in fewer than 3 matches are left out of the list of habits.

The next screen is the predictability index: which defenders repeat their setups more or less often than others on the same
ability and map, each player's usual setup with the chance to see it again, and how often such claims came true on later
matches. Method and numbers: `docs/FINDINGS.md`, section 4.

Then come attack tells: which site a team's early utility points to, weighed against what all other teams do after
the same cue. Over 1,428 cues we promised 68% and it happened in 68% of later rounds; the usual split gives 45%.

The last screen is the Operator: how often the opponent has it, who holds it, where they stand at 10–40 s, where the weapon goes
when the holder dies or survives, and what it changes in a round on average.

## Reproduce the research
See `analysis/README.md`. Short version:
```
python analysis/extract_rounds.py --out derived/rounds
python analysis/extract_buys.py   --out derived/buys.json
python analysis/fetch_callouts.py --out derived/maps.json
python analysis/tells.py derived/rounds
python analysis/shift_setups.py derived/rounds derived/maps.json
```
Everything in `derived/` is built from licensed data and is git-ignored.

## Data and credits
- Match data: GRID / Riot Games via the hackathon data repository (proprietary, hackathon-only license; not included).
- Map callouts: community API valorant-api.com.
- SHIFT is not endorsed by Riot Games, Cloud9, GRID or JetBrains. VALORANT is a trademark of Riot Games, Inc.

## License
Code: MIT (see `LICENSE`). The data is not covered and not included.
