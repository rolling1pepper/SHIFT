# Data notes

## 1. Hackathon GRID data (main source)
Repo: https://github.com/cloud9esports/stl-hackathon-2026-grid-starter — clone **next to** this project.
Read its `README.md` (format, recipes, caveats) and data usage rules before writing data code.

- `val/` 857 series: VCT Americas 2025 (106), VALORANT Masters 2025 (24), Game Changers 2025 (418) and 2026 (309).
  `lol/` 745 series. One series = `events_{seriesId}_grid.jsonl.zst` (zstd JSON Lines, one envelope per line).
- `val-ability-supplements/{seriesId}.jsonl.zst`: per ability cast — caster 3D position, aim direction, velocity,
  interpolated from ~5 Hz movement samples; join on `grid_event_id` = GRID `events[].id`. Has a `quality` flag.
- `meta/*.csv`: teams, players, tournaments, characters, games (`session_valid`!), rosters. Use them to choose series
  without opening feeds. Cloud9 appears as `Cloud9` (VCT), `Cloud9 GC` (Game Changers), `Cloud9 Kia` (LCS).
- Read in Python with `zstandard.open(path, "rt", encoding="utf-8")` (or `compression.zstd` on Python 3.14+), line by
  line. Uncompressed VALORANT is ~160 GB — never decompress everything.

### Facts we rely on (verified)
- Envelope: `occurredAt`, `events[]`. Event: `type` = `{actor.type}-{action}-{target.type}`, `actor`, `target`,
  `seriesState` (partial unless `includesFullState`), deltas.
- Round boundaries: `round-started-freezetime` (full state) → `round-ended-freezetime` (full state; **inventory of every
  player = the buy**, team `loadoutValue`) → … → `team-won-round`. We use buy-phase end as t = 0.
- **Every event's `seriesState` carries positions of (almost) all 10 players** → a position stream at event
  frequency (median gap ~1 s, p90 ~4.5–6.6 s). Accuracy vs supplement: median 0.9 m, p90 4.3 m.
- `player-used-ability`: `target.id` = ability id (e.g. `trapwire`, `turret`, `alarmbot`, `spycam`, `nanoswarm`,
  `cyber-cage`, `trademark`, `sonic-sensor`, `razorvine`, `shear`, `poison-cloud`, `recon-bolt`, …). Actor state gives
  the **caster** position — not where the utility landed.
- `player-killed-player`: weapon from `actor.stateDelta.round.weaponKills` keys (`operator`, `outlaw`, `vandal`, …).
- `player-damaged-player`: `damageDealtSources[].source.name` includes abilities (hot-hands, nanoswarm, snake-bite,
  shock-bolt, paint-shells, trapwire, turret) — usable to infer where damaging utility landed (victim positions).
- `player-completed-plantBomb`: planter position → site (clustered per map; plants happen in ~67% of rounds).
- VALORANT feeds have **no** item pick-up or drop events. Operator possession comes from player inventories in the full states
  of `round-ended-freezetime` (start of the round) and `game-ended-round` (end): dead players hold nothing there.
- Buy-phase casts happen before t = 0; our extractor stores them with `buy=True` and an approximate negative t.

### Gotchas
- Substitutes stay in the team's player list with `participationStatus = inactive`: skip them, or compositions get 6–7
  agents (884 team-rounds). 11 rounds were restarted after a stoppage and appear twice: keep the last attempt. The
  pipeline does both (40,623 rounds); the research scripts do not (40,635).
- "X Site" callout points can be 13–19 m from the real plant spot (Pearl, Sunset). The pipeline moves them to the centre
  of the plants: plants inside a Site zone go from 9% to 90% on Pearl and from 8% to 82% on Sunset.
- Checked against the official minimaps (Dec 15, locally, using the API's minimap transform; the images are not in the
  repo): 96–100% of our traced floor lies on the drawn map on every map. Nearest-on-foot zones alone gave up to 61% of
  a plant area to a neighbouring callout (A Hut on Lotus, B Rafters on Split, B Boba on Sunset), so the floor where
  the spike is planted now always belongs to its site.
- Partial `seriesState`: missing ≠ deleted. Removals are explicit `!` events.
- `meta/games.csv` `session_valid=False` rows (98 VALORANT game rows): exclude. Three files contain two feed sessions.
- VCT Americas 2025 positions are **1 Hz** (5 Hz elsewhere) — supplement interpolation is less precise there.
- Small samples per team (median ~19–26 relevant rounds per team-map). Always show n and validate on later matches.
- Windows: always open files with `encoding="utf-8"`; console is cp1251 (non-ASCII tournament names crash `print`).

## 2. Map callouts (enrichment) — valorant-api.com
`analysis/fetch_callouts.py` downloads `https://valorant-api.com/v1/maps` (community API of public game metadata).
Each map has ~20–28 callout points (`superRegionName` A/B/C/Mid…, `regionName` e.g. "Main", "Rafters") with world
`location.x/y` in **the same coordinate system as GRID**. Nearest-point lookup = Voronoi zones (approximate). Also has
minimap transform (`xMultiplier`, `yMultiplier`, `xScalarToAdd`, `yScalarToAdd`) for drawing on minimap images —
minimap art is a Riot asset: check Riot's developer policy before using it. Credit the source in the README.

## 3. Riot Games Open Access (GRID) — evaluated, not used in the MVP
- Free self-serve API key (students, hobbyists, early-stage projects); no betting use; follow its terms separately from
  the hackathon data license. Key goes in the `GRID_API_KEY` env variable — never in code, chat or git.
- Endpoints: Central Data `https://api-op.grid.gg/central-data/graphql`, Series State
  `https://api-op.grid.gg/live-data-feed/series-state/graphql`, header `x-api-key`. VALORANT `titleId` = 6.
- GRID help center: Open Access = Central Data + Series State only (no Series Events websocket, no File Download).
- `tools/grid_check.py` (Dec 14): key works; 950 VALORANT series listed before the rate limit, all Jan–Apr 2024
  (Challengers 2024 in many regions, VCT Kickoff 2024 Americas/EMEA/Pacific, Masters Madrid, start of VCT Americas
  Stage 1 2024); none overlap the hackathon repo. A 2024 series loaded (3 maps). Schema: player position / inventory /
  money exist at game level (a snapshot), per-round (segment) types show only kill stats by weapon (keyword-filtered).
- GRID Open Access (checked Dec 14, 2026): ~6,700 VALORANT series Jan 2024–Dec 2026 visible (VCT all regions incl. 2026, Masters, Champions, Challengers, GC Championship). Hackathon-repo VCT series are reachable; regional Game Changers series return "Requester forbidden". Only Central Data + Series State (snapshot state; per-round level shows only weaponKills); no event stream, so no utility or position timelines. Full schema introspection is blocked by GRID. Decision: not used in the MVP; mention as a future live-data source.

## 4. Sources we do NOT use
- **VLR.gg** (and community scrapers/APIs built on it): its Terms prohibit systematically retrieving data to build a
  collection and automated data mining without written permission → conflicts with the hackathon rule to follow
  third-party terms.
- **Riot's official VALORANT API**: no pro-match telemetry; production keys + player opt-in (RSO) required; Riot
  excludes scouting tools without opt-in.
- RIB.gg (shut down), OP.GG replays (only your own replay files).
