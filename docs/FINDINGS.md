# Findings — what the data supports (and what it doesn't)

All numbers come from the hackathon GRID data (857 VALORANT series: VCT Americas 2025 = 106, Masters 2025 = 24,
Game Changers 2025 = 418, Game Changers 2026 = 309).
After excluding invalid sessions: 1,983 games, 40,673 rounds extracted, 40,635 usable (known sides and buy-phase end). Scripts are in `analysis/`
(see `analysis/README.md`). Measured Dec 14, 2026.

> **Validity filter applied.** All numbers below exclude GRID sessions with `session_valid = False` (98 of 2,081 VALORANT
> game rows, 39 series, about 1,950 rounds). No Cloud9 game is affected. Compared with the first, unfiltered run the
> main conclusions hold. Two claims are weaker after a stricter check with random splits: the predictability index as a
> *personal* trait (§4: r = 0.80 raw, 0.55 adjusted) and Op kills per Op round (§5: not stable enough).

**Method used everywhere:** split each team's (or player's) matches chronologically by series (~60% earlier → learn,
~40% later → check). "Stable personal trait" = split-half reliability: correlate a player's metric over his
odd-numbered vs even-numbered matches. Baselines: the team's own frequency, a shuffled order of rounds, or another
player's spots.

---

## 1. Raw "k of n" numbers are inflated (the headline for our proof layer)

`analysis/tells.py`. Patterns of the form "early utility X → they hit site Y" were mined on earlier matches and checked
on later ones (288 team-map groups, 5,498 later rounds):

| | Claimed on earlier matches | Happened on later matches | Baseline for that site |
|---|---|---|---|
| Naive (support >= 4 rounds) | 86% | 64% | 48% |
| Support >= 12 rounds | 80% | 59% | 48% |
| Stricter (seen in >= 3 matches) + Bayesian shrinkage (alpha = 6) | **67%** | **65%** | 48% |

The selection effect ("winner's curse") inflates any tool that picks the most striking patterns out of many.
Shrinkage + a min-matches rule makes the claim honest. **Every competitor shows raw k/n.**

## 2. Attack tells — WORKS, modestly

