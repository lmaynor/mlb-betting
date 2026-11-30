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
