# NFL fundamental engine — state of the artifact (Nov 29, 2026)

Ground-truth prep for the bottom-up restart, ordered by Luc Nov 29. Read-only
throughout: nothing was changed, served, or re-enabled. All file references are
to the `lmaynor/mlb-betting` repo unless a beezy memo is named.

**One distinction the audit blurred, stated up front:** there are TWO stacks
sharing the nflverse bank. (A) The ML props stack: `nfl/features/props_features.py`
(features) feeding `nfl/models/props.py` (per-stat XGBoost), benchmarked by
`scripts/nfl_model_vs_market.py`, run as shadow evaluation. (B) The generative
hierarchical stack: `nfl/models/hierarchical_props.py` +
`nfl/models/hierarchical_live.py`, benchmarked by `nfl/props/engine_eval.py`,
admitted per-stat by `nfl/props/hierarchical_allowlist.json`, and gated OFF in
live serving by `live_served_rows`. They have different benchmarks and
different off-switches.

## 1. Canonical home

- `nfl/features/props_features.py` exists in ~180 worktrees under
  `~/workspace`. **Every copy is byte-identical**: 55,596 bytes, 914 lines,
  md5 `fa3ec60106bd2c05fe9a7a2fad2087aa`. (An early read during this session
  caught transient differing sizes/hashes while a snapshot sync was
  mid-flight; the settled state is uniform, verified by full-workspace find +
  cmp.) The repo_scout copy under
  `goals/big-ballers-fantasy-basketball-season/hidden_files/repo_scout/` is
  the same content, not an older variant.
