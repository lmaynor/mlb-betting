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


## This session: DATA SOURCES AND METHODS

The complete surface audit and the free-data inventory follow this brief.
The audit's pattern is stark: small real information (blend c) that the
margin absorbs, decaying NBA signal, one regime-dependent saves read, and
two MLB surfaces never measured. Rule on whether the binding constraint is
(1) the markets chosen, (2) the DATA feeding the models, or (3) the METHODS
themselves — and direct accordingly. In particular:

- For each current paid source in the inventory: keep, reallocate, or drop,
  judged against what the audit shows it actually feeds.
- For the free additions in the inventory: which ones unlock a measurement
  or an edge the audit shows is missing (e.g., closing-line series for true
  CLV, confirmed-starter feeds, workload/shots-against data behind saves),
  ranked by what they unblock, with the integration work stated as an
  executable direction.
- Methods: name any methodological change the evidence demands — e.g., the
  documented overconfidence (ECE 0.05–0.13 vs market ~0.01 on game lines),
  the winner's-curse shape of raw model-vs-market gaps, per-season decay
  handling, regime detection for saves — each as a numbered direction with
  its pre-registered success test.
- State plainly if any part of the audit's evidence base is too weak to
  direct from, and what measurement (free or reallocating current spend)
  fixes that first.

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
# APPENDIX A: free-data inventory, in full

# beezy — Free-data inventory

Built: 2026-11-10. Repo evidence: `~/workspace/mlb-betting-fix` (read-only research, not modified).
Prior research reconciled: `~/workspace/beezy/odds-provider-scan.md` (Nov 3, 2026) and
`~/workspace/beezy/propline-legitimacy.md` (Nov 3, 2026), plus
`~/workspace/beezy/soccer-vertical-scope.md` (Nov 3, 2026) and
`~/workspace/beezy/parlayapi-pitch-v3.md` (Oct 23, 2026).

Mandate this answers: beezy hunts occasional edges in soft markets. The one
proven / most-promising soft market in the repo evidence is NHL goalie saves
(detectable information beyond the market in 4 of 4 seasons, pooled ROI flattered
by a market-wide Under bias, verdict UNDETERMINED pending closing-line value —
`docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md`). Every free addition
below is therefore scored first on whether it helps saves / SOG and other thin
prop markets, not on general completeness.

Budget rule applied: reallocate current spend yes, new paid sources probably
no, FREE first.

## Answer first

1. **Evidenced current data spend is $5/mo, and even that figure is stale.**
   $5/mo is the last VERIFIED dollar price for ParlayAPI (owner pitch, Oct 23,
   2026; scan, Nov 3, 2026). The repo now runs a 100,000-credit/mo ParlayAPI
   plan (`nba/config.py`, "confirmed applied 2026-11") whose dollar price is
   **nowhere in the repo — UNVERIFIED**. The August 2026 account that hit its
   cap was a 20,000-credit "starter tier" (incident doc, Aug 27, 2026). Do not
   quote $5 as the current invoice until the 100k plan's price is confirmed
   from the actual ParlayAPI account / invoice.
2. **Everything else the models consume today is $0 as evidenced** — free
   tiers, public league APIs, public exchange market data, and free crawls.
   That includes SportsGameOdds (free Amateur tier, not its $149 paid tier),
   BettingPros (zero-credit public crawl), BestBook (no-key SSE), Kalshi and
   Novig public market data, and all league / open-data sources in §2.
3. **The $30/mo The Odds API "reliability anchor" is not current spend.**
   The scan frames $30 as a bench to switch on if ParlayAPI fails, and its
   decision rule ("ParlayAPI + The Odds API at $30 = $35/mo total") is a
   fallback, not a statement that $30 is being paid. Repo code still carries
   The Odds API on its free tier (500 credits/mo). Flagging this as a
   disagreement with the brief's starting assumption — see §4.
4. **The biggest free wins are already coded but not fully exploited:**
   NHL shift-chart / TOI data, BestBook price history, Kalshi candlestick /
   order-book banking, and the two free odds spot-checkers (PropLine free,
   OddsPapi free) that together give beezy a closing-line series — exactly
   what the saves study said it lacked to decide if the saves edge is real.

Price marking: **VERIFIED** = a source document in the repo / beezy folder
(or a provider page checked in the Nov 3, 2026 scan) with a date is cited.
**UNVERIFIED** = no such source was found; no price is invented to fill it.

---

## (a) Current-spend table

Only sources with code / jobs / docs actually consuming them in the repo are
listed as "current". Trial candidates that are not consumed are in §2.9.

