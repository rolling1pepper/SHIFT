# How SHIFT works

SHIFT is a scouting tool for VALORANT coaches. It answers one question: **what can you really know about this opponent before the
round starts?** Every claim in it was learned from earlier matches and scored on later ones.

## The problem

Scouting tools count: "they did it in k of n rounds". Count hundreds of patterns, show the most striking ones, and you mostly show luck.
We measured it. Attack patterns that held in 86% of rounds in a team's earlier matches came true in 64% of the later ones. A coach who
plans for 86% prepares for the wrong thing.

## Data

857 VALORANT series from the hackathon data set (VCT Americas 2025, Masters 2025, Game Changers 2025 and 2026), of which 817 are
usable: 1,983 valid maps and 40,623 rounds of 160 teams. We use ability casts, kills, plants, inventories and player positions. Sessions GRID marks as invalid,
substitutes and restarted rounds are removed.

- **Zones.** A position belongs to the callout one reaches first on foot over the floor plan, so a zone never reaches through a wall.
  "A Site" style callouts are moved to where the spike is really planted. Callouts are public points, not areas: the borders are ours.
- **Floor plans** are our own: the outline of every place where players stood, summed over matches. No official map art.
- **Setup** = every placeable ability a defender used in the buy phase or the first 5 seconds.

## How a claim is made

1. **Learn** from the first 60% of a team's or player's matches. Whole matches are split, never rounds of one match.
2. **Compare** with a fair baseline: other players on the same ability and map, other teams after the same cue, or the team's own habit.
3. **Be careful.** Small samples are pulled toward that baseline. How strongly is also decided on the earlier matches.
4. **Score** the claim on the remaining 40%, and show that result next to it: confirmed, unclear, not confirmed or not tested yet.

The numbers on screen then use all matches. Nothing seen in fewer than 3 matches is exported.

## Does it hold?

| Claim | Tested | Promised | Happened | Without the claim |
|---|---|---|---|---|
| Early utility gives the site away | 1,397 | 67% | 68% | 44%, the team's usual share |
| A player's usual setup comes back | 516 | 57% | 56% | – |
| Every gadget starts on one side | 53 | 65% | 62% | 44%, other teams |
| Who holds the Operator | 316 | 28% | 30% | 20%, one of five |
| How often they have the Operator | 466 | 19% | 21% | 19%, other teams |

A player who repeats setups more or less than others keeps doing so: 179 of 228 differences (79%) pointed the same way later.

## What we left out

These ideas sounded good and failed the same test, so they are not in the app:

- defensive utility as a sign of where defenders stack;
- how one player reacts to a win or a loss;
- teams that bluff more than others;
- utility at one site as a sign of an attack on another;
- a sniper's favourite spot as a forecast, staying in place after a kill, dying after a flash.

We also corrected ourselves. Our first study said an Operator brings the defense's first fight forward by 1.8 seconds. It had dropped rounds
with early deaths; with every round it is 1.3 seconds (95% interval 0.5 to 2.0).

## The Cloud9 insight

**On Haven, Cloud9 GC start with all of Cypher's gadgets on the C side in 30 of 35 defense rounds (86%).** Other teams do it in 41%, and none
of 66 teams with enough rounds does it more often. The first two matches gave a careful promise of 53%. It then happened in 19 of 19 rounds.

Is that a mistake? Over all teams, no. A one-sided start wins about 2 points more rounds when the attack comes to the gadgets and loses about 2 when it
goes elsewhere, with equal gadgets and money. It is a fair bet until the opponent knows. Then they choose the site. So: keep the setup, but break it
in some rounds.

The search was not aimed at Cloud9. It runs for every team and reports 71 such cases in 50 teams.

## Limits

- Positions are the caster's. For thrown devices the app says that the map shows the throw, not the landing spot.
- Zone borders are drawn by us, floor plans are flat, and a map with few matches has a rough outline.
- Attack tells count only rounds with a plant, and most of their signal comes from the map, not from the team.
- Teams with few matches get few claims. The app says so instead of guessing.
- "The opponent will choose the other site" is our reasoning, not a measurement.
- For one-sided starts, the strength of the pull was made more careful after we saw a first result that promised too much.

## Run it yourself

See the [README](../README.md). All measurements, intervals and the scripts behind them: [FINDINGS.md](FINDINGS.md). The calculations are in `pipeline/`,
the research scripts in `analysis/`. SHIFT is developed in PyCharm; the project settings are in `.idea/`.