- The file is identical to the git HEAD blob. The last (and shaping) commit
  is `983d61b`, 2026-11-01, "feat(nfl): hierarchical generative prop engine
  (shipped OFF, per-stat allowlist) (#148)". `git status` is clean for the
  file in every worktree checked. There is no divergent copy anywhere.
- There is no `~/workspace/mlb-betting` directory; the worktrees are the
  checkouts.
- **Restart base:** the freshest worktree carrying both the engine and the
  serving gate is `~/workspace/mlb-betting-combined` (HEAD `a02a536`,
  2026-11-28; branch `feat/mak-02-quoter-wedge-guard`). `~/workspace/mlb-betting-main`'s
  tree (branch `feat/alt-ladder-sink`, Nov 12) also contains the gate.
  **Warning:** `~/workspace/mlb-betting-fix` is a stale main checkout (HEAD
  `3429be5`, 2026-11-10) that predates the Nov 11 gate commit — its
  `ev/daily_projections.py` has no gate at all. Do not build the restart on
  it. Branch the restart off current main (the combined worktree's lineage
  contains it).

## 2. The original benchmark, exactly

There is no single benchmark. There are three artifacts, plus a fourth-hand
number that the audit repeated.

### 2a. The quoted range "LL gain −0.0066 to −0.0447"

This range appears verbatim only in the gate comment in
`ev/daily_projections.py` (commit `aa1d0e8`, 2026-11-11), attributed there to
Argon's 2026-11-10 D3 direction ("the hierarchical NFL stats FAILED the
vs-market benchmark"). **No single surviving artifact reproduces that exact
range as one study's per-stat output.** Its endpoints coincide with numbers
in unrelated artifacts: −0.0066 is the teammate-absence ablation delta
(2021-23, adoption doc below) and also the game-line gated eval's least-bad
cell (spread SD, −0.0066); −0.0447 is pass_tds' 2023 per-season log-score
difference (simulator minus serving) in
`docs/analysis/nfl_drive_simulator_2026-11-05.md`. Treat the range as a
summary slogan, not a measurement. The real benchmarks follow.

### 2b. The adoption benchmark (decided what the hierarchical engine may serve)

`nfl/props/engine_eval.py`, documented in
`docs/solutions/conventions/nfl-hierarchical-engine-adoption.md` (2026-11-01).

- **Target:** the realized stat outcome (full predictive distribution per
  player-game), replayed walk-forward using only earlier weeks.
- **Comparator 1 — hierarchical vs the legacy serving engine** (not vs the
  market): paired log score (1-unit probability mass, identical binning),
  Brier of P(over the proxy line), CRPS, MAE, tail calibration at +200/+400.
  Priors tuned on 2021-23 only; held out 2024-25; confirm on 2026 weeks 1-8.
  ADOPT bar: pooled log-score z >= 2.81 (Bonferroni over 10 stats), Brier
  agreeing, better log score in >= 4 of 5 seasons.
- **Result:** allowlist = **pass_tds, rec_yds, rush_yds** (evidence recorded
  in `nfl/props/hierarchical_allowlist.json`: rec_yds d_logscore +0.1766,
  se 0.0129, n=3,329, confirm +0.1709 at n=658; rush_yds +0.0656, n=1,303;
  pass_tds +0.0237, n=1,075). Rejected: receptions, pass_attempts /
  completions / yards (worse), rush_attempts (real-line Brier z +0.1),
  interceptions, anytime_td (parity).
- **Comparator 2 — the real-line check:** Brier of P(over) at the book's own
  line, BettingPros consensus 2024-25, **6,817 scored props after screening**
  (53% of consensus rows dropped as post-start quotes, 3,865 for unresolved
  names — a selected sample, per the doc). Hierarchical beat the legacy
  engine (Brier z: rec_yds +2.3, rush_yds +3.0, pass_tds +2.7), but **the
  market beat both engines on every stat** (rec_yds Brier: market 0.2498,
  hierarchical 0.2694, shipped 0.2759). The engine's blend coefficient on top
  of the market was significant only for rush_yds (c = +0.25, t 2.9; the doc
  calls it "calibration, not edge"). The 2026 real-line sample was empty
  (5 rows: 2026 BettingPros quotes are stamped after kickoff), so 2026 was
  confirmed on the proxy line only.
- Served configuration = the tested one: no context layers
  (`NFL_HIER_LAYERS`, default `none`), no weather (`NFL_HIER_WEATHER`,
  default off). Ablations on 2021-23: teammate-absence layer HURTS
  receptions / rec_yds (−0.0066, z −3.5); YAC/stuff factors hurt pass_yds
  (−0.005, z −2.9); coverage shell ~0; OL/pressure ~0. A realised-wind
  lookahead in the replay was found and removed, and all numbers re-run
  without it.

### 2c. The ML-stack benchmark

`scripts/nfl_model_vs_market.py` (shadow evaluation; its docstring is the
spec).

- **Target:** the realized over/under outcome at the market's own point,
  graded off nflverse `player_stats` by `nfl.props.grade`; decided props
  only (push/void/ungradable dropped).
- **Comparator:** the de-vigged book consensus P(over) **at close**
  (`close_p_over` from `scripts/nfl_banked_lines.py` →
  `props_open_close.parquet`), restricted to closes that are fresh and still
  on the board, reported by number of books. The script's own caveat: the
  "close" is the last snapshot 20-35 min pre-kick, not the true close, and
  most props are priced by a single book.
- **Method:** `nfl.models.props` models (trained on `props_features`)
  trained ONLY on seasons < the lines' season; model and market both scored
  against the outcome; paired Brier / log-loss differences with standard
  errors are the headline.
- Its docstring, verbatim in substance: "CLV is this repo's go/no-go and
  needs open->close moves on a much larger bank than exists today; this
  script does NOT establish edge."

### 2d. For completeness: the game-line gated eval (a different engine)

`docs/analysis/nfl_confidence_gated_eval_2026-11-05.md` grades
`nfl.game.market_eval` (Kalman ratings + PBP features) on NFL game lines:
held-out log-loss gain **versus the nflverse closing line**, scored on
outcomes ("Positive LL gain = engine better than the close"). 0 of 14 gate
cells positive; least bad spread SD −0.007 [−0.052, +0.039]. Not the prop
engine, but it is one of the places a "−0.0066" genuinely appears.

### 2e. Luc's question, answered from the artifacts

Every benchmark above scores the engine's probabilities **against realized
outcomes**, with the market (at consensus or closing prices) as a competing
forecaster. That is a beats-the-close-as-a-forecaster test. None of them
grades the engine's early probability against the eventual closing
probability, benchmarked against the opening line's own forecast of the
close. **The predict-the-close test was never run for this engine.** The raw
material partially exists — `props_open_close.parquet` carries both
`open_p_over` and `close_p_over` — and the vs-market script itself flags the
open→close bank as too small for a CLV verdict. (Build 1's odds-anchored
family does predict the close, but that is a different model family whose
anchor is the open itself; it is not evidence about this engine.)

## 3. The serving gate

`ev/daily_projections.py` in the combined / recorder-fix / main trees
(commit `aa1d0e8`, 2026-11-11, "Argon D3/D4: … gate hierarchical NFL from
live serving"; absent from the stale `mlb-betting-fix` checkout):

- Comment block at lines ~273-285 (Argon D3, 2026-11-10), then
  `NFL_HIER_AUDIT_STATS` (rush_yds, rush_attempts, rec_yds, pass_tds,
  receptions, pass_yds — recorded for audit, not used as the gate),
  `is_hierarchical_nfl_row(r)` (~line 289: sport == nfl and "hierarchical"
  in the row's engine id), and `live_served_rows(rows)` (~line 294: rows
  minus hierarchical NFL rows).
- Applied at two call sites: board assembly (line 2672) and the serving
  read path (line 2920). It is an ENGINE gate, not a stat list: no NFL row
  priced by the hierarchical engine is published, whatever its stat and
  whatever `NFL_HIER_STATS` says. The engine may still RUN — its rows are
  dropped at assembly and at read. Legacy-engine NFL rows are untouched.
  The board-fed PROPS paper ledger (`ev.model_picks`) reads the same
  published board, so hierarchical rows stop entering it too; the Kalshi /
  Novig shadow executors do not read this board and are unaffected.
- Upstream of the gate, hierarchical rows are produced only when
  `NFL_ENGINE=hierarchical` (default `ewm`/off) AND the stat is in
  `nfl/props/hierarchical_allowlist.json` (pass_tds / rec_yds / rush_yds).
- **To re-enable in shadow (documented, not done):** the published board
  must stay gated; the dropped rows would have to be captured instead of
  discarded — i.e., a shadow surface reading rows before/inside the two
  `live_served_rows` call sites, or the untouched offline replay path
  (`nfl/props/engine_eval`, §2b). The models and the replay path were
  deliberately left intact by the gate commit. Full re-enablement is a code
  change to `live_served_rows` plus re-meeting the D3 evidence bar; no env
  var alone does it.

## 4. Health

Environment for all runs: `~/workspace/mlb-betting-combined`,
`PYTHONPATH=.`, `~/.build1-venv/bin/python`, Nov 29, 2026.

- **Tests pass.** Batch 1 (58 passed): `tests/test_nfl_features.py`,
  `tests/test_nfl_pbp_ctx.py`, `tests/test_argon_d3_d4_gates.py`,
  `tests/test_daily_projections_engine_labels.py`. Batch 2 (223 passed):
  `tests/test_nfl_models.py`, `tests/test_nfl_model_vs_market.py`,
  `tests/test_nfl_engine_eval.py`, `tests/test_nfl_props_hierarchical.py`,
  `tests/test_mod04e_d3_gate.py`. Total **281 passed, 0 failed**.
- **Smoke run passes end-to-end on the live bank.**
  `build_player_week_features(seasons=[2026], include_upcoming=True)` ran
  against the GCS mirror and produced **4,592 rows × 267 columns**, weeks
  10-13 (week 13 = today's upcoming games), with a default feature list of
  **190 features** (`feature_columns`).
- **Data freshness** (bucket `concrete-crow-445205-m4-mlb-data`,
  `NFL/nflverse/`; per-season files mirrored through 2026 for all three):
  - `pbp/pbp_2026.parquet`: 29,333 plays; max `game_date` **2026-11-27**,
    max week **12**; file updated 2026-11-29 13:31 UTC.
  - `snap_counts/snap_counts_2026.parquet`: max week **12**; updated
    2026-11-28 13:30 UTC.
  - `ftn_charting/ftn_charting_2026.parquet`: max week **12**; updated
    2026-11-29 13:31 UTC.
  The bank is current through Week 12 (games through Thu Nov 27); Week 13
  games are today.

## 5. Feature inventory cross-check (against the audit's gap list)

Verified in `nfl/features/props_features.py` and in the smoke run's default
190-feature list. This corrects the audit on three items — its gap list
describes Build 1, and several of those gaps do not exist in this engine:

- **Snap share — USED (audit gap does not apply here).** `snap_counts`
  `offense_pct` → per-game `snap_pct` (lines 342-362); trailing
  `snap_pct_l3/l5/szn/ewm` and `snaps_*` are in the DEFAULT feature list
  (smoke-run verified). Only the raw current-game value is excluded, as it
  must be (exclusion list, line 562). Build 1's DNP-only use is a Build 1
  fact, not an engine fact.
- **Weather / roof / wind from schedules — USED.** `roof` → `indoor`,
  `temp` → `temp_f`, `wind` → `wind_mph` (lines 249-253, 266); all three
  are default features (smoke-run verified). Caveat, factual: for played
  (training) games these are the schedules' realised game-day values; the
  hierarchical path found and removed exactly this lookahead class for
  itself (adoption doc §2b), but this builder still carries them.
- **Starting QB from schedules — USED.** Schedules `{home,away}_qb_id` →
  team `qb_id`; `qb_id_f` (last game's starter carried forward for upcoming
  games), `qb_known`, `qb_changed` (lines 266, 277-280); QB quality
  trailing features `qb_att_ewm`, `qb_ypa_ewm`, `qb_epa_ewm`, `qb_sacks_ewm`
  merged onto skill-player rows (lines 511-514). All default features.
- **Pace — NOT in the default list.** Opponent pace/tendency exists only in
  the opt-in PBP-context block (`PC_` features; `include_pbp_ctx=True`;
  lines 116-118, 492, 601-603), which `feature_columns` excludes by
  default; the smoke run's 190 default features contain no pace column.
  Tempo enters defaults only indirectly through trailing per-game volume.
- **Game script — NOT USED.** No game-script or score-differential feature
  exists (grep: 0). The pre-game market context from the schedules'
  closing lines — `team_spread`, `total_line`, `implied_team_total`,
  `implied_opp_total` (lines 263, 272-273, 484) — is carried as team
  columns. Note for the design review: this builder DOES consume closing
  spread/total as inputs (documented in its own docstring, line 23); it is
  a fundamental engine with market-context inputs, not a market-free one.
- **FTN charting — NOT USED.** Zero references in `props_features.py`.
  `ftn_charting` is mirrored in GCS (through 2026, §4) but no code in this
  stack reads it. `participation` is likewise banked and read only via
  `engine_eval --hier-context` on the hierarchical path, not here.
- Present as the audit said: trailing EPA (`pass_epa_*`, `qb_epa_ewm`),
  target share, air-yards share (`rec_air_*`), WOPR (`wopr_*`), red-zone
  usage (`rz_car` / `rz_tgt` / `gl_car` from `aggregate_pbp_redzone`,
  line 223 — the literal string "red_zone" does not appear; the columns
  are `rz_*`), defense-vs-position (`_attach_dvp`, line 303), and the
  teammate-absence redistribution group — which is built but marked
  EXPERIMENTAL and excluded from the default feature list (lines 135-142),
  matching the hierarchical ablation that found it hurts (§2b).