| Source | Feeds what | Cost / mo | Status |
|---|---|---:|---|
| ParlayAPI | Primary live odds, all sports: NBA / NHL / NFL / MLB props + game lines; soccer EPL + UCL game lines (600 credits/mo per soccer league in the shared pool) | **$5 — VERIFIED** for the base tier as of Oct 23 / Nov 3, 2026 (pitch v3; odds scan). **Price of the current 100k-credit plan: UNVERIFIED** — see §2.1 | Paid, current primary |
| SportsGameOdds (SGO) | MLB inning markets ParlayAPI cannot express (NRFI / YRFI, 1st-inning 3-way, F5, F1H) spliced into the MLB snapshot; fallback when ParlayAPI returns empty | **$0 — VERIFIED** free Amateur tier: 2,500 objects/mo, 10 req/min (SGO deploy notes, usage confirmed May 12, 2026; odds scan Nov 3, 2026). Paid Rookie is $149/mo ($99 billed yearly) — VERIFIED, scan Nov 3, 2026 — **not** what beezy is on | Free tier, current |
| The Odds API | Legacy / secondary NBA odds code (`nba/odds/theoddsapi.py`, `nba/config.py`); bench / second source in the scan | **$0 currently — VERIFIED** free tier 500 credits/mo (`nba/config.py`). $30/mo for 20K credits — VERIFIED, scan Nov 3, 2026, provider's own pricing — is a **proposed** anchor, not evidenced as paid | Free tier, dormant / bench |
| BettingPros (public `/v3`) | Live multi-sport props filler (NFL / NHL / NBA, incl. Novig + ProphetX books ParlayAPI misses) + historical prop backfill for MLB / NHL (`Odds/bettingpros_nhl/{saves,goals,points,assists,…}`, 2022-10 → 2026-10) | **$0 — VERIFIED as zero-credit in code** (`ev/bettingpros_live.py`: "ZERO-credit live multi-sport prop feed"). No paid plan or API licence is evidenced in the repo | Free crawl, current |
| BestBook (bestbook.app) | Third live line source for NFL / NBA / NHL / CBB props + game lines; Pinnacle is in this feed | **$0 — VERIFIED in code**: cookie-only auth, no account, no key (`mlb_core/odds/bestbook.py`, probed Oct 30, 2026) | Free, current; ToS risk accepted by owner Nov 1, 2026 — §2.4 |
| Kalshi (public market data) | Sharp no-vig reference + execution venue research: game lines, props, RFQ, soccer legs; mid-price ingested as a synthetic book | **$0 for market-data reads — VERIFIED in code** (`mlb_core/odds/kalshi.py`: "Market-DATA endpoints are PUBLIC — NO auth / api key required"). Trading would need API-key + RSA signing; no data fee is evidenced | Free reads, current |
| Novig (public catalog) | Exchange reference / shadow execution: public `/v3/public/*` catalog and book; paper sandbox only in code | **$0 for public reads — VERIFIED in code** (`ev/novig/client.py`). Paper sandbox is $10,000 play money; production trading is refused in code until the owner enables it. No data subscription price is evidenced | Free reads, current (paper/shadow) |
| NHL official APIs | NHL backbone: schedule, score, boxscore, landing, play-by-play, roster, standings; shift charts + official TOI splits | **$0 — VERIFIED**: `api-web.nhle.com/v1`, no auth (probed Oct 14, 2026); `api.nhle.com/stats/rest/en`, no auth | Free, current |
| SportsBlaze (cache) | NBA backbone: seasons / teams / players / schedule / box scores | **$0 as evidenced**: `https://cache.sportsblaze.com`, no auth (`nba/config.py`, `nba/data/sportsblaze.py`). No price is stated anywhere in the repo — treat any future charge as UNVERIFIED until sourced | Free as used, current |
| ESPN site API (unofficial) | NBA injuries, rosters / crosswalk, scoreboard + summary grading; NBA shot PBP via hoopR (below); daily projections scoreboards for other sports | **$0 — VERIFIED as public, no auth** in code (e.g. `nba/data/espn_injuries.py`, observed Oct 14, 2026; `ev/grade_props.py`) | Free, current; unofficial, no SLA |
| hoopR / sportsdataverse GitHub releases | NBA ESPN box scores + play-by-play mirrored byte-for-byte (fixes SportsBlaze's missing 2026-27 season and UUID id problem) | **$0 — VERIFIED**: GitHub release parquet, no auth, no quota (`nba/data/hoopr.py`) | Free, current |
| Official NBA injury report PDFs | Historical, pre-game, status-level NBA availability (Out / Doubtful / Questionable / Probable / Available), back to 2021-10 | **$0 — VERIFIED**: public CDN `ak-static.cms.nba.com/referee/injury/`, no auth (verified Oct 16, 2026) | Free, current |
| Kaggle datasets (NBA) | `eoinamoore/historical-nba-data-and-player-box-scores` (stats.nba.com lineage) ingested; `wyattowalsh/basketball` (nbadb inactives) built against its schema | **$0 as evidenced; price UNVERIFIED in repo.** Code notes nbadb "needs Kaggle credentials and none were available" and it has **never run on real data** (`nba/data/nbadb_inactives.py`) — do not count it as a live feed | Free as used; nbadb dormant |
| nflverse + ffverse | NFL backbone: schedules (with closing spread / total / ML), players crosswalk, weekly player / team stats, rosters, injuries, depth charts, snap counts, PBP, participation, FTN charting, Next Gen Stats, PFR advanced, ff_opportunity (registered, opt-in) | **$0 — VERIFIED**: GitHub release parquet on `nflverse/nflverse-data` (+ `ffverse/ffopportunity`), mirrored byte-for-byte (`nfl/config.py`) | Free, current |
| MLB Stats API | MLB schedule, probable pitchers, box scores, rosters; **settlement source of record** (provider-independent) | **$0 — VERIFIED as public** in code: `statsapi.mlb.com/api/v1/…` (`mlb_core/data/lineups.py`, `game_result`) | Free, current |
| Baseball Savant / Statcast via pybaseball | MLB pitch / PA data (Statcast master, ~963k PA rows, 2021–present), six Savant leaderboards, swing/take values | **$0 — VERIFIED as public** in code: `baseballsavant.mlb.com` CSV / leaderboard endpoints; `pybaseball==2.2.7` in `requirements.txt` | Free, current |
| Baseball-Reference via pybaseball | Pitching stats substitute (ERA / FIP / WHIP / SO9 / BB9, pickoff / SB-allowed) — used because FanGraphs blocks cloud IPs with 403 | **$0 as evidenced** in code (`mlb_core/data/auxiliary_features.py`). Note: this is B-Ref *pages via pybaseball*, **not** Stathead (see §2.9) | Free as used, current |
| Open-Meteo | MLB game weather + NFL kickoff weather (forecast + archive) | **$0 — VERIFIED in code**: free, no key (`mlb_core/data/weather.py`; `nfl/data/weather.py`, 16-day forecast horizon, 2 s timeout, fail-neutral) | Free, current |
| RotoWire NHL lineups page | Confirmed starting goalies (+ PP units / injuries) for today / tomorrow — the single most valuable saves input the Oct 16 study named | **Price UNVERIFIED — no price in the repo.** Access is by a verbal phone agreement with the owner; the module itself notes RotoWire's terms Art. VI bar automated access without written consent and says "get it in writing" (`nhl/data/rotowire_lineups.py`) | Current, agreement at risk until written |
| Soccer Phase 1 stack (§2.8) | football-data.co.uk, Understat, ClubElo, Reep Register | **$0 — VERIFIED**: "All Phase 1 soccer sources are free; the vertical runs at $0 data spend" (`docs/DATA_LICENSES.md`, Nov 3, 2026) | Free, current |

**Evidenced monthly total: $5/mo at the last verified ParlayAPI price, with
the current 100k-credit plan's dollar price UNVERIFIED.** Every other line
above is $0 as evidenced. Infrastructure (GCP Cloud Run / GCS / Cloud SQL,
Vercel) is not data spend and is out of scope for this inventory.

---

## (b) Per-source detail — current sources

### 2.1 Odds — paid / credit-metered core

**ParlayAPI — primary, credit-shared, no historical props.**
`parlay-api.com/v1`, key in Secret Manager (`parlay-api-key` → `PARLAY_API_KEY`).
Same response shape as The Odds API except prop outcomes are `"Over <player>"`
with `description="<player>"`. Billing: props 1 credit per (event × market);
whole-slate game lines 1 credit per market; `oddsFormat=american`. Pinnacle is
included among its books (`nba/config.py`).
Current allocation of the single shared 100,000-credit pool (owner decisions
Nov 1 and Nov 3, 2026, pinned by `tests/test_parlay_budget.py`): NBA 34,400,
NHL 34,400, NFL props sweep 29,000, soccer EPL 600 + UCL 600, historical pulls
500, reserve floor 500 = 99,500 committed in the winter profile; the MLB
snapshot ceiling (19,500) is separate and paused in the offseason, resuming
only after a rebalance. NHL prop markets banked: `player_goals`,
`player_shots_on_goal`, `player_points`, `player_assists`,
`player_total_saves` — saves are "not posted until goalies confirm — often
empty early in the day, but still charged". NBA core: points / rebounds /
assists / threes / PRA. Alternate ladders are deliberately not banked (they
roughly double cost).
Limits that matter: **no historical player props** — the accumulator banks
them forward or they are gone; the historical archive window for game lines
is only ~168 h and "nearly empty" for NHL (repo analysis notes). That is why
BettingPros history and the free closing-line additions in §3 matter.
History of the cap: on Aug 27, 2026 the live account hit a 20,000-credit
starter-tier cap (`OUT_OF_USAGE_CREDITS`, resets Sep 1) while SGO was healthy
at 856 / 2,500 — the drain was two never-retired scheduler jobs outside the
ledger. Lesson kept in the repo: a shared key is only as good as every caller
writing to the same ledger.

**SportsGameOdds (SGO) — free-tier inning specialist + fallback.**
`api.sportsgameodds.com`, client `mlb_core/odds/sgo.py`. One `/v2/events`
call returns the full MLB slate with every market, billed as N objects
(one per game). Amateur tier: 10 req/min (code paces at 7 s), 2,500
entities/mo. Runners never call SGO live; they read the GCS snapshot
`Odds/sgo/latest.json`. SGO is kept because ParlayAPI has no inning markets.
Its offshore denylist excludes Pinnacle downstream in the MLB path — a
policy choice, not a data absence (SGO itself carries Pinnacle on paid
plans per the scan; free-tier sharp-book inclusion is not evidenced here).

**The Odds API — free tier in code, $30 bench in the scan.**
`api.the-odds-api.com/v4`, key in Secret Manager (`odds-api-key`).
Repo note: player props cost 1 credit **per event**, game lines 1 credit for
the **whole slate** — "be frugal" on the 500-credit free tier. Blocked on the
office LAN (gambling category); live calls only work from Cloud Run.
Scan detail (VERIFIED Nov 3, 2026, provider's own pages): free 500 credits/mo;
20K $30/mo, 100K $59/mo, 5M $119/mo, 15M $249/mo; 1 credit per region per
market per odds call, historical calls 10 credits; featured markets refresh
60 s pre / 40 s live, props 60 s, exchanges 20 s / 10 s; history (paid only)
back to Jun 2020, props from May 2023; all five scan targets covered (Kalshi,
Polymarket, Novig, Underdog, PrizePicks). REST only — no WebSocket at any
tier in the scan. External 2026 checkers add a caveat the scan does not:
its Pinnacle prices are sourced from Pinnacle's public website and "may
incur a delay" — fine for closing-line research, not for latency arb.

### 2.2 Odds — free feeds already in production

**BettingPros — zero-credit props filler + the historical store.**
Public `api.bettingpros.com/v3` offers. Live module returns 11–14 books per
NFL prop and 5–10 per NHL prop for free, including Novig and ProphetX, and
merges **under** ParlayAPI (fills missing books / points, never overrides a
ParlayAPI price). Excluded by correctness rules: DFS / pick'em books, the
BettingPros "consensus" pseudo-book, opening-line rows, Kalshi (the venue
beezy trades against is never its own reference), and Pinnacle (book id 2 —
in the live map it is deliberately absent and the repo notes BettingPros
"never quotes Pinnacle" for NHL game lines). Historical: `Odds/bettingpros_nhl/`
holds ~1,100 days (2022-10 → 2026-10) of two-sided prices from ~14 books —
saves 184k quote rows, goals 1.47M, points 1.33M, assists 1.37M — and the MLB
backfill feeds the `odds_history` Parquet store. Caveats: one snapshot per
day in the historical set (not a closing-line series — the saves study's
central limitation), the strict `pregame` flag once discarded 46% of true
closing saves rows (fixed with a 10-minute grace window, coverage 52% → 98%),
and no published API licence for this crawl is recorded in the repo — the
repo's own DATA_LICENSES convention has no BettingPros entry. Flagged, not
hidden.

**BestBook — no-key cross-book SSE, Pinnacle included, ToS undecided.**
`bestbook.app`: GET `/` sets a 24 h `bb` cookie (the only auth), GET `/events`
streams SSE snapshots + changes. Covers NFL + NBA + NHL + CBB (game lines
only for CBB; **no MLB slate observed** on probe day, Oct 30, 2026). Rows are
already cross-book merged, with per-book two-sided quotes, exchange fees and
sizes, and `yesSince` / `noSince` change timestamps. FanDuel, Pinnacle and
bet365 are polled upstream by BestBook; other venues stream. Other endpoints
exist on the same cookie (`/prices` for pregame price history until kickoff,
`/arbs`, `/outliers`, `/dfs`) — only `/prices` is wrapped in the client.
ToS: owner decision Nov 1, 2026 enabled it as an additional line source
**with no ToS / licensing review**; the repo note says it "reads a
competitor's private, cookie-authenticated SSE endpoint (not a published
API)", that the same exposure caused the repo to rule out another provider
on ToS grounds, and that this is "the owner's accepted risk, not a cleared
one" (`docs/solutions/conventions/bestbook-needs-tos-decision.md`).
Kill switches: `BESTBOOK_DISABLED=1`, or pause the `bb-live-*` schedulers.

**Kalshi — public exchange data, the no-vig reference.**
`api.elections.kalshi.com/trade-api/v2`. Market data is public with no auth
in the repo client; its mid-price is ingested as `book="kalshi"` fair
probability — "exactly the sharp reference the soft-line +EV strategy is
starved for". RFQ, game legs, game banking and SGP rho work all sit on top
of it. External docs check (Nov 2026): public market-data endpoints need no
authentication; WebSocket and trading need signed keys; read rate limits are
tiered by account. Caveat from repo incidents: Kalshi's CDN has blocked some
Cloud Run egress IPs, and its historical backfill can return stale closing
candles — verify freshness per run, do not assume.

**Novig — public catalog, paper-only execution.**
`api.novig.com` public `/v3/public/*` needs no key; trading is signed
(NOVIG-V3) and code allows only the paper sandbox (`api.paper.novig.com`,
$10,000 play money), refusing production. No idempotency on order placement
— a POST is never retried blindly. Pre-game taker fee is 0 on `WHEN_LIVE`
markets in the client's fee model. Its shadow ledger + forward-CLV gate
(`ev/novig/`) is the repo's template for promoting a (sport, stat) slice to
a 0%-fee venue only after n ≥ 250 filled shadow plans with clustered
positive CLV. That gate discipline applies directly to NHL saves.

**Pinnacle — no direct feed. Do not budget for one.**
Pinnacle's own public API closed to the general public in July 2025
(external 2026 reporting; the repo never had a direct Pinnacle client).
Beezy gets Pinnacle prices only indirectly today: inside ParlayAPI, inside
BestBook, delayed / website-sourced inside The Odds API (EU region), and as
opening / closing columns in football-data.co.uk soccer CSVs. Any vendor
selling "direct Pinnacle" at indie prices in 2026 should be treated as a
reseller until proven otherwise.

### 2.3 NHL — the saves stack (all free)

- **Official web API** `api-web.nhle.com/v1`: schedule / score / boxscore /
  landing / play-by-play / roster / standings, all 200 with no auth
  (Oct 14, 2026). **Per-IP rate limit: HTTP 429 when two jobs overlap** —
  honour `Retry-After`, run one NHL job at a time, code delay 0.25 s.
  This is the source of record for box scores, PBP and shots with x/y:
  7 seasons, 9,977 games, 1,151,495 shot attempts in the repo's masters.
- **Official stats REST** `api.nhle.com/stats/rest/en`: `shiftcharts`
  (one row per shift, `typeCode` 517) and skater `timeonice` endpoints, no
  auth, same per-IP limit. Built Nov 5, 2026 (`nhl/data/toi_splits.py`):
  per-second skater counts → EV / PP / SH TOI splits, PP-unit guess
  (PP1 share ≥ 0.5), at 1.0 s pacing. A full shift backfill is ~9,400
  requests / ~3 h (CONTEXT.md). This is the on-ice data the xG study said
  was missing for RAPM / on-ice CF% / xGF%.
- **Own xG model** `nhl/xg/` — built precisely because the named xG sites
  cannot be used commercially (next bullet). Fit on the shots beezy already
  holds: out-of-sample AUC 0.755 (attempts) vs 0.720 for distance+angle
  logistic. Derives team / goalie xG-against, finishing talent and goals
  saved above expected. Finding for saves: **xG adds nothing for saves**
  (no-xG model c +0.75 vs +0.69; goalie GSAx persistence 0.15, below raw
  save % at 0.22). Saves value lives in workload / shots-against / starter
  confirmation, not shot quality.
- **Blocked for commercial use — do not ingest:** MoneyPuck ("free to use
  for non-commercial purposes and by journalists for ad-hoc use"; other
  purposes must inquire; credit required; unapproved scraping blocked),
  Natural Stat Trick (403 to automated fetches; treat as no automated
  access), Evolving Hockey (terms bar bots / spiders, personal use only,
  no commercial use or redistribution; only statistical *models* built
  from it may be shared, with a link). Full reading:
  `docs/solutions/conventions/nhl-data-source-licensing.md` (Oct 16, 2026).
  MoneyPuck permission is available to *ask* for in writing — that is a
  decision for the owner, not a free source today.
- **RotoWire lineups** — see the spend table. One request per refresh, no
  retries, no crawl past the one page, identifiable UA, only a small derived
  cache (team → confirmed goalie name) is stored; the game model's 30-min
  runs read the cache, never the site. Only "Confirmed" goalies are used;
  "Expected" is ignored. Fail-open to the inferred starter.
- **SportsBlaze for NHL is a dead end for box scores** (teams / players 200;
  seasons / schedule / boxscores 404, Oct 14, 2026) — do not plan on it.

### 2.4 NBA — free stack, with two blocked doors

- **SportsBlaze** `cache.sportsblaze.com` (no auth, 0.4 s pacing): seasons
  2018–19 → 2025–26 confirmed; 19 box-score stat fields. Weaknesses that
  forced the hoopR mirror: no 2026-27 season, and player ids are UUIDs that
  join to neither ESPN nor the odds layer (identity bridge covers 505 / 629).
- **ESPN site API**: injuries (`/basketball/nba/injuries`, ~1.5 MB, 29 teams /
  134 entries when observed Oct 14, 2026), rosters, scoreboard, summary by
  athlete id — the crosswalk + grading source of record. ESPN ids are **not**
  NBA personIds. Fail-closed design: a failed fetch is "availability
  unknown", never "nobody is hurt".
- **hoopR / sportsdataverse**: ESPN PBP + box scores as GitHub-release
  parquet, mirrored byte-for-byte with a sha256 manifest (same contract as
  nflverse). Box scores list every inactive / DNP with a reason and carry
  the real ET tip time — the two things the props scorer otherwise has to
  reconstruct. The `pbp` dataset is defined as an "extra" that was never
  backfilled for shot charts — see §3.
- **Official injury report PDFs**: hourly stamps 2021-10 → 2025-12, 15-min
  stamps from ~Jan 2026. Missing file = 403 (S3 AccessDenied), not 404;
  HEAD is also 403 — probe with a range GET. Parsing needs `pdftotext -bbox`
  (poppler), which is **not in the current Docker image** — banking this
  from Cloud Run needs `poppler-utils` added by the image owner.
- **Blocked / do not build on:** `stats.nba.com` and `cdn.nba.com` static
  JSON return 403 / unreachable from the repo's egress (Oct 14, 2026), and
  stats.nba.com does not answer many cloud IPs including GCP. The Kaggle
  eoinamoore dataset is the workaround for historical stats.nba.com data.
  Shot-chart licensing is its own note (`nba-shot-chart-source-and-licensing.md`,
  Nov 3, 2026): the 2019–2024 shot file is stats.nba.com lineage (NBA.com
  terms question stays with the owner); 2025–26 / 2026–27 shots come from
  ESPN PBP via hoopR (same no-licence risk class as the ESPN box scores
  already served); the clean route (Sportradar / Genius / Stats Perform /
  BigDataBall) needs a contract — not free, not proposed.

### 2.5 NFL — nflverse is the free backbone

Mirrored datasets (`nfl/data/`): core — schedules (closing lines, roof /
surface / temp / wind, rest, coaches, QBs, referee, back to 1999), players
crosswalk (gsis / pfr / espn / pff), teams, officials, weekly player stats
(1999+), team stats, rosters (1920+), weekly rosters (2002+), injuries
(2009+), depth charts (2001+), snap counts (2012+); detail — PBP (1999+),
participation (2016+, FTN-supplied late — a 404 for the in-progress season
is expected), FTN charting (2022+), Next Gen Stats (passing / receiving /
rushing), PFR advanced (2018+). Extra / opt-in: contracts, draft picks,
trades, combine, and **ff_opportunity** (ffverse expected-opportunity model:
model-expected yards / TDs / fantasy points from actual opportunities —
registered in config, verified by HEAD Oct 16, 2026, but "no feature
consumes it yet"). Weather gap-fill is Open-Meteo (above). NFL live odds do
**not** come from nflverse — they come from ParlayAPI + BettingPros +
BestBook + Kalshi / Novig, same as the other sports. Data contracts
(grain / sign / coverage / reconciliation) run against the mirror because a
quiet hole upstream becomes a wrong number downstream.

### 2.6 MLB — free league data, paid nothing

Settlement and features run on the MLB Stats API (above), Statcast /
Savant via pybaseball, B-Ref via pybaseball for pitching (FanGraphs itself
blocks cloud IPs), swing/take run values from Savant, manager hook
tendencies, umpires, and Open-Meteo weather. The only odds money in MLB is
the shared ParlayAPI pool + free SGO. No Stathead, FanGraphs-direct, or
other paid baseball data source appears anywhere in the repo.

### 2.7 Soccer Phase 1 — $0 by design (EPL + UCL, game lines only)

Per `docs/DATA_LICENSES.md` (Nov 3, 2026), all with a named requirement:

| Source | Takes | Terms as recorded in the repo |
|---|---|---|
| football-data.co.uk | Season CSVs: results, shots, **Pinnacle opening / closing** 1X2 + 2.5 totals | Free for personal and commercial use per the site's terms; credit where displayed; do not redistribute raw CSVs as a dataset |
| Understat | Match-level xG from public league pages (Big 5 domestic only; **no UCL page**) | No published API licence; read at page cadence (one league page per run, cached), never bulk-scraped; every surface names the variant `understat_shot_v1` |
| ClubElo (`api.clubelo.com`) | Daily team Elo | Free public API; attribution requested; credit as the ratings prior, never presented as beezy's own output |
| Reep Register (withqwerty) | Cross-provider club identity bridge | Open-source project; credit the register; codes are an internal join key, not a displayed dataset |
| StatsBomb Open Data | **Not read by Phase 1 code** — reserved for fitting / validation | Free with attribution; commercial use of the data itself is restricted; models trained on it must not be redistributed as data; fresh licence read required before it touches a shipped model |
| API-Football (API-Sports) | Phase 2 only, gated off: fixtures, lineups, injuries, player stats | Paid terms; **$19/mo Pro — VERIFIED as "at scoping time"** in DATA_LICENSES (Nov 3, 2026); no xG product. No use until the Phase 2 gate clears |

Props are Phase 2 and have no budget in the ParlayAPI pool. The fallback
when Understat is down is the same Dixon-Coles fit on football-data results
with a shots-on-target proxy (`football_data_sot_proxy_v1`) — a weaker,
differently-labelled variant, never presented as the xG model.

### 2.8 Not current — named in the brief / scan, verified absent or trial-only

- **Stathead / Sports Reference: NOT consumed.** Zero hits for "Stathead"
  in the repo (code + docs grep, Nov 10, 2026). The B-Ref work above is
  pybaseball page data, not a Stathead subscription. External price, for
  reference only: single-sport Stathead $9/mo or $80/yr, all-sports $16/mo
  or $160/yr — VERIFIED via the Sports Reference subscription FAQ (checked
  Nov 10, 2026). Its data-use terms bar automated access that adversely
  impacts the site, bar creating a competing database / service from its
  data, and bar using its content to train / support ML prediction models
  without permission — which is exactly beezy's use. **Do not treat FBref /
  Stathead as a free source** (see §3 for the narrower FBref caveat).
- **PropLine: NOT consumed — trial candidate only.** No client, key, or job
  in the repo. Prices VERIFIED in the scan (Nov 3, 2026, provider's own
  pages): free $0, 1,000 req/day, all books + exchanges, no card; Hobby
  $9/mo; Pro $19/mo; Streaming Lite (WebSocket) $39/mo; Streaming $79/mo;
  response shape compatible with The Odds API. Legitimacy check (Nov 3,
  2026): probably legit, original collection, solo operator Andy Thompson,
  domain registered Apr 5, 2026, history only from Apr 2026, no published
  uptime, no verifiable legal entity — fragility risk, not fraud risk.
  Owner's proposed shape is feature-for-access (public data-partner credit
  for free Streaming Lite while pre-revenue), gated on trial tests — draft
  v2 unsent (`~/workspace/beezy/propline-outreach.md`).
- **Gambly + Unabated: NOT an odds feed, NOT consumed.** Free developer tier
  (instant key, deeplinks must be surfaced publicly) — VERIFIED in the scan
  (facts checked Nov 2, 2026); Enterprise is talk-to-us. It is a deeplink
  layer (pick → loaded slip), complementary to whichever odds feed wins.
  Outreach draft unsent.
- **Other scan providers — not consumed, prices for the reallocation note:**
  OddsPapi free 250 req/mo (all books, history included, no card) —
  VERIFIED, scan Nov 3, 2026; SportsGameOdds free 2,500 objects/mo (above);
  TheRundown free 20,000 data points/day (3 books, pre-match, 5-min delay,
  no props) with the $49 tier barred from public display — VERIFIED, scan;
  API-Sports free 100 req/day per sport API — VERIFIED, scan. Full detail
  is in the scan; this inventory does not duplicate its provider notes.

---

## (c) Free additions — mapped to the gap each unlocks

Ordered by expected value for soft-market hunting, saves first. "Cost" is
$0 for every row; the real cost is engineering time + the constraint listed.

| # | Free addition (status) | Gap it unlocks — which surface / stat | Access constraints / ToS caveats |
|---|---|---|---|
| F1 | **NHL shift-chart + TOI full backfill and a nightly job** — client already built (`nhl/data/toi_splits.py`), backfill not complete | **Goalie saves + SOG + points / PP points.** On-ice context the xG study lacked: opponent on-ice shot volume while a goalie is in net, PP1/PP2 unit truth (vs trailing PP-points shrinkage), skater TOI splits for SOG rate models. Directly feeds `analytic_exp_sa` (expected shots against × time-in-net × save %) with real TOI instead of inferred TOI | Official stats REST, no auth, **per-IP 429** — one job at a time, 1.0 s pacing, honour `Retry-After`. Full backfill ~9,400 requests / ~3 h. Undocumented API; no SLA |
| F2 | **Bank a real closing-line series for NHL props** from feeds already paid / free: last pre-puck ParlayAPI snapshot + BettingPros grace-window close + BestBook `/prices` history (client already wraps `/prices`; history stops at puck drop) | **The saves verdict itself.** The Oct 16 study could not apply the repo's CLV go/no-go rule because BettingPros history is one snapshot/day and its "open" rows are copies of the current quote. A banked open + close series per (goalie, line) is what turns "information beyond the market" into a promotable / killable edge, and what the Novig CLV gate (n ≥ 250, clustered CI) needs as its close input for any new slice | No new source, no new spend — a banking / scheduling job only. BestBook leg carries the §2.2 ToS caveat. ParlayAPI leg costs credits already budgeted (saves snapshots are already charged even when empty) |
| F3 | **PropLine FREE tier as a second props feed / soak test** — not yet consumed; grab the key, run the scan's truth / freshness / soak tests against ParlayAPI as control | **Thin prop markets generally (NHL saves, NBA / NFL props).** Claims all five target platforms (Kalshi, Polymarket, Novig, Underdog, PrizePicks), ~140 markets per NBA event on Novig, graded prop results, and line movement from Apr 2026 — i.e. a free check on whether ParlayAPI is missing books or points in exactly the soft markets beezy hunts, plus a graded-results grader beezy does not have to build | Free: 1,000 req/day, no card — VERIFIED, scan Nov 3, 2026. **Fragility caveat is the whole risk:** 7 months old, one operator, no uptime published. Trial first, feature / rely later; keep ParlayAPI live as fallback (legitimacy check's conditions) |
| F4 | **OddsPapi FREE tier as a sharp-book spot-checker** — not yet consumed | **Pinnacle reference without a Pinnacle contract.** 250 req/mo across all 300+ books incl. Pinnacle, with historical odds included and no 10× history multiplier — enough to spot-check, a few times a month, whether a flagged soft-book edge is real against the sharp close, and to audit ParlayAPI / PropLine timestamps for cloned / stale books | Free: 250 req/mo, no card — VERIFIED, scan Nov 3, 2026. Pre-game REST only on free; live + props are custom-plan features and free-tier prop inclusion is **unverified** in the scan. Evaluation tool, never a production feed at this volume |
| F5 | **The Odds API FREE tier, deliberately budgeted for closing / Pinnacle checks** — code already exists; the discipline is the addition | **CLV validation for game lines + a second-source bench.** 500 credits/mo ≈ 166 single-region 3-market game-line pulls, or ~50 historical calls at 10 credits — enough for a weekly closing snapshot of the slates beezy actually flagged, and to keep a warm, tested integration if ParlayAPI ever fails (the scan's $30 anchor then becomes a same-day switch, not a build) | Free tier: most books, **no history** per the scan (history is paid) — so free-tier value is live closing snapshots beezy banks itself, not backfill. Pinnacle via this route is website-sourced and may be delayed. REST only; props cost 1 credit per event, so a full prop slate burns the tier in one night — restrict it to game lines + flagged events |
| F6 | **Kalshi candlestick / order-book history banking, extended to NHL + NBA** — public API already used live; the addition is systematic historical banking (candlesticks endpoint, order-book snapshots) for the sports where it is currently NFL / MLB-heavy | **A free no-vig closing reference for thin markets.** Where soft books post a saves / SOG line that few other books quote, Kalshi's mid is often the only independent fair price. Banked Kalshi history gives the arb / middle / longshot screens (already built on the odds board) a history to measure against, instead of a single live snapshot | Market data: no auth — VERIFIED in code. WebSocket needs signed keys. Tiered read rate limits by account (external docs). CDN has blocked some Cloud Run IPs before — bank opportunistically, fail soft. Kalshi is never used as a reference for its own price in the BettingPros merge — keep that rule |
| F7 | **ESPN site API expansion to NHL + NFL availability** — ESPN is already the NBA injury / grading source; the same unofficial site API serves hockey / football scoreboard, summary, injuries and depth-chart shaped payloads | **NHL scratches / goalie availability corroboration + NFL inactives.** Saves pricing lives or dies on who actually starts; RotoWire is currently a single, verbally-agreed source. A second, independent free scratch / inactive feed (even a noisy one) is what lets the model abstain instead of pricing a backup as a starter. Same value for NFL late inactives vs nflverse's weekly injury file | Unofficial, undocumented, no SLA, no licence recorded — same risk class beezy already accepts for NBA. Id spaces differ per sport (ESPN athlete ids ≠ league ids); a missing team in a payload means "healthy" **only** if the fetch succeeded (the NBA module's fail-closed rule — copy it, do not reinvent it) |
| F8 | **nflverse `ff_opportunity` — turn on the already-registered dataset** — config entry exists, group `extra`, no consumer yet | **NFL props regression features.** Expected yards / TDs / fantasy points from each player's actual opportunities (targets, air yards, carries by field position) — the "what should he have scored" series that receiving / rushing prop models need to separate usage luck from usage change, without paying for a projections feed | Free GitHub-release parquet (ffverse), same mirror contract as nflverse. No dictionary-verified columns yet (config notes structural validation only until a first real download is inspected) — inspect before building features on it |
| F9 | **hoopR `pbp` backfill for NBA shot / play context** — dataset defined as "extra", never backfilled (`nba/data/hoopr.py`, shot-chart note Nov 3, 2026) | **NBA props shot-location context + current-season shot charts that do not go stale.** ESPN PBP carries every FGA with coordinates; the 2025-26 / 2026-27 shot artifacts already built from it go stale because no nightly job fetches the PBP file. Banking it also gives assist / passer context (63.7% of 2025-26 makes were assisted in the built artifacts) for assists / PRA models | Free GitHub-release parquet, no auth. Rows are ESPN undocumented-API data with no licence from ESPN — same accepted risk class as the ESPN box scores already served. Regular-season only in the current builder; ~0.5% of plays drop for no shooter name |
| F10 | **football-data.org v4 FREE tier as the soccer fixtures spine** — a *different* service from football-data.co.uk, which beezy already uses; not yet consumed | **Soccer Phase 1 robustness, Phase 2 readiness.** Fixtures / results / standings / scorers for exactly beezy's leagues (EPL + UCL are both in the 12 free competitions, current season included) from a token API instead of page scrapes — the standing insurance if the Understat page pull breaks mid-season, which the scope doc names as the Phase 1 fragility | Free: token required (`X-Auth-Token`), **10 req/min**, scores delayed (not real-time) — VERIFIED via provider pricing / comparison checks Nov 10, 2026. Free tier has **no lineups, no player stats, no odds** — it is a fixtures spine, not a props source. Cache aggressively; never call per page view |
| F11 | **StatsBomb Open Data — run the reserved fitting / validation experiments** — explicitly reserved in DATA_LICENSES, not yet read by any code | **Soccer model validation beezy cannot get from Understat match xG alone:** event / shot data to fit and validate shot and prop distributions before Phase 2 props are priced, so the Phase 2 gate is decided on evidence instead of on API-Football aggregates alone | Free **with attribution**; commercial use of the data itself is restricted and models trained on it must not be redistributed as data — VERIFIED in DATA_LICENSES (Nov 3, 2026). Requires the attribution notice on any surface it touches and a fresh licence read before it touches a shipped model. Research use first |
| F12 | **Understat shot / player level via page cadence (soccerdata-style) + FBref aggregates — Phase 2 props research only, with a hard ToS flag** — scope doc lists both as free Phase 2 inputs; neither is in Phase 1 code beyond match xG | **Soccer player props (anytime scorer, shots, shots on target):** per-90 player xG / shot rates are the model input ParlayAPI's soccer prop rows would be priced against. Understat player aggregates are the cleaner of the two (same source as the match xG already used, same variant discipline) | Understat: no published API licence — page cadence only, cached, never bulk-scraped (DATA_LICENSES rule). **FBref / Sports Reference: HIGH caveat** — its data-use terms bar automated access that harms the site, bar building a competing database / service, and bar ML-prediction use without permission; external reporting (Jan 2026) says its Opta-supplied advanced data was ordered removed. Treat FBref as **manual research reference only** until a licence read says otherwise — do not build a scraper on it. This row is listed so the gap is named, not so it gets built by default |