Early attacker utility (first 20 s and >= 10 s before the plant) vs. the site they plant on:
- Real signal: when a tell fires, the predicted site happens 65% vs 48% baseline.
- Accuracy over all later rounds: 45.9% (team's own site preference) → 50.5–51.5% with tells. Log-loss 0.885 → 0.863
  (stricter rule; the naive rule only reaches 0.878).
- Fires in 31–40% of rounds.
- League-wide check (train before 2026-03-01, test after): majority site 47.3% → utility model 61.6% (7,248 rounds).
- Sample sizes are small: attack rounds with a plant per team-map: median 18, p90 58; only 106 of 1,085 team-map
  combos have >= 60.
- Rounds with a plant = 68% (only these are labelled; for the rest the site is inferred from positions).

**The tells in the product** (`pipeline/tells.py`, run by `python -m pipeline export`). Cue = one ability from one callout
zone in the first 20 s and >= 10 s before the plant; only rounds with a plant. A cue must be seen in >= 3 matches, make the
site more likely than not (>= 50%), raise it by >= 10 points over the team's usual share, and be supported by the team's
own rounds. Claims from the first 60% of a team's matches on a map, scored on the rest:

| | Share of later rounds (1,428 cues, 5,669 rounds) |
|---|---|
| Promised | **68.1%** |
| Happened | **67.7%** |
| The team's usual share of that site | 44.6% |
| Plain count (k of n) would have promised | 72.4% |

- Every band of promises from 50% to 90%+ was within 3 points. Of 441 cues with >= 5 later rounds, 372 (84%) beat the usual share.
- **Most of the signal is the map, not the team.** Log-loss of the site after a cue: 0.860 when a team's counts are pulled
  toward its own usual split, 0.818 with only what *other* teams do after the same cue, 0.814 with both. So the product
  pulls a team's counts toward other teams (strength 20) and also shows cues for all teams together.
- Where a team differs from the others by 10+ points, the difference shrinks but points the same way (promised 12, happened 9
  points; 68% of 126 cues).
- **Utility at one site does not announce the other:** such cues promised 38% and reached 30%. Left out.
- **Can you trust the first utility?** When all early utility comes from the zones of one site, the plant is there in 69% of
  16,730 rounds. It depends on the map: Haven A 56%, Lotus B 47%, Sunset B 85%.
- **Bluffing is not a stable team trait** (split-half r = 0.20 [0.07–0.32], 92 teams). → no bluff rating.
- Less obvious cues, all teams: Dark Cover from Mid Courtyard on Haven → B in 126 of 197 rounds (usual share 15%);
  Paranoia from Mid Link on Ascent → B in 123 of 154 (48%).
- The log-loss, deviation, bluff and other-site checks were run once before the final rules, on cues with any site chance.

## 3. Defensive tells (placeables → where defenders stack) — NO SIGNAL, do not build

Buy-phase / first-5-s defender utility vs. stack at 30 s: 62% realised vs 59% baseline; log-loss gets worse
(0.963 → 0.974–1.012). League-wide: 65.9% majority vs 64.6% model. Caveat: crude stack label (defenders within 25 m of
a site centre).

## 4. SHIFT — defensive setups between rounds

`analysis/shift_setups.py`. Placeable defensive utility (trapwire, spycam, cyber-cage, turret, alarmbot, nanoswarm,
trademark, sonic-sensor, razorvine, shear, poison-cloud) cast in the buy phase or first 5 s, mapped to callout zones.
67,961 consecutive-round transitions; per player-map median 25 (558 player-maps >= 40, 220 >= 80).

"Same setup as previous round" (exact same set of callout zones) vs the same rounds in random order:

| Condition | Observed | Random order |
|---|---|---|
| All consecutive defense rounds | 38% | 33% |
| After defenders **won** | 40% | 33% |
| After defenders **lost** | 35% | 33% |
| After attackers hit THIS site and defense lost | 29% | 29% |
| After 2+ hits in a row on this site | 30% | 27% |
| Returns to the half's first setup after a change | 7,283 | 9,851 |

Looser definition (at least one zone in common): after win 57% vs 49%; after loss 50% vs 48%.

- **Stable trait:** how often a player repeats his setup. Two numbers answer two different questions:
  - **r = 0.80, raw:** does a player-ability pair that repeats a lot in half of its matches also repeat a lot in the other
    half? This mixes the player with the ability. Toxic Screen is repeated in 85% of rounds and Poison Cloud in 62%, but
    Razorvine only in 25% and Trapwire in 19%, whoever plays them. A Viper and a Cypher player therefore look
    consistently different even if neither has a personal habit.
  - **r = 0.55, adjusted for ability and map:** the same test after subtracting how often all *other* players repeat that
    ability on that map. What is left is the player's own habit. It is still clearly above zero (5–95% of random splits:
    0.50–0.60).
  - **Use 0.55 in the product and the pitch.** The index always compares a player with others on the same ability and map.

  | Setup definition | Zones | Player-abilities | Raw r | Adjusted r |
  |---|---|---|---|---|
  | 11 abilities (first study, `robustness.py`) | raw callouts | 333 / 329 | **0.80** | 0.56 |
  | 11 abilities (`predictability.py`) | site points moved to plants | 332 / 328 | 0.79 | 0.54 |
  | **Product: all placeable abilities** (`predictability.py`) | site points moved to plants | 405 / 399 | 0.88 | **0.55** |

  The raw number rises to 0.88 with all placeable abilities only because Toxic Screen is almost always repeated, which
  shows why the raw number should not be quoted as a personal trait. The adjusted one stays at 0.54–0.56 in every variant.
