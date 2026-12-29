# B4: MOD-35 ECE function audit and p_v2 provenance

Date: Dec 28, 2026. Worker: Sonnet fleet, Item B4. Branch: beezy-ops/sonnet-fleet-b4-mod35-ece, based on origin/beezy-ops/reference-docs-2026-12-27 (sha 30553be01713b11a959d056f33067682fb0b823d). `git fetch origin` succeeded. Fix branch audited: origin/beezy-ops/mod48-ece-function-fix at 7434551f2c1863254deb92dae8b50a85443329ab.

Registry work item: MOD-35 (mod-nhl-sog-v2-refinement-2), Dec 28 Neon ruling Q2 and "p_v2 fit provenance check (READ FIRST item 7)" in beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md.

## 0. Premise flags (read first)

1. **The fix branch does not contain the forward SOG ECE function.** beezy-ops/mod48-ece-function-fix is one commit that patches exactly three files: `beezy-ops/mod03e/code/step2_core_model.py`, `beezy-ops/mod-tps-v1/code/grade_tps.py`, `beezy-ops/mod-tps-v1/code/build_first_basket.py`, plus a new regression test for mod03e. None is NHL SOG code. The code that actually grades the Feb 28 SOG read (the v5 grade script, `sog_v5_model.py`, MOD-35 `shadow_run.py`) is not on git. The only SOG forward code on git, `beezy-ops/nhl-sog-prospective-bank/code/prospective_bank.py`, computes bias only (function `compute_slices`); it has no ECE at all. So "verify the forward ECE implementation" can only be done on git as: the functions on git that share the definition, not the grading script itself. The v5 BUILD-REPORT Section 6.4 names the helper module only as `frame.` (`frame.cluster_boot_mean`), and the run-card docstring points at a different file, `nhl-sog-borrow-lab/code/frame.py`, which is also not on git. UNPROVEN which `frame.py` the grade imports.
2. **The fix is not merged anywhere we can see.** `git merge-base --is-ancestor 7434551f origin/main` is false, and it is not an ancestor of the docs branch. The docs lineage (and main) still carry the 10x-deflated "mean instead of sum" ECE in the same three files. The MOD-48 registry row says the repo PR is "pending Luc's connector approval". Verified live below: on the docs lineage the function returns exactly 1/10 of the right value.
3. **The banked slate verification the item asks for cannot be run on this Mac.** There is no banked frame here (no ~/workspace/beezy). I used synthetic inputs, one sized to the first banked MOD-35 slate (n = 281). A real-slate run sheet is in section 5.
4. **p_v2 has no single answer on git.** See section 3. Short version: the same prospective bank carries two different "v2" columns, one from the 141,855 fit and one from the 141,963 fit, and the shadow bank's p_v2 source code is off git.

## 1. Plain-language result

**Part 1 (ECE function): MATCH on the core definition, with three gaps that move numbers.** The fixed function on the fix branch, and six other equal-frequency ECE copies on git, all compute the locked Section 6.4 quantity (sum over 10 equal-frequency bins of n_k/n times the absolute gap between mean outcome and mean p). On a worked example with a hand-computed answer of 0.06, all of them return 0.060000000000, and so do two independent pure-python implementations I wrote. The pre-fix function on the docs lineage returns 0.006, which is the 10x defect, confirmed live.

The locked text leaves three things open, and they change the number:

