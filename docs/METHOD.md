# How SHIFT works

SHIFT is a scouting tool for VALORANT coaches. It answers one question: **what can you really know about this opponent before the
round starts?** Every claim in it was learned from earlier matches and scored on later ones.

## The problem

Scouting tools count: "they did it in k of n rounds". Count hundreds of patterns, show the most striking ones, and you mostly show luck.
We measured it. Attack patterns that held in 86% of rounds in a team's earlier matches came true in 64% of the later ones. A coach who
plans for 86% prepares for the wrong thing.

## Data

857 VALORANT series from the hackathon data set (VCT Americas 2025, Masters 2025, Game Changers 2025 and 2026), of which <!--n:data.matches-->817 are
usable: <!--n:data.maps-->1,983 valid maps and <!--n:data.rounds-->40,623 rounds of <!--n:data.teams-->160 teams. We use ability casts, kills, plants, inventories and player positions. Sessions GRID marks as invalid,
substitutes and restarted rounds are removed.

- **Zones.** A position belongs to the callout one reaches first on foot over the floor plan, so a zone never reaches through a wall.
  "A Site" style callouts are moved to where the spike is really planted. Callouts are public points, not areas: the borders are ours.
- **Floor plans** are our own: the outline of every place where players stood, summed over matches. No official map art.
- **Setup** = every placeable ability a defender used in the buy phase or the first 5 seconds.

## How a claim is made

1. **Learn** from the first 60% of a team's or player's matches. Whole matches are split, never rounds of one match.
2. **Compare** with a fair baseline: other players on the same ability and map, other teams after the same cue, or the team's own habit.
3. **Be careful.** Small samples are pulled toward that baseline. How strongly is also decided on the earlier matches.
4. **Score** the claim on the remaining 40%, and show that result next to it: confirmed, unclear, not confirmed or not yet confirmed (too few later rounds).

The numbers on screen then use all matches. Nothing seen in fewer than 3 matches is exported.

## Does it hold?

| Claim | Tested | Promised | Happened | Without the claim |
|---|---|---|---|---|
| Early utility gives the site away | <!--n:tells.tested-->1,397 | <!--n:tells.promised-->67% | <!--n:tells.happened-->68% | <!--n:tells.usual-->44%, the team's usual share |
| A player's usual setup comes back | <!--n:usual.tested-->516 | <!--n:usual.promised-->57% | <!--n:usual.happened-->56% | – |
| Every gadget starts on one side | <!--n:side.tested-->53 | <!--n:side.promised-->65% | <!--n:side.happened-->62% | <!--n:side.others-->44%, other teams |
| The one read a team leads with | <!--n:head.tested-->40 | <!--n:head.promised-->64% | <!--n:head.happened-->61% | <!--n:head.others-->41%, other teams |
| Who holds the Operator | <!--n:holders.tested-->316 | <!--n:holders.promised-->28% | <!--n:holders.happened-->30% | 20%, one of five |
| How often they have the Operator | <!--n:buys.tested-->466 | <!--n:buys.promised-->19% | <!--n:buys.happened-->21% | <!--n:buys.others-->19%, other teams |

"The one read a team leads with" checks the choice of the headline itself. Picking the most striking read of each team is a
selection of its own, so we repeated it on early matches only: for every team the one-sided read with the largest lift over other
teams, scored on its later matches. It still came true about as often as promised, and above other teams for
<!--n:head.above-->35 of <!--n:head.tested-->40 teams. The rule was written down before the result was seen.

A player who repeats setups more or less than others keeps doing so: <!--n:index.held-->179 of <!--n:index.tested-->228 differences
(<!--n:index.share-->79%) pointed the same way later.

Every number above, and every marked number in this file and the README, is checked against the pipeline's output by
`tools/doc_numbers.py`.

## Does it depend on our settings?

Two settings could flatter the track records: where matches are split into earlier and later (60/40), and how strongly small
samples are pulled toward the baseline (fitted on early matches). `tools/sensitivity.py` scores every claim again with a 50/50 and a
70/30 split, and with the pull forced to half and to double the fitted one. The variants and the test were fixed before we ran it:
a variant holds if promised and happened differ by at most 5 points for every kind of claim.

