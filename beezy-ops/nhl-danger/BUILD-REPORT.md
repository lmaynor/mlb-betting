# NHL-XG-01 — Shot-Location & Dangerous-Chance Feature Layer: Build Report

Built Dec 1–2, 2026. Code: `code/build_nhl_danger.py` (stage 1), `code/stage2_lift_witness.py` (stage 2). Outputs: `out/`. One run note: the stage-1 process was killed by an external SIGTERM ~81 minutes in, after all stage-1 outputs had been written; the lift/witness stage was re-run separately from the saved aggregates and completed cleanly. No fleet/recorder processes or refit-program directories were touched.

## Verdict up top

1. **The per-shot layer earns its place.** A coordinates + context goal-probability model grades log loss **0.2201** with calibration slope **0.983** on a strict out-of-time 2025-26 holdout (n = 126,647 unblocked attempts), versus 0.2464 for a distance-only baseline. Shot location plus rebound/situation context is worth −0.026 log loss over distance alone, and the model sits at the public witness bar on 2026-27 (see §4).
2. **Trailing danger aggregates do NOT add lift to the goals engine's player-game target.** On the engine's graded rows (holdout n = 61,881 player-games, 2025-26 onward), bolting trailing xG / high-danger rates onto the engine's mu made the NegBin log loss *worse*: 0.4510 raw → 0.4534 with danger. The likely reason is redundancy, not noise: the graded variant is the engine's `xg_exp` build, which already consumes expected-goals information, so trailing danger rates carry little the mu doesn't already price. The aggregates are packaged for the Dec 3 / Dec 5-6 builds, but on this evidence they should enter as a shadow witness, not a pricing input.
3. **Danger covariates do NOT fix the saves model's −7.1pp problem.** On the saves engine's graded rows, count-level bias is ~0 to begin with (fit-window mu − actual = −0.02 saves; holdout +0.08), and the engine's residuals are essentially uncorrelated with opponent danger (r ≈ 0.02). The −7.1pp lives in prop-probability space on the priced population, not in count residuals; danger features don't move it. The prescribed lever remains the intercept fix (bottom-up opponent shot volume + league offset). Measurement only — no serving weights were touched.

## 1. Sources and coverage

| Source | What | Coverage |
|---|---|---|
| Banked NHL PBP shot extracts (`res07-work/data/nhlroot/NHL/shots/`, NHL-API-derived) | Every shot attempt (goal/sog/miss/block) with x/y coordinates, precomputed distance/angle, shot type, situation, skaters, goalie ID | 575,678 attempts; 2023-24: 181,565 (1,511 gms), 2024-25: 177,443 (1,503), 2025-26: 173,136 (1,498), 2026-27 partial: 43,534 (390). Coordinates present on 99.95% of rows. Unblocked attempts (goal/sog/miss): ~127–131k per full season |
| MoneyPuck per-season shot files (downloaded this run from peter-tanner.com/moneypuck, declared UA) | Shot-level file with MoneyPuck `xGoal` per shot, their rebound/rush flags, arena-adjusted coordinates | 2023-24: 122,473 rows; 2024-25: 119,871; 2025-26: 119,272. `xGoal` kept as a witness column only, never a target |
| RES-07 replay predictions of the serving engines (`res07-work/out/nhl_trained/`) | The goals/saves engines' own mu/alpha per player-/goalie-game — the reconstructed graded equivalent of the serving bundle | Goals: 112,201 player-games, 2024-10-04 → 2026-11-14, 100% joined to box-score actuals. Saves: 6,234 goalie-games, same window, 100% joined |
| Box-score masters (`nhlroot/NHL/`) | Actual goals (skaters), actual saves/shots-against (goalies), game dates, team IDs | Full join coverage as above |

The two owner-sent repos (war-on-ice/nhlscrapr, jamesmartherus/shotplot) were not used, per the parent assessment: methodology provenance only.

## 2. Feature definitions (per shot)

Built on the PBP extract, attempts sorted within game by period + clock:

