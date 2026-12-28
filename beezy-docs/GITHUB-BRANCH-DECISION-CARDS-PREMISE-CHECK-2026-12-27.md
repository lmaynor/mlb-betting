# The 35 decision branches: premise check and evidence table (item stopped before full cards)

Dec 27, 2026. Read-only. No branch was deleted, moved, tagged or pushed to. Branch: beezy-ops/sonnet-branch-decision-cards. Source: beezy-docs/GITHUB-BRANCH-AUDIT-REST-2026-12-26.md (section DECISION, 35 rows) and live git and GitHub PR reads on Dec 27.

## 1. Plain language first: the audit's premise does not hold for 17 of the 35 and holds only in part for 4 more

The audit put these 35 branches in DECISION because they hold "unique work that is not on `main`." I checked each against GitHub's PR records and against main. **For 17 of them the pull request that carried the work was merged, with the PR's head commit equal to the branch's current tip, and the merge commit is an ancestor of main.** Their content did land on main; the audit's tree-match test missed them because main has since edited the same files (column "changed since"). For 4 more, a merged PR landed most of the work and the branch holds a remainder (one of the four is a stacked PR whose merge commit never reached main). Only 14 are genuinely unmerged: 5 have a PR that was closed without merging, and 9 never had a PR.

That changes the decision. Of the 35: **17 need no archive and no judgment** (content on main; candidates for the delete-safe group, Luc to approve), **4 need a short look at the remainder**, and **14 are real decisions** (archive as a tag or abandon). Per the item rule, I stopped here instead of writing 35 narrative cards on a wrong premise. Full cards for the 18 that still need a look or a decision can follow on Luc's word.

Three consequences worth Luc's eye:

1. **feat/kalshi-rfq-quote-more** (the audit's top money-adjacent item, "do not land it"): PR #146 merged on Nov 2 with its head equal to the tip, and the merge commit is on main. The work the audit says must not land is already on main. The audit calls its dollar caps loosened for demo and never gated; I did not re-verify that, or whether any of it is reachable by a live runner.
2. **claude/nfl-props-generative-model-dafff0**: the audit calls it "the only copy of the hierarchical NFL prop engine" and recommends a tag. PR #148 merged Nov 2 with head equal to the tip; the engine is on main. Archiving a tag would be redundant.
3. **claude/kalshi-rfq-combo-lay-2b9f5e** (second money-adjacent item): PR #115 merged Oct 25, head equal to tip, on main. Same point as 1.

Also: **claude/beezy-ai-search-audit-bb8620** has a local worktree on this machine (`.claude/worktrees/beezy-ai-search-audit-bb8620`), though the audit says none of the 35 has a worktree. That audit read a different machine's worktree list. Its PR #110 is merged, so deleting it loses nothing, but the worktree would need removing first.

No added line in any of the 35 branches' diffs matched a basic secret-pattern scan (cloud keys, private-key headers, `sk_live_`, Slack and GitHub tokens, long quoted api_key/secret/token strings). That is a regex check of added lines only, not an audit.

## 2. What I checked, per branch

- Tip commit and date, commits ahead of main, files changed against the merge base: `git` on origin refs.
- Content on main: for each file the branch changed, whether main's blob is byte-identical, differs, or is absent. "Changed since" means main has a different version, which is expected when work merged and was later edited; it does not by itself mean work is missing.
- PR record: `gh pr list --head` and `gh pr view` for state, head commit and merge commit; merge commit tested with `git merge-base --is-ancestor` against origin/main.

## 3. Group A: PR merged, head equals tip, merge commit on main (17)

Content landed. Money-adjacent branches are listed first. Disposition candidate: delete-safe, Luc to approve as a group. For the two money-adjacent ones (kalshi-rfq-quote-more, kalshi-rfq-combo-lay), the audit's "do not land" advice is moot because they already landed.

| Branch | Tip | Tip date | Commits ahead of main | Files (+/-) | Files identical / changed since / absent on main | PR | Audit recommendation |
|---|---|---|---:|---|---|---|---|
| claude/kalshi-rfq-combo-lay-2b9f5e | 5a84be4 | 2026-10-25 | 2 | 9 (+2241/-5) | 0 / 9 / 0 | #115 merged | archive as tag, then delete |
| claude/parlay-api-markets-budget-a02d7c | 26f7d7c | 2026-11-01 | 1 | 8 (+36/-34) | 4 / 4 / 0 | #152 merged | abandon |
| feat/kalshi-rfq-quote-more | 27a3251 | 2026-11-01 | 8 | 15 (+1847/-38) | 2 / 13 / 0 | #146 merged | archive as tag, then delete |
| chore/og-headshots-cdn | dbc81a2 | 2026-10-15 | 1 | 1318 (+8/-6) | 0 / 3 / 0 | #66 merged | abandon |
| claude/beezy-ai-search-audit-bb8620 | 8b87e17 | 2026-10-23 | 4 | 11 (+250/-11) | 1 / 9 / 1 | #110 merged | archive as tag, then delete |
| claude/home-page-cleanup-84c276 | adb80c5 | 2026-10-25 | 6 | 42 (+626/-1538) | 2 / 34 / 1 | #119 merged | archive as tag, then delete |
| claude/jovial-shirley-7e831a | 03d9b38 | 2026-10-26 | 1 | 1 (+2/-2) | 0 / 1 / 0 | #126 merged | abandon |
| claude/nba-nfl-nhl-props-integration-fcf36e | 5bbfd24 | 2026-11-02 | 4 | 53 (+3593/-103) | 12 / 41 / 0 | #158 merged | abandon |
| claude/nba-props-edge-analysis-014662 | 1efab03 | 2026-10-23 | 1 | 4 (+867/-0) | 4 / 0 / 0 | #114 merged | abandon |
| claude/nfl-props-generative-model-dafff0 | 56d600c | 2026-11-01 | 6 | 15 (+3231/-30) | 6 / 9 / 0 | #148 merged | archive as tag, then delete |
| claude/reply-ammo-weight-analysis-c0b3cd | 998e3cd | 2026-10-23 | 1 | 5 (+351/-5) | 0 / 5 / 0 | #111 merged | abandon |
| feat/bestbook-game-lines | ae63d20 | 2026-11-01 | 2 | 7 (+640/-32) | 2 / 5 / 0 | #144 merged | archive as tag, then delete |
| feat/nhl-engine-v2-wiring | 7a26fbe | 2026-11-01 | 1 | 6 (+380/-6) | 2 / 4 / 0 | #151 merged | abandon |
| feat/odds-middles | 2c91ffa | 2026-10-26 | 1 | 4 (+311/-11) | 0 / 4 / 0 | #124 merged | abandon |
| feat/og-card-brand | 050a819 | 2026-10-22 | 1 | 2 (+7/-2) | 1 / 1 / 0 | #108 merged | abandon |
| feat/sgp-proxy-scanner | d24b63b | 2026-10-21 | 1 | 2 (+505/-0) | 2 / 0 / 0 | #103 merged | abandon |
| research/sgp-empirical-rho | 36b75ac | 2026-10-19 | 2 | 3 (+396/-0) | 3 / 0 / 0 | #101 merged | archive as tag, then delete |

## 4. Group B: a merged PR landed most of it; the branch holds a remainder (4)

Needs a short look before any decision.

- feat/ui-debt-typography: PR #82 merged into feat/brand-kit-solo-legal (not main); its merge commit is not on main. It and the brand-kit branch hold the same October surface spec; the audit's reading that main has moved past it is plausible but I did not check the design system.
- feat/brand-kit-solo-legal: PR #80 merged into main; the branch's tip is later than #80's head, and the branch also took stacked PR #82 (merged into this branch, not main; #82's merge commit is not on main). The audit's reading (the surface spec is the part that did not land) is consistent with this.
- feat/contest-stake-rules-and-turn-on: PR #338 merged into main (17 files); the branch has 2 commits after #338's head touching one file (CONTEXT.md). Low value.
- fix/daily-card-tweet-nfl-headshots-offshore: PR #102 merged (13 files); the branch has 20 files, so about 7 files are beyond what #102 carried. Not examined; needs a diff look.

| Branch | Tip | Tip date | Commits ahead of main | Files (+/-) | Files identical / changed since / absent on main | PR | Audit recommendation |
|---|---|---|---:|---|---|---|---|
| feat/brand-kit-solo-legal | 7b7a151 | 2026-10-17 | 2 | 43 (+406/-249) | 0 / 36 / 7 | #80 merged | abandon |
| feat/contest-stake-rules-and-turn-on | 0119624 | 2026-11-17 | 2 | 1 (+2/-2) | 0 / 1 / 0 | #338 merged | abandon |
| feat/ui-debt-typography | 9ec40d6 | 2026-10-17 | 1 | 43 (+406/-249) | 0 / 36 / 7 | #82 merged | abandon |
| fix/daily-card-tweet-nfl-headshots-offshore | 9b50f09 | 2026-10-21 | 3 | 20 (+173/-52) | 2 / 17 / 1 | #102 merged | abandon |

## 5. Group C: PR closed without merging (genuinely unmerged) (5)

The audit's recommendations stand pending a look at each. feat/rfq-taker-window2-wiring is money-adjacent (RFQ taker replay harness, shadow wiring); its PR #348 was closed Nov 19 with head equal to the tip.

| Branch | Tip | Tip date | Commits ahead of main | Files (+/-) | Files identical / changed since / absent on main | PR | Audit recommendation |
|---|---|---|---:|---|---|---|---|
| feat/rfq-taker-window2-wiring | 1f0b36e | 2026-11-19 | 1 | 4 (+1266/-0) | 1 / 3 / 0 | #348 closed | abandon |
| feat/anon-traffic-id | c07ef8f | 2026-11-06 | 1 | 8 (+586/-2) | 5 / 3 / 0 | #202 closed | abandon |
| feat/confidence-gated-engine-eval | 95e9073 | 2026-11-05 | 2 | 18 (+6711/-14) | 4 / 5 / 9 | #196 closed | archive as tag, then delete |
| feat/nba-skewed-points-marginal | 8f33e83 | 2026-11-06 | 2 | 4 (+463/-9) | 2 / 2 / 0 | #189 closed | archive as tag, then delete |
| gcp-cost-optimizations | 167cb88 | 2026-06-01 | 1 | 3 (+28/-14) | 0 / 2 / 1 | #1 closed | abandon |

## 6. Group D: never had a PR (genuinely unmerged) (9)

The audit's recommendations stand pending a look at each. feat/bettingpros-cloud-run-job carries about 148k added lines (data), mostly absent from main; archiving it as a tag would preserve that size in the repository's object store.

| Branch | Tip | Tip date | Commits ahead of main | Files (+/-) | Files identical / changed since / absent on main | PR | Audit recommendation |
|---|---|---|---:|---|---|---|---|
| analysis/kalshi-ingest | 4d77100 | 2026-07-23 | 8 | 8 (+1199/-3) | 0 / 8 / 0 | none | archive as tag, then delete |
| analysis/hr-model-bakeoff | 606f940 | 2026-08-17 | 30 | 14 (+2468/-11) | 5 / 9 / 0 | none | archive as tag, then delete |
| analysis/nrfi-historical-odds | bda047b | 2026-06-29 | 11 | 10 (+1665/-20) | 0 / 3 / 7 | none | archive as tag, then delete |
| claude/odds-api-evaluation-YKFJ8 | 4a0545c | 2026-05-25 | 1 | 2 (+83/-2) | 0 / 0 / 2 | none | abandon |
| feat/bettingpros-cloud-run-job | 0964e79 | 2026-06-29 | 10 | 59 (+148403/-24) | 1 / 6 / 41 | none | archive as tag, then delete |
| feat/nba-game-models | dc17957 | 2026-10-20 | 5 | 30 (+2681/-3) | 0 / 8 / 22 | none | archive as tag, then delete |
| ops15-wif-push-test | 7668583 | 2026-11-16 | 1 | 1 (+1/-0) | 0 / 0 / 1 | none | abandon |
| reference/feature-recipes | c27afff | 2026-07-01 | 2 | 3 (+1379/-0) | 0 / 0 / 3 | none | archive as tag, then delete |
| spike/first-inning-runsim | e58d94a | 2026-06-10 | 2 | 5 (+679/-0) | 0 / 0 / 5 | none | abandon |

## 7. What is left to do on Luc's word

- Write full decision cards for Groups B, C and D (18 branches), money-adjacent first (rfq-taker-window2-wiring, kalshi-ingest, then models and pricing), each with a diff read of what the branch holds.
- Re-run the audit's tree-match test with the PR-merge test added, so Group A is not rediscovered as unique work.
- Nothing was deleted, tagged or moved by this item.

## 8. What I did not check

- I did not read any branch's code beyond file lists and counts, so "money-adjacent" and the audit's descriptions of what each branch holds are the audit's words, except where stated.
- Merge-commit ancestry was tested against the origin/main I fetched Dec 27; a later force change would not show.
- Local-only commits on same-named local branches (the audit's divergence table) were not examined.

