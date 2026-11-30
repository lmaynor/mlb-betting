# DEC replacement PRs — Nov 13, 2026 (late evening)

Context: the DEC stack merge run (merge-dec-stack-2026-11-13.md) landed 7 of 9 PRs; #274 (DEC-02) and #278 (DEC-03) were left open on verified add/add conflicts, and #287 (join-audit cleanup) was based on #274's unmergeable branch. This lane composed replacements over current main (`60d2f93b`) using the #280 pattern (main as base truth). **Nothing was merged. #274, #278, and #287 remain open and untouched.**

## Why the composition is exact

Each original branch is the old stack root (`ada59aa8`) plus two snapshot commits (build + gate fix). Classifying every file in each PR's change set against current main:

- Files already byte-identical on main (landed via siblings): not carried.
- Files only the item owns: carried at the original head's content.
- The conflicted shared files: main's copies are **byte-identical to the original branches' pre-fix versions** (verified: `git diff main <pre-fix commit>` is empty for all three files). So the carried versions are exactly main plus the fix commit's delta — no hand-resolution anywhere.

Final accounting for both replacements: the composed tree matches the original PR head on **every file in the original change set, byte for byte** (`git diff` over the full file list is empty). Nothing from the originals is dropped or altered; the only differences from the original heads are the files outside the change sets, where the composed trees carry current main instead of the old stack root's content.

## PR #290 — DEC-02 replacement for #274

- Branch `feat/decisions-availability-repl`, base main, remote head `5d42f9f3e630`. Read-back verified: 13 files, matching the composed diff by name and status.
- Of #274's 43 files: 30 already identical on main; 13 carried:
  - DEC-02's own (11, added): `ev/decisions_availability.py`, `ev/decisions_evals/eval_availability.py`, `tests/test_decisions_availability.py`, the six `tests/fixtures/decisions/availability/` files, `tests/fixtures/decisions/n2_event_gate/answers.jsonl`, `tests/fixtures/decisions/n6_morning_skate/answers.jsonl`.
  - Main + fix delta (2, modified): `ev/decisions_prep/n6_line_verifier.py` (+26/−1) and `tests/test_decisions_prep_n6.py` (+60). This is the Q3 conditional class-prong exemption (RUL-20261113-dec-gate-design): in `prep_n6.gate`, the trio-noul trigger is waived iff P(pp_only_change) ≥ 0.80 AND P(line_shuffle) < 0.20 AND P(promotion_demotion) < 0.20 (`trio_prong_exempted` in the composed code, verified by reading the diff and covered by the carried tests).
- Tests (pinned `~/workspace/.pra-venv`, `tests/test_decisions_*.py`): **229 passed, 0 failed** (main baseline, same glob: 211; +18 = the availability suite and the new N6 exemption tests).

## PR #293 — #287 replacement (join-audit cleanup)

- #287's base could NOT be settled by retargeting: #287's head descends from the original #274 branch, so on any new base the merge-base stays at the old stack root and GitHub's diff balloons to the whole stack. Composed instead, as a replacement.
- Branch `feat/dec00-join-audit-cleanup-repl`, base `feat/decisions-availability-repl` (PR #290's branch), remote head `0bc1e5f393d7`. Read-back verified: 23 files, matching by name and status.
- Exactness: every one of #287's 23 files sits on a base file byte-identical between the original stack and the DEC-02 replacement (either carried at #274-head content by #290, or already identical on main). The composed change set was verified **identical** to the original `git diff` of #287 against its base — same 23 files, same hunks.
- Tests (same glob, on the composed tree): **236 passed, 0 failed** (#290's tree: 229; the cleanup adds 7). Original #287 on its old base passed 210 + 47 across the decisions suites.

## PR #292 — DEC-03 replacement for #278

- Branch `feat/decisions-claim-auditor-repl`, base main, remote head `05ae4cef24e8`. Read-back verified: 9 files, matching the composed diff by name and status.
- Of #278's 40 files: 31 already identical on main; 9 carried:
  - DEC-03's own (8, added): `ev/decisions_claim_auditor.py`, `ev/decisions_evals/eval_claims.py`, `ev/decisions_prep/n3_evidence_packaging.py`, `tests/test_decisions_claim_auditor.py`, `tests/test_decisions_claim_packaging.py`, `tests/fixtures/decisions/n3_claims/answers.jsonl`, `answers_pre_packaging.jsonl`, `eval_results.json`.
  - Main + fix delta (1, modified): `ev/decisions_prep/n3_claim_auditor.py` (+11/−3). This is the Q1 step-1 fix (RUL-20261113-dec-gate-design): the "supported" question rewritten to factual entailment (faithful paraphrase counts as supported; verbatim wording not required), gate thresholds unchanged. Verified in the composed tree: the route imports `package_evidence` from the new packaging module and fails closed with MISSING_ARTIFACT.
- Tests (same glob): **236 passed, 0 failed** (+25 over the 211 baseline: the claims-auditor and packaging suites).

## Merge simulation against the actual remote heads

`git merge-tree` on the pushed snapshot commits: #290 into main CLEAN; #292 into main CLEAN; #293 into #290's branch CLEAN; and, in the post-#290-main state, both #293 (even without retargeting, since both sides carry identical DEC-02 content) and #292 merge CLEAN. GitHub reports all three PRs `mergeable_state: unstable` (not dirty).

## Merge order for the batch lane

1. **PR #290** (DEC-02 replacement) into main.
2. **PR #293** (#287 replacement) — merge while based on `feat/decisions-availability-repl`, or retarget to main after step 1; both paths simulated clean.
3. **PR #292** (DEC-03 replacement) into main. Its carried file set is disjoint from the other two; the order is for ledger clarity, not dependency.

After each lands, close the superseded original as part of the same step: #274 after #290, #287 after #293, #278 after #292. (This lane deliberately did not close them.)

Working state: composed trees live in `~/workspace/mlb-betting-decrepl` (local branches `feat/decisions-availability-repl` a3299d9, `feat/decisions-claim-auditor-repl` d34f988, `feat/dec00-join-audit-cleanup-repl` 120ad5e); pushes went through the GitHub connector as snapshot commits, sync record at `~/workspace/mlb-betting-decrepl.muse-github-snapshot-sync.json`.