- **Bin sizes when n is not a multiple of 10.** At n = 281 the two common conventions give 0.0377 vs 0.0349 on the same rows. Mean absolute difference is 0.0059 at n = 281, 0.0010 at n = 1,732, 0.0005 to 0.0007 at n near 3,000 (worst case 0.0019 to 0.0026). Zero when n is a multiple of 10.
- **Tied p values.** This matters for MOD-35, whose p_ref comes from a 462-threshold isotonic map (heavy ties). Three of the on-git functions (including the fixed mod03e one) sort and slice, so tied rows are split across bins in an order that depends on row order. On the same rows in a different order, ECE moved between 0.0138 and 0.0171 (spread 0.0033, a bit more than the ruling's own +0.003 regression ceiling). The other four functions (including `frame.ece`) bin by quantile edges, are order-independent, but make unequal bins when ties straddle an edge.
- **Empty input.** Three copies return 0.0 on n = 0 (reads as perfect calibration), two return NaN, two raise. NaN inputs propagate as NaN in all (loud, fine).

Also found: two on-git functions are not the locked definition at all (equal-width bins in `bakeoff-outputs/code/score.py`; a drop to 5 bins when n < 400 in `goalie-diagnostic/run_goalie_diagnostic.py`, which would hit every single-slate read). They are negative controls here, not used by the forward read as far as git shows.

**Part 2 (p_v2 fit): cannot be settled from git. What git settles is that both fits exist and feed different bank columns.** In `nhl-sog-prospective-bank`, `p_over_v2_frozen` comes from the v5 frozen params (n = 141,855) and `p_over_served` comes from the daily card's own refit (n logged per slate, 141,963 at stand-up). The MOD-35 shadow bank's `p_v2` column has its source in `shadow_run.py`, which is off git; registry text points to the 141,855 fit, but that is an inference. The settling evidence exists on the VM (per-slate manifest `model.served.fit_n`); exact read-only commands are in section 5.

**Decision needed (not a ruling, for Luc/parent):** (a) merge or otherwise land the fix branch so the docs lineage and main stop carrying the 10x copy; (b) write down, before Jan 18, the bin-size and tie convention and which function the Feb 28 grade imports, with its hash, for all three arms; (c) name which bank column is "p_v2" for the three-way read.

## 2. Part 1 detail: what was read and tested

### 2.1 The locked definition (quoted)

v5 BUILD-REPORT Section 6.4 (`beezy-ops/nhl-sog-v5/BUILD-REPORT.md` line 117): "ECE (10 equal-frequency bins on p, count-weighted mean absolute bin gap)". The ruling Q2 formula: ECE = sum_{k=1..10} (n_k / n) |mean(y_k) - mean(p_k)| with 10 equal-frequency (quantile) bins on p. Sum form confirmed; the phrase "mean absolute bin gap" in 6.4 is ambiguous on its own ("mean" could be read as the arithmetic mean of ten terms, which is exactly the defect), the ruling's formula removes the ambiguity.

### 2.2 Implementations read (source taken from git, extracted with ast, no host imports)

| Label | File (ref) | Binning | Sum or mean | Verdict vs locked def |
|---|---|---|---|---|
| mod03e FIXED | beezy-ops/mod03e/code/step2_core_model.py (fix branch) | argsort + np.array_split | sum | matches; ties order-dependent |
| mod03e PRE-FIX | same file (docs lineage, line 276) | same | **mean (10x low)** | DEFECT |
| mod-tps-v1 grade_tps.py / build_first_basket.py | inline copies (docs lineage lines 52 / 239) | same | **mean (10x low)** | DEFECT on docs lineage; fixed on fix branch (diff read, not executed: inline inside larger functions) |
| engine-build `ece_equal_mass` | beezy-ops/engine-build/code/common.py | argsort + array_split | sum | matches; ties order-dependent |
| mod-ast-3pm-v2 `ece_eqmass` (same function name also in mod-blk-v1/v2, mod-stl, mod-tov, mod-nhl-blk; body read for mod-blk-v1 only) | beezy-ops/mod-ast-3pm-v2/build_refits.py | argsort + floor edges | sum | matches; different size convention |
| frame.ece | beezy-ops/backtest-frame/frame.py line 122 (res07-work/frame.py has the same logic, docstring differs) | np.quantile edges + np.digitize | sum | matches; ties never split |
| mod-reb-v2, cbb-props-v3 | fit_grade.py / build_model.py | quantile edges + digitize | sum | matches |
| bakeoff score.ece | beezy-ops/bakeoff-outputs/code/score.py | equal-width | sum | NOT locked def |
| goalie-diagnostic ece | run_goalie_diagnostic.py | 5 bins if n < 400 | sum | NOT locked def at small n |
| mod-per-v1 ece | build.py | quantile edges, (lo,hi] | sum | matches on the two worked cases only (0.06 and 0.0377 at n = 281); not tested further |

Not executed (read only): gl-wave3 `ece_score` (sum, quantile+digitize), and the other same-named eqmass copies listed above.

### 2.3 Worked example computed two ways

Example 1 (hand-checkable): n = 100, ten bins of 10 rows. Bin k has center p = .05, .15, ..., .95 (with symmetric jitter of mean zero inside each bin) and ones counts 0,1,2,2,4,6,6,8,9,10. Gaps: 0.05 in nine bins, 0.15 in one. Hand value: (9 x 0.05 + 0.15) x 0.1 = 0.06.

Results (`audit_output.txt` section B): all seven locked-compatible functions, both pure-python references and the three bin conventions: 0.060000000000. Mean-form copy: 0.006000000000.

Example 2 (slate-sized, synthetic, n = 281, seed 1, p ~ Beta(4,5), y ~ Bernoulli(p)): independent references give 0.037736838 (array_split sizes) and 0.034852577 (floor edges and quantile-digitize). Each on-git function equals the reference for its own convention to 1e-12 (test `test_each_family_matches_its_own_independent_reference`, also at n = 1,732 and 3,007). Fixed mod03e: 0.037736838. frame.ece: 0.034852577. Pre-fix: 0.003773684.

Agreement precision: 1e-12 per convention; the cross-convention gap is the finding above, not an error.

### 2.4 Tie sensitivity (n = 3,000, 462 levels, calibrated)

Averaged over 20 draws there is no systematic bias between families (0.02018 rank family vs 0.02000 digitize). The problem is per-draw noise from row order: on one fixed draw with 40 random row permutations the rank-slicing family ranged 0.013802 to 0.017136 and the quantile family was constant at 0.015795. Extreme case, all p = 0.2 with 30 ones and 70 zeros (true ECE = |bias| = 0.10): quantile family returns 0.10; array_split/floor family returns 0.32. The registry says the p_ref map has 462 thresholds, so p_ref can take at most that many distinct values and ties will be heavy; how heavy on real rows is not checkable here.

### 2.5 Scale sanity of recorded values

Perfectly calibrated synthetic model (p ~ Beta(4,5), illustrative, NOT the SOG p distribution), sum form: mean ECE 0.0283 at n = 1,732 (5th to 95th percentile 0.018 to 0.039), 0.0212 at n = 3,000 (0.0136 to 0.0305), 0.0098 at n = 15,515. Consequences, labeled as illustration: (i) the recorded forward values 0.0291 vs 0.0247 at n = 1,732 are on the sum scale and inside pure noise, consistent with the ruling's yellow-warning call; a 10x-deflated copy would have printed about 0.003 for a calibrated model, and the true ECE implied by 0.0247 would be an absurd 0.247, so the recorded MOD-35 forward and G3 (0.013804 vs 0.019738 at n = 15,515) values were not produced by the deflated copy (consistent, not proof: the actual script is off git). (ii) At n = 3,000 a perfectly calibrated model with this p spread lands above the 0.030 guardrail about 5 percent of the time, so the bar has little headroom over noise at the minimum floor. Distribution-dependent; recheck with real p.

### 2.6 Tests

`beezy-docs/fleet-2026-12-28/B4-ece-audit/test_ece_audit.py`: 40 tests pass (`/Users/lmaynor/mlb-betting/.venv/bin/python -m pytest -q test_ece_audit.py`, 5.4 s). Output of the full audit: `audit_output.txt` in the same directory, deterministic (seeded; a rerun is identical). Helpers: `ece_audit.py`, `run_audit.py`. No production code changed.

## 3. Part 2 detail: p_v2 provenance

### 3.1 The three fits in the registry and code

| Fit | n | Cutoff | level | alpha | Source |
|---|---|---|---|---|---|
| v5 frozen base (RES-39 served fit) | 141,855 | date < 2026-09-30 | 1.00000227 | 0.06183277 | `beezy-ops/nhl-sog-lineup-diagnostic/outputs/diagnostic_results.json` lines 13-16 (`fit_before` "2026-09-30", `n_fit_rows` 141855); v5 BUILD-REPORT line 27 "matches the diagnostic's recorded fit exactly" |
| Card-served (RES-47) | 141,963 | `box.date < "2026-10-01"` | 1.000003 | 0.061779 | n, level, alpha as stated in the RES-47 registry row; cutoff literal at `beezy-ops/sog-book-channel/code/run_card.py` line 1921; `served_fit_n` set at line 1926 |
| MOD-35 own forward fit | 141,855 | pre-2026-09-30 | 0.999992 | 0.061600 | MOD-35 registry row ("identical count to v5's frozen base fit") |

The 141,855 vs 141,963 gap is 108 rows. Two things on git are consistent with it: the cutoffs differ by one day (`< 2026-09-30` vs `< 2026-10-01`, so the card fit includes any 2026-09-30 rows), and the card frame builder is a separate implementation (`build_frame` in run_card.py) from the v5 frame. Which of the two explains the 108 rows is UNPROVEN: it needs a row count by date from the box master. The run_card docstring calls its fit "the stack's forward convention, cf. MOD-35 / SOG-v5 base fit", i.e. it was meant to match, and the registry shows it does not match exactly (n, level and alpha all differ). Note also MOD-35 shares n with v5 but has different level and alpha; why is not on git.

### 3.2 What each bank column is (from code)

In `prospective_bank.py` (docs lineage):
- `p_over_served`: the card's own probability (line 194 renames `p_over` to `p_over_served`), from the fit at run_card.py line 1921. Per-slate manifest records `model.served.fit_n`, level, alpha (lines 417-419, 469-472).
- `p_over_v2_frozen`: `v5.score(g5, params, [0.0] * len(beta))` at line 369, using `V5_DIR/model_params.json` whose sha256 field must equal the Dec 2 freeze hash (`V5_FREEZE_SHA`, lines 46-47, check at 344). This is the 141,855 fit, main-line rows only. Registry (MOD-24 row, Dec 18 prospective-bank step note) says the same: banks "BOTH frozen arms ... sog_v5_model.score with beta_role = 0 and with the frozen role_layer beta".
- `ARMS = {"served": "p_over_served", "v2_frozen": "p_over_v2_frozen", "v5_frozen": "p_over_v5_frozen"}` (line 577). There is no column called p_v2.

For the MOD-35 shadow bank (`p_v2 / p_v5 / p_ref side by side`, MOD-35 row): the writer `shadow_run.py` is off git. Registry text says "machinery imported read-only" from v5 and "all three arms recomputed inline from the two params files match the bank exactly". Two params files (v5's and MOD-35's) and three arms implies p_v2 is v5's beta = 0 arm, i.e. the 141,855 fit. This is an inference from row text, UNPROVEN until shadow_run.py or a banked slate is read.

### 3.3 Verdict

- Shadow bank p_v2: probably the 141,855 fit (UNPROVEN, inference above).
- Prospective bank: both fits are present, as different columns. If the Feb 28 comparison takes "p_v2" from `p_over_served` it is the 141,963 fit; from `p_over_v2_frozen` it is 141,855. The ruling's sentence that consolidating into the prospective bank "guarantees p_ref is graded against the exact served p_v2" holds only if the three-way read names `p_over_served` as p_v2, and then v5 (which is anchored to the 141,855 base fit by its own freeze) is being compared on a different v2 base than p_ref's v2. That pairing issue is the real risk, regardless of which n populates a column.
- Evidence that settles it exists on the VM: per-slate `*.manifest.json` (`model.served.fit_n`, `v5_params_matches_freeze`) and `shadow_run.py`. It does not exist on git. A permanent fix is to add one column or manifest field that names the fit n and params hash for every arm labelled p_v2.

## 4. What was NOT done

- No real banked slate scored (no data on this Mac).
- The v5 grade script, `sog_v5_model.py`, `shadow_run.py`, `nhl-sog-borrow-lab/code/frame.py`: not on git, not read. The Astra MOD-48 round-2 ruling is said (MOD-48 registry row) to contain "the exact metric/binning/tie-break/implementation-freeze clause text"; that file is not on git, so I could not check whether it settles the open conventions or whether it applies to SOG.
- No code changed, nothing merged or deployed, no registry edit.

## 5. Run sheet for the VM or desktop (read only)

Part 1, real slate (paths from `prospective_bank.py`; adjust to the shadow bank root for MOD-35):
1. In the v5 grade script and `shadow_run.py`, find the ECE function that is imported; record its file and `sha256sum`. Confirm it is the sum form and which convention it uses (array_split sizes, floor edges, or quantile-digitize).
2. Score one settled slate from `/home/hatch/workspace/beezy/nhl-sog-prospective-bank/slates/<date>.parquet` joined to `outcomes/<date>.parquet` (rows `is_main_line`, y = sog > line) with that function and with `frame.ece` from `beezy-ops/backtest-frame/frame.py` for each of p_over_v2_frozen, p_over_v5_frozen, p_over_served, and for p_ref from the shadow bank. Agreement should be exact when n is a multiple of 10 and the p values are untied.
3. Report the number of distinct p_ref values and the largest tied group. If ties are heavy, rerun the rank-slicing function on 20 shuffled row orders and report the spread.
Part 2:
1. `for f in /home/hatch/workspace/beezy/nhl-sog-prospective-bank/slates/*.manifest.json; do python3 -c "import json,sys; m=json.load(open(sys.argv[1])); s=m['model']['served']; print(sys.argv[1], s['fit_n'], s['level'], s['alpha'], m['model']['v5_params_matches_freeze'])" "$f"; done`
2. In `shadow_run.py` find where p_v2 is set and whether it calls `sog_v5_model.score(..., [0.0]*len(beta))`.
3. With run_card's `build_frame`, count box rows with date < 2026-09-30 and date < 2026-10-01, and rows dated exactly 2026-09-30. If the difference is 108, the cutoff explains the gap.

## 6. Files

- `/Users/lmaynor/mlb-betting/.claude/worktrees/agent-a937ead933dcff110/beezy-docs/fleet-2026-12-28/B4-MOD35-ECE-REPORT.md` (this report)
- `.../B4-ece-audit/ece_audit.py`, `run_audit.py`, `test_ece_audit.py`, `audit_output.txt`
