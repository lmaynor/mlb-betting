# Argon session — model profitability consult

You are the technical decider for beezy.fyi's betting models. The owner (Luc)
has set the strategy frame; your job in this session is to issue directions,
not commentary. An engineer agent (Muse) will execute your directions
exactly, through pull requests you later review, and measured results will
come back to you in a later session. You have no repository access: everything
you need is in this document. If a direction needs a number that is not in
this document, say which number and how to compute it; do not assume it.

## The mandate (owner, Nov 10, 2026 — fixed, do not relitigate)

- beezy does NOT need a playable line for everything. The goal is OCCASIONAL
  edges in SOFT markets: low-attention markets priced lazily (the working
  example: NHL goalie saves, where a workload model meets lines set off simple
  averages). A day with zero plays is the system working, not failing.
- Selectivity beats coverage. Quality gates stay strict; volume is an output
  to report, never a target to chase.
- Your maximum value is on MODEL PROFITABILITY: where can a real,
  repeatable edge come from, what should be built or changed to get it, and
  what should stop.

## Budget rule (owner — state your directions inside it)

- Reallocating what beezy already spends is allowed; NEW paid data sources
  are probably not. Free sources first ("lots of free stuff around").
- Current data spend (full inventory in the data/methods pack): verified
  paid spend is ParlayAPI at $5/month for its base tier; the account now runs
  a 100,000-credit/month plan whose dollar price is NOT in the written record
  (unverified). The Odds API is on its free tier — its $30/month plan is a
  tested fallback bench, not current spend. Everything else consumed is $0
  as evidenced.

## Decisions already locked (do not reopen without new data)

- Confluence score cut is 40 (lowered from 68 on Nov 9, 2026 calibration
  evidence; the MLB validated-systems path keeps its own 68).
- Signal allowlists as measured Nov 9, 2026: NBA props {threes, rebounds,
  assists}; NHL board engine {saves} only; NHL trained models {goals,
  assists, points, saves}; NFL hierarchical {rush_yds, rec_yds, pass_tds}
  (rec_yds/pass_tds provisional, with armed removal triggers: at n=20 settled
  officials per stat, remove if ROI < −5% AND mean CLV <= 0%).
- NHL trained models are LIVE on the board (NHL_TRAINED_PROPS=1, flipped
  Nov 9, 2026 after the serving study's four preconditions verified).
- PRs are built open and merged only on your verdict.

## How to answer (required output shape)

1. NUMBERED DIRECTIONS, each executable by an engineer agent without further
   interpretation: what to build/change, in which surface, in what order.
2. A PRE-REGISTERED SUCCESS TEST for each direction: the metric, the sample,
   the threshold, and the date or sample size at which it is judged — fixed
   now, before any result exists.
3. Explicit STOP / KILL recommendations: surfaces, stats, or workstreams to
   shut down or stop spending effort on, each with the evidence from this
   document that justifies it.
4. A RANKING of your directions by expected value, with the reasoning in one
   or two lines each.
5. Anything you judge UNMEASURABLE or mis-measured in the evidence, named
   plainly, with the measurement that would settle it.


## This session: GAME LINES

The complete game-lines evidence follows this brief (NBA gated eval, NFL
gated eval + the totals-bias record, NHL harness, MLB gap, and the
cross-cutting section). Direct the game-lines strategy under the mandate.
In particular, rule on:

- NBA: the pre-registered verdict is NO with power. Is there ANY remaining
  game-line hypothesis worth one frozen forward test (the study itself names
  that as the only thing that could add information), or is NBA game lines a
  clean stop? If a forward test: name the single gate, frozen in advance.
- NFL: the verdict is INCONCLUSIVE because the gates are small, and the
  point forecasts are worse than the line in every season with a documented
  totals bias. Direct: fix-and-retest, freeze one gate forward, or stop.
  State what the +2.45 totals-bias re-run result (companion analysis) does
  or does not change.
- NHL: negative on all markets in all seasons at n≈6,400–6,740, blend c ≈ 0,
  BUT the engine's lean predicts open→close movement (CLV vs blind control
  +0.5..+0.9%, z 6.6–10.7) without converting to ROI. Is an opening-line /
  early-market product (bet the open before the market finishes moving) a
  real soft-market shape here, and what forward test with timestamped picks
  would prove or kill it?
- MLB game lines have never been evaluated. Direct whether a closing-line
  evaluation is a spring-2027 prerequisite before the engine prices another
  season, and what it must report.
- Across all four: the EDGE gate (biggest disagreements) is the worst cell
  in both gated evals. Rule on whether ANY confidence gating survives, and
  if so in what form.

