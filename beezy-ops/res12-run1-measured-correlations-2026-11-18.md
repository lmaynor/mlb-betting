# RES-12 Run 1 — Measured correlations vs the code tables (2026-11-18)

Measurement and report only. No code or table values were changed.

## Plain-language outcome

We checked 21 table entries (11 book-pricer archetypes + 10 Kalshi same-player cells; several share the same underlying stat pair) against real game logs — about 95,000 NBA player-games, 359,000 NHL skater-games, 16,000 NFL receiver-games, and 208,000 MLB batter-games, plus pitcher starts.

**Most estimates held.** 11 of the measured pairs landed within 0.10 of the table value, including the two cells that were labeled "measured Nov 2" (points×threes and receiving yards×receptions — both re-verified), both NFL touchdown-stack cells at 0.32, the MLB quality-start proxy at 0.48, and NBA rebounds×assists at 0.22.

**Six were off by enough to matter for pricing** (our line: a gap of 0.10 or more):

- **NBA double-double proxy (table 0.18) is understated.** At the literal 10-point / 10-rebound and 10-point / 10-assist lines, the measured correlation is 0.42–0.44. The same problem shows up at everyday lines: points×rebounds measured 0.32 against the Kalshi table's 0.18 and the archetype's 0.15.
- **MLB hits×total bases (table 0.72) is understated, and the pair is nearly mechanical.** Total bases of 2 or more cannot happen without a hit, so the two events are nested; the measured value ran to the top of the measurable range (≥0.99). Pricing this pair at 0.72 treats two almost-locked-together events as merely strongly related.
- **The two teammate stacks are overstated.** The NBA playmaker-assists + scorer-points stack measured 0.11 against 0.26 in the table, and the NHL linemate points stack measured 0.17 against 0.32 — with a caveat: the NHL number uses the two highest-ice-time teammates as a stand-in for true linemates, because the game logs carry no line-combination data.
- **Two were modestly understated:** the NFL QB–WR stack measured 0.46 against 0.35, and NHL shots-on-goal×goals measured 0.46 against 0.35.

**One pair could not be measured as defined:** true NHL linemates (same forward line / power-play unit). The banked logs have no line assignments, so only the ice-time proxy above was possible.

## Full results

Verdict rule (stated up front): **"matters" = |measured − table| ≥ 0.10.** Measured values are tetrachoric correlations (see Method). Pearson is the raw counting-stat correlation, shown only as a diagnostic.