**Explicitly not proposed as free additions:** MoneyPuck, Natural Stat
Trick, Evolving Hockey (commercial use barred, §2.3); stats.nba.com direct
(403 from cloud egress); Stathead (paid + ML-use barred, §2.8); Pinnacle
direct (public API closed Jul 2025); Sportradar / Genius / Stats Perform
shot tracking (contract only). Naming them here so a future sweep does not
re-discover them as "free".

### Declared User-Agent convention (agent research calls)

For direct HTTP / API calls **the agent itself** makes to keyless public
data sources (curl, scripts, fetchers run for research — SEC EDGAR style),
the declared User-Agent is:

```
Beezy Research (beezy.fyi; research@beezy.fyi)
```

This is the agent's own contact header. It does **not** replace the
production pipeline's User-Agents, which are separate and already set in
code (e.g. NHL `beezy-fyi-data/1.0`, NFL `beezy.fyi-nfl-ingest/1.0
(+https://beezy.fyi)`, NBA hoopR `beezy.fyi-nba-ingest/1.0`, Kalshi
`beezy-kalshi/1.0`, BestBook `beezy-bestbook/1.0`, RotoWire
`beezy.fyi-lineups/1.0 (approved by RotoWire; one request per run)`), and it
does not apply to authenticated connectors or to the built-in browser,
whose UA is not ours to set. New research fetchers should use the declared
UA above; new production ingest should follow the per-sport
`beezy.fyi-<sport>-ingest/1.0 (+https://beezy.fyi)` pattern already in the
repo, so a source operator can tell research traffic from pipeline traffic.

