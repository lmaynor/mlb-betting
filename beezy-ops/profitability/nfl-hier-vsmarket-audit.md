# NFL hierarchical vs MARKET audit (Argon Direction 2)

Computed Nov 10, 2026, on repo main `3429be50`. Full run executed on this VM in **223 seconds**
(consensus build 34s, replay 151s) — light job, **no Mac bundle needed, nothing pushed to GCP**.
No production code or allowlists changed. Machine-readable results:
`nfl-hier-vsmarket-results.json` (this folder); row-level replay + consensus parquets in
`~/nfl_audit_work/`.

## Headline: on the vs-market numbers, Argon's Nov 13 rule kills all four D2 stats

Argon's rule: **kill any stat with vs-market blend c < 0.15 OR paired LL gain <= +0.001.**
LL gain here is market log loss minus hierarchical log loss (positive = hierarchical better),
paired on identical rows, game-clustered SE. Blend c is the logit blend coefficient of the
hierarchical engine on top of the market (c > 0 = adds information the market does not price).

| stat | n | LL gain vs market (se) | z | blend c (t) | Nov 13 decision |
|---|---:|---:|---:|---:|---|
| rec_yds | 1,740 | **−0.0447** (0.0079) | −5.68 | +0.001 (+0.01) | **KILL** (fails both prongs) |
| receptions | 1,892 | **−0.0407** (0.0082) | −4.94 | +0.098 (+1.42) | **KILL** (fails both prongs) |
| pass_yds | 194 | **−0.0131** (0.0198) | −0.66 | +0.414 (+1.47) | **KILL** (LL prong; c passes but is not significant) |
| pass_tds | 329 | **−0.0066** (0.0118) | −0.56 | +0.350 (+1.13) | **KILL** (LL prong; c passes but is not significant) |

The hierarchical engine beats the shipped legacy baseline at these same lines (e.g. rec_yds
hier-vs-base LL gain +0.0316, z 3.70) — that vs-legacy skill is real, and it is exactly what
the allowlist gate measured. Against the market it does not survive on any of the four stats.
For pass_yds and pass_tds the blend c is positive (the logit signal carries some marginal
information) but the raw probabilities lose log loss outright — a calibration/dispersion
problem, not an information problem — and neither c is statistically significant (t 1.1–1.5).

Context stat, same rule applied: **rush_yds** (already allowlisted and serving) would also
fail — c +0.240 (t +2.84) passes, but LL gain is **−0.0308** (z −2.26). The D2 rule as written
therefore reaches the one hierarchical stat currently in `NFL_HIER_SIGNAL` with a positive
settled-adjacent claim. Flagging it; this audit changes nothing.

## Full per-stat table (all nine stats the harness scores at real lines)

| stat | n | games | LL hier | LL market | LL gain (se) | blend c (se, t) | ROI5 median-book (bets) | ROI5 best price (bets) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rec_yds | 1,740 | 279 | 0.7375 | 0.6928 | −0.0447 (0.0079) | +0.001 (0.078, +0.01) | −7.7% (1,181) | −6.3% (1,181) |
| receptions | 1,892 | 272 | 0.7237 | 0.6830 | −0.0407 (0.0082) | +0.098 (0.069, +1.42) | −6.4% (1,375) | −2.8% (1,375) |
| pass_yds | 194 | 158 | 0.7065 | 0.6933 | −0.0131 (0.0198) | +0.414 (0.283, +1.47) | −3.3% (134) | −2.4% (134) |
| pass_tds | 329 | 225 | 0.6849 | 0.6783 | −0.0066 (0.0118) | +0.350 (0.310, +1.13) | +0.9% (183) | +5.4% (183) |
| rush_yds | 898 | 271 | 0.7135 | 0.6827 | −0.0308 (0.0136) | +0.240 (0.084, +2.84) | −1.7% (624) | −0.2% (624) |
| rush_attempts | 804 | 267 | 0.7424 | 0.6902 | −0.0522 (0.0191) | +0.126 (0.068, +1.85) | +0.6% (552) | +3.9% (552) |
| pass_attempts | 322 | 222 | 0.7926 | 0.6906 | −0.0952 (0.0352) | −0.335 (0.188, −1.78) | −3.4% (219) | −1.3% (219) |
| pass_completions | 323 | 223 | 0.7594 | 0.6908 | −0.0686 (0.0284) | −0.160 (0.159, −1.00) | −5.7% (211) | −2.5% (211) |
| interceptions | 315 | 216 | 0.7287 | 0.6805 | −0.0336 (0.0321) | −0.099 (0.109, −0.91) | +4.5% (211) | +7.3% (211) |

