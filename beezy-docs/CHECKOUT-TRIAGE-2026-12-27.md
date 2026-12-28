# Checkout-blocked branches: git-side triage (item 12)

Dec 26-27, 2026. Read-only. Nothing was deleted, retired or moved. Method and format follow HELD-CHECKOUTS-VERDICTS-2026-12-26.md as far as git alone allows. Branch: beezy-ops/sonnet-checkout-triage.

## 1. Plain language first: what git can and cannot say

**The premise is partly stale.** The item says 173 remote branches are blocked by a local checkout. That count is 142 (the 220-run's skipped list in GITHUB-BRANCH-AUDIT-REST-2026-12-26.md) plus 31 (the 211-run's skipped list). The 31 were handled the same night in the cleanup doc's addenda: 29 were deleted or cleared (15 judged dead or archived, 14 identical-content clearances) and 2 were kept (feat/res17-betmgm-under-shadow and feat/mod-02-phase2). So **the live set is 142 plus those 2 = 144**, and all 144 still exist on origin today.

**On the remote side every one of the 144 is safe.** I re-checked each against origin/main on Dec 27: **135 are ancestors of main** (their commits are on main, and each has a merged PR); **9 are not ancestors but their final file tree is byte-identical to a commit on main** (squash-merge case); 7 of those 9 have a merged PR, 1 (beezy-ops/ops-121-live-betting, PR #458) was closed without merging, and 1 (feat/aut-11-max-coverage) never had a PR. None has unique content on the remote. So the question for each is only about what sits in the **local checkout**: uncommitted edits, untracked files, stashes, or local-only commits. That cannot be judged from git. The first 16 verdicts were made by comparing the checkout's dirty files to main byte for byte on the VM; the same has to happen here, and section 4 is the exact one-pass spec for it.

**One staleness to correct.** The Dec 26 verdicts kept feat/res17-betmgm-under-shadow as DORMANT-BUT-REAL because "PR #351 is OPEN UNMERGED" (cleanup addendum, and the registry RES-17 text). GitHub shows PR #351 MERGED on Nov 19, 2026 (15:38Z), and the branch tip 1d30fb9f3 is an ancestor of main. The registry's RES-17 wording is stale, and the reason for holding that branch no longer stands, subject to the checkout's four untracked files (the shadow and grading modules and their tests). The earlier verdict said the grading module is byte-identical to main and the shadow module differs; that is the only open question. feat/mod-02-phase2 has its own report (MOD-02-PHASE2-CHECKOUT-VERDICT-2026-12-27.md on branch beezy-ops/sonnet-mod02-phase2-verdict).

**Decision for Luc:** whether to run the VM pass in section 4 (read-only), after which the same disposition language as the first 16 can be applied: dead leftovers retired with a preservation patch, anything real archived.

## 2. Counts

| Group | Branches | Remote-side result |
|---|---:|---|
| 220-run skipped (checkout on this machine) | 142 | 133 ancestors with merged PRs; 9 tree-identical (7 with merged PRs, 1 with a closed PR, 1 with no PR) |
| 211-run skipped, still held after Dec 26 | 2 | res17 (PR #351 merged; ancestor), mod-02-phase2 (PR #370 merged; ancestor) |
| 211-run skipped, already resolved Dec 26 | 29 | deleted or cleared (see cleanup doc addenda) |

I did not independently re-verify the 29 resolved ones beyond reading the addenda.

## 3. The 142 (remote-side evidence)

All tips as of Dec 27. "Landed" = how git shows the content is on main. Checkout directory names are not recorded in the audit for these 142 (they are for the 31), so the VM pass must map branch to checkout with `git worktree list` and the `~/workspace/mlb-betting-*` directories.

| Branch | Tip | Tip date | Landed | PR |
|---|---|---|---|---|
| beezy-ops/contest-api-fixture-timefix | d1e0553 | 2026-12-19 | ancestor of main | #495 merged |
| beezy-ops/contest-cadence-astra-policy | f79f3a3 | 2026-12-19 | ancestor of main | #498 merged |
| beezy-ops/contest-live-altlines | c1511d3 | 2026-12-18 | ancestor of main | #493 merged |
| beezy-ops/contest-live-cadence-fix | f3b8c45 | 2026-12-19 | ancestor of main | #497 merged |
| beezy-ops/contest-pool-hidden-copy | c1204b6 | 2026-12-19 | ancestor of main | #503 merged |
| beezy-ops/contest-pool-settled | 0df3deb | 2026-12-19 | ancestor of main | #494 merged |
| beezy-ops/contest-sgp-alt-legs | 48af179 | 2026-12-19 | ancestor of main | #500 merged |
| beezy-ops/contest-slip-alt-accumulate | ad8d70a | 2026-12-20 | ancestor of main | #501 merged |
| beezy-ops/mak-04-freshness-policy | 2d52e45 | 2026-12-20 | ancestor of main | #489 merged |
| beezy-ops/nhl-sog-card-hillclimb | 1e77814 | 2026-12-20 | ancestor of main | #504 merged |
| beezy-ops/ops-110-arbitrage-guards | c7d7e94 | 2026-12-14 | ancestor of main | #483 merged |
| beezy-ops/ops-115-board-search | a7337e5 | 2026-12-08 | ancestor of main | #428 merged |
| beezy-ops/ops-119-main-site-cutover | 13698da | 2026-12-08 | ancestor of main | #432 merged |
| beezy-ops/ops-120-gated-signup | 510a674 | 2026-12-08 | ancestor of main | #433 merged |
| beezy-ops/ops-121-live-betting | dc7523f | 2026-12-09 | tree identical to a main commit | #458 closed |
| beezy-ops/ops-122-sgp-cashout-mirror | d2aea30 | 2026-12-08 | ancestor of main | #431 merged |
| beezy-ops/ops-123-membership-repair | 104ede5 | 2026-12-08 | ancestor of main | #434 merged |
| beezy-ops/ops-125-onboarding-stepper | 089a3b0 | 2026-12-08 | ancestor of main | #435 merged |
| beezy-ops/ops-126-login-clerk-csp | d2cfb33 | 2026-12-08 | ancestor of main | #436 merged |
| beezy-ops/ops-131-bridge-signup-link | 518b6eb | 2026-12-08 | ancestor of main | #437 merged |
| beezy-ops/ops-134-rfq-blend-edit | 5685bbb | 2026-12-08 | ancestor of main | #441 merged |
| beezy-ops/ops-135-signup-captcha | 695306a | 2026-12-08 | ancestor of main | #442 merged |
| beezy-ops/ops-136-landing-tiles | eee53c5 | 2026-12-08 | ancestor of main | #443 merged |
| beezy-ops/ops-137-post-signup | c030bdc | 2026-12-08 | ancestor of main | #444 merged |
| beezy-ops/ops-140-witness-board-persist | 2974b3b | 2026-12-08 | ancestor of main | #446 merged |
| beezy-ops/ops-143-onboarding-redesign | 86ab087 | 2026-12-08 | tree identical to a main commit | #448 merged |
| beezy-ops/ops-144-crossing-performance | 4f178a2 | 2026-12-08 | tree identical to a main commit | #449 merged |
| beezy-ops/ops-148-protect-csp | 7e0eb01 | 2026-12-08 | tree identical to a main commit | #451 merged |
| beezy-ops/ops-151-clerk-oidc-crossing | 44eea63 | 2026-12-09 | tree identical to a main commit | #452 merged |
| beezy-ops/ops-155-contest-mobile-ui | 937d48c | 2026-12-09 | tree identical to a main commit | #454 merged |
| beezy-ops/ops-158-parlay-expansion | 3af1deb | 2026-12-09 | ancestor of main | #455 merged |
| beezy-ops/ops-161-sgpx | c19ca0e | 2026-12-09 | ancestor of main | #457 merged |
| beezy-ops/ops-178-chat-polling | 61225ba | 2026-12-10 | tree identical to a main commit | #466 merged |
| beezy-ops/ops-205-market-close-rule | 8f61310 | 2026-12-12 | ancestor of main | #476 merged |
| beezy-ops/ops-215-contest-snapshots | f9c527c | 2026-12-14 | ancestor of main | #482 merged |
| beezy-ops/ops-216-adaptive-cadence-switch | 2baba63 | 2026-12-14 | ancestor of main | #485 merged |
| beezy-ops/ops-221-cashout-payout-legs | 248021d | 2026-12-22 | ancestor of main | #506 merged |
| beezy-ops/ops-222-keypad-fresh-entry | dbe7694 | 2026-12-22 | ancestor of main | #507 merged |
| feat/aeo-02-compare | 42fb465 | 2026-11-23 | ancestor of main | #363 merged |
| feat/aeo-02-home | 71b0cdf | 2026-11-23 | ancestor of main | #362 merged |
| feat/aeo-02-picks | c34efac | 2026-11-23 | ancestor of main | #364 merged |
| feat/aeo-02-redirect | 755f308 | 2026-11-23 | ancestor of main | #361 merged |
| feat/aeo-02-results | 9dc9fc4 | 2026-11-23 | ancestor of main | #360 merged |
| feat/aeo-llms-pricing-title | b99dc52 | 2026-11-18 | ancestor of main | #341 merged |
| feat/arm-t-graded-run | d861ba2 | 2026-11-13 | ancestor of main | #261 merged |
| feat/aut-01-closing-panel | c015e08 | 2026-11-15 | ancestor of main | #308 merged |
| feat/aut-01-dec1-scoring | a8b112a | 2026-11-19 | ancestor of main | #357 merged |
| feat/aut-01-evaluator-amendment | 329f63f | 2026-11-16 | ancestor of main | #317 merged |
| feat/aut-01-phase0-shadow | e01282f | 2026-11-15 | ancestor of main | #309 merged |
| feat/aut-01-shadow-runner | 92694fb | 2026-11-16 | ancestor of main | #314 merged |
| feat/aut-09-own-account-bettor | 2762684 | 2026-11-16 | ancestor of main | #325 merged |
| feat/aut-10-ownbettor-paper-runner | bf713cd | 2026-11-16 | ancestor of main | #327 merged |
| feat/aut-11-kalshi-prop-mapping | 5215b7a | 2026-11-16 | ancestor of main | #328 merged |
| feat/aut-11-max-coverage | b8e5a31 | 2026-11-16 | tree identical to a main commit | none |
| feat/aut-12-kalshi-demo-paper-taker | c50dae7 | 2026-11-19 | ancestor of main | #355 merged |
| feat/bnk-11-an-daily-banking | 6f2fccc | 2026-11-16 | ancestor of main | #319 merged |
| feat/bnk-14-kalshi-futures-banking | fd78a77 | 2026-11-19 | ancestor of main | #354 merged |
| feat/bnk12-canonical-odds-layer | 543b299 | 2026-11-19 | ancestor of main | #349 merged |
| feat/clean-copy-cuts | 9c16277 | 2026-11-12 | ancestor of main | #247 merged |
| feat/dec-09-first-scorer-grader | cc9656a | 2026-11-16 | ancestor of main | #318 merged |
| feat/dec03-two-stage | a7a629f | 2026-11-14 | ancestor of main | #295 merged |
| feat/decisions-client | 1f00298 | 2026-11-13 | ancestor of main | #263 merged |
| feat/decisions-compliance-gate | 3db0c59 | 2026-11-13 | ancestor of main | #272 merged |
| feat/decisions-correction-sentinel | 44543aa | 2026-11-13 | ancestor of main | #275 merged |
| feat/decisions-ladder-adjudicator | 1dbab38 | 2026-11-13 | ancestor of main | #277 merged |
| feat/decisions-settlement-auditor | d8db927 | 2026-11-13 | ancestor of main | #271 merged |
| feat/decisions-weather | a500d82 | 2026-11-13 | ancestor of main | #279 merged |
| feat/first-basket-pbp-mirror | e5be38c | 2026-11-11 | ancestor of main | #235 merged |
| feat/first-scorer-outcomes | c9e4355 | 2026-11-11 | ancestor of main | #238 merged |
| feat/first-scorer-price-banking | e471aa8 | 2026-11-11 | ancestor of main | #236 merged |
| feat/futures-sleeve-board-feed | cae52c3 | 2026-11-19 | ancestor of main | #350 merged |
| feat/ia-03-design-pass | 6917f9f | 2026-11-13 | ancestor of main | #283 merged |
| feat/ia-04-logo-mapping | 2128617 | 2026-11-13 | ancestor of main | #291 merged |
| feat/ia-07-daily-card-screenshot | 4c7fd1d | 2026-11-15 | ancestor of main | #298 merged |
| feat/ia-08-nba-prop-card-view | 9b247cd | 2026-11-18 | tree identical to a main commit | #335 merged |
| feat/ia-09-card-unification-step1 | 057a615 | 2026-11-16 | ancestor of main | #352 merged, #336 merged |
| feat/ia-10-ladder-presentation | 5dbf900 | 2026-11-19 | ancestor of main | #353 merged |
| feat/ia-s6-discovery | a9a70cb | 2026-11-13 | ancestor of main | #276 merged |
| feat/kalshi-liquidity-probe | f6eaa5b | 2026-11-22 | ancestor of main | #359 merged |
| feat/kalshi-resting-engine | 5768310 | 2026-11-11 | ancestor of main | #224 merged |
| feat/kalshi-resting-simulator | 453b2f4 | 2026-11-11 | ancestor of main | #226 merged |
| feat/lad-02-frontend-replacement | 8972fe0 | 2026-11-13 | ancestor of main | #280 merged |
| feat/mak-01-settlement-capture | 0fa173c | 2026-11-24 | ancestor of main | #367 merged |
| feat/mak-02-rfq-fill-test | 4d9599c | 2026-11-26 | ancestor of main | #389 merged |
| feat/min-07-injury-pdf-provenance | 6182199 | 2026-11-13 | ancestor of main | #286 merged |
| feat/min-08-t60-capture | 8d66f95 | 2026-11-13 | ancestor of main | #288 merged |
| feat/minutes-arm-s-harness | 319a0c6 | 2026-11-11 | ancestor of main | #229 merged |
| feat/mod-03-all-rows-store | adb9cd3 | 2026-11-25 | ancestor of main | #373 merged |
| feat/mod-03-combo-joint | bc3ac8a | 2026-11-25 | ancestor of main | #374 merged |
| feat/mod-03-feature-points | 17402fe | 2026-11-25 | ancestor of main | #375 merged |
| feat/mod-03-measurement | 8811aa9 | 2026-11-25 | ancestor of main | #372 merged |
| feat/mod-04-cluster-a | 3eee22e | 2026-11-25 | ancestor of main | #377 merged |
| feat/mod-04-cluster-b | 1af8857 | 2026-11-25 | ancestor of main | #383 merged, #378 merged |
| feat/mod-04-cluster-c | 8c11df1 | 2026-11-25 | ancestor of main | #379 merged |
| feat/mod-04-cluster-e | b9b57e8 | 2026-11-25 | ancestor of main | #382 merged, #381 merged |
| feat/nba-designation-banking | 1383620 | 2026-11-11 | ancestor of main | #230 merged |
| feat/nbcsports-prose-archive | d94055e | 2026-11-12 | ancestor of main | #241 merged |
| feat/nov03-maker-launch | 7c4dba7 | 2026-11-14 | ancestor of main | #294 merged |
| feat/novig-nhl-taker-wiring | a88fd04 | 2026-11-12 | ancestor of main | #244 merged |
| feat/ops-10-crawler-policy | 74a8fd9 | 2026-11-15 | ancestor of main | #306 merged |
| feat/ops-12-mission-hurdle-ledger | dd00983 | 2026-11-16 | ancestor of main | #326 merged |
| feat/prd-04-slice1-blend-tiers | 97c914b | 2026-11-15 | ancestor of main | #300 merged |
| feat/prd-04-slice2-sharp-consensus | 899ff79 | 2026-11-15 | ancestor of main | #303 merged |
| feat/prophetx-live-quotes | 4262198 | 2026-12-11 | ancestor of main | #474 merged |
| feat/res-08-p4-consensus-outlier-replay | 42afd97 | 2026-11-16 | ancestor of main | #321 merged |
| feat/res-09-discovery-screen | d5af0ac | 2026-11-16 | ancestor of main | #320 merged |
| feat/res-10-distribution-pop-screen | fba21a3 | 2026-11-16 | ancestor of main | #322 merged |
| feat/res-11-intraday-pop-replay | 4ea8548 | 2026-11-16 | ancestor of main | #323 merged |
| feat/res-11-stage2-shadow | 835b2fc | 2026-11-16 | ancestor of main | #324 merged |
| feat/res-12-profitable-market-engine | 30135e3 | 2026-11-18 | ancestor of main | #342 merged |
| feat/res-12-rfq-ingest-filter | 2fd644e | 2026-11-26 | ancestor of main | #388 merged |
| feat/res17-settlement-alias | b72642d | 2026-11-22 | ancestor of main | #358 merged |
| feat/rfq-nfl-pricing-unlocks | f6030df | 2026-11-24 | ancestor of main | #366 merged |
| feat/rfq-prelock-wiring | c28c661 | 2026-11-24 | ancestor of main | #365 merged |
| feat/rfq-recorder-tape-v2 | 774b674 | 2026-11-25 | ancestor of main | #368 merged |
| feat/rfq-taker-replay-harness | 647f615 | 2026-11-18 | ancestor of main | #345 merged |
| feat/rfq-taker-window2 | 4a65bde | 2026-11-19 | ancestor of main | #346 merged |
| feat/rotowire-prose-puller | 3ff4a2d | 2026-11-11 | ancestor of main | #228 merged |
| feat/ui-aria-pilot-hyd4 | eda8acb | 2026-11-12 | ancestor of main | #246 merged |
| fix/dec08-feeds-dockerfile | e0fe9cd | 2026-11-13 | ancestor of main | #289 merged |
| fix/ia-06-mobile-filters-dates | 28c1779 | 2026-11-14 | ancestor of main | #296 merged |
| fix/kalshi-resting-prereqs | 5635381 | 2026-11-11 | ancestor of main | #225 merged |
| fix/mod04d-ci-ll-assertion | 0393cf5 | 2026-11-25 | ancestor of main | #384 merged |
| fix/nhl-saves-hardening-reconcile | ddb46a0 | 2026-11-13 | ancestor of main | #256 merged |
| fix/ops-01-bestbook-token-monitor | b066cef | 2026-11-13 | ancestor of main | #284 merged |
| fix/ops-01-bestbook-write-order | 8cc5151 | 2026-11-15 | ancestor of main | #301 merged |
| fix/ops-05-vercel-origin-transfer | ba295f1 | 2026-11-14 | ancestor of main | #297 merged |
| fix/ops-08-vercel-invocations | aa21654 | 2026-11-15 | ancestor of main | #302 merged |
| fix/ops-09-ci-env-failures | a38488b | 2026-11-15 | ancestor of main | #304 merged |
| fix/ops-11-isr-revalidate | 72f4db1 | 2026-11-15 | ancestor of main | #313 merged |
| fix/ops-13-alt-ladder-incremental | edefe09 | 2026-11-16 | ancestor of main | #329 merged |
| fix/ops-17-ev-games-cdn-cache | f7f747d | 2026-11-16 | ancestor of main | #333 merged |
| fix/picks-surfaces-alignment-v2 | 2e124e1 | 2026-11-13 | ancestor of main | #254 merged |
| fix/prd-03-card-fetch-completeness | 5fbbadb | 2026-11-15 | ancestor of main | #299 merged |
| fix/prd04-trained-skater-weights-revert | 3d696f7 | 2026-11-18 | ancestor of main | #344 merged |
| fix/preexisting-test-failures | 8e30683 | 2026-11-13 | ancestor of main | #257 merged |
| fix/remove-tools-tab-v2 | 44d8165 | 2026-11-13 | ancestor of main | #253 merged |
| fix/rotowire-resolver-typeahead | e363441 | 2026-11-11 | ancestor of main | #240 merged |
| fix/sgp-linemates-reconcile | f39a3f9 | 2026-11-13 | ancestor of main | #255 merged |
| fix/sgp-suppress-bad-nhl-shapes | 9f0c507 | 2026-11-12 | ancestor of main | #248 merged |
| ops-15-scheduler-dispatcher | 97c9942 | 2026-11-16 | ancestor of main | #330 merged |
| ops15/bp-live-parallel | 627ae05 | 2026-11-16 | ancestor of main | #334 merged |

## 4. The one-pass VM spec (read-only)

For every checkout that holds one of the 144 branches (directories `~/workspace/mlb-betting-*` and the worktrees in `git worktree list`), record, without changing anything:

1. `git status --porcelain=v1` (count and names of modified, staged and untracked files); `git stash list`.
2. `git log --oneline origin/<branch>..HEAD` (local-only commits) and whether the local HEAD tree equals the remote tip's tree (`git rev-parse HEAD^{tree}` vs `git rev-parse origin/<branch>^{tree}`).
3. For every modified or untracked file that also exists on main: `git hash-object <file>` against `git rev-parse origin/main:<file>`. Report IDENTICAL / DIFFERS / ABSENT ON MAIN per file. This is the method that classified the first 16.
4. Liveness: any process whose working directory is inside the checkout, and the newest file modification time in the last 3 hours (the earlier runs used the same stop rule).
5. Registry: grep WORKSTREAMS.md for the branch name and for any item ID it mentions.

Verdict rule, copied from the first 16 so the results are comparable:
- **DEAD:** clean, or every dirty or untracked file is byte-identical to main, or absent but its work is recorded as landed elsewhere in the registry. Disposition: retire the checkout (preserve a patch of any dirty content first, as before), then the branch can go in the delete-safe group.
- **DORMANT-BUT-REAL:** content that is not on main and belongs to a thread the registry shows as paused or open. Disposition: archive as a tag from a squashed commit, then retire.
- **LIVE:** a process in the directory or a file modified in the last 3 hours. Disposition: leave alone.
Preservation: never delete a checkout without a patch of its dirty files; use the recoverable trash for standalone clones.

## 5. What I did not check

- Any local checkout. No directory, stash, untracked file or local-only commit was seen. The remote-side result says nothing about uncommitted work.
- The 29 already-resolved branches beyond reading the addenda.
- PR content: I checked PR state and the ancestry or tree identity of the branch tip, not that each PR's diff matches the branch.
- Whether any of the 142 is referenced by a running process or a scheduled job by branch name.