- **distance / angle**: the extract's `dist_ft` / `angle_deg` (feet / degrees from the attacked net).
- **rebound**: 1 if the same team's previous attempt was within 3 seconds and was on goal (event sog or goal).
- **rush**: **unavailable from this source** — the extract is shot events only, with no zone entries, faceoffs, or turnovers to anchor a rush proxy, so no rush flag was fabricated. (MoneyPuck's own `shotRush` was used in the MoneyPuck-side model in §3.)
- **high_danger**: home-plate trapezoid oriented to the attacked net at |x| = 89: let dx = 89 − |x| (feet from the goal-line plane); high-danger if 0 ≤ dx ≤ 30 and |y| ≤ 6 + 0.55·dx (6 ft half-width at the crease widening to ~22.5 ft at the faceoff-dot depth), **or** shot distance ≤ 10 ft regardless of angle. Yields ~16 high-danger unblocked attempts per team-game in coverage — a generous home plate, stated here so nobody mistakes it for Natural Stat Trick's official HDCF.
- Also: empty-net flag, manpower differential (skaters for − against), period, seconds since the previous attempt by either team (log), home/away.
- Target universe: **unblocked attempts only** (goal/sog/miss). Blocked shots are excluded from the goal-probability target (they cannot score directly) but remain in `shot_features.parquet`.

Per-shot model: gradient boosting (HistGB) on the features above + shot-type one-hots. For the aggregate features, a separate instance (`xg_ours`) was trained on **2023-24 only**, so every xG value feeding the graded window (Oct 2024 onward) comes from a model that pre-dates it.

## 3. Per-shot model grades (strict out-of-time: train 2023-24 + 2024-25, test 2025-26)

Our PBP extract (n = 126,647):

| Model | Log loss | Calib. slope | Intercept |
|---|---|---|---|
| Distance-only logistic | 0.2464 | 0.914 | −0.212 |
| Full logistic | 0.2282 | 0.956 | −0.163 |
| **Full GBM** | **0.2201** | **0.983** | −0.093 |

Same models on the 2026-27 partial slice (n = 31,846): distance-only 0.2520, full logit 0.2347, full GBM 0.2259 (slope 0.990).

MoneyPuck universe (n = 119,271, same split; universes differ slightly from ours, so cross-source comparisons are indicative):

| Model | Log loss | Calib. slope | Intercept |
|---|---|---|---|
| MoneyPuck `xGoal` (raw, as published) | 0.2221 | 0.831 | −0.377 |
| Distance-only logistic (MP features) | 0.2462 | 0.899 | −0.244 |
| Our GBM on MP features (incl. their rebound/rush) | 0.2284 | 0.944 | −0.194 |

Reading: location+context features beat distance-only by ~0.026 log loss on both universes. MoneyPuck's own xG — built on a richer feature set — beats a coordinates-only GBM on their rows (0.2221 vs 0.2284) but is visibly miscalibrated raw on 2025-26 (slope 0.83, over-predicting). Our PBP model (0.2201 on our universe) is in the same class as MoneyPuck's xG.

## 4. Witness bar (hockey_hacks public xG reference)

Public reference (LightGBM, 502,509 unblocked shots, season-blocked splits, recency-weighted): untouched 2026-27 test AUC 0.7823 / log loss 0.2296 / goals-to-predicted 0.998.

Ours on the comparable 2026-27 partial slice (n = 31,846; trained flat on 2023-24 + 2024-25 only, no recency weighting, no 2025-26 training data): **log loss 0.2259 (better than the bar), AUC 0.7744 (a touch below their 0.7823), goals-to-predicted 0.955** (we under-predict total goals ~4.5% on 2026-27; the reference is level-calibrated at 0.998, helped by training through the prior season). Splits and universes differ, so this is a witness line, not a race result: the layer is at the public bar on log loss, slightly behind on AUC and level. Not chased further, per instructions. The 2023-only feature model behind the aggregates scores 0.2268 / AUC 0.7718 / 0.950 on the same slice.

## 5. The lift tests (the part that matters)

Discipline: engine graded rows split by date — fit window 2024-10-04 → 2025-09-30, holdout 2025-10-01 onward. Danger features are trailing (pre-game) aggregates only. Learner-matched ablation: a Poisson GBM given log(mu) alone vs log(mu) + danger features, plus the raw engine distribution graded directly (NegBin with the engine's own alpha).

### Goals (player-game; engine variant `pred_goals_xg_exp`, alpha 0.11; holdout n = 61,881)

| Variant | NegBin log loss (holdout) |
|---|---|
| Raw engine mu | **0.4510** |
| Engine mu × global recalibration (fit-window factor 1.033) | 0.4511 |
| Poisson GBM on log(mu) only | 0.4518 |
| Poisson GBM on log(mu) + danger aggregates | 0.4534 |

Danger features: player's trailing attempts/xG/HD/rebounds per game; his team's trailing xG for/against and HD for/against; opponent's trailing xG-against/HD-against. **No lift — a small degradation (+0.0024 vs raw).** Interpretation: the `xg_exp` engine already prices expected-goals information, so trailing danger is redundant at player-game grain; player-game goal counts are also extremely noisy (holdout mean mu ≈ 0.18), leaving little headroom for slow-moving rate features. If the Dec 5-6 goals wiring proceeds, these aggregates should ride as a shadow witness and be re-tested against the `noxg` variant (where redundancy is absent by construction) before any pricing use.

### Saves (goalie-game; engine variant `pred_saves_xg`, alpha 0.05; fit n = 2,796, holdout n = 3,438)

- Count-level bias: fit window mu − actual = **−0.017 saves**; holdout **+0.083 saves (+0.35%)**. On this graded population there is no material level bias in counts — the known −7.1pp is a bias in prop *probabilities* on the priced forward bank, a different population and space.
- Residual correlations (fit window): opponent trailing xG-for r = **0.022**, opponent trailing HD-for r = **0.020**, goalie's own trailing xG-faced r = **0.009**. Danger explains essentially none of the engine's count error.
- NegBin log loss (holdout): raw engine **3.3825**; GBM log(mu) only 3.4058; GBM log(mu) + danger 3.4864. The danger GBM did shrink the (already tiny) holdout count bias to +0.011, but at a clear cost to the distribution grade — not a trade worth making, and not a fix for a probability-space intercept problem in any case.
- **Conclusion for the Dec 6 gate:** opponent danger is not the saves model's missing variable. The intercept repair already prescribed (bottom-up opponent shot volume + rolling league offset) targets the actual failure mode; this test adds no evidence against it and none for a danger covariate. Measurement only; no serving weights changed.

## 6. Data notes (era drift — from tonight's scan lane, folded in)

**Tip-in reclassification is real in the feed and it bites.** Tip-in share of unblocked attempts in our extract: 8.64% (2023-24) → 8.74% (2024-25) → **9.33% (2025-26)** → **9.87% (2026-27 partial)**. The broader shot-type mix is also drifting (wrist 71.6k → 55.3k attempts while snap rose 18.6k → 32.0k across 2023-24 → 2025-26), consistent with feed-side relabeling rather than play change.

Consequence, measured on the headline GBM's holdouts:

| Slice | n | Log loss | AUC | Goals / predicted |
|---|---|---|---|---|
| 2025-26, tip-in rows | 11,905 | 0.2392 | 0.655 | **0.764** |
| 2025-26, all other rows | 114,742 | 0.2181 | 0.789 | 0.977 |
| 2026-27p, tip-in rows | 3,169 | 0.2286 | 0.664 | **0.721** |
| 2026-27p, all other rows | 28,677 | 0.2256 | 0.784 | 0.985 |

Models trained on the earlier era treat "tip-in" as the old, genuinely-dangerous category and over-predict goals on the diluted 2025-26+ tip-in rows by roughly 30–39%. Non-tip rows are clean (goals/predicted 0.98). **Recommendation for any fit spanning this boundary: era-split, or drop/relabel the shot-type feature for tip-in rows in 2025-26+, before trusting shot-type one-hots.** The aggregate features inherit a milder version of this (the 2023-trained `xg_ours` over-scores modern tip-ins); it is one more reason the aggregates graded as redundant-but-harmless rather than helpful in §5. Affected rows are identifiable in `shot_features.parquet` via `shot_type == "tip-in"` and `season >= 2025`.

## 7. Outputs and pre-game safety

All under `~/workspace/beezy/nhl-danger/out/`:

| File | Grain | Safety |
|---|---|---|
| `shot_features.parquet` (575,678 rows) | One row per shot attempt, with engineered features + `xg_ours` | **Post-game.** A game's own shots and outcomes. Training data for later games only; never a same-game feature source. Blocked attempts included (xg_ours null there — the model scores unblocked attempts) |
| `player_game_danger.parquet` (366,919 rows) | Player-game (all played skater games) | `trail_*` columns **pre-game safe**: expanding means over strictly prior games, shrunk toward league means (k = 5), xG from the 2023-24-trained model. `game_*` columns are that game's own shots — **post-game**, label/training side only |
| `team_game_danger.parquet` (20,390 rows) | Team-game (both teams, all master games) | Same split: `trail_*` (k = 3 shrinkage) pre-game safe; `game_*_f/_a` post-game. **Caveat:** `game_*` are 0 for games outside shot coverage (pre-2023-24, ~52% of master rows) — filter to covered games before use |
| `goalie_game_danger.parquet` (40,772 rows) | Goalie-game (all played goalie games) | Same split: `trail_*_faced` pre-game safe (k = 5); `game_*_faced` post-game |
| `per_shot_grades.csv`, `moneypuck_grades.csv`, `witness_era.csv`, `lift_goals.csv`, `lift_saves.csv`, `pbp_coverage.csv` | Grading artifacts | n/a |

One construction note: historical shots inside the trailing windows are scored by the 2023-24-trained model, which saw those shots in its own training — standard for feature construction; every graded holdout in this report is strictly after both the feature model's window and the trailing windows it consumes.

## 8. Bottom line for the Dec builds

- **Adopt** the per-shot xG layer as the shot-quality primitive (it is well calibrated out-of-time and at the public bar). Any Dec fit using shot type must handle the tip-in era break (§6).
- **Do not** wire trailing danger aggregates into goals pricing on this evidence; keep them as a shadow witness and re-test against the no-xG engine variant if that variant is ever the pricing candidate.
- **Saves:** danger is not the fix; proceed with the prescribed intercept repair for the Dec 6 read.