| Pair | Table source | Table | Measured | n | Pearson | Delta | Verdict |
|---|---|---|---|---|---|---|---|
| nba_reb_ast_10_10 (reb≥10 & ast≥10) | SGP_ARCHETYPES | 0.22 | 0.256 | 95,607 | 0.177 | +0.036 | confirmed |
| nba_dd_proxy — pts×reb component (both ≥10) | SGP_ARCHETYPES | 0.18 | 0.416 | 95,607 | 0.331 | +0.236 | **off — matters** |
| nba_dd_proxy — pts×ast component (both ≥10) | SGP_ARCHETYPES | 0.18 | 0.439 | 95,607 | 0.414 | +0.259 | **off — matters** |
| nba_pts_reb_vs_pr (= pts×reb, own-median) | SGP_ARCHETYPES | 0.15 | 0.317 | 94,200 | 0.329 | +0.167 | **off — matters** |
| nba_pts_ast_vs_pa (= pts×ast, own-median) | SGP_ARCHETYPES | 0.18 | 0.231 | 94,200 | 0.413 | +0.051 | confirmed |
| nba_reb_ast_vs_ra (= reb×ast, own-median) | SGP_ARCHETYPES | 0.22 | 0.224 | 94,200 | 0.175 | +0.004 | confirmed |
| nba_teammate_ast_pts_stack | SGP_ARCHETYPES | 0.26 | 0.108 | 10,568 team-games | 0.123 | −0.152 | **off — matters** |
| nhl_linemate_pts_stack (top-2 TOI proxy) | SGP_ARCHETYPES | 0.32 | 0.167 | 20,280 team-games | 0.140 | −0.153 | **off — matters (proxy)** |
| nfl_qb_wr_stack | SGP_ARCHETYPES | 0.35 | 0.461 | 2,168 team-games | 0.690 | +0.111 | **off — matters** |
| nfl_td_yds_stack — rush leg (= rush_yds×anytime_td) | SGP_ARCHETYPES | 0.32 | 0.331 | 8,076 | 0.404 | +0.011 | confirmed |
| nfl_td_yds_stack — rec leg (= rec_yds×anytime_td) | SGP_ARCHETYPES | 0.32 | 0.311 | 16,402 | 0.304 | −0.009 | confirmed |
| mlb_qs_proxy (K≥6 & outs≥18) | SGP_ARCHETYPES | 0.48 | 0.467 | 23,894 starts | 0.490 | −0.013 | confirmed |
| mlb_hit_tb_proxy (hit≥1 & TB≥2) | SGP_ARCHETYPES | 0.72 | ≥0.99 (boundary) | 207,869 | 0.820 | +0.270 | **off — matters (nested events)** |
| points×threes (NBA same-player) | SGP_CORR_TABLE | 0.70 | 0.622 | 94,200 | 0.608 | −0.078 | confirmed |
| rec_yds×receptions (NFL same-player) | SGP_CORR_TABLE | 0.78 | 0.805 | 16,402 | 0.819 | +0.025 | confirmed |
| rush_yds×anytime_td (NFL) | SGP_CORR_TABLE | 0.32 | 0.331 | 8,076 | 0.404 | +0.011 | confirmed |
| rec_yds×anytime_td (NFL) | SGP_CORR_TABLE | 0.32 | 0.311 | 16,402 | 0.304 | −0.009 | confirmed |
| points×rebounds (NBA) | SGP_CORR_TABLE | 0.18 | 0.317 | 94,200 | 0.329 | +0.137 | **off — matters** |
| points×assists (NBA) | SGP_CORR_TABLE | 0.15 | 0.231 | 94,200 | 0.413 | +0.081 | confirmed |
| rebounds×assists (NBA) | SGP_CORR_TABLE | 0.22 | 0.224 | 94,200 | 0.175 | +0.004 | confirmed |
| goals×assists (NHL) | SGP_CORR_TABLE | 0.18 | 0.108 | 358,912 | 0.054 | −0.072 | confirmed |
| sog×goals (NHL) | SGP_CORR_TABLE | 0.35 | 0.459 | 358,912 | 0.369 | +0.109 | **off — matters** |
| hits×tb (MLB, own-median) | SGP_CORR_TABLE | 0.72 | ≥0.99 (boundary) | 200,400 | 0.820 | +0.270 | **off — matters (nested events)** |
| k_over×outs (MLB, own-median) | SGP_CORR_TABLE | 0.48 | 0.435 | 21,585 starts | 0.465 | −0.045 | confirmed |

Notes on specific cells:

- **hits×tb boundary:** at both the literal lines (hit≥1, TB≥2) and own-median lines, the joint rate sits essentially on the Fréchet upper bound — TB≥2 implies a hit by construction, and at median lines TB≥1 is exactly hit≥1. The tetrachoric solver therefore returns its 0.99 cap. Read this as "≥0.99, structurally nested," not as a precise 0.99 estimate.
- **points×threes / rec_yds×receptions re-verification:** both Nov 2 "measured" labels hold up on independent game-log data (0.62 vs 0.70; 0.81 vs 0.78).
- **goals×assists thresholds:** NHL goals and assists are zero-inflated (a typical skater's median is 0 goals), so the own-median method is degenerate there. These two cells use the prop-relevant literal events (goal ≥1, assist ≥1; SOG at own median). That is a threshold difference from the other cells, stated here rather than hidden.

## Method

- The table values are Gaussian-copula correlations between two over-event indicators for the same player in the same game. The comparable empirical quantity is the **tetrachoric correlation**: from the pooled 2×2 exceedance table (margins p_a, p_b, joint p_11), solve Φ₂(Φ⁻¹(p_a), Φ⁻¹(p_b); ρ) = p_11 for ρ (bivariate-normal CDF, Brent root-find, ρ ∈ (−0.99, 0.99)).
- **Milestone archetypes** use their literal thresholds (reb≥10 & ast≥10; pts≥10 paired with reb≥10 and with ast≥10 for the double-double proxy's two components; K≥6 & outs≥18; hit≥1 & TB≥2).
- **Stat pairs** use each player's own median of each stat as the threshold (exceedance = stat ≥ own median), pooled across player-games, restricted to players with enough games for a stable median (NBA ≥20, NHL ≥15, NFL ≥8, MLB batters ≥50, MLB pitchers ≥20 starts).
- **Filters:** NBA minutes ≥10 and did-not-play rows removed. NHL skaters: played, time on ice ≥300 seconds. NFL: regular season only; receiving pairs require targets ≥1, rushing pairs carries ≥1; anytime TD = rushing TD + receiving TD ≥1, with the yardage leg at own median. MLB batters: plate appearances ≥3. MLB pitchers: starting-pitcher rows only (the K/outs feature file is starter-keyed).
- **Different-player stacks:** NBA teammate stack = per team-game, the max-assists player (assists vs his own median) paired with the max-points other player (points vs his own median). NFL QB–WR = per team-game, the max-passing-yards QB paired with the max-receiving-yards non-QB teammate, each vs his own median. NHL linemate = top-2 time-on-ice skaters per team-game, both ≥1 point at the literal 0.5 line — a proxy, because no line-combination data exists in the banked logs; treat that one verdict as provisional.

## Data sources (exact)

- NBA: `gs://concrete-crow-445205-m4-mlb-data/NBA/hoopr/player_boxscores/player_box_{2023,2024,2025,2026}.parquet` (the hoopR mirror under `NBA/hoopr/`) — seasons 2022-23 through 2025-26, game dates 2022-10-18 to 2026-06-13, 5,290 games; 95,607 player-games after the minutes filter. (The local one-week export `our_nba_player_box_2027.parquet`, Nov 10–16 2026, was not used — the bucket mirror is far larger.)
- NHL: `gs://concrete-crow-445205-m4-mlb-data/NHL/skater_boxscores_master.csv` — season years 2019–2026 as banked (all game types in the file), 10,140 games; 363,068 skater-games after the TOI filter (358,912 with ≥15 games for the median/literal cells).
- NFL: `gs://concrete-crow-445205-m4-mlb-data/NFL/nflverse/player_stats/player_stats_{2022,2023,2024,2025}.parquet` — regular season, 1,087 games, 72,457 player-game rows before pair-specific filters.
- MLB batters: `gs://concrete-crow-445205-m4-mlb-data/BATTER_HITS_System/data/batter_hits_features.csv` merged on (batter, game_pk) with `BATTER_TB_System/data/batter_tb_features.csv` — seasons 2022+ used, 207,869 batter-games at PA≥3.
- MLB pitchers: `gs://concrete-crow-445205-m4-mlb-data/K_Pro_System/data/pitcher_k_features.csv` — 2022+, 23,894 starts.
- Table values verified directly in code at post-merge main: `~/workspace/mlb-betting-fixes/ev/sgp_book_pricer.py` (SGP_ARCHETYPES) and `~/workspace/mlb-betting-fixes/ev/kalshi_rfq_pricer.py` (SGP_CORR_TABLE). Every value in the task brief matched the code.

## Unmeasurable / caveated

- **nhl_linemate_pts_stack as defined** (actual line/PP-unit mates): not measurable — no line-combination or shift-chart data in the bucket logs. The top-2-TOI proxy (0.167) is the closest available stand-in and likely dilutes true linemate correlation (top-TOI pairs include defensemen and cross-line combinations), so the −0.153 delta is an upper bound on the table's error, not a clean measurement.
- Everything else in both tables was measured. No pair was dropped for sample size; the smallest sample is the QB–WR stack at 2,168 team-games, still ample for a tetrachoric point estimate.

## Reproducibility

- Script: `~/workspace/beezy/res12-run-outputs/run1/measure_run1.py`
- Results CSV: `~/workspace/beezy/res12-run-outputs/run1/run1_results.csv`
- Downloaded source copies used by the script: `~/workspace/beezy/res12-run-outputs/run1/data/`
- Python: `~/workspace/.minutes-venv/bin/python`. Every number in this memo comes from that script's run output.
