
## §5. GAME LINES — NBA

Primary source: `docs/analysis/nba_confidence_gated_eval_2026-11-05.md`
(pre-registered protocol: `docs/analysis/gated_eval_methodology_2026-11-05.md`).
Replay of the production engine vs BettingPros closing quotes; dev seasons
2021-22 → 2023-24 (thresholds frozen on dev features only, outcomes never read),
held-out 2024-25 + 2025-26. Spot-verified against the committed
`held_results.json` (verdict NO; the −0.0176 cell is present). Leakage garble
test: clean at two cut-offs.

**Verdict: NO. No gate beats the closing line, and the sample is large enough
to say so.** 0 of 15 cells have a positive held-out log-loss gain; 0 of 15
passed the dev screen; max-T adjusted p = 1.000 (min). Every cell's 95% upper
bound on gain is ≤ +0.0007 nats vs the +0.001 break-even bar.

### 5a. Held-out cells (n, coverage, log-loss gain [95% CI], blend c (z), ROI at close [CI])

| Market | Gate | n | Cover | LL gain | c (z) | ROI close |
|---|---|---|---|---|---|---|
| moneyline | none | 2,641 | 100% | −0.0242 [−0.0339, −0.0144] | +0.08 (+0.9) | −4.9% [−10.2, +0.4] |
| moneyline | EDGE (top-quartile disagreement) | 665 | 25% | −0.0668 [−0.0992, −0.0343] | +0.11 (+1.1) | −0.8% [−12.5, +11.0] |
| moneyline | SD (low rating uncertainty) | 838 | 32% | −0.0295 [−0.0480, −0.0110] | +0.09 (+0.7) | −11.0% [−21.0, −1.0] |
| moneyline | AGREE | 1,772 | 67% | −0.0343 [−0.0480, −0.0205] | +0.06 (+0.7) | −4.9% [−11.5, +1.8] |
| moneyline | PHASE (both teams ≥20 GP) | 2,021 | 77% | −0.0323 [−0.0434, −0.0213] | −0.04 (−0.4) | −7.8% [−14.0, −1.6] |
| moneyline | COMBO | 500 | 19% | −0.0895 [−0.1257, −0.0533] | −0.01 (−0.1) | −8.9% [−22.0, +4.1] |
| spread | none | 2,556 | 100% | −0.0305 [−0.0409, −0.0201] | +0.06 (+0.8) | −4.5% [−8.1, −0.9] |
| spread | EDGE | 677 | 26% | −0.0955 [−0.1293, −0.0618] | +0.02 (+0.2) | −4.7% [−11.9, +2.6] |
| spread | SD | 822 | 32% | −0.0387 [−0.0595, −0.0178] | +0.05 (+0.5) | −6.1% [−13.0, +0.8] |
| spread | AGREE | 1,788 | 70% | −0.0434 [−0.0579, −0.0288] | +0.04 (+0.5) | −4.6% [−9.1, −0.2] |
| spread | PHASE | 1,957 | 77% | −0.0381 [−0.0504, −0.0258] | −0.02 (−0.2) | −6.7% [−11.0, −2.4] |
| spread | COMBO | 536 | 21% | −0.1121 [−0.1504, −0.0739] | −0.04 (−0.5) | −7.0% [−15.0, +1.1] |
| total | none | 2,416 | 100% | −0.0247 [−0.0352, −0.0142] | +0.08 (+0.9) | −2.4% [−6.2, +1.4] |
| total | EDGE | 497 | 21% | −0.1034 [−0.1460, −0.0609] | −0.00 (−0.0) | −4.9% [−13.5, +3.8] |
| total | SD | 766 | 32% | **−0.0176 [−0.0358, +0.0006]** | +0.21 (+1.4) | +0.1% [−6.5, +6.8] |
| total | AGREE | 1,544 | 64% | −0.0383 [−0.0542, −0.0223] | +0.05 (+0.6) | −2.7% [−7.6, +2.2] |
| total | PHASE | 1,838 | 76% | −0.0260 [−0.0387, −0.0134] | +0.09 (+0.9) | −2.0% [−6.5, +2.4] |
| total | COMBO | 386 | 16% | −0.1064 [−0.1574, −0.0553] | +0.02 (+0.2) | −3.1% [−13.1, +6.8] |

