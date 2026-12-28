# Decision cards for the remaining 18 branches (index)

Dec 27, 2026. Read-only; six readers wrote three cards each in parallel; nothing was deleted, tagged or moved. Each card has its own "Not checked" section. Companion: ../GITHUB-BRANCH-DECISION-CARDS-PREMISE-CHECK-2026-12-27.md (the other 17 branches, whose PRs merged with head equal to tip).

## The headline: the card work corrected my own premise check

The premise check called Group C (PR closed unmerged) and Group D (no PR) "genuinely unmerged". The cards found that **8 more** of these 18 are already on main (superseded by a replacement PR, or the same content under another path). Counting both documents, **25 of the 35 have their content on main**. What is genuinely only on a branch is small and listed below.

## Index (money-adjacent first)

| Branch | Card says | Evidence in one line | Luc's action |
|---|---|---|---|
| feat/rfq-taker-window2-wiring | Abandon, no tag | 4 files byte-identical to commit 3ddcec3f, on main via PR #356 (replaces #348); tip stays reachable via refs/pull/348/head | `git push origin --delete feat/rfq-taker-window2-wiring` |
| analysis/kalshi-ingest | Abandon, after the hr-model-bakeoff decision | Ingest is on main (5af8e7bf); the Lever B and xHR commits also sit on hr-model-bakeoff | delete; if hr-model-bakeoff is deleted without a tag, tag this one instead |
| feat/nba-game-models | Archive as tag, then delete | 22 of 30 files absent from main; main names the branch in CONTEXT.md and docstrings (dangling-reference risk); different engine on main reached the same NO EDGE verdict | tag `archive/feat-nba-game-models-2026-12-27` at dc17957d0, push tag, delete branch |
| feat/confidence-gated-engine-eval | Abandon, no tag (contradicts audit) | PR #196 closed as superseded by #197, #198, #199 (all merged); results JSON on main equal cell for cell | delete. Note: Luc's Nov 5 close comment said "kept, not deleted", written while the replacements were still open |
| feat/nba-skewed-points-marginal | Abandon, no tag (contradicts audit) | PR #189 superseded by #207 (merged); the 154 added lines are on main verbatim; kill switch NBA_SKEWED_POINTS on main | delete |
| analysis/hr-model-bakeoff | Archive as tag, then delete | Tooling on main via a71c764c; NOT on main: held-back HR feature work (Lever B/C, bat-tracking, xHR target), named by main's handoff | tag then delete (decide this before kalshi-ingest) |
| analysis/nrfi-historical-odds | Archive as tag from a SQUASHED commit, then delete | History holds about 146k lines of scraped odds CSVs plus files under a literal C:\Users path in a public repo; 7 code/doc files absent from main | tag a squashed commit, not the tip |
| spike/first-inning-runsim | Archive as tag, then delete (audit said abandon) | Decision doc with the FAIL numbers exists only here; tag is 30.8 KB; alternative: copy the doc to main | tag then delete, or docs PR then delete |
| reference/feature-recipes | Abandon, no tag (contradicts audit) | 990 of 1,219 lines match an upstream repo with no license, verbatim; a public tag would keep it permanently | delete (or a narrow squashed tag of README plus the Log5 file only) |
| feat/bettingpros-cloud-run-job | Delete, no tag (contradicts audit) | The job commit is on main (30fa9020, byte-identical); handoff on main says ABANDONED; the 148k lines are data already held by nrfi-historical-odds; contains a hard-coded BettingPros web key that main also carries | delete (decide nrfi first) |
| claude/odds-api-evaluation-YKFJ8 | Delete, no tag | Misnamed: one sprint-speed wiring commit; main's stolen-base handoff cites its SHA as a template | delete; note the SHA is referenced |
| gcp-cost-optimizations | Delete, no tag | 2 of 3 changes on main (c65e790f); the third (drop pybaseball) was correctly rejected, it is a live dependency | delete |
| fix/daily-card-tweet-nfl-headshots-offshore | Delete-safe, landed (contradicts audit) | Third commit has the same patch-id as PR #104, merged; all 12 blobs match | delete |
| feat/brand-kit-solo-legal | Delete-safe, landed (contradicts audit) | Tree identical to ui-debt-typography; legal pages on main via PR #80; spec re-landed as #83 | delete together with ui-debt-typography |
| feat/ui-debt-typography | Delete-safe, landed (contradicts audit) | The same spec re-landed as PR #83 five minutes later; 10px floor and font stack are on main | delete |
| feat/contest-stake-rules-and-turn-on | Delete-safe, landed | 2 commits only bump CONTEXT.md timestamps; PR #338 on main | delete |
| feat/anon-traffic-id | Delete-safe, landed (contradicts audit and my premise check) | PR #202 closed, replaced by #208 (merged, on main); no IP, no cookies, honors Sec-GPC | delete |
| ops15-wif-push-test | Abandon | One 6-byte probe file | delete |

Cards: files named with `/` replaced by `__`. Verified by me after the agents reported: PRs #356, #207, #197, #198, #199, #208, #104 and #83 are merged and the cited merge commits are ancestors of origin/main where tested. Everything else is the readers' reading, not re-verified.

## Things the cards raise that are not branch decisions
- Two cards flag a secret-looking, hard-coded BettingPros web key in main's own code (the cards do not print it; main carries the same constant; whether it is truly public is unconfirmed).
- A public-repo history contains scraped odds CSVs and a Windows username in a filename (nrfi-historical-odds, bettingpros-cloud-run-job). Tagging raw tips would preserve them; deleting the branches may not remove them from GitHub's object store.
- beezy-ops/argon-packets/pr-202.md on main still says OPEN (stale).
- The registry has no row for most of these branches; no IDs were invented.
