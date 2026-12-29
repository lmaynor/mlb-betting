# C6: Branch disposition pass (list only), Dec 28, 2026

Branch: beezy-ops/sonnet-fleet-c6-branch-dispositions. Based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0. Compared against origin/main at 6f90a2cc and the docs branch at 30553be0 (fetched Dec 28 2026). Read-only: zero branches were modified, deleted, tagged, or pushed to other than this report branch.

## Counts by classification (top line)

| Classification | Branches |
|---|---:|
| delete-safe (content reachable from main and the docs branch) | 144 |
| unique-work (content on no other branch) | 0 |
| Total classified | 144 |

Breakdown of the 144 by proof type:

| Proof | Branches |
|---|---:|
| Tip is an ancestor of origin/main (commits themselves are on main) | 135 |
| Not an ancestor, but the tip's whole file tree is byte-identical to a commit on main (squash or re-merge case) | 9 |

Every one of the 135 ancestors is also an ancestor of the docs branch (the docs branch is main plus 46 commits, 0 behind, so anything on main is on the docs branch). Zero branches needed the "unique-work" label.

## Plain language

What I did: took the 144 branches that were still blocked on local checkouts after the Dec 26 cleanup (142 from the 220-run skipped list plus the 2 held from the 211-run, feat/res17-betmgm-under-shadow and feat/mod-02-phase2), and re-proved each one against origin/main from scratch with a script, using three independent kinds of evidence instead of trusting the parent's earlier triage.

What happened: all 144 re-verify as delete-safe on the remote side. 135 are plain ancestors of main. The other 9 are not ancestors but their entire tree equals a tree that main already had, so nothing on them is missing from main. No branch tip has moved since the Dec 27 triage (0 of 144 drifted). This agrees with the parent's earlier triage (135 and 9); I found no disagreement.

What it means: nothing is stranded on the remote side of any of these 144. Deleting the remote branch refs loses no commit that is not already on main. The "delete-safe" label here is about the remote branch ref only.

What it does NOT mean (important): the reason these were "blocked" is local checkouts. I cannot see any of those checkouts from this Mac (the Mac has no ~/workspace; `git worktree list` here shows only fleet and agent worktrees, none on any of the 144 branch names, and no local branch of those names exists in this clone). Uncommitted edits, untracked files, stashes, or local-only commits inside a VM checkout are unassessed. The one-pass read-only VM spec for that is section 4 of beezy-docs/CHECKOUT-TRIAGE-2026-12-27.md (branch beezy-ops/sonnet-checkout-triage). Dispositions below are recommendations for Luc, not actions.

Decision needed from Luc: whether to authorize remote deletion of these refs, ideally after the VM checkout pass. Nothing here forces order. If a belt-and-braces record is wanted, each PR-backed branch tip also stays reachable at refs/pull/N/head on GitHub (512 pull refs exist), and the 135 ancestors are reachable from main itself.

## Method (scripted; rerunnable)

Files (committed beside this report): beezy-docs/fleet-2026-12-28/C6-assets/classify.py (main classifier), spotcheck.sh (independent plain-git recheck), spotcheck.out (its output), c6-results.json (per-branch raw results). The branch list is the 142 names in the table of CHECKOUT-TRIAGE-2026-12-27.md section 3 plus the two named above. PR state came from `gh pr list --repo lmaynor/mlb-betting --state all --limit 2000 --json number,headRefName,state,mergedAt,headRefOid,baseRefName` (512 PRs returned); classify.py reads that JSON from a local path.

Per branch, classify.py computed:
1. merge-base with origin/main; commits ahead of main (`rev-list --count main..branch`) and ahead of the docs branch; ancestor of main / of docs.
2. Tree match: the branch tip's tree hash against the tree hash of every commit on main and on docs.
3. Commit-level patch-ids: `git patch-id --stable` of every non-merge commit in main..branch against all patch-ids of non-merge commits on docs (cherry-pick / rebase evidence).
4. Cumulative patch-id: patch-id of the single diff merge-base..tip against the patch-id of every commit on main (squash-merge evidence).
5. Per-file reachability: for each file the branch changed vs its merge-base, is the tip blob identical to the docs-tip blob at that path, or does that (path, blob) pair appear anywhere in docs history; a deletion counts as covered if the path is absent at docs tip. Anything failing all of these would be listed as a unique file.
6. PR state and whether the PR head SHA equals the branch tip.