| Promised → happened | 60/40, fitted | 50/50 | 70/30 | pull × ½ | pull × 2 |
|---|---|---|---|---|---|
| Early utility gives the site away | <!--n:sens.base.tells.promised-->67% → <!--n:sens.base.tells.happened-->68% | <!--n:sens.split50.tells.promised-->68% → <!--n:sens.split50.tells.happened-->67% | <!--n:sens.split70.tells.promised-->68% → <!--n:sens.split70.tells.happened-->68% | <!--n:sens.pull_half.tells.promised-->68% → <!--n:sens.pull_half.tells.happened-->68% | <!--n:sens.pull_double.tells.promised-->67% → <!--n:sens.pull_double.tells.happened-->67% |
| A player's usual setup comes back | <!--n:sens.base.usual.promised-->57% → <!--n:sens.base.usual.happened-->56% | <!--n:sens.split50.usual.promised-->60% → <!--n:sens.split50.usual.happened-->56% | <!--n:sens.split70.usual.promised-->58% → <!--n:sens.split70.usual.happened-->55% | <!--n:sens.pull_half.usual.promised-->59% → <!--n:sens.pull_half.usual.happened-->56% | <!--n:sens.pull_double.usual.promised-->55% → <!--n:sens.pull_double.usual.happened-->56% |
| Every gadget starts on one side | <!--n:sens.base.side.promised-->65% → <!--n:sens.base.side.happened-->62% | <!--n:sens.split50.side.promised-->66% → <!--n:sens.split50.side.happened-->60% | <!--n:sens.split70.side.promised-->61% → <!--n:sens.split70.side.happened-->56% | <!--n:sens.pull_half.side.promised-->68% → <!--n:sens.pull_half.side.happened-->61% | <!--n:sens.pull_double.side.promised-->59% → <!--n:sens.pull_double.side.happened-->56% |
| The one read a team leads with | <!--n:sens.base.headline.promised-->64% → <!--n:sens.base.headline.happened-->61% | <!--n:sens.split50.headline.promised-->64% → <!--n:sens.split50.headline.happened-->59% | <!--n:sens.split70.headline.promised-->58% → <!--n:sens.split70.headline.happened-->51% | <!--n:sens.pull_half.headline.promised-->65% → <!--n:sens.pull_half.headline.happened-->62% | <!--n:sens.pull_double.headline.promised-->56% → <!--n:sens.pull_double.headline.happened-->50% |
| Who holds the Operator | <!--n:sens.base.holders.promised-->28% → <!--n:sens.base.holders.happened-->30% | <!--n:sens.split50.holders.promised-->30% → <!--n:sens.split50.holders.happened-->30% | <!--n:sens.split70.holders.promised-->28% → <!--n:sens.split70.holders.happened-->28% | <!--n:sens.pull_half.holders.promised-->29% → <!--n:sens.pull_half.holders.happened-->30% | <!--n:sens.pull_double.holders.promised-->26% → <!--n:sens.pull_double.holders.happened-->30% |
| How often they have the Operator | <!--n:sens.base.buys.promised-->19% → <!--n:sens.base.buys.happened-->21% | <!--n:sens.split50.buys.promised-->19% → <!--n:sens.split50.buys.happened-->21% | <!--n:sens.split70.buys.promised-->20% → <!--n:sens.split70.buys.happened-->22% | <!--n:sens.pull_half.buys.promised-->19% → <!--n:sens.pull_half.buys.happened-->21% | <!--n:sens.pull_double.buys.promised-->19% → <!--n:sens.pull_double.buys.happened-->21% |
| Largest gap, points | <!--n:sens.base.gap-->2.8 | <!--n:sens.split50.gap-->5.9 | <!--n:sens.split70.gap-->7.1 | <!--n:sens.pull_half.gap-->6.6 | <!--n:sens.pull_double.gap-->6.0 |

Attack tells, usual setups and the Operator reads hold in every variant. **One-sided starts do not**: with other settings they
promise up to <!--n:sens.max_gap-->7.1 points more than happens, always in the same direction: the careful estimate shown for a
one-sided read may be a few points too high. These rows also rest on the fewest claims. We did not change the
settings after seeing this; the app keeps the ones fitted on early matches, and this is listed under Limits.

