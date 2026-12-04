# SOC-04 spike: factorial state-space model vs production Dixon-Coles (Nov 15, 2026)

Candidate: state-space-models/cuthberto-carlos (the `cuthbert` library; Duffield–Power–Rimella §4.6
factorial state-space ratings, Karlis–Ntzoufras bivariate Poisson observation).
Incumbent: production Dixon-Coles (`soccer/game/dixon_coles.py` @ main 5d2dd847, run exactly as the
Nov 10 validation gate ran it). All numbers below are from runs executed in this session; working
artifacts in `~/workspace/soccer-ssm-spike/` (ssm.py, bakeoff.py, metrics.py, records.json,
summary.json, params.json, cuthberto-analysis.md).

## Verdict for the Nov 24 screen

**Do not promote. The state-space model ties Dixon-Coles on the primary metric and fails the
market test by the same wide margin Dixon-Coles does.**

- Head-to-head, paired walk-forward, EPL 2022-23 → 2025-26, n = 1,090 matches scored by both
  models on identical folds: 1X2 log loss SSM 0.9998 vs DC 0.9952 (paired Δ +0.0047, 95% CI
  [−0.0071, +0.0154] — a tie, point estimate favoring DC). Exact-score log loss is also a tie
  (3.0116 vs 3.0144, Δ −0.0028, CI spans 0). The SSM's one real edge is totals: over/under 2.5
  log loss 0.6740 vs 0.6824 (Δ −0.0084, t −1.87; with season-boundary refits Δ −0.0092, CI
  excludes 0). It still trails the market's totals log loss (0.6665).
