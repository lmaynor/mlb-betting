# Argon consult — DEC-03 contradiction prong — VERBATIM

- Consult run: Nov 13, 2026, 8:52–8:55 PM CST (browser task, cloud browser signed in as Luc)
- Chat: https://gemini.google.com/app/0b2667518d9c43c7
- Google Doc: none produced
- Notebook: "Beezy fyi" (f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat from the notebook's prompt box
- Packet: ~/workspace/beezy/argon-packets/dec-03-contradiction-2026-11-13.md
- Registry citation: RUL-20261113-dec-03-contradiction

---

DEC-03 remains in shadow/advisory mode, unprovisioned, and unmerged regardless of these rulings; no build is authorized off this consult alone, and no threshold moves post-hoc on inspected fixture results [cite: 1].

Q1 — Mechanism

- Ruling: Combine Option (a) (Contradiction Question Reformulation) and Option (b) (Targeted Two-Stage Confirm Pass) in strict sequence, keeping deterministic literal-number/entity checks first and Step 1 evidence-chain packaging active.
- Why Candidates (c) and (d) Are Rejected, and Why (a) or (b) Alone Is Insufficient:
  - Why (c) alone fails: Expanding deterministic literal checks cannot resolve a model-level probability calibration failure on multi-artifact chains [cite: 1]. Strip-filtering cross-document collisions deterministically risks masking genuine multi-artifact synthesis flaws (where 11/11 currently pass) [cite: 1], while leaving the full packaged chain in context still exposes the model to cross-document number collisions [cite: 1].
  - Why (d) is rejected: Accepting a 46.0% clean false-block rate (78.6% on multi-artifact cleans) [cite: 1] as an advisory alert queue creates near-1:1 alert fatigue and violates the standing bar (<= 5% clean false-block) [cite: 1, 2].
  - Why (a) + (b) together is required: Run 2 proves that P(supported) is already well-calibrated on clean claims (median 0.960, 76% at or above 0.90, with only 1/23 blocked cleans failing supported alone) [cite: 1]. The failure is concentrated in P(contradicted) > 0.05 (8/23 cleans blocked on that prong alone, and multi-artifact cleans jumping from 33.3% [12/36] on single-artifact cleans to 78.6% [11/14] when multiple artifacts are packaged) [cite: 1]. Because gemini-decision-1 emits zero text tokens [cite: 6, 10], it cannot output free-text span pointers in Pass 1; splitting direct_conflict from missing_support in Pass 1 (Option a) and routing only direct_conflict-flagged claims to an isolated Pass 2 with deterministically extracted claim-matching passage windows (Option b) isolates cross-document collisions without sacrificing the 11/11 multi-artifact synthesis recall [cite: 1].
- Ruled Two-Stage Mechanism & Exact Gate Rule:
  1. Step 0 — Deterministic Pre-Checks (Unchanged): Run n3_evidence_packaging.py (fail closed with MISSING_ARTIFACT on unresolvable pointers, bounded to 262k context) [cite: 1] and deterministic literal-number checks first [cite: 1, 2]. Any deterministic literal mismatch blocks immediately.
  2. Stage 1 — Reformulated Factual-Entailment & Split-Conflict Pass (1 claim/call):
     - Replace the single contradicted head with two explicit, non-overlapping conflict/support heads alongside supported, wrong_scope, and stale:
       - direct_conflict: An attached artifact explicitly asserts a fact, number, date, or condition about the exact same entity, metric, and time window that is logically incompatible with the claim (prompt must explicitly instruct that numbers/facts from different metrics, cohorts, dates, or unrelated sections of attached artifacts are not direct conflicts).
       - missing_support: The attached evidence chain fails to establish an asserted fact or omits a load-bearing caveat without asserting an incompatible fact.
     - Stage 1 Gate Routing:
       - Immediate Block (Non-Conflict Prongs): Block immediately if P_stage1(supported) < 0.90 OR P_stage1(wrong_scope) + P_stage1(stale) >= 0.25 OR P_stage1(missing_support) >= 0.35.
       - Immediate Pass: Clear immediately if all Stage 1 non-conflict prongs pass AND P_stage1(direct_conflict) <= 0.05.
       - Route to Stage 2: If all Stage 1 non-conflict prongs pass AND P_stage1(direct_conflict) > 0.05, route the claim to Stage 2.
  3. Stage 2 — Isolated Direct-Conflict Confirm Pass (1 claim/call on Stage 1 conflict-flagged claims only):
     - Deterministically construct a focused context slice containing the claim's primary cited artifact(s) plus only the paragraph/table-row windows (±3 lines or enclosing Markdown section) across other attached artifacts that share at least one normalized number, date, or named entity with the claim (falling back to the full packaged chain if no secondary windows match).
     - Score a single isolated classification prompt asking strictly whether any attached passage makes an explicit assertion about the same entity, metric, and time window that directly contradicts the claim.
     - Stage 2 Gate Rule: Record CONTRADICTED block iff P_confirm(direct_conflict) > 0.20; otherwise clear the claim.
  - Re-Eval Bars on the 100-Claim Fixture (1 claim/call, End-to-End Across Both Stages):
    - Contradicted recall: = 100% (22/22) [cite: 1].
    - Overall planted-flaw recall: >= 92% (>= 46/50) (tightened from >= 90% [cite: 1, 2] to ensure Stage 2 introduces no regression).
    - Multi-artifact synthesis-flaw recall: = 100% (11/11) [cite: 1].
    - Clean false-block rate (overall): <= 5.0% (<= 2/50 clean claims blocked) [cite: 1, 2].
    - Multi-artifact clean false-block rate: <= 7.1% (<= 1/14 multi-artifact clean claims blocked; discrete n = 14 floor) [cite: 1].

Q2 — Discrimination Evidence

- Ruling on Pre-Evaluation Re-Labeling: Do NOT re-label or alter the 50-claim clean set before evaluating the Q1 mechanism. The existing evidence already establishes that (i) model/prompt sensitivity to packaged multi-artifact context is the dominant driver rather than (ii) systematically mislabeled clean claims, and changing fixture labels mid-stream would break comparability with Run 1 (44%) and Run 2 (46%) [cite: 1].
- Why Existing Evidence Already Favors (i) Over (ii):
  - The deterministic join audit verified 100/100 pointers resolve, all 50 flawed claims carry documented seeded_from + mutation records while all 50 cleans carry neither, and 8/8 sampled cleans match every number in their cited documents [cite: 1].
  - False-block rates scale monotonically with context size and artifact count—rising from 44% (1/call) to 54% (2/call) to 92% (12/call) in Run 1 [cite: 1], and jumping from 33.3% (12/36) on single-artifact cleans to 78.6% (11/14) on multi-artifact cleans in Run 2 [cite: 1]—which is the signature of context-collision sensitivity rather than inherently false clean claims.
- Required Discriminating Diagnostics (Run Before or Alongside the Q1 Re-Eval, Zero Model Re-Tuning):
  1. Contradiction-Mass Distribution Comparison (n = 100, Offline on Existing Run 2 Scores):
     - Compute median, IQR, p10, p90, and min/max of P(contradicted) separately for the 22 seeded contradicted claims, the 23 blocked cleans (11 multi-artifact vs. 12 single-artifact), and the 27 passed cleans [cite: 1].
     - Settling Criterion: If the 22 seeded contradictions cluster near saturation (median >= 0.85, min >= 0.50) while the 23 blocked cleans sit in a diffuse 0.05–0.45 tail driven by multi-artifact claims, (i) model miscalibration / collision leakage is confirmed. If any blocked clean has P(contradicted) >= 0.80, those specific items require source inspection under Diagnostic 2.
  2. 100% Targeted Audit of the 23 Blocked Clean Claims (n = 23, Deterministic/Human Inspection):
     - Inspect all 23 blocked cleans (prioritizing the 11 multi-artifact blocked cleans and 8 contradiction-only blocked cleans) [cite: 1] against their attached artifacts and tag each into one of four buckets: (1) cross-document number/date collision, (2) benign paraphrase or rounding tolerance, (3) context-truncation artifact (cross-checking against the 4 truncated claims [cite: 1]), or (4) genuine source misstatement (claim actually misstates its cited source).
     - Settling Criterion: If <= 2 of 23 (<= 4% of the 50 cleans) exhibit a genuine source misstatement, the fixture's clean label quality is cleared (>= 96% clean integrity) and the 100-claim fixture stands untouched. Only if >= 3 of 23 exhibit genuine source misstatements are those verified items corrected in a versioned fixture (v1.1) before re-eval, with both raw and corrected denominators reported.

Q3 — Confirm-Pass Bars (Pre-Registered Before Build)

- 1. Stage 2 Entry Criteria (Exact Routing Set):
  - A claim enters Stage 2 if and only if:
    1. Deterministic pointer resolution and literal-number checks pass (0 missing artifacts, 0 literal mismatches) [cite: 1];
    2. Stage 1 non-conflict gates pass (P_stage1(supported) >= 0.90, P_stage1(wrong_scope) + P_stage1(stale) < 0.25, and P_stage1(missing_support) < 0.35); AND
    3. Stage 1 flags P_stage1(direct_conflict) > 0.05.
  - Claims failing condition (1) or (2) block immediately without entering Stage 2; claims passing (1) and (2) with P_stage1(direct_conflict) <= 0.05 clear immediately without entering Stage 2.
- 2. Pre-Registered Pipeline Acceptance Bars (Combined Stages 1 + 2 on the 100-Claim Fixture at 1 claim/call):
  | Metric | Pre-Registered Acceptance Bar | Exact Count Target |
  | Contradicted recall (end-to-end) | = 100.0% [cite: 1] | 22/22 [cite: 1] |
  | Overall planted-flaw recall (end-to-end) | >= 92.0% | >= 46/50 [cite: 1] |
  | Multi-artifact synthesis-flaw recall (end-to-end) | = 100.0% [cite: 1] | 11/11 [cite: 1] |
  | Clean false-block rate (overall, end-to-end) | <= 5.0% [cite: 1] | <= 2/50 [cite: 1] |
  | Multi-artifact clean false-block rate (end-to-end) | <= 7.1% | <= 1/14 [cite: 1] |
  | Stage 2 routing volume (discipline bar) | <= 25.0% of fixture | <= 25/100 claims [cite: 1] |
  | Stage 2 confirmation fidelity | 100.0% on true contradictions; >= 85.0% clearance on routed cleans | 22/22 confirmed; >= 85% routed cleans cleared [cite: 1] |
- 3. Explicit Kill Rules (Kill Design Rather Than Tune):
  - Recall Kill Rule: If end-to-end contradicted recall falls below 100.0% (< 22/22), OR multi-artifact synthesis-flaw recall falls below 100.0% (< 11/11), OR overall planted-flaw recall falls below 90.0% (< 45/50) [cite: 1], kill the two-stage confirm-pass design immediately—do not lower P_confirm(direct_conflict) > 0.20 post-hoc to recover recall.
  - False-Block Kill Rule: If end-to-end clean false-block rate exceeds 10.0% (> 5/50) OR multi-artifact clean false-block rate exceeds 14.3% (> 2/14) [cite: 1] on the single pre-registered re-eval, kill the confirm-pass architecture permanently rather than fitting thresholds on the 100-claim fixture; fall back to single-artifact citation-scoped verification with deterministic human-review escalation for multi-artifact synthesis claims.
