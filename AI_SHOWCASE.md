# How I built SHIFT: PyCharm and an AI pair that had to prove everything

I built SHIFT alone, in PyCharm, with Claude Code running as the PyCharm plugin. The AI wrote most of the code. This file is about
the part that mattered more: how I kept a fast, confident assistant from producing a confident, wrong scouting tool.

The short version: **I treated every number the AI produced the way SHIFT treats every scouting read. It was learned on one part of the
data, checked on another, and shown with its track record.** Most of what you see in the app is what survived that.

## 1. Research before product

I did not start with screens. I started with a list of ideas a coach might want and asked the AI to measure each one on the GRID data
before any UI existed. The research scripts are in `analysis/`, and every result, good or bad, is in [docs/FINDINGS.md](docs/FINDINGS.md).

The first measurement set the tone. Attack patterns that held in 86% of rounds in a team's earlier matches came true in 64% of the
later ones. Any tool that shows the most striking "k of n" patterns is mostly showing luck, and an AI asked to "find insights" will find
exactly those. So the product rule came before the product: **show only what held up on matches the model had not seen, and say how
often it did.**

Then ideas started to fail, and I let them:

| Idea | Result | In the app? |
|---|---|---|
| Early attack utility → site | promised and happened agree within a few points | yes, "Attack tells" |
| A defender repeats the same setup | a stable personal trait across matches | yes, "Predictability" |
| Defensive utility → where defenders stack | no better than the baseline | no |
| A team's bluffing rate | not stable between halves of a team's matches | no |
| "How to kill their sniper" (re-peek, dying after a flash) | not stable | no |
| The Operator changes a team's formation | not team-specific | no |

The list of what I left out is also in the public write-up ([docs/METHOD.md](docs/METHOD.md#what-we-left-out)). For a coach, a missing
card is better than a wrong one.

## 2. Guardrails that do not depend on anyone being careful

An assistant that writes a lot of code quickly also makes mistakes quickly. Instead of asking it to "be careful", I turned every recurring
risk into a check that fails loudly:

- **Licensed data never leaves my machine.** `pipeline/export.py` writes only fields on an explicit allowlist and rejects match ids and
  timestamps. Nothing seen in fewer than 3 matches is exported. `tools/build_site.py` re-checks the built site, and
  `tools/check_no_data.py` scans the whole git history before every push (and in CI).
- **No number in the docs is typed by hand.** Every pipeline number in the README and the write-up sits behind an invisible marker, and
  `tools/doc_numbers.py` compares it with the pipeline's output. This rule came from a real slip: the AI once wrote an interval from
  memory into the write-up, and the checker caught it.
- **The site is walked, not sampled.** `tools/smoke_site.mjs` opens every team, every map it played and every screen (over 10,000
  screens) in headless Chrome. It reports exceptions, "NaN"/"undefined" in the text, empty screens, and with `--phone` anything wider
  than a 390 px screen.
- **Tests on synthetic rounds** for the pipeline and the web logic, run by GitHub Actions on every push.
- **Rollback points for design.** Each design experiment started from a git tag, so "try something bolder" never risked the working look.

## 3. Moments where the process caught us

These are the parts I am proudest of, because each one could have gone the other way.

**The Operator effect was smaller than my first study said.** The first analysis said an Operator brings the defense's first fight
forward by 1.8 seconds. It had silently dropped rounds with early deaths. With every round it is <!--n:op.first-->1.3 seconds, and the
write-up says so instead of quietly replacing the number.

**The Cloud9 headline changed, and I let it.** The first Cloud9 insight was strong: Cypher on Haven, every gadget on one side in 30 of 35
rounds and 19 of 19 on later matches. Then I asked for one more check: compare our zones with the official minimaps. It showed that the
zones gave up to 61% of a site's plant area to a neighbouring callout. We fixed the zone rule on map checks over all teams, and after that
the Haven read no longer passed the test on later matches.

Two things happened next that I want to be honest about:
- The AI first reported "the Cloud9 insight is unchanged". It had checked the league files, not the team file. I asked again, and it
  admitted the mistake.
- The AI then tried narrowing the plant-area rule, after seeing what that did to Cloud9's read. I stopped it: choosing zone rules after
  seeing a team's result is the exact fitting the project exists to avoid. The narrowing was reverted, and I wrote down a standing rule:
  *zone rules and any device-placement rule are fixed before looking at results, never tuned on a team's read.*

The headline is now Viper on Lotus (<!--n:c9.lotus.k-->33 of <!--n:c9.lotus.n-->47 defense rounds, other teams
<!--n:c9.lotus.others-->15%), marked "not yet confirmed on later matches". It sounds weaker, and it is the honest claim. The write-up
explains [why the headline is not Haven](docs/METHOD.md#why-the-headline-is-not-haven).

**Choosing the headline is a selection of its own.** Picking the most striking read per team could inflate it again, one level up. So the
rule was written down first, each team's headline was chosen on early matches only, and it was scored on later ones: promised
<!--n:head.promised-->64%, happened <!--n:head.happened-->61%, other teams <!--n:head.others-->41%.

**A test I set in advance failed, and I published it.** I asked whether the track records depend on our settings: the 60/40 split and
how strongly small samples are pulled toward the baseline. The test was fixed before the run: every kind of claim within 5 points under
the other settings. Attack tells, usual setups and the Operator reads pass. One-sided defenses do not: they promise up to
<!--n:sens.max_gap-->7.1 points too much under other settings. I did not retune anything after seeing this, and the write-up
[says so](docs/METHOD.md#does-it-depend-on-our-settings).

## 4. Who did what

- **I** chose the product and the principles: show only what held up, say "not enough evidence" instead of guessing. I decided what counts
  as fitting and what counts as a fix, and I set the look: I rejected rounded cards and tile grids as generic, which led to the
  wayfinding-sign design. And I asked "check it again" at the moments that mattered.
- **The AI** wrote the research scripts, the pipeline, the tests, the web app and the checking tools, and re-ran every measurement when
  the data or a rule changed. Several of the checks above, like the full-site walk and the sensitivity test, were its own suggestions
  when I asked what a judge would find.
- **PyCharm** was the workspace: one project for the Python pipeline, the TypeScript app and the research. The Claude Code plugin worked
  inside the same project, next to the open files. The project settings are in `.idea/`.
- **A project memory file** (kept local) carried the rules between sessions: the data license, "never type a pipeline number by hand",
  "fix zone rules before looking at results", the design decisions and the rollback tags. Every new session started from the same rules
  instead of from a blank slate.

## 5. What I would tell another builder

1. Make the AI measure before it builds. A table of failed ideas is a feature: it is what makes the surviving ones believable.
2. Turn every mistake into a check, not a reminder. "Be careful with numbers" did not work. `doc_numbers.py` does.
3. Write the rule down before you see the result, especially when the result is about the team you care about.
4. Keep the decisions only a human can own: what is fair, what is honest, what looks right. Let the AI do the rest, then ask it to
   prove it.
