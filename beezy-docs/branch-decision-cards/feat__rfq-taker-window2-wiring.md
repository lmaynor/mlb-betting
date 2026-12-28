# Decision card: feat/rfq-taker-window2-wiring

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## Plain language first

This branch is one commit that connects the "Window 2" shadow rules to the RFQ taker replay tool (an offline tool that replays recorded Kalshi combo quotes and grades what the taker would have done). Its pull request, #348, was closed without merging on Nov 19 because GitHub could not merge it (a history collision). A rebuilt copy of the same files was merged as PR #356 the same day, and that copy is on main today.

The decision: delete this branch. Nothing is lost. I checked the four changed files byte for byte against the merged copy, and they match exactly. The audit said "abandon"; the evidence supports that and is stronger than the audit stated, because the audit only said "superseded", and I can show the content itself is on main.

## What the audit said, and whether the evidence agrees

Audit (REST audit, DECISION section): abandon, superseded by the rebased window-2 line; RES-12's later work does not depend on this commit. Evidence agrees, with one correction: the audit left it open whether the rebased line carried everything. It did (see "Already on main").

## Facts

| Item | Value |
|---|---|
| Tip SHA | 1f0b36ede2170efaa173cba97370c2843e831248 |
| Tip date | 2026-11-19 |
| Commits ahead of origin/main | 1 ("RES-12 PR-A: Window 2 shadow wiring for the RFQ taker harness") |
| Merge-base with origin/main | 4a65bde5e0b7b5482dc4d38943726f2a54175b07, dated 2026-11-19 (this is the head of PR #346, which is on main) |
| Files changed vs merge-base | 4 files, +1266 / -0 |
| PR | #348, state CLOSED, never merged (closed Nov 19 17:47 UTC, head equals the tip) |
| Replacement | PR #356 merged Nov 19 17:32 UTC, merge commit af7ef94dd9dcf8314fadc8fc803f873f801ff2b6, which is an ancestor of origin/main (tested). The replacement commit is 3ddcec3f, titled "...(replaces #348)", also an ancestor of origin/main. |

The PR #348 closing comment (read via gh) says the same: superseded by a replacement PR "carrying identical, rebase-verified files", because this branch has an "add/add history collision that GitHub cannot auto-resolve". The statement in a PR comment is not proof; the byte check below is.

## What it actually holds (read from `git diff <merge-base> origin/feat/rfq-taker-window2-wiring`)

1. ev/kalshi_rfq_taker_replay.py (+604, new file in this diff): the replay and settlement-grading module, plus the Window 2 additions (a Dual-Ledger grading summary: ledger A cap-free, ledger B frozen Window 1 FIFO, ledger W2 shadow; a read-only merge of Window 2 run_day decisions; an evaluable-denominator exclusion flag for KXNBA1Q and KXNCAAFGAME).
2. scripts/kalshi_rfq_taker_replay.py (+165): CLI with a --window2 flag on both subcommands.
3. tests/test_kalshi_rfq_taker_replay.py (+309): the base harness tests.
4. tests/test_kalshi_rfq_taker_window2_wiring.py (+188): the wiring tests.

Why the diff shows the whole harness as new: the branch was built before PR #345 (the harness) merged, so against the Nov 19 merge-base the harness files look new. They are the harness plus the wiring, i.e. the PR #345 content plus the PR-A content.

## Already on main?

Yes, all of it, in the rebuilt commit.

- Compared branch blobs with commit 3ddcec3f (the replacement, on main) for all four files: empty diff for all four, so byte-identical.
- Compared with current origin/main: tests/test_kalshi_rfq_taker_replay.py is identical. The other three differ only because main edited them later (c28c6619 pre-lock wiring, f6030df4 NFL pricing unlocks via PR #366, and others). "Differs" here means main moved on, not that anything is missing.
- The harness commit itself is also on main via PR #345 (merge commit 185c25fc).

## Registry link

beezy-docs/WORKSTREAMS.md row RES-12 (profitable-market engine build; the row names this branch, PR #348 and "PR-A"). The row records PR #348 as OPEN on Nov 19 and does not record the supersession by #356 in the passages I read; I did not read the whole row. Related: RES-12's Window 2 pre-registration. No ID was invented; RES-12 is the only row naming this branch.

## Money-adjacent?

Adjacent, but this branch is not on a money path. I verified:

- The module imports are collections, glob, json, os, typing, and internal ev.* pricing and fee modules. No requests, httpx, urllib, socket or any Kalshi client. A scan of all added lines for network and order calls (requests, httpx, urlopen, .post(, create_order, place_order, submit) found nothing; the only writes are local jsonl files in tests.
- It grades recorded quotes and settlements offline and the Window 2 ledger is labelled "shadow". It places no orders and touches no risk caps in the added lines.
- It reads fixture tapes; it spends no live data credits.

Unproven: I did not run the code. "Offline only" is from reading imports and added lines, not from execution.

## Risk of archiving it as a tag

Moot (not recommended), but for completeness: 49,745 bytes of diff, text only, no data files. A scan of added lines for key, token and private-key patterns matched only test function names; no secrets. Also, GitHub already keeps the tip: `git ls-remote origin 'refs/pull/348/*'` returns refs/pull/348/head at 1f0b36ede2170efaa173cba97370c2843e831248, so deleting the branch does not make the commit unreachable (as long as GitHub retains PR refs, which it normally does).

## My recommendation

Abandon: delete the branch with no tag.

Reasoning: the content is on main byte for byte (via #356), the tip stays reachable through refs/pull/348/head, and a tag would add a duplicate with no recovery value. The audit's "abandon" is right.

## The one-line action Luc would tap

`git push origin --delete feat/rfq-taker-window2-wiring`

(Local copies, if any, are not covered by that command.)

## Not checked

- I did not run any test or the code; the byte-identity and import checks are static.
- I did not verify that PR #356's content is deployed or that Window 2 shadow wiring is running anywhere; main having the code says nothing about runtime.
- I did not read the whole RES-12 row, only the passages naming this branch and PR-A.
- I did not check local-only same-name branches or worktrees on other machines.
- Whether GitHub will keep refs/pull/348/head forever is GitHub's policy, not something I verified.
