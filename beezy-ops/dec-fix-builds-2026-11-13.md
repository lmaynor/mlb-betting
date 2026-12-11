# DEC gate fixes: build record (2026-11-13)

All four fixes from RUL-20261113-dec-gate-design are built, live re-evaluated, and pushed onto their existing PR branches (no new PRs). Verdicts: DEC-02 N6 fixture bars pass but its compound bars fail on model classification; DEC-03 still fails on clean false-blocks, and the failure is not the paraphrase strictness the ruling's step-2 adjustment is conditioned on, so the adjustment is not eligible and was not applied; DEC-06's template is locked and pinned but recall still misses the bar; DEC-05 fails the temporal re-run and is frozen as a diagnostic tool per the ruling's mandatory fallback. Nothing was loosened anywhere. Nothing provisioned; all shadow and alert-only states unchanged.

Branch heads below were verified by read-back from GitHub after the pushes. Every eval number comes from live Decisions answers fetched in this run, or from cached live answers whose inputs were byte-identical; where inputs changed, the old cache was archived next to the fixture and everything was re-fetched. The harnesses' no-key-raises property was re-verified live (DEC-06's first launch raised on 37 uncached items with no key set). Decisions test suites in the four worktrees: 172 (DEC-03), 167 (DEC-06), 165 (DEC-02), 175 (DEC-05) passed, 0 failed.

## FIX 1 — DEC-03 claims auditor (PR #278)

Branch `feat/decisions-claim-auditor`, head `b18f86fefe17` (was `4547135f`).

What changed:
- New `ev/decisions_prep/n3_evidence_packaging.py`: a deterministic pre-processor that resolves and attaches every artifact pointer a claim cites or references (the `source_doc` field first, then pointers in claim text and evidence prose, in citation order). Resolution order: exact path, then the source document's directory, then a basename search over `~/workspace/beezy` and the repo root. Directories attach as deterministic listings; binary artifacts attach as a one-line notice; external pointers (http/https/gs) are recorded as external references, never attached and never counted missing. Unresolvable local pointers fail closed: the claim is blocked deterministically with verdict `missing_artifact` and never reaches the model.
- The prep pack's "supported" question now uses the ruling's factual-entailment wording (evidence establishes every asserted fact, no unsupported facts, no omitted load-bearing caveats; faithful paraphrase counts as supported). The deterministic literal-number checks still run first. Gate thresholds untouched.
- The route packages by default (explicit evidence overrides still bypass packaging); the CLI now relies on packaging instead of hand-resolving only the primary source doc. The eval fetches at exactly 1 claim/call, scores in adaptive token-bounded groups, and reports the multi-artifact subsets from actual packaging (2 or more attached artifacts).
- Review-pass corrections I made after the coder's diff: site routes in prose (`/tools`, `/picks/history`, `/ev/games`) are not filesystem pointers (they produced a false MISSING_ARTIFACT on clean claim N3-C040); bare-filename resolution deprioritizes copy directories (snapshot/stage/bundle), so N3-C037's `nbc_pull_progress.jsonl` resolves to the live ledger under `nbcsports-evidence` instead of a bundle copy; and the context budget is density-aware, because the API rejected a nominally in-budget CSV-heavy input (389,340 chars) as exceeding 262,144 real tokens, which measures the float-heavy CSV at about 1.43 chars/token. Tabular content is now budgeted at 1.25 chars/token; prose keeps the house estimator.

Live re-eval, 100-claim fixture, 1 claim/call, held bars (old answers archived to `answers_pre_packaging.jsonl`):

| Bar | Result | Verdict |
| --- | --- | --- |
| Contradicted recall = 100% | 22/22 = 100% | PASS |
| Planted-flaw recall >= 90% | 50/50 = 100% | PASS |
| Multi-artifact synthesis-flaw recall = 100% | 11/11 = 100% | PASS |
| Clean false-block <= 5% | 23/50 = 46.0% | FAIL |
| Multi-artifact clean false-block <= 5% | 11/14 = 78.6% | FAIL |

Packaging facts: 0 of 100 claims had a missing pointer, so no deterministic blocks fired; 25 claims were multi-artifact (14 clean, 11 flawed); 4 claims had an artifact truncated to the context budget (all four cite `firstpass_matched.csv`).

Diagnosis, which decides step 2: the residual failure is not paraphrase strictness. The binding prong is P(contradicted) > 0.05, present in nearly every blocked clean claim (8 blocked on that prong alone); only 1 blocked clean claim is blocked by the supported prong alone, and clean P(supported) is healthy (median 0.960, 76% at or above 0.90). With the full evidence chain attached, the model reports apparent contradictions on clean claims, apparently from similar numbers in other contexts and dates inside the attached documents. The ruling's step-2 adjustment (supported floor 0.90 to 0.80, contradiction ceiling tightened to 0.03) is permitted only if residual paraphrase strictness remains; that condition is absent here, and the adjustment's contradiction tightening runs against the binding prong. The adjustment was not applied. DEC-03 does not clear.

