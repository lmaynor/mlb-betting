# MOD-50 pre-fit preregistration amendment — Dec 31, 2026

Lane: MOD-50 (nba-blocks-thick). Parent preregistration:
~/workspace/beezy/MOD-50-NBA-BLOCKS-THICK-2026-12-11.md (design, windows,
and bars B1–B4 frozen there Dec 11, 2026). Governing ruling:
~/workspace/beezy/argon-rulings/RUL-20261231-mod50-design-review.md
(Neon design review, Dec 31, 2026), which orders this amendment by name:
"Commit MOD-50-prereg-amendment-2026-12-31.md before the desktop run
locking Borrow 1's exact formula, Borrow 3's dev-frozen ok/limited/thin
thresholds, Borrow 4's columns, and explicit exclusion of Borrows 2 and 5
from the frozen MOD-50 fit."

This amendment is supplementary only. It edits NOTHING in B1–B4, the
frozen windows (fit 2022-10-18..2025-04-13; dev 2025-10-21..2026-01-31,
calibration only; frozen holdout 2026-02-01..2026-04-12, graded once,
minimum lined-n 2,500), or the design's feature blocks and NB fit.
variants_tried for the frozen MOD-50 headline fit stays locked at 1.

## 1. Track split (ruling Q3, adopted)

Track A (this run): historical fit and frozen holdout grade on the
verified 2025-26-complete bank, hard date ceiling max(game_date) ==
2026-04-12, executed on the desktop runner with the 1.5 GB
available-RAM floor enforced as a pre-flight assertion. Track B (the
2026-27 shotdetail refresh, forward-only, the precondition for Stage 2
BestBook shadow scoring) is NOT part of this run.

## 2. Borrow 1 — naive-floor comparator (non-gating diagnostic)

Exact formula, locked. For each graded player-game:

- rate36_floor = the player's causal priors-snapshot blk36 state
  entering the game (priors_v2_snapshots.blk36_mu; the same causal
  state the incumbent consumes; no rim features, no opponent profile).
- Minutes: the player's T2 minutes mixture for the game
  (t2_minutes_mixture regimes and weights, identical machinery to the
  main model), integrated by the same Gauss-Hermite quadrature.
- Count distribution: Negative Binomial with the main fit's role-tier
  dispersion alpha for the player's role tier (starter / rotation /
  deep bench, tiers as defined in §5 of the parent preregistration's
  fit spec: role_starter, else exp_minutes >= 12 = rotation, else deep
  bench) — the same dispersion machinery, per the comb's wording.
- Rung probability: P(blk > L) from that NB PMF at L in {0.5, 1.5, 2.5},
  minutes-mixture integrated, zero-minute mass conditioned out exactly
  as the main model conditions it (the banked T2 mixture is the
  minutes expectation conditional on playing; priced DNP rows are
  voids, excluded from grading and flagged is_dnp_priced).
- Calibration: the floor receives its own single Beta calibration fit
  on dev rows only (2025-10-21..2026-01-31), frozen before the holdout
  is touched — the house rule that each variant is graded with its own
  calibration. The main model receives its own single dev Beta
  calibration under the same rule (parent preregistration §4).

Settling test (non-gating): paired log loss of MOD-50 vs the floor on
identical frozen-holdout rows; pass = game-clustered LB95 > 0.
Player-clustered LB95 is reported alongside. Failing Borrow 1 while
passing B1 only through the non-inferiority band (-0.0003 < LB95 <= 0)
classifies the run as a rim-feature null and holds retirement for
explicit owner review even if B4 clears (ruling Q1 interpretive lock).

## 3. Borrow 4 — two-column accuracy report (non-gating diagnostic)

