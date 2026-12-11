# Improvement build brief — make the close-prediction models work (Nov 28, 2026)

Owner directive (Luc, Nov 28, 12:47 CT): "Get the models to work.
Make improvements."

## Diagnosis this build is allowed to act on (all measured in Build 1,
## the audits, and the sweep)

1. The recurring failure is CONVERSION, not detection. NBA assists
   (+5.83% EV-at-close, -9.35% ROI), points-assists (+9.26% / -6.79%),
   points-rebounds (+6.73% / -22.80%) and points (+5.16% / -3.39%)
   find line movement but their fired bets lose. Gate 6 (fired slice
   trails the close) is the signature: a share of the fires are stale
   or off-market opens that get corrected, not genuine mispricings.
2. Training pairs are restricted to same-line open/close rows. When
   the line itself moves (6.5 to 7.5), the pair is dropped, throwing
   away exactly the rows where the market moved most.
3. The close predictor was tested ALONE. The owner's standing
   take-distinction doctrine says the +EV class is a conjunction:
   model edge AND price confirmation. Our served outcome models
   (MOD-02 blend) have never been combined with the close predictor.
4. The GLM is flat: no player-level shrinkage, no interactions. Thin
   player/book cells get the same weight as deep ones.
5. Rebounds (the one pass) has known soft spots: the Under slice ran
   -1.71% EV and the small BetMGM slice ran -3.67% EV, on inner data.

## Scope

IN: every NBA prop family the sweep TESTED (assists, blocks, points,
points-assists, points-assists-rebounds, points-rebounds, rebounds,
rebounds-assists, steals, threes). Rebounds is in scope for hardening
(item E) and as the control: its frozen clean-rerun verdict must be
reproduced exactly by the unchanged pipeline before any change is
read against it.
OUT: NHL and NFL (their binding constraints are data, timestamps and
sample size, not model class; this build does not pretend otherwise),
game lines (near-zero disagreement with opens is an efficiency fact,
not a modeling gap), novelty markets.

## The four changes (pre-registered; no others)

A. CONSENSUS-AT-OPEN + STALE-OPEN GUARD. For each flagged open,
   measure it against the contemporaneous panel: the other books'
   quotes for the same event/player/market/line within a window
   around the open timestamp (window set on inner validation from
   {15, 30, 60} minutes). Features: signed distance of the open from
   the contemporaneous consensus, panel depth at open, open's age
   rank among books. Candidate fire filter: drop fires whose gap is
   mostly explained by the open being off-consensus at open time
   (threshold set on inner validation only).
B. LINE-MOVE PAIRS. Extend pairing beyond same-line rows: where the
   closing panel quotes the open's line as an alternate line, pair
   the open with the closing price AT THE OPEN LINE. Report how many
   pairs this adds per family. Same-line results stay reported
   alongside for comparability.
C. OUTCOME-MODEL CONJUNCTION. For each family, a second fire rule:
   close-predictor fire AND the served outcome model's probability
   (the production blend used for that family, reconstructed as of
   the open from banked artifacts; if a family's served probabilities
   cannot be reconstructed as-of, that family is marked
   conjunction-unavailable with the reason, never approximated with
   future data) implies an edge of at least 2pp against the opening
   price in the same direction. Read as its own rule next to the
   plain 1pp rule.
D. PLAYER SHRINKAGE + INTERACTIONS. Hierarchical shrinkage on
   player and player-by-book cells (shrinkage strength from inner
   validation) and a small pre-declared interaction set: gap x side,
   gap x consensus-distance (from A), rest x form. No feature fishing:
   the set is this list.
E. REBOUNDS HARDENING (inner folds only): side-aware thresholds and
   a book-exclusion test, chosen on inner validation, frozen, then
   read once on Fold 2 next to the frozen original rule.

## Anti-overfit discipline (hard rules)

- ALL development, thresholds, windows, and shrinkage strengths are
  chosen on train + inner validation ONLY. Fold 2 (the 2025-26 grade
  season) is read exactly ONCE per family per rule at the end, with
  the full RUL-20261128 gate grid.
- If a change does not improve inner validation, it does not reach
  Fold 2 at all; the memo says so.
- Any idea that occurs to you AFTER seeing a Fold 2 number is
  exploratory: it may be recorded in the memo as a hypothesis for
  the forward shadow, never as a result.
- The as-of rule is unchanged and asserted per row, including for
  the new consensus-at-open features (contemporaneous means at or
  before the open timestamp plus the declared window BEFORE it,
  never after) and for reconstructed outcome probabilities.
- A family passes only on the full 7-layer grid, same as before.
  Passing makes it a Stage 2 shadow candidate for the owner, same
  as before. Nothing is promoted or served by this build.

## Deliverables

- Per-family before/after gate grids and fire economics (plain rule,
  +A guard, +C conjunction, +D model, and the combined stack where
  inner validation supports it) in
  docs/analysis/modeling_build1/improvement_results.json, original
  verdicts untouched.
- Memo ~/workspace/beezy/modeling-improvement-results.md: plain
  language first (what changed, which families moved, which did
  not, and whether Rebounds got stronger or the hardening failed),
  then the grids, pair-count gains from B, conjunction availability
  per family, and frozen SHAs.
- Tests for the new pairing, consensus, and conjunction code; the
  relevant suites green; commits per change (A, B, C, D, E).
