# Wave 3 NHL lane — BUILD REPORT (Dec 2, 2026)

Two deliverables: MOD-NHL-SOG-v2 (board-only refit) and the NHL goals
Kalshi shadow wiring. Nothing was armed, no order path exists in
anything built here, and no running lane, fleet process, or cron was
touched. All grading is strict out-of-time; the SOG training code
carries the <s discipline and a leak assertion (below).

---

## Deliverable 1 — MOD-NHL-SOG-v2

### Design

Bottom-up per skater-game, in the shape the Nov 11 replication verified
for the public model, rebuilt on our own banked data:

- **Stage 1, structural mean**: mu = E[TOI] x attempt rate/60 x on-net
  share x opponent suppression factor. Every rate is an
  exponentially-decayed trailing aggregate over strictly prior games
  (halflife 20 games for attempts/on-net, 6 for TOI), shrunk toward
  position priors (300 prior minutes for attempt rate, 150 prior
  attempts for on-net share, per the public model's conventions).
  Opponent factor: opponent's decayed SOG-against per game, shrunk
  toward the league mean (30.28 in the prior window).
- **Stage 2, ratio correction**: a Poisson GLM on the log ratio with
  offset log(mu) over [log mu, TOI, attempt rate, on-net share,
  opponent factor, home, position, experience], fit per training
  window only. This stage is load-bearing: stage 1 alone grades
  LL 0.6951 / bias -7.0pp on the outside set (it systematically
  under-projects the lined, high-TOI population); with the correction,
  0.6831 / -1.78pp.
- Probabilities from NegBin(mu, alpha), alpha MLE-fit per window
  (0.060-0.061 in both folds).
- Position priors and shrinkage constants fit on 2023-24 only, held
  fixed for both grading folds. Shot type is never a feature.
- Inputs: banked PBP extract (`res07-work/data/nhlroot/NHL/shots/`,
  575,678 attempts) for attempts/on-net; box-score masters for TOI,
  SOG outcomes, and team SOG-against. The NHL-XG-01 danger aggregates
  were NOT used as inputs (witness-only by ruling; their lift test for
  counts was negative).

### Era rule (binding check, reported as required)

Tip-in share of unblocked attempts replicates the NHL-XG-01 finding
exactly: **8.64% (2023-24) -> 8.74% -> 9.33% -> 9.87% (2026-27
partial)**. Because shot type is not a feature anywhere in this model,
the relabeling cannot contaminate the fit.

Shot-attempt VOLUME is **not** era-stable: attempts per game fall
steadily, 120.6 -> 118.4 -> 116.2 -> 112.2 (2026-27 partial,
early-season window), and SOG per team-game 30.28 -> 28.27 -> 27.83 ->
27.41. The model absorbs this by construction: all rates are
decayed trailing aggregates and every grading window refits its level
and correction on prior data only. No era split was needed for the
count target, and none was applied.

### Coverage, stated before grades

- **Archive count folds**: all regular-season skater-games with at
  least one prior game: 47,082 (2024-25 fold) and 47,100 (2025-26
  fold). Full coverage of the master, no sampling.
- **Outside priced set**: the Nov 11 replication file
  (`res07-work/out/sog_rows.parquet`), 16,010 BettingPros-consensus
  rows from 2025-26 carrying the public model's frozen probabilities.
  483 rows (3.0%) had names that do not map to a master player_id and
  were dropped; **15,515 graded**.
- **Pinnacle**: an exact Pinnacle comparison is **not reproducible
  from banked data** — no Pinnacle SOG history exists anywhere in our
  stack (BettingPros and ParlayAPI both lack it; the public model's
  lines came from a paid Odds API archive). That prong is
  **ungradeable-on-price** from what we hold, stated as a verdict, not
  filled in. The reproducible outside grade is against the multi-book
  consensus and the public model's own probabilities on identical rows.

### Grades

Archive count folds (NegBin log score of the count itself):

| Fold (train) | n | NB log score | Count bias | Kappa (Pearson) | Alpha |
|---|---|---|---|---|---|
| 2024-25 (2023-24) | 47,082 | 1.5440 | +0.008 | 1.023 | 0.060 |
| 2025-26 (2023-24 + 2024-25) | 47,100 | 1.5327 | -0.027 | 1.031 | 0.061 |

Outside set, 2025-26 (over/under at the consensus line):

| Model | Log loss | ECE | Slope | Bias |
|---|---|---|---|---|
| **SOG-v2** | 0.6831 | 0.0197 | 0.895 | -1.78pp |
| BP consensus | 0.6815 | 0.0075 | 1.095 | +0.14pp |
| Public v2 (frozen) | 0.6818 | 0.0169 | 0.919 | -1.24pp |

Blend uplift vs consensus (probability blend, day-clustered bootstrap
B = 2,000): mean gain +0.00028 / +0.00033 / +0.00036 at w = 0.15 /
0.20 / 0.25, with the 95% lower bound above zero at all three
(+0.00006 / +0.00006 / +0.000001). At w = 0.33 the gain is +0.00037
but the lower bound crosses zero (-0.00012): uplift is certified only
to w = 0.25.

Head-on, the model trails the consensus (paired -0.00165 +- 0.00070,
day-clustered) and sits a hair behind the public model. A sensitivity
with all correction parameters fit on 2024-25 only (still strictly
before the test window) graded worse (bias -2.39pp), so the pooled
primary spec stands as reported, not shopped.

### Tier-2 verdict

| Bar | Result |
|---|---|
| ECE < 0.030 | **PASS** (0.0197) |
| Slope in [0.85, 1.15] | **PASS** (0.895) |
| Kappa in [0.90, 1.10] | **PASS** (1.02-1.03, count folds) |
| Blend uplift LB > 0, some w in [0.15, 0.40] | **PASS** (w 0.15-0.25) |
| |Bias| < 1.25pp | **FAIL** (-1.78pp) |

**PARTIAL PASS.** The residual bias concentrates in the line-1.5
bucket (-2.57pp on 8,311 rows — mid-tier shooters), with a mild
within-season drift (Oct -0.5pp to Feb -3.1pp). On this evidence the
model earns a board weight of **0.20-0.25, not the full ~1/3** the
family has been carrying, and the line-1.5 bias is the named defect
for the next iteration (the likely missing piece is EV/PP TOI splits,
which the public model draws from the NHL stats API and our banked
masters do not carry). Kill-ledger row: `outputs/kill_ledger_row.json`.
Board-only as specified: Kalshi lists no SOG series, so this model
informs and never trades.

Leak discipline: priors fit on 2023-24 only; every feature is a
strictly-prior-game aggregate (a player plays at most one game per
date, so game order is date order); a 200-row assertion recomputing
prior-game counts from raw data passed.

---

## Deliverable 2 — NHL goals shadow wiring

### Bundle verification (before any wiring)

The serving bundle is `nhl/props/trained.py` in the main repo, stored
in GCS under `Models/nhl_props/`. Current version **20261129T140554Z**,
trained through 2026-11-28, written under xgboost 2.1.4. I downloaded
it to `nhl-wave3/bundle/` and loaded it through the repo's own
`load_bundle` under a pinned xgboost 2.1.4 venv (`nhl-wave3/venv214/`):
**the loader's canary passes for all four stats** — the loaded boosters
reproduce the bundle's stored predictions on real training rows, and
the feature lists match this code's SPECS. (The build venv's xgboost
3.4.1 was deliberately not used; cross-version skew is exactly what
the canary exists to refuse.)

