# RES-13 — Does RotoWire prose give early warning on player availability? Graded results

**Date:** 2026-11-18 · **Pre-registration:** `prose-binary-test-prereg-2026-11-18.md` (written before any grading; one dated amendment, see §5) · **Prior:** MIN-02 / Arm T (prose as a minutes forecaster, KILLED Nov 13, 2026) · **Harness and artifacts:** `~/workspace/beezy/res13-prose-binary/`

## Bottom line

Prose sit calls are usually **right** but rarely **early**, and the classifier's
probabilities are **not trustworthy as weights**. When the classifier said a player
would sit based on prose from 1–2 days before the game, it was right 96% of the
time. But across all cases its probability scores were worse than just using the
base rate — it confidently dismissed over half of the players who actually sat.
And in most true sits, the league's own injury report named the player Out on the
same day as, or before, the earliest prose call, so there is usually no time
window to exploit. The teammate-absorber effect also did not show up in minutes:
when a player sits, the established teammates do not play more minutes; they score
slightly more on slightly higher usage while the minutes spread to deeper
rotation players.

**Verdicts (bars set in advance in the pre-registration):**

| Claim | Verdict |
|---|---|
| (a) Binary accuracy vs base rates | **KILL** — calibration leg fails decisively |
| (b) Lead time vs the official report | **FAIL** — 46% of true sits flagged ≥1 day early; median lead 0 days |
| (b′) Market-move timing (odds window) | **UNMEASURABLE** on the current bank (12 qualifying games vs a floor of 20) |
| (c) Absorber effect (minutes/points) | **FAIL** — minutes +0.24 vs a +2.0 bar, interval crosses zero |
| (c′) Price capture (odds window) | **UNMEASURABLE** on the current bank (at most 15 absorber lines vs a floor of 30) |

Per the pre-registration's licensing rule, the calibration kill on claim (a)
closes the proposed soft-availability design as registered (prose moving an
availability weight by its probability). Nothing in this run licenses wiring
prose into pricing. See §6 for what the evidence does and does not support.

## 1. What was tested

- **Population:** 7,905 regular-season player-games (Oct 19, 2021 – Nov 11, 2026)
  for the 258 players in the banked RotoWire archive, where (i) an
  availability-relevant prose item was published 1–2 days before the game and
  (ii) the player had played in his team's previous game, so the sit was a new
  event rather than a continuing absence. Realized sit rate in this population:
  31.2% (2,463 of 7,905).
- **Classifier:** the existing DEC-02 Decisions-API availability classifier,
  unmodified. One classification per player-game on the freshest prose item in
  the window, prose and context only (no official designation shown). 7,905
  classified, **zero abstentions**.
- **Ground truth:** box-score played/DNP flag; official NBA injury reports as
  banked (494,369 archive-player rows) for final status and the first Out
  edition.
- All inference is game-date-clustered (CR1), matching the Arm T grading form.

## 2. Inventory (measured, not assumed)

- **Prose:** 71,193 RotoWire items for 258 players, Mar 31, 2017 – Nov 11, 2026;
  32,865 availability-relevant. **Timestamps are day-granular only: 100% of
  `published_ts` values are a midnight fallback.** Intraday lead time is
  unmeasurable on this bank, permanently; claim (b) is graded in whole days.
- **Official reports:** 1,092 publication days, Oct 19, 2021 – Nov 18, 2026,
  hourly (backfill era) to 15-minute (live era) editions.
- **Box scores:** 321,604 rows with an explicit played flag, Oct 2019 – Nov 2026.
- **Odds snapshots** (`OddsAccum`) exist only Oct 16 – Nov 18, 2026, which is why
  the two market halves are confined to a five-week overlap and came out
  unmeasurable rather than negative.

## 3. Claim (a) — binary accuracy: KILL

| Measure | Result | Bar |
|---|---|---|
| Sit calls at P ≥ 0.50 | 1,071 calls, **precision 0.961** | ≥ 0.462 (base rate + 0.15) ✓ |
| Recall at P ≥ 0.50 | **0.418** | ≥ 0.25 ✓ |
| Precision at P ≥ 0.80 (descriptive) | 0.973 on 931 calls | — |
| Probability score (log-loss) | model 0.7640 vs base-rate 0.6204 → **gain −0.1436 nats** | ≥ +0.010, and < 0.000 is an automatic kill ✗ |
| Clustered test of the gain | t = −8.54 (828 clusters) | p < 0.05 required for a pass |

Why both faces are true: the classifier almost never cries wolf — only 0.8% of
players who played were called sits, and its mean sit probability on players who
played is 0.033. But it is confidently wrong in the other direction: **53.6% of
players who actually sat were assigned a sit probability under 0.10** (mean 0.42
on realized sits). Prose 1–2 days out often reads reassuring ("probable",
"expected to play", return timelines) right up until a sit, and the classifier
takes it at face value. Under the registered rule — set in Arm T's spirit,
because the proposed design moves a weight by the probability — a probability
stream that scores worse than the base rate kills the claim regardless of how
precise its top-end calls are.

## 4. Claim (b) — lead time: FAIL; market half UNMEASURABLE

