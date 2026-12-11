# Modeling Build 1 — brief (Nov 27, 2026)

Architecture: Argon RUL-20261127 (verbatim at
~/workspace/beezy/argon-rulings/RUL-20261127-modeling-architecture-verbatim.md),
as amended by Luc's three directives of Nov 27, 2026, which override the
verbatim where they conflict:

1. OUTSIDE DATA IS A REAL INPUT, not a shrunk offset only. Injuries,
   availability, rest, recent form, and game-log context enter as features
   under the same point-in-time discipline as the odds.
2. FREE DATA ONLY. Closing (daily snapshot) odds are the price data. No
   Odds API, no paid bundles, no intraday odds features.
3. CLOSING-LINE DOCTRINE (Luc): the modeling target is the closing line.
   If our number beats the opening price, we have found EV and should bet.
   Phase 1 therefore builds the close predictor first.

Inputs (read these before writing code):
- Cleaned library: ~/workspace/beezy/bettingpros-library-v1/ (manifest.json +
  reader.py; junk series excluded, puck line unified, team column is NOT a
  join key anywhere). If the manifest is not yet on disk when you start,
  work from the profile memo and note the dependency in your results memo.
- Data profile: ~/workspace/beezy/bettingpros-library-profile-2026-11-27.md
- Outside-data inventory: ~/workspace/beezy/outside-data-inventory-2026-11-27.md
  (critical facts: BettingPros player_id is a THIRD id space with no banked
  crosswalk — building and measuring it is critical-path; the NBA official
  injury-report PDF archive is the strongest point-in-time asset we own;
  NHL outcomes carry native player_id; masters/mirrors are post-game truth,
  only dated as-of assets may be used as pre-game features.)
- Named repos eval: ~/workspace/beezy/named-repos-data-eval-2026-11-27.md
  (shufinskiy/nba_data = NBA outcome backbone; sportsdataverse-py = NCAAB/NHL
  loader, pin or pull release files directly, data only not its models;
  ncaahoopR dict = team-name crosswalk support.)

## Phase 1 deliverables (this run)

Families: NHL Shots on Goal, NHL Assists (adopted Nov 25 split), NBA
Rebounds, NBA Points. NHL Saves is an untouched annex until Dec 21.

1. SCHEMA ANSWER, with evidence: do the BettingPros panels carry flagged
   opening rows (is_open or equivalent in the props schema)? If yes, open =
   flagged open snapshot, close = last pre-game snapshot. If no, open =
   first-seen snapshot per (event, player, market, book) and close = last
   pre-game snapshot; report the distribution of snapshots per event so the
   construction's honesty is visible.
2. PARENT-BOOK DEDUP TABLE: collapse shared-feed skins into parent_book_id
   across all eras (identical line/price incidence > 90% = same parent);
   every consensus/depth number downstream uses parent books only.
3. PLAYER CROSSWALKS: BettingPros player_id to NBA-stats/ESPN ids (NBA) and
   to NHL ids, built deterministically, with MEASURED join coverage per
   family. Fail closed: any family under 95% coverage on main lines does
   not train; report it instead.
4. JOINED DATASET per family: opening panel + closing panel + outcome +
   point-in-time outside features (NBA: official injury archive status as
   of the tip-minus-30-min rule already in code; rest days and recent form
   from schedules/game logs computed only from games before the target
   game; NHL: starter flags and prior-games form likewise). Drop the
   BettingPros team column on read. Pushes excluded from binary labels,
   retained separately. Manifest exclusions enforced.
5. MODEL A — CLOSE PREDICTOR: predict the closing de-vigged consensus
   probability (parent-book weighted) from the opening snapshot: opening
   panel structure (per-book offsets from open consensus, dispersion,
   depth), book identity effects with hierarchical shrinkage, and the
   outside features above. Model class: regularized GLM on the log-odds
   residual (close minus open) as the production candidate, benchmarked
   against a monotone-constrained shallow LightGBM under the same rule as
   Argon's Head 2 (ship the GLM unless the GBDT clears paired log-loss by
   >= +0.0010 nats, z >= 2.0 date-clustered, inside the slope band).
   Exponential time decay (half-life tuned on validation only).
6. WALK-FORWARD, Argon's folds: Fold 2 primary (fit through 2024-25, tune
   on validation inside fit, grade untouched on full 2025-26) and Fold 3
   lockbox (fit through 2026-11-15, score once on 2026-11-16..26). Assert
   max(train_date) < min(grade_date) in code, and include the future-garble
   test (garbling rows on/after day t leaves day-t predictions
   bit-identical).
7. CONTROLS on the identical sample: (a) the open consensus itself
   (no-model), (b) calibration-only (intercept+slope on open consensus).
8. BET RULE + GRADE: bet when predicted close beats the available opening
   price by more than a stated cost threshold (report results at 1pp and
   2pp gaps). Grade on realized closing-line value (price taken vs realized
   close) AND outcome ROI at the taken price, game-day-clustered Student-t
   CIs. Report fire rate per family per week.
9. RESULTS MEMO at ~/workspace/beezy/modeling-build1-results.md: plain
   language first; per family: join coverage, n, G (game days), close
   log-loss gain vs both controls with z, calibration slope, ECE, mean
   realized CLV with CI, ROI with CI, fire rate; frozen code SHA and
   manifest SHA so the numbers can be independently re-run. Coder numbers
   are advisory until re-run; say so in the memo.

## Pre-registered bars (adapted from Argon Stage 1 to the close target)

- Close-prediction log-loss gain >= +0.0015 nats (z >= 2.0) vs open
  consensus AND >= +0.0005 nats (z >= 1.65) vs calibration-only, on
  2025-26 OOS, n >= 2,000 rows, G >= 60 (lockbox: n >= 200, G >= 8).
- Calibration slope in [0.75, 1.33]; ECE <= 0.015.
- Bet rule: mean realized CLV > 0 with 95% lo CI > 0 at the 1pp threshold;
  fire rate >= 5 plays/week/family.
- Hard kill per family: slope outside band, ECE > 0.015, log-loss gain vs
  calibration-only z < 1.0, or negative mean CLV. A killed family is
  reported as killed, not tuned until it passes.

## Never (from Argon, standing)

No standalone GBDT outcome models mixing box scores and panel features to
replace served engines. No intraday CLV targets from daily snapshots beyond
the open-to-close construction above. No harder-than-main rungs, no
one-sided milestones, no Novig x NHL SOG taking, no revivals of the Nov 25
killed families (NBA assists, NBA combos, NBA threes as a taker, NHL goals
as a taker, NHL alpha(x)). NHL goals and NBA threes may appear only as
RFQ fair-value legs in a later phase, not here. No training on
manifest-excluded series. Nothing live: no pricer weights, no stakes, no
serving changes in this build.

Phase 2 (NOT this run; dispatched after phase 1 verifies): Argon's
outcome-anchored fair-value head and the winner's-curse residual head,
consuming phase 1's crosswalks, dedup table, and close predictions.
