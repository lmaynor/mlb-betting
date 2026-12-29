# SGPLab Adoption Build — Build Report (Dec 29, 2026)

Luc's order (Dec 29, 2026): the SGPLab sweep's adoptions get a Neon spec first, then an agy build.
Spec of record: `~/workspace/beezy/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md`
(Neon High / High, Dec 29, 2026, 17:58–18:04 UTC). Source specs: `~/workspace/research_notes/sgplab-sweep/REPORT.md`.
Nothing in this build touches a live price, gate, serving path, or the S2 arm (frozen to fixes only until Jan 17, 2027).

## The five unmeasured inputs, measured first (zero assumed)

### (1) NFL-13: 2023+ rain-at-kickoff alt-graded game count in our banks

Measured Dec 29, 2026 with the BettingPros library reader (`bettingpros-library-v1/reader.py`, series
`nfl/games/total`, loaded 2023-09-01..2026-11-26, the full banked span):

- 27,552 rows; 983 REG/POST events carry a main total.
- Events with at least one under line priced at a band offset (main − 4.5/5.5/6.5/7.5): **13**, and every one is a
  line-move artifact (a book's moved main line landing on a band offset), not an alt ladder.
- Events with the full four-rung band priced: **0**.
- The library manifest carries **no NFL alt-totals series at all** (`nfl/games/total` is main-line only;
  no alternate-total series exists among the 131 NFL series).

So the BettingPros bank's alt-graded population is **zero games**, before any weather join. The BestBook tape is the
only other bank named in the spec; its stream banking begins with the Nov 30, 2026 cutover, so any NFL alt totals it
carries exist only for the Dec 2026 forward window (weeks 13–17, ~75 games before outdoor/weather filters); its exact
alt-ladder presence is counted in NFL-13 Phase 0. **Combined, the rain-at-kickoff alt-graded n is bounded in the single
digits to low teens at most. G2's n<100 UNDERPOWERED floor binds with certainty, and G4's n<60 LEAD floor binds too.**
This contradicts the ruling's expectation of ~35–55 banked rain games over 2023–2026: that estimate assumed our bank
holds alt prices from 2023 the way SGPLab's does. It does not. G1 (main totals, all banked eras) and the all-era G3
structural witness (closing main totals + outcomes only) are unaffected and fully runnable.

### (2) BestBook tape recovery status after the Dec 28–29 outage

Measured live Dec 29, 2026, ~18:06Z (`bestbook_witness_state.json`, feed health log, process table):

- Witness follower state: position key **LIVE**, on segment `bestbook_stream_seg8990.jsonl`, state timestamp current
  (2026-12-29T18:06:16Z), 4,296,847 records folded, 138,291 lines in state, 0 resyncs. The follower reached LIVE at
  ~17:54Z (the quota lane's catch-up close) and is tailing in real time.
- Recorder: running (restarted 16:46Z after the VM replacement), feed live, ~9,877 messages / ~5.2 GB in the current
  uptime window, segments rolling every ~3–4 minutes (seg8989 rolled 18:06:12Z).
- The permanent hole stands as the quota lane recorded it: **2026-12-29 10:23:03Z → 14:46:52Z (4 h 23 m 49.6 s) of
  market activity never recorded**, plus two ~1-minute VM-replacement holes (14:58:31Z, ~16:44:49Z). No segment
  numbers are missing; the wall-clock activity in the hole is unrecoverable.
- Disk: writes pass (touch test OK), 63 GB free. Zero uncompressed rotated rolls in either store at the quota lane's
  close.

### (3) MAK-02 / W-C1: post-PR-#478 unique shadow pair count and slate-date span

PR #478 merged Dec 13, 2026, 18:42Z (merge commit 0f997e7b; the shadow-only blend flag flip). Searched for pairs
priced in shadow with the OPS-134 blend strictly after that timestamp:

- The daemon's ledger (`~/.kalshi_exec/ledger.sqlite`) does not exist on this VM; the daemon ran on the GCP recorder
  instance in **record mode**. The Dec 20 window's configuration of record was `record_historical_v1` (blend OFF);
  `shadow_candidate_v1` (the blend-on candidate) is named **unmeasured** in MAK-02-REPAIRS-2026-12-19.md.
- No data file on disk or in GCS (`Kalshi/rfq_tape/production`, `production_derived`, `demo`) carries the blend's
  emission stamp (`sgp_market_blend`); the registry's own OPS-134 note records the shadow run as a separate dispatch
  that was never dispatched (the lane pivoted to OPS-223 participation, a different pricer).
- The only verified blend-on pricing after activation is the Dec 13 activation dry check: **1 pair** (the OPS-128
  anytime-TD pair), a pre-merge verification, not a shadow emission.

**Measured count: 0 unique shadow pairs emitted post-PR-#478; slate-date span: none.** Under the ruling's low-flow
rule, W-C1 cannot pass; the Jan 19, 2027 review (21 days after this run) is the dated off-ramp, and at n<40 the
ruling's disposition is UNVERIFIED_LOW_FLOW. The W-C1 build below re-derives this count programmatically from the
primary sources so the number is reproducible, and leaves the audit re-runnable at the review.

### (4) OPS-229 / W-C2: engine implied joint rates and internal tape sample counts, 8 families

Measured from `contest/sgp.py` + `contest/rules.py` (mlb-betting-main, the OPS-229 engine as deployed by PR #511):

- **The OPS-229 contest engine carries no implied joint rates for any of the eight families.** Its correlation
  machinery is game-line only: a latent-Gaussian rho for spread×total and moneyline×total (OPS-157 curve, clamped
  [0, 0.30] for NCAAF; defaults `sgp_rho_bp` ncaaf (1700, 500), ncaab (200, 0)). It prices no NBA or NFL player-prop
  pairs at all. The sweep's W-C2 premise ("take the contest engine's correlation assumptions for the five NBA and
  three NFL QB pair families") does not match the engine as built; this is recorded as a premise gap, not silently
  redefined.
- The only internal implied-rate table for such families is OPS-128's `ev/data/sgp_market_implied_v1.csv` (94 rows;
  it belongs to MAK-02/OPS-134, not OPS-229). Against the eight families (internal tape-graded pair counts = `n_ours`
  from the OPS-128 mining of the Nov 25–Dec 2, 2026 RFQ tape):
  - NBA PTS+REB (same player): `points x rebounds` — n_ours **378**, rho_ours 0.1823, market reads 8.
  - NBA REB+AST (same player): `assists x rebounds` — n_ours **577**, rho_ours 0.2240, market reads 22.
  - NBA 3PM+PRA (same player): **absent** (only `pra x threes` diff-player, n_ours 7).
  - NBA AST + team spread cover: **absent** as specified (only `assists x spread` diff-player, n_ours 2).
  - NBA (R+A) + game total over: **absent** (no composite R+A leg exists in the table).
  - NFL QB ATT+CMP: **absent** (no completions leg family exists in the table).
  - NFL QB PASS YD+ATT (same QB): **absent** as specified (only `pass_attempts x pass_yds` diff-player, n_ours 2).
  - NFL QB PASS YD+CMP: **absent** (no completions leg).
- SGPLab's witness rates (from the sweep, last-50 main-line league averages): NBA 27% / 25% / 32% / 24% / 24%;
  NFL QB 39% / 35% / 39% (in the family order above).

So W-C2 as literally specified has an engine side for **zero** of eight families. The build below executes the half
of W-C2 that is well-defined on our own record — grading our tape joint rates for all eight families from the
BettingPros panels + outcomes, labeling families with <30 internal pairs UNDERPOWERED_WITNESS, and comparing against
the SGPLab witness and, where it exists, the OPS-128 internal implied read — and files the premise gap in the audit
queue alongside the D5 findings instead of inventing engine rates.

### (5) Feature-store definitions: NFL snap-share and volatility (B-V1 / B-V2)

Measured from `nfl/features/props_features.py` and `nfl/models/props.py` (mlb-betting-main):

- **Snap share:** BASES carries per-game `snaps` and `snap_pct` (nflverse snap_counts `offense_pct`). All trailing
  features come from `add_trailing`: `l3`/`l5` = simple mean of the player's previous 3/5 appearances' per-game
  percentages; `szn` = same-season mean; `ewm` = exponentially weighted mean (halflife in games) of per-game
  percentages. Usage shares (`tgt_share`, `ay_share`, `wopr`) are per-game shares trailed identically.
  **Totals-over-window (sum of player snaps ÷ sum of team snaps over the window) is computed nowhere.**
  `nfl/features/context_gaps.py:ol_starters_before` also uses a mean of per-game snap shares. → B-V1's audit step
  answers NO: the current store averages weekly percentages; the amended test proceeds.
- **Volatility:** **no per-player volatility feature exists anywhere in the store** (no lean removal, no
  line-level volume normalization, no per-player residual-swing column in `nfl/` or `nba/`). The only dispersion
  machinery is model-level: `nfl/models/props.py` fits one NegBin/hgamma dispersion parameter per stat family on
  walk-forward OOF residuals — global, not per-player. → B-V2's "paired superiority over the current volatility
  feature" clause has no current feature to pair against; the build runs the SGPLab formulation against the
  ruling's absolute bars (split-half Spearman and Pearson >0.20, Holm-adjusted bootstrap 95% LB >0.10, ≥40
  qualifying players per family) and records the superiority clause as NOT APPLICABLE rather than inventing a
  baseline. Season-2 replication remains mandatory before any feature-store entry.

## Build results

### W-C1 (OPS-134 closure audit) — RUN, verdict UNVERIFIED_LOW_FLOW

Tool: beezy-ops/sgplab-adoption/w_c1_audit.py (+ common_stats.py), 14 offline tests passing
(parent-verified). One parent patch after review: a chunked byte-level pre-filter for the literal
serialized key "sgp_market_blend" before JSON parsing (a blend emission must contain that key, so the
filter cannot suppress a true emission); without it the full-tree parse of tens of GB of unrelated bank
files did not finish in reasonable time. Tests re-run green after the patch.

Real run, Dec 29, 2026 (run_date 2026-12-29): 12,831 local files scanned under ~/workspace/beezy
(post-Dec-13 mtimes), both repo data dirs, all three ledger candidates (absent, as measured), and the
GCS production_derived partitions for dt >= 2026-12-14 (2 files, non-countable by construction).
Result: 0 raw emissions, 0 unique pairs, 0 graded pairs, slate span none. Track per the ruling:
UNVERIFIED_LOW_FLOW, bars not evaluated, closure claim NONE, review date Jan 19, 2027. OPS-134 does not
close as verified-fixed; MOD-02 combo weight stays zero. Result file:
~/workspace/beezy/sgplab-adoption-build/results/w_c1_result.json.

### W-C2 (OPS-229 witness check) — RUN, premise-corrected; tiers NOT_EVALUABLE, witness agrees

Tool: beezy-ops/sgplab-adoption/w_c2_witness.py, 22 offline tests passing (parent-verified; 36 total
with W-C1). One parent patch after a live-run crash: nflverse player_stats also carries a game_id column,
so the schedules merge suffixed both copies and merged["game_id"] raised KeyError; the patch drops the
player-stats copy before the merge (schedules game_id kept). Tests re-run green after the patch.

As measured in input (4), the OPS-229 contest engine has no joint rates for any of the eight families, so
Tier 1, Tier 2, and the circuit-breaker are mechanically NOT_EVALUABLE_NO_ENGINE_RATE for all eight (the
circuit-breaker line is recorded verbatim: "NOT_EVALUABLE (no engine joint rates exist to violate a
Frechet bound)"). The internally graded witness rates were computed anyway (pooled graded player-games,
BettingPros main lines; pooling differs from SGPLab's per-player last-50 and is labeled as such):

| Family | Internal n | Internal rate | SGPLab | Div |
|---|---|---|---|---|
| NBA PTS over + REB over | 19,492 | 27.52% | 27% | +0.52pp (JOIN_RISK: 11.1% join misses) |
| NBA REB over + AST over | 18,438 | 24.64% | 25% | -0.36pp |
| NBA 3PM over + PRA over | 16,624 | 32.56% | 32% | +0.56pp |
| NBA AST under + team covers | 18,453 | 25.27% | 24% | +1.27pp |
| NBA (R+A) over + game total over | 17,478 | 22.63% | 24% | -1.37pp |
| NFL QB ATT over + CMP over | 537 | 38.36% | 39% | -0.64pp |
| NFL QB PASSYD over + ATT over | 538 | 33.27% | 35% | -1.73pp |
| NFL QB PASSYD over + CMP over | 540 | 36.85% | 39% | -2.15pp |

No family carries a WITNESS_DIVERGENCE flag; the two independent banks agree within 2.2pp on all eight
families. OPS-128 (MAK-02) table entries are reported alongside for the two NBA families that exist
there (points x rebounds n_ours=378; assists x rebounds n_ours=577) and marked ABSENT for the other six.
The audit-queue note is filed for the contest audit queue alongside the open fleet D5 findings. Result
files: results/w_c2_result.json and results/w_c2_audit_queue_note.md. No OPS-229 status change: there is
nothing to flag until prop-level engine joint rates exist.

### NFL-13 (rain alt-ladder shape study) — G1 FAILED at the preregistered bar; lane closed per the ruling

Tool: beezy-ops/sgplab-adoption/nfl13_study.py (+ data/stadiums.csv, 34 stadiums; coordinates
parent-spot-checked: Lambeau, Soldier Field, Lumen Field, Hard Rock, Gillette all correct; six nflverse
neutral-site misattributions overridden and documented). 25 offline tests passing (parent-verified; 61
total across the set). Full study run by the parent with ADC, Dec 29, 2026.

Phase 0 (all three checks ran before any gate):
- P0-a: the study code re-derived the BettingPros census: 2023+ window, 1,022 events with a main total,
  0 non-main rows, 16 multi-line events (all line-move artifacts), 0 full 4-rung bands. Confirms measured
  input (1): our BP bank has no NFL alt totals.
- P0-b: bounded December 2026 BestBook scan (27 rolls + 12 stream segments, 23.6M lines, 667k NFL total
  quote rows): 68 NFL events, all 68 with a multi-line book, 31 with all four band rungs present, 28 with
  an under-priced rung, 26 two-sided. The forward tape genuinely carries the alt ladder (the BP bank does
  not); the Dec 2026 window is the only coverage, so a G2 population could only ever have been a handful
  of rain games.
- P0-c: Open-Meteo archive API verified (2021 and 2026 samples); Previous Runs precipitation_previous_day1
  exists and differs from the archive (up to 0.126 in max hourly difference in samples); earliest non-null
  coverage probed at Feb 1, 2024 (zero non-null hours through Jan 15, 2024), consistent with the ruling's
  Jan 2024 archive start. G4's 2024+ scoping was feasible.

G1 (all-era, outdoor/open stadiums, BP closing main totals, 2021-09-01 to 2026-11-26): 1,076 games with
closing total and weather, 1,067 decided (9 pushes excluded). Rain-at-kickoff (>= 0.04 in in the 2 hours
ending at kickoff): n = 77 decided, 47 under, under rate 61.0%. Dry: n = 990, under rate 52.1%.
Two-sided pooled z-test p = 0.131 (bar: <= 0.05, FAIL). Rain Wilson 95% CI lower bound 0.4987 (bar:
> 0.50, FAIL; the bootstrap lower bound was 0.5065, but the Wilson bound is the study's primary and the
p-value fails independently). Direction matched SGPLab's claim; significance did not. Per the ruling,
G1 failure stops the lane: G2, G3, and G4 are NOT_RUN_G1_FAIL, the verdict is LANE_CLOSED_G1_FAIL, and
NFL-07 remains unbound. The 0.04 in threshold was not relaxed and no other weather was folded in. Result
file: results/nfl13/nfl13_result.json (weather responses cached alongside it).

### B-V1 (snap-share totals-over-window) — shift is real, accuracy gain is not; NOT_ADOPTED

Tool: beezy-ops/sgplab-adoption/b_v1_snapshare.py, 6 offline tests passing (parent-verified). Agy first
re-verified the audit in code: add_trailing's l3/l5/szn/ewm and _post_window_mean are unweighted means of
per-game percentages; no totals-over-window exists anywhere in nfl/. Parent run on the 2025 season with
2024 carry-in (matching the store's cross-season window convention), skill positions as the store serves:
- Step 1 (shift distribution): 6,264 active player-weeks, 582 players. 969 weeks (15.47%) shift by more
  than 1pp under totals-over-window (adoption bar: >= 5%, met); |delta| p90 = 1.26pp, p99 = 3.64pp.
- Step 2 (next-game snap-share prediction): MAE current 13.297pp vs candidate 13.307pp, difference
  +0.010pp with player-clustered 95% CI [-0.022, +0.041] — no improvement, CI includes 0. On the affected
  subset (>1pp shifts) the candidate is slightly worse (MAE +0.019pp, RMSE +0.099pp). The partial-game
  tie branch was not verified (leverage improved, 2.63pp to 2.10pp, but the composite check failed).
- Downstream prop log-loss: NOT_RUN (no light dev harness exists; the repo's routes all require a full
  retrain, recorded in the result file).
Verdict: NOT_ADOPTED. The formulation changes the numbers on one player-week in seven and buys no
out-of-sample accuracy; the store keeps the average-of-percentages. Result file:
results/b_v1/b_v1_result.json.

### B-V3 (minutes_overlap for MOD-04 cluster (g)) — real but too small; FAIL, not promoted

Tool: beezy-ops/sgplab-adoption/b_v3_minutes_overlap.py, 8 offline tests passing (parent-verified).
Shared minutes computed exactly from the possessions bank's on-court lineups and possession durations;
marginals are walk-forward empirical CDFs (disclosed in the output as the offline test's source, not
cluster (g)'s production provider). Parent run, 2025-26 regular season:
- Sample lock: 357,304 graded pair rows over 1,085 games (bar: >= 5,000 rows, >= 300 games, met many
  times over). Exclusions counted by reason (129,313 teammate pair-games with both players active;
  26,385 pair-games under the 5-prior-shared-games threshold; 13,602 under the 10-prior-player-games
  marginal threshold).
- Causality: the truncation-exactness check passed exactly (20 of 20 sampled (pair, game) rows bit-equal
  under truncated recomputation, max diff 0.0).
- Gate 1 (paired joint log-loss gain): +0.00066 per row, game-clustered 95% CI [0.00048, 0.00086]. The
  CI is strictly above 0, but the point gain is below the ruling's +0.0010 per row bar. FAIL on size.
- Gate 2 (joint PIT ECE reduction): baseline 0.006202 vs candidate 0.006208; no reduction (difference
  -0.0000058, CI includes 0). FAIL.
- Gate 3 (worst-family PIT KS non-regression within 0.005): PASS.
Verdict: FAIL. minutes_overlap improves joint log-loss by a real but sub-bar amount and does not improve
calibration; it is not promoted, including not into offline cluster (g) research. MOD-04 unchanged.
Result file: results/b_v3/b_v3_result.json.

### B-V2 (volatility persistence) — no family persists; nothing enters the store

Tool: beezy-ops/sgplab-adoption/b_v2_volatility.py, 9 offline tests passing (parent-verified; 84 total
across the set). The preregistered M = 8 NFL family list was locked in the module before the run; the
paired-superiority clause is recorded NOT_APPLICABLE (no current feature, per measured input (5)).
Season 1 = 2024, split-half weeks 1-9 vs 10-18, SGPLab formulation (own lean removed per half, swings
normalized by line-level decile):

| Family | Qualifying players | Spearman | Pearson | Tag |
|---|---|---|---|---|
| pass_yds | 19 | n/a | n/a | UNGRADED_UNDER_40 |
| rush_yds | 56 | -0.056 | -0.105 | FAIL |
| rec_yds | 123 | +0.032 | +0.056 | FAIL |
| receptions | 117 | +0.049 | +0.026 | FAIL |
| pass_attempts | 19 | n/a | n/a | UNGRADED_UNDER_40 |
| completions | 19 | n/a | n/a | UNGRADED_UNDER_40 |
| rush_attempts | 46 | -0.005 | -0.023 | FAIL |
| targets | 0 | n/a | n/a | UNGRADED_NO_BP_SERIES |

Every graded family's split-half correlation is within noise of zero (all Holm-adjusted p = 1.0), matching
SGPLab's own published verdict that this volatility does not persist. The three QB families could not be
graded at all: only 19 quarterbacks had a posted line in at least 6 games in both halves of 2024, under
the ruling's 40-player minimum. The targets family has no BettingPros library series (verified against
the manifest), so no lines exist to grade against; it stays in the locked M = 8 with that label rather
than being silently dropped. No family passed Season 1, so no Season-2 replication ran and nothing is
tagged CANDIDATE_PERSISTENT. The standing rule is codified in the lane README: no new team-level
big-cover/big-miss volatility feature outside NBA totals unless it independently clears this same
two-season bar. Result file: results/b_v2/b_v2_result.json.

## Set summary

All six items ran against the ruling's amended bars. Wave 1: W-C1 closed as UNVERIFIED_LOW_FLOW (n = 0,
review Jan 19, 2027); W-C2's tiers are not evaluable because the OPS-229 engine has no rates for the
eight families, and the internal witness agrees with SGPLab within 2.2pp on all eight. Wave 2: NFL-13
closed at G1 (p = 0.131, Wilson lower bound 0.4987, on 77 rain games). Wave 3: B-V1 NOT_ADOPTED (shift
15.5% of player-weeks, no accuracy gain), B-V3 FAIL (log-loss gain real at +0.00066 but under the
+0.0010 bar, no ECE gain), B-V2 no persistent family. Nothing in the set touches a live price, gate,
serving path, or the S2 arm; no pricing change, shadow deployment, or feature-store entry follows from
any result. Two expectations in the source material did not survive measurement: the ruling's roughly
35-55 banked rain-game figure for G2 assumed alt prices our BettingPros bank does not carry (the
all-era G1 rain n was 77, and the alt-graded n was 0), and the W-C2 premise assumed OPS-229 engine
rates that do not exist.
