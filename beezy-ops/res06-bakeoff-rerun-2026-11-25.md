# RES-06 Power vs Prelec bake-off — RE-RUN on the Nov 13–24 accrual, Nov 25, 2026

## Verdict

**NO SELECTION.** The bake-off was re-run exactly as ruled (RUL-20261114-res06-v0-review), with the Nov 18, 2026 amendment applied (RUL-20261118 Answers 8–9): this bake-off is the SELECTION gate — Prelec and Power are judged on their own gates plus a same-eval head-to-head; the 35-date requirement is the production ADMISSIBILITY gate, reported separately; the LOO gate is unified at 250 skewed LOO units across ≥15 game dates. Production defaults stay on proportional. Nothing was routed, no monitor was built, no PR was opened.

Why each candidate failed selection, in one line each:

- **Prelec** (α = 0.92) now passes every calibration prong that stopped it on Nov 14 — adjusted Bar 2 passes outright (tail ECE 0.0116 vs the 0.020 cap; tail signed bias −0.0116 vs the −0.015 floor it missed by 0.001 last time) and the per-stat guardrail passes — but its game-clustered log-loss improvement over proportional is not significant on the enlarged panel (ΔLL −0.00152, bootstrap p = 0.158, CR p = 0.171), so it does not clear its own gates.
- **Power** (log) lost its Nov 14 log-loss edge entirely on the enlarged panel: ΔLL vs proportional is +0.00057 (worse than proportional, bootstrap p = 0.873), it fails Bar 2's overall-ECE prong (0.0226 vs the proportional-minus-0.005 bound of 0.0204), and it violates the per-stat guardrail on rec_yds (+0.00378 vs the +0.003 cap). Head-to-head, Prelec is nominally better (Power − Prelec = +0.00209) but not significantly (p = 0.379).

Admissibility, for the record: the panel now spans **12 game dates**, still short of the 35-date production admissibility gate, so even a selection winner would have been a selected candidate awaiting admissibility, not a promotion. The unified LOO gate is also unmet: 37 skewed LOO units (≥2 books; 18 at ≥3 books) across 8 eval dates, against 250 units across ≥15 dates. The record's recommendation is unchanged in kind: keep accruing the bank and re-run as it grows; do not re-argue this sample. Any promotion build remains a separate step for Luc's call.

## Panel

- Frozen skewed ladder quotes, identical rows for all three methods; skew mask frozen on each quote's own proportional fair (p_prop ≤ 0.35 or ≥ 0.65). Verification: the rebuilt panel reproduces the spike's saved eval rows on the original window exactly (1,380 of 1,380 rows matched; max fair difference 0.0 proportional, 2.2e-16 Prelec), and the alpha refit on the rebuilt fit window (Oct 4–25) reproduces **α = 0.92** pooled (0.95 ladder-only), used as-is.
- Enlarged panel: **5,137 ladder quotes, 47 games, 12 game dates** (Oct 26, Oct 29, Nov 1, Nov 2, Nov 8, Nov 9, Nov 12, Nov 15, Nov 16, Nov 19, Nov 22, Nov 23, 2026). The Nov 13–24 accrual added 3,809 quotes and 23 games over 5 new dates. Books: Novig 4,952 (96.4%), Bovada 163, Fanatics 7, FanDuel 5, BetMGM 4, DraftKings 2, bet365 1, Caesars 1, Parx 1, Pinnacle 1.
- Data path: identical to the Nov 14 bake-off. Closing panels rebuilt from banked ParlayAPI payloads (fetch stage pulled the Nov 14–25 snapshot days; panels now 71,208 quote rows over 104 games). Outcomes re-derived from fresh nflverse play-by-play through Nov 23, 2026 (163 games; 2,971 player-games); the derivation validation against the banked player_stats file reproduces the spike's rates exactly (100% pass_yds / rec_yds / receptions / pass_tds, 99.56% rush_yds, n = 2,477). The banked player_stats file itself was not refreshed (validation-only; its overlap window is unchanged).

## Diagnostics, pooled ladders (n = 5,137)

| Metric | Proportional | Power (log) | Prelec (α 0.92) |
|---|---|---|---|
| Mean log-loss | 0.4230 | 0.4236 | **0.4215** |
| Overall ECE | 0.0254 | 0.0226 | **0.0153** |
| Tail-decile ECE | 0.0247 | **0.0114** | 0.0116 |
| Tail signed bias (ȳ − p̄) | −0.0247 | +0.0114 | −0.0116 |
| Bar 3(a) bias, p ≤ 0.20 | −0.0168 (n=2,462) | +0.0240 (n=2,788) | −0.0050 (n=2,589) |
| Bar 3(a) bias, [0.20, 0.35] band | −0.0029 (n=1,301) | +0.0247 (n=975) | +0.0123 (n=1,173) |

