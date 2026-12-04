# MOD-TPS-v1 — Build Report (registry MOD-18)

Built Dec 2, 2026. Lane: `mod-tps-v1`. Code: `code/build_tps.py`
(joint simulations), `code/grade_tps.py` (TPS grading),
`code/extract_first_basket.py` + `code/build_first_basket.py` (first
basket). Outputs: `outputs/metrics.json`, `outputs/kill_ledger_row.json`,
`outputs/graded_rows.parquet` (TPS holdout), `outputs/graded_rows_1b.parquet`,
per-season sim rows and fitted params. Shadow only; nothing served,
wired, or armed; no desk or fleet process touched; WORKSTREAMS.md not
edited (coordinator updates the registry).

## Verdict up top

**KILL — for both heads, on the primary metric.** There is no priced
witness for either market: the RES-07 priced store carries only
pts/reb/ast/threes/pra rows, no `top_point_scorer` or `first_basket`
rows exist, so both heads are **ungradeable-on-price** (MOD-CBB-GL
precedent) and the blend bar (c* ≥ 0.15) does not apply. Graded against
climatology instead:

- **Top Point Scorer** is well calibrated (ECE 0.0023, bar < 0.025)
  and beats the raw points-share baseline on Brier (0.7805 vs 0.8344),
  but it **loses decisively on multiclass log loss**: 2.528 vs the
  baseline's 2.382, paired +0.146 ± 0.017 per game, bootstrap
  P(model better) = 0.0. The argmax sanity check is a tie (model
  40.3% vs baseline 40.3% of games). The joint-draw order statistic
  puts too little mass on mid-rotation eruption games; at N = 4,000
  its tail probabilities are thinner than reality, and log loss is
  the metric that prices tails.
- **First Basket was built** (the opening-tip archive exists in
  DUCK-01 and the ESPN PBP mirror is banked in GCS) and graded: a
  statistical tie with the starter usage-share climatology on both
  LL (2.2976 vs 2.2963; paired +0.0013 ± 0.0013) and Brier (0.89884
  vs 0.89867), ECE 0.0009, argmax hit 12.9% vs 11.9%. The fitted
  temperature sits at the search bound (T = 10), i.e. the raw
  Bradley-Terry + first-FG-share probabilities only grade acceptably
  when flattened to near-uniform. No earned edge; no weight.

## Headline grades

### Top Point Scorer (holdout: 2,460 games ≥ 2024-10-01, 52,949 player-games)

| model | multiclass LL | Brier | ECE (pooled OvR) | argmax hit |
|---|---|---|---|---|
| MOD-TPS-v1 (temperature 0.982) | 2.5280 | 0.7805 | 0.0023 | 40.33% |
| climatology: expected-points share | **2.3816** | 0.8344 | 0.0040 | 40.28% |
| climatology, temperature-fit (T = 0.248) | 2.5666 | 0.7782 | 0.0023 | 40.41% |

Paired LL, model − raw-share baseline: +0.1464 ± 0.0174 (game
bootstrap, B = 2,000), P(diff < 0) = 0.0. Monte Carlo error at
N = 4,000: median per-game SE on the argmax player's p_TPS = 0.0076 —
an order of magnitude below the LL gap, so the loss is not MC noise.

### First Basket (holdout: 2,303 games, 10 starters per game)

| model | multiclass LL | Brier | ECE (pooled OvR) | argmax hit |
|---|---|---|---|---|
| MOD-TPS-v1 1B (temperature 10.0, at bound) | 2.2976 | 0.8988 | 0.0009 | 12.94% |
| climatology: starter usage share | 2.2963 | 0.8987 | 0.0006 | 11.90% |

Paired LL: +0.0013 ± 0.0013, P(diff < 0) = 0.17. Uniform reference:
LL = ln 10 = 2.3026 — both models sit barely under it on LL while
clearly beating it on Brier; the discriminative content of this
market, beyond who the high-usage starters are, is minimal at this
feature set.

## Bar-by-bar check (RUL-20261201-C Market 16)

| bar | threshold | TPS | First Basket |
|---|---|---|---|
| ECE | < 0.025 | 0.0023 ✓ | 0.0009 ✓ |
| multiclass LL vs witness/baseline | beat | ✗ (+0.146 vs climatology) | ✗ (tie, +0.0013) |
| multiclass Brier vs baseline | beat | ✓ vs raw share; ✗ tie vs temp-fit share | ✗ (tie) |
| blend c* ≥ 0.15, P(c* > 0) ≥ 0.90 | priced panel only | n/a — no priced rows | n/a — no priced rows |
| temperature on fit fold only, <s asserted | required | ✓ (T fit on 2023-24; asserted in code) | ✓ (same chain) |

ECE method (declared, both heads): pooled one-vs-rest over all
player-game entries, 10 equal-mass bins on predicted probability,
weighted mean |p̄ − ȳ| with tie-split outcomes for TPS.

## Kill-ledger rows

Saved in `outputs/kill_ledger_row.json`:

| head | baseline LL | treatment LL | paired SE | verdict |
|---|---|---|---|---|
| MOD-TPS-v1 (TPS) | 2.3816 (share climatology) | 2.5280 | 0.0174 | KILL |
| MOD-TPS-v1 (1B) | 2.2963 (usage climatology) | 2.2976 | 0.0013 | KILL |

## The model

