# GitHub branch cleanup inventory, Dec 26, 2026

## What this is

An inventory of every branch on `lmaynor/mlb-betting` (543 branches), taken Dec 26, 2026 after the push backlog was cleared. Nothing was deleted. Deletions happen only from Luc's approval of specific names on this list.

Method: each branch's tip commit and last-commit date come from the GitHub API. Merged means the branch tip is fully contained in `main` by ancestry (compare status `identical` or `behind`). Squash-merged branches do not show as merged by this test even when their content landed, so a branch marked unmerged can still have its work in `main` in squash form. In use means the branch was checked out in a local worktree when the inventory ran. Registry means the branch name appears in `~/workspace/beezy/WORKSTREAMS.md`. Stale means the last commit is more than 30 days old.

## Counts

- Active (recent, referenced in the registry, or in use): 275
- Merged and stale (fully merged into main, no commit in 30+ days): 211
- Unmerged and stale (not merged, no commit in 30+ days): 57

## Active (275)

| Branch | Tip | Last commit | Why active |
|---|---|---|---|
| beezy-ops/contest-api-fixture-timefix | d1e055315 | 2026-12-19 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-bets-header-fix | f74c26de2 | 2026-12-16 | last commit 11d ago |
| beezy-ops/contest-cadence-astra-policy | f79f3a33d | 2026-12-19 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-cashout-live-grading | 5f7187d3d | 2026-12-20 | named in WORKSTREAMS.md; last commit 6d ago |
| beezy-ops/contest-cashout-live-grading-v2 | 815374f6b | 2026-12-20 | named in WORKSTREAMS.md; last commit 6d ago |
| beezy-ops/contest-fau-fix | 20306104f | 2026-12-18 | last commit 8d ago |
| beezy-ops/contest-live-altlines | c1511d326 | 2026-12-18 | checked out in a local worktree; last commit 8d ago |
| beezy-ops/contest-live-cadence-fix | f3b8c451c | 2026-12-19 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-live-card-layout-fixes | 2e95c92a5 | 2026-12-16 | last commit 10d ago |
| beezy-ops/contest-pool-hidden-copy | c1204b608 | 2026-12-20 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-pool-settled | 0df3deb1a | 2026-12-19 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-pool-settled-layout | 22ef44058 | 2026-12-19 | named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-sgp-alt-legs | 48af17930 | 2026-12-19 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 7d ago |
| beezy-ops/contest-slip-alt-accumulate | ad8d70a5a | 2026-12-21 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 6d ago |
| beezy-ops/dec2-build-program | 2f7aa3a16 | 2026-12-03 | named in WORKSTREAMS.md; last commit 23d ago |
| beezy-ops/hillclimb-cons-confirm | 3bfdfdbb0 | 2026-12-20 | checked out in a local worktree; last commit 6d ago |
| beezy-ops/hillclimb-slate-cap | c0a7d0b54 | 2026-12-20 | checked out in a local worktree; last commit 6d ago |
| beezy-ops/mak-02-rfq-dec20-prep | 6f2a57d03 | 2026-12-18 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 8d ago |
| beezy-ops/mak-04-freshness-policy | 2d52e45b7 | 2026-12-21 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 6d ago |
| beezy-ops/mak-04-order-history-fix | 0c2620902 | 2026-12-14 | named in WORKSTREAMS.md; last commit 12d ago |
| beezy-ops/mak-04-recorder-matcher | 497247d04 | 2026-12-21 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 5d ago |
| beezy-ops/mod48-ece-function-fix | 7434551f2 | 2026-12-18 | checked out in a local worktree; last commit 8d ago |
| beezy-ops/mod58-replacement | 7cff08f2a | 2026-12-21 | named in WORKSTREAMS.md; last commit 5d ago |
| beezy-ops/mod58-sd-fullgen | 52fb237b0 | 2026-12-21 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 5d ago |
| beezy-ops/nhl-sog-card-hillclimb | 1e77814f7 | 2026-12-21 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 6d ago |
| beezy-ops/ops-100-witness-panel-fix | df4a41fb7 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-102-first-basket-model | 573f13f8f | 2026-12-08 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-106-parlay-gap-capture | ff764f8be | 2026-12-08 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-110-arbitrage-guards | c7d7e94a9 | 2026-12-14 | named in WORKSTREAMS.md; last commit 12d ago |
| beezy-ops/ops-110-contest-odds-passes | d072243c1 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-110-contest-tab | 0cc1a0dbe | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-110-seed-matcher | 0c4563881 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-112-contest-signin-fix | a5fdcaf13 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-113-contest-door | 69950e672 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-113-contest-standalone-app | a7fee3f6c | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-114-signin-bridge | 656769e57 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-115-board-search | a7337e50e | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-116-balance-chip | 1fd1de392 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-117-profit-boosts | 265cad2bb | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-119-main-site-cutover | 13698dacb | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-120-gated-signup | 510a67491 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-121-live-betting | dc7523fa9 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-121-live-betting-delivery | d330ae512 | 2026-12-10 | last commit 16d ago |
| beezy-ops/ops-122-sgp-cashout | 3b1f78650 | 2026-12-14 | named in WORKSTREAMS.md; last commit 12d ago |
| beezy-ops/ops-122-sgp-cashout-mirror | d2aea30f9 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-123-membership-repair | 104ede590 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-125-onboarding-stepper | 089a3b005 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-126-login-clerk-csp | d2cfb3319 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-131-bridge-signup-link | 518b6eb13 | 2026-12-08 | named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-133-chrome-sweep | ec3dbcad8 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-133-open-signup | b7f00652a | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-133-open-signup-r2 | 7e38c41b1 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-134-rfq-blend-edit | 5685bbb78 | 2026-12-08 | checked out in a local worktree; last commit 18d ago |
| beezy-ops/ops-134-shadow-activation | b3cb0f49c | 2026-12-13 | named in WORKSTREAMS.md; last commit 13d ago |
| beezy-ops/ops-135-signup-captcha | 695306a83 | 2026-12-08 | checked out in a local worktree; last commit 18d ago |
| beezy-ops/ops-136-landing-tiles | eee53c572 | 2026-12-08 | checked out in a local worktree; last commit 18d ago |
| beezy-ops/ops-137-post-signup | c030bdcd4 | 2026-12-08 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-139-clerk-core3-fix | 9b58498e3 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-140-witness-board-persist | 2974b3bbd | 2026-12-08 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-141-contest-return | 66f93e639 | 2026-12-08 | last commit 18d ago |
| beezy-ops/ops-143-onboarding-redesign | 86ab08796 | 2026-12-09 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 18d ago |
| beezy-ops/ops-144-crossing-performance | 4f178a259 | 2026-12-09 | checked out in a local worktree; last commit 18d ago |
| beezy-ops/ops-146-wind-alias-fix | 72f8cf1d5 | 2026-12-09 | named in WORKSTREAMS.md; last commit 17d ago |
| beezy-ops/ops-148-protect-csp | 7e0eb01b1 | 2026-12-09 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 17d ago |
| beezy-ops/ops-151-clerk-oidc-crossing | 44eea6349 | 2026-12-09 | checked out in a local worktree; last commit 17d ago |
| beezy-ops/ops-155-contest-mobile-ui | 937d48c87 | 2026-12-10 | checked out in a local worktree; last commit 17d ago |
| beezy-ops/ops-158-parlay-expansion | 3af1deb4f | 2026-12-10 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-159-sportsbook-polish | 595118b5e | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-161-sgpx | c19ca0e28 | 2026-12-10 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-162-alt-ladders-keypad | 3044b3eba | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-164-boost-eligibility | d1fb41d7f | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-164-boost-eligibility-on-main | 63db78a42 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-166-slip-clear-fix | aa838c5f9 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-170-contest-mobile-round | e5bfacf5d | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-172-contest-assets | 88c3654b4 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-174-chat-tab | 44c2ac5f8 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-178-chat-polling | 61225ba74 | 2026-12-10 | named in WORKSTREAMS.md; last commit 16d ago |
| beezy-ops/ops-183-attd-v2 | 84073ba3b | 2026-12-12 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-184-nba-points-thick | 5eed42554 | 2026-12-11 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 15d ago |
| beezy-ops/ops-185-nba-reb-ast | a58fc1b5f | 2026-12-12 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-186-nhl-points | caba339b2 | 2026-12-12 | named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-187-nba-threes | 8d829ab0f | 2026-12-12 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-188-nhl-pp-points | 3535f6350 | 2026-12-12 | named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-191-novig-depth-prints | bc87ad77c | 2026-12-12 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-204-embedded-signin | 37aaf7cdb | 2026-12-12 | named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-205-market-close-rule | 8f6131034 | 2026-12-12 | named in WORKSTREAMS.md; last commit 14d ago |
| beezy-ops/ops-206-code-exchange-telemetry | 49d8598fc | 2026-12-14 | named in WORKSTREAMS.md; last commit 12d ago |
| beezy-ops/ops-206-crossing-recovery | 6b1b6ef81 | 2026-12-12 | last commit 14d ago |
| beezy-ops/ops-206-stranded-crossing-retry | 9bc54cc14 | 2026-12-14 | named in WORKSTREAMS.md; last commit 12d ago |
| beezy-ops/ops-213-master-resolver | be57492d6 | 2026-12-15 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 11d ago |
| beezy-ops/ops-215-contest-snapshots | f9c527cf2 | 2026-12-14 | last commit 12d ago |
| beezy-ops/ops-216-adaptive-cadence-switch | 2baba63ec | 2026-12-14 | last commit 12d ago |
| beezy-ops/ops-221-cashout-payout-legs | 248021dba | 2026-12-23 | checked out in a local worktree; last commit 3d ago |
| beezy-ops/ops-222-keypad-fresh-entry | dbe7694c6 | 2026-12-23 | named in WORKSTREAMS.md; last commit 3d ago |
| beezy-ops/ops-223-mak02-nearfair-participation | 837caf458 | 2026-12-23 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 3d ago |
| beezy-ops/ops-226-tape-keying-join | 1ca0f3365 | 2026-12-27 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 0d ago |
| beezy-ops/ops-41-nba-pbp-cloud-job | 3ce537999 | 2026-12-04 | last commit 22d ago |
| beezy-ops/ops-67-b4-republication-ingest | 670f2586f | 2026-12-07 | checked out in a local worktree; last commit 19d ago |
| beezy-ops/ops-69-pmus-native-capture | 4ed4a6d08 | 2026-12-18 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 8d ago |
| beezy-ops/ops-69-pmus-stage1-fixes | d64f359ef | 2026-12-18 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 8d ago |
| beezy-ops/ops-72-mod37-generator-side | a983025c5 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-78-roll-aware-bank-guard | fa353b411 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-84-pr1-edge-dot | b8aae3e32 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-84-pr2-analytics-headings | 31ec1f230 | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-84-pr3-funnel-copy | 66aa31298 | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-84-pr4-label-register | 70321a2b3 | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-87-trim1-fast-cadence-shadow | b816813b8 | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-87-trim2-streaming-executor | ff5cb65c3 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-88-goals-vnext-v1 | 05587f33e | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-91-goals-vnext-v11 | d6ded85fe | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops-92-reboot-window-teardown-widening | cf655c4cb | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-94-first-basket-live-settlement | a632cac97 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| beezy-ops/ops-97-goals-vnext-v2 | 61bd63047 | 2026-12-07 | last commit 19d ago |
| beezy-ops/ops55-cloud-batch-runner | cb5f200ac | 2026-12-04 | named in WORKSTREAMS.md; last commit 22d ago |
| beezy-ops/ops59-settlement-capture | c12d5052a | 2026-12-05 | last commit 21d ago |
| beezy-ops/ops60-contest-bestbook-wiring | 134867586 | 2026-12-06 | named in WORKSTREAMS.md; last commit 20d ago |
| beezy-ops/repo-setup-fixes | de6698773 | 2026-12-21 | checked out in a local worktree; last commit 5d ago |
| beezy-ops/res-52-cbb-opener-banking | 367048091 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| docs/context-handoff-catchup-2026-12-23 | 9e84a5458 | 2026-12-24 | last commit 2d ago |
| docs/modeling-runs-2026-12-24 | 9de05ebc5 | 2026-12-25 | last commit 1d ago |
| feat/aeo-02-compare | 42fb4656b | 2026-11-23 | checked out in a local worktree |
| feat/aeo-02-home | 71b0cdf45 | 2026-11-23 | checked out in a local worktree |
| feat/aeo-02-picks | c34efac0c | 2026-11-23 | checked out in a local worktree |
| feat/aeo-02-redirect | 755f30847 | 2026-11-23 | checked out in a local worktree |
| feat/aeo-02-results | 9dc9fc45d | 2026-11-23 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/aeo-llms-pricing-title | b99dc520c | 2026-11-18 | named in WORKSTREAMS.md |
| feat/alt-ladder-sink | c87b23d84 | 2026-11-12 | named in WORKSTREAMS.md |
| feat/arm-t-graded-run | d861ba2ea | 2026-11-13 | checked out in a local worktree |
| feat/aut-01-closing-panel | c015e08fc | 2026-11-15 | checked out in a local worktree |
| feat/aut-01-dec1-scoring | a8b112ad2 | 2026-11-19 | named in WORKSTREAMS.md |
| feat/aut-01-evaluator-amendment | 329f63f65 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/aut-01-phase0-shadow | e01282fec | 2026-11-16 | checked out in a local worktree |
| feat/aut-01-shadow-runner | 92694fba8 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/aut-09-own-account-bettor | 27626848d | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/aut-10-ownbettor-paper-runner | bf713cdad | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/aut-11-kalshi-prop-mapping | 5215b7aaf | 2026-11-16 | checked out in a local worktree |
| feat/aut-11-max-coverage | b8e5a312d | 2026-11-16 | checked out in a local worktree |
| feat/aut-12-kalshi-demo-paper-taker | c50dae7d9 | 2026-11-19 | named in WORKSTREAMS.md |
| feat/bestbook-snapshot-cutover | 27a29f284 | 2026-11-30 | last commit 26d ago |
| feat/bnk-11-action-network-backfill | 5fb138e05 | 2026-11-16 | named in WORKSTREAMS.md |
| feat/bnk-11-an-daily-banking | 6f2fccc8a | 2026-11-16 | checked out in a local worktree |
| feat/bnk-14-kalshi-futures-banking | fd78a7737 | 2026-11-19 | named in WORKSTREAMS.md |
| feat/bnk12-canonical-odds-layer | 543b29975 | 2026-11-19 | named in WORKSTREAMS.md |
| feat/clean-copy-cuts | 9c162775c | 2026-11-13 | checked out in a local worktree |
| feat/dec-09-first-scorer-grader | cc9656a08 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/dec00-join-audit-cleanup | e22d9bd57 | 2026-11-14 | checked out in a local worktree |
| feat/dec03-two-stage | a7a629f84 | 2026-11-14 | checked out in a local worktree |
| feat/decisions-availability | f7be96ebb | 2026-11-13 | checked out in a local worktree |
| feat/decisions-claim-auditor | b18f86fef | 2026-11-14 | checked out in a local worktree |
| feat/decisions-client | 1f00298d9 | 2026-11-13 | checked out in a local worktree |
| feat/decisions-compliance-gate | 3db0c59e7 | 2026-11-13 | checked out in a local worktree |
| feat/decisions-correction-sentinel | 44543aa25 | 2026-11-13 | checked out in a local worktree |
| feat/decisions-fixtures-prep | fc83e84df | 2026-11-13 | checked out in a local worktree |
| feat/decisions-ladder-adjudicator | 1dbab38fa | 2026-11-13 | checked out in a local worktree |
| feat/decisions-settlement-auditor | d8db927dc | 2026-11-13 | checked out in a local worktree |
| feat/decisions-weather | a500d8235 | 2026-11-13 | checked out in a local worktree |
| feat/first-basket-pbp-mirror | e5be38cdb | 2026-11-12 | checked out in a local worktree |
| feat/first-scorer-outcomes | c9e4355d6 | 2026-11-12 | checked out in a local worktree |
| feat/first-scorer-price-banking | e471aa826 | 2026-11-12 | checked out in a local worktree |
| feat/futures-sleeve-board-feed | cae52c390 | 2026-11-19 | named in WORKSTREAMS.md |
| feat/ia-03-design-pass | 6917f9fd6 | 2026-11-14 | checked out in a local worktree |
| feat/ia-04-logo-mapping | 2128617c9 | 2026-11-14 | checked out in a local worktree |
| feat/ia-07-daily-card-screenshot | 4c7fd1d6c | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/ia-08-nba-prop-card-view | 9b247cdb2 | 2026-11-18 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/ia-09-card-unification-step1 | 057a615c5 | 2026-11-17 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/ia-10-ladder-presentation | 5dbf9004a | 2026-11-19 | named in WORKSTREAMS.md |
| feat/ia-s6-discovery | a9a70cbfb | 2026-11-13 | checked out in a local worktree |
| feat/kalshi-liquidity-probe | f6eaa5b7a | 2026-11-22 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/kalshi-resting-engine | 5768310da | 2026-11-11 | checked out in a local worktree |
| feat/kalshi-resting-simulator | 453b2f425 | 2026-11-11 | checked out in a local worktree |
| feat/kalshi-wide-spread-shadow | d761c8a06 | 2026-11-26 | checked out in a local worktree |
| feat/lad-02-frontend-replacement | 8972fe011 | 2026-11-14 | checked out in a local worktree |
| feat/ladders-v1-frontend | e01853fa3 | 2026-11-13 | checked out in a local worktree |
| feat/live-nfl-sniper | 543645e00 | 2026-11-30 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 27d ago |
| feat/mak-01-settlement-capture | 0fa173c5e | 2026-11-25 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/mak-02-combined-deploy | 16cb867cc | 2026-11-27 | named in WORKSTREAMS.md; last commit 29d ago |
| feat/mak-02-gate-relaxation | c1ae5ed75 | 2026-11-27 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 29d ago |
| feat/mak-02-hydration-fix | 521ef66d6 | 2026-11-27 | checked out in a local worktree; last commit 29d ago |
| feat/mak-02-quoter-wedge-guard | a02a5360c | 2026-11-29 | named in WORKSTREAMS.md; last commit 28d ago |
| feat/mak-02-rfq-fill-test | 4d9599cff | 2026-11-26 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 30d ago |
| feat/mak-02-thin-pricing | 79cbe222a | 2026-11-27 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 29d ago |
| feat/mak-03-novig-live-maker | b4763cf12 | 2026-11-26 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 30d ago |
| feat/min-07-injury-pdf-provenance | 61821996c | 2026-11-14 | checked out in a local worktree |
| feat/min-08-t60-capture | 8d66f95c8 | 2026-11-14 | checked out in a local worktree |
| feat/minutes-arm-s-harness | 319a0c6bc | 2026-11-11 | checked out in a local worktree |
| feat/minutes-arm-t-harness | e9d91e435 | 2026-11-11 | checked out in a local worktree |
| feat/mod-03-all-rows-store | adb9cd372 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-03-combo-joint | bc3ac8a11 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-03-feature-points | 17402fed9 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-03-measurement | 8811aa91a | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-04-cluster-a | 3eee22ed7 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-04-cluster-b | 1af885780 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-04-cluster-c | 8c11df17a | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-04-cluster-d | 077d98ed3 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/mod-04-cluster-e | b9b57e8a8 | 2026-11-25 | named in WORKSTREAMS.md |
| feat/modeling-build1 | 31ba8307b | 2026-11-29 | last commit 28d ago |
| feat/modeling-fundamental-rebounds | d88fc07f5 | 2026-11-30 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 26d ago |
| feat/nba-designation-banking | 13836209a | 2026-11-11 | checked out in a local worktree |
| feat/nbcsports-prose-archive | d94055e1c | 2026-11-12 | checked out in a local worktree |
| feat/nfl-engine-stage1-retest | 8a6cd662b | 2026-11-29 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 27d ago |
| feat/nhl-saves-hardening-d1 | ec79dcd89 | 2026-11-11 | checked out in a local worktree |
| feat/nov03-maker-launch | 7c4dba788 | 2026-11-14 | checked out in a local worktree |
| feat/novig-nhl-taker-wiring | a88fd0412 | 2026-11-12 | checked out in a local worktree |
| feat/ops-10-crawler-policy | 74a8fd9ea | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/ops-12-mission-hurdle-ledger | dd0098336 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/ops20-audit-quarantine | db8ecdb30 | 2026-11-27 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 29d ago |
| feat/ops20-walkforward-bank | c17984a5d | 2026-11-27 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 29d ago |
| feat/picks-surfaces-alignment | 26032cc33 | 2026-11-13 | checked out in a local worktree |
| feat/prd-04-slice1-blend-tiers | 97c914bb5 | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/prd-04-slice2-sharp-consensus | 899ff79d5 | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/prd-04-slice3-nhl-trained | fefae500f | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/prd-04-slice4-openers | 12524f4a4 | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/prophetx-live-quotes | 426219894 | 2026-12-12 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 14d ago |
| feat/recorder-intake-fix | 03989323b | 2026-11-28 | checked out in a local worktree; last commit 28d ago |
| feat/remove-tools-tab | 15ec4d887 | 2026-11-13 | checked out in a local worktree |
| feat/res-06-prelec-devig | 2c8e2e857 | 2026-11-14 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/res-08-p4-consensus-outlier-replay | 42afd978d | 2026-11-16 | checked out in a local worktree |
| feat/res-09-discovery-screen | d5af0ac5f | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/res-10-distribution-pop-screen | fba21a3f2 | 2026-11-16 | checked out in a local worktree |
| feat/res-11-intraday-pop-replay | 4ea85488e | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/res-11-stage2-shadow | 835b2fcff | 2026-11-16 | checked out in a local worktree |
| feat/res-12-profitable-market-engine | 30135e30e | 2026-11-18 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/res-12-rfq-ingest-filter | 2fd644e8d | 2026-11-26 | checked out in a local worktree; last commit 30d ago |
| feat/res17-settlement-alias | b72642df2 | 2026-11-22 | named in WORKSTREAMS.md |
| feat/rfq-nfl-pricing-unlocks | f6030df44 | 2026-11-24 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/rfq-prelock-wiring | c28c66198 | 2026-11-24 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/rfq-recorder-tape-v2 | 774b6742c | 2026-11-26 | checked out in a local worktree; named in WORKSTREAMS.md |
| feat/rfq-taker-replay-harness | 647f61552 | 2026-11-18 | named in WORKSTREAMS.md |
| feat/rfq-taker-window2 | 4a65bde5e | 2026-11-19 | named in WORKSTREAMS.md |
| feat/rfq-taker-window2-wiring | 1f0b36ede | 2026-11-19 | named in WORKSTREAMS.md |
| feat/rfq-taker-window2-wiring-rebased | 3ddcec3fb | 2026-11-19 | named in WORKSTREAMS.md |
| feat/rotowire-prose-puller | 3ff4a2d8f | 2026-11-11 | checked out in a local worktree |
| feat/sgp-real-linemates | 24ad0553a | 2026-11-13 | checked out in a local worktree |
| feat/ui-aria-pilot-hyd4 | eda8acb4a | 2026-11-12 | checked out in a local worktree |
| fix/dec08-feeds-dockerfile | e0fe9cd18 | 2026-11-14 | checked out in a local worktree |
| fix/ia-06-mobile-filters-dates | 28c17793a | 2026-11-14 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/kalshi-resting-prereqs | 56353816a | 2026-11-11 | checked out in a local worktree |
| fix/lad-04-odds-banking-nba-markets | 00626e9f3 | 2026-11-16 | named in WORKSTREAMS.md |
| fix/mod04d-ci-ll-assertion | 0393cf588 | 2026-11-25 | named in WORKSTREAMS.md |
| fix/mod04e-pandas223-missing-status | a2777d795 | 2026-11-26 | named in WORKSTREAMS.md |
| fix/nhl-saves-hardening-reconcile | ddb46a0f1 | 2026-11-13 | checked out in a local worktree |
| fix/oidc-callback-roles | 4851f8507 | 2026-12-09 | named in WORKSTREAMS.md; last commit 17d ago |
| fix/ops-01-bestbook-token-monitor | b066cefca | 2026-11-14 | checked out in a local worktree |
| fix/ops-01-bestbook-write-order | 8cc515161 | 2026-11-15 | checked out in a local worktree |
| fix/ops-05-vercel-origin-transfer | ba295f110 | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/ops-08-vercel-invocations | aa21654c5 | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/ops-09-ci-env-failures | a38488bdb | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/ops-09-poppler-ci | d1d6c8773 | 2026-11-16 | named in WORKSTREAMS.md |
| fix/ops-11-isr-revalidate | 72f4db147 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/ops-13-alt-ladder-incremental | edefe0995 | 2026-11-16 | checked out in a local worktree |
| fix/ops-17-ev-games-cdn-cache | f7f747d3b | 2026-11-16 | checked out in a local worktree |
| fix/ops-66-vercel-terminal-cache | f8e70b89a | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| fix/picks-surfaces-alignment-v2 | 2e124e181 | 2026-11-13 | checked out in a local worktree |
| fix/prd-03-card-fetch-completeness | 5fbbadbce | 2026-11-15 | checked out in a local worktree; named in WORKSTREAMS.md |
| fix/prd04-trained-skater-weights-revert | 3d696f758 | 2026-11-18 | named in WORKSTREAMS.md |
| fix/preexisting-test-failures | 8e3068396 | 2026-11-13 | checked out in a local worktree |
| fix/remove-tools-tab-v2 | 44d816556 | 2026-11-13 | checked out in a local worktree |
| fix/rotowire-resolver-typeahead | e36344114 | 2026-11-12 | checked out in a local worktree |
| fix/sgp-linemates-reconcile | f39a3f9d9 | 2026-11-13 | checked out in a local worktree |
| fix/sgp-suppress-bad-nhl-shapes | 9f0c507db | 2026-11-13 | checked out in a local worktree |
| kalshi | a890fe207 | 2026-08-11 | named in WORKSTREAMS.md |
| kr-b4-p1 | 55f1f6310 | 2026-12-07 | named in WORKSTREAMS.md; last commit 19d ago |
| kr-b4-p2 | 6adafb926 | 2026-12-07 | checked out in a local worktree; last commit 19d ago |
| main | 6cf8819d5 |  | named in WORKSTREAMS.md; last commit 0d ago |
| ops-15-scheduler-dispatcher | 97c994265 | 2026-11-16 | checked out in a local worktree; named in WORKSTREAMS.md |
| ops/beezy-baseline | 020d606a0 | 2026-11-30 | named in WORKSTREAMS.md; last commit 26d ago |
| ops/dockerfile-layer-caching | 031721d89 | 2026-11-30 | named in WORKSTREAMS.md; last commit 26d ago |
| ops15-an-daily-actions | 3ce66a3fa | 2026-11-16 | named in WORKSTREAMS.md |
| ops15/bp-live-parallel | 627ae0515 | 2026-11-16 | checked out in a local worktree |
| perf/api-index-audit | 7e0945006 | 2026-12-01 | last commit 25d ago |
| preserve/mod33-drive-sim-v2-20261207 | 0af6d9c5b | 2026-12-07 | checked out in a local worktree; named in WORKSTREAMS.md; last commit 19d ago |
| research/mod-cbb-props-extension | fe5d7ca7e | 2026-12-24 | last commit 2d ago |
| research/mod-nba-blk-v3 | 063907429 | 2026-12-24 | last commit 2d ago |
| research/mod-nba-per-v2 | a365c8fb8 | 2026-12-24 | last commit 2d ago |
| research/nfl-fringe-e1 | 175157e85 | 2026-12-25 | last commit 1d ago |

