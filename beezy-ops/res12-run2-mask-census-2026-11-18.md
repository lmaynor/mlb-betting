# RES-12 Run 2: Capability-Mask Census, 2026-11-18

## Plain-language outcome

Of 55,446 historical prop rows that had a model probability and a real book price, only 4,632 (8.4%) came out the other side of the capability mask as clean, directly bettable Overs. The other 91.6% were never bettable as plain Overs under the mask: about 30% were routed away by the sport/stat archetype gate (mostly into SGP-proxy or consensus-only modes), and about 62% of all rows were vetoed at the final winner's-curse stage, almost entirely because the peer books did not corroborate the best price by the required 1.5 points. One stage of the mask (the per-player history ceiling) could not be tested at all on this data, because the banked population carries no per-player game-log history.

Headline: **91.6% of the historical population was never bettable as a direct Over; 8.4% survived as OVER_ELIGIBLE.**

## Population used, and why

- Source: `EVSweep/{sport}_props/archive/{day}.json` in `gs://concrete-crow-445205-m4-mlb-data`, the production board archives written by `ev/daily_projections.py`. One row per (player, stat) per game day, at the consensus main line.
- Sports and date range (Central game days, fully historical as of the run): NBA 2026-10-20 to 2026-11-17 (28 files), NHL 2026-10-17 to 2026-11-17 (32 files), NFL 2026-10-18 to 2026-11-16 (14 files). Archive files exist for Nov 18-24 game days; those games had not been played at run time, so they were excluded.
- Why this population: it is the largest banked population in which every row already carries all four required fields on the same row: sport, stat, line, a model probability (`p_over_model`, plus `proj_mean`), and book prices (`best_over_odds` / `best_under_odds` with book names), plus peer consensus fields. The alternatives were smaller or missing a required field: ClosingPanel has only 4 NBA days and 4 NHL days banked and carries prices but no model probability per row; PRD04Shadow has only 3 days (2026-11-16 to 18); OddsAccum raw snapshots carry prices only, with no model probability (joining them to the archives is exactly the heavier RES-11 build); Odds/ feeds are game lines and assorted provider dumps, not a clean per-row prop population. MLB has no archive population (no `EVSweep/mlb_props/archive/` files), and soccer has game files only, so neither sport is in this census.
- Rows scanned: 63,025. Excluded before masking: 7,445 with no book line (`has_line` false / no line; projections for players no book priced) and 134 with a line and a model probability but no best Over price. **Rows in (clean census population): 55,446.**

## How each mask input was sourced or defaulted

Mask entry point: `apply_capability_mask` in `ev/capability_mask.py`, Over side (the mask is an Over-eligibility mask by design). Attribution rule: a row's stage is read off its returned reason code. `CAPABILITY_CEILING_ZERO` would be stage 1; the archetype gate's codes are stage 2; `DAMPER_*` codes are stage 3; `ARCHETYPE_PASSED` means stage 3 never engaged. No decision was ambiguous under this rule.

| Input | Source |
|---|---|
| `p_model` | Row's `p_over_model`. Note: NHL saves rows carry the hardened value (centered and recalibrated); the raw value sits in `saves_p_model_raw`. |
| `q_book` | Raw vig-inclusive implied probability of the row's `best_over_odds` (American odds converted). This is the single best Over price across books, which is the price the winner's-curse stage exists to police. |
| `sport`, `stat`, `line` | Row fields. Stat names normalised to mask vocabulary where the archive differs: NFL `rush_attempts` to `rush_att`, `pass_completions` to `pass_comp`, `pass_attempts` to `pass_att`. All other names already match. |
| `main_line` | Set equal to `line`. Archive rows are main-line only (`consensus_line` equals `line` on sampled rows across all three sports), so the gate's alt-ladder test (`line > main_line * 1.15`) never engages in this census. See limitations. |
| `features` | Empty for almost every gate, because the archive does not bank the gate's feature fields (game spread, 3-point attempt share, vacated usage, target share, ADOT, breakaway rate, expected-minutes splits, iCF, ixG, wind, shell rate, offensive-line injuries). The mask's own built-in defaults therefore decided those branches. Two exceptions were banked and supplied: NHL saves starter confirmation (`saves_starter_rotowire_confirmed`, and the ESPN second source, whose banked status is `unconfirmed_stub`, so `espn_confirmed` evaluated false), and NHL `on_pp1` from `pp_unit`. Rows whose stage-2 routing hinges on a defaulted feature are flagged `default_driven` in the per-row output: 3,088 rows. |
| `history_values`, `minutes_proj`, `minutes_hist` | Not supplied (None). See Stage 1 below. |
| `p_peer_med` | `p_cons_w_over` (sharp-weighted median of per-book devigged fairs) on 2,970 rows; fallback `p_over_market` (unweighted median devigged P(over)) on 48,936 rows; missing on 3,540 rows. |
| `n_peer_books` | `n_cons_w` when the weighted consensus was used, else `n_books`. Approximation, documented: the archive's counts are books at the line, not a leave-target-book-out peer count. |
| `sharp_books`, `has_sharp_peer` | `sharp_books` from `p_sharp_ref_book` when present; `has_sharp_peer` true when `n_sharp >= 1`. |
| `disp` | Row's `cons_disp`, passed through (the mask stores it on the decision; it does not affect routing). |

