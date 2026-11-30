# DEC-09 — first-scorer grader: recovery run and first grade (Nov 16, 2026)

Work item DEC-09 (the DEC-08 grading build; "P2" in RUL-20261116-profitable-markets-paths,
Q2 Rank 3). PR #318, open unmerged: https://github.com/lmaynor/mlb-betting/pull/318
(branch feat/dec-09-first-scorer-grader; local commit 01ac73a; snapshot commit cc9656a0).
Authoritative grade artifact: FirstScorer/grades/dec09_grade_20261116T151443Z.json.

## Verdicts (both markets: ACCRUAL tier — bars unjudged by design)

**NFL first TD — accrual.** 6 games LL-graded against a full-grade bar of 300 (interim
read at 150). No bar is judged at this tier and nothing here is a pass or a fail signal.
Diagnostic numbers only, all from a single game-day cluster (Nov 15 slate), so no
clustered confidence interval exists yet for any of them:

- Mean log loss: book (Power) 2.5538, book (proportional) 2.5281, base rates 2.5741,
  Decision 1 classifier 2.5644.
- Decision 1 vs base rates: +0.0097 mean gain (the bar is +0.02 at n >= 300).
- Blend: not fit (n=6 is below the 10-game fit minimum in the design).
- Staking (classifier top choice at best banked price, all 10 settled games):
  1 hit in 10 (Nico Collins, +695), ROI -20.5%.

**NBA first basket — accrual, settlement-blocked.** 14 games priced with classifier
distributions banked, 0 settled. The NBA outcomes bank ends Nov 10, 2026 (the hoopR
PBP mirror staleness already flagged in the design as D6), and the priced window is
Nov 14-15, so no priced game can settle yet. This is a DEC-08 upstream dependency,
not a grader defect: when the outcomes derivation refreshes, all 14 games grade with
zero new classifier calls.

## Recovery note — what was found, what changed, why

The first DEC-09 lane ended without a report. Found on disk in
~/workspace/mlb-betting-p2-grader (branch feat/dec-09-first-scorer-grader at main
53e81264, no commits): ev/first_scorer_grader.py, scripts/grade_first_scorer.py,
tests/test_first_scorer_grader.py — complete and, on a line-by-line check against the
DEC-08 pre-registration and the Argon amendment, spec-conformant (Power devig in the
book arm with the proportional arm retained for comparison, game-day clustered SEs via
ev.novig.clv_gate.cluster_mean_ci, the three bars coded exactly as registered and
judged only at the interim/full tiers, the banked -> priced -> settled -> graded
funnel, fail-closed joins throughout). Its tests passed as found, 17/17 (run with
--noconftest: the repo conftest imports xgboost, which the .minutes-venv lacks — an
environment gap, not a code defect).

One part of the recovery brief was overtaken by fact: the lane HAD run. An execute
run at Nov 16, 08:56 CT (artifact dec09_grade_20261116T145656Z.json) banked Decision 1
distributions for all 26 priced games (14 NBA + 12 NFL, zero abstentions). The
recovery therefore needed no new API calls: every later run reused those distributions
by event_id exactly as the design's D8 intends, and the reproduction run
(dec09_grade_20261116T150620Z.json) matched the first run's funnels exactly.

The recovery's one code change is a defect the first run's output exposed, fixed as a
new design decision D9 (recorded in the module docstring) plus 3 tests (suite now
20/20): **NFL identity keys collide.** The grader keys NFL players by the nflverse
short form (first initial + last name). On the Nov 15 slate, two games had two
distinct players under one key inside the priced listed sets:

- NE @ DET (Bovada): "a brown" = A.J. Brown AND Amon-Ra St. Brown, both listed.
  The realized scorer was Amon-Ra. The unguarded grader pooled both players'
  probabilities and prices under the key, credited the staking arm a +1250 "hit",
  and materially inflated the Decision 1 gain. The first run's headline staking line
  (+78.8% ROI, 2 hits in 12) rested on this artifact; it does not survive the fix.
- CAR @ NO (fliff): "t etienne" = Travis Etienne Jr. AND Trevor Etienne. The
  staking arm's best price for the key mixed the brothers' prices (the stake lost
  anyway, so ROI impact was nil; the attribution was still wrong).

Under a collided key no arm can attribute probabilities, prices, or the scorer to a
person, so such games are now excluded fail-closed (funnel reason key_collision) —
the same posture as the namesake_history drop in the NBA joiner. The check runs over
the union of all priced books' sets (best prices span books), and distinctness is
judged on the letter-only concatenation of the normalized name so one person's
punctuation variants across books do not false-positive: "D.J. Moore" / "DJ Moore"
at BUF @ NYJ tripped an intermediate version of the guard and that game is correctly
back in. Nothing else in the inherited code was changed.

## Funnels (final run)