## Merged and stale (211)

| Branch | Tip | Last commit | Age (days) |
|---|---|---|---|
| analysis/bettingpros-market-eval-2026-10-15 | e6b90d66e | 2026-10-16 | 72 |
| analysis/gen-preds-backtest | 0d18622d1 | 2026-07-02 | 178 |
| analysis/sog-bettingpros-slack-rerun | 267ef64c3 | 2026-10-17 | 71 |
| beezy-platform-reframe | dfbedd879 | 2026-06-16 | 193 |
| calibration-coverage-pitcher-er-f1h | 7252f44e0 | 2026-06-24 | 185 |
| chore/cleanup-dead-css-lint | 1e0ad7070 | 2026-11-02 | 54 |
| claude/agy-gemini-integration-07023d | 06b62c245 | 2026-11-05 | 51 |
| claude/backlog-coding-options-LIQaI | a672a09d5 | 2026-05-24 | 216 |
| claude/boardui-installation-docs-c34cea | 4aa8df30f | 2026-11-02 | 54 |
| claude/casino-betting-tool-scope-8051d2 | b7d12e9d2 | 2026-11-17 | 39 |
| claude/daily-plays-graded-history-5a4d32 | 87f86e3bd | 2026-11-03 | 53 |
| claude/edge-players-from-projections | e72d293cf | 2026-11-04 | 53 |
| claude/game-lines-ui-nav-cleanup-f3dcbf | e6e3c5440 | 2026-11-04 | 53 |
| claude/kalshi-rfq-multileg-parlays-7a493a | de516b86f | 2026-11-05 | 51 |
| claude/kalshi-rfq-rejection-bugs-ebc21b | c7a78fdc7 | 2026-11-03 | 53 |
| claude/kalshi-rfq-review-6fb702 | 6de977072 | 2026-11-02 | 55 |
| claude/nba-props-quantitative-upgrade-816ba8 | 46c59455e | 2026-11-02 | 54 |
| claude/nba-props-tracking-joins | f0aa82605 | 2026-11-02 | 54 |
| claude/nba-props-walkforward-dvp-hurdle | f3263c368 | 2026-11-02 | 54 |
| claude/nfl-game-line-engine-3885ee | 03d87f210 | 2026-11-03 | 53 |
| claude/prop-engine-profitability-76be5c | ca394964f | 2026-11-03 | 54 |
| claude/vercel-cpu-storage-limits-9b9066 | 6fd9ecbac | 2026-11-02 | 54 |
| docs/claude-md-model-stack-and-pr-process | ccc636949 | 2026-11-05 | 51 |
| docs/contest-knowledge-store | 17f496b70 | 2026-11-18 | 39 |
| docs/deployed-state-2026-10-14 | b6e2a2fd8 | 2026-10-14 | 73 |
| docs/gamblingx-settlement-handoff | 136b8f29e | 2026-10-15 | 72 |
| docs/nba-skewed-points-verification | d08abcdc0 | 2026-11-05 | 51 |
| docs/nhl-shadow-on-main | 3a5b76ce6 | 2026-11-02 | 54 |
| docs/odds-migration | ea0f35de3 | 2026-06-29 | 180 |
| feat/aeo-basics | c6f7e4da8 | 2026-10-20 | 67 |
| feat/agy-exec-skill | bc4dbc773 | 2026-11-05 | 51 |
| feat/anon-traffic-id-v2 | eba2021aa | 2026-11-07 | 49 |
| feat/arm-s-designation-index | 9b64e7176 | 2026-11-13 | 43 |
| feat/arm-t-loader-machinery | a3e96657f | 2026-11-12 | 44 |
| feat/ath-alias-fix | 87b912755 | 2026-06-30 | 179 |
| feat/beezy-score-v2 | 5cc86e50e | 2026-10-15 | 72 |
| feat/beezy-v2-ev-terminal | 29ec6de98 | 2026-10-14 | 73 |
| feat/bestbook-derivative-archive | dad1c5640 | 2026-11-11 | 45 |
| feat/bettingpros-history-job | ec0c8400d | 2026-06-30 | 179 |
| feat/bettingpros-markets | eaf639af9 | 2026-06-29 | 180 |
| feat/bnk13-bettingpros-library | 729c2e16a | 2026-11-19 | 37 |
| feat/bp-job | 30fa90202 | 2026-06-29 | 180 |
| feat/bp-loader | 43b39dc9e | 2026-06-29 | 180 |
| feat/bp-parquet | e9c992455 | 2026-06-29 | 180 |
| feat/brand-fin-models-prop-research | cece45685 | 2026-10-17 | 70 |
| feat/d2-residual-training-calibration | 83e56d8f7 | 2026-11-11 | 45 |
| feat/daily-card-post-sheets | e2c0415f9 | 2026-10-20 | 67 |
| feat/dec00-join-audit-cleanup-repl | 0bc1e5f39 | 2026-11-14 | 42 |
| feat/decisions-availability-repl | 5d42f9f3e | 2026-11-14 | 42 |
| feat/decisions-claim-auditor-repl | 05ae4cef2 | 2026-11-14 | 42 |
| feat/decisions-prep-n1 | 2c8c7cebd | 2026-11-13 | 43 |
| feat/decisions-prep-n2 | 61d980481 | 2026-11-13 | 43 |
| feat/decisions-prep-n3 | 98996ff9f | 2026-11-13 | 43 |
| feat/decisions-prep-n5 | b33c965ab | 2026-11-13 | 43 |
| feat/decisions-prep-n6 | c5860b379 | 2026-11-13 | 43 |
| feat/discord-bot-postmessage | a7d7201c3 | 2026-10-19 | 68 |
| feat/discord-recap-ev-and-book-grouping-2026-08-20 | b8652927f | 2026-08-26 | 122 |
| feat/edge-analysis | afe475643 | 2026-06-11 | 199 |
| feat/edge-shot-charts | c8546160f | 2026-11-03 | 53 |
| feat/email-addresses | 59fc0501c | 2026-11-03 | 53 |
| feat/ev-local-pooled-novig-paper-orders | b338029fb | 2026-10-14 | 73 |
| feat/ev-remediate-job | 5cbd44d14 | 2026-10-03 | 84 |
| feat/ev-wide-book-sinka-pooled | faf736cbd | 2026-10-14 | 73 |
| feat/gamblingx-settlement-engine | 69511dd2e | 2026-10-15 | 72 |
| feat/game-line-harness | 06979af80 | 2026-11-05 | 51 |
| feat/gated-eval-core | 547f9fc94 | 2026-11-05 | 51 |
| feat/google-extended-canonical-allow | c414917db | 2026-11-18 | 38 |
| feat/headshots-book-icons | 33b219c1f | 2026-11-02 | 54 |
| feat/hr-no-netev-exchange-survival | 0c80de285 | 2026-10-14 | 73 |
| feat/ia-merge | b36e6f9ef | 2026-10-15 | 72 |
| feat/ia-s1-amendments | 90a6eb983 | 2026-11-13 | 43 |
| feat/ia-s2-gate | ad2e667c7 | 2026-11-13 | 43 |
| feat/ia-s3-picks | fbd07ca93 | 2026-11-13 | 43 |
| feat/ia-s4-tier | d6a419906 | 2026-11-13 | 43 |
| feat/ia-s5-cleanup | c1c8c384c | 2026-11-13 | 43 |
| feat/id-resolver-boxscore | b0cb41b21 | 2026-06-30 | 179 |
| feat/ladders-v1-backend | 47c99e939 | 2026-11-13 | 43 |
| feat/learn-system-coverage | 1fcf98df8 | 2026-11-06 | 50 |
| feat/live-lines | 346fbd57b | 2026-10-17 | 70 |
| feat/longshot-bias-study | 5db320a25 | 2026-10-14 | 73 |
| feat/min-06-alias-disambiguation | 65eec9c15 | 2026-11-14 | 42 |
| feat/minutes-arm-s-b1-blowout | 115c1cffa | 2026-11-12 | 45 |
| feat/minutes-arm-t-harness-v2 | 746949a78 | 2026-11-11 | 45 |
| feat/mlb-headshots-silo | 2a0aa1056 | 2026-10-14 | 73 |
| feat/mlb-projections | 50cd1cba5 | 2026-10-16 | 71 |
| feat/mod-01-engine-labeling | 33d375071 | 2026-11-22 | 34 |
| feat/mod-01-phase1 | 30b56cea6 | 2026-11-25 | 31 |
| feat/mod-02-phase2 | 6d717ba7d | 2026-11-25 | 31 |
| feat/mod-04-cluster-g | fdf69ffdf | 2026-11-25 | 31 |
| feat/model-health-gate | c8994b957 | 2026-06-11 | 199 |
| feat/multisport-ev-sweep | 9ba96fbca | 2026-10-14 | 73 |
| feat/n1-qb-kneel-feature | 51b3e263a | 2026-11-12 | 45 |
| feat/name-cleanup | 9c2019ec6 | 2026-06-30 | 179 |
| feat/nba-availability-minutes | b19783cdc | 2026-10-17 | 70 |
| feat/nba-data-minutes-hoopr | dd84358e7 | 2026-10-17 | 71 |
| feat/nba-gated-eval | b8a534053 | 2026-11-05 | 51 |
| feat/nba-joint-game-simulator | c28cc8c85 | 2026-11-05 | 51 |
| feat/nba-props-model | 924cda333 | 2026-10-14 | 73 |
| feat/nba-skewed-points-marginal-v2 | 4e668e2db | 2026-11-07 | 50 |
| feat/ncaab-bestbook-game-lines | c08771263 | 2026-11-04 | 53 |
| feat/ncaab-board | 9fb2ef9fe | 2026-11-04 | 53 |
| feat/nfl-data-infra-projections | dfcbd16fc | 2026-10-16 | 71 |
| feat/nfl-drive-simulator | 51cefd372 | 2026-11-05 | 51 |
| feat/nfl-gated-eval | c733397a5 | 2026-11-05 | 51 |
| feat/nfl-kalman-weather-vector-n6 | f0246beca | 2026-11-12 | 45 |
| feat/nfl-nflverse-ingest | d7cb192b3 | 2026-10-14 | 73 |
| feat/nfl-prop-systems | e9e6f0748 | 2026-10-14 | 73 |
| feat/nhl-bp-game-line-backfill | 4285e960f | 2026-11-06 | 51 |
| feat/nhl-data-feed | 7eae4386f | 2026-10-14 | 73 |
| feat/nhl-early-market-logger | a84a0a8b1 | 2026-11-11 | 45 |
| feat/nhl-jobs | f07230555 | 2026-10-14 | 73 |
| feat/nhl-nba-expansion | 3eaf7d803 | 2026-10-14 | 73 |
| feat/nhl-nba-infra | 96dae609e | 2026-10-14 | 73 |
| feat/nhl-nfl-signal-allowlist | 9e9f7195a | 2026-11-10 | 46 |
| feat/nhl-rotowire-lineups | 20f9c461b | 2026-11-05 | 51 |
| feat/nhl-saves-pull-audit-h1 | 075af616a | 2026-11-11 | 45 |
| feat/nhl-score-state-h2h3 | 352b11a27 | 2026-11-12 | 45 |
| feat/nhl-shift-toi-splits | 27c6e2fee | 2026-11-05 | 51 |
| feat/nhl-sog-props-model | 8451e4f84 | 2026-10-14 | 73 |
| feat/nhl-xg-goalie-props | 8f127e673 | 2026-10-16 | 71 |
| feat/no-slop-ui-refactor | 94de3ee23 | 2026-10-15 | 72 |
| feat/novig-exec-gate | 402c6b05c | 2026-11-05 | 51 |
| feat/novig-maker-paper-study | 6fd064dcf | 2026-11-14 | 42 |
| feat/novig-nba-taker-wiring | 5926f0aba | 2026-11-14 | 42 |
| feat/novig-shadow-banking | e26837b05 | 2026-11-05 | 51 |
| feat/odds-banking | 149c00dba | 2026-10-14 | 73 |
| feat/officials-trims-argon-d3-d4 | aa1d0e8e5 | 2026-11-11 | 45 |
| feat/parlay-primary | c97bb11c8 | 2026-06-29 | 180 |
| feat/parlayapi-history-job | a3745c648 | 2026-06-29 | 180 |
| feat/picks-ia | ed946e7fb | 2026-10-17 | 70 |
| feat/prd-04-slice3-nhl-trained-r2 | 09f022417 | 2026-11-16 | 41 |
| feat/prd-04-slice4-openers-r2 | 5a21371f7 | 2026-11-16 | 41 |
| feat/prediction-calibration | 0ff71a215 | 2026-06-11 | 198 |
| feat/prop-clv-banker | 5fd87ff32 | 2026-11-11 | 45 |
| feat/props-kelly-sizing | 6282e8a7a | 2026-11-04 | 53 |
| feat/props-market-residual-models | dbd2857a7 | 2026-11-05 | 51 |
| feat/props-signals-thread-and-game-days | 39ecd5db0 | 2026-10-17 | 70 |
| feat/quant-audit-fixes | 867e87cfd | 2026-10-17 | 70 |
| feat/reply-ammo-model-reasoning | 7c9001a77 | 2026-10-20 | 67 |
| feat/res17-betmgm-under-shadow | 1d30fb9f3 | 2026-11-19 | 37 |
| feat/rfq-candidate1-defaults | 02d87d841 | 2026-11-11 | 45 |
| feat/rfq-ncaa-bettingpros | 483c0e37c | 2026-11-10 | 46 |
| feat/score-after-each-snapshot | 0e70ca1c2 | 2026-06-26 | 184 |
| feat/sgp-relation-taxonomy | 63a5d48fa | 2026-11-11 | 45 |
| feat/site-latency-nfl-headshots | fa89f15fc | 2026-10-17 | 70 |
| feat/soccer-vertical-phase1 | 4a53b582e | 2026-11-04 | 53 |
| feat/sog-stats-api-backfill | ae11a9c4c | 2026-11-11 | 45 |
| feat/sport-backfills | d07090512 | 2026-10-14 | 73 |
| feat/stolen-base-model-2026-08-20 | d0928e3e7 | 2026-08-21 | 128 |
| feat/tweet-conversational-voice | ce811908c | 2026-10-19 | 68 |
| feat/tweet-drafter-reach | f90809d95 | 2026-10-19 | 68 |
| feat/tweet-reply-ammo-job | ab4532612 | 2026-10-19 | 68 |
| feat/ui-debt-typography-main | fc6650281 | 2026-10-17 | 70 |
| feat/unified-sport-picks | 85c3e1617 | 2026-10-17 | 70 |
| feat/verify-odds-history | 573f7ef9b | 2026-06-30 | 179 |
| feat/verify-settled-join | 483e8d07a | 2026-06-30 | 179 |
| feat/waitlist-email-capture | 207d2d981 | 2026-11-06 | 50 |
| fix-live-odds-guard | e57ee3e85 | 2026-06-24 | 185 |
| fix-storage-basedata-calltime | 41e49f921 | 2026-06-15 | 194 |
| fix/argon-audit-fixes-2026-11-18 | 5815fe9b3 | 2026-11-18 | 38 |
| fix/board-cdn-cache-control | a032c785f | 2026-11-07 | 50 |
| fix/book-abbrev-thescore | 392be555b | 2026-10-20 | 67 |
| fix/card-post-parity-280 | 509e73bd0 | 2026-10-20 | 67 |
| fix/code-audit-2026-10-02 | 4c2bedfe5 | 2026-10-03 | 84 |
| fix/daily-card-polish | cc9c8f5d2 | 2026-10-20 | 67 |
| fix/daily-play-score-gate | e08ee975e | 2026-11-10 | 46 |
| fix/day-strip-event-dates | f2d34fd28 | 2026-10-19 | 68 |
| fix/day-strip-exact-date | c092fb5d2 | 2026-10-19 | 68 |
| fix/dockerfile-copy-soccer | e4592b920 | 2026-11-04 | 52 |
| fix/drop-v3-dedup-index-creation | bddaab578 | 2026-10-15 | 72 |
| fix/ev-alert-tracking-and-pitcher-er-bug-2026-08-20 | 7721023fa | 2026-08-20 | 128 |
| fix/feature-data-pipeline-2026-08-19 | 0a07a6132 | 2026-08-19 | 129 |
| fix/fluid-cpu-burn | 228450a7c | 2026-11-06 | 50 |
| fix/gate-model-prob-auc | 095d81c84 | 2026-06-11 | 199 |
| fix/gate-roi-only | 28f851c30 | 2026-06-11 | 199 |
| fix/main-test-failures | fffe2b1ed | 2026-11-05 | 51 |
| fix/mod04d-slate-features | 0d77cfd2b | 2026-11-25 | 31 |
| fix/nba-inseason-gamelogs | 84ee42992 | 2026-10-20 | 67 |
| fix/ops-16-ev-projections-cdn-cache | ab28702eb | 2026-11-16 | 40 |
| fix/ops-18-ci-build-repair | f02b4f8a9 | 2026-11-25 | 31 |
| fix/ops-kalshi-iam-and-odds-primary | 72b597063 | 2026-08-11 | 137 |
| fix/picks-wiring | 881a5d036 | 2026-10-17 | 70 |
| fix/projections-edge-ev-copy | 71d8ca669 | 2026-10-20 | 67 |
| fix/reply-ammo-value-add | f4f2bd72b | 2026-11-03 | 53 |
| fix/restore-ops18-assertion | eefa07f33 | 2026-11-25 | 31 |
| fix/review-week1 | bc1888678 | 2026-07-05 | 174 |
| fix/rfq-matching-fixes | 84fc74ea1 | 2026-11-10 | 46 |
| fix/sb-weekly-retrain-jobs | 99b4971b1 | 2026-10-15 | 72 |
| fix/scheduler-invoker-iam | 4fa9e3e59 | 2026-10-14 | 73 |
| fix/security-audit-confirmed | 15a26c67f | 2026-11-05 | 51 |
| fix/setup-nhl-trained-props | 15beeca98 | 2026-11-10 | 46 |
| fix/stale-trained-props-gate-test | c68a0cb04 | 2026-11-11 | 45 |
| fix/tweet-copy-and-units | 32249cead | 2026-10-20 | 67 |
| fix/tweet-jobs-tweets-webhook | 19489bc52 | 2026-10-20 | 67 |
| fix/ui-consistency-sweep | 6a8c5d8c1 | 2026-10-15 | 72 |
| fix/understat-loader | c5cbdcf87 | 2026-11-04 | 52 |
| fix/verify-scale | 8b1de508e | 2026-07-01 | 179 |
| fix/zero-odds-real | f1bb7249a | 2026-07-01 | 179 |
| hotfix/hr-fetch-odds-return-type | 2224e6289 | 2026-06-26 | 184 |
| nba-backtest-findings | 66bcf171e | 2026-06-15 | 194 |
| nba-data-pipeline | 4dc7ac2dc | 2026-06-15 | 194 |
| nba-edge-cockpit | 3e5e9a32e | 2026-06-16 | 193 |
| nba-edge-dashboard | a1df55f93 | 2026-06-16 | 194 |
| nba-kaggle-ingest | 3ca7417f2 | 2026-06-15 | 194 |
| nba-odds-layer | f412a962a | 2026-06-15 | 194 |
| nba-parlay-accumulator | be3729a2d | 2026-06-15 | 194 |
| parlay-fleet-rampup | b4b5afd71 | 2026-06-24 | 185 |
| refactor/design-tokens | 8cf66bcb0 | 2026-11-02 | 54 |
| refactor/odds-client-split | 430c956e6 | 2026-11-02 | 54 |
| track-a/nrfi-drift-and-clv-scorecard | 02851b02c | 2026-06-28 | 181 |
| worktree-picks-redesign | a2de41157 | 2026-10-16 | 71 |

