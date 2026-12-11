# Family sweep brief — close-prediction template across the whole library (Nov 28, 2026)

Owner directive (Luc, Nov 28, 07:11 CT): "Run the family sweep. Be exhaustive."

## Mission

Apply the Build 1 close-prediction template (as corrected by the clean
rerun) to every series in the BettingPros library v1 CORE set, and
produce a complete census: every CORE series ends as TESTED with a gate
grid, or NOT TESTED with a specific reason. No silent skips.

Universe: 152 CORE series in
~/workspace/beezy/bettingpros-library-v1/manifest.json
(45 props, 107 games). The 4 already graded (nba/props/points,
nba/props/rebounds, nhl/props/shots, nhl/props/assists) carry their
existing verdicts into the census; do not rerun them.

## The template (identical discipline to the clean rerun)

- Open = the single is_open book's quote; close = same-day parent-book
  panel near start, Shin de-vigged, parent-book dedup as built.
- Model: regularized GLM on the log-odds residual (close minus open),
  panel-structure features + book effects with shrinkage + whatever
  outside features are verifiably joinable for that family (form, rest,
  injuries) under the as-of rule below. Calibration-only control always
  run alongside.
- AS-OF RULE (hard): every feature's as-of timestamp must be <= the
  open quote timestamp; pipeline asserts per row and fails loudly.
  Features that cannot be as-of verified are excluded, and the census
  says the family ran panel-only.
- Walk-forward: fit through the season before the grade season, grade
  the most recent complete season untouched (NBA/NHL 2025-26 design as
  built; NFL fit through 2024, grade 2025; WNBA fit through 2024,
  grade 2025; NCAAB/NCAAF fit through 2024-25, grade 2025-26 partial,
  flagged partial). Lockbox where the calendar gives one.
- Bet rule: fire when predicted close beats the opening price by
  >= 1pp (report 2pp too), one-sided, 8pp ceiling. Grade on realized
  CLV (prob CLV and EV-at-close) and outcome ROI, game-day-clustered
  Student-t CIs.
- Gates: the 7-layer recalibrated table from
  ~/workspace/beezy/argon-rulings/RUL-20261128-close-prediction-grading-verbatim.md
  (walk-forward column), plus the A1 leakage audit (must be 0) and the
  future-garble test per family.
- Passing the gates makes a family a Stage 2 shadow CANDIDATE only.
  Nothing is promoted, served, or staked by this sweep.

## Classification rules for the census

For each series, in order:
1. STRUCTURAL: is it a line market (over/under or spread/total/moneyline
   with an open quote and a closing panel on the same line)? Novelty
   markets (first basket, first/last touchdown, most points, safety,
   first challenge, result-after-period, race-to-X) are tested only if
   their rows carry a compatible line+price open/close structure;
   otherwise NOT TESTED, reason "novelty structure".
2. PANEL: is_open rows at scale and a closing panel deep enough for the
   eval-depth rule (n_books >= 4 on a meaningful share)? Otherwise NOT
   TESTED, reason "panel too thin" with the counts.
3. OUTCOMES: can results be joined (existing crosswalks for NBA/NHL;
   build measured crosswalks for NFL via nflverse GSIS, WNBA and
   NCAAB via ESPN/sportsdataverse box scores, team crosswalks for game
   lines)? Coverage below the 95% fail-closed bar = NOT TESTED, reason
   "outcome join below 95%" with the measured coverage.
4. HISTORY: enough seasons for the walk-forward split? Otherwise NOT
   TESTED, reason "insufficient history".
Everything passing 1-4 is TESTED with the full template.

Game-line series (moneyline, spread, total, and period variants) use
the same template at game level: team crosswalks instead of player
crosswalks, no player features; rest/schedule features only where
as-of verifiable.

## Prior-kill flags (carry in the census, do not hide)

- NBA assists and the NBA combo markets (points-assists,
  points-rebounds, rebounds-assists, points-assists-rebounds) were
  killed under the old outcome-model program. They are MEASURED here
  under the different close-prediction claim; a pass is flagged as
  contradicting a prior kill and gets no promotion path without the
  owner's separate call.
- NHL goals: dead for taking under RUL-20261127, retained there for
  RFQ fair-value calibration. Measured here for completeness, flagged.
- Blocked shots is not in the CORE set (withheld pre-2026 panel rule);
  it appears in the census as excluded upstream, not re-litigated.

## Execution discipline

- Work in ~/workspace/mlb-betting-modeling, branch feat/modeling-build1,
  on top of d330ebe. Props first (NBA, NHL remaining, NFL, WNBA,
  NCAAB), then game lines by sport.
- Families SEQUENTIALLY, memory released between them (this VM OOM'd
  once already). Checkpoint after EVERY family: append its result to
  docs/analysis/modeling_build1/sweep_results.json and update the
  census table in the results memo as you go, so partial progress is
  the record if the run is interrupted.
- Tests: reuse the build1 suites; add coverage for any new crosswalk
  or loader. Run the relevant suites before finishing.
- Commit in logical commits per sport batch.
- Final memo: ~/workspace/beezy/modeling-sweep-results.md with (1) the
  full 152-row census (series, status, verdict or reason, headline
  numbers), (2) per-family gate grids for everything tested, (3) a
  survivors list ranked by EV-at-close with sample sizes, (4) frozen
  SHAs. Plain language first in the memo's opening section.
