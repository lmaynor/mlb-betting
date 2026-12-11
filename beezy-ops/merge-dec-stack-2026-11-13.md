# DEC stack + #261 merge run — Nov 13, 2026 (evening)

Authorized by Luc 20:49 CT Nov 13, 2026 ("Do everything and let's do the merge").
Scope: #263, then #271, #272, #274, #275, #277, #278, #279, then #261. Nothing else.
Starting main: `98bf64f4`. **Final main: `60d2f93b1f39faad9a3fde60031a32a82fb5e28d`.**

## Result: 7 of 9 merged; #274 and #278 left open on real conflicts

| Order | PR | Item | Result | Merge commit |
|---|---|---|---|---|
| 1 | #263 | Decisions client | MERGED (this run) | `c0e642bfe58ad58267ad890f3fa7c3dbf06eda4e` |
| 2 | #271 | DEC-01 settlement auditor | MERGED (this run) | `a7a2ee82277692e588b15cd2c35448e6d7661e71` |
| 3 | #272 | DEC-04 compliance gate | MERGED (parallel, see note) | `30e86e13147e838a5026f649f3a0ed1abc449e1c` |
| 4 | #274 | DEC-02 availability + line-change | **LEFT OPEN — conflict** | — |
| 5 | #275 | DEC-06 correction sentinel | MERGED (parallel, see note) | `82b1c3e48ea6a2a93df5fe157a2b5a0f0e859840` |
| 6 | #277 | DEC-05 ladder adjudicator | MERGED (parallel, see note) | `13e6f8c8d793a15e3ce0d3f44e9325f3ab6cc7d2` |
| 7 | #278 | DEC-03 claims auditor | **LEFT OPEN — conflict** | — |
| 8 | #279 | DEC-04 weather | MERGED (parallel, see note) | `382d3c556022543345953105cb2b9705b7fb6ee4` |
| 9 | #261 | MIN-02 Arm T machinery | MERGED (parallel, see note) | `60d2f93b1f39faad9a3fde60031a32a82fb5e28d` |

## What happened during the run (read this)

This run executed exactly two merges itself: #263 and #271, each re-read immediately before merging with `expectedHeadSha` pinned (#263 head `1f00298d975c`, after retargeting its base from feat/decisions-fixtures-prep to main — the retargeted diff was unchanged at 32 files, confirming the fixtures content was already fully on main; #271 head `d8db927dcbbd`).

While this run was working, merge commits for #272, #275, #277, #279, and #261 appeared on main in stack order, executed outside this session (consistent with Luc merging from the GitHub app in parallel). Each was verified after the fact: PR state closed with merged=true, head SHAs matching the pre-run record (including the gate-fix heads #275 `44543aa25d7c`, #277 `1dbab38fa543`), and the merge commits sit on main in the order above. No PR was double-merged; the two merges this run attempted against already-closed PRs (#272, #279 retarget calls) were rejected by GitHub ("Cannot change the base branch of a closed pull request") and changed nothing.

Stack mechanics, for the record: the DEC branches were cumulative composed stacks, not isolated diffs. #271's branch carried prep + client + sibling content beyond DEC-01 (its changed-file list runs to 39, not just the settlement files). That is why siblings cross-landed, and why the two remaining PRs now conflict: their copies of the shared prep modules differ from the copies that landed via siblings.

## Left open, with conflict files (merge-tree vs final main `60d2f93b`, refs verified to the exact PR heads)

- **#274 (DEC-02), head `f7be96ebbb34` — 2 conflicts, both add/add:**
  - `ev/decisions_prep/n6_line_verifier.py`
  - `tests/test_decisions_prep_n6.py`
  The branch's copies carry the Q3 conditional class-prong exemption (the gate fix in `prep_n6.gate`); main's copies came in via a sibling without it. Consequence: **the DEC-02 availability route and the exemption fix are NOT on main.** Recovery is the #280 pattern: a replacement PR composed over current main.
- **#278 (DEC-03), head `b18f86fefe17` — 1 conflict, add/add:**
  - `ev/decisions_prep/n3_claim_auditor.py`
  Consequence: **the DEC-03 claims-auditor route (with the evidence-chain packaging fix) is NOT on main**; only the prep module is, in its sibling version. Same replacement-PR recovery.

Neither PR was force-resolved or hand-edited. Both remain open at their recorded heads; #278's base was retargeted to main during the run, #274's base was auto-retargeted to main by GitHub.

## What is on main now

Client (#263), DEC-01 settlement auditor, DEC-04 compliance gate, DEC-04 weather, DEC-05 ladder adjudicator (frozen diagnostic, applied=False), DEC-06 correction sentinel, all DEC-00 prep modules and fixtures, and the MIN-02 machinery (#261). Not on main: DEC-02 and DEC-03 route code (see above).

## Verification on final main `60d2f93b` (detached worktree)

- **tsc `--noEmit`: clean**, exit 0.
- **Jest full suite:** 81/82 suites; 1,234 passed / 7 skipped / 2 failed. Both failures are the tolerated odds-screen computeMiddles timing budgets under load; standalone re-run of `tests/odds-screen.test.ts` passes **56/56**.
- **Python, pinned `~/workspace/.pra-venv`:** all decisions-matching suites **222 passed, 0 failed**; settlement auditor + compliance gate + settlement suites **151 passed, 0 failed**.
- **Production smoke:** /picks 200, /ev 200, /edge 200, /ev/candidates 200, /tools 404, /cheat-sheet 308 → /picks. All correct.

## Follow-ups (not done here)

1. Replacement PRs for #274 and #278 composed over current main, preserving the gate fixes (exemption in `prep_n6.gate`; DEC-03 packaging), then close #274/#278 as superseded. Luc's go required, same as #280.
2. Registry rows for DEC-02 and DEC-03 should read "partially landed: prep on main, route held in open PR" until the replacements land.
