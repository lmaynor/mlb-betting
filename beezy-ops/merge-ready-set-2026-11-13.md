# Merge ledger: authorized ready set (Nov 13, 2026)

Authorized by Luc in chat Nov 13, 2026 (~16:32 CT): 14 PRs. **13 merged, 1 left open (#270, merge conflict, see below).** Nothing outside the authorized set was merged; no DEC build branch was touched.

Starting main head: `ada59aa864f02006f5a97202572341f456a61bcc`
**Final main head: `e9617dcbfe0377be3ef25e2bf4f70c9069c54826`** (confirmed via list_commits on main after the run)

## Per-PR outcomes, in merge order

| # | PR | Item | Merge commit |
|---|----|------|--------------|
| 1 | #257 | OPS-02 parquet canary | `55694c8ddf3a7a983e2d6c1863d0611bae4f3176` |
| 2 | #258 | DEC-00 N1 ladder-identity fixture | `523055416ffd4434e4ec81719b4418c98a178223` |
| 3 | #259 | DEC-00 N3 claim-auditor fixture | `34931cb9c31df73d59781372fd9bf0a4b25ff3ed` |
| 4 | #262 | DEC-00 N2 event-gate fixture | `2c7d69ba64e9daa1cff928a26460e2fbf4a298c0` |
| 5 | #264 | DEC-00 N5 correction sentinel prep + capture | `c5c0c74baebfb54c53788263293d03eeab93ae96` |
| 6 | #266 | DEC-00 N6 line-verifier fixture + capture | `4ae4a6e0a6a33c81449cedf82b48fd01f9f0a7c3` |
| 7 | #260 | IA-01 step a (S1 amendments) | `b4eeda7948d186fc26470b9f090dea89d2c1ef3f` |
| 8 | #267 | IA-01 step b (S2 stranger-test gate) | `64a5f25c0436c9fd51f7eaed8dd8a9a5d4447ebf` |
| 9 | #268 | IA-01 step c (S3 Picks restructure) | `385a43c8fc0794166974bfe695ad4738de8d2359` |
| 10 | #269 | IA-01 step d (S4 tier settlement) | `39cc32e67946bdadc63ea2c63292d41a38365abe` |
| 11 | #273 | IA-01 step e (S5 cleanup) | `414f1ad0af25ff4ecd2381bfdee7a9e1e6b4d14c` |
| 12 | #276 | IA-01 step f (S6 discovery) | `e2c730a6b60c255d95ae13a7481fbc23eaf19055` |
| 13 | #265 | LAD-02 backend (B1+B2) | `e9617dcbfe0377be3ef25e2bf4f70c9069c54826` |
| 14 | #270 | LAD-02 frontend (B3+B4) | **NOT MERGED — conflict (below)** |

## Merge discipline notes

- Every PR's base/head was re-read immediately before its merge; every merge used a merge commit with `expectedHeadSha` pinned to the re-read head.
- Stacked children did not auto-retarget after their parent merged. Before each, the base was retargeted to `main` via `update_pull_request`, then re-read to confirm the diff was the expected child-only diff (file/commit counts unchanged vs the stacked base): #267 (2 files, 1 commit), #268 (16 files, 1 commit), #269 (9 files, 1 commit), #273 (24 files, 2 commits), #276 (10 files, 1 commit), #270 (18 files, 1 commit; base retarget done, merge blocked by conflicts).
- One interrupted call: the first merge attempt on #258 was aborted by a service restart. State was re-read before retrying (still open, `mergeable_state: clean`, head unchanged) and the retry merged cleanly. No duplicate merge exists.

## Not merged: #270 (LAD-02 frontend)

After #265 merged, #270's base was retargeted to main and GitHub reports `mergeable_state: dirty`. Per instructions it was **not** force-resolved and no frontend code was hand-edited. Conflicting files were enumerated locally with a read-only `git merge-tree` of main head `e9617dcb` against #270 head `e01853fa3444b6862c68130eea63dc843eaa1019` (merge base `47c99e93`, the #265 head): **7 content conflicts**, all where the IA-01 stack (S3/S5/S6) and the ladders frontend both rewrote the /ev and /edge surfaces:

- `beezy-vip/app/edge/cockpit.tsx`
- `beezy-vip/app/edge/edge-client.tsx`
- `beezy-vip/app/edge/page.tsx`
- `beezy-vip/app/ev/odds-filter-sheet.tsx`
- `beezy-vip/app/ev/odds-filters.tsx`
- `beezy-vip/app/ev/odds-results.tsx`
- `beezy-vip/app/ev/use-odds-screen.ts`

`beezy-vip/app/ev/odds-client.tsx` also overlaps but auto-merges cleanly. #270 remains open, head unchanged at `e01853fa`, base now `main`. Route for the orchestrator: a replacement PR that reapplies the ladders frontend (Alt Ladders mode, LadderCard, hybrid seam, `ladderInlineAllowed` guard) on top of current main, preserving the IA-01 S5 cockpit fixes and S6 changes in the files above.

## Post-merge verification on final main head `e9617dcb`

Verification checkout: detached worktree `~/workspace/mlb-betting-merge-verify` at `e9617dcb` (node_modules borrowed from the IA checkout; package.json/package-lock unchanged across the whole merge range, verified by diff).

- **tsc**: `tsc --noEmit` in beezy-vip — clean, exit 0, no errors.
- **Jest (full suite)**: 79/80 suites passed; 1,213 tests passed, 7 skipped, 1 failed. The single failure is the tolerated flake family: `tests/odds-screen.test.ts` › "warm mode switching at 9,000 rows" timing assertion (best-of-7 rebuild 90.7 ms vs the 75 ms budget). Verified standalone as required: `jest tests/odds-screen.test.ts` passes 55/55. No other failures.
- **Python (pinned `~/workspace/.pra-venv`)**: 283 passed, 0 failed across the touched areas: `test_odds_board.py`, `test_game_odds_board.py`, `test_ev_props.py`, `test_ev_props_alerts.py`, `test_ev_props_exec.py`, `test_prop_ladder.py`, `test_game_ladder.py`, `test_alt_ladder_sink.py`, `test_decisions_prep_n1.py`, `test_decisions_prep_n2.py`, `test_decisions_prep_n3.py`, `test_decisions_prep_n5.py`, `test_decisions_prep_n6.py`, `test_parquet_engine.py` (the OPS-02 canary itself passes on merged main).
- **Production smoke** (beezy.fyi, after the Vercel deploy of the new main; the /cheat-sheet redirect and /ev/candidates route are new IA-01 step-c behavior, so these results confirm the new head is live):
  - `/picks` → **200**
  - `/cheat-sheet` → **308 → /picks** (200 when followed)
  - `/ev/candidates` → **200**
  - `/tools` → **404** (still gone, as required)

## Registry follow-ups for the orchestrator

- OPS-02 (#257): awaiting merge → merged.
- DEC-00 (#258, #259, #262, #264, #266): → merged.
- IA-01 (#260, #267, #268, #269, #273, #276): gate-cleared stack → merged; IA-01 complete on main.
- LAD-02: backend (#265) merged; frontend (#270) still open and conflicted — LAD-02 remains partially landed until the replacement PR ships.