---

## (d) Reallocation note — what current spend could move

Current spend is so small that "reallocation" mostly means credit
allocation inside ParlayAPI, not dollars between vendors.

1. **ParlayAPI credits, not dollars, are the scarce resource.** The 100k
   pool is fully committed (99.5k + 500 reserve). The Nov 3, 2026 soccer
   rebalance is the template: EPL + UCL game lines (600/mo each, a measured
   ~558/mo max) were funded by trimming NBA and NHL accumulator caps from
   35k to 34.4k each, because both pace at ~20k against the cap. Apply the
   same test quarterly: any sport pacing materially below its cap is the
   funder for the next market (e.g. a fuller NHL saves / alternate-ladder
   pull in the goalie-confirmation window, which is currently excluded
   because alternates roughly double cost).
2. **If PropLine free (F3) passes the scan's decision rule** — matches
   ParlayAPI on coverage, catches at least as many live price changes, and
   survives a one-week soak clean — then the *next* dollar decision is
   PropLine Streaming Lite at $39/mo (VERIFIED, scan) **instead of** ever
   paying ParlayAPI's $300/mo WebSocket tier (VERIFIED, scan) or The Odds
   API's $30/mo anchor for speed it cannot provide (it is REST-only).
   That is a reallocation of the *planned* speed spend, not of current
   spend: nothing today needs to be cut to fund the free trial, and the
   $39 should only be spent after the free soak, per the legitimacy
   check's "feature is the payment; do not pay it before delivery" rule
   if the feature-for-access shape is used instead of cash.
