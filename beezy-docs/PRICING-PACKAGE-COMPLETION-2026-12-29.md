# Pricing Package Completion — Anchored Props and PROT (Dec 29, 2026)

## Outcome in plain words

The two held halves of the Dec 27 Neon pricing package are built, verified, and live on S2 (OPS-226), completing Luc's Dec 28 order "Build the full Neon pricing package now." The game-market midpoint half shipped earlier tonight; this lane adds:

1. A serving generator for the three sanctioned prop models (MOD-REB-v2, MOD-AST-v2, MOD-3PM-v2), proven to reproduce the models' own Dec 2 grades to float precision.
2. A forward input builder that produces tonight's player-game input rows from the trunk machinery, proven to reproduce the trunk exactly on the last banked date.
3. The completed PROT class table: the missing bench 12–20 minute class is measured at 5.50 percent, under the ruling's 0.08 ceiling, so that class can now price.
4. The wiring into S2: plain prop legs price through the anchored construction (price_source `anchored_dist_prop`), PROT legs through the plain fair plus the class contingency (`prot_adjusted`), behind every standing gate unchanged.

No S2 term changed. OPS-223 and OPS-225 untouched. The hier_v1 board was never used as a model source. Money state is unchanged: 0 quotes sent lifetime, $0 moved. No live anchored or PROT price has been observed yet, because the warmed tape currently carries no Dec 29 keys while the witness folds the Dec 28 backlog (see Deployment).

Code: commit 84faab2b15bacdd1e9aaab1e2f8bba0705e9688d on beezy-ops/ops-223-mak02-nearfair-participation-live (Git Data API push, recreated SHA matched local exactly, ref read back). Suite: 451 → 480 passed.

## 1. Serving generator: verification against the grades

New package modules: `prop_models.py` (pure numpy/scipy functions over plain dicts; full PMFs per player-game), `prop_model_params.json` (parameters extracted from the Dec 2 artifacts by `build_prop_params.py`, with provenance), and `tests/test_prop_models.py` (7 tests). Verification script and full output: ~/workspace/beezy/prop-model-serving/verify_generators.py and verify_generators_output.txt.

| Family | Graded rows | Raw tail max abs err | Calibrated max abs err | Verdict |
|---|---|---|---|---|
| MOD-REB-v2 | 30,552 (15,517 priced 2024-25 + 15,035 fold2 2025-26) | 0.0 | 0.0 (also mu_y 0.0) | REPRODUCES EXACTLY |
| MOD-AST-v2 | 30,843 | 4.4e-16 | hinge 3.3e-16 (Beta map 2.2e-16; alpha_eff 5.6e-17) | REPRODUCES |
| MOD-3PM-v2 | 29,123 | 3.3e-16 | hinge 3.3e-16 (alpha_eff 1.1e-16) | REPRODUCES |

Join coverage for AST/3PM: 59,966 of 59,966 holdout rows matched to the joined input frame, no duplicate keys. PMF sanity (200 sampled rows per family, kmax 40): PMF sums to 1 within 2.2e-16 and the PMF tail at the graded line equals the tail function. An independent cross-check with the reference implementation (reb_row_builder.node_tensor/raw_probs/apply_platt vs prop_models on 8 sampled graded rows) gave a worst abs diff of 0.0.

Facts established by the verification, not assumed:

- The AST/3PM shipping location is the artifact's `mu_new`, produced by the 3-regime mixture with NO foul branch (max diff 0.0). The stored `mu_ship_noabs` is not the shipping location (max diff 5.3) and is not used.
- The 2026-27 rebounds chain link, fit by the model's own walk-forward chain procedure on 2025-26 fold2 rows, is alpha 0.020075, Platt (−0.0476, 0.2902), kappa 1.000026. Its Platt b of 0.290 sits just under the ruling's stated b ≈ 0.31–0.33 band, which describes the two graded links (0.310 and 0.328). The link is served as the model's own chain fit, and the difference is recorded here rather than silently substituted; the alternative (serving the 2025-26 link for 2026-27 games) would break the model's walk-forward design.
- The AST fitted parameters record an early-season anchor component (k_a = 5.0, marked adopted) that is NOT part of the graded probabilities (it was a separate post-grading ablation). It is not served. It needs its own graded artifact before it can be served; late December is about day 69 of the season, outside its 45-day early window, so holding it costs nothing in the current window.

