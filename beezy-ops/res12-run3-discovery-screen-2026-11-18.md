# RES-12 Run 3: Discovery screen mask/devig wiring fix + real run

Nov 18, 2026. Branch `res12/run3-screen-mask-devig` in `~/workspace/mlb-betting-fixes` (from post-merge main, HEAD 9b87df7). Not pushed, no PR, per the run's fences.

## Plain-language outcome

The discovery screen's paperwork said it cleaned the market price with a Power devig and ran every row through the capability mask before judging it. The code did neither: it trusted whatever probabilities it was handed. That wiring is now real, and the screen was run on the same banked Action Network data the earlier RES-09 scan used.

On that data, exactly one market clears the screen's entry floors (at least 1,000 settled bets across at least 40 game dates with at least 4 books quoting both sides): NHL shots on goal. The screen labels it "consensus outlier only," not an active model candidate. The model's own weight looks large but is not statistically reliable, the blended forecast does not beat the market on accuracy, and its calibration is far off the allowed limit. The label it did get rests on a market-outlier return figure built from two control bets, so it should not be treated as a finding. Every other market falls short of the entry floors, most by hundreds of rows. No market is an active candidate. Nothing here changes any live decision; the next real input is more banked data, not a different verdict on this panel.

## The fix

File changed: `scripts/discovery_screen_res12.py` only (plus tests). New `prepare_inputs()` runs inside `evaluate_cell_pipeline()`, after the eligibility check and before the walk-forward split, so eligibility is still judged on settled input rows and the blend is fit and scored only on rows that survive preparation. `classify_cell` and every classification threshold are unchanged.

What was wired:

