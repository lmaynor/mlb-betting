# OPS-102 bottom_up_v1 — NBA first-basket model (DEC-09 arm)

Bottom-up three-stage model for NBA first basket, built to the OPS-96 consult
spec (thick scope per the owner's Dec 7, 2026 direction) and registered as the
DEC-09 grader arm `bottom_up_v1` beside `classifier_v1`. The grader itself is
not modified; `grade_bottom_up.py` presents the arm's distributions to the
grader's own functions.

## Structure

- Stage 1, tip: Bradley-Terry jumper ratings (L2 logistic on rating
  differences) + home intercept + shrunk head-to-head residual. Jumper
  identified point-in-time from the starters by the deterministic rule
  (decayed jump count, center tiebreak, career jumps). Height cold-start was
  fork-tested and EXCLUDED (no dev gain). Referee identity is out (OPS-95
  measured the interaction null).
- Stage 2, team scores first: mechanistic alternating-possession closed form
  over shrunk per-possession scoring rates + 2-parameter Platt recalibration
  per variant (fork winner over the fitted anchor logit).
- Stage 3, scorer within team: conditional logit over the 5 starters +
  BENCH_OTHER, stacked variant coupling (shared weights; variant differences
  confined to free-throw-feature interactions). Admitted features are the
  locked list in `config/model_spec_v1.yaml`; Q1 stint-survival and opponent
  positional concession were built, ablation-tested on the dev window, and
  NOT admitted (no measured gain). Both variants (first point incl. free
  throws; first field goal only) are produced every run.

## Firewall

Burn-in seasons 2019-20/2020-21 seed feature state only, never training rows.
All tuning happened on 2021-22..2024-25 walk-forward folds. 2025-26 was a
frozen holdout run once after the config locked. Production fits train on
2021-10-19..2026-10-20 only: the judged 2026-27 live sample is never a
training row. Prices are witness/grading inputs only, never features.

## Runners (all guarded; plan mode unless --execute AND the env gate is 1)

Required env for GCS mode: `GCS_BUCKET` (or `MLB_GCS_BUCKET`) =
`concrete-crow-445205-m4-mlb-data`, plus GCP credentials. Without a bucket the
repo storage layer falls back to a local path and the runners see an empty
bank.

- `train_weekly.py` (gate `FIRST_BASKET_MODEL_TRAIN_ENABLED`): rebuilds state
  (hoopR mirror + ESPN backfill past the mirror end), refits with the locked
  spec, banks `FirstScorer/model_arms/bottom_up_v1/artifacts/`.
- `predict_slate.py` (gate `FIRST_BASKET_MODEL_ENABLED`): for each DEC-08
  priced game with a banked T-30 snapshot that has not tipped, composes both
  variants (scenario marginalization over injury-uncertain starters with the
  spec's fitted play rates; confirmed ESPN starters when posted), projects
  onto the grading book's listed set (floor 1e-4, renormalize), and banks one
  record per game under `FirstScorer/model_arms/bottom_up_v1/{date}/`.
  Idempotent; safe to run on a repeating intraday cadence across tip waves.
- `grade_bottom_up.py` (same gate): grades banked arm records with the
  grader's unmodified functions (merged outcomes view; runtime WAS->WSH patch
  documented in the module, real fix in PR #417).

Book-to-variant map: `config/book_rules.yaml` (FanDuel first_pt verified,
DraftKings first_fg verified, BetMGM first_fg, Bovada UNVERIFIED — its games
bank both variants and grade against neither).

Tests: `tests/test_first_basket_v1_guards.py` (leakage suite: future-corruption
invariance, price isolation, temporal firewall, variant-settlement pairing,
projection simplex/floor, guarded-runner no-op).

Research harnesses (`first_basket_v1/forks.py`, `forks2.py`, `holdout.py`,
`bp_prices.py`) reproduce the Step-1 fork tests, the frozen-holdout run, and
the BettingPros price test; they run from inside `first_basket_v1/` against a
lane data directory in the assemblers' table layout and are not part of the
nightly path.