NFL: banked 12 -> with T-30 12 -> priced 12 -> key_collision -2 -> settled 10 ->
LL-graded 6, scorer-unlisted 4. Scorer-in-set coverage is 6/10 = 60% of settled
games: the grading books list 12-18 names (fliff, underdog) to 28 (bovada), and in
3 of the 4 unlisted cases (J. Allen, P. Washington, D. Samuel; the fourth, D. Sample,
was listed nowhere) the scorer was listed at underdog but not at the grading book —
coverage is a property of the D1 grading-book rule and the D3 listed-set definition,
reported as designed, not patched around.

NBA: banked 14 -> with T-30 14 -> priced 14 -> key_collision 0 -> settled 0 ->
graded 0. Priced capture: Nov 14: 6 games, Nov 15: 8 (hardrock for 13, bovada 1),
listed sets of 8-11 names.

## Method (as built, unchanged from the inherited code except D9)

Decision-time snapshot T-30; grading book = priced book with the largest listed set
(D1); NBA settlement on the first-field-goal variant with the FT-inclusive variant as
a labeled sensitivity (D2); log-loss arms grade only games whose realized scorer is
in the listed set, staking grades all priced+settled games (D3); base rates are
current-season scored-first counts strictly before the game date with add-0.5
smoothing (D4); the blend is a linear pool with the weight grid-fit on the
chronological first 40% and judged on the held-out 60% (D5); classifier v1 inputs are
starters (NBA, from banked box scores) + involvement counts/shares + team rates,
with the PBP-derived features omitted while the mirror is stale (D6); NFL boards are
read from raw payloads under the observed alias market keys (D7 — the DEC-08
accumulator's summary layer still reports 0 priced NFL games because
nba.config.FIRST_SCORER_MARKETS names only player_1st_td; fixing that config is a
DEC-08 production change, not made here); classifier probabilities are floored at
1e-4 and banked/reused by event_id (D8). The runner is plan-mode by default; execute
mode requires --execute AND FIRST_SCORER_GRADER_ENABLED=1, and the Gemini key comes
from the environment only.

## The Power-devig amendment, measured

On the 6 graded NFL games, the amended Power arm's mean log loss is 2.5538 against
proportional's 2.5281 — a paired difference of -0.0257 in Power's disfavor. One
game-day cluster, six games: this measures the number, it cannot test the amendment.
The amendment's rationale (proportional leaves phantom +EV in high-hold one-sided
lists) is about the book fair's bias, and the proportional arm stays computed
alongside precisely so this comparison accrues with n. The amendment stands per the
ruling; nothing in this sample argues either way yet.

## Accrual projections (assumptions stated; no bar moves)

NFL capture observed: 12 priced in the first banked slate (banking began Nov 13, so
the Nov 12 Thursday game predates it). At ~12 priced+settled per weekly slate, the
rest of the 2026 season (7 regular-season slates + 13 playoff games) reaches only
~120-125 cumulative by the Super Bowl (Feb 8, 2027) — the interim 150 is not
reachable this season. Priced+settled 150 lands ~2027 season weeks 2-3 (Sep 2027);
300 lands ~2027 season weeks 14-16 (Dec 2027). On the grader's tier basis (LL-graded
n at the observed 60% coverage), graded 150 needs ~250 priced+settled (~Nov 2027)
and graded 300 needs ~500 (the 2028 season). Note the basis difference: DEC-08's bar
text says "n>=300 priced+settled" while the grader's tiers count LL-graded games;
both are reported here so the grade date is not misread later.

NBA capture observed: ~7 priced/day (14 over Nov 14-15). Settlement, not pricing, is
the binding constraint today. If the outcomes mirror refreshes and settlement follows
pricing, priced+settled 150 arrives ~20 priced days after Nov 15 (early Dec 2026)
and 300 ~41 priced days out (late Dec 2026); LL-graded counts will trail by the
scorer-coverage rate, unmeasurable until outcomes land (hardrock's 8-11-name sets
suggest coverage well under the NFL's 60%).

## Caveats

- The classifier distributions for the Nov 14-15 games were generated Nov 16, after
  those games were played, from strictly pre-game inputs (all features computed from
  data before each game's date). The Decision 1 model has no access to results in
  its input and Nov 2026 games postdate its training, but the pre-registered protocol
  is decision-time calls; this first batch is a bootstrap, flagged as such. Future
  runs should execute in-window so distributions are banked at decision time.
- Every NFL diagnostic sits in one game-day cluster. No CI exists yet; treat all
  diagnostic means as one slate of color, not evidence.
- D9 residual, disclosed in the code: base-rate history counts are keyed the same
  short way, so a collided key's counts are the union of both players' counts, and
  an outcomes-side short form is attributed to the listed namesake when only one is
  listed. Doing better needs the outcomes table's player_id joined to a roster map,
  which this build does not have.
- Bovada's SF @ DAL set includes a "No Touchdown Scorer" row. It sits in the de-vig
  set and the classifier criteria per the spike's listed-set definition, though it
  can never be the realized scorer in the outcomes table. Left as designed; noted
  because it absorbs a small share of both arms' probability mass in that game.
- NBA starter flags come from banked box scores and were available for the priced
  games; if the box-score bank lags in future runs, the classifier input degrades to
  involvement-only (the code flags rather than blocks).
