# WP Backtest — Win Probability Only (2025-26 Out-of-Sample)

Lane: NBA live port, WP backtest. Date: 2026-11-29 (run completed
2026-11-30 01:17Z). Data: the assembled play-by-play set in `data/`
(possessions/events parquet, 2022-23 through 2025-26, 5,255 games).
Fit window: 2022-23 + 2023-24 + 2024-25. Test: 2025-26, strictly
out-of-sample. The 2026-27 holdout was not touched. **No market prices
appear anywhere in this lane** — probability first, per the owner's
sequencing; price matching is a later lane.

## Verdict

**The learned model beats Stern out-of-sample, on every headline
metric, every checkpoint, and every event-jump set — and it is fit to
be the WP core the Dec 2–4 engine build starts from.**

- Overall log loss: **learned 0.4671 vs Stern 0.4947** (−0.0276 nats,
  5.6% relative). Brier 0.1575 vs 0.1670. Calibration error (ECE)
  0.0208 vs 0.0495 — less than half of Stern's.
- In the tradeable band (WP 15–85%), graded on the identical state
  set, the gap is larger: **learned 0.6258 vs Stern 0.6594**. Stern
  is the *worst* of the three models in the band — even the
  never-updated pregame anchor (0.6434) beats it there. The desk's
  incumbent measuring stick is dominated exactly where the desk
  trades.
- Event jumps (the property the live desk actually trades): on the
  union of both models' ≥5c Q3/Q4 jumps, the learned model's
  post-play WP grades at log loss **0.5791 vs Stern's 0.6063**. The
  learned model's jumps are the better-calibrated ones on all three
  event sets, including the set Stern itself selected.
- Weakest points, plainly: (1) the learned model still under-rates
  home teams in the 0.4–0.6 WP region by ~3–6c after calibration;
  (2) in close-and-late Q4 states (|margin| ≤ 5) its edge over Stern
  narrows to a log-loss win but a Brier tie — the highest-stakes
  slice is where it is least differentiated. Both are named in
  detail below; neither overturns the verdict.

## Setup

**States.** One state per possession start (the possessions table's
entering snapshot): 1,045,567 states across the four seasons;
782,199 in the fit window, **263,368 OOS states over 1,315 games**
(2025-26 regular season + playoffs). Outcome: home win (finals from
games.parquet; see the defect note on which columns). No sampling or
band weighting — every possession end is a natural state and all are
graded.

**Features (learned model; all knowable at the state, zero
lookahead).** Margin, total points, period, period clock, regulation
seconds remaining, OT flag, elapsed seconds, possession (offense is
home), Stern WP, pregame anchor WP, pre-tip fundamental diffs
(rolling-10 and expanding net-rating diffs, pace diff, rest diff,
back-to-back diff), penalty-foul counters (both teams), last-2:00
penalty counters, bonus flags (offense in bonus as stored; defense
in bonus derived with the conformity-verified rule, OT threshold
included), timeouts remaining (both), starters-on-court counts, and
a lineup adj-RAPM diff built from the on-court fives and the
prior-season impact priors (joined per the dictionary rule; mean
over rated players, with a coverage feature — rated share of the 10
on-court players). No realized in-game player stats are used as
features anywhere.

**Models.**
1. **Stern (incumbent baseline)** — replicated exactly from
   `stage0_audit.py`: WP = Φ((D + 0.57·p) / (13.5·√(t/2880))), with
   its t ≤ 5 endgame clamp. The audit only ever evaluates
   regulation; for OT states this lane applies a documented
   extension (t = seconds left in the OT period; each OT treated as
   a fresh mini-game under the same formula). Regulation-only
   grading is reported alongside and tells the same story, so the
   extension drives nothing.
2. **Pregame anchor (floor)** — logistic regression on pretip
   fundamentals (rolling-10 net diff, expanding net diff, rest diff,
   back-to-back diff, min prior games; median-imputed, fit on
   fit-season games only). Its WP for a game is constant — it is the
   floor any live model must beat.