- **The index in the product** (`pipeline/predictability.py`, run by `python -m pipeline export`; all placeable abilities,
  82,460 transitions). Index = how much more often a player repeats a setup than all other players on the same ability and
  map, pulled toward zero with a strength of 40 rounds. Claims come from the first 60% of each player's matches and are
  scored on the rest; the strength is fitted inside the first 60%, and "others" are known only up to the first later match.
  Pairs with >= 25 rounds in >= 3 earlier matches:

  | Promised difference (mean) | Player-abilities | Later rounds | Happened |
  |---|---|---|---|
  | −13.7 points | 35 | 1,107 | −11.5 |
  | −7.4 | 96 | 3,911 | −8.1 |
  | −2.5 | 159 | 5,742 | −3.0 |
  | +2.4 | 152 | 5,709 | +1.2 |
  | +7.4 | 67 | 2,334 | +5.7 |
  | +14.2 | 39 | 1,694 | +15.3 |

  Of 211 differences of 5 points or more with >= 15 later rounds, 160 (76%) kept their direction. All 1,621 pairs: log-loss
  0.590 with "like everybody else", 0.582 with the index, 0.636 with the player's own raw rate: raw rates do harm.
- **Usual setup per player, ability and map** (most used exact set of zones, seen in >= 3 matches; pulled toward how often
  other players use the same one, strength 10): 512 claims promised 52.4%, happened 50.5%. The plain count would have
  promised 56.4%. No band of promises was off by more than 5 points.
- **The five adaptation questions with the product definition** (difference from random order, 95% interval by series):
  after a won round 47.5% vs 41.4% (+5.7 to +6.6 points); after a lost round 44.5% vs 42.4% (+1.7 to +2.6); after losing to a
  hit on that site 37.4% vs 36.8% (−0.1 to +1.3: no clear reaction); after 2+ hits in a row 37.8% vs 34.9% (+1.9 to +3.8); back
  to the first setup of the half after leaving it 15.6% vs 23.1% (−7.9 to −7.0: they drift, they do not return).
- **Not stable:** a player's own lose-shift (r = 0.13) and hit-and-lost shift (r = 0.08). → do not promise
  "this player's logic of changes".