Of 1,029 true-positive sit calls, 1,026 had an official Out edition (only 3 sits
were never confirmed Out on the report). Lead = date of the first official Out
edition minus the date of the earliest prose item in the window that itself
classified as a sit call:

- Lead ≥ 1 day: **46.4%** (bar: ≥ 50%) — 448 cases at 1 day, 28 at 2 days
- Lead ≤ 0: 53.6% — **median lead 0 days** (bar: ≥ 1)

Prose is therefore usually a same-day echo of the report, not an early warning,
at the day granularity the bank supports. The market-move half (did lines move
after the prose signal?) had only **12 qualifying games** in the Oct 16 –
Nov 11, 2026 odds overlap, below the pre-registered floor of 20:
**UNMEASURABLE**, not a negative result.

## 5. Claim (c) — absorber effect: FAIL; price half UNMEASURABLE

Early-flagged confirmed sits (prose sit call with lead ≥ 1 day): 475 sits, 1,393
absorber observations (top-3 teammates by trailing-8-played-games baseline
minutes, baseline ≥ 15):

- Minutes delta: **+0.24** (95% CI −0.29 to +0.78) vs the +2.0 bar → fails
- Points delta: +0.78 (CI +0.26 to +1.30) — positive, but the claim required both
- Usage delta: +1.38 per 36 minutes

Selection check across **all** 19,763 confirmed sits (59,128 observations):
minutes −0.08 (CI −0.19 to +0.04), points +0.30 (CI +0.19 to +0.41), usage +0.61.
The pattern is consistent: a sit does not hand minutes to the established
teammates — their minutes are already capped — it hands them a modest usage and
scoring bump while the minutes spread deeper into the rotation. The registered
absorber claim (reprice the top teammates' minutes-driven lines) is not
supported. The price-capture half had at most 15 absorber lines in the odds
window (5 early-flagged sits × 3), below the floor of 30: **UNMEASURABLE**.

## 6. Methods note — the date amendment (pre-reg Amendment 1)

The first grading pass was run on the banked masters' own dates and produced
different numbers; the coordinator's hand spot-check caught why, and those
numbers were discarded before any verdict was taken. The box-score and games
masters date games by UTC tip date: **75.3% of matched games in the window are
dated one day later than the Eastern date the NBA itself uses** (measured
against the official reports' own game_date/matchup/tip-time fields; 96.2% of
window games matched, the rest kept their master date and are disclosed in
`data/game_et_dates.csv`). All date-based joins and windows were rebuilt on
Eastern dates under a dated pre-registration amendment; bars, thresholds, and
claim definitions did not change. One consequence worth knowing beyond this
test: **any past or future analysis that joins these masters to Eastern-dated
sources by calendar date inherits the same one-day mismatch on roughly
three-quarters of games.**

## 7. What this means for the soft-availability design

- **As registered, the design is closed.** Prose moving an availability *weight
  by its probability* depends on probabilities that beat the base rate; they
  score worse (−0.1436 nats, decisive). This is the same failure Arm T found for
  minutes distributions, now confirmed for the binary availability question.
- **Earliness is not there at day granularity.** Even the precise top-end calls
  usually land the same day as the official report's first Out (median lead 0).
  A repricing window of hours might exist inside the day — this bank cannot
  measure it, because prose timestamps are day-granular.
- **The absorber-minutes story does not hold.** Teammate points/usage tick up
  modestly when a player sits; minutes do not move to the top teammates. Any
  absorber repricing would have to target usage-driven lines for a ~+0.3 to
  +0.8 point effect — small, and not what was claimed.
- **The one strong descriptive finding** — sit calls at P ≥ 0.50 are 96%
  precise, 97% at P ≥ 0.80 — is real but is *not* licensed by this test as a
  design: the registered claim for those calls was calibration, which failed,
  and their earliness (claim b) failed with it. If a future design wants to use
  a high-threshold binary flag (never as a probability weight, never zeroing a
  player on prose alone), it needs its own pre-registration and a price-capture
  test on a bank that can support one.
- **Forward accrual (no new infrastructure):** the two unmeasurable market
  halves become measurable as the 2026-27 season accrues under the puller and
  odds-snapshot cadences that already run. An intraday lead-time test would
  additionally require the prose puller to bank fetch-time stamps — a change
  for Luc to direct separately; nothing here starts it.

## 8. Artifacts

- Pre-registration + Amendment 1: `~/workspace/beezy/prose-binary-test-prereg-2026-11-18.md`
- Harness (frame builder, officials extractor, classifier runner, grader, tests —
  13 passing, re-run by the coordinator): `~/workspace/beezy/res13-prose-binary/`
- Grade outputs: `results.json`, `grade_summary.md`, `answers.jsonl` (7,905
  classifications), `answers_items.jsonl` (1,612 phase-2 item classifications),
  `frame_primary.csv` (7,905 rows), `officials.parquet`
- Superseded first pass (master-date joins, kept for audit): `results_pass1.json`,
  `grade_summary_pass1.md`, `answers_pass1_master_dates.jsonl`
- ET date mapping: `data/game_et_dates.csv`, `data/et_schedule.csv`
- Registry: RES-13 in `~/workspace/beezy/WORKSTREAMS.md`