## Unmerged and stale (57)

| Branch | Tip | Last commit | Age (days) | Commits not in main | What it holds (tip commit subject) |
|---|---|---|---|---|---|
| analysis/hr-model-bakeoff | 606f9408d | 2026-08-17 | 131 | 30 | docs: update CONTEXT.md timestamp |
| analysis/kalshi-ingest | 4d77100b9 | 2026-07-23 | 156 | 8 | feat(kalshi): ingest Kalshi exchange mids -> odds_history as sharp reference |
| analysis/nrfi-historical-odds | bda047b05 | 2026-06-29 | 180 | 11 | merge: reconcile NRFI analysis with the BettingPros odds track |
| chore/og-headshots-cdn | dbc81a29e | 2026-10-16 | 71 | 1 | perf(beezy-vip): hotlink MLB headshots in OG card, drop 1,315 local jpgs |
| claude/beezy-ai-search-audit-bb8620 | 8b87e17b4 | 2026-10-24 | 64 | 4 | fix(seo): tidy compare page intro |
| claude/home-page-cleanup-84c276 | adb80c53a | 2026-10-26 | 62 | 6 | docs: mark consolidation scope as built |
| claude/indexnow-new-key | 121810d79 | 2026-10-24 | 63 | 1 | fix(seo): rotate IndexNow key |
| claude/jovial-shirley-7e831a | 03d9b38b7 | 2026-10-26 | 61 | 1 | fix(beezy-vip): bust og-card cache so Twitter refetches the default card |
| claude/kalshi-rfq-combo-lay-2b9f5e | 5a84be446 | 2026-10-25 | 62 | 2 | feat(kalshi-rfq): read-only production recorder + env flips |
| claude/nba-nfl-nhl-props-integration-fcf36e | 5bbfd24c4 | 2026-11-02 | 54 | 4 | docs: prod mlb-betting:latest retagged to the props image, with rollback digest |
| claude/nba-props-edge-analysis-014662 | 1efab0379 | 2026-10-24 | 63 | 1 | analysis(nba): price test of props model vs BettingPros history -- INSUFFICIENT |
| claude/nfl-props-generative-model-dafff0 | 56d600cc9 | 2026-11-02 | 54 | 6 | feat(nfl): per-stat allowlist for the hierarchical engine (pass_tds, rush_yds) |
| claude/nhl-props-engine-upgrade-11b452 | 3bccbc62c | 2026-11-02 | 54 | 5 | test(nhl): avoid np.trapezoid (CI numpy < 2) |
| claude/odds-api-evaluation-YKFJ8 | 4a0545c32 | 2026-05-25 | 215 | 1 | Wire sprint_speed_ft_sec into BATTER_HITS feature builder |
| claude/odds-arbitrage-altline-aab6b5 | 8a71b1579 | 2026-10-25 | 62 | 1 | feat(ev/odds): arbitrage and alt-line longshot modes, alt rungs and curve fair value in the board |
| claude/parlay-api-markets-budget-a02d7c | 26f7d7c82 | 2026-11-02 | 54 | 1 | feat(parlay): NFL sweep pulls 10 markets incl. anytime TD; rebalance 100k budget |
| claude/partycasino-american-book-038e44 | 581623266 | 2026-10-24 | 64 | 10 | feat(beezy-vip): bet365/Fliff/PointsBet app icons; show SugarHouse as BetRivers |
| claude/recent-commits-audit-4a4e44 | 525269053 | 2026-11-01 | 55 | 8 | docs: deploy record, price-board findings, .gcloudignore gotcha |
| claude/reply-ammo-weight-analysis-c0b3cd | 998e3cdc8 | 2026-10-24 | 64 | 1 | feat(tweet_drafter): three-part analysis for reply_ammo plays |
| claude/review-prs-146-158-c8724c | 18397a8e7 | 2026-11-02 | 54 | 1 | fix(props): tracked picks are zero-stake monitoring rows; Official gated on blend_ev; measured blend c |
| feat/anon-traffic-id | c07ef8f41 | 2026-11-06 | 50 | 1 | feat(analytics): header-level anonymous traffic identification |
| feat/bestbook-game-lines | ae63d20fc | 2026-11-02 | 54 | 2 | docs: deploy record for the BestBook game-line source |
| feat/bettingpros-cloud-run-job | 0964e794e | 2026-06-29 | 180 | 10 | feat: BettingPros backfill Cloud Run Job + shared core |
| feat/bettingpros-hr-api | cc617e046 | 2026-06-29 | 180 | 2 | fix: BettingPros offers limit caps at 10, not 100 |
| feat/brand-kit-solo-legal | 7b7a15182 | 2026-10-17 | 70 | 2 | Merge pull request #82 from lmaynor/feat/ui-debt-typography |
| feat/confidence-gated-engine-eval | 95e9073e1 | 2026-11-05 | 51 | 2 | Confidence-gated engine eval: dev/held-out results, garble leak verdicts, doc, CONTEXT entry |
| feat/contest-stake-rules-and-turn-on | 011962414 | 2026-11-18 | 39 | 2 | docs: update CONTEXT.md timestamp |
| feat/kalshi-rfq-game-interp | 52fdeab94 | 2026-10-26 | 61 | 1 | feat(kalshi-rfq): interpolate spread/total rungs (pooled, unvalidated) and explain unmapped game tickers |
| feat/kalshi-rfq-game-legs | 7c706ac60 | 2026-10-26 | 62 | 1 | feat(kalshi-rfq): game-winner legs, widened gates, unpriced-leg bound, per-leg tape diagnostics |
| feat/kalshi-rfq-gcp-recorder | b754658fe | 2026-10-26 | 62 | 2 | feat(kalshi-rfq): demo variant of the recorder job (plumbing test, no scheduler) |
| feat/kalshi-rfq-props-spreads | a83d66836 | 2026-10-26 | 61 | 1 | feat(kalshi-rfq): NBA/NHL/NFL prop legs from the ticker, spreads and totals, credit budget |
| feat/kalshi-rfq-quote-more | 27a3251f7 | 2026-11-02 | 54 | 8 | feat(kalshi-rfq): measured NFL/NBA same-game correlations; market-implied vs realized rho |
| feat/multisport-bp-features | 687109623 | 2026-10-15 | 72 | 1 | feat(ev): BettingPros live adapter, tagged pooled fallback, Compare-books drawer, OG recap card, teammate-abse |
| feat/nba-game-models | dc17957d0 | 2026-10-21 | 67 | 5 | feat(beezy-vip): NBA games board tab (/picks/nba/games), not deployed |
| feat/nba-skewed-points-marginal | 8f33e83b7 | 2026-11-07 | 50 | 2 | fix(nba): PR #191 fixes for the skewed points marginal -- refuse bad splits, exact-Normal fallbacks |
| feat/nhl-engine-v2-wiring | 7a26fbeee | 2026-11-02 | 54 | 1 | feat(nhl): market harness for the serving engine + goalie / shooter-xG hooks (default off) |
| feat/nhl-trained-model-serving | ed54b7a9a | 2026-11-02 | 54 | 5 | docs+deploy(nhl): record the deployed state, measured resources, flag-flip criteria; right-size jobs to 4Gi |
| feat/odds-logo-size | a40a754d3 | 2026-10-24 | 64 | 1 | style(ev/odds): larger, centered book logos in headers, BEST cell and picker |
| feat/odds-middles | 2c91ffad9 | 2026-10-26 | 61 | 1 | feat(ev): middles view in the Odds Terminal arbitrage mode |
| feat/odds-screen | dd16e129c | 2026-10-22 | 65 | 2 | fix(ev/odds): list thin-coverage lines as price comparison; honest empty state |
| feat/og-card-brand | 050a819ed | 2026-10-22 | 65 | 1 | feat(beezy-vip): use branded og-card.jpg as default OG/Twitter card |
| feat/reply-ammo-angles | 400684391 | 2026-10-25 | 62 | 1 | feat(reply_ammo): one Gemini call, three reply angles, anti-bot structure guards |
| feat/sgp-proxy-scanner | d24b63bc9 | 2026-10-21 | 66 | 1 | feat(analysis): sgp_proxy_scanner - official market vs SGP path scanner |
| feat/ui-debt-typography | 9ec40d683 | 2026-10-17 | 70 | 1 | feat(beezy-vip): one surface spec, 10px type floor, 3-face quant font stack |
| fix/alerts-threads-recap-stats | 4bd9fd034 | 2026-10-21 | 66 | 1 | feat(alerts): plain-English props alerts with slip threads; fix stale recap; add L7/L30 |
| fix/daily-card-tweet-nfl-headshots-offshore | 9b50f09f4 | 2026-10-21 | 66 | 3 | fix: hide offshore books everywhere they were still shown |
| fix/gcloudignore-engine-accuracy | 290fe6e28 | 2026-10-25 | 62 | 1 | fix(deploy): let engine-accuracy.json into the Cloud Build context |
| fix/middles-ladder-rungs | 9cbe5a355 | 2026-10-26 | 61 | 1 | fix(ev): middles ignore milestone ladder rungs; add +EV only filter |
| fix/odds-screen-thin-rows | d8ad9fbbe | 2026-10-22 | 65 | 1 | fix(ev/odds): list thin-coverage lines as price comparison; honest empty state |
| fix/offshore-everywhere | 0acef61ee | 2026-10-21 | 66 | 1 | fix: hide offshore books everywhere they were still shown |
| gcp-cost-optimizations | 167cb8852 | 2026-06-02 | 207 | 1 | perf: reduce GCP costs -- nccl layer fix, drop pybaseball, BATTER_HITS usecols |
| nfl/activate-hierarchical-engine | 8c624a54a | 2026-11-02 | 54 | 9 | Merge origin/main into nfl/activate-hierarchical-engine |
| nfl/hier-real-lines-and-serving-config | 71fda49a1 | 2026-11-02 | 54 | 9 | Merge remote-tracking branch 'origin/main' into nfl/hier-real-lines-and-serving-config |
| ops15-wif-push-test | 766858328 | 2026-11-16 | 40 | 1 | test: plain file probe (OPS-15) |
| reference/feature-recipes | c27afff80 | 2026-07-01 | 178 | 2 | reference: add Log5/odds-ratio matchup primitive from MLBDailyProjections |
| research/sgp-empirical-rho | 36b75acbf | 2026-10-20 | 67 | 2 | docs: handoff for SGP empirical-rho research |
| spike/first-inning-runsim | e58d94a80 | 2026-06-11 | 199 | 2 | spike: run-sim decision -- FAIL, do not rebuild as counts |

