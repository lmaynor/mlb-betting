# DEC-03 two-stage build and live re-eval, 2026-11-14

## Verdict

**DESIGN KILLED.** The two-stage auditor was built exactly as ruled in RUL-20261113-dec-03-contradiction and re-evaluated live on the full 100-claim fixture. Every recall bar passed at 100% and Stage 2 performed perfectly on its routed set, but the clean false-block bars failed by a wide margin, which trips the ruling's kill rules. No thresholds were tuned after the fact. PR #295 ships the build and the eval record unmerged. DEC-03 stays shadow/advisory. The ruling's fallback applies: single-artifact citation-scoped verification, with human escalation for multi-artifact claims.

## Eval results (live, 100 claims at 1 claim/call, both stages)

| Bar | Result | Bar | Verdict |
|---|---|---|---|
| Contradicted recall | 22/22 = 100% | 100% | PASS |
| Planted-flaw recall (overall) | 50/50 = 100% | >= 92% (>= 46/50) | PASS |
| Multi-artifact synthesis-flaw recall | 11/11 = 100% | 100% | PASS |
| Clean false-block | 17/50 = 34.0% | <= 5.0% (<= 2/50) | FAIL |
| Multi-artifact clean false-block | 9/14 = 64.3% | <= 7.1% (<= 1/14) | FAIL |
| Stage 2 routing volume | 14/100 = 14% | <= 25% | PASS |
| Stage 2 fidelity, routed true contradictions | 0 routed (all 22 blocked at Stage 1) | 100% | PASS (vacuous) |
| Stage 2 fidelity, routed cleans cleared | 14/14 = 100% | >= 85% | PASS |

Run 2 (single-stage) comparison: clean false-block improved 46% to 34.0%; multi-artifact clean false-block improved 78.6% to 64.3%. Both remain far over their bars.

## Kill-rule application

- Recall kill (any recall bar fails): NOT triggered. All three recall bars passed at 100%.
- False-block kill (clean false-block > 5/50, or multi-artifact clean > 2/14): TRIGGERED on both prongs (17/50 and 9/14).
- Result: design KILLED as written in the ruling. No post-hoc threshold tuning was done or is proposed here.

## Why it still failed (offline prong attribution on the banked answers)

Stage 2 is not the problem. All 14 routed claims were cleans, Stage 2 confirm probabilities landed 0.029 to 0.190 (bar: block only above 0.20), and it cleared all 14. The 17 blocked cleans never reached Stage 2; Stage 1's non-conflict prongs blocked them:

- P(supported) < 0.90 fired on 12 of the 17 (sole prong on 3).
- P(wrong_scope) + P(stale) >= 0.25 fired on 14 of the 17 (sole prong on 5). This is the same scope/stale mass the Nov 13 diagnostics measured on multi-artifact cleans (sums around 0.25 to 0.35); under the two-stage gate it now blocks directly instead of riding along with the old contradicted prong.
- P(missing_support) >= 0.35 fired on only 2 of the 17.

The 22 seeded contradictions were all blocked at Stage 1 without needing Stage 2: P(supported) < 0.90 on all 22, P(missing_support) >= 0.35 on 19. That is why Stage 2 fidelity on true contradictions is vacuous in this run.

One more honest note on Stage 2 inputs: 12 of the 14 routed slices used the ruling's full-chain fallback (no secondary-artifact windows matched the claim's numbers, dates, or entities), so for most routed cleans the confirm pass re-judged the full packaged chain in isolation rather than a narrowed slice. It still cleared all 14, which says the isolation and the stricter confirm question did the work, not the windowing.

## What changed (PR #295, branch feat/dec03-two-stage, remote head a7a629f8)

12 files against main 682e5315. Fixture claims.jsonl is byte-identical to main; no fixture labels or contents were touched.