Published-grade reproduction on a sample: 2,048 as-served goals rows
from the production paper track (11 sampled settled slates, Nov
2 - Dec 1, 2026), graded from their banked first/last snapshots:
model log loss **0.4700** vs market **0.4690** (a tie — the published
"AS GOOD" profile), encompassing blend weights b(model) = **0.336** /
c(market) = 0.533 (the model carries roughly a third of the blend,
consistent with the Nov 1 study's c = +0.37 in its parameterization),
model bias -0.55pp. The bundle that is wired is the bundle that
produced the published evidence. Details:
`outputs/paper_track_goals_sample_grades.json`,
`outputs/bundle_verification.json`.

### The scorer

`goals_shadow_scorer.py` — standalone, shadow only, no order path, no
arming surface. Per RUL-20261201 Q3, for every Kalshi KXNHLGOAL
market it computes the exact NegBin survival probability at the
market's own strike (0.5 / 1.5 / 2.5, never cross-paired), then:

- **Cohort A** (valid two-way POWER-devig panel at the identical
  strike, >= 2 books): p_blend = 0.35 p_model + 0.65 p_panel. Two
  parallel arms are banked per side: HARD (panel beats ask + exact
  fee, and blend clears ask + fee + 2.5c) and SOFT (panel within
  1.5c through the floor, blend clears +2.5c, |p_model - p_panel|
  <= 10pp).
- **Cohort B** (no panel at that strike): model-only, fire at
  p_model >= ask + exact fee + 3.5c.
- Fees use the desk's exact ceiled taker-fee semantics at the min-lot
  probe (4 contracts).
- Every scored row banks the NHL-XG-01 trailing danger aggregates as
  a **witness column** (trailing attempts/xG/high-danger/rebounds per
  game plus a `witness_vintage` date). The witness is never an input.

Outputs per slate: `shadow_bank/<date>.jsonl` (every row, scored or
not, with the reason when not) and `<date>.summary.json` (rows,
matched share, fires per arm). Daily-run requirements are in
`RUN-NOTE-goals-shadow.md`. No fleet registration and no cron were
created, per instructions; the run note states what a daily run needs.

### Dry run — Nov 30, 2026 slate (banked data end-to-end)

Inputs: Kalshi side from the stopped canary's banked verification
audit (last evaluation per ticker); predictions from the as-served
paper track for that date (mu per player) with the bundle's own
nb_alpha = 0.04; panel fairs and book counts from the audit's own
snapshots. Coverage, stated plainly: the canary evaluated only **23
distinct goal markets** that night out of roughly 195 listed per game
across 6 games — that thin banked record is all that exists for a
completed slate, and it is what the dry run proves the pipeline on.

Result: 23 rows banked, **9 scored** (all 9 panel-matched; the audit
only carries panel snapshots, so Cohort B does not populate in the
dry run — it populates in live operation when the full market list is
pulled), **1 hard-arm fire** (Cole Caufield NO at 0.5), 0 soft-only
fires, witness coverage 100% of scored rows (vintage Nov 7-14 — the
danger layer's local coverage ends Nov 14; the vintage is printed on
every row so the staleness is explicit, and the run note covers the
refresh).

The other 14 markets returned NO_MODEL_PREDICTION: the dry run's
prediction source was the paper track, which banks only the
board-priced subset (41 players across the 6 games). That is a
dry-run input limitation, not a scorer limitation — the run note
requires full-roster bundle scoring for live slates, which is what
makes the ~195-market tail (and Cohort B) real.

One data-quality flag found by the dry run: on Nov 30, both the paper
track and the canary audit carry a few players under a wrong game
label (Dylan Larkin and Vincent Trocheck appear under MTL@UTA in both
sources, consistently — their mu values are their own). The joins are
internally consistent so the dry run is valid, but the scorer's live
adapter keys on (player, ticker); game codes should be treated as
advisory until the upstream assignment defect is fixed.

### Track A clock

The wiring is complete and proven end-to-end. The 7-slate Track A
clock (mean CLV >= +1.5c by the Dec 15 read) starts with the first
live slate scored under the run note after this report.

---

## Files

- `sog_build.py` — SOG-v2 training/grading, strict out-of-time.
- `outputs/sog_metrics.json` — full SOG grades, era tables, blend grid.
- `outputs/sog_outside_graded.parquet`, `outputs/sog_count_fold_*.parquet`.
- `outputs/kill_ledger_row.json` — SOG, fleet format.
- `outputs/sog_paired_vs_consensus.json`, `outputs/sog_sensitivity.json`.
- `verify_bundle.py`, `outputs/bundle_verification.json`,
  `outputs/paper_track_goals_sample_grades.json`.
- `goals_shadow_scorer.py`, `RUN-NOTE-goals-shadow.md`,
  `shadow_bank/2026-11-30.jsonl` + `2026-11-30.summary.json` (dry run).
- `bundle/` — local mirror of bundle version 20261129T140554Z.
