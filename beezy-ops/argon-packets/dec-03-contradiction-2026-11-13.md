# Packet for Argon: DEC-03 claims auditor, the contradiction-prong finding (Nov 13, 2026)

Registry context: DEC epic (Decisions-API jobs). DEC-03 is the claims auditor (PR #278, branch `feat/decisions-claim-auditor`, current head `b18f86fefe17`). It audits beezy's own research claims against their cited evidence before publication: deterministic literal-number checks first, then Decisions questions; verdicts only, never auto-repairs; shadow default. This consult follows up your RUL-20261113-dec-gate-design Q1. Luc approved this consult tonight. No build is authorized off the back of it yet; merges are not in scope. We need a ruling with bars, in the established style.

## What Q1 ordered, and what was built

Your Q1 ruling was option (c) in strict sequence: (Step 1, mandatory) evidence-chain packaging, a deterministic pre-processor that resolves and attaches every artifact a claim cites or references, failing closed with MISSING_ARTIFACT on an unresolvable pointer, bounded inside the 262k context budget; and the entailment question moved from verbatim identity ("fully supports exactly as stated") to factual entailment (evidence establishes every asserted fact, no unsupported facts, no omitted load-bearing caveats; faithful paraphrase counts as supported), literal-number checks still first. (Step 2, conditional) bars held for the re-eval (supported >= 0.90, P(contradicted) <= 0.05, P(wrong_scope) + P(stale) < 0.25); only if residual failure were benign paraphrase strictness, one pre-registered adjustment (supported floor 0.90 -> 0.80, contradiction ceiling tightened to 0.03).

Step 1 was built exactly as ruled (`ev/decisions_prep/n3_evidence_packaging.py`; the route packages by default; the eval fetches at exactly 1 claim/call, the designed operating point). Packaging facts from the re-eval run: 0 of 100 claims had an unresolvable pointer, so no deterministic MISSING_ARTIFACT blocks fired; 25 claims were multi-artifact (14 clean, 11 flawed); 4 claims had an artifact truncated to the context budget. The Step 2 condition was then evaluated and found absent (diagnosis below), so the adjustment was NOT applied and no threshold moved.

## The eval record

Fixture: 100 claims from real beezy documents: 50 clean, 22 contradicted, 10 unsupported, 9 stale, 9 wrong_scope. The 50 non-clean claims are seeded mutations, each documented per claim with its `seeded_from` source and `mutation` description.

Run 1 (original build, single cited report in context, strict verbatim question). Batch size is a first-order variable, measured on the same fixture:

| Configuration | Clean false-block |
| --- | --- |
| Bulk chunking, ~12 claims/call | 92% |
| ~2 claims/call | 54% |
| 1 claim/call (designed operating point) | 44% (22 of 50 cleans blocked) |

Run 1 recall at 1 claim/call: contradicted recall 100%, planted-flaw recall 100%.

Run 2 (after Step 1 packaging + factual-entailment question, 1 claim/call, bars held exactly as ruled):

| Bar | Result | Verdict |
| --- | --- | --- |
| Contradicted recall = 100% | 22/22 = 100% | PASS |
| Planted-flaw recall >= 90% | 50/50 = 100% | PASS |
| Multi-artifact synthesis-flaw recall = 100% | 11/11 = 100% | PASS |
| Clean false-block <= 5% | 23/50 = 46.0% | FAIL |
| Multi-artifact clean false-block <= 5% | 11/14 = 78.6% | FAIL |

Headline: packaging did not reduce false-block at the operating point (44% -> 46%, i.e. 22 vs 23 of 50 cleans; within noise), while recall stayed perfect on every prong, including the multi-artifact synthesis flaws packaging was built to catch. The multi-artifact clean subset got worse in rate terms (78.6% blocked) even with the full evidence chain attached.

## Prong-level diagnosis (decisive, from the Run 2 live answers)

- The binding prong is P(contradicted) > 0.05. It is present in nearly every blocked clean claim; 8 cleans are blocked on that prong alone.
- Only 1 of the 23 blocked cleans is blocked by the supported prong alone.
- Clean P(supported) is healthy: median 0.960, 76% of cleans at or above 0.90.
- Therefore the residual failure is NOT paraphrase strictness, and the Step 2 adjustment is ineligible on its own stated condition. Its contradiction-ceiling tightening (0.05 -> 0.03) would bind harder against the prong that is already binding, so applying it would move the gate backwards.
- The builders' read of the mechanism (labeled as a read, not a measurement): with the full evidence chain attached, the model reports apparent contradictions on clean claims, plausibly from similar numbers appearing in other contexts and other dates inside the attached documents. Packaging enlarged the context, and the contradiction mass may be feeding on cross-document number collisions rather than on anything in the claim's own cited evidence.

## Linkage clearance (from the independent join audit, Nov 13, 2026)

A deterministic audit (no model calls) re-derived the fixture from source records:

- Category counts exact: clean 50, contradicted 22, unsupported 10, stale 9, wrong_scope 9. The 50 non-clean claims are exactly the 50 carrying `seeded_from` + `mutation`; the 50 cleans carry neither.
- Spot-check of 24 claims (8 clean, 6 contradicted, 4 unsupported, 3 stale, 3 wrong_scope): every `source_doc` resolves to a real beezy document; every claim carries an evidence pointer; on the clean sample, every number in the claim text appears in the cited source document, 8 of 8.
- Audit verdict for DEC-03's original 44%: NOT attributable to data linkage. Cited evidence exists and matches its pointers in every case checked. Cause assigned to model strictness plus evidence packaging, which is what Run 2 then tested.
- One cosmetic defect, disclosed: claim N3-S008's `source_doc` string embeds a parenthetical annotation in the path; the target file exists and contains the seeded evidence. It did not affect Run 2 (packaging resolved all 100 claims' pointers; 0 missing).