---
# Beezy surface audit: the honest measured record, every surface (built 2026-11-10)

Purpose: the complete evidence base for the Argon model-profitability consult. Every
number below is quoted from a named source document in the repo
(`docs/analysis/…`, commit main @ 3429be50) or from the two Nov 9, 2026 measurement
files in `~/workspace/beezy/`. Nothing is summarized away: sample size and date range
sit on every row, thin or stale evidence is flagged on the row itself, and surfaces
with NO measurement say so instead of borrowing a verdict from a neighbour.

How to read the metrics:
- **Log-loss gain** (game lines) = market log loss minus model log loss, paired,
  date-clustered. Positive = model better than the closing line. A break-even-sized
  edge is about +0.001 nats (the vig). Verdict rule in the gated evals: YES = a gate
  cell survives Holm at p<.05 with blend z>1.645 and ROI at close >0; NO = nothing
  confirmed and every cell's 95% upper bound is below +0.001; INCONCLUSIVE otherwise.
- **Blend c** (props) = the weight a logit blend puts on (model − market) with the
  market coefficient fixed at 1. c > 0 means the model carries information the market
  lacks; the repo's admission bar is c >= 0.08. c measures information, NOT profit:
  several surfaces have real c and negative ROI (the book's margin absorbs it).
- **ROI** is flat 1-unit stakes at the stated price (median book, or best book where
  labelled). Best-book ROI is systematically flattered by line shopping: the
  no-model both-sides control earns most of it (NBA: control +15.9% at best price at
  a 3% threshold vs the blend's +9.2%; game-line harness NBA control −2.0% at best
  vs −6.2% at median). Read best-price ROI against its control or not at all.
- **CLV** exists only where open and close prices pair up. Most BettingPros history
  is a single last snapshot per day, so CLV is mostly NOT computable from it; where
  it is missing the row says so.
- All repo studies are labelled UNVALIDATED research by their own authors. Dates
  below are the study dates and the data windows they scored.

## Headline: surface x best honest number

| Surface | Best honest number | What it actually proves |
|---|---|---|
| NHL props, trained model, SAVES | Blend c +0.75 (t 7.3), log loss 0.6879 vs market 0.6920, n=7,350 (BettingPros 2022-10→2026-10 walk-forward). ROI5 at best price +7.2% pooled but +12.2% (2024 season) / −1.5% (2025 season): regime-dependent, study's own verdict UNDETERMINED. Paper-track week Nov 2–8, 2026: saves is the only stat whose model log loss beat the market (0.6770 vs 0.6933). | The only surface with both information AND a positive (unstable) ROI read. Not yet a proven edge. |
| NHL props, trained model, GOALS | Log loss 0.4094 vs market 0.4107 (model ahead), c +0.37 (t 5.8), n=52,783. ROI5 −0.2%. | Real information, no money after the margin. |
| NBA props, market-anchored blend, REBOUNDS + THREES | Blend at median price, edge ≥3%: rebounds +5.0% ROI (95% CI [+1.7, +8.5], n=2,604), threes +6.3% (CI [+2.8, +9.6], n=2,495), scored seasons 2022–2025, no-absence variant. But c is decaying (rebounds fit c 0.22→0.13, threes 0.37→0.18 across 2022→2025 fits) and 2024/2025 season reads straddle 0. The engine ALONE loses −1.6%/−1.7% on the same slices; forward audit (Oct 20–Nov 1, 2026, live board) rebounds −7.2% (n=259), threes −3.5% (n=225). | Historical blend profit that the live forward record does NOT confirm. |
| NFL props, hierarchical engine | Pricing skill at real BettingPros lines vs the baseline engine: rec_yds d_logscore +0.1766 (se 0.0129), n=3,329, holdout +0.1709; pass_tds +0.0237 (se 0.0067), n=1,075, holdout +0.026; rush_yds blend c +0.25 (t 2.9). Settled betting record: none (3 funnel candidates in Oct 27–Nov 9, 0 publicly settled). | Skill at pricing, zero settled profit evidence. |
| Daily Play funnel as a whole (all props) | Score cut 68→40 calibration, Nov 4–9, 2026: at cut 40 the pre-stack candidate pool is n=62 settled, WR 51.6%, ROI +7.0%; post-stack n=8, 6–2, +61.1%. The no-gate pool is −11.1% (n=106). Every official in the window was NBA. | A small, heavily gated trickle; the positive post-stack sample is 8 bets. |
| NBA game lines | Confidence-gated eval verdict: NO. 0 of 15 cells positive; best cell (total, low-uncertainty gate) −0.0176 log-loss gain, 95% upper bound +0.0006 < +0.001 break-even bar. n=2,416–2,641 per market, held-out 2024-25 + 2025-26. | Measured negative, with enough power to say so. |
| NFL game lines | Gated eval verdict: INCONCLUSIVE (no evidence for any gate). Ungated log-loss gain −0.033 to −0.042 (held-out 2024–2025, n≈540/market). Point forecasts worse than the line every season 2021–2025; engine totals biased +2.45 points above the line pooled (pre-fix measurement, 2026-11-04). | No edge shown; too little power to rule a modest one out. |
| NHL game lines | Loses on all 3 markets in every season 2021-22→2025-26: pooled log-loss gain ML −0.0284 (z −8.6), puck line −0.0315 (z −10.0), total −0.0178 (z −6.9); n≈6,400–6,740 per market on full seasons. Blend c within 1.3 se of 0 everywhere. | Measured negative, large sample. |
| MLB props / validated systems | NO settled performance table exists in the repo's analysis record. The gate exists in code only (see §5). | Unmeasured. |
| MLB game lines | NO closing-line evaluation exists in the repo's analysis record (no mlb market_eval harness was ever run; the sport's eval directory holds only the shared sport-agnostic tooling). | Unmeasured. |
| NHL props, board engine (empirical) | Skater stats c +0.03/+0.06/+0.03 (goals/assists/points) — below the 0.08 admission bar; forward funnel Oct 27–Nov 9: SOG 1–10 settled, ROI −77.4%; assists 0–2, avg CLV −4.73%. Saves board engine c +0.48 pooled but regime-flipping (−0.23 / +0.84 / +0.19 by season). | No eligibility earned anywhere; SOG decisively negative. |
| NFL props, legacy engine | Oct 15, 2026 BettingPros study: model Brier worse than market on all 4 reviewed stats; c ≈ 0 except pass_yds +0.43 (t 2.0, n=594, not significant after multiplicity). Forward audit Oct 18–Nov 1: receptions +19.6% (n=79) and rush_yds +49.8% (n=11) inside a 6-day, 151-pick sample whose pooled +16.1% is not credible at that size. | No measured signal; forward sample too small to grade. |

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

