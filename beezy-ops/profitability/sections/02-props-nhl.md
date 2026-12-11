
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