Tail decile is the lowest equal-frequency decile of each method's own fairs (n = 514).

## Game-clustered inference (cluster = game, G = 47)

| Contrast | Mean diff (nats) | Bootstrap p | Bootstrap 95% CI | CR p |
|---|---|---|---|---|
| Power − proportional | +0.00057 | 0.873 | [−0.0058, +0.0068] | 0.860 |
| Prelec − proportional | −0.00152 | 0.158 | [−0.0036, +0.0006] | 0.171 |
| Power − Prelec | +0.00209 | 0.379 | [−0.0026, +0.0067] | 0.380 |

## Per-stat log-loss (ladder panel)

| Stat | n | LL prop | LL Power | LL Prelec | Power − prop | Prelec − prop |
|---|---|---|---|---|---|---|
| pass_yds | 506 | 0.4152 | 0.4073 | 0.4119 | −0.00794 | −0.00336 |
| rec_yds | 2,139 | 0.4420 | 0.4457 | 0.4414 | **+0.00378** | −0.00055 |
| receptions | 1,320 | 0.3810 | 0.3804 | 0.3781 | −0.00065 | −0.00288 |
| rush_yds | 1,165 | 0.4371 | 0.4369 | 0.4362 | −0.00019 | −0.00097 |
| pass_tds (record only, out of scope) | 7 | 0.5854 | 0.5787 | 0.5830 | −0.00671 | −0.00238 |

Per-stat guardrail (no continuous stat with n ≥ 50 degraded by more than +0.003 nats vs proportional): **Prelec passes; Power fails** (rec_yds +0.00378).

## Bar-by-bar judgment

**Adjusted Bar 2 at quote level** (overall ECE ≤ ECE_prop − 0.005 = 0.0204; tail ECE ≤ 0.020; tail ECE ≤ ECE_tail,prop − 0.010 = 0.0147; tail signed bias ≥ −0.015):

| Prong | Power | Prelec |
|---|---|---|
| Overall ECE | 0.0226 FAIL | 0.0153 PASS |
| Tail ECE ≤ 0.020 | 0.0114 PASS | 0.0116 PASS |
| Tail ECE vs proportional − 0.010 | 0.0114 PASS | 0.0116 PASS |
| Tail signed bias ≥ −0.015 | +0.0114 PASS | −0.0116 PASS |
| **Bar 2 verdict** | **FAIL** | **PASS** |

**Selection gates (amended):** a candidate must also show game-clustered ΔLL < 0 at bootstrap p < 0.05 vs proportional. Power: ΔLL +0.00057, p = 0.873 — FAIL. Prelec: ΔLL −0.00152, p = 0.158 — FAIL. Neither candidate clears its own gates, so there is no selection and the head-to-head does not decide anything (for the record it favors Prelec nominally, +0.00209 for Power − Prelec, p = 0.379).

**Bar 3(a) (no phantom longshot EV), for the record:** both candidates pass both bands on this panel (Power +0.0240 / +0.0247; Prelec −0.0050 / +0.0123, all ≥ −0.015). Bar 3(b) shadow CLV parity applies only after a promotion; there is none.

**Admissibility (not a selection gate):** n = 5,137 skewed quotes clears the 1,000 floor; the 35-game-date condition fails at 12 dates. LOO gate (unified): 37 skewed LOO units (≥2 books) across 8 eval dates — 18 units at ≥3 books across 6 dates — against 250 units across ≥15 dates: unmet by a wide margin; the multi-book consensus path stays gated.

## Method and deviations

- Script: `scripts/res06_bakeoff_rerun.py` in worktree `~/workspace/mlb-betting-prelec` — a copy of the Nov 14 `res06_bakeoff.py` with exactly three changes: eval end moved to 2026-11-24, output files renamed (`bakeoff_results_rerun.json`, `bakeoff_eval_rows_rerun.parquet` in `~/workspace/beezy/prelec-spike-data/`), and the decision rule replaced with the Nov 18 amended selection rule (each candidate on its own gates + head-to-head; 35 dates reported as admissibility only). Candidates, panel construction, skew mask, clustered inference (10,000-resample block bootstrap, same seed, CR1 cross-check), and all bars are unchanged. Panels and outcomes were rebuilt with the spike's own stages (`res06_prelec_spike.py fetch / panels / outcomes`); the Nov 14 data files are backed up under the goal's hidden_files/backup-nov14/.
- All numbers in this record come from the actual rerun output (`bakeoff_results_rerun.json`), cross-checked against the script's printed diagnostics and the self-check against the spike's saved rows.
- Scope held: NFL continuous-stat ladders only, as ruled. NBA/NHL ladder snapshots in the Nov 13–24 bank were not added to the panel — the ruling's bake-off panel is the frozen NFL skewed ladder panel, and analogous NBA/NHL ladders enter only at promotion scope once verified. No routing, monitor, or production change was built.