The profit-by-confidence-bin story is uniform: **confidence makes it worse.**
The EDGE gate (the model's largest disagreements with the line) is −0.067 /
−0.096 / −0.103 by market vs −0.024 / −0.031 / −0.025 ungated — the big
disagreements are mostly the engine's own noise. The least-bad cell (total,
SD gate) still loses; its ROI at close (+0.1%, CI [−6.5, +6.8]) is the only
non-negative ROI in the table and its CI covers the whole plausible range.
Power note: detecting a true +3% ROI needs 6,000–16,000 gated games
(16–67 seasons at these gate rates); only a forward test with one frozen gate
adds information. Ungated harness cross-check (2026-11-04, 2025-26 only):
ML −0.021 (z −2.7), spread −0.035 (z −4.1), total −0.027 (z −3.5); ECE model
0.10–0.13 class vs market ~0.01 — the engine is badly overconfident.
Code already encodes this verdict: NBA game-line systems are barred from the
Official Card unless explicitly validated (`ev/daily_card.py`).

## §6. GAME LINES — NFL

Primary source: `docs/analysis/nfl_confidence_gated_eval_2026-11-05.md` (same
pre-registered protocol). Replay from 2018 (Kalman + PBP features + key-number
matrix) vs nflverse closing lines (one price per game, undocumented book, so
best price = close price; no CLV computable). Dev 2021–2023, held-out
2024–2025. Garble test clean.

**Verdict: INCONCLUSIVE, with no evidence for any gate.** 0 of 14 cells
positive; 0 of 14 passed the dev screen; max-T min p = 0.991. It is not NO
only because the gates are small (79–268 held-out games; minimum detectable
gain 0.037–0.15 nats): the data rule out a LARGE edge, not a modest one.
Settling a true +3% ROI by backtest needs 4,000–11,000 gated games
(50–280 NFL seasons). 

### 6a. Held-out cells

| Market | Gate | n | Cover | LL gain [95% CI] | c (z) | ROI close [CI] |
|---|---|---|---|---|---|---|
| moneyline | none | 543 | 100% | −0.0398 [−0.0638, −0.0158] | +0.02 (+0.1) | −5.8% [−14.6, +3.1] |
| moneyline | EDGE | 157 | 29% | −0.1160 [−0.1945, −0.0375] | −0.01 (−0.1) | −8.2% [−28.3, +11.9] |
| moneyline | SD | 166 | 31% | −0.0256 [−0.0592, +0.0080] | +0.18 (+0.9) | −1.5% [−15.4, +12.4] |
| moneyline | AGREE | 268 | 49% | −0.0699 [−0.1087, −0.0310] | −0.01 (−0.1) | −11.2% [−23.0, +0.5] |
| moneyline | PHASE (week ≥6) | 388 | 71% | −0.0507 [−0.0799, −0.0215] | −0.14 (−0.8) | −10.8% [−21.6, +0.1] |
| moneyline | COMBO | 94 | 17% | −0.1469 [−0.2467, −0.0471] | −0.12 (−0.5) | −17.3% [−43.2, +8.5] |
| spread | none | 539 | 100% | −0.0326 [−0.0591, −0.0061] | +0.18 (+1.5) | +1.2% [−6.6, +8.9] |
| spread | EDGE | 155 | 29% | −0.0798 [−0.1655, +0.0059] | +0.21 (+1.5) | +7.5% [−7.5, +22.5] |
| spread | SD | 165 | 31% | −0.0067 [−0.0524, +0.0391] | +0.42 (+1.7) | +7.8% [−5.9, +21.5] |
| spread | AGREE | 267 | 50% | −0.0573 [−0.1048, −0.0099] | +0.17 (+1.3) | −0.4% [−9.9, +9.0] |
| spread | PHASE | 384 | 71% | −0.0443 [−0.0754, −0.0133] | +0.08 (+0.6) | −2.3% [−11.6, +7.0] |
| spread | COMBO | 96 | 18% | −0.0958 [−0.2059, +0.0143] | +0.19 (+1.2) | +10.1% [−7.1, +27.2] |
| total | none | 541 | 100% | −0.0418 [−0.0679, −0.0158] | +0.11 (+0.9) | −1.0% [−9.2, +7.2] |
| total | EDGE | 104 | 19% | −0.1483 [−0.2479, −0.0487] | +0.07 (+0.5) | +1.0% [−14.0, +16.0] |
| total | SD | 166 | 31% | −0.0240 [−0.0747, +0.0266] | +0.26 (+1.1) | −2.0% [−19.6, +15.7] |
| total | PHASE | 385 | 71% | −0.0432 [−0.0743, −0.0121] | +0.11 (+0.8) | +0.3% [−8.5, +9.1] |
| total | COMBO | 79 | 15% | −0.1446 [−0.2640, −0.0252] | +0.08 (+0.5) | +1.7% [−16.0, +19.5] |