---
# APPENDIX: NFL totals-bias re-run, in full

# NFL game-line re-run (2021-2025): is the +2.45 total bias gone after the PR #183 play-clock fix?

Run date: 2026-11-10. Repo: `~/workspace/mlb-betting-fix` at `main @ 3429be50875dfaf12a0d4128647bba802196b7ff`. Nothing was committed or pushed.

## Verdict

**No. The +2.45 total bias is not gone. It is unchanged to the cent.**

The post-fix re-run of `nfl.game.market_eval` on 2021-2025 reproduces the original PR #183 numbers exactly: pooled total bias **+2.45** (precise +2.4540), total RMSE 13.80 vs 13.08 for the closing line, margin RMSE 13.27 vs 12.63, and the same log-loss losses on all three markets. A controlled A/B run with only the pace code reverted to its pre-fix form (commit `a8d0daa`, the code that produced the original +2.45) produces a **byte-identical** records file and report (same MD5, see below). The play-clock fix changed a number that the game engine never reads, so it could not move the bias. The mechanism is in the root-cause section.

## Harness

- Entry point: `nfl/game/market_eval.py`, CLI `python -m nfl.game.market_eval` (docstring and `docs/analysis/game_line_harness_2026-11-04.md` / `docs/analysis/nfl_confidence_gated_eval_2026-11-05.md` agree).
- Documented invocation: `GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025`
- What it does: replays the NFL game engine (Kalman ratings + PBP features + key-number matrix) game by game, warming up from 2018, scoring 2021-2025 regular-season games against nflverse closing spread / total / moneyline. Bias here is the harness's own `accuracy_lines` metric: mean(engine mean minus closing line).

### Exact commands run

Post-fix (code as shipped on `main`):

```
cd ~/workspace/mlb-betting-fix
MLB_BASE_DATA=/home/hatch/workspace/nfl-gamelines-rerun-data PYTHONPATH=. \
  /home/hatch/tmp-pip/venv/bin/python -m nfl.game.market_eval --seasons 2021-2025 \
  --out ~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_postfix.md \
  --records-csv ~/workspace/nfl-gamelines-rerun-out/nfl_rec_postfix.csv
```

Pre-fix A/B: a scratch git worktree of `main @ 3429be5` with only `nfl/game/pbp_features.py` checked out from `a8d0daa` (the pre-fix pace code; the diff between `a8d0daa` and `main` for that file is only the pace change), same command, outputs `nfl_rec_prefix.csv` / `nfl_game_market_eval_prefix.md`. Worktree removed after the run.

