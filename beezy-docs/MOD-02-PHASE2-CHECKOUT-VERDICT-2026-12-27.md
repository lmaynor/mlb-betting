# feat/mod-02-phase2: the last held checkout, are its two modified tests real work?

Judgment pass, Dec 27, 2026, shopping-list item 13 (`beezy-docs/SONNET-SHOPPING-LIST-2026-12-27.md` lines 115-119). Method and format follow `beezy-docs/HELD-CHECKOUTS-VERDICTS-2026-12-26.md`. Read-only on git: nothing on the VM or the remote was touched, nothing was deleted or moved. Everything below was checked against `origin` as fetched Dec 27 (origin/main = 6f90a2cc, origin/feat/mod-02-phase2 = 6d717ba7).

Registry items cited (from `beezy-docs/WORKSTREAMS.md`): MOD-02 (phase 2, recalibration + demotions; row line 539), OPS-18 (ci-build-repair; row line 148), MOD-01 (phase 1, serve the real models; row line 538), MOD-04 (state-of-the-art model builds; cluster (e) NFL fringe).

## Corrections to the item text and the cleanup record (read first)

Two statements in the written record do not match what git shows. I am not averaging them away.

1. **The item text says this is "the only held checkout from the identical-content clearances" and the cleanup doc files it with the "15 identical-content" group** (`GITHUB-BRANCH-CLEANUP-2026-12-26.md` line 603 and line 632), described as one of "the local originals of replacement PR branches". For this branch that description is wrong on the remote side. The remote tip 6d717ba7 is not a re-created replacement: GitHub reports PR #370 `MERGED` with `headRefOid` 6d717ba7 (the same commit) and merge commit 6a1b0df7 (`gh pr view 370`, Dec 27). The tip is a plain ancestor of main (`git merge-base --is-ancestor origin/feat/mod-02-phase2 origin/main` returned true; `git log --graph` shows 6d717ba7 as the second parent of 6a1b0df7). What the cleanup doc can still be right about is the local side: the VM checkout's own HEAD may be a different commit object with the same tree. I verified only the remote half of that claim (remote tip tree = 28da55c5ecd9..., matching the "tree 28da55c5" the doc quotes at line 632). The local half is unproven from git (see the last section).
2. **The item asks me to "judge whether the modifications are real work."** They are real work, but it is work that already shipped. The registry says so in so many words (OPS-18 row, `WORKSTREAMS.md` line 148), and git confirms it blob for blob (below). So the premise that the dirty edits might be unshipped work worth saving is not supported by the evidence.

## The plain answer

**Recommendation: DISCARD the two uncommitted test edits, subject to one read-only byte check on the VM that takes seconds.** The most plausible explanation, by a wide margin, is that these two modified files are the OPS-18 CI repair, written in this checkout on Nov 24-25 and shipped to main on Nov 25 by a different route. The checkout directory name is the clue: the registry says OPS-18's working tree is `~/workspace/mlb-betting-ops18` (`WORKSTREAMS.md` line 148, last sentence of the row), which is this exact checkout.

What was read and what happened, in order:

- **Nov 24:** MOD-02 phase 2 (recalibration) was merged to main as PR #370, merge commit 6a1b0df7 (`WORKSTREAMS.md` line 539 agrees: "SHIPPED Nov 24, 2026 - PR #370 merged (6a1b0df)"). The branch's single commit 6d717ba7 touches 8 files and none of them is either dirty test file (`git show --stat 6d717ba7`: ev/daily_projections.py, scripts/mod02_refit_grade.py, tests/test_argon_d3_d4_gates.py, tests/test_mod02_blend_weights.py, tests/test_nba_props_hierarchical.py, tests/test_nhl_props_hierarchical.py, tests/test_prd04_officials.py, tests/test_props_signal_gates.py).
- **Same night:** the build went red on main. The OPS-18 row records the diagnosis: two stale-test failures, no code bugs. One test (`tests/test_nfl_props_hierarchical.py`) still asserted the old NHL engine id after MOD-01 (PR #369) made NHL's engine label truthful; the other (`tests/test_decisions_claim_packaging.py`, the tiny-budget test) had a token budget so close to packaging overhead that its result flipped with the temp-directory path length. Those are exactly the two files this checkout has modified.
- **Nov 25, 04:09 CT:** OPS-18 shipped. Commit f02b4f8a (`[OPS-18] CI build repair`, parent 6a1b0df7) changed exactly those two files, 11 insertions and 4 deletions, merged as PR #371 (f25dc507). The row says "the 2 files [were] snapshot-pushed" because the original branch never reached GitHub, and that "pushed blobs [were] verified identical to the locally verified files (28b5737f..., a2179b84...)". A snapshot push explains why the checkout still shows the edits as uncommitted: they were never committed locally, they were pushed through the API.
- **Today:** main holds those same two blobs: `origin/main:tests/test_decisions_claim_packaging.py` = 28b5737f81bc..., `origin/main:tests/test_nfl_props_hierarchical.py` = a2179b84f511... (`git rev-parse`). The branch tip holds the pre-fix blobs, 752be153 and e6655509, which are precisely the "base blobs" the OPS-18 row says it started from.

So the evidence chain is: same two files, same checkout name, same base blobs, the fix verified green and pushed to main, the fixed blobs present on main today. The only link I cannot see is the VM's actual file contents.

## What the two tests cover

- **`tests/test_decisions_claim_packaging.py`** covers `package_evidence`, the DEC-03 claims-auditor evidence packager (it attaches cited files or directory listings to a claim under a token budget). The test at line 162, `test_package_evidence_tiny_budget_forces_truncation_marker`, checks that a document too large for the budget is truncated and flagged.
- **`tests/test_nfl_props_hierarchical.py`** covers the NFL hierarchical prop engine's wiring into `ev/daily_projections.py`. The test `test_daily_projections_routes_per_stat_through_the_allowlist` (assertion at line 454 on the branch tip) checks per-stat routing through the `NFL_HIER_STATS` allowlist and that NFL flags do not leak into other sports.

## What the diff between the branch tip and main is, for these two files

`git diff origin/feat/mod-02-phase2 origin/main -- <the two files>` is exactly the OPS-18 change and nothing else:

- Packaging test: the fixture document grows from `"A" * 1000` to `"A" * 20000`, and the budget moves from `budget_tokens=150` to `1000`, with a comment explaining the path-length flip.
- NFL test: the stale line `assert dp.engine_id("nhl") == dp.ENGINE` becomes `monkeypatch.delenv("NHL_TRAINED_PROPS", raising=False)` plus `assert dp.engine_id("nhl") == dp.ENGINE_NHL_HIER`. `ENGINE_NHL_HIER` is `"hierarchical_v1"` (`ev/daily_projections.py` line 97 at the tip).

## Is the branch's content on main?

Yes, with one qualification for later evolution.

- The tip is an ancestor of main, so every commit is in main's history.
- Of the 8 files the branch changed, 5 are byte-identical on main today by blob comparison (scripts/mod02_refit_grade.py, tests/test_argon_d3_d4_gates.py, tests/test_mod02_blend_weights.py, tests/test_prd04_officials.py, tests/test_props_signal_gates.py) and 3 differ.
- The 3 that differ are `ev/daily_projections.py`, `tests/test_nba_props_hierarchical.py`, `tests/test_nhl_props_hierarchical.py`. Main moved on after the merge; the MOD-02 values themselves are still in main (`ev/daily_projections.py` lines 245-246 and 263 on origin/main: nba blocks 0.03, nhl sog 0.29, nhl trained points 0.43). The two test-file differences are the MOD-04 cluster (e) NFL change (commit ff4335b8, Nov 25) rewriting one NFL `blend_c` assertion each, which is later work, not a loss of the MOD-02 content.
- Whole-tree diff tip versus main is 2,232 files, which is just seven weeks of later work, not a discrepancy.
- The remote branch is still present at tip 6d717ba7 (`git ls-remote`, Dec 27).

## Tests run (scratch copies, not in the repo)

Scratch trees from `git archive` of the tip and of main, in the session scratchpad. Python 3.14.7 and pytest 9.1.1 from `/Users/lmaynor/mlb-betting/.venv`, empty HOME. The two test files, 65 tests each run:

| Tree | Result (test temp dir under the home directory) | Notes |
|---|---|---|
| Branch tip 6d717ba7 | 1 failed, 64 passed | failing test: `test_daily_projections_routes_per_stat_through_the_allowlist`, `AssertionError: assert 'hierarchical_v1' == 'empirical_ewm_v2'` at line 454 |
| origin/main | 65 passed | no failures |

Two more observations, both consistent with the OPS-18 diagnosis:

- With the default (long) scratchpad temp path, the tip also failed `test_package_evidence_tiny_budget_forces_truncation_marker` (3 failed, 62 passed), while main passed that test. That is the path-length flip the OPS-18 row describes, reproduced here.
- `test_package_evidence_directory_pointer_attaches_listing` failed on both tip and main whenever the temp dir was under macOS `/tmp` (which resolves to `/private/tmp`) and passed once the temp dir was moved to a home-directory path. It is an environment effect of this laptop, identical on both trees, unrelated to this branch; I did not investigate its cause.

This shows the branch tip as committed has a red test that the OPS-18 edit cures, which is what the dirty edit most plausibly is. It does not show what is in the VM's files.

## Keep or discard

**Discard, after a seconds-long check that the VM files are the OPS-18 blobs.** Reasoning:

1. The branch is fully merged (PR #370) and the remote branch is still pending deletion only because this checkout blocked it, per the cleanup doc line 632.
2. The dirty files match the OPS-18 fix on every observable: file names, base blobs, the stale assertion and brittle budget visible in the tip's test run, the checkout name given as OPS-18's working tree in the registry, and the registry statement that the fix reached main by snapshot push rather than from a local commit.
3. The registry also says the OPS-18 fix was verified green twice in full-suite runs (5,419 passed / 2 skipped, and 5,418 passed / 3 skipped; `WORKSTREAMS.md` line 148). That is the registry's claim; my own run covered only these two files.
4. Even if the VM copy were something else, the blast radius is tiny: two test files, about 15 changed lines against known blobs, and the earlier method already preserves a patch of each dirty checkout before removal.

The check Luc or a VM-side session should run first (read-only, nothing is modified):

```
cd ~/workspace/mlb-betting-ops18
git hash-object tests/test_decisions_claim_packaging.py tests/test_nfl_props_hierarchical.py
git status --short
git stash list
```

- If the two hashes print `28b5737f81bceb33181d66fc6f590f1c2c298699` and `a2179b84f5117e73a961c2687f45764fb93a3994` (the main blobs) and `git status` shows only those two files: it is confirmed the OPS-18 fix. Discard.
- If either hash differs, save `git diff` of that file as a patch in `~/workspace/beezy/held-checkout-archives/` and read it before deciding; the diff then shows what changed after the OPS-18 push (a later edit, a debug line, or another fix).

Either way, saving a patch first is cheap, and it matches how the other 15 dirty checkouts were handled.

## What this decision is, for Luc

Luc's decision is whether to release the hold on the branch and its two checkouts. My recommendation if the VM check comes back clean: retire the `mlb-betting-ops18` checkout (discarding the two edits), retire `mlb-betting-mod01` (clean, tree 28da55c5, nothing at risk), and delete remote `feat/mod-02-phase2` (merged, ancestor of main, tip unchanged). The deletion and retirement are still Luc's to approve; nothing was done in this pass.

A side note, not a decision: the registry gives OPS-18 two checkouts with similar names. `mlb-betting-ops18` is the CI-repair working tree discussed here. `mlb-betting-ops18fix` (branch fix/restore-ops18-assertion) was a different one-assertion restore, already archived and retired (tag `archive/fix-restore-ops18-assertion-2026-12-26`, `HELD-CHECKOUTS-VERDICTS-2026-12-26.md`). I fetched that tag: its `tests/test_nfl_props_hierarchical.py` blob equals main's a2179b84, its packaging test file is still the old 752be153. That tag is therefore not a second copy of the dirty files here, and does not change this verdict.

## What could not be checked from git alone

- **The actual contents of the two modified files on the VM.** I cannot see `~/workspace/mlb-betting-ops18`. The conclusion that they are the OPS-18 fix is an inference from the registry, matching base blobs, the stale assertion on the tip, and the checkout name. It is probable and unproven until the hash check above is run.
- **The local HEAD of the ops18 and mod01 checkouts.** The cleanup doc says its tree equals the remote tip's tree (28da55c5). I confirmed the remote tip's tree is 28da55c5ecd9 and nothing about the local side. The local HEAD commit object is not on GitHub, so it also cannot be inspected here.
- **Whether the VM files changed after the OPS-18 push.** Modification times and any edits after Nov 25 are invisible to git. A later debug edit on top of the OPS-18 fix would show as a hash mismatch.
- **Stashes and untracked files in the VM checkouts.** The cleanup doc says no stash; I did not verify it.
- **My own test runs cover two test files, not the suite.** The registry's full-suite green claims (OPS-18 row) are quoted, not rerun. The Python was 3.14.7 locally; the registry notes CI uses 3.11.
- **GitHub Actions status for f25dc507.** The OPS-18 row itself says the connector has no Actions-runs tool; I did not check CI either.
- **Why the directory-pointer packaging test fails under macOS /tmp.** Same on tip and main, so not caused by this branch, but unexplained.