## What we left out

These ideas sounded good and failed the same test, so they are not in the app:

- defensive utility as a sign of where defenders stack;
- how one player reacts to a win or a loss;
- teams that bluff more than others;
- utility at one site as a sign of an attack on another;
- a sniper's favourite spot as a forecast, staying in place after a kill, dying after a flash.

We also corrected ourselves. Our first study said an Operator brings the defense's first fight forward by 1.8 seconds. It had dropped rounds
with early deaths; with every round it is <!--n:op.first-->1.3 seconds (95% interval <!--n:op.first_low-->0.5 to <!--n:op.first_high-->2.0).

## The Cloud9 insight

**On Lotus, Cloud9 GC start with every Viper gadget on the B side in <!--n:c9.lotus.k-->33 of <!--n:c9.lotus.n-->47 defense
rounds (<!--n:c9.lotus.share-->70%), over <!--n:c9.lotus.matches-->7 matches.** Other teams with Viper there do it in
<!--n:c9.lotus.others-->15%, and none of <!--n:c9.lotus.teams-->40 teams with enough rounds does it more often. Careful estimate for the
next round: <!--n:c9.lotus.chance-->54%.

**Not yet confirmed on later matches.** In Cloud9's earlier matches the pattern was not yet strong enough for a claim, so there was
nothing to score on the later ones. The app marks it "not yet confirmed".

Is the setup a mistake? Over all teams, no. With equal gadgets and money, a one-sided start wins about <!--n:side.there-->2 points
more rounds when the attack comes to the gadgets (95% interval <!--n:side.there_low-->0.3 to <!--n:side.there_high-->3.6), and when the
attack goes elsewhere the change (about −<!--n:side.elsewhere-->1) is within noise (<!--n:side.elsewhere_low-->2.8 points lower to
<!--n:side.elsewhere_high-->0.3 higher). It is a fair bet until the opponent knows. Then they choose the site. So: keep the setup, but
break it in some rounds.

The search was not aimed at Cloud9. It runs for every team and reports <!--n:side.cases-->65 such cases in <!--n:side.teams-->47 teams.

### Why the headline is not Haven

An earlier version led with Cypher on Haven: every gadget on the C side in 30 of 35 rounds, and 19 of 19 on later matches. It does not
survive a change of zones. We first gave each place to the callout one reaches first on foot. Checked against the official minimaps, that
gave up to 61% of a site's plant area to a neighbouring callout, so the floor where the spike is planted now belongs to its site. The
rule was chosen on those map checks over all teams, before we looked at Cloud9 again, and no track record above got clearly worse with it.

With it, the Cypher read is <!--n:c9.haven.k-->26 of <!--n:c9.haven.n-->35 (<!--n:c9.haven.share-->74%, other teams
<!--n:c9.haven.others-->37%) and the earlier matches no longer give a claim to test. The difference is one Trapwire at the door from B
Site to C Link: the player stands where the spike is planted on B, and GRID gives the player's position, not the device's. Which side it
belongs to cannot be told from these data, so a read that depends on it does not lead.

## Limits

- Positions are the caster's. For thrown devices the app says that the map shows the throw, not the landing spot.
- Zone borders are drawn by us, floor plans are flat, and a map with few matches has a rough outline.
- Attack tells count only rounds with a plant, and most of their signal comes from the map, not from the team.
- Teams with few matches get few claims. The app says so instead of guessing.
- "The opponent will choose the other site" is our reasoning, not a measurement.
- For one-sided starts, the strength of the pull was made more careful after we saw a first result that promised too much. With
  other split points or pulls their estimates promise up to <!--n:sens.max_gap-->7.1 points more than happens (see "Does it depend on our
  settings?"); read them as a few points optimistic.
- A read can hang on one device near a zone border, as the Haven read did. Placing devices by the aim of the cast is not done yet; if
  it is, its rule and settings will be fixed before looking at the results.

## Run it yourself

See the [README](../README.md). All measurements, intervals and the scripts behind them: [FINDINGS.md](FINDINGS.md). The calculations are in `pipeline/`,
the research scripts in `analysis/`. SHIFT is developed in PyCharm; the project settings are in `.idea/`.