Anchor-shift mechanics (per ruling Addendum (a), Method (i)): the calibrated tail function T(L) = Cal(P_raw(X > L)) is evaluated under a location scale s (node means for rebounds; rate_used for assists/threes; dispersion and alpha held fixed, per the ruling's "preserving dispersion/shape"), and s is solved by bisection so T_s(L_main) = P_mkt,devig exactly. All off-main strikes are read off T_s.

## 2. Forward inputs: the builder and its equivalence proof

The generator needs tonight's pre-game input rows; the trunk tables are retrospective and end at 2026-12-01. The builder (~/workspace/beezy/prop-model-serving/prop_forward.py) constructs the same rows forward from the same machinery: the stage-2 T1 walkforward (fitted halflife 25; second stage refit on the fit window, cross-checked against t1_metrics: hca and sigma_global diffs both 0.0), stage-3 T2 prediction formulas with the stored fit parameters (role_starter from the pre-game started-share EWM, halflife 8, strictly prior games; closing_five as top-5 priors minutes), REB terminal team/player states replayed from the banked archive, and priors_v2_final states (each player's state after their last banked game). Roster rule, explicit and journaled in the artifact: a player is rostered for a slate game when their latest banked team is one of the game's teams, a priors state exists, and their last banked game is within 45 days.

Proof (~/workspace/beezy/prop-model-serving/proof_output.txt), building 2026-12-01 inputs using only data from games strictly before that date, against the trunk's own rows for those games:

| Group | n | Max diff | Verdict |
|---|---|---|---|
| T1 (pace_g, regime weights, ot_regime_total) | 16 team-games | 2.2e-16 | REPRODUCES |
| T2 (all mixture columns, exp_minutes) | 159 players | 7.1e-15; role_starter and closing_five exact | REPRODUCES |
| REB inputs + calibrated tails | 159 players | inputs 2.2e-16; tails 1.1e-16 | REPRODUCES |
| AST/3PM inputs + hinge tails | 0 priced rows exist for 2026-12-01 | — | NO ROWS TO COMPARE on that date |
| AST/3PM supplemental, latest graded date 2026-06-13 | 34 joined rows, 34 graded | inputs 0.0 (exp_minutes 7.1e-15); p_hinge 2.2e-16 | REPRODUCES |

The AST/3PM gap is a property of the priced universe (it carries no 2026-12-01 rows), not of the builder: the AST/3PM forward row is composed of priors states (read directly from the trunk tables) and the forward T2 row (proven on Dec 1), and the full composition reproduced exactly on the latest date where graded rows exist.

Live artifact for Dec 29, 2026 (~/workspace/beezy/mak02-participation-s2/prop_serving/serving_2026-12-29.json): 9 games, 265 rostered players, all three family rows present for every rostered player, injuries feed fetched ok with 49 tagged players.

**Limitation, stated plainly:** the trunk states are as of Dec 1, so live model inputs are four weeks stale until the trunk top-up rerun (~/workspace/beezy/trunk-forward-extension/TOPUP.md) is run. The construction limits the damage: the distribution is re-anchored to tonight's live main line, so the model contributes shape, and the anchor divergence flag journals any player whose unshifted model probability sits more than 0.10 from the market at the main line. The artifact records states_asof per file, and the runner journals it on the serving row (not per leg; see §4 note).

## 3. PROT: class inputs and the completed P(C) table

Class inputs at decision time come from the generator's own machinery, carried on the serving artifact per player: starter class = forward T2 role_starter; minutes class = forward T2 exp_minutes banded 20plus / 12_20 / under12; injury/restriction tags = the ESPN injuries feed fetched at artifact build (a player is tagged when their status is Out, Doubtful, Questionable, or Day-To-Day, or a report comment mentions a minutes restriction; Probable alone is not a tag). If the injuries fetch fails, tags are null (unknown) and PROT legs fail closed while plain anchored legs still price.