Rule: delete-safe if ANY of (ancestor of main or docs) / (tip tree equals a main or docs commit tree) / (all own commit patch-ids on docs) / (cumulative patch-id equals a main or docs commit) / (every changed file's blob reachable in docs history) holds. unique-work otherwise, with the failing commits and files named. No row needed the unique-work path.

Independent recheck: spotcheck.sh uses only `git merge-base --is-ancestor` and a tree-hash lookup over `git log` of main (no python, no patch-ids). Its output (spotcheck.out): `ancestor=135 tree_identical=9 not_proven=0`. It matches classify.py exactly.

## Spot-check rule

For every delete-safe row below the evidence is the comparison that proves reachability, not the PR label. A reader can reproduce any row with two commands:
- ancestor rows: `git merge-base --is-ancestor origin/<branch> origin/main` exits 0.
- tree-identical rows: `git rev-parse origin/<branch>^{tree}` equals `git rev-parse <main-commit>^{tree}` for the main commit named in the row (all 9 listed in the table below, and also in spotcheck.out with full SHAs).
Merged-PR status is shown only as corroboration. Where a PR was not merged (ops-121, PR #458 closed) or never existed (aut-11-max-coverage), the tree match plus the per-file check is the proof.

## The 9 non-ancestor branches (the only ones that needed more than ancestry)

| Branch | Tip | Main commit with identical tree | Own commits ahead | Files changed vs merge-base | Unique files | PR |
|---|---|---|---:|---:|---:|---|
| beezy-ops/ops-121-live-betting | dc7523f | 97cbc783 | 8 | 139 | 0 | #458 CLOSED unmerged, head == tip |
| beezy-ops/ops-143-onboarding-redesign | 86ab087 | 76cf40bb | 8 | 53 | 0 | #448 merged Dec 9 |
| beezy-ops/ops-144-crossing-performance | 4f178a2 | 6f93df38 | 2 | 12 | 0 | #449 merged Dec 9 |
| beezy-ops/ops-148-protect-csp | 7e0eb01 | 690e448e | 1 | 6 | 0 | #451 merged Dec 9 |
| beezy-ops/ops-151-clerk-oidc-crossing | 44eea63 | 2d6d4828 | 1 | 8 | 0 | #452 merged Dec 9 |
| beezy-ops/ops-155-contest-mobile-ui | 937d48c | b5b5b0f2 | 4 | 12 | 0 | #454 merged Dec 10 |
| beezy-ops/ops-178-chat-polling | 61225ba | 20e99234 | 2 | 10 | 0 | #466 merged Dec 10 |
| feat/aut-11-max-coverage | b8e5a31 | 5215b7aa (the tip of feat/aut-11-kalshi-prop-mapping, itself an ancestor of main) | 4 | 23 | 0 | no PR ever (confirmed: no PR with this head in 512 returned) |
| feat/ia-08-nba-prop-card-view | 9b247cd | 057a615c (the IA-09 step 1 commit on main) | 1 (a merge commit only) | 0 | 0 | #335 merged Nov 18 (merge commit d6e6ca70 is on main); PR head 07fe968 differs from the branch tip because the tip is a later merge of #336 into this branch |

Notes on these: for ops-121 the file check also showed 78 files identical at docs tip, 54 same path and blob in docs history, 7 deletions already absent, 0 unique, so the closed-PR branch's work is fully on main under other commits. For ia-08 the branch's tip is a merge commit whose tree equals the IA-09 commit already on main; there is no file of its own to preserve. For the commit-level patch-id test, 2 of the 9 (ops-148, ops-151) pass on commit patch-ids too; the others were rewritten or squashed on main, so they rest on tree identity and cumulative patch-id (6 of the 9 also match a main commit by cumulative patch-id) instead.

## Findings that touch other documents (flagged, not changed)

- Triage agreement: CHECKOUT-TRIAGE-2026-12-27.md says 135 ancestors and 9 tree-identical. I re-derived both numbers independently and they hold. The 7-of-9 merged-PR, 1 closed, 1 no-PR split also holds.
- feat/res17-betmgm-under-shadow: its tip is an ancestor of main and PR #351 shows merged, confirming the triage's note that the registry RES-17 "PR #351 OPEN" wording is stale. The only open question is the VM checkout's four untracked files, which this Mac cannot see.
- feat/mod-02-phase2: ancestor of main (PR #370 merged). Its separate checkout verdict is a different report and is not re-judged here.
- Three branches have more than one PR (ia-09-card-unification-step1 #352/#336, mod-04-cluster-b #383/#378, mod-04-cluster-e #382/#381); all are merged and all three tips are ancestors of main, so this does not affect the classification.
- Out of scope, not classified here: the 18 branches in beezy-docs/branch-decision-cards/INDEX.md (branch beezy-ops/sonnet-branch-decision-cards) are a different set from these 144. I used that branch only as context; I did not re-verify its 18 cards.

## What I did not check

- Any local checkout, stash, untracked file, or local-only commit (VM only).
- Whether any branch name is referenced by a running process, scheduler, deploy config, CI workflow, or a document on main (dangling-reference risk). Not searched in this item.
- That each PR's diff equals the branch content; PR state is corroboration only. The proof is the git comparisons above.
- Content reachability is judged on the git object graph. A branch whose file was changed later on main is still covered because the tip's (path, blob) pair exists in history; this proves the content once landed on main or docs, not that it is still live today.
- Branches outside the 144 and branches created after the Dec 28 fetch.

## Table: one row per branch (144)

Columns: branch, tip, tip date, ahead of main, ahead of docs, unique files, classification, evidence. "Ahead" counts all commits including merges. Tips match the Dec 27 triage in all 144 rows.

| Branch | Tip | Tip date | Ahead main | Ahead docs | Unique files | Classification | Evidence |
|---|---|---|---:|---:|---|---|---|
| beezy-ops/contest-api-fixture-timefix | d1e0553 | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 34 behind); also ancestor of docs; PR #495 merged |
| beezy-ops/contest-cadence-astra-policy | f79f3a3 | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 27 behind); also ancestor of docs; PR #498 merged |
| beezy-ops/contest-live-altlines | c1511d3 | 2026-12-18 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 38 behind); also ancestor of docs; PR #493 merged |
| beezy-ops/contest-live-cadence-fix | f3b8c45 | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 29 behind); also ancestor of docs; PR #497 merged |
| beezy-ops/contest-pool-hidden-copy | c1204b6 | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 23 behind); also ancestor of docs; PR #503 merged |
| beezy-ops/contest-pool-settled | 0df3deb | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 36 behind); also ancestor of docs; PR #494 merged |
| beezy-ops/contest-sgp-alt-legs | 48af179 | 2026-12-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 25 behind); also ancestor of docs; PR #500 merged |
| beezy-ops/contest-slip-alt-accumulate | ad8d70a | 2026-12-20 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 22 behind); also ancestor of docs; PR #501 merged |
| beezy-ops/mak-04-freshness-policy | 2d52e45 | 2026-12-20 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 39 behind); also ancestor of docs; PR #489 merged |
| beezy-ops/nhl-sog-card-hillclimb | 1e77814 | 2026-12-20 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 21 behind); also ancestor of docs; PR #504 merged |
| beezy-ops/ops-110-arbitrage-guards | c7d7e94 | 2026-12-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 50 behind); also ancestor of docs; PR #483 merged |
| beezy-ops/ops-115-board-search | a7337e5 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 151 behind); also ancestor of docs; PR #428 merged |
| beezy-ops/ops-119-main-site-cutover | 13698da | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 146 behind); also ancestor of docs; PR #432 merged |
| beezy-ops/ops-120-gated-signup | 510a674 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 139 behind); also ancestor of docs; PR #433 merged |
| beezy-ops/ops-121-live-betting | dc7523f | 2026-12-09 | 8 | 8 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 97cbc783; changed files vs merge-base 139 (identical at docs tip 78, same path+blob in docs history 54, deletion already absent 7, unique 0); PR #458 closed |
| beezy-ops/ops-122-sgp-cashout-mirror | d2aea30 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 141 behind); also ancestor of docs; PR #431 merged |
| beezy-ops/ops-123-membership-repair | 104ede5 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 137 behind); also ancestor of docs; PR #434 merged |
| beezy-ops/ops-125-onboarding-stepper | 089a3b0 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 135 behind); also ancestor of docs; PR #435 merged |
| beezy-ops/ops-126-login-clerk-csp | d2cfb33 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 133 behind); also ancestor of docs; PR #436 merged |
| beezy-ops/ops-131-bridge-signup-link | 518b6eb | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 131 behind); also ancestor of docs; PR #437 merged |
| beezy-ops/ops-134-rfq-blend-edit | 5685bbb | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 127 behind); also ancestor of docs; PR #441 merged |
| beezy-ops/ops-135-signup-captcha | 695306a | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 125 behind); also ancestor of docs; PR #442 merged |
| beezy-ops/ops-136-landing-tiles | eee53c5 | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 123 behind); also ancestor of docs; PR #443 merged |
| beezy-ops/ops-137-post-signup | c030bdc | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 120 behind); also ancestor of docs; PR #444 merged |
| beezy-ops/ops-140-witness-board-persist | 2974b3b | 2026-12-08 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 116 behind); also ancestor of docs; PR #446 merged |
| beezy-ops/ops-143-onboarding-redesign | 86ab087 | 2026-12-08 | 8 | 8 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 76cf40bb; changed files vs merge-base 53 (identical at docs tip 27, same path+blob in docs history 19, deletion already absent 7, unique 0); cumulative patch-id == main commit 76cf40bb; PR #448 merged |
| beezy-ops/ops-144-crossing-performance | 4f178a2 | 2026-12-08 | 2 | 2 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 6f93df38; changed files vs merge-base 12 (identical at docs tip 5, same path+blob in docs history 6, deletion already absent 1, unique 0); cumulative patch-id == main commit 6f93df38; PR #449 merged |
| beezy-ops/ops-148-protect-csp | 7e0eb01 | 2026-12-08 | 1 | 1 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 690e448e; changed files vs merge-base 6 (identical at docs tip 4, same path+blob in docs history 2, deletion already absent 0, unique 0); cumulative patch-id == main commit 690e448e; every own commit patch-id on docs; PR #451 merged |
| beezy-ops/ops-151-clerk-oidc-crossing | 44eea63 | 2026-12-09 | 1 | 1 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 2d6d4828; changed files vs merge-base 8 (identical at docs tip 2, same path+blob in docs history 6, deletion already absent 0, unique 0); cumulative patch-id == main commit 2d6d4828; every own commit patch-id on docs; PR #452 merged |
| beezy-ops/ops-155-contest-mobile-ui | 937d48c | 2026-12-09 | 4 | 4 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit b5b5b0f2; changed files vs merge-base 12 (identical at docs tip 1, same path+blob in docs history 11, deletion already absent 0, unique 0); cumulative patch-id == main commit b5b5b0f2; PR #454 merged |
| beezy-ops/ops-158-parlay-expansion | 3af1deb | 2026-12-09 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 106 behind); also ancestor of docs; PR #455 merged |
| beezy-ops/ops-161-sgpx | c19ca0e | 2026-12-09 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 102 behind); also ancestor of docs; PR #457 merged |
| beezy-ops/ops-178-chat-polling | 61225ba | 2026-12-10 | 2 | 2 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 20e99234; changed files vs merge-base 10 (identical at docs tip 7, same path+blob in docs history 2, deletion already absent 1, unique 0); cumulative patch-id == main commit 20e99234; PR #466 merged |
| beezy-ops/ops-205-market-close-rule | 8f61310 | 2026-12-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 71 behind); also ancestor of docs; PR #476 merged |
| beezy-ops/ops-215-contest-snapshots | f9c527c | 2026-12-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 52 behind); also ancestor of docs; PR #482 merged |
| beezy-ops/ops-216-adaptive-cadence-switch | 2baba63 | 2026-12-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 48 behind); also ancestor of docs; PR #485 merged |
| beezy-ops/ops-221-cashout-payout-legs | 248021d | 2026-12-22 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 9 behind); also ancestor of docs; PR #506 merged |
| beezy-ops/ops-222-keypad-fresh-entry | dbe7694 | 2026-12-22 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 7 behind); also ancestor of docs; PR #507 merged |
| feat/aeo-02-compare | 42fb465 | 2026-11-23 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 277 behind); also ancestor of docs; PR #363 merged |
| feat/aeo-02-home | 71b0cdf | 2026-11-23 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 277 behind); also ancestor of docs; PR #362 merged |
| feat/aeo-02-picks | c34efac | 2026-11-23 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 277 behind); also ancestor of docs; PR #364 merged |
| feat/aeo-02-redirect | 755f308 | 2026-11-23 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 278 behind); also ancestor of docs; PR #361 merged |
| feat/aeo-02-results | 9dc9fc4 | 2026-11-23 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 278 behind); also ancestor of docs; PR #360 merged |
| feat/aeo-llms-pricing-title | b99dc52 | 2026-11-18 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 326 behind); also ancestor of docs; PR #341 merged |
| feat/arm-t-graded-run | d861ba2 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 523 behind); also ancestor of docs; PR #261 merged |
| feat/aut-01-closing-panel | c015e08 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 427 behind); also ancestor of docs; PR #308 merged |
| feat/aut-01-dec1-scoring | a8b112a | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 280 behind); also ancestor of docs; PR #357 merged |
| feat/aut-01-evaluator-amendment | 329f63f | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 405 behind); also ancestor of docs; PR #317 merged |
| feat/aut-01-phase0-shadow | e01282f | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 427 behind); also ancestor of docs; PR #309 merged |
| feat/aut-01-shadow-runner | 92694fb | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 407 behind); also ancestor of docs; PR #314 merged |
| feat/aut-09-own-account-bettor | 2762684 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #325 merged |
| feat/aut-10-ownbettor-paper-runner | bf713cd | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 394 behind); also ancestor of docs; PR #327 merged |
| feat/aut-11-kalshi-prop-mapping | 5215b7a | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 393 behind); also ancestor of docs; PR #328 merged |
| feat/aut-11-max-coverage | b8e5a31 | 2026-11-16 | 4 | 4 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 5215b7aa; changed files vs merge-base 23 (identical at docs tip 23, same path+blob in docs history 0, deletion already absent 0, unique 0); PR no PR |
| feat/aut-12-kalshi-demo-paper-taker | c50dae7 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 303 behind); also ancestor of docs; PR #355 merged |
| feat/bnk-11-an-daily-banking | 6f2fccc | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 404 behind); also ancestor of docs; PR #319 merged |
| feat/bnk-14-kalshi-futures-banking | fd78a77 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #354 merged |
| feat/bnk12-canonical-odds-layer | 543b299 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #349 merged |
| feat/clean-copy-cuts | 9c16277 | 2026-11-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 602 behind); also ancestor of docs; PR #247 merged |
| feat/dec-09-first-scorer-grader | cc9656a | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 405 behind); also ancestor of docs; PR #318 merged |
| feat/dec03-two-stage | a7a629f | 2026-11-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 445 behind); also ancestor of docs; PR #295 merged |
| feat/decisions-client | 1f00298 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 524 behind); also ancestor of docs; PR #263 merged |
| feat/decisions-compliance-gate | 3db0c59 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 525 behind); also ancestor of docs; PR #272 merged |
| feat/decisions-correction-sentinel | 44543aa | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 524 behind); also ancestor of docs; PR #275 merged |
| feat/decisions-ladder-adjudicator | 1dbab38 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 524 behind); also ancestor of docs; PR #277 merged |
| feat/decisions-settlement-auditor | d8db927 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 525 behind); also ancestor of docs; PR #271 merged |
| feat/decisions-weather | a500d82 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 525 behind); also ancestor of docs; PR #279 merged |
| feat/first-basket-pbp-mirror | e5be38c | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 606 behind); also ancestor of docs; PR #235 merged |
| feat/first-scorer-outcomes | c9e4355 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 606 behind); also ancestor of docs; PR #238 merged |
| feat/first-scorer-price-banking | e471aa8 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 606 behind); also ancestor of docs; PR #236 merged |
| feat/futures-sleeve-board-feed | cae52c3 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #350 merged |
| feat/ia-03-design-pass | 6917f9f | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 488 behind); also ancestor of docs; PR #283 merged |
| feat/ia-04-logo-mapping | 2128617 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 477 behind); also ancestor of docs; PR #291 merged |
| feat/ia-07-daily-card-screenshot | 4c7fd1d | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 438 behind); also ancestor of docs; PR #298 merged |
| feat/ia-08-nba-prop-card-view | 9b247cd | 2026-11-18 | 1 | 1 | none (0 unique files) | delete-safe | NOT ancestor; tip tree == tree of main commit 057a615c; changed files vs merge-base 0 (identical at docs tip 0, same path+blob in docs history 0, deletion already absent 0, unique 0); PR #335 merged (head!=tip) |
| feat/ia-09-card-unification-step1 | 057a615 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 366 behind); also ancestor of docs; PR #352 merged, #336 merged |
| feat/ia-10-ladder-presentation | 5dbf900 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #353 merged |
| feat/ia-s6-discovery | a9a70cb | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 519 behind); also ancestor of docs; PR #276 merged |
| feat/kalshi-liquidity-probe | f6eaa5b | 2026-11-22 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 280 behind); also ancestor of docs; PR #359 merged |
| feat/kalshi-resting-engine | 5768310 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 615 behind); also ancestor of docs; PR #224 merged |
| feat/kalshi-resting-simulator | 453b2f4 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 615 behind); also ancestor of docs; PR #226 merged |
| feat/lad-02-frontend-replacement | 8972fe0 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 498 behind); also ancestor of docs; PR #280 merged |
| feat/mak-01-settlement-capture | 0fa173c | 2026-11-24 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 260 behind); also ancestor of docs; PR #367 merged |
| feat/mak-02-rfq-fill-test | 4d9599c | 2026-11-26 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 213 behind); also ancestor of docs; PR #389 merged |
| feat/min-07-injury-pdf-provenance | 6182199 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 483 behind); also ancestor of docs; PR #286 merged |
| feat/min-08-t60-capture | 8d66f95 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 476 behind); also ancestor of docs; PR #288 merged |
| feat/minutes-arm-s-harness | 319a0c6 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 615 behind); also ancestor of docs; PR #229 merged |
| feat/mod-03-all-rows-store | adb9cd3 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 252 behind); also ancestor of docs; PR #373 merged |
| feat/mod-03-combo-joint | bc3ac8a | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 252 behind); also ancestor of docs; PR #374 merged |
| feat/mod-03-feature-points | 17402fe | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 252 behind); also ancestor of docs; PR #375 merged |
| feat/mod-03-measurement | 8811aa9 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 252 behind); also ancestor of docs; PR #372 merged |
| feat/mod-04-cluster-a | 3eee22e | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 244 behind); also ancestor of docs; PR #377 merged |
| feat/mod-04-cluster-b | 1af8857 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 243 behind); also ancestor of docs; PR #383 merged, #378 merged (head!=tip) |
| feat/mod-04-cluster-c | 8c11df1 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 244 behind); also ancestor of docs; PR #379 merged |
| feat/mod-04-cluster-e | b9b57e8 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 243 behind); also ancestor of docs; PR #382 merged, #381 merged (head!=tip) |
| feat/nba-designation-banking | 1383620 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 615 behind); also ancestor of docs; PR #230 merged |
| feat/nbcsports-prose-archive | d94055e | 2026-11-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 605 behind); also ancestor of docs; PR #241 merged |
| feat/nov03-maker-launch | 7c4dba7 | 2026-11-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 444 behind); also ancestor of docs; PR #294 merged |
| feat/novig-nhl-taker-wiring | a88fd04 | 2026-11-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 606 behind); also ancestor of docs; PR #244 merged |
| feat/ops-10-crawler-policy | 74a8fd9 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 427 behind); also ancestor of docs; PR #306 merged |
| feat/ops-12-mission-hurdle-ledger | dd00983 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #326 merged |
| feat/prd-04-slice1-blend-tiers | 97c914b | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 433 behind); also ancestor of docs; PR #300 merged |
| feat/prd-04-slice2-sharp-consensus | 899ff79 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 427 behind); also ancestor of docs; PR #303 merged |
| feat/prophetx-live-quotes | 4262198 | 2026-12-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 74 behind); also ancestor of docs; PR #474 merged |
| feat/res-08-p4-consensus-outlier-replay | 42afd97 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 401 behind); also ancestor of docs; PR #321 merged |
| feat/res-09-discovery-screen | d5af0ac | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 403 behind); also ancestor of docs; PR #320 merged |
| feat/res-10-distribution-pop-screen | fba21a3 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #322 merged |
| feat/res-11-intraday-pop-replay | 4ea8548 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #323 merged |
| feat/res-11-stage2-shadow | 835b2fc | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 394 behind); also ancestor of docs; PR #324 merged |
| feat/res-12-profitable-market-engine | 30135e3 | 2026-11-18 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 309 behind); also ancestor of docs; PR #342 merged |
| feat/res-12-rfq-ingest-filter | 2fd644e | 2026-11-26 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 217 behind); also ancestor of docs; PR #388 merged |
| feat/res17-settlement-alias | b72642d | 2026-11-22 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 280 behind); also ancestor of docs; PR #358 merged |
| feat/rfq-nfl-pricing-unlocks | f6030df | 2026-11-24 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 268 behind); also ancestor of docs; PR #366 merged |
| feat/rfq-prelock-wiring | c28c661 | 2026-11-24 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 268 behind); also ancestor of docs; PR #365 merged |
| feat/rfq-recorder-tape-v2 | 774b674 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 255 behind); also ancestor of docs; PR #368 merged |
| feat/rfq-taker-replay-harness | 647f615 | 2026-11-18 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #345 merged |
| feat/rfq-taker-window2 | 4a65bde | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #346 merged |
| feat/rotowire-prose-puller | 3ff4a2d | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 614 behind); also ancestor of docs; PR #228 merged |
| feat/ui-aria-pilot-hyd4 | eda8acb | 2026-11-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 606 behind); also ancestor of docs; PR #246 merged |
| fix/dec08-feeds-dockerfile | e0fe9cd | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 477 behind); also ancestor of docs; PR #289 merged |
| fix/ia-06-mobile-filters-dates | 28c1779 | 2026-11-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 445 behind); also ancestor of docs; PR #296 merged |
| fix/kalshi-resting-prereqs | 5635381 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 615 behind); also ancestor of docs; PR #225 merged |
| fix/mod04d-ci-ll-assertion | 0393cf5 | 2026-11-25 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 228 behind); also ancestor of docs; PR #384 merged |
| fix/nhl-saves-hardening-reconcile | ddb46a0 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 527 behind); also ancestor of docs; PR #256 merged |
| fix/ops-01-bestbook-token-monitor | b066cef | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 493 behind); also ancestor of docs; PR #284 merged |
| fix/ops-01-bestbook-write-order | 8cc5151 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 433 behind); also ancestor of docs; PR #301 merged |
| fix/ops-05-vercel-origin-transfer | ba295f1 | 2026-11-14 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 440 behind); also ancestor of docs; PR #297 merged |
| fix/ops-08-vercel-invocations | aa21654 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 433 behind); also ancestor of docs; PR #302 merged |
| fix/ops-09-ci-env-failures | a38488b | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 427 behind); also ancestor of docs; PR #304 merged |
| fix/ops-11-isr-revalidate | 72f4db1 | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 409 behind); also ancestor of docs; PR #313 merged |
| fix/ops-13-alt-ladder-incremental | edefe09 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #329 merged |
| fix/ops-17-ev-games-cdn-cache | f7f747d | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 394 behind); also ancestor of docs; PR #333 merged |
| fix/picks-surfaces-alignment-v2 | 2e124e1 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 531 behind); also ancestor of docs; PR #254 merged |
| fix/prd-03-card-fetch-completeness | 5fbbadb | 2026-11-15 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 437 behind); also ancestor of docs; PR #299 merged |
| fix/prd04-trained-skater-weights-revert | 3d696f7 | 2026-11-18 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #344 merged |
| fix/preexisting-test-failures | 8e30683 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 525 behind); also ancestor of docs; PR #257 merged |
| fix/remove-tools-tab-v2 | 44d8165 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 533 behind); also ancestor of docs; PR #253 merged |
| fix/rotowire-resolver-typeahead | e363441 | 2026-11-11 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 605 behind); also ancestor of docs; PR #240 merged |
| fix/sgp-linemates-reconcile | f39a3f9 | 2026-11-13 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 529 behind); also ancestor of docs; PR #255 merged |
| fix/sgp-suppress-bad-nhl-shapes | 9f0c507 | 2026-11-12 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 604 behind); also ancestor of docs; PR #248 merged |
| ops-15-scheduler-dispatcher | 97c9942 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 395 behind); also ancestor of docs; PR #330 merged |
| ops15/bp-live-parallel | 627ae05 | 2026-11-16 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 385 behind); also ancestor of docs; PR #334 merged |
| feat/res17-betmgm-under-shadow | 1d30fb9 | 2026-11-19 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 304 behind); also ancestor of docs; PR #351 merged |
| feat/mod-02-phase2 | 6d717ba | 2026-11-24 | 0 | 0 | none (0 files) | delete-safe | tip is ancestor of main (merge-base == tip, 0 ahead, 256 behind); also ancestor of docs; PR #370 merged |
