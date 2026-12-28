# Decision card: feat/contest-stake-rules-and-turn-on

Dec 27, 2026. Read-only check; nothing was deleted, tagged, moved or pushed on this branch.

## Plain language first

The real work on this branch (the contest owner stake rules, one-step turn-on and setup route) was merged to main as PR #338 on Nov 17 (18:26 CST). What is still on the branch is two tiny follow-up commits that only bump the "Last updated" timestamp lines in CONTEXT.md. Nothing of substance is on the branch that is not on main. Deleting it loses only two timestamp edits that main has since moved past.

My recommendation: **delete-safe because landed.** No tag needed.

The audit said "abandon" with the reason "two CONTEXT.md timestamp bumps only." The evidence supports that. No contradiction.

## Facts

- Tip: 0119624148d759678acc20e059711691bbbe04e3, 2026-11-17 19:26:46 -0600, author lmaynor.
- Commits ahead of origin/main: 2 (verified with `git rev-list --count origin/main..origin/<branch>` = 2). Behind main: far (main tip on Dec 27 is 6f90a2cc).
- Merge base with origin/main: f6e8a0740b56fbb0e71c14f6c965d5013ec43c8b, 2026-11-17 18:26:37 -0600. That commit is PR #338's own merge commit (gh: PR #338 state MERGED, mergedAt 2026-11-18T00:26:37Z, merge commit f6e8a074, PR head 63e5954d, title "feat: contest owner stake rules, one-step turn-on, setup route", 17 files). So the branch is "main as of the #338 merge" plus 2 commits.
- The 2 commits (read in full with `git diff`):
  - 7c0365ae 2026-11-17 18:26:57 docs: update CONTEXT.md timestamp. 2 lines changed in CONTEXT.md: line 3 "_Last updated: 2026-11-17 CST_" becomes "2026-11-17 18:26 CST", and the section 16 "_Last updated: 2026-11-02 CST_" becomes "2026-11-17 18:26 CST".
  - 01196241 2026-11-17 19:26:46 docs: update CONTEXT.md timestamp. Same two lines, now "19:26 CST".
  - Net diff against the merge base: 1 file (CONTEXT.md), +2/-2, exactly those two timestamp lines. No other file touched.

## Is any of it on main

- The stake-rules work: yes, via PR #338 (its merge commit f6e8a074 is an ancestor of origin/main; `git merge-base --is-ancestor f6e8a074 origin/main` returned true). WORKSTREAMS row PRD-05 records PRs #337, #338, #339 as MERGED Nov 18, 2026, by Luc.
- The 2 timestamp commits: not on main (7c0365ae is not an ancestor of origin/main). Their effect is not wanted: main's CONTEXT.md line 3 still reads "Last updated: 2026-11-17 CST" and its section 16 line reads "2026-11-02 CST" as of the fetch today. The timestamps are cosmetic; CONTEXT.md differs from the branch's version because main has had many later edits (blob comparison: not identical, as expected).
- Functional search: contest/rules.py, contest/slips.py, contest/store.py, contest/api.py, deploy/setup_contest_scheduler.sh and tests exist on main (the PR #338 file list).

## Registry link

WORKSTREAMS.md grep for the branch name: no hit. Related row: PRD-05 | bankroll-contest (PRs #337, #338, #339 merged Nov 18, 2026). No OPS-15 link. I did not invent any other ID.

## Money-adjacent?

No, on what I verified. CONCEPTS.md on main describes the Bankroll Challenge as "play-money contest ... no real money, no models, bragging rights only"; contest UI copy on main says "Play money only. Nothing is wagered." A grep of contest/rules.py, slips.py, store.py and api.py on main for stripe, payment, deposit and withdraw returned no matches. The only Stripe mention in contest code is a comment in contest-app/lib/contest/access.ts about not disturbing the user's existing Stripe tier field. WORKSTREAMS PRD-05 says any cash prize is collected by Luc personally, off-platform. Caveat: this branch's own unmerged content is only timestamps, so the money question applies to the merged #338 code, which I did not code-review; I only grepped it.

## Risk of archiving as a tag

Low and unnecessary. The branch's unique content is 2 commits whose only change is two timestamp lines. The tip tree includes a CONTEXT.md blob of 374,727 bytes (a different blob than main's), so a tag would retain one extra large-ish blob for no value. No secrets: the diff is two date lines. Nothing identifying beyond the existing commit author lmaynor.

## The audit's recommendation versus the evidence

Audit (GITHUB-BRANCH-AUDIT-REST-2026-12-26.md, DECISION table): "Abandon. The only unmerged commits are two CONTEXT.md timestamp bumps; nothing of substance would be lost." Supported by the diff. The premise check (Dec 27) placed it in Group B (PR merged, remainder to look at); the remainder is now looked at and is trivial.

## My recommendation

**Delete-safe because landed.** The substantive work is on main through merged PR #338; the leftover commits are cosmetic and already superseded. No tag.

## The one-line action Luc would tap

Approve deleting the remote branch: `git push origin --delete feat/contest-stake-rules-and-turn-on` (not run by me; the tip 0119624148d759678acc20e059711691bbbe04e3 stays recoverable from this card and from the reflog/PR #338 history for a limited time).

## Not checked

- I did not code-review the content of PR #338 on main; "play-money" rests on docs, UI copy and a grep.
- I did not check whether a local branch of the same name exists on any machine with extra unpushed commits.
- GitHub's own retention of the deleted ref's objects (how long the tip stays fetchable by SHA) is unproven; the tip SHA is recorded above.
