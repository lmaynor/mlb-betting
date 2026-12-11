# Shard Diagnosis — RUL-20261202-E Live Cases

**Taxonomy: SHARD_TAXONOMY v1.0 · Run type: HISTORICAL_DIAGNOSIS_ONLY (both reads)**
Read-only on already-banked predictions from `~/workspace/beezy/gl-wave3/outputs/`. No refitting, no per-shard fitting, nothing served. Date: 2026-12-02. Script: `run_shard_diagnosis.py` (this folder). Tables: `read1_nhl_engine_shards.json`, `read2_cbb_nodelta_shards.json`.

## What was found, in plain words

**Read 1 — NHL goals-engine rates (the baseline that tied the closing market pooled): no axis cleared the bar, so under RUL-20261202-E, NHL game lines are killed for Month 1.** The one axis that showed any real structure was goalie status, and it pointed the opposite way from the pre-registered suspicion. The suspicion was that the engine loses when backups play and wins when starters are confirmed. The bank says the reverse: in games where both teams started their primary goalie, the engine clearly *lost* to the close (paired LL gain −0.0113, bias +3.7pp toward home teams, calibration slope 0.69 vs the market's 1.12 on the same rows). In games where at least one backup started, the engine gained a little (+0.0040), but far too weakly to certify (z = 1.14 against a bar of 2.50). Season phase showed nothing (heterogeneity p = 0.71). Disagreement bands showed nothing (p = 0.82): moderate disagreements with the close did not beat it, and the >10c divergence bucket was too thin to judge (91 games) and inconclusive anyway (z = 0.45). Time-to-tip could not be graded at all on this bank (see below).

**Read 2 — CBB ratings core without the availability delta: the calibration miss is concentrated, but not where the pre-registered suspects pointed.** Blowout games and tail prices are the *best*-calibrated parts of the model. The miss lives in (1) mid-conference-season games, which carry about half the total calibration error and a +3.8pp home bias; (2) close games (spread ≤ 4.5), where calibration error is worst and the model's probabilities are too extreme (slope 0.76); and (3) core-band prices, which carry about 46% of the error mass. Early-season games contribute moderately through overconfidence (slope 0.85) but are essentially unbiased (−0.6pp). Diagnosis only; no eligibility change follows from a historical read.

## Read 1 verdict (exact)

Pass bar (ruling): at least one axis with p_axis_het_holm ≤ 0.05 AND a bucket with n_games ≥ 200 AND paired_ll_gain ≥ +0.0030 AND z_cluster ≥ +2.50 AND slope ≥ 0.85 × slope_consensus AND positive blend uplift at some w ∈ [0.10, 0.25].

| Axis | p_axis_het | p_axis_het_holm | Best bucket | Clears? |
|---|---|---|---|---|
| A1 goalie status | 0.0168 | **0.0505** | BACKUP_STARTING (gain +0.0040, z = 1.14) | **No** — Holm misses 0.05 by 0.0005, and no bucket reaches z ≥ 2.50 |
| D3 season phase | 0.7052 | 1.0 | LATE_POST (gain +0.0033, z = 0.57) | No |
| C1 disagreement | 0.8250 | 1.0 | DEAD_ZONE (gain +0.0001, z = 0.07) | No |
| E3 time-to-tip | — | — | — | **NOT GRADEABLE ON THIS BANK** |

**Verdict: no axis cleared. Per RUL-20261202-E Case 1, NHL game lines are killed completely for Month 1.** (The Dixon-Coles full spec was not graded by shards at all: permanently killed and barred from shard diagnosis under the ruling's dead-feature non-resurrection rule.)

Descriptive note, below every action tier: the CONFIRMED_STARTER bucket's negative pattern (z = −2.12, bias +3.69pp ± 2.4pp) does not clear the ruling's defensive tier either (q_bh = 0.275 > 0.10), so it is recorded as an observation, not a restriction hypothesis. If NHL game lines are ever revisited after Month 1, "engine over-rates home teams when both primaries start" is the first thing to re-test on forward data.

### Read 1 pooled check (reproduces the build exactly)

n = 1,394 games. Engine LL 0.6812, close LL 0.6808, paired gain −0.0004 (z = −0.15), engine ECE 0.0230, slope 0.887, bias +0.54pp — identical to `gl-wave3/BUILD-REPORT.md`.

### Read 1 shard tables (HISTORICAL_DIAGNOSIS_ONLY, taxonomy v1.0)

Gain = mean(LL_close − LL_engine), positive = engine wins. SEs are game-clustered (one row per game, so the game is the cluster).

**A1 — Goalie status (diagnosis form, see caveats)**

| Bucket | Status | n_games | LL eng | LL close | Gain | SE | z | ECE | Slope | Slope cons | Bias pp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CONFIRMED_STARTER | EVALUATED | 427 | 0.6903 | 0.6790 | −0.0113 | 0.0053 | −2.12 | 0.0575 | 0.688 | 1.119 | +3.69 |
| BACKUP_STARTING | EVALUATED | 947 | 0.6772 | 0.6812 | +0.0040 | 0.0035 | +1.14 | 0.0288 | 0.977 | 0.788 | −1.10 |
| UNCONFIRMED | THIN | 20 | — | — | +0.0199 | 0.0323 | +0.62 | 0.1484 | — | — | +11.09 |

**D3 — Season phase (min of the two teams' games played before the game)**

| Bucket | Status | n_games | Gain | SE | z | ECE | Slope | Slope cons | Bias pp |
|---|---|---|---|---|---|---|---|---|---|
| EARLY (0–19) | EVALUATED | 329 | −0.0039 | 0.0066 | −0.58 | 0.0585 | 0.578 | 0.703 | −0.77 |
| MID (20–61) | EVALUATED | 670 | −0.0010 | 0.0040 | −0.24 | 0.0282 | 0.834 | 0.845 | +0.29 |
| LATE_POST (≥62 + playoffs) | EVALUATED | 395 | +0.0033 | 0.0058 | +0.57 | 0.0401 | 1.287 | 1.072 | +2.05 |

**C1 — Disagreement band, d = |p_engine − p_close|**

| Bucket | Status | n_games | Gain | SE | z | ECE | Slope | Slope cons | Bias pp |
|---|---|---|---|---|---|---|---|---|---|
| DEAD_ZONE (< 0.025) | EVALUATED | 502 | +0.0001 | 0.0013 | +0.07 | 0.0653 | 0.569 | 0.565 | −0.31 |
| MODERATE_EDGE [0.025, 0.060] | EVALUATED | 533 | −0.0022 | 0.0037 | −0.59 | 0.0552 | 1.031 | 1.122 | +2.03 |
| LARGE_DISAGREE (0.060, 0.100] | EVALUATED | 268 | −0.0023 | 0.0094 | −0.24 | 0.0385 | 1.369 | 1.376 | −1.17 |
| EXTREME_DIVERGE (> 0.100) | THIN | 91 | +0.0123 | 0.0271 | +0.45 | 0.1027 | 0.253 | 0.343 | +1.55 |

Blend uplift (engine blended into close, w ∈ [0.10, 0.25]) is positive in every EVALUATED bucket except CONFIRMED_STARTER (negative at all four weights, −0.0006 to −0.0017); the full per-weight table is in the JSON. Full per-bucket LLs, q_bh values, and bias SEs are in `read1_nhl_engine_shards.json`.

### Read 1 construction notes and caveats (report, do not paper over)

- **A1 is the diagnosis form, not the ruling's price-time form.** The banked graded rows carry no eval-time goalie confirmation (the known confirmation-timestamp gap), so true A1 (confirmed starter vs the priced assumption at price time) is **not measurable on this bank**. What was built instead, per the lane brief: realized starter identity from the goalie box bank (`nhl-danger/out/goalie_game_danger.parquet`, which covers all 1,394 graded games). A team's game goalie = the goalie facing the most shots that game; a team's primary = its most-started goalie in strictly earlier games (ties broken by cumulative shots faced, still tied → UNCONFIRMED). A game is CONFIRMED_STARTER if both teams' game goalies were their primaries, BACKUP_STARTING if at least one was not, UNCONFIRMED if either side could not be classified (20 games, mostly season openers with no prior starts).
- **A1 measurability caveats:** (1) "Backup" here means "not the team's most-started goalie to that date" — teams running a genuine 1A/1B tandem label roughly half their games BACKUP_STARTING, which is why that bucket holds 947 of 1,394 games; the label does not mean a weak goalie played. (2) The most-shots-faced proxy can mislabel a starter who was pulled very early. (3) Early-season primaries rest on 1–2 prior starts and are noisy. (4) Realized identity is not eval-time confirmation: a game where a backup was confirmed all day and a game where the starter was scratched at warmups land in the same bucket here, but they are different situations at price time.
- **E3 is NOT GRADEABLE ON THIS BANK.** The graded rows are closing-line grades from the HF closing file; the bank carries no eval timestamps and no engine probabilities at open prices, so time-to-tip cannot vary. No eval timestamps were fabricated. Grading E3 requires forward capture of engine probabilities at open/mid-day/pre-tip windows.
- **Team schedule source:** games-played counts (D3) come from the goalie bank's (game_id, team_id, opp_team_id) schedule, which covers all 1,394 graded games exactly (join rate 1.0). An earlier draft of this analysis joined the HF closing file on (date, rounded close probability); that key collides on 27 dates and silently produced a corrupted 1,448-row frame. It was caught because the pooled numbers failed to reproduce the build report, and the whole read was re-run on the corrected construction; the pooled check above now matches the build to four decimals.
- D3's LATE_POST bucket includes all 82 postseason games regardless of games played, per the taxonomy.

## Read 2 verdict (exact)

Population: graded rows, seasons 2025 + 2026 (n = 11,230) — the population behind the pooled Tier-2 read. Model graded: `p_nodelta` (ratings core WITHOUT the availability delta; the delta was not graded in any slice, per the binding structural kill). Metric implementation verified against the build: pooled `p_full` on this population reproduces ECE 0.0244, slope 0.900, bias +1.04pp, LL 0.5464 exactly. Pooled `p_nodelta`: **ECE 0.0223**, slope 0.901, bias +1.04pp, LL 0.5463.

**Verdict: the ECE miss is concentrated, in MID_CONF games (D3), PICKEM games (B1), and CORE_BAND prices (B3) — three views that overlap heavily (mid-season close games at core prices are largely the same games). The pre-registered suspects are exonerated: BLOWOUT games are the best-calibrated B1 bucket (ECE 0.0215) and the price tails carry almost no error mass (TAIL_LOW 1.4%, TAIL_HIGH 8.6%). EARLY_NONCONF is a secondary contributor (ECE 0.0337, 33.5% of error mass) but through overconfidence (slope 0.854), not bias (−0.63pp).**

### Read 2 shard tables (HISTORICAL_DIAGNOSIS_ONLY, taxonomy v1.0; defensive diagnosis)

Error-mass share = the bucket's share of Σ n·ECE within the axis (a descriptive decomposition, not a partition of the pooled ECE bins).

**D3 — Season phase (min of the two teams' games played before the game, within season)**

| Bucket | n | ECE | Error-mass share | Slope | Bias pp ± cluster SE |
|---|---|---|---|---|---|
| EARLY_NONCONF (0–11) | 3,964 | 0.0337 | 33.5% | 0.854 | −0.63 ± 0.64 |
| MID_CONF (12–25) | 4,873 | **0.0402** | **49.1%** | 0.945 | **+3.84 ± 0.63** |
| LATE_TOURNEY (≥26) | 2,393 | 0.0290 | 17.4% | 0.911 | −1.91 ± 0.92 |

**B1 — Expected-margin band, |spread| from the Torvik-prior-implied spread (proxy, see below)**

| Bucket | n | ECE | Error-mass share | Slope | Bias pp ± cluster SE |
|---|---|---|---|---|---|
| PICKEM [0, 4.5] | 3,545 | **0.0394** | 39.3% | **0.756** | +1.45 ± 0.80 |
| MODERATE (4.5, 11.5] | 4,315 | 0.0332 | 40.3% | 0.852 | +1.95 ± 0.69 |
| BLOWOUT (> 11.5) | 3,370 | 0.0215 | 20.4% | 0.971 | −0.56 ± 0.59 |

**B3 — Price band of the graded (home) side, from the Torvik-prior probability (proxy, see below)**

| Bucket | n | ECE | Error-mass share | Slope | Bias pp ± cluster SE |
|---|---|---|---|---|---|
| TAIL_LOW (< 0.15) | 35 | 0.1588 | 1.4% | 0.714 | −11.01 ± 7.49 |
| DOG_BAND [0.15, 0.35) | 648 | 0.0486 | 8.1% | 0.898 | +3.73 ± 1.71 |
| CORE_BAND [0.35, 0.65] | 4,599 | 0.0388 | **45.8%** | 0.773 | +1.32 ± 0.70 |
| FAV_BAND (0.65, 0.85] | 4,311 | 0.0326 | 36.1% | 0.829 | +1.39 ± 0.66 |
| TAIL_HIGH (> 0.85) | 1,637 | 0.0204 | 8.6% | 1.050 | −1.49 ± 0.66 |

### Read 2 construction notes

- **B1 proxy, stated plainly:** CBB has no closing archive and no banked market spreads for these games, so B1 bands the Torvik-prior-implied spread, |pred_margin_torvik|. It measures "games the prior expected to be close," not "games the market priced close."
- **B3 proxy, stated plainly:** bands use `p_torvik` (the Torvik-prior home win probability) as the market-price proxy, because no market price exists for CBB in our stack. The graded side is the home side throughout (all CBB probabilities in the bank are home win probabilities).
- ECE uses 10 equal-mass bins (5 if n < 400: only TAIL_LOW, n = 35, affected; its ECE is descriptive noise at that size and carries 1.4% of error mass regardless).
- Games-played counts for D3 come from the full banked games file (all rows in `cbb_graded.parquet`, including ungraded rows), counted within season in date order.
- Nothing in this read rehabilitates the availability delta: it was excluded from grading entirely, per the binding pooled structural kill in RUL-20261202-E Case 2.

## Files

- `read1_nhl_engine_shards.json` — full Read 1 contract tables (per bucket: n_rows, n_games, status, ll_engine, ll_close, paired gain, clustered SE, z, p_raw, q_bh, ECE, slope, slope_consensus, bias ± SE, blend uplift at w = 0.10/0.15/0.20/0.25; per axis: Wald W, p_axis_het, p_axis_het_holm; the pass-bar checklist per bucket).
- `read2_cbb_nodelta_shards.json` — full Read 2 tables with error-mass shares and the pooled verification checks.
- `run_shard_diagnosis.py` — the read-only job that produced both.