3. **If F2 + F5 + F6 are banked for a month, The Odds API $30 anchor gets
   less necessary, not more.** Its unique paid value over the free tier is
   history back to 2020 (props from 2023). If beezy's own banked closing
   snapshots cover the forward CLV need, the $30 is better held for the
   day ParlayAPI actually fails — at which point it is a same-day switch
   on an already-tested free integration (F5), not a new build.
4. **SGO costs $0 and should stay.** It is the only source of MLB inning
   markets in the stack. Its paid tiers ($149+) buy breadth beezy already
   gets from ParlayAPI + BettingPros + BestBook for free. No reallocation
   case exists until SGO's free Amateur tier (2,500 objects/mo) is actually
   exhausted — August 2026 usage was 856 / 2,500.
5. **The one unverified dollar risk to close first is ParlayAPI itself.**
   Before any reallocation maths is trusted, confirm the 100k-credit plan's
   actual monthly price from the account. If it is materially above $5,
   the inventory total changes and the PropLine / Odds API comparison in
   the Nov 3 scan (which was run against a $5 baseline) must be re-run
   against the real number. No other line in §(a) has that exposure:
   RotoWire's price is the only other UNVERIFIED item, and the fix there
   is not price discovery but getting the existing verbal agreement in
   writing, as its own module already instructs.