(Total AGREE and both DQ cells are not applicable / degenerate by design.)
Same dose-response as NBA: EDGE gate is worse than ungated in 3 of 3 markets.
Spread ROI at close is positive in 3 cells (+7.5/+7.8/+10.1%) but every CI
spans roughly −7% to +27% on 96–165 games while the same cells LOSE on log
loss — noise, not signal.

### 6b. Point-forecast bias, 2021–2025 (the pre-fix measurement behind the owed re-run)

Source: `docs/analysis/game_line_harness_2026-11-04.md` (#183). Full-period
replay, n≈1,330–1,355 per market: ML log-loss gain −0.040 (z −5.8), spread
−0.034 (z −4.0), total −0.063 (z −6.3). Margin RMSE 13.27 (engine) vs 12.63
(line); total RMSE 13.80 vs 13.08. **The engine's total sits 0.55 to 4.05
points ABOVE the line in every season, +2.45 pooled.** Probabilities are
overconfident (ECE 0.10 spread / 0.13 total vs 0.006 / 0.015 market), and
49–66% of games land in the 8%+ "edge" bucket — the winner's-curse shape.
PR #183 fixed a real production bug on this path (`.mean()` over nflverse's
STRING `play_clock` column raised on real data; the fix coerces numeric and
derives elapsed-seconds-per-play from `game_seconds_remaining` diffs).
**Re-run verdict (Nov 10, 2026, full 2021–2025, post-fix main @ 3429be5,
plus a controlled pre-fix A/B): the bias is UNCHANGED — pooled total bias
+2.4540, and the post-fix and pre-fix outputs are byte-identical.** The
fixed field (`seconds_per_play`) is never read by the total computation:
in this replay the engine's expected total is a constant 47.00 for all
1,359 games (the margin-only Kalman observation loads symmetrically, so
each team's offensive rating stays exactly equal to its defensive rating),
and the pooled bias is simply 47.00 minus the mean closing total (44.55).
Per-season total bias: 2021 +0.55, 2022 +2.90, 2023 +4.05, 2024 +2.65,
2025 +2.12 — tracking each season's closing totals, as the arithmetic
implies. Log-loss gains reproduce exactly (ML −0.040, spread −0.034,
total −0.063). Full report: `nfl-gamelines-rerun.md` in this folder.
Fixing the bias requires an engine change (identify offense vs defense
separately, or wire pace into the total); no such change has been made.

## §7. GAME LINES — NHL

Source: `docs/analysis/nhl_game_line_harness_2026-11-05.md`. BettingPros game
lines backfilled from its public API (2021-01 → 2026-11-04, written to GCS by
owner authorisation): closing-consensus proxy = each book's last quote
(median last change 42 min pre-drop; not Pinnacle, not a time series).
Engine replayed as deployed, day by day.

**Verdict: the engine loses to the closing line on all three markets, in
every one of the 21 season x market cells.** Five full seasons
(2021-22 → 2025-26):

| Market | n | Log-loss gain (z) | Blend c (z) | ECE model / market |
|---|---|---|---|---|
| moneyline | 6,740 | −0.0284 (−8.6) | within 1.3 se of 0 (pooled range 0.02–0.06, z 0.1–1.2) | 0.083 / 0.011 |
| puck line | 6,739 | −0.0315 (−10.0) | same | 0.054 / 0.012 |
| total | 6,394 | −0.0178 (−6.9) | same | 0.076 / 0.012 |

(Pooled incl. the 2020-21 and 2026-27 stub seasons: n 7,866 / 7,862 / 7,426;
gains −0.0288 / −0.0310 / −0.0199.) No blend weight is distinguishable from
zero: there is no sign the engine knows anything the line does not. The
engine is also badly overconfident (ECE 5–8 points vs the market's ~1).
Robust to Coyotes-as-Utah replay, 6-hour freshness filters, ≥5 books, and
dropping the softest book.
One lead, explicitly NOT an edge: against OPENING quotes the engine's lean
predicts the direction of the same book's close (same-line price CLV vs the
blind control: +0.88% / +0.51% / +0.56%, z +10.7 / +6.6 / +7.8), but realised
ROI at the open is still negative (−2.6% / −1.6% / −3.5%) and no ROI-vs-blind
difference exceeds 2.0 se. The doc's read: "an over-confident model that
shares the market's priors" — its lean aligns with where the market is GOING,
not with where value remains at the close.
Known input gaps (named in the doc): no confirmed-goalie input historically
(the biggest known missing input), and an `ARI` team-code hole that made
~301 Coyotes games unpriceable in the replay (fix is its own PR; verdict
unchanged under the as-Utah replay).

## §8. GAME LINES — MLB

**No evaluation exists.** There is no `mlb/game/market_eval.py` run on record
and no closing-line study of the MLB game engine in `docs/analysis/`; the
sport-agnostic harness (`mlb_core/eval/market_scoring.py`) has been run for
NFL, NBA and NHL only. MLB game lines therefore have the same status as MLB
props (§4): gated by label in the product, unmeasured in the record. The
season is over (ended Oct 28, 2026); a first evaluation is a spring-2027
prerequisite, not a current decision input.

## §9. Cross-cutting: what the whole record says

1. **Information ≠ money.** Blend c is real on NBA threes/rebounds and all
   four trained NHL stats, yet settled ROI is positive in exactly one pooled
   read (NHL trained saves) and that read flips sign by season. The vig and
   the margin absorb small information advantages everywhere else.
2. **Confidence gates backfire on game lines.** In both gated evals, the
   biggest model-vs-market disagreements are the model's worst rows
   (NBA EDGE −0.067..−0.103 vs ungated −0.024..−0.031; NFL EDGE −0.080..−0.148
   vs −0.033..−0.042). "Bet when the model disagrees most" is measured poison
   on game lines; the props funnel reaches the same conclusion from the other
   side (model_edge-only scoring is negative at every cut, Nov 9 calibration).
3. **The positive backtests decay.** NBA blend c halves across four seasons;
   its ROI concentrates in 2022–2023 and straddles 0 by 2024–2025; the live
   forward audit then loses at nearly every edge bin. Any surface whose case
   rests on a pooled multi-season number must be re-read per season.
4. **Best-price numbers flatter everything.** The no-model shopping control
   captures most best-price ROI (NBA props: +15.9% vs blend +9.2% at ≥3%).
   Median-price, control-adjusted numbers are the only ones in this audit
   treated as evidence.
5. **The funnel, not the model, is what currently produces the card.** With
   the full gate stack, output is ~2 officials/day (all NBA in the measured
   window) from a candidate pool whose pre-stack record at the chosen cut is
   +7.0% on n=62. NHL trained volume (live since Nov 9) and NFL hierarchical
   volume (~0.5/board day) are the two unmeasured additions.
6. **Two surfaces have never been measured at all** (MLB props systems, MLB
   game lines). The one owed re-measurement is settled (Nov 10, 2026): the
   NFL +2.45 totals bias survives the PR #183 fix unchanged, because the
   fixed field is never read by the total computation — the replay's engine
   total is a constant 47.00 (see §6b and `nfl-gamelines-rerun.md`).
