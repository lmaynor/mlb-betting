# Decision card: fix/daily-card-tweet-nfl-headshots-offshore

Dec 27, 2026. Read-only audit of origin refs and GitHub PR records. Nothing was deleted, tagged, moved, pushed to or merged.

## Evidence contradicts the audit (read this first)

The audit (GITHUB-BRANCH-AUDIT-REST-2026-12-26.md, row for this branch) says "abandon" and calls the remainder "October card polish." The recommendation is right but the description is not. The remainder is not polish: it is one specific commit, 9b50f09f, which is the exact content of merged PR #104 (fix/offshore-everywhere). Nothing on this branch is unmerged. Every commit's content is on main.

## Plain language

This branch is a pile of three October 21 fixes to the daily picks card and the picks screens: fit all picks in the post, show NFL player photos, and stop showing offshore sportsbooks (Bovada, BetOnline and similar) as places to bet. Two of the three commits went to main in PR #102 on Oct 21. The third commit went to main as PR #104 about 40 minutes later (a separate branch, fix/offshore-everywhere, carried it). So the whole branch is already on main. Main has since been edited a lot (it is Dec 27), which is why the files are not byte-identical. Deleting this branch loses nothing.

## Facts

- Tip: 9b50f09f48ef2e20994bb9a8c13155a50c07a65b, Oct 21, 2026 13:49 -0500.
- Commits ahead of origin/main (6f90a2cc, Dec 27): 3 (`git rev-list --count origin/main..origin/<branch>`). Merge base aecf6aed, Oct 20, 2026 (PR #100 merge).
- The three commits:
  - 55c9aeb9 fix(daily-card): fit all 5 picks in the post, NFL headshots, hide offshore books
  - 7c09d4ec fix(edge): NFL headshots in the cockpit (server-resolved nfl.com token by name + team)
  - 9b50f09f fix: hide offshore books everywhere they were still shown
- PR #102 ("fix(daily-card): all 5 picks in the post, NFL headshots, suppress offshore books"): MERGED Oct 21 18:20 UTC into main, 13 files, head 7c09d4ec (the branch's SECOND commit), squash merge 87639845, which is an ancestor of origin/main. Verified: the squash commit's patch-id equals the patch-id of `git diff aecf6aed 7c09d4ec`, so #102 carried exactly commits 55c9aeb9 + 7c09d4ec, nothing more or less.

## What the remainder (beyond PR #102) holds

The remainder is exactly commit 9b50f09f: 12 files, +60/-15. The 20-file total in the premise-check table is the union of #102's 13 files and these 12 (5 overlap).

Files: beezy-vip/app/edge/cockpit.tsx, app/ev/ev-client.tsx, components/picks/market-prices.tsx, lib/board-rows.ts, lib/cockpit-headshots.ts, lib/offshore.ts (new helpers `isOffshore`, `onshoreQuotes`), lib/top-picks.ts, tests/offshore.test.ts, ev/props.py, mlb/runners/public_api.py, tests/test_ev_props.py, tests/test_public_api.py.

I read the diff stat and compared patches rather than reading every hunk, because the identity test is stronger:

- `git patch-id --stable` of 9b50f09f = 8e02b0a7000e156b7148b2ba9843ecfd6ac6c054, identical to the patch-id of 72c195ee (merge commit of PR #104, "fix: hide offshore books everywhere they were still shown", merged Oct 21 19:01 UTC, head branch fix/offshore-everywhere, head 0acef61e). Same patch, same 12 files.
- All 12 files have the blob that 72c195ee has, equal to the branch tip's blob.
- 72c195ee is an ancestor of origin/main (`git branch -r --contains 72c195ee` includes origin/main).

## Is it on main

Yes, by two routes (PR #102 and PR #104).

- Blob comparison of the 20 files changed vs the merge base against origin/main: 2 byte-identical (tests/cheat-sheet-post.test.ts, tests/offshore.test.ts), 18 differ because main edited them later. 0 absent. (The premise check table said 2 identical / 17 changed / 1 absent; I counted against `origin/main...branch` file list and found 0 absent; the table's "absent" count is not reproduced, treat that small difference as unresolved.)
- Functional search on origin/main:
  - beezy-vip/lib/offshore.ts exists with `OFFSHORE_BOOKS`, `isOffshore`, `onshoreQuotes` and a later, extended `isJunkBook` / `suppressJunkBooks` that keeps Pinnacle as a sharp reference (a later change, so main has moved beyond this branch's version).
  - ev/props.py has `OFFSHORE_BOOKS` (line 36).
  - beezy-vip/lib/cockpit-headshots.ts `withHeadshotIds` resolves NFL `headshot_id` by name + team; `headshot_id` is in lib/types.ts.
  - beezy-vip/lib/cheat-sheet-post.ts has a 280-character hard cap with a fit loop (so the "all picks in the post" behavior exists; the exact mechanism was later reworked by main and is no longer "5 picks fixed").
- Later main commits touching these files (examples): MOD-01 through MOD-04 (Nov 24-25), PRD-04 slices (Nov 15), IA S3 (Nov 13). So this branch's versions are older than main's.

## Registry link

No WORKSTREAMS.md row names this branch, PR #102 or PR #104 (the work predates the registry's IDs; grep for offshore, headshot, daily card, cheat-sheet and tweet found only unrelated rows). Loosely related, for context and not as a claimed link: IA-07 (daily-card screenshot pass, Nov 15) and PRD-02 (daily-card funnel audit, Nov 15) are later daily-card work. OPS-65 is the Dec 6 GitHub structure review. I am not inventing an ID for this branch.

## Money-adjacent?

Adjacent, not execution. The daily card and cheat-sheet post publish the model's top picks (including prices and the book to bet at), and ev/props.py plus mlb/runners/public_api.py decide which sportsbook quotes are shown. The change hides offshore books, which is a user-protective filter. What I verified: the diff for 9b50f09f is identical to merged PR #104; I found no order placement, stake or bankroll code in the added lines (diff stat shows only UI helpers, EV filtering and tests; I did not read every hunk of the 18 later-edited main files). Nothing here places a bet. Whether production currently serves it correctly is unproven by this card (not checked against live site).

## Risk of archiving as a tag

Not needed, so no risk, but for completeness: size is trivial (3 commits, 173 added and 52 removed lines across 20 files). A secret-pattern grep over added lines (sk_live, api_key, secret, AKIA, private-key header) found no secrets; the only "token" strings are comment text about the nfl.com image token. This is a regex check, not an audit.

## The audit's recommendation and whether evidence supports it

Audit: Abandon; the offshore fix landed through fix/offshore-everywhere; the rest is October card polish. Evidence: the offshore claim is correct (patch-id identical, PR #104 merged). The "rest is card polish that did not land" claim is not right: the rest (55c9aeb9, 7c09d4ec) is PR #102, merged to main. The recommendation to drop the branch is supported; the stated reason is incomplete.

## My recommendation

Delete-safe because landed. No tag. Both PRs (#102, #104) are merged and their merge commits are ancestors of main, and the branch tip's three commits are fully covered by them (commit 3 by patch-id equality; commits 1 and 2 by #102's patch-id equality). Archiving would preserve nothing that GitHub does not already hold in the merged PR records.

Caveat, labeled: I assume the audit's delete-safe group concept applies here; this card does not touch the delete itself.

## Exact action for Luc to tap

`git push origin --delete fix/daily-card-tweet-nfl-headshots-offshore` (approve as part of the delete-safe group; GitHub's PR #102 and #104 pages keep the commits restorable via the "Restore branch" button for closed PRs).

## Not checked

- I did not read every hunk of the later main edits to these files; "functionally on main" rests on blob history, key-symbol greps and the identical patch-ids.
- Live production behavior of the daily card and offshore hiding (nothing deployed was inspected).
- Local-only commits on a same-named local branch on any machine.
- Whether PR #102 and #104's CI status was green (not needed for the decision).
- The small difference between the premise-check table's "1 absent" and my count of 0 absent.
