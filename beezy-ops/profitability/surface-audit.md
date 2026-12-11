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

## §1. PROPS — NBA by stat

Primary source: `docs/analysis/nba_engine_vs_market_2026-11-01.md`. The production
engine priced every BettingPros consensus prop (≥3 two-sided real books, de-vigged
median, one modal line) for game dates 2021-10-19 → 2026-06-13 ET; 362,777 props
priced by all variants. ROI tables score seasons 2022–2025 (start year) with blend
weights fitted on EARLIER seasons only (walk-forward). Two absence brackets: ORACLE
(engine told every actual absence — over-informed, leaks the game being priced) and
NONE (no absence info — under-informed vs a live board with the injury report). The
live engine sits between. CLV: not computable from this feed (one last snapshot per
day) — the study names that the reason its verdict caps at UNDETERMINED.

### 1a. Information vs the market (log loss and blend c), pooled all seasons

| Stat | n | LL market | LL engine (oracle abs.) | d engine−market (SE) | blend c (t), oracle | LL engine (no abs.) | d engine−market (SE), no abs. | blend c (t), no abs. |
|---|---|---|---|---|---|---|---|---|
| points | 77,513 | 0.6921 | 0.7346 | +0.0425 (0.0014) | +0.03 (+2.8) | 0.7407 | +0.0486 (0.0016) | +0.02 (+1.7) |
| rebounds | 81,987 | 0.6876 | 0.7045 | +0.0169 (0.0009) | +0.14 (+9.6) | 0.7079 | +0.0203 (0.0010) | +0.13 (+9.4) |
| assists | 76,077 | 0.6833 | 0.7029 | +0.0195 (0.0009) | +0.10 (+6.3) | 0.7073 | +0.0239 (0.0010) | +0.09 (+5.7) |
| threes | 66,481 | 0.6735 | 0.6798 | +0.0063 (0.0006) | +0.21 (+8.7) | 0.6812 | +0.0077 (0.0007) | +0.19 (+8.4) |
| pra | 60,719 | 0.6924 | 0.7366 | +0.0442 (0.0016) | +0.04 (+3.2) | 0.7466 | +0.0542 (0.0019) | +0.02 (+1.6) |
| ALL | 362,777 | 0.6859 | 0.7114 | +0.0256 (0.0008) | +0.08 (+9.0) | 0.7164 | +0.0305 (0.0009) | +0.06 (+7.4) |

Reading: the engine ALONE is a worse price-setter than the market on every stat in
every season (a coin flip is 0.6931; the engine is above that on points and pra).
Its residual information concentrates in threes (c +0.19..+0.21) and rebounds
(+0.13..+0.14), some in assists (+0.09..+0.10), almost none in points (+0.02..+0.03)
and pra (+0.02..+0.04). Current allowlist = {threes, rebounds, assists}; points and
pra are excluded. The measured c supports exactly that split.

But the information is DECAYING. Walk-forward fitted c by target season
(no-absence variant): rebounds 2022 +0.22 → 2023 +0.19 → 2024 +0.17 → 2025 +0.13;
threes +0.37 → +0.23 → +0.22 → +0.18; assists +0.09 → +0.10 → +0.09 → +0.07;
points −0.03 → +0.01 → +0.03 → +0.02. (Oracle fits run ~0.02 higher.) The live
display constants (`BLEND_C_BY_SPORT_STAT["nba"]`: threes .25, rebounds .18,
assists .18, pra .12, points .10) overstate the measured no-absence c on every
stat — a known, documented, display-only discrepancy (not edited).

### 1b. Profit: flat-stake ROI of the market-anchored blend, median-book price (no-absence variant, seasons 2022–2025)

| Edge ≥ | Blend ROI [95% CI] (n) | Engine-alone ROI [CI] (n) |
|---|---|---|
| 2% | +3.0% [+1.1, +4.9] (9,824) | −3.7% [−4.3, −3.2] (174,944) |
| 3% | +5.4% [+2.3, +8.0] (5,312) | −3.7% [−4.3, −3.1] (154,613) |
| 4% | +4.6% [+1.1, +8.1] (2,855) | −3.5% [−4.1, −2.9] (136,214) |
| 5% | +7.3% [−2.2, +16.6] (479) | −3.3% [−4.0, −2.6] (119,639) |