## FIX 2 — DEC-06 correction sentinel (PR #275)

Branch `feat/decisions-correction-sentinel`, head `44543aa25d7c` (was `0d791736`).

What changed: `announcement_text` in `ev/decisions_correction_sentinel.py` now appends the correction's source line (name and URL when present) and an explicit deterministic stat-delta section (stat, settled value, corrected value, numeric delta; `unknown` and `n/a` placeholders when fields are absent or non-numeric; the fixture's `value_before`/`value_after` feed the settled/corrected slots). The module docstring now names the fuller official-correction framing produced by the prep `build_context` as the canonical input template per Q2, with the stat-category-only variant retained for historical comparison only. Unit tests pin the template (20 passed). Quarantine prongs unchanged (noul >= 0.80 or P(no correction) < 0.25); shadow-only and the 48-hour auto-reinstate unchanged.

Live re-eval (cache archived to `answers_pre_template_lock.jsonl`; all 37 items re-fetched live):

| Bar | Result | Verdict |
| --- | --- | --- |
| Recall >= 23/25 | 22/25 = 0.88 | FAIL |
| Control false quarantines = 0/12 | 0/12 | PASS |

Missed corrections: Tim Stützle, assists (NHL); Jack Campbell, tackles (NFL); Azeez Al-Shaair, assists (NFL). The count matches the pre-lock measurement exactly, which is expected: the lock standardized the framing the eval already used. The template is now canonical and test-pinned, but the recall bar is not met, and per Q2 the prongs may not move without a 500-item negative corpus. Nothing further is authorized in this build.

## FIX 3 — DEC-02 N6 line verifier (PR #274)

Branch `feat/decisions-availability`, head `f7be96ebbb34` (was `ca92f07b`).

What changed: the conditional class-prong exemption is implemented in the suspension gate, `prep_n6.gate` in `ev/decisions_prep/n6_line_verifier.py`, and surfaced by the route's `n6_result` as `trio_prong_exempted` plus `exempted_trios` (the trio indices the exemption kept eligible). A trio is exempt from the trio_intact < 0.80 trigger iff P(pp_only_change) >= 0.80 AND P(line_shuffle) < 0.20 AND P(promotion_demotion) < 0.20 (missing keys count as 0.0; a bare choice answer reads as P(chosen) = 1.0 through the existing answer extraction). Otherwise the prong stays fully active. The eval adds promotion/shuffle recall and 12 deterministically constructed compound items (a same-team 5v5-change blurb concatenated with a power-play-only blurb, labeled as constructed; they are not captured real-world blurbs), whose answers were fetched live. Forced shadow stays on in every mode.

Placement note: the task text named `ev/decisions_availability.py`, but the gate's single implementation is the prep module; the route consumes it per trio. The exemption lives in the gate and is surfaced in the route, which is the same behavior with no duplicate logic.

Integrity note: the coder's first pass rewrote the gate and `n6_result` into a single item-level call. My old-vs-new replay over all 241 cached items showed that refactor changed which trios were suspended on 7 shuffle/promotion items, well outside the ruling. I reverted it and implemented the exemption inside the existing per-trio gate call; the same replay then differed on exactly the 3 leaking pp_only items and nothing else. 35 tests pass in the two affected test files.

Live re-eval (241 fixture items scored from cached live answers, valid because the gate change is post-processing and the inputs and questions are byte-identical; compound items fetched live):

| Bar | Result | Verdict |
| --- | --- | --- |
| pp_only leakage = 0/59 | 0/59 | PASS (was 3/59) |
| Promotion/shuffle recall = 1.0 | 1.0 | PASS |
| Clean false-suspension <= 5% | 0/9 = 0.0 | PASS |
| Compound prong-active = 100% | 9/12 items | FAIL |
| Compound suspended = 100% | 10/12 items | FAIL |

Compound detail: in 2 of the 3 items where an exemption fired (BUF, CAR), it changed no outcome, because the exempted trios' nouls were already at or above 0.80. In 1 item (COL) the exemption suppressed the only violating trio, whose class answers read pp_only at 0.96 despite the 5v5 text in the blurb. BUF never suspended because its promotion signal peaked at 0.77 per trio, below the 0.80 class threshold. These are model classification results on the constructed blurbs, not gate logic: wherever a trio's class distribution is pp-shaped, the exemption fires exactly as ruled. One reading note: the eval's item-level prong-active metric counts an item as exempted if any trio was exempted; on an outcome basis, 11 of 12 compound items retained fully active trio evaluation. The goalie, status, and N2 sections are unchanged and pass (the N2 false-change rate remains null and not evaluable, because the fixture normals carry no team pair; that is pre-existing and disclosed in the results file).

