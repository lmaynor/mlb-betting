# Context pack: rebounds shadow arms, coded by Neon in the standing AI Studio chat
# Owner direction: Luc, Dec 2, 2026 ("route the rebounds shadow arms through Neon").
# Parent (Iggy) lands the returned code on disk and verifies it against real desk rows.
# Fires into the standing chat immediately after the tape-layer design consult returns
# (one job at a time in that conversation).

## The job

Write ONE self-contained Python module, `reb_shadow_arms.py` (stdlib + pandas +
numpy only), implementing the parallel shadow arms for the bottom-up rebounds
model (MOD-REB-v2) during its Dec 7-12 shadow race, exactly per
RUL-20261202-C Q3. The live props desk stays on the incumbent panel; these
arms score the SAME evaluations in parallel, read-only, and never touch desk
files or any order path.

## Inputs

1. Desk decision rows (JSONL), one per evaluation, schema (real field names
   from the running desk):
   strike, side ("yes" = Over), kalshi_yes_bid, kalshi_yes_ask, ask_side,
   depth_side, book_age_s, witness {n_books, source, p_mkt_over_median},
   inj_context, p_model_over (incumbent), p_model_side, fee_per_contract,
   net_edge_model_pp, reason, size_contracts, size_usd, t (epoch), ts (ISO),
   mode, date, ticker, game, player, open_line, p_glm, stack_e_fired,
   prob_source.
2. A per-slate REB-v2 probability file (JSONL or parquet; your module reads
   either): one row per player-market with at least
   {date, ticker, player, game, strike, p_reb_cal}
   where p_reb_cal is MOD-REB-v2's CALIBRATED P(Over). The raw model
   probability must never be consumed; if a row carries p_reb_raw instead of
   p_reb_cal, treat it as unpriced with reason MISSING_CALIBRATED_PROB.
   This file is produced by a separate row-builder; your module consumes it
   and accounts for every desk row that lacks a match (reason
   NO_REB_ROW) — hydration accounting is a graded output, not a detail.
3. Closing snapshots (JSONL), appended by the desk when a game leaves the
   pregame set: one row per evaluated ticker with the freshest pre-tip poll
   touch and a flag: CLOSING (usable), STALE_INPLAY (banked, excluded from
   closing use), NO_TOUCH (evaluated, never polled, null prices).

## Arms (all score identical input rows, on identical timestamps)

- Challenger_B1: p_blend = 0.23 * p_reb_cal + 0.77 * p_consensus; Over wall 0.48.
- Challenger_B2: same blend; Over wall 0.40 (isolates the [0.40, 0.48) slice).
- Sensitivity_B3: p_blend = 0.35 * p_reb_cal + 0.65 * p_consensus; Over wall 0.48.
- p_consensus: the panel probability for the same evaluation. Prefer the
  desk's panel field when present on the row; else witness.p_mkt_over_median.
  Record per row which source was used (field consensus_source). If neither
  exists, the row is unpriced for every arm (reason NO_CONSENSUS).

## Gating per arm (mirror the desk's Verification Layer order)

1. PRICE VERDICT FIRST: every row terminates in a logged price verdict
   (mirroring the desk's semantics: ask present, spread <= 4c, depth >= $10,
   book_age within the desk's freshness bound) BEFORE any probability gate
   is applied. A row that fails the price verdict is recorded with that
   verdict and is not gated further, but it IS counted.
2. EV floor: p_blend - ask_side - fee_per_contract >= +0.025 (exact fee from
   the row; no approximations).
3. Wall (Overs only): admitted only if p_blend < the arm's wall. Unders keep
   the desk's admitted band on p_blend: [0.20, 0.80] on the side probability.
4. A row passing all three is a FIRE for that arm (shadow only; sizes are
   annotation: quarter-Kelly on the frozen $302.47 bankroll against p_blend,
   recorded, never submitted).

## Outputs

- Per-arm decision JSONL in the desk's schema (same fields, values recomputed
  for the arm), plus: arm, w_model, wall, p_reb_cal, p_consensus,
  consensus_source, p_blend, price_verdict, unpriced_reason (null when priced).
  Every input row produces exactly one output row per arm. No silent drops.
- Per-slate summary JSON per arm: rows_in, rows_priced, unpriced by reason,
  price-verdict failures by type, fires, hydration_pct = rows_priced /
  rows_in, and the [0.40, 0.48) slice: candidate fires with p_blend in the
  slice (B2 makes these visible; B1 walls them out — the summary must still
  count would-be slice fires for B1 from its pre-wall stage).
- A grading function: given the arms' fire rows and closing_snapshots.jsonl,
  emit per-fire CLV (closing mid minus fire ask, signed by side; CLOSING
  rows only; STALE_INPLAY and NO_TOUCH fires are reported as ungradeable,
  counted, never dropped) and per-arm aggregates: n_fires, n_gradeable,
  mean CLV, slice-restricted mean CLV for [0.40, 0.48) fires, and the
  realized Over outcomes join key (ticker + date) so the Dec 13 bias read
  can be computed without re-touching raw files.

## Hard constraints

- Read-only against the desk directory; all outputs go to the module's own
  output directory (a CLI argument).
- No imports from the desk's order_path, no network calls, deterministic
  (seeded where stochastic), Python 3.11+.
- The Dec 13 decision rules these outputs must serve (do not implement the
  decision, implement the evidence): promotion needs >= 99% clean hydration,
  paired shadow log-loss vs incumbent, mean CLV >= +1.5c across >= 15
  REST-verified fires; wall relaxation needs >= 10 verified fires inside
  [0.40, 0.48) with mean CLV >= +1.5c and realized Over bias inside
  +-1.50pp. Your summary and grading outputs must make every one of those
  quantities a lookup.

## Return format

The full module code in one block, then a short note (under 200 words) on:
any schema assumption you had to make, and any place the spec above was
ambiguous and the choice you took. No other commentary.
