# SHIFT — honest VALORANT scouting

SHIFT tells a coach how readable an opponent is — where their defensive utility will be, what their early attack
utility gives away, and how their Operator changes their tempo — and only shows conclusions that held up on matches the
model had not seen.

Entry to **Sky's The Limit 2026 — Cloud9 x JetBrains Hackathon**, Category 1 (VALORANT / Game Changers).

[![checks](https://github.com/rolling1pepper/SHIFT/actions/workflows/ci.yml/badge.svg)](https://github.com/rolling1pepper/SHIFT/actions/workflows/ci.yml)

## For judges: three minutes
- **Live demo:** https://rolling1pepper.github.io/SHIFT/ (a static site, aggregates only; it opens on Cloud9 GC).
- **Demo video:** link in the Devpost submission.
- **The Cloud9 insight:** the Overview screen. Method, evidence and why it is not the Haven read we first had:
  [docs/METHOD.md](docs/METHOD.md#the-cloud9-insight).
- **Can the numbers be trusted?** Each kind of claim is made on earlier matches and scored on later ones. The bottom of
  the Overview shows the result. The write-up also scores the choice of each team's headline read and repeats everything with
  other settings: [docs/METHOD.md](docs/METHOD.md#does-it-hold).
- **How it was built:** in PyCharm, with an AI pair whose every number had to be proven: [AI_SHOWCASE.md](AI_SHOWCASE.md).
- **Every measurement**, including the ideas that failed: [docs/FINDINGS.md](docs/FINDINGS.md).

![The overview: the strongest read on Cloud9 GC, its evidence match by match, and the setup on our own floor plan](docs/img/overview.png)

## What a coach sees
Pick a **team** and a **map** on the yellow sign; every screen follows them. Every number is "k of n rounds" with the number
of matches, and every read says whether it came true on later matches.

- **Overview** — the strongest read on the team, the evidence match by match, what to do about it, more reads from every
  screen, and how often each kind of read came true. For Cloud9 GC: on Lotus every Viper gadget starts on the B side in
  <!--n:c9.lotus.k-->33 of <!--n:c9.lotus.n-->47 defense rounds, against <!--n:c9.lotus.others-->15% for other teams; not yet
  confirmed on later matches ([why it is not Haven](docs/METHOD.md#why-the-headline-is-not-haven)).
- **Utility map** — every repeated placeable on one floor plan, as signs that fill up with the share of rounds; one ability by
  zone; a 3 m grid. Filters: side, time in the round, player, patch, composition.
- **Predictability** — which defenders repeat their setup more or less often than other players on the same ability and map,
  and each player's usual setup with the chance to see it again.
- **Attack tells** — which site early utility points to, weighed against what every other team does after the same cue.
  Over <!--n:tells.tested-->1,397 cues we promised <!--n:tells.promised-->67% and it happened in <!--n:tells.happened-->68% of
  later rounds; the usual split gives <!--n:tells.usual-->44%.
- **Operator** — how often they have it, who holds it, where they stand at 10–40 s, where the weapon goes, what it changes.

| Utility map | Predictability |
|---|---|
| ![Utility map](docs/img/utility-map.png) | ![Predictability](docs/img/predictability.png) |
| **Attack tells** | **Operator** |
| ![Attack tells](docs/img/attack-tells.png) | ![Operator](docs/img/operator.png) |

Made for coaches, not analysts:
- **Plain words.** Dotted terms ("careful estimate", "promised", "happened") explain themselves on hover or focus.
- **No dead ends.** Where the data cannot say anything, the note says so and offers one-click ways out (all players, the
  whole round, another map).
- **Follow the jump.** A click on a sign opens that ability by zone and lights up the place it stands for.
- **Share and print.** Copy a link that keeps every choice, save a read or a map as a picture for the team chat, or print a
  screen as an A4 scouting card.
- **Keys.** `1`–`5` screens, `/` team, `M` map, `L` link, `P` print, `?` all keys.
- Our own floor plans, traced from where players stood (`pipeline/floor.py`); no official map art. A zone is the floor one
  reaches first on foot from its callout, so zone borders stop at walls; the floor where the spike is planted belongs to its
  site. Nothing seen in fewer than 3 matches is exported.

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

The exported JSON holds aggregates only. Every place, habit and 3 m heatmap cell needs at least 3 matches behind it, also inside a
patch or composition filter; smaller counts never leave the pipeline. `pipeline/export.py` writes only fields on an explicit allowlist and rejects match
ids and timestamps. `tools/check_no_data.py` scans the whole git history for data files and feed content.

## Run the web app
Needs Node.js 22+ and the files in `derived/web` from the pipeline (or set `SHIFT_WEB_DATA` to their folder).
```
cd web
npm install
npm run dev      # or: npm run build, npm test
```

Check the site the way a judge would: with the app running, `node tools/smoke_site.mjs http://localhost:5173/` opens every
team, every map it played and every screen in a headless Chrome or Edge, and reports exceptions, console errors, broken text
("NaN", "undefined") and empty screens; `--phone` does the same on a 390 px screen and reports anything wider than it.

Numbers in this README, `docs/METHOD.md` and `AI_SHOWCASE.md` are checked against the pipeline: `python tools/doc_numbers.py`
(`--write` puts the current ones in). `python tools/sensitivity.py` scores every kind of claim again with other settings.

## Build the public site
`python tools/build_site.py` builds `web/dist` and then checks every file: only expected files and fields, no match ids or
timestamps, nothing from fewer than 3 matches. A build that fails is deleted. The script publishes nothing.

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

## Built with
- **PyCharm** (JetBrains) for all of it: the Python pipeline and its tests (pytest runner), the TypeScript web app, the
  research scripts, git. The project settings are committed in `.idea/` (personal files excluded).
- How the work with an AI assistant was organised and checked: [AI_SHOWCASE.md](AI_SHOWCASE.md).
- Python 3 with NumPy, SciPy, scikit-learn and zstandard; Vite, TypeScript and Vitest, no UI framework; the Overpass typeface.
- GitHub Actions runs the tests, the web build and the data scan on every push.

## Data and credits
- Match data: GRID / Riot Games via the hackathon data repository (proprietary, hackathon-only license; not included).
- Map callouts: community API valorant-api.com.
- SHIFT is not endorsed by Riot Games, Cloud9, GRID or JetBrains. VALORANT is a trademark of Riot Games, Inc.

## License
Code: MIT (see `LICENSE`). The data is not covered and not included.