- **Prediction test on later matches** (next round's setup): usual setup (frequency map) 43%; repeat last round 40%;
  "repeat or usual by his win/loss habit" 43%. Round-to-round info adds nothing over frequency for prediction.
- **League insight for the pitch:** within a half, defenders barely re-arrange placeable utility after your hits (after
  two hits in a row they keep it slightly more often than random order). Only "win-stay" is visible.
- The tables above (transitions, win/loss, prediction) use the first study's 11 abilities and raw callout zones.
- Caveats: zones are coarse (callout points); positions are the caster's. For Chokehold, Nanoswarm, Razorvine, Cyber Cage
  and Poison Cloud this is the throw point, not where the device lies; for Toxic Screen it is the start of the line of
  emitters; an Arc Rose may be on the other side of a wall. Placeables only —
  people's positions and rotations were not measured here.

## 5. Operator — player level

`analysis/op_profile.py`, `analysis/op_stability.py`, `analysis/op_spots.py`.
- 442 players started >= 1 round with an Operator; 140 have >= 20 Op rounds, 65 >= 50, 27 >= 100. Op kills per player:
  median 6, p90 50. At least one Op bought (either team) in 26% of rounds. Outlaw is common too (GC 2026: 1,795
  Outlaw kills vs 3,340 Op kills) — include it.

Reliability across matches. One alternating split is noisy with 67–120 players, so the median over 300 random splits by
match is the number to use (`analysis/robustness.py`):

| Metric | Players | Alternating split | Median of random splits [5–95%] | Use in product |
|---|---|---|---|---|
| **Who buys the Op** (share of own rounds) | 740 | 0.81 | **0.80** [0.78, 0.82] | yes |
| Time of first Op kill | 67 | 0.27 | 0.32 [0.17, 0.45] | borderline, show with a caveat |
| Movement between 15 s and 35 s | 73–76 | 0.21 | 0.32 [0.18, 0.43] | borderline, show with a caveat |
| Op kills per Op round | 114–120 | 0.30 | 0.22 [0.10, 0.33] | no, below the 0.3 threshold (alternating split was 0.41 unfiltered) |

Weak (alternating split only): takes the round's first duel 0.19, Op lost without a kill 0.17.

Not stable / no signal — **do not build**:
- stays within 3 m after an Op kill (re-peek): r = 0.10, p = 0.40 (75 players, 5,106 kills; 18% stay overall)
- dies after an enemy flash cast within 3 s / 30 m: 6% of Op deaths vs 8% of other deaths; r = −0.08
- death distance: r = 0.07
- "his usual spot" predicts later rounds barely better than another sniper's spots: defense 15–25 s, 12 m radius:
  24% vs 22%; 8 m: 11% vs 9%. Positions are reliable (median ~1 m from precise supplement positions), so snipers
  really do move a lot / play map-standard spots. Show the blueprint heatmap with a league comparison and an honest note.

## 6. Operator — team level ("how does the Op change the team?")

`analysis/team_op.py`. Full-buy rounds only (all 5 players with rifle-class weapons), same team + map + side, with vs
without an Operator. 38,452 full-buy team-rounds (9,471 with Op). Groups with >= 10 of each: 182 (defense 162, attack
20); Op rounds per group median 17.

Typical effect (Op minus rifle-only, averaged within groups, 95% bootstrap CI):

| Side | Metric | Without Op | Effect with Op |
|---|---|---|---|
| Defense | first contact (s) | 29.9 | −1.8 [−2.9, −0.8] |
| Defense | opening duel won | 59% | +5 pp [+2, +7] |
| Defense | max players on one site at 30 s | 2.04 | +0.03 (none) |
| Defense | share away from sites at 20 s | 33% | −2 pp |
| Defense | round won | 59% | +2 pp (CI includes 0) |
| Attack | plant time (s) | 55.8 | +6.9 [+2.3, +11.1] |
| Attack | share away from sites at 20 s | 72% | +12 pp [+7, +18] |
| Attack | max players on one site at 30 s | 1.43 | −0.41 [−0.64, −0.21] |
| Attack | opening duel won | 51% | +8 pp [+2, +13] |

With a looser threshold (>= 5 of each: 372 defense, 110 attack groups) both hold: attack plant +6.1 s [+3.9, +8.3],
+8 pp away from sites [+6, +11], −0.39 players stacked [−0.54, −0.24], +6 pp opening duels [+1, +10], attackers
+1.1 m more spread; defense first contact −1.6 s [−2.4, −0.7], opening duels +4 pp [+2, +6], round win −1 pp (CI includes 0).

**Conclusion: the Operator changes tempo, not formation.** Team-specific effects are mostly noise. Defense: 3–13% of
groups significant (5% expected by chance), and team effects on earlier vs later matches have r ≈ 0, **except first-contact
timing (r = 0.32, p < 0.01, 86 groups)**. "Formation most boosted by the Op" repeats in 34% (33/98, worse than a coin flip);
teammates' zones change in 7% of player-maps (46/696, near chance), the Op player's own zone in 12% (18/149).
Attack: more groups than expected are significant for plant time (6 of 20) and share away from sites (3 of 20), but only
9 groups or fewer can be checked on later matches. Too few to claim team-specific attack effects.

## 6b. The Operator module in the product

`pipeline/sniper.py`, run by `python -m pipeline export`. Claims come from the first 60% of matches and are scored on the rest.

| Claim | Claims | Promised | Happened | Note |
|---|---|---|---|---|
| A player starts with the Operator when the team has one and the player is on the server | 316 | 27.9% | 29.5% | pulled toward 1 in 5, strength 20; the plain count says 31.0% |
| The team has an Operator in a full buy (gear >= 20,000), per map and side | 466 | 19.2% | 21.4% | pulled toward other teams, strength 40 |
| A defender with the Operator stands >= 1 m further forward or deeper than other Operator players at 20–30 s | 34 | 1.5 m | 2.6 m | 28 of 34 (82%) kept their direction |

- "The main sniper" by plain count is badly inflated when roster changes are ignored: in 85 teams the most frequent holder had
  68% of the early Operator rounds and 47% of the later ones. Hence "when the player is on the server".
- Operators are bought in 23% of defense rounds and 5% of attack rounds.
- Possession, all teams (11,453 team-rounds that start with exactly one Operator): the holder dies in 60%. After that a teammate has
  it at the end in 20%, an enemy in 13%, nobody in 67%. When it survives a round (5,833), the same player starts the next round
  with it in 63% and a teammate in 34%.
- **Correction to §6.** The first study kept only rounds with 4+ players of the team alive at 20 s. Rounds with early deaths are
  rarer with an Operator (8.8% against 11.7%), so the filter exaggerated the change. With every full buy (groups with >= 5
  rounds of each kind):

  | Side | Metric | Without | Change with an Operator | Groups |
  |---|---|---|---|---|
  | Defense | first kill of the round | 27.0 s | **−1.3 s** [−2.0, −0.5] (was −1.8) | 423 |
  | Defense | opening duel won | 55% | +5 points [+3, +7] | 423 |
  | Defense | round won | 54% | 0 [−2, +2] | 423 |
  | Attack | plant | 55.9 s | +6.0 s [+3.9, +8.0] | 85 |
  | Attack | opening duel won | 49% | +6 points [+2, +10] | 122 |
  | Attack | players near one site at 30 s | 1.42 | −0.34 [−0.46, −0.23] | 122 |
  | Attack | round won | 57% | +4 points [0, +8], too close to zero to claim | 122 |

  With groups of >= 10 the defense timing is −0.9 s [−1.8, 0.0]: the direction holds, the size is small. Quote "about a second".

## 7. Data quality checks

- Event-snapshot positions vs precise supplement positions: median 0.9 m, p75 2.7 m, p90 4.3 m (series 2934509,
  850 casts; `analysis/position_check.py`).
- Position samples after an Op kill: median gap 1.2 s, p90 6.5 s.
- VCT Americas 2025 positions are 1 Hz (others ~5 Hz).
- Callout points (valorant-api.com) share GRID's coordinate system: plants nearest to a "Site" callout — Bind 99%,
  Summit 96% (48 plants only), Haven 93%, Icebox 90%, Fracture 83%, Lotus 69%, Abyss 68%, Corrode 63%, Ascent 54%,
  Split 50%, Breeze 49%; Pearl 9% and Sunset 8% (nearest are "A Main"/"B Market" etc.; the
  superRegion letter is still right). `analysis/callouts_check.py`.
- Plant clusters per map: 95th-percentile spread 9–12 m.

## 8. Cloud9 data available (for the required Cloud9 insight)

28 series with Cloud9: 19 VCT Americas 2025 (main roster) and 9 Game Changers 2026 (Cloud9 GC, 21 valid maps: Lotus 7,
Haven 4, Summit 3, Pearl 2, Split 2, Sunset 1, Abyss 1, Ascent 1; last map 2026-09-03). Small samples — every Cloud9
insight must show n. Cloud9 released its GC roster (Nov 19, 2026) and exited VALORANT (Dec 4, 2026), so frame the
insight as self-scouting of Cloud9's recorded matches and position the tool for any team.

## 9. One-sided defenses and the Cloud9 insight

`pipeline/one_side.py`, run by `python -m pipeline export`. A round starts one-sided when every gadget (placeable ability) of an
agent used in the buy phase or the first 5 s is in the zones of one bomb site. Agents with at least two gadgets: Chamber, Cypher,
Killjoy, Veto, Viper, Vyse. Only rounds with at least two different gadgets count. Positions are the caster's.

**The Cloud9 insight (Cloud9 GC, Lotus, defense, Viper played by sarie), zones as of Dec 15:** every gadget starts on the B side in
**33 of 47 rounds (70%)** over 7 matches. Other teams with Viper there: 15%. None of 40 teams with enough rounds does it more often.
Careful estimate: 54%. **Not yet confirmed on later matches:** the earlier matches gave no claim, so nothing was scored.
- The search was not aimed at Cloud9: it runs for every team and reports 65 cases in 47 teams.

**Robustness: the former headline (Haven, Cypher) does not survive the zone change.** Under the earlier zones (nearest callout on foot)
Cypher started every gadget on the C side in 30 of 35 rounds (86%; 5/9, 6/7, 9/9, 10/10), other teams 41%, none of 66 teams more
often; from the first two matches the method promised 53% and it happened in 19 of 19 later rounds (78 cases in 54 teams over all
teams). On Dec 15 the zones were checked against the official minimaps (`docs/DATA.md`) and the floor where the spike is planted was
given to its site. Then: 26 of 35 (74%; 5/9, 4/7, 9/9, 8/10), other teams 37%, and no early claim to test. The difference is one
Trapwire at the door from B Site to C Link (was "C Link" in 6 rounds, now "B Site" in 9): the caster stands on B's plant area, and GRID
gives the caster's position only. The rule was chosen on the map check over all teams; no track record got clearly worse
(tells 67% → 68%, usual setups 57% → 56%, one-sided starts 65% → 62%, index 179 of 228). Narrowing the rule afterwards was tried, did not
change Cloud9, and was dropped because it would have been a choice made after seeing a result. Placing devices by the aim of the cast is
not done; if it is, its rule and settings are fixed before looking at the results.

**Does the method hold?** Claims from the first 60% of matches (>= 15 rounds, >= 2 matches), at least 50% and 10 points above other teams:
62 claims, 1,208 later rounds: promised 64%, happened 61%, other teams 46%. The plain count would have promised 77%.
43 of 54 claims with >= 8 later rounds beat the other teams.
- The pull toward other teams has strength 20. The strength that fitted the early matches best was 10, which promised 67% and reached
  56–60%; we then took the most careful strength within 0.5% of the best fit. This rule was chosen after seeing that result.

**Is a one-sided start a mistake? No.** Rounds won, one-sided minus balanced, same map, agent, hit site and gadgets, similar money on both
teams (95% interval by series):

| The attack goes | Change in rounds won | One-sided rounds |
|---|---|---|
| to the site with the gadgets | +2.2 points [+0.5, +3.9] | 5,808 |
| elsewhere | −2.0 points [−3.7, −0.4] | 6,014 |

Without the control for gadgets and money it looked like a pure loss (+0.6 and −3.0): poor rounds are more often one-sided. With the
same team compared only with itself, the numbers point the same way but the intervals touch zero. So: a fair bet, as long as the
opponent does not know. That last step is reasoning, not a measurement.

**The choice of the headline (Dec 16).** Rule written down first: per team, among the claims made on early matches, the one with the
largest lift over other teams (ties: more rounds), scored on later matches. 40 teams, 726 later rounds: promised 64%, happened 61%,
other teams 41%; 35 of 40 above other teams. Choosing the most striking read per team does not inflate it beyond the claims as a whole.

**Sensitivity to the settings (Dec 16, `tools/sensitivity.py`).** Variants and test fixed in advance: split 50/50 and 70/30, pull forced
to half and double the fitted one; a variant holds if promised and happened are within 5 points for every kind of claim. Tells, usual
setups, Operator holders and buys stay within 4.4 points in every variant. One-sided starts and the headline read miss: largest gaps 5.9
(50/50), 7.1 (70/30), 6.6 (half pull), 6.0 (double pull), always promising too much; with double pull only 18 claims (13 headlines)
remain. Nothing was retuned; METHOD.md lists it under Limits. Calibration bands now carry a 95% interval (claims and later rounds
resampled, 1,000 draws), drawn on the promised-vs-happened charts.