On identical frozen-holdout player-games (one row per player-game,
rungs deduplicated), report side by side: model mean (the NB mean of
the main model), floor mean (Borrow 1's mean), realized blocks; and
MAE + signed bias of each mean against realized, next to the log-loss
columns. A gain that lives only in distribution shape is identified
as such in the grade report.

## 4. Borrow 3 — support-level shard (mandatory panel column)

Support is measured entering the game, strictly causal: hist_games =
the player's prior banked regular-season games before game_date;
hist_minutes = the player's prior banked regular-season minutes before
game_date. Thresholds locked here, set from the dev window's
distribution (dev 2025-10-21..2026-01-31, 15,828 player-games:
hist_games deciles 24 / 81 / 110 / 165 / 202 / 240 at p10 / p25 / p33 /
p50 / p67 / p90; shares below 20 games 8.4%):

- thin:    hist_games < 20 OR hist_minutes < 400
- limited: not thin, AND (hist_games < 80 OR hist_minutes < 2,000)
- ok:      hist_games >= 80 AND hist_minutes >= 2,000

The column is stored on the panel as shard_support. Shard claim rule
(parent preregistration §5 + ruling Q4): a shard is a claim only at
n >= 100 settled rows with its paired interval entirely above zero
AND G >= 40 distinct games; smaller shards are leads, never verdicts.

## 5. Borrow 2 — EXCLUDED from the frozen fit (post-grade / dev-only)

Role-band shrinkage target for the blk36 rate prior is held strictly
as a post-grade, dev-only follow-up (MOD-50v2 candidate; +1 variant in
MOD-50v2 only, 0 in frozen MOD-50). It may not rescue a headline
B1–B4 failure on the spent 2026-02-01..2026-04-12 holdout.

## 6. Borrow 5 — REJECTED, out of scope

Physical-trait prior (height / position / wingspan-minus-height) is
excluded from MOD-50. Hard ban: no sourcing or scraping of external
wingspan data without prior license/terms clearance. Reopen condition
(future cycle only, not this run): already-held license-clean internal
bio fields on the dev thin shard, only if Borrow 3 exposes a material
thin-history calibration breakdown (|bias| > 3.0pp or ECE > 0.035)
that Borrow 2 fails to cure.

## 7. B1 interpretive lock (ruling Q1; B1's numbers unchanged)

B1 is reported under BOTH game-clustered and player-clustered 95%
bootstraps, plus the direct paired blend-level comparison
(blend(MOD-50, market) vs blend(MOD-29 v2, market) on identical
holdout rows). B1's frozen bar stands exactly as written in the
parent preregistration (paired gain > 0, game-clustered LB95 > -0.0003).

## 8. B4 two-stage execution (ruling Q2; B4's numbers unchanged)

- w_dev is fitted strictly on dev (2025-10-21..2026-01-31) against the
  de-vigged consensus and evaluated untouched on the frozen holdout.
- Stage 1 (this run): clearing B1–B4 (w* >= 0.10 with
  blended-beats-market LB95 > 0) PLUS blend(w_dev) independently
  beating the de-vigged consensus on the frozen holdout (paired
  ΔLL > 0, game-clustered LB95 > 0) promotes MOD-50 to SHADOW
  CO-RUNNER (RETIREMENT CANDIDATE) only. MOD-29 v2 (0.14) is NOT
  retired by this run.
- Stage 2 (not this run): BestBook forward-tape witness (>= 14 active
  game days, >= 300 settled rungs incl. >= 200 at 0.5 and >= 50 at
  1.5; >= 98% clean settlement; <= 1.0% crosswalk drops; 0
  monotonicity faults; |bias| <= 2.5pp and ECE <= 0.030; transfer
  parity vs incumbent) plus explicit owner sign-off, before any
  retirement recommendation.
- w* > 0.40 on the holdout triggers QUARANTINE_LEAKAGE_AUDIT
  automatically in the grade artifact: no pass is recorded until the
  ruling's 6-step audit clears; if a leak is found the holdout grade
  is VOID and confirmatory grading moves to untouched 2026-27 forward
  data; if all checks pass, the initial Stage 2 shadow weight is
  capped at min(w_dev, 0.25).

## 9. Execution locks for this run

- Inputs (SHA-256 parity verified between the canonical workspace and
  the desktop copy before fitting): player_game_repaired.parquet,
  priors_v2_snapshots.parquet, t2_minutes_mixture.parquet,
  team_game.parquet (game dates), the 2025-26-complete shotdetail bank
  (regular-season files 2022..2025), the BettingPros backtest-frame
  panel (nba_prices_blocks.parquet + nba_prices_blocks_books.parquet),
  rim_graded_priced_rows.parquet. All bulk transfers compressed
  (parquet is a compressed format; the shotdetail CSVs travel
  gzipped) per Luc's Dec 31, 2026 order.
- Pre-fit reconciliation of the 13,105 outcome-less panel rows into
  buckets (recovered outcome / DNP-void / unplayed date / active-player
  crosswalk miss), active-player misses <= 1.0% of the 13,105, panel
  SHA-256 locked in the run manifest, 100% key parity asserted on the
  holdout slice against rim_graded_priced_rows.parquet.
- Pre-fit assertions: 0 future-date feature violations, strict
  P(blk > L | M > 0) conditioning with PMF rung monotonicity on every
  row, de-vigged consensus witness only (cons_p_over as banked;
  verified against the per-book file), RAM >= 1.5 GB, date ceiling.
- Bootstrap: day/game-clustered and player-clustered, B = 2,000,
  seed 20261231, recorded in the run manifest with package versions
  and the SHA-256 of this amendment and of the run code.