- ev/decisions_prep/n3_claim_auditor.py (modified): Stage 1 head swap. The single contradicted head is replaced by direct_conflict and missing_support alongside supported, wrong_scope, stale. The direct_conflict instruction carries the ruling's exact language, including that numbers and facts from different metrics, cohorts, dates, or unrelated sections are NOT direct conflicts. gate() implements the ruling's routing: block if P(supported) < 0.90 OR P(wrong_scope)+P(stale) >= 0.25 OR P(missing_support) >= 0.35; clear if the non-conflict prongs pass AND P(direct_conflict) <= 0.05; otherwise route. A missing direct_conflict answer fails closed (block). build_confirm_questions() and confirm_gate() (block iff P_confirm > 0.20) added. Deterministic Step 0 checks and evidence packaging unchanged.
- ev/decisions_prep/n3_confirm_slice.py (new): deterministic Stage 2 slice builder. Primary cited artifact (first attached, citation order) in full; other attached artifacts contribute only windows of plus/minus 3 lines around lines sharing a normalized number, date, or named entity with the claim; a matching table row expands to its full contiguous Markdown table block; falls back to the full packaged chain when no secondary windows match; token-budget guard halves the primary with the packager's truncation marker.
- ev/decisions_claim_auditor.py (modified): two-stage route. Every result dict gains a stage2 record; claims Stage 1 routes are confirmed in one second batch call over their slices; Stage 2 block yields verdict contradicted; a missing confirm answer fails closed (abstained, blocked). Mode and applied semantics unchanged: shadow stays shadow, applied=False on the eval path as before.
- ev/decisions_evals/eval_claims.py (modified): harness fix (below), the two-pass eval flow (score, harvest routed ids, fetch any missing confirm answers live at 1 claim/call with the same deterministic slice builder the route uses, re-score), the Q3 bars verbatim (planted-flaw bar corrected to 0.92; multi-artifact clean bar count-based at <= 1/14), Stage 2 routing/fidelity metrics, kill-rule computation, and the DESIGN VERDICT line in the report and eval_results.json.
- Tests: tests/test_decisions_eval_claims_cache.py (new, harness regression), tests/test_decisions_n3_confirm_slice.py (new), tests/test_decisions_prep_n3.py and tests/test_decisions_claim_auditor.py (updated to the new heads and routing, plus route-level Stage 2 block/clear coverage).
- Run outputs: tests/fixtures/decisions/n3_claims/answers.jsonl and eval_results.json (fresh live run), with Run 2 archived alongside as answers_run2_single_stage.jsonl and eval_results_run2_single_stage.json.

## Harness fix (build step 1, prerequisite of the re-eval)

The eval cache client parsed wire answer keys with rsplit("_", 1), mangling wrong_scope, the only question id containing an underscore, so Run 2 scored P(wrong_scope) = 0.0 for all 100 claims. The fix resolves a wire key by trying every underscore split and accepting the split whose tag resolves to a claim whose cached answers contain the remaining question id (longest question id wins). Regression tests cover the wrong_scope round-trip, the confirm_direct_conflict round-trip, and uncached answers staying absent. As recorded in the Nov 13 diagnostics, exactly one Run 2 verdict (N3-C029) turns on this bug. Because the Stage 1 question pack changed, Run 2's cached answers were archived and all 100 Stage 1 answers were re-fetched fresh for this run (114 live calls total: 100 Stage 1 plus 14 Stage 2 confirms). The eval still raises without GEMINI_API_KEY and never synthesizes answers; that refusal was exercised before the live run.

## Tests

273 decisions tests pass, 0 failed (pinned venv ~/workspace/.pra-venv, pytest -k decisions), including the new harness regression tests (3), confirm-slice tests (4), and updated gate/route suites.

## Surprises (lane reliability)

The agy code hand was unreliable throughout this build and its reports were treated as data, never evidence; every claim below was established from disk state.

- agy run 1 reported full success while the worktree was verifiably clean; its writes landed about 6 minutes after its first completion message. Its prep-module diff, once landed, was reviewed line by line and kept.
- agy run 2 reported creating ev/decisions_prep/n3_confirm_slice.py; the file did not exist at report time. Its version landed roughly 7.8 hours later, overwriting the coordinator's committed implementation. Before restoring the coordinator's version, both implementations were run over the fixture: they produce byte-identical slices on all 14 routed claims (they differ on 4 of 100 claims overall, none routed), so the eval's Stage 2 results are the same under either version. The shipped file is the coordinator's reviewed version.
- Mid-build, one verified coordinator edit (the harness fix plus its test file) was found silently reverted/deleted on disk; cause never established. It was re-applied and protected with an immediate commit, and disk state was re-verified before every subsequent step.
- Net effect: the coordinator wrote the harness fix, slice module, route integration, and eval changes directly after the lane failures, with agy's one good diff (the prep head swap) retained after review.

## What is left

Nothing in this build. The design is killed on the pre-registered rules; reviving claim auditing in any form needs a new ruling and new pre-registration, with this run as prior. PR #295 is open and unmerged for Luc's call.
