# Fleet Backtest Program — ordered by Luc, Dec 2, 2026

Luc's order (Dec 2, 07:49 CT): "Once all are complete start the backtesting."
Trigger: every build in the Dec 2 build queue (waves 1 to 4) is complete AND
parent-verified on disk. The backtest starts then, without waiting for a
second order. Per-build out-of-time grading inside each build lane does NOT
satisfy this program; this is the unified, price-facing pass over all of
them on one common frame, so the profitability question gets one comparable
answer per family.

## Scope (every model built in the Dec 2 queue)

- NBA: points, combos, rebounds (MOD-REB-v2), assists, threes, periods,
  steals, blocks, turnovers, double-doubles, tip-off props.
- NHL: saves (MOD-NHL-SV-v1.1), goals wiring, shots on goal, game lines,
  skater points, blocked shots.
- CBB: game lines (MOD-CBB-GL-v1).
- The ENGINE-01 trunk components are graded through their consumers, not
  separately; the trunk already has its contract validator and log-score
  grades.

## The frame (one frame for all families; reuses the Nov 16 promotion-audit frame)

1. Walk-forward, strictly out-of-time. The <s rule binds: every fitted
   parameter from seasons strictly before the scored season. No refitting
   inside the backtest; the backtest scores the models exactly as built.
2. Accuracy vs the market: paired log loss and ECE of the model against
   the devigged multi-book consensus (POWER devig) on the same rows, with
   game-clustered bootstrap standard errors (B=2,000). Report slope and
   bias per family and per strike bucket where the family has strikes.
3. Price-facing profitability: softest-line ROI with confidence interval
   at the best price actually quoted at decision time in the banked panel
   (no after-the-fact line shopping), median-book ROI as the second
   column. Where a Kalshi touch is the executable price, report CLV
   against the closing touch as well.
4. Blend test: the Tier-2 blend-uplift test per family (does adding the
   model at some weight in [0.15, 0.40] beat the panel alone, bootstrap
   95% lower bound above zero). This is the promotion-relevant number.
5. Every family gets a kill-ledger row: {slot, baseline_LL, treatment_LL,
   paired_SE, slope_before, slope_after, verdict}. No recorded paired
   test means UNVERIFIED, per the Dec 12 honesty gate, applied here early.

## Price and outcome sources (banked only; no invented prices)

- NBA props and game lines: BestBook normalized tape, Kalshi tapes, the
  props desk verification audit, and closing snapshots (live from Dec 2).
  Coverage is stated per family before any grade: where the banked price
  history is thin (the OPS-29 coverage gap is the known case), the family
  is graded accuracy-only and the report says so, in the BAND-CLV manner:
  ungradeable on price is a stated result, never silently skipped.
- NHL: the HF closing-odds file for 2025-26 (1,394 games, on disk), the
  RES-07 replay bank for saves and goals, official box scores from the
  pinned vintage for settlement.
- CBB: banked lines where they exist; otherwise accuracy grading against
  results with the price side marked ungradeable.

## Bars (the standing ones; the backtest reports pass/fail per family)

- Tier-2 bars per RUL-20261201-B: ECE under 0.030 (0.022 game lines),
  slope in [0.85, 1.15], |bias| under 1.25pp, blend uplift exists with
  bootstrap LB above 0.
- M1 promotion gate for any family the backtest would nominate:
  block-bootstrap CI on log-loss gain vs the strongest baseline excludes
  zero, ECE at most 0.025, at least 2,000 rows and 10 weeks, parsimony
  tie-break, publish the null on failure.
- Saves additionally against the RUL-20261202 Dec 6 bars.

## Deliverable

One consolidated report, verdict first per family (profitable on the
evidence / not profitable / ungradeable on price, with the numbers), plus
the kill-ledger file updated with every family's row. Parent verifies a
sample of each family's grading pipeline against its banked rows before
the report reaches Luc. Nothing is served, armed, or promoted by the
backtest itself; promotions remain ladder decisions for Luc.

## Sequencing note

Builds land in waves; the backtest does not start piecemeal per wave.
When the last wave-4 build is parent-verified, the parent dispatches the
backtest lanes (NBA families, NHL families, CBB) in parallel and reports
the consolidated result.