## Deletion run, Dec 26, 2026 (Luc's approval, 20:55 CT)

Luc approved deleting the 211 merged-and-stale branches above. Before any deletion, each branch was re-verified against the live remote: tip unchanged since this inventory, still fully merged into `main` by ancestry (compare status `identical` or `behind`), not the default branch, not named in `WORKSTREAMS.md`, and not checked out in any local worktree or clone on this machine.

- **Deleted: 180.** Every deleted name was confirmed gone on a fresh remote listing afterward; zero deletions failed. (One branch was deleted by a first pass that then crashed reading the empty 204 response; the resumed pass counted it and completed the rest.)
- **Skipped: 31.** Each of these is still checked out in a local worktree or clone directory on this machine, so it was left in place under the re-verification rule. All 31 still pass the other checks (tip unmoved, fully merged, no registry reference) and can be deleted once their local checkouts are retired:
  feat/anon-traffic-id-v2, feat/arm-s-designation-index, feat/arm-t-loader-machinery, feat/bestbook-derivative-archive, feat/dec00-join-audit-cleanup-repl, feat/game-line-harness, feat/google-extended-canonical-allow, feat/learn-system-coverage, feat/mod-02-phase2, feat/mod-04-cluster-g, feat/nba-skewed-points-marginal-v2, feat/nhl-early-market-logger, feat/nhl-nfl-signal-allowlist, feat/novig-maker-paper-study, feat/novig-nba-taker-wiring, feat/officials-trims-argon-d3-d4, feat/res17-betmgm-under-shadow, feat/rfq-ncaa-bettingpros, feat/sgp-relation-taxonomy, feat/soccer-vertical-phase1, feat/sog-stats-api-backfill, feat/waitlist-email-capture, fix/board-cdn-cache-control, fix/daily-play-score-gate, fix/fluid-cpu-burn, fix/mod04d-slate-features, fix/restore-ops18-assertion, fix/rfq-matching-fixes, fix/security-audit-confirmed, fix/setup-nhl-trained-props, fix/stale-trained-props-gate-test
