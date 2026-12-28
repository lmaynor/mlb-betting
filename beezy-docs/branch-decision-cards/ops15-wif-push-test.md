# Decision card: ops15-wif-push-test

Dec 27, 2026. Read-only check; nothing was deleted, tagged, moved or pushed on this branch.

## Plain language first

This branch is a throwaway test. It adds one file, OPS15_PROBE.txt, containing the single word "probe", to prove that a push to GitHub worked during the OPS-15 cost-efficiency work (the one that moved jobs onto GitHub Actions using a keyless Google sign-in, "WIF"). The test did its job on Nov 16; the file was never meant to go to main, and it is not on main. Deleting the branch loses nothing: the one file is six bytes of the word "probe".

My recommendation: **abandon (delete); no tag.** The audit says the same, and the evidence supports it.

## Facts

- Tip: 7668583285e33540217db3308f15bfc020ed2219, 2026-11-16 16:52:13 -0600, author lmaynor, message "test: plain file probe (OPS-15)".
- Commits ahead of origin/main: 1. Merge base aa7a30e8cbeaf79c7addb4fa35a1351da13bfa61, 2026-11-16 09:50:00 -0600 (same day).
- Diff against the merge base: 1 file, OPS15_PROBE.txt, +1 line. Content read: `probe` (6 bytes including newline).
- No PR exists for it (the audit says none; the premise check records "none").

## Is any of it on main

No. `git rev-parse origin/main:OPS15_PROBE.txt` fails (file does not exist on main) and `git log origin/main -S"OPS15_PROBE"` returns nothing. That is the intended state for a probe. Functional need: none; nothing depends on the file.

## Registry link

WORKSTREAMS.md grep for ops15-wif-push-test, OPS15_PROBE, "probe" and "push test": no hit by branch name. Related row: **OPS-15 | gcp-deep-efficiency** (COMPLETE Nov 16, 2026). That row says WIF went LIVE on Nov 16 (pool github-actions, provider pinned to repository lmaynor/mlb-betting, mlb-betting-sa granted workloadIdentityUser, no stored key) and records that the GitHub connector lacks Workflows permission so writes to .github/workflows/* return 403 while "plain files write fine", and that the VM had no git-push credentials; the staged workflow went through branch ops15-an-daily-actions, PR #332. The probe's name ("plain file probe") matches that finding (plain files push fine). The link between this exact branch and that finding is my inference from the name, date and commit message, not a stated record. Related live remote branch also seen: ops15/bp-live-parallel (not in my scope).

## Money-adjacent?

No. A 6-byte text file. The surrounding OPS-15 work touches cloud cost and credentials (WIF), but this branch changes no workflow, secret, IAM or code; I read the whole diff.

## Risk of archiving as a tag

None practically, but pointless. The commit is 281 bytes and the blob is 6 bytes; every other object in its tree is already on main (it was cut from main's tip that morning). No secrets, no identifying content beyond the author lmaynor and a GitHub noreply email already on every commit. If Luc wants a trace, the SHA in this card is enough.

## The audit's recommendation versus the evidence

Audit: "Abandon. It is a plain file probe created to test pushing." Supported by the diff and the registry context. No contradiction.

## My recommendation

**Abandon.** Delete the remote branch; no archive tag.

## The one-line action Luc would tap

Approve deleting the remote branch: `git push origin --delete ops15-wif-push-test` (not run by me; tip 7668583285e33540217db3308f15bfc020ed2219 recorded above).

## Not checked

- Whether a local branch of the same name exists on any machine with extra commits.
- Whether the push test's outcome is recorded anywhere beyond the OPS-15 row (I found no direct record).
- I did not verify the WIF setup itself; those statements are the WORKSTREAMS row's words.