Per stat at edge ≥3%, median price (no-absence): rebounds blend +5.0%
[+1.7, +8.5] (n=2,604), engine −1.6%; threes blend +6.3% [+2.8, +9.6] (n=2,495),
engine −1.7%; assists blend −1.8% [−19.0, +13.4] (n=125 — thin, CI useless),
engine −4.3%; points blend +1.2% [−15.1, +17.2] (n=85 — thin), engine −5.3%;
pra blend +11.1% on n=3 (meaningless), engine −5.2%.
Per season (all stats, ≥3%): 2022 blend +6.1% [+1.2, +10.5]; 2023 +7.4%
[+1.4, +12.4]; 2024 +2.5% [−3.2, +8.4]; 2025 +3.0% [−5.1, +11.4]. The profit
concentrates in the earlier seasons and fades exactly as c decays.
Walk-forward threshold read (median price, blend rule): +3.4% [−3.2, +10.1],
n=843 — not distinguishable from 0.
At the BEST price the same blend shows +9.2% at ≥3% (n=34,478) but the no-model
line-shopping control earns +15.9% (n=10,606) on the same rule — best-price ROI
here is mostly the shopping artifact, quoted only so nobody cites it later.

### 1c. The live forward record contradicts the backtest (props_forward_audit, Oct 20 – Nov 1, 2026)

Source: `docs/analysis/props_forward_audit_2026-11-02.json` (13 board days,
engine `empirical_ewm_v2`, all tracked picks at logged odds):

| Slice | n settled | Win rate | ROI [95% CI] |
|---|---|---|---|
| All NBA picks | 1,197 | 43.8% | −8.6% [−17.3, −0.3] |
| rebounds | 259 | 44.8% | −7.2% [−21.7, +6.9] |
| threes | 225 | 44.4% | −3.5% [−22.5, +16.2] |
| assists | 133 | 38.4% | −18.8% [−36.6, −3.0] |
| points | 229 | 44.1% | −9.5% [−23.0, +2.3] |
| pra | 107 | 35.5% | −26.5% [−48.0, −1.5] |
| Edge bin <3% | 319 | 40.8% | −15.5% [−27.2, −3.2] |
| Edge bin 3–6% | 289 | 41.5% | −14.1% [−30.6, +1.9] |
| Edge bin 6–10% | 320 | 45.3% | −4.9% [−17.2, +8.7] |
| Edge bin >10% | 269 | 48.0% | +1.1% [−11.9, +10.6] |

No-model control (both sides of everything): −4.1% [−5.8, −2.4] (n=3,540).
Official-tier picks in the window: n=6, 4–2, +50.2% — six bets, no information.
Note the forward sample is the RAW board (all tracked rows), not the blend rule
of §1b; the two are different populations. The honest statement: the historical
blend edge (§1b) has never been reproduced forward, and the raw board loses at
every edge bin up to 10%.

### 1d. Post-stack funnel reality (Nov 4–9, 2026 calibration)

From `~/workspace/beezy/daily-play-calibration-2026-11-09.md`: after the full
gate stack (allowlist, sharp check, blend floor, score cut 40), EVERY official
in the window was NBA, at 2.00 officials/day. The cut-40 candidate pool
(all sports, pre-stack): n=62 settled, WR 51.6%, ROI +7.0%. Post-stack settled:
n=8, 6–2, ROI +61.1% (8 bets). The score mechanism matters: recomputing the
score on model_edge alone is negative at EVERY cut (−5.7% to −27.2% pre-stack,
n=22–86) — uncorroborated model-vs-market gaps are winner's-curse rows.

## §2. PROPS — NHL: trained models vs board engine

### 2a. Trained models (`trained_v1`), walk-forward study

Source: `docs/analysis/nhl_trained_serving_2026-11-01.md` + results JSON
(spot-verified: saves log loss model 0.6879 / market 0.6920, blend c 0.7497,
t 7.27, n=7,350 — JSON matches the doc). BettingPros consensus props 2022-10 →
2026-10, quarterly walk-forward refits, expected-starter assumption. Prices for
ROI are BEST price on close-ish snapshots; there is no closing-line series, so
no CLV exists for any NHL prop surface.

| Stat | n | Log loss model / market | Blend c (t) | ROI5 at best price (n of bets) | Board engine same stat: LL / c |
|---|---|---|---|---|---|
| saves | 7,350 | 0.6879 / 0.6920 | +0.75 (7.3) | +7.2% (3,530) | 0.6919 / +0.48 |
| goals | 52,783 | 0.4094 / 0.4107 | +0.37 (5.8) | −0.2% (4,039) | 0.4186 / +0.03 |
| assists | 68,898 | 0.6245 / 0.6238 | +0.34 (6.9) | −0.3% (16,403) | 0.6352 / +0.06 |
| points | 66,054 | 0.6735 / 0.6709 | +0.175 (3.5) | −1.5% (16,164) | 0.6801 / +0.03 |