### Data

- Source: GCS bucket `concrete-crow-445205-m4-mlb-data` (project `concrete-crow-445205-m4`), keys `NFL/nflverse/pbp/pbp_{2018..2025}.parquet` (19-21 MB each, GCS timestamps 2026-10-14) and `NFL/nflverse/schedules/schedules.parquet` (523 KB, GCS timestamp 2026-11-09). Warm-up needs 2018-2020 PBP, which is present.
- Access note: this VM has `gcloud` user auth as the repo owner, but no Application Default Credentials file, so the Python GCS client fails with `google.auth.exceptions.DefaultCredentialsError`. The data was therefore mirrored with `gcloud storage cp` (153 MB total) and read through the repo's supported local path (`mlb_core/storage.py`: local files under `MLB_BASE_DATA` when no bucket env is set). Same bytes, same reader code (`nfl/data/read.py`).
- Python: `/home/hatch/tmp-pip/venv` (pandas 2.2.3, numpy 1.26.4, pyarrow 17.0.0, google-cloud-storage 2.19.0, matching `requirements.txt`). System Python lacks these packages.
- Unit check before running: `tests/test_game_market_eval.py` passes on `main` (6 passed).

### Runtime

- Post-fix full run: 3m55s wall (peak RSS about 2.5 GB). Pre-fix A/B: about 4 min. Expected runtime for future re-runs: about 4 minutes.

## Results

### Pooled, 2021-2025 (n = 1,359 games)