**TPS.** MOD-03e's banked sims are per-player marginal CDF grids
only — no joint draws were banked — so the joint simulations were
regenerated with MOD-03e's own machinery, imported not reinvented:
priors v2 rates + T3 absence reallocation + M3 teamfit + hard
renormalization of expectations to the T1 team total; per game, one
shared T2 minutes-mixture draw set (one macro regime per draw, exact
team minute sums), per-draw team totals drawn around T1
(σ = 11.78) with player lambdas rescaled to them (the shared paths
that induce negative intra-team correlation), and points built from
2PM/3PM/FTM Poisson-lognormal components so PTS = 2·2PM + 3·3PM +
FTM by construction. Every active player in the game is drawn on the
same paths; p_TPS is the tie-split empirical frequency of leading
the game (a draw with m players tied at the max credits 1/m to
each — the spec's tie-splitting rule), with declared add-0.5
Dirichlet smoothing. N = 4,000 draws per game, per spec. Simplex
temperature fitted on the 2023-24 fold only (T = 0.982, i.e. the raw
simplex was already near-optimally tempered on the fit fold — the
holdout LL loss is a tail-shape failure, not a temperature failure).

**First Basket.** (a) Bradley-Terry jump-ball ratings fit on the
DUCK-01 opening-tip archive (ridge λ = 1.0; contests resolved below);
predicted jumper per team = the starter with the most fit-fold jump
appearances. (b) Per-possession FG-make probabilities per team
(fit-fold FGM/possessions, EB-shrunk, k = 200). (c) Within-team
first-FG scorer shares: EB posterior over fit-fold first-basket
counts (k = 25) with prior = ½ first-3-FGA share (PBP period-1,
first-3-possession usage proxy) + ½ overall FGA share (DUCK-02).
Possessions alternate from the tip winner until a FG falls:
P(T first FG) = a_T·[q_T + (1−q_T)(1−a_O)] / (1 − (1−a_T)(1−a_O)),
p_1B(i) = P(team first) · s_i. First basket = first **made field
goal** of period 1 (free throws are not a basket). Candidate set:
the 10 starters. Temperature chain mirrors TPS (fit on 2022-23 →
temperature on 2023-24 → refit → holdout).

## Data accounting

- Outcomes: DUCK-02 `player_game_repaired` only (regular season).
  Trunk: ENGINE-01 priors_v2_snapshots, t2_minutes_mixture,
  t1_game_priors; 25 quarantined games excluded everywhere.
- TPS folds: fit/temperature fold 2023-24 (1,230 games, params fit
  on 2022-23); holdout 2024-25 + 2025-26 (2,460 games; params fit on
  strictly earlier seasons per fold; assertions in code).
- Priced store check: `bp_stat` ∈ {pts, reb, ast, threes, pra} —
  zero top_point_scorer / first_basket rows. Ungradeable-on-price.
- First basket: ESPN PBP mirror (GCS `NBA/hoopr/pbp/`, hoopR
  seasons 2023–2026) mapped to NBA game ids by (date, home tricode,
  away tricode) against team_game — never a naive date join:
  4,919 of 4,931 games mapped with a first FG found (99.8%).
  Scorer resolved to a DUCK-02 person by unique surname within
  (game, team): 4,639 games (175 ambiguous-surname games dropped);
  the resolved scorer was a starter in 99.98% of them, which
  validates the mapping end to end. Graded holdout: 2,303 games
  (scorer a starter, exactly 10 starters present).
- Jump-ball archive: DUCK-01 `jump_ball_log` carries only one jumper
  id (the second jumper column is 0% populated); both jumpers were
  parsed from the raw description text ("Jump Ball X vs. Y: Tip to
  Z", 98.0% parse rate) and resolved by suffix-normalized surname
  within the game roster: 4,000 of 5,243 opening-tip contests fully
  resolved (76.3%); BT fit on 1,046 contests (2022-23) / 2,145
  (2022-23 + 2023-24).
- Memory: game-by-game simulation, projected parquet columns; peak
  RSS 399 MB across the whole lane (budget ~700 MB).

## Declared deviations and the mid-build fix

1. **Joint draws regenerated, not consumed from banked sims** —
   MOD-03e banked marginal CDFs only. Regeneration reuses its
   published architecture and fitted-parameter chain verbatim
   (imported `fit_params` / `apply_means` / `fit_m3` /
   `draw_minutes_game`), extended from line players to all active
   players per game.
2. **Tie rule**: the ruling's Market 16 text ends at "+ tie-splitting
   rule" without the formula; the standard 1/m split is applied and
   declared here.
3. **First-3-possession usage** is proxied by each team's first-3-FGA
   shooter shares in period 1 (possession segmentation is not in the
   PBP mirror's columns).
4. **Participation frame** is the realized frame (T2 rows ≡ DUCK-02
   rows), the same convention as MOD-03e / MOD-AST-v2 / MOD-REB-v2.
5. **Mid-build fix, disclosed, full re-grade**: the first first-basket
   run gave starters with no fit-fold team history an exact p = 0,
   which made the baseline's LL an artifact (10.89). Add-half
   smoothing over each team's 5 starters was added to both model and
   baseline shares and the temperature bound widened (5 → 10); the
   head was re-graded end to end. The numbers above are the re-grade.
   The TPS head was untouched by the fix.
6. **2025-26 is in the holdout** (trunk tables cover it; the task's
   ≥ 2024-10-01 rule admits it). Temperature still comes from the
   2023-24 fold only, so 2025-26 is graded with a two-season-old
   temperature — conservative, and it does not drive the verdict
   (the 2024-25-only read is the same sign).

## What would have to change

TPS: the failure is tail mass, not location — a principled fix is a
heavier-tailed count law or explicit eruption mixing in the points
components, re-proven on the marginal points market first (MOD-03e's
κ was 0.976 on marginals, so this is an order-statistic-specific
defect). First basket: the tip/usage chain adds nothing over usage
shares; a real edge would need first-possession play-type data this
archive does not carry. Neither is chased here: a KILL is the
recorded outcome, per the build contract.