**Saves, the regime problem (the single most important caveat in this audit):**
by season (2023 / 2024 / 2025 start years) c = +0.37 / +1.02 / +0.35 and ROI5 =
+7.2% / +12.2% / −1.5%. 91% of the model's disagreement bets are Unders, in a
market whose over-rate flipped from 0.45 (2023-24) to 0.515 (2025). Blind Unders
returned +3.6% / +4.0% / −6.4% in the same seasons: the model beats the blind
bias by roughly 4 / 8 / 5 points (real selection skill on top of the bias), but
the profit is not stable across regimes. The study's own verdict: UNDETERMINED,
not a validated edge. Skater stats: real information (c well above the 0.08
bar), zero money — they beat the both-sides baseline by 3–6 points and the
book's margin absorbs it.

### 2b. The first live forward week of the trained models (paper tracking, Nov 2–8, 2026)

Computed Nov 9, 2026 from the raw GCS settled paper-track files
(`NHL/paper_track/settled/`): 3,489 lines, 3,437 settled non-void. Log loss,
model vs market, settled rows only:

| Stat | Model LL | Market LL | Ahead? |
|---|---|---|---|
| saves | 0.6770 | 0.6933 | YES — the only stat ahead |
| goals | 0.4380 | 0.4366 | no (by 0.0014) |
| assists | 0.6146 | 0.6097 | no |
| points | 0.6651 | 0.6581 | no |
| ALL | 0.5587 | 0.5553 | no |

One week, settled by the paper ledger against snapshot prices (not closes).
Directionally identical to the walk-forward: saves is the only stat beating
the market outright; the skaters carry blend information but do not beat the
market's own price. Since Nov 9 the trained models are LIVE on the board
(`NHL_TRAINED_PROPS=1` flipped after the study's four preconditions verified);
their official-tier volume was unmeasurable before the flip.

### 2c. Board engine (`empirical_ewm_v2`) — earns nothing

Source: `docs/analysis/nhl_engine_vs_market_2026-11-01.md` (same BettingPros
population) for study c; `~/workspace/beezy/nhl-nfl-allowlist-measurement-2026-11-09.md`
for the forward funnel (boards Oct 27 – Nov 9, 2026, 14 board days, full
Tier-1 funnel minus the allowlist itself, score cut 40):

| Stat | Study: LL new engine / market | Study blend c (t) | Forward candidates | Settled | Record | ROI | Avg CLV | Verdict |
|---|---|---|---|---|---|---|---|---|
| saves | 0.6919 / 0.6920 | +0.48 (4.5) pooled; by season −0.23 / +0.84 (2024) / +0.19 | 1 | 0 | — | — | — | already eligible; no new evidence |
| goals | 0.4186 / 0.4113 | +0.03 (1.0) | 0 | 0 | — | — | — | exclude |
| assists | 0.6352 / 0.6239 | +0.06 (2.7) | 4 | 2 | 0–2 | −100.0% | −4.73% | exclude |
| points | 0.6801 / 0.6709 | +0.03 (0.9) | 11 | 5 | 4–1 | +22.4% | −0.87% | exclude (5 bets cannot overturn c +0.03 vs the 0.08 bar) |
| sog | (not in the Nov 1 study population) | not measured on real lines | 15 | 11 | 1–10 | −77.4% | +0.51% | exclude — largest forward sample, decisively negative |
| blocked_shots | — | not measured | 0 | 0 | — | — | — | exclude |
| pp_points | — | not measured | 0 | 0 | — | — | — | exclude |

Forward audit cross-check (`props_forward_audit_2026-11-02.json`, board engine,
Oct 17 – Nov 1, 2026, 16 days, all tracked picks n=1,368 settled): overall ROI
+0.3% [−7.5, +8.5]; by stat: points +4.4% (n=282), assists +2.7% (n=286),
sog +1.7% (n=447), saves +1.0% (n=43), goals −7.7% (n=310); by edge bin:
<3% −1.2% (n=470), 3–6% +0.2% (n=386), 6–10% −2.2% (n=339), >10% +9.3%
(n=173). All CIs straddle 0; this is the ungated board, a different population
from the funnel above, and it grades nothing.

## §3. PROPS — NFL: hierarchical engine vs legacy engine

### 3a. Hierarchical engine — pricing skill, no settled record

Source: `~/workspace/beezy/nhl-nfl-allowlist-measurement-2026-11-09.md`, citing
the repo's own evidence gate (`nfl/props/hierarchical_allowlist.json`: pooled
paired log-score z >= 2.81 AND Brier z >= 1.65 at real BettingPros book lines,
plus out-of-sample holdout confirmation). The comparison is hierarchical vs
the baseline (legacy) engine — skill at pricing relative to another model,
scored at real lines. It is NOT a settled betting record and NOT a vs-market
log-loss win.