---

## Sources and verification dates

Repo (all read Nov 10, 2026): `nba/config.py` (ParlayAPI pool, Odds API
free tier, SportsBlaze, Kaggle), `nhl/config.py` + `nhl/data/toi_splits.py`
+ `nhl/data/rotowire_lineups.py`, `nfl/config.py`, `soccer/config.py` +
`soccer/data/ingest.py`, `mlb_core/odds/{sgo,kalshi,bestbook,bettingpros*}.py`,
`ev/{bettingpros_live,novig/client}.py`, `nba/data/{hoopr,espn_injuries,nba_injury_report,nbadb_inactives,sportsblaze}.py`,
`mlb_core/data/{statcast,savant_leaderboards,lineups,weather,auxiliary_features}.py`,
`docs/DATA_LICENSES.md` (Nov 3, 2026), `docs/solutions/conventions/nhl-data-source-licensing.md`
(Oct 16, 2026), `docs/solutions/conventions/bestbook-needs-tos-decision.md`
(Nov 1, 2026), `docs/solutions/integration-issues/{nhl-nba-data-source-availability,parlayapi-credit-exhaustion-zombie-jobs-mislabeled-sgo,nba-official-injury-report-pdf,nba-shot-chart-source-and-licensing,nhl-shiftcharts-and-official-toi-split}.md`,
`docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md`,
`handoffs/handoff_2026-06-29_parlay_primary_migration.md`,
`deploy/SGO_DEPLOY_NOTES.md`, `CONCEPTS.md`, `CONTEXT.md`, `requirements.txt`.

beezy folder: `odds-provider-scan.md` (all provider prices VERIFIED on
providers' own pages, Nov 3, 2026), `propline-legitimacy.md` (Nov 3, 2026),
`soccer-vertical-scope.md` (Nov 3, 2026), `parlayapi-pitch-v3.md` (Oct 23,
2026, owner-stated $5/mo).

External checks Nov 10, 2026 (labelled as external in the text where used):
football-data.org free tier (10 req/min, 12 competitions incl. EPL + UCL,
delayed scores, no lineups / odds on free); Sports Reference subscription
FAQ (Stathead $9/mo single-sport, $16/mo all-sports) and data-use terms;
Pinnacle public API closure (Jul 2025) and The Odds API's delayed
website-sourced Pinnacle caveat; Kalshi public market-data auth model.
Anything not listed here as a source was not used to price a line in §(a).

---
# APPENDIX B: NFL totals-bias re-run, in full (bears on methods: a fixed field the engine never reads, and an engine total that is a constant in replay)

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
