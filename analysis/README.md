# analysis/ — research scripts behind docs/FINDINGS.md

These are research scripts, not the product. They are kept so results can be reproduced and their logic reused in the
pipeline. All outputs are derived from licensed data: write them to `derived/` (git-ignored). Run from the repo root.
Timings are for 2 CPU cores.

| Step | Command | Time | Output / FINDINGS section |
|---|---|---|---|
| Extract rounds | `python analysis/extract_rounds.py --out derived/rounds` (`--limit 5` to test) | ~15 min | one JSON per series: rounds, casts, kills, plants, sniper tracks, position snapshots |
| Extract buys | `python analysis/extract_buys.py --out derived/buys.json` | ~5 min | per round: team loadout value, each player's primary weapon |
| Callouts | `python analysis/fetch_callouts.py --out derived/maps.json` | seconds | valorant-api.com map metadata |
| Callout check | `python analysis/callouts_check.py derived/rounds derived/maps.json` | ~1 min | §7 |
| Attack/defense tells | `python analysis/tells.py derived/rounds` | ~3 min | §1, §2, §3 |
| SHIFT setups | `python analysis/shift_setups.py derived/rounds derived/maps.json [exact\|overlap]` | ~2 min | §4 |
| Operator profile | `python analysis/op_profile.py derived/rounds` | ~1 min | §5 |
| Operator stability | `python analysis/op_stability.py derived/rounds` | ~1 min | §5 |
| Operator spots | `python analysis/op_spots.py derived/rounds` | ~1 min | §5 |
| Team Op effect | `python analysis/team_op.py derived/rounds derived/buys.json [10]` | ~3 min | §6 |
| Robustness | `python analysis/robustness.py derived/rounds derived/maps.json` | ~1 min | §4, §5: random splits, ability/map-adjusted predictability |
| Predictability, product definition | `python -m pipeline extract`, then `python analysis/predictability.py` | ~1 min | §4: raw and adjusted reliability with pipeline zones and all placeable abilities |
| Position check | `python analysis/position_check.py ../stl-hackathon-2026-grid-starter 2934509` | ~10 s | §7 |

`common.py`: loading extracted rounds, clustering plant spots into sites per map (k = 3 on Haven/Lotus, else 2),
nearest site.

## Known limitations (fix when moving logic into the pipeline)
- Sites come from k-means on plant positions; zones from nearest callout point (Voronoi). Both are approximate.
- Ability position = caster position. Landing is not inferred (could use damage events / supplement aim + velocity).
- Defense "stack" = defenders within 25 m of a site centre at 30 s — crude.
- Team membership per series is inferred from casts/kills.
- Buy-phase cast times are approximate (t = time since freeze start − 30 s).
- Scripts favour clarity over speed and have no tests.