1. **Power devig** (`_devig_consensus`). Where a row carries raw two-sided book prices, the consensus fair probability is recomputed with `mlb_core.odds.utils.devig_two_way(..., method="log")` and replaces the supplied `p_cons`. Recognised price pairs, in precedence order: American odds (`odds_over/odds_under`, `over_odds/under_odds`, `american_over/american_under`), decimal prices (`dec_over/dec_under`, `over_dec/under_dec`, and the RES-09 panel's median-book `med_over_dec/med_under_dec`), then vig-inclusive implied probabilities (`imp_over/imp_under`, `q_over/q_under`). A three-way implied triple plus a `cons_leg` column is devigged with `devig_three_way(..., method="power")`. Rows with no usable price pair keep their supplied `p_cons` and are counted (`n_devig_missing`); on this run's input every row carried median-book prices, so devig applied to 5,400 of 5,400 rows. The original value is preserved in `p_cons_supplied`. Measured effect of switching the median book from proportional to Power devig: mean absolute shift 0.49pp, max 3.58pp.
2. **Capability mask** (`ev/capability_mask.apply_capability_mask`, per row). Called with the devigged consensus as `q_book`, league/stat passed through, `main_line = line` (screen inputs are main-line props; no alt-line flag exists in the input, so the archetype gate's alt test is false by construction), dispersion forwarded when present, and any feature columns the input carries forwarded by name. `p_peer_med` is forwarded only when the input has that column: passing the consensus as its own peer median would fail the damper's corroboration lock on every row by construction. Stage 1 (empirical ceiling) only fires when the input carries a `history_values` column; this tabular input does not, so the ceiling is inert on this run and is documented as such in the code.
3. **Routing treatment** (documented in the code header): `ROUTE_TO_NO_TAKER` rows are excluded from the blend fit and evaluation entirely. That is the treatment that matches the mask's semantics, because for Stage 2 routes the mask returns the model probability unchanged, so substituting the masked value would still let the raw pop contribute. `CONSENSUS_OUTLIER_ONLY` and `SGP_PROXY_ONLY` rows keep the row but have their model pop zeroed (effective model probability = consensus), matching the mask's "direct model edge clamped / standalone bet blocked" language. `OVER_ELIGIBLE` rows use `CapabilityDecision.p_lambda` (damper-adjusted where Stage 3 fired) as the model input.
4. **Auditability**: results now carry `n_devigged`, `n_devig_missing`, `n_mask_excluded`, `n_after_mask`, and per-route counts; a new `cell_diagnostics()` (plus a `--diagnostics` CLI flag) reports rows/dates/books against the floors for all cells, including ineligible ones. The synthetic fixture now carries median-book decimal prices so `--synthetic` exercises the devig path end to end.

Diff summary: `git diff --stat` against main: `scripts/discovery_screen_res12.py` +301/-3, `tests/test_sgp_and_waterfall.py` +62/-0 (363 insertions, 3 deletions total). Key hunks: repo-root `sys.path` insert and the two imports; the `_devig_consensus` / `prepare_inputs` / `cell_diagnostics` block (~200 lines including the treatment documentation); the `prepare_inputs` call and prep stats in `evaluate_cell_pipeline`'s return; audit fields in `run_discovery_screen`'s result rows; synthetic prices; `--diagnostics` in `main()`.

## Tests

- Screen's own tests: `tests/test_sgp_and_waterfall.py` (holds the RES-12 screen tests), `tests/test_discovery_screen.py` (RES-09 screen), `tests/test_capability_mask.py`: **34 passed, 0 failed**, including 3 new tests (Power devig replaces the supplied consensus where prices exist and is counted where they do not; NO_TAKER exclusion plus SGP pop-zeroing; diagnostics shortfalls).
- `python scripts/discovery_screen_res12.py --synthetic` runs end to end. Its two fixture cells classify INACTIVE (NBA points, c -0.057) and CONSENSUS_OUTLIER_ONLY (NFL rush_yds, c 0.561, synthetic data, labeled as such). For reference, the pre-fix code on the same fixture produced c -0.042 and 0.640 with the same two labels: the wiring moves the synthetic numbers only slightly, as expected, because the fixture's prices were built from its own consensus.
- Not run as part of this verdict: the wider suite's known environment failures (missing sqlalchemy in the venv: `test_odds_math` TestExposureCap, `test_threshold_bets`, `test_contest_sgp` collection) are pre-existing on main and untouched by this change, per the run brief.

## Input lineage

Built by `~/workspace/beezy/res12-run-outputs/run3/build_input.py`, reusing the RES-09 lineage and its own code (`scripts/discovery_screen.py`: `build_panel`, `settle`, `trailing_features`, `walk_forward`, `score_cell`) rather than re-implementing it:

- Odds: Action Network backfill, bucket `Odds/actionnetwork_{league}/{market}/*.parquet`, read from the RES-09 run's local cache `~/workspace/beezy/p8-screen-cache/an` (identical partitions). Real books only, two-sided at the modal line, at least 4 books.
- Outcomes: banked masters from the same cache (NBA/NHL box-score masters, nflverse player stats plus schedules, MLB Statcast plate-appearance master plus the stolen-base box-score master), settled fail-closed exactly as RES-09 did.
- One input row = one RES-09 out-of-sample row: `p_cons` = the panel's market probability as supplied (proportional devig of the median book; the fixed screen re-devigs it from the raw median-book decimal prices carried on the same row), `p_model` = the RES-09 walk-forward model probability (`p_sig`), `outcome` = settled over indicator. Per-row return columns are the RES-09 best-price selections at its 5pp disagreement trigger (model selection vs the no-model line-shopping control on the same row; blank = no bet). `roi_lambda_t0` is set equal to the close return: AN boards are closing snapshots with no intraday path, so no separate first-passage return exists on this panel (this avoids the screen code's default of assuming close + 1pp). `p4_roi` is the cell's RES-09 control best-price ROI, constant per cell.
- Verification that the lineage reproduced: per-cell settled and out-of-sample counts match the RES-09 first scan exactly (NBA points 1,095 settled / 733 out-of-sample; NHL shots on goal 2,105 / 1,261; total settled across all mapped cells 10,624, the RES-09 total).
- Input file: `~/workspace/beezy/res12-run-outputs/run3/res12_input.csv`, 5,400 rows, 13 cells with out-of-sample rows (NBA 3,689 rows, game dates 2025-12-19 to 2026-11-16; NHL 1,634 rows, 2025-12-15 to 2026-11-14; MLB 77 rows, 2025-03-31 to 2026-04-27). NFL produced no input rows: its AN backfill is the known void harvest (48 settled rows total across all markets, zero surviving the walk-forward), and 16 further cells across leagues have no outcome mapping by construction. Full per-cell build counts: `build_diagnostics.json` in the same folder.

## Classification results (real run)

Eligible cells (floors: at least 1,000 rows, at least 40 dates, at least 4 books):

| Cell | Status | c_stat | t | ΔLL | ECE | ΔROI | p4_roi | Rows | Dates | Devigged | Mask-excluded | After mask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nhl / shots_on_goal | CONSENSUS_OUTLIER_ONLY | 0.567 | 0.40 | +0.00195 | 0.1186 | +0.837 | +0.090 | 1,261 | 86 | 1,261 | 112 | 1,149 |

No cell classified MODEL_CONFLUENCE_ACTIVE, so the ranked ACTIVE shortlist is empty.

Reading the one eligible cell honestly:

- It fails four of the five confluence tests: t 0.40 (needs at least 2.0), ΔLL +0.00195 (needs below 0), ECE 0.1186 (needs at most 0.015), and the c of 0.567 is therefore clamped to an effective 0.0. Only the ΔROI test passes, and it should not be relied on: in the screen's test split the model arm placed 34 bets averaging -16.3% and the control arm placed exactly 1 bet, which lost, so the +83.7pp "delta" is one losing control bet, not an edge. Both arms lost money in the split.
- The CONSENSUS_OUTLIER_ONLY label comes from `p4_roi` +9.0%, which is the RES-09 control (no-model line-shopping) return on the full out-of-sample panel, computed on **2 control bets**. That is the same starved-control problem the RES-09 memo flagged on this panel. The label is what the screen's registered rules produce; it is not decision-grade evidence of a consensus-outlier opportunity.
- Mask behaviour on this cell: 112 of 1,261 rows (8.9%) routed ROUTE_TO_NO_TAKER (the NHL shots-on-goal archetype gate: lines at or above 3.5 without the ice-time surplus feature, which this input does not carry) and were excluded; the remaining 1,149 were OVER_ELIGIBLE.

Ineligible cells (diagnostics only, not classifications; floors are 1,000 rows / 40 dates / 4 books, and every cell below already meets the books floor at a minimum of 4):

| Cell | Rows | Shortfall | Dates | Shortfall | Mask routing on the cell's rows |
|---|---|---|---|---|---|
| nba / threes | 887 | 113 rows | 81 | none | 885 OVER_ELIGIBLE, 2 NO_TAKER |
| nba / rebounds | 881 | 119 rows | 81 | none | 879 OVER_ELIGIBLE, 2 NO_TAKER |
| nba / points | 733 | 267 rows | 83 | none | 684 OVER_ELIGIBLE, 49 NO_TAKER |
| nba / assists | 611 | 389 rows | 80 | none | 611 SGP_PROXY_ONLY (pop zeroed) |
| nba / pra | 208 | 792 rows | 46 | none | 208 SGP_PROXY_ONLY |
| nba / pr | 206 | 794 rows | 46 | none | 206 SGP_PROXY_ONLY |
| nhl / points | 201 | 799 rows | 12 | 28 dates | 190 OVER_ELIGIBLE, 6 SGP_PROXY_ONLY, 5 NO_TAKER |
| nba / pa | 163 | 837 rows | 44 | none | 163 SGP_PROXY_ONLY |
| nhl / assists | 148 | 852 rows | 10 | 30 dates | 141 OVER_ELIGIBLE, 7 NO_TAKER |
| mlb / singles | 50 | 950 rows | 4 | 36 dates | 50 OVER_ELIGIBLE |
| mlb / doubles | 27 | 973 rows | 6 | 34 dates | 27 OVER_ELIGIBLE |
| nhl / saves | 24 | 976 rows | 15 | 25 dates | 24 NO_TAKER (starter-confirmation features absent, mask fail-closed) |

What is missing, precisely: the binding shortage is out-of-sample rows at the 4-book common-line gate, the same constraint RES-09 found. The closest cells are NBA threes (113 rows short) and NBA rebounds (119 rows short); both already clear the date floor. Nothing about the mask or devig wiring changes that arithmetic: the wiring changed the eligible cell's numbers modestly (devig shift under 0.5pp on average) and removed its NO_TAKER rows, but the eligible set is decided by the banked panel's book depth. Cells with no input rows at all (all NFL markets, most MLB markets, and the no-outcome-mapping markets) are itemised in `build_diagnostics.json`.

## Outputs

All under `~/workspace/beezy/res12-run-outputs/run3/`:

- [res12_input.csv](sandbox://workspace/beezy/res12-run-outputs/run3/res12_input.csv): the 5,400-row input exactly as fed to the screen.
- [build_input.py](sandbox://workspace/beezy/res12-run-outputs/run3/build_input.py): the builder (the input recipe, executable).
- [build_diagnostics.json](sandbox://workspace/beezy/res12-run-outputs/run3/build_diagnostics.json): per-cell panel/settle/out-of-sample counts for every mapped and unmapped cell.
- [screen_results.json](sandbox://workspace/beezy/res12-run-outputs/run3/screen_results.json) and [screen_results.csv](sandbox://workspace/beezy/res12-run-outputs/run3/screen_results.csv): the raw screen output.
- [screen_run_stdout.txt](sandbox://workspace/beezy/res12-run-outputs/run3/screen_run_stdout.txt): the CLI run's full stdout, diagnostics included.
- [prepare_stats_by_cell.json](sandbox://workspace/beezy/res12-run-outputs/run3/prepare_stats_by_cell.json): devig and mask-routing counts for every input cell.

Branch: `res12/run3-screen-mask-devig` (uncommitted working tree in `~/workspace/mlb-betting-fixes`, not pushed, no PR). No live path, scheduler, or deployment was touched; banked data was read only.