3. **Learned** — LightGBM (lr 0.03, 63 leaves, min 200/leaf,
   feature/bagging fraction 0.9), trained on 543,260 states
   (2022-23, 2023-24, and 2024-25 games before 2025-01-01), early
   stopping on the latest 12% of those games by date (74,573 states;
   stopped at 125 rounds), then **isotonic-calibrated on the held-out
   fit-window slice of 2024-25 games on/after 2025-01-01 (830 games,
   164,366 states)**. Calibration was fit on the fit window only;
   raw (uncalibrated) numbers are reported alongside and are slightly
   worse (LL 0.4687, ECE 0.0243), so the calibration step earns its
   place. Fit time 92s; full pipeline (state build + fit + all
   grading) 141s.

Gain importance in the fitted booster: Stern WP 50.9%, anchor WP
12.8%, expanding net diff 9.0%, rolling pace diff 8.6%, rolling net
diff 8.1%, margin 5.1%, lineup RAPM diff 2.2%, rest diff 1.8% — the
model is largely "Stern, corrected by team strength and pace", which
is exactly the correction Stern's calibration table below says it
needs.

## Headline grading (2025-26 OOS; outcome = home win)

| Scope | n | Stern LL | Stern Brier | Anchor LL | Learned LL | Learned Brier |
|---|---|---|---|---|---|---|
| Overall | 263,368 | 0.4947 | 0.1670 | 0.6264 | **0.4671** | **0.1575** |
| Regulation only | ~258k | 0.4944 | 0.1670 | 0.6262 | **0.4670** | **0.1575** |
| Q3+Q4 only | 128,797 | 0.3665 | 0.1174 | 0.6259 | **0.3509** | **0.1145** |
| Band, own states | — | 0.6594 (n=157,281) | 0.2330 | 0.6329 (n=258,442) | **0.6135** (n=180,474) | **0.2124** |
| Band, common set (Stern's band) | 157,281 | 0.6594 | 0.2330 | 0.6434 | **0.6258** | **0.2181** |

## Calibration

ECE (equal-width deciles, weighted |predicted − realized|):

| Scope | Stern | Learned |
|---|---|---|
| Overall | 0.0495 | **0.0208** |
| Q3+Q4 | 0.0419 | **0.0189** |
| Band (own) | 0.0572 | **0.0270** |

Overall deciles, Stern — the distortion is systematic, not noise:
Stern prices a trailing home team as if the rest of the game were
between equals, ignoring that the home team was usually the pregame
favorite, so it *understates* home WP all through the lower-middle
range (and overstates it at 0.8–0.9):

| Bin | n | Pred | Realized | Gap |
|---|---|---|---|---|
| 0.0–0.1 | 39,328 | 0.024 | 0.066 | 0.042 |
| 0.1–0.2 | 16,309 | 0.151 | 0.256 | 0.105 |
| 0.2–0.3 | 18,041 | 0.251 | 0.366 | 0.115 |
| 0.3–0.4 | 21,990 | 0.353 | 0.443 | 0.091 |
| 0.4–0.5 | 27,312 | 0.453 | 0.520 | 0.068 |
| 0.5–0.6 | 28,913 | 0.548 | 0.592 | 0.044 |
| 0.6–0.7 | 24,307 | 0.647 | 0.652 | 0.005 |
| 0.7–0.8 | 19,460 | 0.749 | 0.726 | 0.023 |
| 0.8–0.9 | 18,239 | 0.851 | 0.801 | 0.050 |
| 0.9–1.0 | 49,469 | 0.976 | 0.956 | 0.020 |

Overall deciles, learned — much tighter, with one residual pattern:
a mild under-rating of home teams through the middle (bins 0.4–0.7),
worst at 0.5–0.6 (pred 0.547 vs realized 0.608, gap 0.061; in Q3+Q4
the same bin gaps 0.067). Every other bin is within 0.033.

| Bin | n | Pred | Realized | Gap |
|---|---|---|---|---|
| 0.0–0.1 | 28,832 | 0.027 | 0.031 | 0.005 |
| 0.1–0.2 | 13,071 | 0.139 | 0.138 | 0.000 |
| 0.2–0.3 | 20,635 | 0.266 | 0.253 | 0.013 |
| 0.3–0.4 | 19,309 | 0.372 | 0.358 | 0.014 |
| 0.4–0.5 | 33,089 | 0.444 | 0.476 | 0.032 |
| 0.5–0.6 | 33,027 | 0.547 | 0.608 | 0.061 |
| 0.6–0.7 | 36,083 | 0.655 | 0.678 | 0.022 |
| 0.7–0.8 | 17,110 | 0.749 | 0.774 | 0.024 |
| 0.8–0.9 | 21,098 | 0.842 | 0.847 | 0.005 |
| 0.9–1.0 | 41,114 | 0.966 | 0.976 | 0.010 |

Full decile tables for Q3+Q4 and the band are in WP-BACKTEST.json.

## Live checkpoints (one state per game; log loss)

| Checkpoint | n games | Stern | Anchor | Learned |
|---|---|---|---|---|
| End Q1 (first Q2 state) | 1,315 | 0.6317 | 0.6265 | **0.5883** |
| Halftime (first Q3 state) | 1,315 | 0.5293 | 0.6265 | **0.5037** |
| End Q3 (first Q4 state) | 1,315 | 0.3935 | 0.6265 | **0.3736** |
| Q4 6:00 (first Q4 state ≤ 6:00 left) | 1,315 | 0.2885 | 0.6265 | **0.2749** |

Two readings: the learned model wins all four checkpoints, and its
margin over Stern *shrinks* as the game resolves (−0.043 at end Q1
to −0.014 at Q4 6:00) — late, the state is mostly margin and clock,
which is Stern's home turf. And at end Q1, Stern (0.6317) is
marginally *worse than the pregame anchor that never updates at
all* (0.6265): early in games, margin/time alone destroys more
information than it adds.

## Event-jump quality

Method, stated plainly: there is no hindsight "true" WP to grade a
jump against, so jumps are graded by the **calibration of the
post-play state** — for each Q3/Q4 possession-resolution event
(scoring possession or turnover, the audit's qualified-play
definition at possession granularity; pre/post taken at the same
clock, possession flipped), take each model's post-play WP and grade
it against the realized outcome over the event set. 23,284 events in
the union of the two models' |ΔWP| ≥ 5c sets.

| Event set | n | Stern post LL | Learned post LL | Stern post Brier | Learned post Brier |
|---|---|---|---|---|---|
| Stern-qualifying | 15,297 | 0.6393 | **0.6260** | 0.2218 | **0.2181** |
| Learned-qualifying | 15,035 | 0.5898 | **0.5490** | 0.1919 | **0.1840** |
| Union | 23,284 | 0.6063 | **0.5791** | 0.2027 | **0.1974** |

On the union set, mean predicted vs realized: learned 0.500 vs
0.522; Stern 0.483 vs 0.522 — both under-rate the home side after
big plays (the same mid-band home pattern), Stern more so. Mean
|ΔWP| is comparable (union: Stern 6.66c, learned 6.50c), so the
learned win is not "jump less" — its post-play levels are simply
better placed. One downstream caution: because Stern's mid-range
distortion inflates its |ΔWP| for trailing-home states, a
Stern-qualified staleness set is a biased event population; the
learned model's qualifying set grades better *and* is the cleaner
population to build the desk's event definition on.

## Stress slices (log loss / Brier)

| Slice | n | Stern | Learned | Reading |
|---|---|---|---|---|
| Close late: Q4, \|margin\| ≤ 5 | 17,446 | 0.6010 / 0.2027 | **0.5893** / 0.2032 | Learned wins LL; Brier a tie (Δ0.0005). Weakest slice. |
| Bonus-heavy: either side in bonus | 100,728 | 0.4389 / 0.1449 | **0.4158 / 0.1387** | Clear learned win; the verified bonus state earns its keep. |
| Foul pressure: Q4 last 2:00, a last-2:00 penalty foul on record | 7,279 | 0.1576 / **0.0410** | **0.1412** / 0.0420 | Split: learned better LL, Stern better Brier by 0.001. |

Per-player foul trouble (a star sitting with 4–5 fouls) is **not
identifiable** in the possessions table — states carry team foul
counters and bonus flags, not per-player foul counts — so the
bonus-heavy slice above is the foul-state stress test this data
supports. Closing that gap needs an events-derived per-player foul
state, a build decision for the engine lane, not something this
backtest can fake.

## Where the learned model is weakest (ranked)

1. **Mid-band home under-rating.** Bins 0.4–0.7 run 2–6c low on the
   home team, worst at 0.5–0.6, overall and in Q3+Q4, *after*
   isotonic calibration on 2024-25. Either the anchor/team-strength
   correction is still slightly underweighted for home favorites, or
   2025-26 home teams in that band genuinely outperformed the fit
   window's pattern. For the price-matching lane: treat learned WP
   in 0.50–0.60 as biased low by up to ~5c until a per-season
   recalibration check says otherwise.
2. **Close-and-late differentiation.** In Q4 |margin| ≤ 5 the
   learned edge over Stern is LL-only; on Brier it is parity. The
   desk's most valuable states are where the model adds the least
   over the incumbent. More capacity aimed at late-close states
   (interaction features, late-game-specific calibration) is the
   obvious next iteration — after the Dec 2–4 build, not instead
   of it.
3. **Checkpoint decay.** The edge over Stern halves from end Q1 to
   Q4 6:00. Expected (late states are near-deterministic), but it
   caps how much a better WP alone can add late; late-game edge
   will have to come from the jump/population side.

## Data defects hit (beyond the owner-accepted gaps)

- **games.parquet `final_home`/`final_away` are all-null on disk**,
  despite DATA_DICTIONARY naming them canonical. The populated
  columns are `final_home_score`/`final_away_score` (0 nulls, 100%
  agreement with the ESPN finals). This lane coalesced
  (`_score` first, fallback to the null pair) in `wp_model.py` and
  graded on the ESPN-verified values. The dictionary should be
  corrected by whoever owns it; nothing in the grading depends on
  the null columns.
- The two known defective source score columns (22301202 in the fit
  window, 22500232 in OOS) flow into possession state scores for
  those games; finals are ESPN-corrected, so outcomes are right,
  but 22500232's in-game margins after its mid-game freeze are
  wrong in the source stream. Bounded impact: 1 of 1,315 OOS games.
  Not repaired (owner-accepted gap #4) and not re-litigated here.
- The possessions table carries no shot-clock-at-start column
  (shot_clock_rem exists per event in the events table as a
  reconstruction); it was not used as a feature.

## Deliverables and reuse

- `WP-BACKTEST.json` — every number in this memo, plus full decile
  tables for overall / Q3+Q4 / band scopes, per-checkpoint Brier and
  mean-pred/realized, band-common grading, regulation-only grading,
  and the complete jump tables.
- `wp_model_artifact.joblib` — fitted anchor pipeline + LightGBM
  booster + isotonic calibrator + feature list + fit metadata.
  Load via `wp_model.load_artifact()`; predict with
  `LearnedWP.predict(states)` on any frame produced by
  `wp_model.build_states()` (or any frame carrying the FEATURES
  columns). The Dec 2–4 engine build should treat this artifact's
  WP as its starting core and Stern as a cross-check only.
- `wp_model.py` — Stern replication (exact audit constants + the
  documented OT extension), state builder, anchor, learned model.
- `wp_eval.py` — the grading harness: `grade()`, `decile_table()`,
  `grade_all()`, checkpoint/stress/jump grading; rerun with
  `python wp_eval.py` (loads the artifact) or `--fit` to retrain.
  The price-matching lane can import the same harness and add price
  columns to the state frame without touching the WP grading.
- Libraries: everything needed was already in the build1 venv
  (LightGBM 4.7.0, scikit-learn 1.6.1, scipy 1.15.2, pandas 2.2.3).
  Nothing was installed.
