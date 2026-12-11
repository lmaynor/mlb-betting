# CBB Model V1 — Build, Pre-Registered Gate, and Verdict (MOD-06, Phase 2)

*Model built Nov 29, 2026. Methods and gate in §§1–4 were written and
timestamped BEFORE the 2025-26 holdout was run (holdout predictions were
generated only after this text was saved; the gate text below is the
pre-registration). Development seasons: 2021-22 → 2024-25. Final holdout:
2025-26. The 2026-27 partial season is reported separately as extra
evidence and plays no part in the gate.*

## 1. What was built

A bottom-up fundamental model on the Phase 1 possession layer
(~/workspace/beezy/cbb/). No market data is an input anywhere; odds appear
only in grading, as the benchmark.

- **Ratings**: opponent-adjusted team efficiency (offense and defense in
  points per 100 possessions) and adjusted tempo, iterated to consistency
  (40 sweeps of weighted updates) over team game logs. Possession-weighted,
  recency-weighted (60-day half-life), home-court advantage fit jointly in
  points-per-possession and suppressed for neutral-site games. Each
  team's preseason prior is its previous season's final ratings regressed
  toward the league mean (×0.65 efficiency, ×0.75 tempo) at a weight of
  five games; 2021-22 cold-starts from the league mean.
- **Game distribution**: expected possessions from the two tempo ratings;
  expected points from each team's efficiency against the other's
  defense; margin and total means from those. Marginals are normal, with
  SDs conditional on the prediction (variance linear in |predicted
  margin| for margins, in predicted total for totals), fit walk-forward
  on accumulated residuals (cold-start constants 11.0 / 15.0 for the
  first 500 graded games). Residual shape on development seasons: margin
  skew +0.61, excess kurtosis +1.59 — mildly right-tailed, so the normal
  marginal is an approximation, disclosed rather than hidden.
- **Walk-forward protocol**: every game predicted from a fit on games
  strictly before its date (same-date games never see each other), season
  by season, priors and residual state chained across seasons in one
  pass. 24,711 development games predicted.

Configuration note: the only choices exercised against development data
were (a) the conditional-SD form, adopted because development residuals
showed variance rising with |predicted margin| (SD 12.5 in the 0–3 band
to 18.2 above 20) and with predicted total — a distributional fix, worth
about +0.001 log loss on the full slate and within noise on the market
subset; and (b) a prior-weight check at 5 / 10 / 20 games, which was
monotone worse above the a priori 5, so 5 stands. Nothing was fit to the
holdout.

## 2. The gate (pre-registered)

The model earns a forward shadow only if, on the **2025-26 holdout**
graded against the Action Network matched closing subset (756 games):

- **(ML prong)** the model's win-probability log loss beats the close's
  de-vigged log loss (paired per game), **or**
- **(CLV prong)** realized CLV — the points by which the side the model
  takes at the close beats the closing number on the field — is positive
  with a 95% confidence interval excluding zero on at least one of
  spreads or totals.

A note on the CLV definition, because it decides whether the gate means
anything: the naive "our number minus the close, signed to our side"
averages about +4.8 points on spreads for this model with a tight
interval, and it does so mechanically for any model that disagrees with
the market — it measures disagreement, not value. It is reported in the
metrics files for the record. The gate uses realized CLV (equivalently,
cover performance against the closing number), which is the version that
can fail.

Secondary evidence reported but not gated: flat-bet ROI at closing
prices, calibration by probability band, margin/total MAE vs the
market's, and full-slate accuracy on all ~6,300 games per season (the
market subset is ~12% of games, marquee-skewed).

## 3. Development-season results (2021-22 → 2024-25, walk-forward)

Full slate (24,711 games): win-probability log loss 0.549–0.572 by season
(2021-22 worst — it cold-starts with no prior season), margin MAE
11.1–11.8, total MAE 13.5–13.7. November/December log loss (~0.50) reads
better than January/February (~0.58–0.62) because early slates are full
of buy games with near-certain outcomes; that is a slate-mix effect, not
a model-quality window.

Market subset, 2024-25 (770 matched games — the only development season
with banked closes):

| Measure | Model | Close |
|---|---|---|
| Win-prob log loss | 0.5152 | 0.4507 |
| Margin MAE | 11.11 | 9.45 |
| Total MAE | 13.62 | 13.20 |