## Stage 1: not exercised

Stage 1 (empirical capability ceiling, the "Drummond rule") only engages when a per-player history of at least 15 game-log values is supplied, and only vetoes at 30 or more games. The archive population has player identity (`player`, `player_norm`) but no game-log value history: it carries only aggregate form (`l5_hit_rate`, `l10_hit_rate`, `szn_avg`, `avg_l10`, `n_games`, `proj_p10`/`proj_p90`), and no minutes history. Averages cannot be turned back into the value list the ceiling test needs (it counts exceedances and takes a 95th percentile), so `history_values` was passed as None for all 55,446 rows and Stage 1 vetoed 0 rows by construction. Exercising Stage 1 needs a join to the NBA/NHL box-score masters on player identity, which is a separate build (the RES-11 Stage 1 script already builds those masters for NBA points/rebounds/threes and NHL SOG/saves).

## Census results

### Stage funnel (n = 55,446)

| Stage | Rows in | Stopped / routed away | Surviving | Notes |
|---|---|---|---|---|
| Stage 1, ceiling | 55,446 | 0 | 55,446 | Not exercised (no history; see above) |
| Stage 2, archetype gate | 55,446 | 16,595 (29.9%) | 38,851 (70.1%) | Routed to SGP_PROXY_ONLY, CONSENSUS_OUTLIER_ONLY, or ROUTE_TO_NO_TAKER |
| Stage 3, winner's-curse damper | 38,851 reached; engaged on 37,168 | 34,219 vetoed (61.7% of all rows; 92.1% of engaged) | 2,949 passed the damper; 1,683 passed without stage 3 engaging | Only 22 of the 2,949 damper passes were actually damped (probability reduced); the rest passed at full model probability |

Final OVER_ELIGIBLE total: 4,632 (2,949 damper passes + 1,683 passes where stage 3 never engaged).

### Final routing distribution

| Routing | n | % |
|---|---|---|
| OVER_ELIGIBLE | 4,632 | 8.4% |
| ROUTE_TO_NO_TAKER | 35,108 | 63.3% |
| SGP_PROXY_ONLY | 13,326 | 24.0% |
| CONSENSUS_OUTLIER_ONLY | 2,380 | 4.3% |

### Reason codes (all, descending)

| Reason code | Stage | n |
|---|---|---|
| DAMPER_VETO_PEER_CORROBORATION | 3 veto | 32,370 |
| NBA_COMBO_STANDALONE_BLOCK | 2 | 10,504 |
| DAMPER_PASSED | 3 pass | 2,949 |
| NBA_ASSISTS_STANDALONE_BLOCK | 2 | 2,605 |
| DAMPER_VETO_UPPER_DIVERGENCE | 3 veto | 1,849 |
| NFL_TD_POWER_DEVIG | 2 | 1,826 |
| ARCHETYPE_PASSED (stage 3 not engaged) | pass | 1,683 |
| NFL_PASS_OVER_MODEL_CLAMP | 2 | 554 |
| NHL_STARTER_UNCONFIRMED | 2 | 406 |
| NHL_SOG_ALT_GATE | 2 | 232 |
| NHL_2PLUS_POINTS_SGP_PROXY | 2 | 217 |
| NBA_POINTS_ALT_GATE | 2 | 108 |
| NFL_REC_ALT_GATE | 2 | 88 |
| NBA_INTERIOR_BIG_ALT | 2 | 28 |
| NFL_RUSH_ALT_GATE | 2 | 20 |
| NHL_2PLUS_GOALS_GATE | 2 | 7 |

What dominates, in plain terms:

- Stage 3's peer-corroboration lock is the single biggest filter in the whole mask on this population (32,370 rows, 58.4% of everything). It requires peer books' median fair price to sit at least 1.5 points above the target book's raw implied probability, with the model no more than 6 points above the peer median. Because `q_book` here is the best (most generous) Over price on the board, that test fails on most ordinary rows, not just on suspicious ones. This gate was designed for popped prices (the RES-11 setting); applied to the full population it vetoes 92.1% of the rows it engages. That is a property of the mask as coded, measured here, not a data error.
- Stage 2's biggest block is structural, not feature-driven: NBA combo stats (PRA, PR, PA, RA) are SGP-proxy-only by rule (10,504 rows), and NBA assists are SGP-proxy-only unless a banked backup-PG expansion feature fires (2,605 rows, feature not banked, so all blocked). Together with NFL anytime-TD and passing clamps to consensus-only (2,380 rows), most stage-2 routing is the mask working as written.
- NHL saves: all 406 rows vetoed at stage 2 as NHL_STARTER_UNCONFIRMED. This one is evidence-based on banked stamps: RotoWire confirmation is banked, but the ESPN second source is an unconfirmed stub by design, so the dual-confirmation gate fails closed on every saves row.
- Default-driven stage-2 routings (the deciding gate feature was not in the bank, so the mask used its built-in default): 3,088 rows, mostly NBA_ASSISTS_STANDALONE_BLOCK (2,605, counted above), NHL_SOG_ALT_GATE (232), NBA_POINTS_ALT_GATE (108), NFL_REC_ALT_GATE (88), NBA_INTERIOR_BIG_ALT (28), NFL_RUSH_ALT_GATE (20), NHL_2PLUS_GOALS_GATE (7). Treat these counts as "the gate cannot be evaluated on banked evidence for these rows," not as measured player properties.