- **Final remote branch count: 365.** Reconciliation: 543 at inventory, minus 180 deleted, plus 2 branches created by other lanes during the run (`beezy-ops/ops-227-slip-parlay-default` and `beezy-ops/ops-227-deploy`, from the contest slip fix) equals 365. The 275 active and 57 unmerged-and-stale branches were not touched.

## Closing note: the 220 DELETE-SAFE group (Dec 26, 2026)

The follow-on audit's 220 delete-safe branches were approved by Luc as one group at 21:25 CT and run the same night under the same re-verification discipline as the 211 above: **78 deleted and confirmed gone, 142 skipped because each is still checked out in a local worktree or clone directory** (every other check passed for all 142; they go when the local checkouts are retired). The remote reconciles exactly: 365 at this run's start, **287 branches** at the finish, with nothing created during the run. Full record in the deletion section appended to `GITHUB-BRANCH-AUDIT-REST-2026-12-26.md`. Combined with the 211 run, 258 branches have been deleted tonight; the remaining cleanup is the local-checkout skips (142 + the 31 from the 211 run), the 77 verified keeps, and the 35 decision items, all untouched.

## Addendum, Dec 26, 2026: retire-the-31 run (Luc's approval, 21:26 CT)

Luc approved retiring the 31 local checkouts from the 211 run and deleting their branches. Each checkout was located and safety-checked in place (uncommitted changes, stashes, commits not on the remote branch tip), and each remote branch was re-verified immediately before any action: **all 31 remote tips still match this inventory exactly, and all 31 are still fully merged into `main`.** No checkout was in use (no process running in any of them, no file modified in the prior 3 hours), and none holds a stash. **Result: 0 retired, 0 deleted, 31 held.** Every checkout failed at least one safety check, so nothing was removed and no branch was deleted. The remote still holds all 31; the final read after this run showed **287 branches** total (the 220-run's number above; this run changed nothing on the remote).

**Held for uncommitted working-tree changes (10).** In these checkouts every commit is already on GitHub (the local HEAD is an ancestor of the remote tip); what is at risk is uncommitted work in the directory:
- feat/nhl-nfl-signal-allowlist (`mlb-betting-allowlist`): 3 modified files (ev/model_picks.py, tests/test_model_picks.py, tests/test_props_signal_gates.py).
- feat/bestbook-derivative-archive (`mlb-betting-bestbook-arch`): 2 modified files plus untracked tests/test_bestbook_derivatives.py.
- fix/stale-trained-props-gate-test (`mlb-betting-clv-banker`): 3 modified files plus untracked ev/prop_clv_banker.py, deploy/setup_prop_clv_banker.sh, tests/test_prop_clv_banker.py.
- fix/fluid-cpu-burn (`mlb-betting-cpu`): 25 staged changes, including added beezy-vip/lib/board-page-loader.ts and 3 added test files.
- feat/learn-system-coverage (`mlb-betting-learn`): 17 modified files plus 2 untracked learn articles (closing-line-value-clv.md, odds-boost-ev.md).
- feat/res17-betmgm-under-shadow (`mlb-betting-mgm-shadow`): 4 untracked files (ev/betmgm_under_shadow.py, ev/betmgm_under_grading.py, and their tests).
- feat/nhl-early-market-logger (`mlb-betting-nhl-early`): 4 modified files plus untracked nhl/game/early_market.py and its test.
- fix/setup-nhl-trained-props (`mlb-betting-nhlflag`): 2 modified files (deploy/setup_daily_projections_job.sh, tests/test_deploy_scripts_iam.py).
- feat/sog-stats-api-backfill (`mlb-betting-sog-backfill`): untracked nhl/data/sog_backfill.py and tests/test_nhl_sog_backfill.py.
- feat/waitlist-email-capture (`mlb-betting-waitlist`): 5 modified files plus untracked waitlist form, API route, and 2 test files.

**Held because the checkout's HEAD commit is not on GitHub, content identical (15).** These are the local originals of replacement PR branches: the commit object exists only on this machine, but its file tree is byte-identical to the remote branch tip's tree, so no content would be lost; the hold is on the commit object itself, per the stop rule. Each would clear if Luc accepts the remote's re-created history as the record (or the local branch is pushed once to preserve the original commits):
feat/game-line-harness (`mlb-betting-183`), feat/nba-skewed-points-marginal-v2 (`mlb-betting-189v2`), feat/anon-traffic-id-v2 (`mlb-betting-202v2`), feat/arm-t-loader-machinery (`mlb-betting-arm-t-loader`), fix/daily-play-score-gate (`mlb-betting-cal40`), fix/board-cdn-cache-control (`mlb-betting-cdncc`), feat/dec00-join-audit-cleanup-repl (`mlb-betting-decrepl`), feat/mod-02-phase2 (`mlb-betting-mod01` and `mlb-betting-ops18`; the ops18 checkout also has 2 modified files), feat/rfq-ncaa-bettingpros (`mlb-betting-ncaa`), feat/novig-maker-paper-study (`mlb-betting-nov03`), feat/officials-trims-argon-d3-d4 (`mlb-betting-pr-a`), fix/rfq-matching-fixes (`mlb-betting-rfqmatch`), feat/google-extended-canonical-allow (`mlb-betting-robots`), fix/security-audit-confirmed (`mlb-betting-secfx`), feat/sgp-relation-taxonomy (`mlb-betting-sgp-taxonomy`).

**Held because the checkout's HEAD commit is not on GitHub and its content differs from the remote tip (6).** These hold genuinely different local content and need a decision before anything is removed:
- feat/arm-s-designation-index (`mlb-betting-arm-s-index`): local HEAD "Arm S: grouped designation index in build_cases + per-case prediction export" (Nov 12); its tree differs from the remote tip's tree.
- fix/mod04d-slate-features (`mlb-betting-mod04d`): local HEAD tree differs, plus 2 modified files and untracked mod04d/feature_bank.py, mod04c/oof_store.py, and 2 .bak scripts.
- feat/mod-04-cluster-g (`mlb-betting-mod04g`): local HEAD tree differs from the remote tip's tree.
- feat/novig-nba-taker-wiring (`mlb-betting-nov02`): local HEAD tree differs from the remote tip's tree.
- fix/restore-ops18-assertion (`mlb-betting-ops18fix`): local HEAD tree differs from the remote tip's tree.
- feat/soccer-vertical-phase1 (`mlb-betting-soccer`): local HEAD tree differs, plus untracked pr-body.md.

## Addendum, Dec 26, 2026: the 16 judged checkouts, dispositions executed (Luc's approval, 21:52 CT)

The judgment pass (`HELD-CHECKOUTS-VERDICTS-2026-12-26.md`) found 0 of the 16 live: 13 DEAD, 3 DORMANT-BUT-REAL. Luc approved carrying out its per-branch dispositions ("Carry out those dispositions," 21:52 CT), and they were executed the same night. Each checkout was re-verified against the judgment record before anything moved (all 16 matched; all 16 remote tips still matched this inventory), and the working-tree content of every dirty checkout was preserved as a patch in `~/workspace/beezy/held-checkout-archives/` first.

- **15 branches deleted**, each confirmed gone on a fresh listing afterward: feat/nhl-nfl-signal-allowlist, feat/bestbook-derivative-archive, fix/stale-trained-props-gate-test, fix/fluid-cpu-burn, feat/learn-system-coverage, feat/nhl-early-market-logger, fix/setup-nhl-trained-props, feat/sog-stats-api-backfill, feat/waitlist-email-capture, feat/novig-nba-taker-wiring (the 10 DEAD retire-outrights), plus feat/arm-s-designation-index, feat/mod-04-cluster-g, feat/soccer-vertical-phase1, fix/mod04d-slate-features, fix/restore-ops18-assertion (archive-first, below). Checkouts were retired recoverably: 10 by `git worktree remove`, 5 standalone clones to the recoverable trash (30-day window; trash ids in the verdicts file's execution addendum).
- **4 archive tags created** on the remote, each a Git Data API commit whose tree was verified identical to the held local content: `archive/feat-arm-s-designation-index-2026-12-26` (fdd991169b09), `archive/feat-mod-04-cluster-g-2026-12-26` (2d702667f51b), `archive/feat-soccer-vertical-phase1-2026-12-26` (98441aaeb513; tree = local HEAD plus the untracked pr-body.md, 1,430 files verified), and `archive/fix-restore-ops18-assertion-2026-12-26` (c95596f782c2; extra, alongside its prescribed patch).
- **2 archive patches filed** in `~/workspace/beezy/held-checkout-archives/`: `fix-mod04d-slate-features-held-content-2026-12-26.patch` (the MOD-04 feature bank, OOF store, shadow-script edits, and Dec 7 backups) and `fix-restore-ops18-assertion-commit-2026-12-26.patch`, alongside the 9 working-tree preservation patches for the dirty DEAD checkouts.
- **1 kept untouched:** feat/res17-betmgm-under-shadow. Its checkout and remote branch were verified at the end of the run exactly as found, pending the PR #351 decision.
- **Final remote branch count: 258.** Reconciliation: 287 at the last verified count, minus 14 deleted by the parallel 15-identical clearance lane in the same window, minus the 15 deleted here. Full per-branch record in the execution addendum to `HELD-CHECKOUTS-VERDICTS-2026-12-26.md`.

## Addendum, Dec 26, 2026: the identical-content 15 cleared (Luc's acceptance, 21:46 CT)

Luc accepted the remote's re-created history as the record for the 15 held branches whose local HEAD commit exists only on this machine but whose file tree is byte-identical to the remote tip's tree: "Accept the remote history as the record and clear the 15 identical ones." That acceptance covers exactly one thing, the local-only commit object (its original SHA and metadata) not being preserved. It does not cover any content difference, so every branch was re-verified fresh before anything was touched: the local checkout's HEAD tree hash compared against the remote tip's tree hash (tree objects, fetched live from the GitHub API), the remote tip SHA checked unchanged against this inventory, working tree clean, no stash, and no checkout in use by a live process (no process working directory in any of them, no file modified in the prior 3 hours). All 15 remote tips matched this inventory exactly, and all 15 tree pairs matched exactly.

**Cleared: 14 branches.** Each checkout was retired recoverably and its remote branch then deleted; every deleted name was confirmed gone on a fresh lookup afterward (all 14 return 404). Eleven checkouts were git worktrees, removed with `git worktree remove` (ten from the `mlb-betting-fix` repo, `mlb-betting-arm-t-loader` from the `mlb-betting-arm-s-index` repo). Three were standalone clones, moved to the recoverable trash (restorable for 30 days): `mlb-betting-decrepl` (trash 20261227-035151-ee30a266a4b341d68e9cbab81e8e0305), `mlb-betting-nov03` (trash 20261227-035151-8110cd5828b0425588e62740fbd24ecc), `mlb-betting-robots` (trash 20261227-035151-729e67cc7b594ed4bab78c892442f071). The cleared branches, with the local-only HEAD commit each leaves behind as a non-preserved original:
feat/game-line-harness (local HEAD b24e4ea8), feat/nba-skewed-points-marginal-v2 (b9fe7e13), feat/anon-traffic-id-v2 (28524d35), feat/arm-t-loader-machinery (07046086), fix/daily-play-score-gate (42944b38), fix/board-cdn-cache-control (95fdc300), feat/dec00-join-audit-cleanup-repl (120ad5e1), feat/rfq-ncaa-bettingpros (71546bf1), feat/novig-maker-paper-study (178e9d2c), feat/officials-trims-argon-d3-d4 (4ab05e1d), fix/rfq-matching-fixes (3f018e05), feat/google-extended-canonical-allow (5ae07675), fix/security-audit-confirmed (808ad45b), feat/sgp-relation-taxonomy (e2401def).

One judgment inside the 14, recorded openly: the `mlb-betting-secfx` checkout (fix/security-audit-confirmed) showed exactly one status entry, an untracked symlink `beezy-vip/node_modules` pointing at the main checkout's node_modules. No tracked file was modified and no authored file was untracked; the link itself was removed, the tree then read clean, and the worktree was retired. Nothing but the symlink was discarded.

**Held: 1 branch, feat/mod-02-phase2.** It has two checkouts. `mlb-betting-mod01` passes every check (clean, tree 28da55c5 identical to the remote tip's tree). `mlb-betting-ops18` carries 2 modified files (tests/test_decisions_claim_packaging.py, tests/test_nfl_props_hierarchical.py), the same dirt the retire-the-31 run found. Because the branch's deletion depends on that checkout being retired, the branch and both checkouts are held untouched. The remote branch is confirmed still present, tip 6d717ba7d unchanged. It clears when the ops18 modifications are dealt with on their own merits.

Tooling note, same as the 211 run: the API helper crashed on every DELETE reading the empty 204 success response, so deletion success was established by the fresh per-branch lookups above, not by the helper's output.

**Final remote branch count: 273**, read fresh by full pagination after the run. Reconciliation: 287 at this run's start, minus the 14 deleted, equals 273. Nothing else on the remote was touched.