| Metric | Original (PR #183 doc, pre-fix) | Post-fix re-run | Pre-fix A/B re-run |
|---|---|---|---|
| Total bias, mean(engine total − line) | **+2.45** | **+2.45** (+2.4540) | **+2.45** |
| Margin bias, mean(engine margin − line) | not headlined (+0.14 implied) | +0.14 (+0.1448) | +0.14 |
| Total RMSE, engine vs line | 13.80 vs 13.08 | 13.80 vs 13.08 | identical |
| Margin RMSE, engine vs line | 13.27 vs 12.63 | 13.27 vs 12.63 | identical |
| Moneyline log-loss gain vs market (z) | −0.040 (−5.8), n=1355 | −0.0404 (−5.82), n=1355 | identical |
| Spread log-loss gain vs market (z) | −0.034 (−4.0), n=1326 | −0.0340 (−3.99), n=1326 | identical |
| Total log-loss gain vs market (z) | −0.063 (−6.3), n=1348 | −0.0625 (−6.30), n=1348 | identical |
| Blend c (z): ML / spread / total | −0.04 / +0.14 / −0.03 | −0.04 (−0.4) / +0.14 (+1.7) / −0.03 (−0.3) | identical |
| ECE model: ML / spread / total | 0.045* / 0.10 / 0.13 | 0.0447 / 0.0996 / 0.1303 | identical |

*The original doc did not headline ML ECE; the harness table value is from the re-run, which matches the doc on every figure the doc does print.

Byte identity of the A/B: `nfl_rec_prefix.csv` and `nfl_rec_postfix.csv` both MD5 `662ad18c7a733c79bff18a1fae5eef2c`; both reports MD5 `4ed50e892d8b21ad0980fcfc6950033e`.

### Point bias by season (post-fix; pre-fix identical)

| Season | n | Margin bias | Total bias | Margin RMSE eng / line | Total RMSE eng / line | Mean engine total | Mean closing total |
|---|---|---|---|---|---|---|---|
| 2021 | 272 | −0.02 | +0.55 | 14.31 / 13.67 | 13.74 / 13.28 | 47.00 | 46.45 |
| 2022 | 271 | −0.06 | +2.90 | 11.75 / 11.43 | 14.16 / 13.23 | 47.00 | 44.10 |
| 2023 | 272 | +0.23 | +4.05 | 13.79 / 13.07 | 14.09 / 13.13 | 47.00 | 42.95 |
| 2024 | 272 | +0.44 | +2.65 | 13.03 / 12.61 | 13.14 / 12.55 | 47.00 | 44.35 |
| 2025 | 272 | +0.13 | +2.12 | 13.33 / 12.27 | 13.82 / 13.19 | 47.00 | 44.88 |
| Pooled | 1359 | +0.14 | **+2.45** | 13.27 / 12.63 | 13.80 / 13.08 | 47.00 | 44.55 |

This matches the original doc's per-season claim (total "0.55 to 4.05 points above the line every season, +2.45 pooled") season by season at both ends of the range.

### Log-loss gain vs market by season (negative = engine worse than the close)

| Season | Moneyline (n, gain, z) | Spread (n, gain, z) | Total (n, gain, z) |
|---|---|---|---|
| 2021 | 271, −0.041, −3.29 | 268, −0.033, −1.55 | 269, −0.044, −2.91 |
| 2022 | 269, −0.030, −1.96 | 261, −0.019, −1.21 | 268, −0.087, −3.69 |
| 2023 | 272, −0.051, −3.38 | 258, −0.053, −2.71 | 270, −0.098, −3.36 |
| 2024 | 272, −0.039, −2.08 | 268, −0.014, −0.75 | 269, −0.034, −1.69 |
| 2025 | 271, −0.040, −2.58 | 271, −0.051, −2.74 | 272, −0.050, −2.83 |

## Root cause: why the pace fix cannot move this bias

Three independent pieces of evidence, all verified in this run:

1. **`seconds_per_play` is a dead field.** In every version from the engine's first commit (`03d87f2`) through `main`, the only references in the repo are its definition and assignment in `nfl/game/pbp_features.py` and test files. `TeamRollingProfile` (what `PBPFeatureStore` serves to the matchup features) has no pace field, `get_profile` never reads it, the Kalman tracker's `update_game` ignores its `home_plays` / `away_plays` arguments and its measurement matrix has no pace row (the Pace state, theta[4], stays at its 0.0 prior forever, verified empirically), and `NFLGameEngine.compute_means` builds the total only from the Kalman total plus schedule/weather adjustments that are all zero in this replay (no schedules are passed to `compute_matchup_pbp_features`).

2. **The engine total is a constant in this replay.** `mu_total` is 47.00 for all 1,359 games (standard deviation 7.7e-16, i.e. floating-point noise; `kal_total` likewise). Reason: the Kalman observation is margin-only, and its measurement row loads equally (+1, +1, −1, −1) on (Off_home, Def_home, Off_away, Def_away) with symmetric priors, so each team's Off and Def ratings stay exactly equal (verified: after five straight 35-10 wins, KC theta is Off 4.5347 = Def 4.5347, predicted total still 47.0 while predicted margin is 19.94). Expected total is therefore always 2 × 23.5 = `LEAGUE_TOTAL`. The +2.45 bias is arithmetic, not pace: 47.00 minus the mean closing total of 44.55. Per-season bias tracks that season's closing totals exactly (lowest-total season, 2023 at 42.95, has the largest bias, +4.05).

3. **The fix did change the field; the field goes nowhere.** On 2025 PBP (570 team-games), mean `seconds_per_play` is 0.05 with the pre-fix code vs 31.08 (min 17.71, max 42.29) with the fixed code. Side note: in the mirrored nflverse parquets, `play_clock` is the string `'0'` on every play in every season checked (2018, 2021, 2023, 2025), so the pre-fix mean pace was effectively 0, not the ~10.5s the fix's docstring cites for nflverse generally. Either way the value is never consumed.

Between the original harness commit (`a8d0daa`) and `main`, the only pricing-relevant change to the NFL game path is the pace function: `model.py`, `kalman_ratings.py`, `score_matrix.py`, and `market_scoring.py` are untouched, and the `market_eval.py` changes are additive confidence columns plus a rename. That is consistent with the byte-identical A/B.

## What remains unrun

- Nothing in the owed verification is unrun. The full 2021-2025 harness ran post-fix, and the full pre-fix A/B ran on identical data.
- Not re-run: `nfl.game.gated_eval` (the 2026-11-05 confidence-gated study). It consumes the same replay records; since the records are byte-identical pre/post fix, its results cannot change. Re-running it was not part of the owed check.
- Out of scope, and the actual lever if the bias is ever to be fixed: an engine change, not a harness re-run. The total cannot move until something identifies Off vs Def separately (a totals or points observation in the Kalman update, not margin only) or pace is actually wired into the total. No such change was made or requested here.

## Artifacts

- This file: `~/workspace/beezy/profitability/nfl-gamelines-rerun.md`
- Post-fix report and records: `~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_postfix.md`, `~/workspace/nfl-gamelines-rerun-out/nfl_rec_postfix.csv`
- Pre-fix A/B report and records: `~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_prefix.md`, `~/workspace/nfl-gamelines-rerun-out/nfl_rec_prefix.csv`
- Run logs: `~/workspace/nfl-gamelines-rerun-out/run_postfix.log`, `~/workspace/nfl-gamelines-rerun-out/run_prefix.log`
- Local data mirror (re-downloadable from the bucket above): `~/workspace/nfl-gamelines-rerun-data/`