- Against the Pinnacle close (the screen's market-anchored test), the SSM earns no blend weight:
  logit-blend c on home wins is **−0.10** (t −0.52; refit arm −0.15), on over 2.5 it is +0.15
  (t 0.69; refit +0.17, t 0.78) — positive but insignificant and below the c ≥ 0.25 bar. Its
  edge bets (the harness's > 3pp rule) lose at every price the corpus carries: ROI −11.2% at
  Pinnacle open, −4.2% at market max, −10.2% at market average, mean CLV −3.7% (854 bets).
  Both models are significantly worse than the close on 1X2 log loss (DC +0.0223, t 3.49;
  SSM +0.0270, t 4.45).
- The model class's two signature mechanisms are fitted to near-zero by the data, on this corpus
  and on the repo's own 49,447-match international fit alike: the Karlis–Ntzoufras shared-goals
  rate λ3 ≈ 0.0025 here (repo: 0.0058), so the bivariate Poisson collapses to two near-independent
  Poissons; the OU mean-reversion rates imply skill half-lives of ~1–5 years here (repo: ~63
  years), so the latent skills are near-static. What remains after the fit is a well-regularized
  static attack/defense ratings model — which is what Dixon-Coles already is.

## Data inventory (what the bake-off had to work with)

- **Backtest corpus (used):** football-data.co.uk EPL season CSVs 2021-22 → 2025-26 — results,
  shots/shots-on-target, Pinnacle opening AND closing 1X2 and 2.5-totals odds, market max and
  average odds. This is the incumbent's own gate corpus. Loaded through the production parser
  (`ingest.parse_football_data_csv`, shared with the live pull): 1,504 of 1,900 rows survive;
  396 rows are dropped on the known Reep register gaps (Southampton, Leicester, Watford, Norwich,
  Luton, Sheffield United, Ipswich never resolve, so those clubs' matches are absent entirely —
  both models face the same reduced corpus). No BTTS odds exist in this corpus, so BTTS cannot be
  market-tested. No UCL corpus exists (football-data publishes none; by design since PR #173).
- **Banked state:** GCS `Soccer/` holds only current-season caches — football-data CSVs for
  2025-26 (plus a stray 2627) and Understat season HTML for 2025/2026, for each Big-5 league.
  The historical CSVs behind the Nov 10 gate were a local data dir that no longer exists on this
  machine; the five EPL files were re-fetched from football-data.co.uk (free, canonical source).
  Completed-season files are static, and the re-fetch **reproduces the Nov 10 gate exactly**
  (n = 1,269 scored, model LL 0.9915 vs close 0.9670, identical blend c's), so corpus identity
  with the production gate is verified, not assumed.
- **Live lines:** ParlayAPI soccer banking jobs exist (`odds-bank-epl-game-lines`,
  `odds-bank-ucl-game-lines`), but the Nov 10 probe found empty slates (international break);
  live coverage is what SOC-03's Gate 1 probes (Nov 21, Nov 24–25) measure. This bake-off uses
  the historical Pinnacle close as the market reference, as the incumbent's gate does.
- The other Big-5 leagues have identically-structured football-data CSVs (all downloaded for
  inventory), but the production gate is EPL-only and Reep coverage for those leagues is
  unmeasured, so the bake-off is EPL — the incumbent's own test.

## Method

**Implementation route.** `cuthbert` itself was verified runnable in this environment, but only
pinned to exactly 0.0.13: a fresh `pip install cuthbert` resolves 0.1.1, which breaks the repo's
model construction, and 0.0.14/0.0.15 break its filter call (full detail:
`cuthberto-analysis.md`; with 0.0.13 pinned, all 41 repo tests pass and an end-to-end
filter → predict smoke run works). The bake-off nevertheless uses my own implementation of the
same specification (`ssm.py`, numpy/scipy), for three stated reasons: (1) cuthbert's moments
filter is a first-order Jacobian linearization of the observation mean with the conditional
covariance frozen at the linearization point, and its factorial step discards cross-team
covariance after every match; the implementation here uses the exact moment closure of the same
Gaussian assumed-density filter (lognormal moment identities + Stein's lemma for Cov(x, y)) and
keeps the full 40-dim cross-team covariance — the same filter family with strictly fewer
approximations. (2) The repo pipeline is internationals-specific: no home-advantage term (its
`neutral` flag is loaded but never used), matches with a team scoring > 8 are dropped, and a
friendly-match scale mechanism — none of which transfer to league football. (3) The bake-off
needs per-date walk-forward control the repo's scripts do not expose. Deviations from the repo,
all deliberate: a home-advantage parameter γ (the incumbent carries one; omitting it would
handicap the candidate by design), per-component κ and a free Σ0 (repo: scalar κ, equal
att/def variances), predictive grids by Monte Carlo with common random numbers (2,048 draws,
fixed seed) on the production pricer's 0–10 goal grid (repo: Gauss–Hermite over (log λ1, log λ2),
grid truncated at 8). The bivariate-Poisson grid code was validated cell-by-cell against a
brute-force Karlis–Ntzoufras pmf and against independent Poissons at λ3 → 0.

**Folds (identical for both models, no leakage).** Seasons are the fold unit for estimation:
SSM static parameters are estimated only on 2021-22 (240 loaded matches) by maximizing the
filter's Gaussian-approximation predictive log-likelihood (Nelder-Mead, two inits + polish;
the inits agree to 0.05 LL, so the optimum is a property of the model, not the optimizer).
Scoring covers 2022-23 → 2025-26 with the production harness's exact fold mechanics: expanding
history, DC refit per match date (1,200 Adam iterations, elo=None, composite shots-on-target
observation — production behavior on this corpus), a match scored iff history ≥ 60, DC prices
it, and the Pinnacle close exists. The SSM filter runs sequentially from Aug 2021, predicts all
of a date's fixtures from the pre-date state, then assimilates them. Result: 1,090 paired
records — exactly the harness's scored count minus its 179 matches from 2021-22, and the DC
arm's per-season log losses reproduce the published gate table digit for digit (0.9833 / 0.9523 /
1.0455 / 1.0095), as do the market's. A sensitivity arm (SSM-R) re-estimates the statics at each
season boundary on all prior matches; it changes nothing material. One asymmetry is inherent and
stated plainly: DC observes the shots-on-target composite, the SSM observes goals only — that is
each model as designed and as production runs it.

**Metrics.** 1X2 log loss (primary), exact-score log loss, 1X2 RPS, totals-2.5 log loss;
market log losses on the same matches; logit-blend c vs the close via the production harness's
own `_blend_c`; edge-bet ROI at Pinnacle open / market max / market average and mean price CLV
under the harness's > 3pp rule; paired differences with paired t and 10,000-resample bootstrap
CIs. The Nov 24 screen's "median-book ROI5" has no exact analogue in this corpus (football-data
carries max and average, not a median book); ROI is reported at max and average and the gap is
flagged rather than papered over.

## Results

Pooled, paired set n = 1,090 (totals n = 1,086). Lower is better for every loss column.

| Arm | 1X2 LL | Score LL | RPS | Totals LL | c (home) | c (over 2.5) |
|---|---|---|---|---|---|---|
| Dixon-Coles (production) | 0.9952 | 3.0144 | 0.2045 | 0.6824 | −0.03 (t −0.17) | −0.07 (t −0.32) |
| State-space, frozen statics | 0.9998 | 3.0116 | 0.2069 | 0.6740 | −0.10 (t −0.52) | +0.15 (t 0.69) |
| State-space, boundary refits | 0.9989 | 3.0110 | 0.2063 | 0.6732 | −0.15 (t −0.84) | +0.17 (t 0.78) |
| Pinnacle close (reference) | 0.9729 | — | — | 0.6665 | — | — |

Paired differences (SSM − DC; negative favors the SSM):

| Comparison | Δ | 95% bootstrap CI | t |
|---|---|---|---|
| 1X2 LL, frozen | +0.0047 | [−0.0071, +0.0154] | 0.81 |
| 1X2 LL, refit | +0.0037 | [−0.0077, +0.0142] | 0.67 |
| Exact-score LL, frozen | −0.0028 | [−0.0227, +0.0159] | −0.29 |
| Exact-score LL, refit | −0.0034 | [−0.0234, +0.0145] | −0.35 |
| Totals 2.5 LL, frozen | −0.0084 | [−0.0174, +0.0003] | −1.87 |
| Totals 2.5 LL, refit | −0.0092 | [−0.0182, −0.0003] | −1.99 |

Edge bets (> 3pp model edge over closing fair, flat stake, harness rule):

| Arm | Bets | ROI @ open | ROI @ max | ROI @ avg | Mean CLV |
|---|---|---|---|---|---|
| Dixon-Coles | 791 | −8.4% | −1.7% | −7.4% | −4.1% |
| State-space, frozen | 854 | −11.2% | −4.2% | −10.2% | −3.7% |
| State-space, refit | 844 | −12.2% | −5.5% | −11.2% | −3.7% |

By season (1X2 LL; market = Pinnacle close):

| Season | n | DC | SSM | SSM-R | Market | SSM c (home) |
|---|---|---|---|---|---|---|
| 2022-23 | 303 | 0.9833 | 0.9952 | 0.9949 | 0.9590 | −0.06 |
| 2023-24 | 306 | 0.9523 | 0.9617 | 0.9568 | 0.9253 | −0.37 |
| 2024-25 | 272 | 1.0455 | 1.0553 | 1.0580 | 1.0323 | −0.40 |
| 2025-26 (to Nov 15) | 209 | 1.0095 | 0.9900 | 0.9894 | 0.9853 | +0.46 |

The SSM wins the 1X2 comparison only in the partial current season (n = 209, the smallest and
noisiest cell, where its home-win c also flips positive). Across the three complete seasons it
trails DC every year. Nothing in the season pattern suggests a trend that rescues the pooled tie.

**Fitted statics (what the data did to the model).** Frozen fit on 2021-22: α 0.158, γ 0.131,
β −6.00 (λ3 = 0.0025, at the plausibility floor — the optimizer wants it smaller), κ_att 0.0003,
κ_def 0.0015, σ_att 0.257, σ_def 0.208, ρ(att, def) ≈ 0. Boundary refits move γ up to ~0.22 and
σ_def down to ~0.15 as data accrues; β stays pinned at the floor and both κ stay ≤ 0.0023 in
every window. Reading: EPL attack/defense differences are real (σ ≈ 0.25) but nearly static
within a season, defense ratings drift slightly faster than attack, and there is no detectable
shared-goals correlation of the Karlis–Ntzoufras form. The repo's own fit on 49,447
internationals lands in the same place (λ3 = 0.0058, κ half-life ≈ 63 years), so this is a
property of the model class meeting real scorelines, not of this corpus or this implementation.
The likely structural reason: soccer's actual low-score dependence (excess 0-0 / 1-1 mass) is
what Dixon-Coles' tau patch targets cell-by-cell; a single shared Poisson component spreads
positive correlation across all scorelines, which the data reject.

## What it would take to promote

Nothing at the Nov 24 screen: the promotion language (c ≥ 0.25, positive ROI at obtainable
prices) is failed on both prongs by both models, and the SSM is further from the bars than the
incumbent on 1X2. A future case would need, in order: (1) an observation channel with more
information than raw goals — the incumbent's one clear advantage in this bake-off is that it
sees shots-on-target; an xG- or SOT-augmented state-space observation is the single most
promising change and is a new build, not a tuning pass; (2) a draw mechanism shaped like the
data (a low-score adjustment in the spirit of DC's tau) instead of the KN shared component the
data switch off; (3) a fresh walk-forward on which the totals edge — the one genuine signal
found here — survives AND converts into a significant over/under blend c, since a totals-only
model that still trails the close (0.674 vs 0.666) has no product use. Until then the SSM stays
a spike: the code is kept in `~/workspace/soccer-ssm-spike/` (ssm.py is a reusable exact-moment
Gaussian filter if a future model wants one), production soccer is untouched, and SOC-01's
verdict (standalone DC killed, soccer UNVALIDATED) stands unchanged.

## Limitations

- EPL only, and a reduced EPL: the Reep gaps remove seven clubs' matches entirely, so the
  corpus over-weights the 20 resolvable clubs. Both arms face it identically, but absolute
  levels (not the paired verdict) would move if the register were fixed.
- The SSM's statics were estimated under the filter's Gaussian-approximation likelihood, the
  same approximation the repo's training optimizes; an exact-likelihood (SMC) fit could shift
  the statics somewhat. Given that two filter variants and two datasets agree on the fitted
  mechanisms, this is unlikely to change the verdict.
- 2025-26 is a partial season (209 scored matches through Nov 15, 2026).
- Bootstrap CIs resample matches, not dates; date-clustered resampling would widen them
  slightly. The headline comparisons are ties under either reading, so the verdict is insensitive.