| Stat | d_logscore vs baseline (se) | Brier z | n (real-line rows) | Holdout d_logscore (n) | Funnel candidates Oct 27–Nov 9 | Settled | Status |
|---|---|---|---|---|---|---|---|
| rec_yds | +0.1766 (0.0129) | 2.31 | 3,329 | +0.1709 (658) | 2 | 0 | admitted Nov 9 (PR #210, provisional) |
| pass_tds | +0.0237 (0.0067) | 2.73 | 1,075 | +0.026 (208) | 1 | 0 | admitted Nov 9 (PR #210, provisional) |
| rush_yds | (admitted earlier on blend c +0.25, t 2.9) | — | — | — | 0 | 0 | already eligible; zero funnel candidates in window |

Standing removal triggers (armed Nov 10, 2026): audit if NFL officials exceed
3 on one board day or average >1.5/NFL board day across 4 board days (baseline
expectation ~0.5); at n=20 settled officials for a stat (or n=30 settled
kelly-triggered), remove the stat if flat-1u ROI < −5.0% AND mean CLV <= 0.0%.

### 3b. Legacy engine (`empirical_ewm_v2`) — no measured signal

Source A: `docs/analysis/bettingpros_model_vs_market_2026-10-15.md` — the
legacy model vs the BettingPros market directly (walk-forward 2022–2025,
pooled test seasons). Note the study's own coverage warning: only 6–20% of
consensus rows scored in 2022–24 and ~0 in 2025 (cause undiagnosed), so these
rows are thin by construction.

| Stat | n | Brier model / market | Blend c (t) |
|---|---|---|---|
| pass_yds | 594 | 0.2508 / 0.2502 | +0.43 (+2.0) — one of ~10 comparisons; not significant after multiplicity |
| rush_yds | 1,493 | 0.2637 / 0.2500 | +0.03 (+0.3) |
| rec_yds | 3,688 | 0.2597 / 0.2499 | +0.02 (+0.2) |
| receptions | 3,878 | 0.2539 / 0.2459 | +0.10 (+1.2) |

Model Brier is worse than the market on all four; c is indistinguishable from
zero except the pass_yds cell flagged above.

Source B (forward, `props_forward_audit_2026-11-02.json`, Oct 18 – Nov 1, 2026,
6 settled days, legacy engine, all tracked picks): pooled n=151, ROI +16.1%
[+7.2, +34.3]. By stat: receptions +19.6% [+7.5, +45.5] (n=79), rush_yds
+49.8% (n=11), rec_yds +10.2% (n=24, CI [−27, +106]), pass_tds −4.3% (n=16),
rush_attempts −51.9% (n=9). By edge bin: <3% +14.6% (n=38), 3–6% −13.4%
(n=30), 6–10% +27.5% (n=49), >10% +27.3% (n=34). Flag: 151 picks over 6 days
with non-monotone edge bins is a small-sample shape, not a record; the same
audit's NBA sample (n=1,197) lost at nearly every bin. Zero NFL officials
existed in this window (the score gate blocked everything). Legacy-engine
interceptions and receptions are EXCLUDED from the signal allowlist
(unmeasured); the allowlist admits hierarchical rows only.

## §4. PROPS + SYSTEMS — MLB (historical; season ended Oct 28, 2026)

**There is no settled performance table for MLB anywhere in the repo's
analysis record.** What exists is a gate definition in code
(`ev/daily_card.py`, main @ 3429be50):

- `VALIDATED_MLB_SYSTEMS = {HR, NRFI, K, F5, GAME, BATTER_HITS, BATTER_TB, SB, OUTS}`.
- `is_mlb_validated_play`: row is MLB (or its system is in the set), `validated`
  is not False (and if `validated` is None the system must be in the set),
  edge within 3%–10%, and `beezy_score >= 68` — the MLB path deliberately keeps
  the 68 cut that the confluence path lowered to 40, because its rows are a
  different (historically validated) population.

The word "validated" in the code is a label inherited from the 2026 MLB season's
internal process; this audit found NO document in `docs/analysis/` reporting
sample size, ROI, CLV, or log loss for any of the nine systems, and no MLB
market_eval harness output. Any claim about MLB profitability is currently
unverifiable from the written record. Before MLB returns in spring 2027, the
systems need the same treatment the other surfaces got: a closing-line
evaluation with n, ROI, and bin breakdown per system, or the label should be
treated as unproven.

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
