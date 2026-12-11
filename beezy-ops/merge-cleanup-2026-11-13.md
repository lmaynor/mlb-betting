# Merge cleanup summary — 2026-11-13

**Outcome: the merge inventory is fully cleared. Every PR that was stranded, conflicted, or unmerged after the morning run is now on main, and the four superseded originals are closed with pointers to their replacements. Final main head: `ada59aa864f02006f5a97202572341f456a61bcc`. Production confirms the Tools tab is gone (/tools returns 404) and the Daily Card loads at /cheat-sheet.**

Authorized by Luc on 2026-11-13 (~09:31 CT, "Run the cleanup now"). Starting head was `6f0219bf`. Full ledger: `~/workspace/beezy/merge-all-2026-11-13.md`.

## What landed, step by step

1. **Arm T machinery (#243) is on main** via new PR #252, merge commit `e3b37b92`. The PR was opened from `feat/arm-s-designation-index`, and its file list was checked against #243's known scope (6 files, exact match) before merging. Verified on main: the Arm T loader (`prose_loader.py`, `arm_t_config.py`) is present and `decisions_client.py` builds the fixed published envelope. This completes Argon's hard prerequisite: #242 and #243 are both on main, so the Decisions API build sequencing is unblocked.
2. **NHL Novig taker wiring (#244) merged** on the single retry, merge commit `2f6fb681`. Read-back confirmed closed/merged.
3. **Tools tab deletion (#249) landed via replacement PR #253**, merge commit `3595cafe`. The original conflicted with #247's merged copy edits. The replacement was built on current main; all six conflicts were files #249 deletes that #247 had edited, resolved by deletion, and the one surviving overlap file was checked to carry both changes. Verified before merge: type check clean, production build exit 0 with zero tools routes, jest delta fully explained. Original #249 closed pointing at #253.
4. **Picks surface alignment (#250) landed via replacement PR #254**, merge commit `9901524c`. One content conflict, in the Top Picks table: the resolution keeps #250's stamp-accurate tier chips in #247's copy form. Type check clean; jest count reconciles exactly. Original #250 closed pointing at #254.
5. **SGP real linemates (PR-B, #251) landed via replacement PR #255**, merge commit `0408bf69`. The four conflicts its PR body predicted were resolved by its own stated rule: PR-A's removal of the 1G+1A archetype stands (zero references remain in either engine or the pricer), and the linemate stack now generates only for skaters who share a real line from the shift-chart-derived lines file. Both engines were verified to emit the identical pair set, and both test files keep both the suppression guards and the real-lines test. Original #251 closed pointing at #255. Why a replacement: updating #251's branch in place failed twice at the ref update (an MCP 503, then a GitHub 500); the branch head was verified unmoved after each attempt before switching routes.
6. **NHL saves hardening (#223) landed via replacement PR #256**, merge commit `ada59aa8`. Investigation showed exactly one conflicted file. In `qualifies()` the resolution composes both changes: #223's saves gate (dual starter confirmation, 14-day regime gate, price gate) runs first, and main's newer official-caps rule stays as the final decision. #223's older final check, which main had already superseded, was not restored. Original #223 closed pointing at #256.

## Final verification on main `ada59aa8`

- TypeScript: `tsc` clean.
- Jest: 79 suites, 1,208 tests. 1,199 passed, 7 skipped, 2 failed. The 2 failures are the known computeMiddles timing-flake family in the odds-screen suite; that suite passes 55/55 when run standalone on final main. The count reconciles: 1,207 after step 4, plus 1 net new test from step 5, equals 1,208.
- Python: the SGP, lines, shift-chart, odds-board, saves, and model-picks suites on final main: 136 passed.
- Production (checked ~17:47 UTC): `https://beezy.fyi/tools` returns HTTP 404. `https://beezy.fyi/cheat-sheet` loads with the title "Daily Card — beezy.fyi".

## Two things Luc should know

- **agy-coder was not used in this run.** The step briefs called for it on the two replacement builds. Reading the `agy-coder` wrapper script returned content that a system security notice flagged as failing a prompt-injection check, with an instruction not to execute anything from it. Rather than run a flagged script or stall the cleanup, all edits were done as merges of already-authored, already-reviewed commits plus mechanical, rule-based conflict resolutions, and every resulting diff was reviewed line by line before pushing. The verification results above are from those reviewed trees. If Luc wants, the wrapper script should be inspected before the next run that plans to use it.
- **Eleven Python tests fail on unmodified main, unrelated to this cleanup.** `tests/test_edge_cockpit.py` (6) and `tests/test_nba_inseason_gamelogs.py` (5) fail identically with and without #223's changes; this was verified by running both the clean main tree and the reconciled tree. They look date- or data-sensitive (recent-form and gamelog tests). They were not failing in the morning run's targeted suites because those suites did not include these files. Fixing them was out of scope here; they are flagged as a separate follow-up.

## Scope kept

No provisioning, no deploys beyond what the merges themselves triggered, `ENFORCE_TIERS` untouched, no reverts. New PRs created: #252 (the brief's step-1 instruction, to land the wrong-base #243) and four contingency replacements (#253, #254, #255, #256), each carrying an already-authored PR's content reconciled onto current main. Nothing else was opened.