ROI5 = flat 1u on the side the hierarchical probability disagrees with the market probability
by >= 5pp (the repo's ROI5 selection rule), settled at the stated price. Median-book price =
median decimal price across the two-sided books quoting the consensus (modal) line;
best price = best quoted price per side in the consensus. ROI5 was computed on >= 5pp
disagreement rows only; with LL gain and c both failing, the two positive ROI5 cells
(pass_tds median-book, rush_attempts, interceptions) are small-n price noise on a losing
probability model, not counter-evidence (interceptions has c < 0 and LL gain −0.034).

## Methodology

- **Harness path (identical to the allowlist gate's own market evaluation):**
  `mlb_core.odds.bettingpros_loader.build_market_consensus("nfl", 2024-08-01..2026-03-31,
  min_books=3)` → `nfl.props.engine_eval.build_market_table` → `replay_hierarchical(...,
  market=...)` → scored with `mlb_core.odds.model_vs_market.score_model_vs_market`
  (the shared scorer; blend = `nhl.props.market.blend_regression`), paired LL SEs from the
  harness's own game-clustered estimator (`engine_eval._cluster_mean_se`), and
  `engine_eval.score_vs_market` as a cross-check (its blend c/t for the hierarchical engine
  agree with the primary numbers to within clip-epsilon rounding, e.g. pass_tds c +0.350,
  t +1.13 in both).
- **Line source:** BettingPros real book lines from the repo's backfilled partitions
  (`Odds/bettingpros_nfl/{market}/{date}.parquet`) — the same source as the gate. No other
  line source substituted anywhere. Consensus = last pregame quote per book-day;
  reference books/exchanges only (no Kalshi/DFS/consensus/sharp rows); >= 3 books quoting
  both sides; line = modal line; `p_market` = median across those books of the
  **proportionally de-vigged** fair P(over) at that line.
- **Screening (harness rules, unchanged):** of 25,068 consensus rows in the nine modelled
  stats, 13,351 dropped as postgame quotes, 3,865 unresolved by the fail-closed player
  resolver, 6 ambiguous, 0 low-books, 0 duplicates → 7,846 market keys, 6,817 scored rows
  after replay joins (pushes at integer lines removed by the harness).
- **Holdout definition:** the allowlist evaluation's test seasons, **2024–2025**, with the
  engine replayed walk-forward (history strictly before each week, two-season window,
  production parameters, no `--hier-context` — the same configuration whose market Brier z
  fed `hierarchical_allowlist.json`).
- **Coverage caveat that matters:** the scored population is effectively the **2024 season
  only**. In the backfill, all 11,664 2024-season consensus rows are flagged pregame, but
  14,608 of 14,681 2025-season rows are flagged postgame (the 2025 partitions were banked
  live and the retained quote is post-kickoff), so the harness screen drops them: per-stat
  2025 scored rows are 0–9. The gate's own real-line evidence had this same property. Any
  Nov 13 decision is therefore a decision on 2024-season evidence.
- **ROI5 prices** are an audit-side extension, not harness output: the harness's
  `score_vs_market` computes no ROI. Prices were attached through the identical screened
  population (see verification check 0) — best odds from the consensus frame, median-book
  prices recomputed from the raw quote partitions with the consensus's own quote-handling
  rules. Every scored row carried a median-book price (n_with_median_price = n per stat).

## Verification spot-checks

0. **Population identity:** an extended copy of `build_market_table` (same screening and
   resolver code, carrying extra price columns) was asserted key-for-key identical to the
   harness's own `build_market_table` output — same 7,846 keys, same line and `p_market`
   on every key — before any scoring used it.
1. **LL means recomputed from the saved row-level replay parquet** with independent code:
   rec_yds LL hier 0.737508 / market 0.692762 / gain −0.044745; pass_tds 0.684876 / 0.678315 /
   −0.006561; receptions and rush_attempts likewise — all match `results.json` to 6dp.
2. **Consensus row rebuilt from raw quotes:** player_id 15514, 2024-09-05, receiving yards —
   raw day partition → modal line 7.5, median de-vigged fair P(over) 0.500000 across 5 books,
   exactly the consensus frame's line / `p_over_cons` / `n_books`.
3. **Outcome join:** replay row player 00-0029892, game 2024_01_NYJ_SF, rec_yds y=40 vs
   line 2.5 → over=1; the `player_stats` mirror shows receiving_yards=40 for that
   player-game. Match.

## Step 3 readiness: receptions and rushing attempts

- **The vs-market harness can score both today; nothing is missing on the measurement
  side.** `engine_eval.MARKET_STAT` already maps BettingPros `receptions` and `rush_att`
  labels, the hierarchical engine prices both (receiving funnel: targets → receptions;
  rushing funnel: carries → rush_attempts, `nfl/models/hierarchical_props.py`), and this
  run scored them end-to-end: receptions n=1,892, rush_attempts n=804, with LL gain, blend
  c/t and ROI5 all produced. No harness work is required before Argon's Step 3 question can
  be asked — it is answered by the table above.
- **What is actually missing is downstream of measurement:** (a) neither stat has ever
  faced a vs-market decision rule — the allowlist gate used the market only as a secondary
  Brier-z seatbelt for stats with >= 300 real-line rows, with the primary gate vs the
  legacy baseline; (b) serving admission (`ev/model_picks.py` `NFL_HIER_SIGNAL` =
  {rush_yds, rec_yds, pass_tds}) does not include them.
- **On this evidence neither would be added anyway:** receptions c +0.098 / LL gain −0.0407
  and rush_attempts c +0.126 / LL gain −0.0522 both fail the Nov 13 kill rule, and both are
  far under Direction 5's promotion bar for rush_attempts (c >= 0.25 with t >= 3.0 and
  median-book ROI5 >= +3% — actual: c +0.126, t +1.85, ROI5 +0.6%).

## Data gaps

- **2025 season is unmeasurable through this harness** until the live-banked partitions'
  postgame-flag problem is fixed at the loader/banking layer (13,351 of 25,068 modelled
  consensus rows dropped as postgame, ~all of them 2025). This also caps Direction 2's
  forward gate: paper rows are live prices and unaffected, but no *historical* 2025
  vs-market baseline can be computed from the current store.
- **Direction 5 window note:** BettingPros NFL line partitions exist from 2021-09-01
  (949 daily files per market through 2026-10-13), so the 2022–2026 walk-forward Argon
  asked for is not blocked on line history. Whether the 2021–2023 partitions survive the
  pregame screen at the same rate as 2024 was not verified in this run (only the
  2024–2025 consensus was built).
- **pass_yds is thin** (n=194 scored rows — the resolver/market join loses most QB yardage
  rows; it is also under the harness's 300-row `MARKET_MIN_ROWS` for real-line Brier
  substitution). Its c estimate has se 0.28; treat as low-precision.
- No BTTS-style gaps: all four D2 stats and both Step 3 stats have real market lines in the
  paired dataset. Nothing was substituted.