## Questions

**Q1 — Mechanism.** Given packaging is in, the question is factual-entailment, and recall is perfect, what mechanism should address a model that assigns > 0.05 contradiction probability to clean, fully-evidenced claims? Candidates on the table (rule one, combine, or rule another):
(a) Question reformulation: split the single contradicted question into two, direct-conflict (an artifact asserts a fact incompatible with the claim) vs missing-support (no artifact establishes an asserted fact), with the gate blocking only on direct-conflict mass;
(b) A two-stage confirm pass: claims flagged by the contradiction prong get a second, isolated Decisions pass (claim + only the specific artifact passages the first pass's evidence chain implicates, or the full chain re-presented) before a block is recorded;
(c) A deterministic literal-check pre-filter that expands the existing number checks (every number, date, and named entity in the claim must trace to the attached chain, with cross-document collisions from other dates/contexts explicitly excluded) so the model never sees claims whose contradiction mass is purely collision-driven;
(d) Accept a higher false-block bar for this internal route and run the auditor in advisory mode (blocks become flags for human review), with the gate bar restated accordingly.
State the mechanism, the exact gate rule under it, and the re-eval bars on this fixture at 1 claim/call.

**Q2 — Discrimination evidence.** What evidence would distinguish (i) model miscalibration on the contradiction question from (ii) a fixture whose clean claims are genuinely contestable (i.e. the cleans are not as clean as labeled)? Note the audit clearance above: pointers resolve, clean numbers verify in their cited docs on the sample, and every flaw is a documented seeded mutation. If you want a further discriminating test (for example, human or independent re-adjudication of the 23 blocked cleans, a contradiction-mass distribution comparison between cleans and seeded contradicted claims, or a cross-fixture control), specify it, its sample, and what result would settle which side is at fault. Rule also on whether the fixture's clean set needs re-labeling work before any mechanism in Q1 can be fairly evaluated.

**Q3 — Confirm-pass bars (conditional).** If your Q1 ruling includes a two-stage confirm pass (option (b) or a variant), state its pre-registered bars before any build: which claims enter the confirm stage, what the confirm stage must achieve on this fixture (clean false-block ceiling after both stages, recall floors for contradicted and planted flaws after both stages, multi-artifact subset bars), and what result kills the confirm-pass design rather than tuning it.

## Constraints that hold regardless of the ruling

- The auditor stays shadow/advisory until a gate passes under your ruling; nothing is provisioned; DEC-03 does not merge on the strength of this consult alone.
- Thresholds do not move post-hoc on this fixture's evidence; any bar change comes from your ruling, stated in advance of the re-eval it governs.
- Evals run live or not at all: no simulated or label-derived answers anywhere in the harness.