### By sport

| Sport | n | OVER_ELIGIBLE | ROUTE_TO_NO_TAKER | SGP_PROXY_ONLY | CONSENSUS_OUTLIER_ONLY |
|---|---|---|---|---|---|
| NBA | 25,242 | 1,477 (5.9%) | 10,656 | 13,109 | 0 |
| NHL | 25,096 | 3,047 (12.1%) | 21,832 | 217 | 0 |
| NFL | 5,108 | 108 (2.1%) | 2,620 | 0 | 2,380 |

Stage detail by sport: NBA stage-2 routed away 13,245 and stage 3 vetoed 10,520; NHL stage-2 routed away only 862 but stage 3 vetoed 21,187 (NHL main lines pass the archetype gate, then die on peer corroboration); NFL stage-2 routed away 2,488 (the consensus-only clamps) and stage 3 vetoed 2,512.

### By sport and stat

Full table in `breakdown_by_sport_stat.csv` (outputs). Highlights:

- NBA assists, pa, pr, pra, ra: 100% SGP_PROXY_ONLY (13,109 rows combined with assists). NBA points: 143 of 3,111 OVER_ELIGIBLE. NBA rebounds/threes (gate-eligible stats): 240 of 2,984 and 258 of 2,663 survive, the rest mostly stage-3 vetoes. NBA steals/blocks (generic gate pass): 169 of 1,758 and 667 of 1,617 survive.
- NHL goals: 1,793 of 8,273 survive (the highest-volume survivor slice). NHL SOG: 445 of 4,735. NHL points: 331 of 6,071 plus 217 SGP proxy (the 1.5-line rule). NHL assists: 469 of 5,214. NHL saves: 0 of 406 (starter gate). NHL blocked shots: 9 of 397.
- NFL anytime TD: all 1,826 CONSENSUS_OUTLIER_ONLY. NFL passing stats (pass_yds, pass_comp, pass_att, interceptions): all consensus-only (554 rows). NFL receiving/rushing main lines mostly reach stage 3 and are vetoed there; only 108 NFL rows survive overall. NFL pass_tds is not in the mask's passing list, so it falls to the generic branch (128 of 134 then vetoed at stage 3, 6 survive).

## Limitations and what this census does not measure

1. Main lines only. The archive population has no alt-ladder rows, so the gate's alt-line branches were exercised only through their line-threshold forms (for example NBA points at line 25 or more, NHL SOG at 3.5 or more), never through a true line-vs-main-line comparison. An alt-ladder census needs the OddsAccum or ClosingPanel per-line population joined to a model distribution, the RES-11 build pattern.
2. Stage 1 untested, for the reason given above.
3. Stage 3 was applied to every row, as the task specified (peer median supplied wherever banked). In production design the damper is a pop-screen gate; the 92.1% veto rate on engaged rows is what the coded gate does to a general population, and should be read that way.
4. Peer counts are the archive's book counts at the line, not leave-one-out peer counts, and the peer median is the archive's consensus (weighted where stamped, unweighted median otherwise), not a recomputed leave-target-out median. 3,540 rows had no peer figure at all; of those, rows with a model-minus-book gap over 0.120 still engaged stage 3 under the code's fallback (peer median set to the book price) and were vetoed.
5. NHL saves `p_model` is the hardened production probability, not the raw model output.

## Outputs

All under `~/workspace/beezy/res12-run-outputs/run2/`:

- `census_run2.py`: the census script (re-runnable; downloads the archives itself via `gcloud storage cp`).
- `census_summary.json`: population, funnel, routing, reason-code, and by-sport/stat totals.
- `census_supplementary.json`: peer-source counts, stage-by-sport counts, totals cross-check (63,025 scanned = 55,446 clean + 7,445 no-line + 134 no-price).
- `per_row_results.csv`: one row per masked prop (55,446 rows) with inputs, routing, reason code, stage attribution, and the default-driven flag.
- `breakdown_by_sport_stat.csv`: routing counts per sport/stat.
- `run_log.txt`: the run's printed summary.