Event C measurement. The recorded values' basis is not documented anywhere in the estate (searched: the consult pack, the fallback analysis, the build report, the package). I measured all four classes twice from the banked ESPN summaries (participation in periods 1–2 with no participation in periods 3+, boxscore starters counted as entering in the first half by definition):

- Realized-minutes classes (405 games): starter 0.96%, bench 20+ 0.00%, bench 12–20 0.17%, bench under 12 16.57%. This basis is wrong for pricing: a player who realizes 20+ minutes almost mechanically played after halftime, so the class is entangled with the event. The runner classifies by expected minutes, so the table must be on that basis.
- Decision-time classes (T2 role_starter and exp_minutes; 310 games, Oct 20–Dec 1, 2026, the trunk overlap window; 95 later ESPN games have no trunk rows; 194 ambiguous surname joins dropped): **starter 1.24% (n=2,662, 33 events); bench 20+ expected 1.61% (n=1,364, 22); bench 12–20 expected 5.50% (n=1,473, 81); bench under 12 expected 8.00% (n=987, 79).**

Served table (per class, the larger of the recorded value and the Dec 29 measurement — P(C) raises the PROT fair, so the larger value is the conservative direction):

| Class | Recorded | Measured Dec 29 | Served P(C) | Under 0.08 ceiling |
|---|---|---|---|---|
| Starter | 0.0160 | 0.0124 | **0.0160** | yes |
| Bench, expected 20+ min | 0.0288 | 0.0161 | **0.0288** | yes |
| Bench, expected 12–20 min | unmeasured | 0.0550 | **0.0550** | yes |
| Bench, expected under 12 min | 0.1543 | 0.0800 | **0.1543** | NO — never prices |

Caveats: the measurement is one partial season with a participation proxy that can only overstate C slightly (a player on the floor in the second half with zero recorded involvements would be missed); my recomputation runs below the recorded values on every shared class, so the max rule is doing real work, and the recorded basis should be documented if it is ever found. Scripts: ~/workspace/beezy/prop-model-serving/measure_pc.py and measure_pc_expected.py.

## 4. Wiring into S2

New module `prop_pricing.py`; additive tape accessors (`prop_identity`, `lines_for`, `player_names_for_key` — read-only, no keying behavior change); `anchored_dist_prop` and `prot_adjusted` added to CONSTRUCTED_PRICE_SOURCES in s2_decide.py (their standard — a 2+ valid two-sided book main-line anchor — is enforced at construction; the journal keeps the true anchor book count, never inflated); new defaulted S2LegInput fields journal automatically via the existing asdict path.

In `_build_leg_inputs_partial`, after the direct and midpoint attempts, a prop leg in a sanctioned family with a serving row is priced as follows: the main line is the tape line for that player and market with the most qualifying books (at least 2 required, standing per-leg staleness bound, standing inclusion rules); the anchored price is computed at the demanded strike; a one-book consensus at the demanded strike, when present, acts as the ruling's veto-only witness. PROT legs take the plain fair from a 3+ book direct consensus at the demanded strike when one exists, else from the anchored construction, then apply F·(1 + P(C)) under the ceiling and tag rules. Every priced leg journals price_source, anchor_line, anchor_p_mkt, anchor_p_model, anchor_scale, anchor_divergence, witness_p, and for PROT legs prot_p_c, prot_class, prot_minutes_class, prot_injury_tags, prot_base_source, so the Jan 20 read can separate this flow. Refusals after a serving-row hit (anchor_books, strike_distance, anchor_unreachable, tail_guard, witness_disagreement, prot_*) are journaled as prop_refusal on the partial leg; PROT refusals are also logged (a refused PROT leg builds no partial leg). The ruling's same-game PROT exclusion needs no new code: S2's standing cross-game gate already refuses every same-game basket.

Two honest edges: (a) a PROT leg whose plain twin has a direct 3+ book base still requires the anchored construction to succeed first, because the anchored result is computed before the base is chosen; this can over-refuse in a rare thick-market case and is fail-closed (it never misprices). (b) states_asof is carried on the serving row returned to the runner but is not a journaled leg field in this build; the artifact file itself records it, and the Dec 29 artifact's states are as of Dec 1.

