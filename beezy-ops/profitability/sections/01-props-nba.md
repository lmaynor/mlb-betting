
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
