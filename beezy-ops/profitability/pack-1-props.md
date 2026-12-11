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


## This session: PROPS

The complete props evidence follows this brief (NBA by stat; NHL trained vs
board engine; NFL hierarchical vs legacy; MLB systems; the cross-cutting
section). Direct the props strategy under the mandate. In particular, rule on:

- The saves question: the walk-forward says UNDETERMINED and regime-dependent
  (ROI5 +12.2% / −1.5% by season, 91% Unders into a flipping over-rate), while
  the first live paper week has saves as the only stat beating the market's
  log loss. What is the decisive forward test — metric, sample size, regime
  controls — and what result promotes saves to a trusted edge or kills it?
- The NBA decay: blend information in rebounds/threes halves across
  2022→2025 and the live forward audit loses at nearly every edge bin. Is
  there a defensible props product here at all (e.g., soft-book or
  stale-line targeting rather than close targeting), or is this surface a
  stop?
- "Information, not money" NHL skater stats (trained goals/assists/points):
  is there any execution shape — timing, book selection, line shopping with
  the control subtracted — that converts c +0.17..+0.37 into profit, or do
  they stay display-only?
- NFL hierarchical: pricing skill with zero settled record. What forward
  evidence, at what n, converts rec_yds/pass_tds from provisional to trusted,
  and should any other hierarchical stat be measured next?
- Where is the next saves-class market: name the candidate soft props
  markets (any sport) and the cheap test that would grade each one.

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