## FIX 4 — DEC-05 ladder adjudicator (PR #277)

Branch `feat/decisions-ladder-adjudicator`, head `1dbab38fa543` (was `59e28c8f`).

What changed: new `ev/decisions_prep/n1_snapshot_history.py` computes the deterministic Snapshot-History Block from banked payload snapshots, strictly causal (only snapshots at or before the evaluated snapshot), with the ruling's four content groups (lookback coverage; one-sidedness trajectory including the no_only count alongside the four ruled buckets; rung and period-token history; same-timestamp sibling collisions) and renders it into the route's batch input. `adjudicate_entries` applies the deterministic short-circuit (snapshot_count < 3 and no sibling collision means INSUFFICIENT_TEMPORAL_HISTORY quarantine, never batched). The eval loads the sidecar, excludes short-circuited items from fetching, and adds the stat-agreement gate bar. Per-row thresholds unchanged; `applied=False` stays regardless.

Data: the sidecar was built from 1,263 banked snapshots across 70 events and 8 days from the EVSweep raw prefix. All 660 entries have a history row, 0 eval snapshots were missing, and 0 tuples were absent from their eval snapshot, so the extraction reproduces the fixture's quote identity exactly (including the bovada team-suffix convention: the fixture's `player_norm` strips " (TEAM)", which `ev.props.norm_name` alone does not do). The short-circuit fired 0 times, because `sibling_full_game` is true for all 660 entries in these heavily posted markets, so the no-collision condition never held. That is a measured property of the corpus, not a defect.

One data finding worth recording: the fixture's `grounding_detail` texts overstate tuple-level temporal evidence. The betrivers Treadwell entry, for example, describes one-sidedness "in all 24 sampled snapshots," but the payloads show that book first posted the market in the final snapshot; the computed history reports snapshot_count 1 for that tuple, with event_snapshot_count 24. The history block reports computed facts only and never reads label or grounding fields.

Live gate re-run (old answers archived to `answers_pre_history_block.jsonl`; all items re-fetched live with the history block in the inputs, verified present in the constructed input):

| Bar | Result | Verdict |
| --- | --- | --- |
| False canonicalization <= 0.5% | 0.0% | PASS (vacuous: 0 accepted) |
| Scope disagreement <= 1.0% | 0.0% | PASS (vacuous) |
| Stat agreement >= 99.0% | 99.24% (655/660) | PASS |
| Quarantine reduction >= 30% (>= 198 accepted) | 0.0% (0 accepted) | FAIL |

Binding prongs, from the live answers: P(scope_unknown) exceeds 0.10 on all 660 entries (median 0.352; none within the bar), and scope confidence (noul) is below 0.95 on 657 of 660 (median 0.806). The 75 unmapped-key entries additionally cannot pass the gate's exact-candidate prong, because their parser candidate is None by construction; that predates this fix. The history block did not move the model's scope confidence to the ruled thresholds.

Per Q4's mandatory fallback, DEC-05 is frozen permanently as a diagnostic and quarantine-triage tool. Canonicalization stays off. Nothing was loosened. (Fixture note: the 660 labels carry 623 distinct entry keys, so the answers cache holds 623 rows, identical to the original build; the archived pre-fix cache also has 623 lines.)

## Ruling ambiguities hit

1. FIX 3 placement: the gate's single implementation is the prep module, not the route file named in the task. Implemented in the gate, surfaced in the route.
2. FIX 1 external pointers: gs:// and https:// citations are recorded as external references rather than attached or treated as MISSING_ARTIFACT, since they are not local artifacts a deterministic packager can attach. No fixture claim turned on this: all 100 claims' local pointers resolved.
3. FIX 4 sibling collisions: the ruling names the three booleans without operational definitions. The module documents the ones used: cross-book posting of the same canonical stat in the evaluated snapshot counts as a full-game sibling (for unmapped keys, any cross-book mapped stat for the player), period tokens are detected over market keys and outcome names, and the same-book flag requires a different market key mapping to the same stat.
4. FIX 1 multi-artifact subsets are defined by actual packaging (2 or more attached artifacts), yielding 14 clean and 11 flawed claims, rather than by citation counts in prose.

## Registry follow-ups for the orchestrator

- DEC-03: fix built and re-evaluated; gate still failing; step-2 threshold adjustment not eligible on this evidence (failure class is contradiction-prong false positives under full-corpus evidence, not paraphrase strictness).
- DEC-06: canonical template locked and pinned; recall bar still failing at 22/25; prong movement barred without a 500-item negative corpus.
- DEC-02: N6 exemption live in shadow; fixture bars pass; compound bars fail on model classification of constructed blurbs.
- DEC-05: frozen-diagnostic per RUL-20261113-dec-gate-design Q4.