## 5. Traced cases (all pass; script ~/workspace/beezy/prop-model-serving/verify_traced_cases.py, output traced_cases_output.txt)

- REB (graded row game 22500149, person 1629008, line 6.5, the row's own 2025-26 link): anchored to the artifact's own probability, solved scale 0.999999999 and price equals the graded p_model 0.463907677 exactly; anchored to the recorded market consensus, price equals p_cons 0.438095238 at the main line (scale 0.911911, divergence flag off).
- AST (Alperen Sengun, 2024-10-26, line 4.5): artifact anchor exact (p_hinge_new 0.441493121, scale ~1.0); market anchor equals p_cons 0.453467806 (scale 1.065172); off-line prices at 3.5 and 5.5 equal the shifted tail function.
- 3PM (Zach LaVine, 2024-10-25, line 2.5): artifact anchor exact (0.608019305); market anchor equals p_cons 0.522057350 (scale 0.765991; model-market gap 0.086, under the 0.10 divergence flag threshold, flag off as specified); off-line prices at 1.5 and 3.5 equal the shifted tail function.
- PROT (real trunk T2 rows, 2026-12-01): starter at plain fair 0.50 prices to 0.508 (under ceiling); bench 12–20 prices to 0.5275 (under ceiling); bench under 12 refused (prot_ceiling); unknown injury tags refused (prot_class_unknown); a Questionable tag refused (prot_injury_tag); a missing serving row refused (prot_class_missing). The runner-level missing-row refusal (leg stays unpriced, basket behaves as today) is covered by the package tests (test_runner_try_prop_pricing_anchored_and_prot, test_runner_prop_refusal_propagates_to_partial_leg).

Tests: targeted set 63 passed (prop_pricing, prop_models, pricing_construction, gates 32/43); full suite **480 passed** (451 baseline + 7 generator tests + 22 wiring tests), with the gates 32/43, freshness, and midpoint tests inside the count.

## 6. Deployment and live state

- Push: commit 84faab2b15bacdd1e9aaab1e2f8bba0705e9688d recreated through the Git Data API with exact SHA fidelity; the live branch ref read back at that SHA. Parent was ffc077dd (the midpoint commit), matching the remote tip before the push.
- Restart: the systemd unit was found wiped from /etc and the runner had stopped at about 06:47 UTC (its last journal counters), the failure mode the unit header documents from Dec 24 (canonical unit kept in the state dir for exactly this). Cause of the wipe itself is not established. Restored through the documented path: `s2_service_guard.py --ensure` → actions unit_installed, service_started. ops-226-runner active from 07:00:48 UTC, MainPID 4073, running the new code from the package tree.
- Live verification: runner_status.json mode armed, killed false, probe_pending false; decisions advancing 590,721 → 590,972 within the first minutes after restart; zero prop_serving_init_failed events (params and store loaded); no new exceptions (runner_error.log shows only the pre-existing intermittent ESPN IncompleteRead poll noise, also present before the restart).
- Not yet observed: any live anchored or PROT price. The warmed tape currently holds 9,401 keyed rows and none for 2026-12-29 — the witness is still folding the Dec 28 backlog — so no leg of any class can price on tonight's slate yet. This is the coverage state the midpoint deploy also reported, not a defect in this build. The S2 event-watch hook will alert on the first quote, first fill, or coverage change.

## 7. What remains held or open

- AST early-season anchor component: held (not in the graded artifact; needs its own graded artifact before serving). No effect in the current window.
- Trunk top-up: the live inputs' Dec 1 staleness is the main open item for this path. The rerun is documented (trunk-forward-extension/TOPUP.md) and was out of scope for this lane; once it runs, the same builder produces current-state artifacts with no code change. A nightly artifact build is likewise not yet scheduled; the Dec 29 artifact was built by hand in this lane, and a slate with no artifact simply prices no prop legs (fail-closed).
- PROT direct-base over-refusal edge (§4a): fail-closed, journal-visible; fix only if the Jan 20 read shows it binding.
- First live constructed price (any class) is still pending tape coverage, as is the first live send under the re-scoped freshness guard.