Paired log-loss difference (close − model): −0.0645 [−0.0835, −0.0455] —
the close is clearly better. Spread bets at the close on the model's
side: ROI −10.3%, realized CLV −0.95 points [−1.80, −0.11], cover rate
46.9%. Totals: ROI −3.6%, realized CLV +0.26 [−0.94, +1.46], cover rate
50.7% — statistically indistinguishable from zero. Calibration by band
is reasonable in the middle (predicted 0.5–0.6 → realized 0.55) and
overconfident at the extremes on the full slate, a known cost of the
normal marginal with fitted SDs.

**Development read, stated plainly: the model is a real fundamental
model and it is not close to the market.** It loses the log-loss
comparison decisively, its spread disagreements lose money, and only
totals sit at zero. The holdout below was still run exactly as
registered, because the gate, not the development read, is the verdict —
but nobody should expect a pass, and a pass on one prong should be read
against this development picture before any shadow is sized.

## 4. What a forward shadow would need

- **BestBook CBB banking — currently a GAP.** BestBook carries CBB (11
  events on the board at first check), but the standing recorder
  subscribes to NBA, NFL, and NHL only, and the normalized tape contains
  no CBB. A forward shadow needs the CBB league added to the recorder's
  subscriptions; until then no forward closes are banking and the shadow
  clock cannot start. (Not changed here: the recorder is a running
  production process outside this lane's scope.)
- The shadow itself: daily pre-tip predictions from the same
  walk-forward machinery (fit through yesterday), banked with the
  BestBook close at tip, graded on the same two prongs over a minimum of
  one full season segment (Nov–Jan, say) before any further decision.
- Player props stay out of scope (v1 is game markets only), as does
  anything in-play.

## 5. Holdout verdict (2025-26) — APPENDED AFTER THE RUN

*(This section is written after the pre-registration above was saved.
The holdout was run once, with the frozen configuration, chained after
the development seasons so priors and residual state carry honestly.)*

**GATE: FAIL — on every prong. The model does not earn a forward
shadow.**

Holdout 2025-26, Action Network matched subset (756 games), model vs
close:

| Measure | Model | Close |
|---|---|---|
| Win-prob log loss | 0.5022 | 0.4175 |
| Margin MAE | 10.81 | 9.30 |
| Total MAE | 13.32 | 12.59 |

- **ML prong: FAIL.** Paired log-loss difference (close − model)
  −0.0846 [−0.1045, −0.0647]. The interval excludes zero by a wide
  margin, in the market's favor.
- **Spread CLV prong: FAIL.** Realized CLV +0.11 points [−0.72, +0.94] —
  the interval includes zero. Flat-bet ROI at the close −5.7%
  [−12.5%, +1.1%], cover rate 49.4%.
- **Total CLV prong: FAIL.** Realized CLV +0.06 points [−1.08, +1.20] —
  includes zero. ROI −8.2% [−15.0%, −1.4%], cover rate 48.1%.

Full-slate holdout accuracy (6,299 games): log loss 0.5511, margin MAE
11.79, total MAE 14.48 (totals ran harder to predict in 2025-26 than in
any development season). Calibration on the market subset is poor in
the 0.2–0.5 home-probability bands (e.g. predicted 0.36, realized
0.18, n=50) — the subset is heavy with neutral-site and marquee-away
games where the nominal home team is weaker than a normal home team,
and the model's home treatment does not fully absorb that; on the full
slate the same bands are much closer. Noted as a v2 defect, not chased
here.

Extra evidence, 2026-27 partial (November only, 173 matched games, no
part in the gate): same direction — log-loss difference −0.0567
[−0.1193, +0.0059], spread realized CLV −0.39 [−2.16, +1.38], total
realized CLV −0.01 [−2.45, +2.44].

**What this means, plainly.** CBB now has what it did not have this
morning: a complete data layer and an honest fundamental model whose
numbers are on the record. The model is respectable as a ratings system
(it predicts 6,300 games a season at a 0.55 log loss from possessions
alone) and it is clearly worse than the closing market at everything
the gate measures. That is the normal result for a v1 efficiency model
against an efficient market, and per the standing doctrine it is not a
kill: the family was measured with a fundamentally built model, and the
measurement says the edge is not there at this strength. What would
have to change for a v2: player-level inputs (the player game logs are
banked and ID-keyed for exactly this), lineup/availability information,
and a fix for the neutral-site home treatment — plus forward closes
banked from BestBook, which first requires the CBB subscription gap in
§4 to be closed. Until a v2 exists and passes this same gate on a fresh
holdout, there is no CBB shadow and no CBB sizing of any kind.
