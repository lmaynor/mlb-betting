# GitHub branch audit: everything except the 211 merged-and-stale, Dec 26, 2026

## Bottom line

Luc asked for every remaining branch in `lmaynor/mlb-betting` to be audited so the repo can be cleaned completely. This audit covers the 332 branches that are NOT in the 211 merged-and-stale set the other lane is deleting (275 the earlier inventory called active, plus the 57 it called unmerged-and-stale). Nothing was deleted by this audit. Every branch below carries a disposition backed by a check, not by the earlier inventory's loose labels.

- **DELETE-SAFE: 220 branches.** Their content is provably on `main` already: 183 by ancestry, and 37 more by an exact tree match, meaning the branch's final file tree is byte-identical to a commit on `main` even though the branch's own commits never merged (the squash-merge case the ancestry test misses). Approving this group deletes 220 remote branches and loses no work. Together with the 211 already being deleted, that would take the repo from 543 branches to 112.
- **KEEP: 77 branches.** Verified open work: 35 are the head of an open pull request, 31 are checked out in a local worktree with work not on `main`, 10 have commits from the last 30 days that are not on `main`, and 1 is `main` itself.
- **DECISION: 35 branches.** Unique work that is not on `main` and shows no sign of being alive: no open PR, no worktree, nothing newer than 30 days. Each is listed individually below with what it holds and a one-line recommendation. All 35 come from the old unmerged-and-stale group; the other 22 of that group turned out to be delete-safe under the tree test.
- **Diverged local lines: 154 branches** have a local namesake whose tip differs from the remote, holding 289 local-only commits between them (fresh count tonight; the push lane measured 303 across 129 branches earlier, before tonight's lanes added and landed more work). Each pair is tabled below with both sides and a reconciliation recommendation. Most are one-commit drifts. Four need real decisions, covered under the diverged section.

The DECISION items that matter most, because they hold money-adjacent code:

1. **feat/kalshi-rfq-quote-more** (8 commits, Nov 2): same-game combo quoting scaffolding whose dollar risk caps were deliberately loosened for demo and never gated. Recommendation: archive as a tag and delete; do not land it. The frozen OPS-223 design replaced it.
2. **claude/kalshi-rfq-combo-lay-2b9f5e** (2 commits, Oct 25): the early RFQ market maker and combo-lay engine plus the first read-only production recorder. Recommendation: archive as a tag and delete; it is the ancestor of the OPS-223 line and worth a tagged record.
3. **feat/rfq-taker-window2-wiring** (1 commit, Nov 19, RES-12): Window 2 shadow wiring for the RFQ taker harness, superseded by its rebased successor line. Recommendation: abandon.

The headline diverged branch, **beezy-ops/ops-223-mak02-nearfair-participation**, gets its own section at the end. Short version: keep both lines, push the local line under a fresh name, never force-push, because the live S2 and control runners execute from the local tree.

**RESOLVED, Dec 27, 2026 (Luc-approved Dec 26, 2026, 22:08 CT): the local line is pushed.** The local branch (tip 21560570d5e36d839ab91879a6a6f141b9bc776e, the manifest re-freeze commit at the end of the seven gate fixes) now exists on GitHub as the new branch **beezy-ops/ops-223-mak02-nearfair-participation-live**, pushed through the Git Data API route: 13 commits newly created parent-first with exact SHA fidelity (f449d94 through 2156057), and the 15 probed mak02-chain ancestors a5a93f2 through ef31c84 already present and reused (with all earlier main history behind them). A fresh API read after the push verifies the -live branch tip equals the local tip exactly. The local tree was clean and idle at the push and remains at the same tip. The original remote branch is untouched at 837caf458a14e023416dbb4910db972ad5297f28, and PR #508 is unchanged (open, unmerged, head 837caf4, 2 commits, last updated Dec 23, 2026). No force push, no merge, no ref update to the original branch. The code-loss risk this audit flagged for the live line is closed at this tip; future local commits will need future pushes.

## How the checks work

- Ancestry: GitHub's compare of `main...<branch>` reporting the branch fully contained (`behind` or `identical`) proves its commits are on `main`.
- Tree match: the branch tip's tree SHA was compared against the tree SHA of every one of `main`'s 2,210 commits. An exact match proves the branch's final content landed on `main` however it was merged. This is the squash-merge test the earlier inventory lacked.
- Open PRs: all 35 open PR head branches were read from the API tonight.
- Worktrees: the local repo's 170 worktrees were listed fresh; a branch checked out in one is live local state.
- Registry: each branch name was checked against `~/workspace/beezy/WORKSTREAMS.md`. A registry mention alone did not earn a KEEP; the registry records finished work too. It is shown as a flag where it exists.
- Divergence: for each same-named local/remote pair, both ancestries were compared (exact object arithmetic where the remote tip exists in the local object store, 127 pairs; API-bounded walks for the other 28). Local-only means commits on the local line that the remote namesake does not have; where the method note says so, it means not reachable from any remote ref, which is the stricter loss test.
- Ages are days from the branch tip's commit date to Dec 27, 2026. Tips were re-read fresh tonight; the remote count is dropping while the other lane deletes the 211, and none of the branches below are in that set.

## DELETE-SAFE (220): approve as one group

Proof key: `ancestry` = fully contained in main; `tree @ xxxxxxx` = tip tree byte-identical to that commit on main. Flags: `wt` = a local worktree still has it checked out (deleting the remote ref does not touch the local copy); `div` = the local namesake has drifted, see the diverged table; `reg` = named in WORKSTREAMS.md (historical record).

| Branch | Tip | Last commit | Proof | Flags |
|---|---|---|---|---|
| beezy-ops/contest-api-fixture-timefix | d1e055315 | 2026-12-19 | ancestry | wt,div,reg |
| beezy-ops/contest-bets-header-fix | f74c26de2 | 2026-12-16 | ancestry | - |
| beezy-ops/contest-cadence-astra-policy | f79f3a33d | 2026-12-19 | ancestry | wt,div,reg |
| beezy-ops/contest-cashout-live-grading | 5f7187d3d | 2026-12-20 | tree-match ebc65c690 | div,reg |
| beezy-ops/contest-cashout-live-grading-v2 | 815374f6b | 2026-12-20 | ancestry | reg |
| beezy-ops/contest-fau-fix | 20306104f | 2026-12-18 | ancestry | div |
| beezy-ops/contest-live-altlines | c1511d326 | 2026-12-18 | ancestry | wt,div |
| beezy-ops/contest-live-cadence-fix | f3b8c451c | 2026-12-19 | ancestry | wt,div,reg |
| beezy-ops/contest-live-card-layout-fixes | 2e95c92a5 | 2026-12-16 | ancestry | - |
| beezy-ops/contest-pool-hidden-copy | c1204b608 | 2026-12-20 | ancestry | wt,div,reg |
| beezy-ops/contest-pool-settled | 0df3deb1a | 2026-12-19 | ancestry | wt,div,reg |
| beezy-ops/contest-pool-settled-layout | 22ef44058 | 2026-12-19 | ancestry | div,reg |
| beezy-ops/contest-sgp-alt-legs | 48af17930 | 2026-12-19 | ancestry | wt,div,reg |
| beezy-ops/contest-slip-alt-accumulate | ad8d70a5a | 2026-12-21 | ancestry | wt,div,reg |
| beezy-ops/dec2-build-program | 2f7aa3a16 | 2026-12-03 | ancestry | reg |
| beezy-ops/mak-04-freshness-policy | 2d52e45b7 | 2026-12-21 | ancestry | wt,div,reg |
| beezy-ops/mak-04-order-history-fix | 0c2620902 | 2026-12-14 | ancestry | reg |
| beezy-ops/mod58-replacement | 7cff08f2a | 2026-12-21 | ancestry | div,reg |
| beezy-ops/nhl-sog-card-hillclimb | 1e77814f7 | 2026-12-21 | ancestry | wt,div,reg |
| beezy-ops/ops-100-witness-panel-fix | df4a41fb7 | 2026-12-07 | ancestry | reg |
| beezy-ops/ops-110-arbitrage-guards | c7d7e94a9 | 2026-12-14 | ancestry | reg |
| beezy-ops/ops-110-contest-odds-passes | d072243c1 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-110-contest-tab | 0cc1a0dbe | 2026-12-08 | ancestry | - |
| beezy-ops/ops-110-seed-matcher | 0c4563881 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-112-contest-signin-fix | a5fdcaf13 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-113-contest-door | 69950e672 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-113-contest-standalone-app | a7fee3f6c | 2026-12-08 | ancestry | - |
| beezy-ops/ops-114-signin-bridge | 656769e57 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-115-board-search | a7337e50e | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-116-balance-chip | 1fd1de392 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-117-profit-boosts | 265cad2bb | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-119-main-site-cutover | 13698dacb | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-120-gated-signup | 510a67491 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-121-live-betting | dc7523fa9 | 2026-12-10 | tree-match 97cbc783c | reg |
| beezy-ops/ops-121-live-betting-delivery | d330ae512 | 2026-12-10 | ancestry | - |
| beezy-ops/ops-122-sgp-cashout | 3b1f78650 | 2026-12-14 | ancestry | reg |
| beezy-ops/ops-122-sgp-cashout-mirror | d2aea30f9 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-123-membership-repair | 104ede590 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-125-onboarding-stepper | 089a3b005 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-126-login-clerk-csp | d2cfb3319 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-131-bridge-signup-link | 518b6eb13 | 2026-12-08 | ancestry | reg |
| beezy-ops/ops-133-chrome-sweep | ec3dbcad8 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-133-open-signup-r2 | 7e38c41b1 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-134-rfq-blend-edit | 5685bbb78 | 2026-12-08 | ancestry | wt,div |
| beezy-ops/ops-134-shadow-activation | b3cb0f49c | 2026-12-13 | ancestry | reg |
| beezy-ops/ops-135-signup-captcha | 695306a83 | 2026-12-08 | ancestry | wt,div |
| beezy-ops/ops-136-landing-tiles | eee53c572 | 2026-12-08 | ancestry | wt,div |
| beezy-ops/ops-137-post-signup | c030bdcd4 | 2026-12-08 | ancestry | wt,div,reg |
| beezy-ops/ops-139-clerk-core3-fix | 9b58498e3 | 2026-12-08 | ancestry | div |
| beezy-ops/ops-140-witness-board-persist | 2974b3bbd | 2026-12-08 | ancestry | wt,div,reg |
| beezy-ops/ops-141-contest-return | 66f93e639 | 2026-12-08 | ancestry | - |
| beezy-ops/ops-143-onboarding-redesign | 86ab08796 | 2026-12-09 | tree-match 76cf40bbf | wt,div,reg |
| beezy-ops/ops-144-crossing-performance | 4f178a259 | 2026-12-09 | tree-match 6f93df381 | wt,div |
| beezy-ops/ops-146-wind-alias-fix | 72f8cf1d5 | 2026-12-09 | ancestry | reg |
| beezy-ops/ops-148-protect-csp | 7e0eb01b1 | 2026-12-09 | tree-match 690e448e6 | wt,div,reg |
| beezy-ops/ops-151-clerk-oidc-crossing | 44eea6349 | 2026-12-09 | tree-match 2d6d4828f | wt,div |
| beezy-ops/ops-155-contest-mobile-ui | 937d48c87 | 2026-12-10 | tree-match b5b5b0f21 | wt,div |
| beezy-ops/ops-158-parlay-expansion | 3af1deb4f | 2026-12-10 | ancestry | wt,div,reg |
| beezy-ops/ops-159-sportsbook-polish | 595118b5e | 2026-12-10 | ancestry | div,reg |
| beezy-ops/ops-161-sgpx | c19ca0e28 | 2026-12-10 | ancestry | wt,div,reg |
| beezy-ops/ops-162-alt-ladders-keypad | 3044b3eba | 2026-12-10 | ancestry | div,reg |
| beezy-ops/ops-164-boost-eligibility | d1fb41d7f | 2026-12-10 | tree-match 78956588d | div,reg |
| beezy-ops/ops-164-boost-eligibility-on-main | 63db78a42 | 2026-12-10 | ancestry | reg |
| beezy-ops/ops-170-contest-mobile-round | e5bfacf5d | 2026-12-10 | tree-match f10e5e40b | reg |
| beezy-ops/ops-172-contest-assets | 88c3654b4 | 2026-12-10 | tree-match 57f3a4938 | reg |
| beezy-ops/ops-174-chat-tab | 44c2ac5f8 | 2026-12-10 | ancestry | reg |
| beezy-ops/ops-178-chat-polling | 61225ba74 | 2026-12-10 | tree-match 20e992343 | reg |
| beezy-ops/ops-204-embedded-signin | 37aaf7cdb | 2026-12-12 | ancestry | reg |
| beezy-ops/ops-205-market-close-rule | 8f6131034 | 2026-12-12 | ancestry | reg |
| beezy-ops/ops-206-code-exchange-telemetry | 49d8598fc | 2026-12-14 | ancestry | reg |
| beezy-ops/ops-206-crossing-recovery | 6b1b6ef81 | 2026-12-12 | ancestry | - |
| beezy-ops/ops-206-stranded-crossing-retry | 9bc54cc14 | 2026-12-14 | ancestry | reg |
| beezy-ops/ops-215-contest-snapshots | f9c527cf2 | 2026-12-14 | ancestry | - |
| beezy-ops/ops-216-adaptive-cadence-switch | 2baba63ec | 2026-12-14 | ancestry | - |
| beezy-ops/ops-221-cashout-payout-legs | 248021dba | 2026-12-23 | ancestry | wt,div |
| beezy-ops/ops-222-keypad-fresh-entry | dbe7694c6 | 2026-12-23 | ancestry | reg |
| beezy-ops/ops-41-nba-pbp-cloud-job | 3ce537999 | 2026-12-04 | ancestry | - |
| beezy-ops/ops60-contest-bestbook-wiring | 134867586 | 2026-12-06 | ancestry | reg |
| claude/indexnow-new-key | 121810d79 | 2026-10-24 | tree-match d022c8422 | - |
| claude/nhl-props-engine-upgrade-11b452 | 3bccbc62c | 2026-11-02 | tree-match eaf5110d9 | - |
| claude/odds-arbitrage-altline-aab6b5 | 8a71b1579 | 2026-10-25 | tree-match b71ac0c8f | - |
| claude/partycasino-american-book-038e44 | 581623266 | 2026-10-24 | tree-match c8118c566 | - |
| claude/recent-commits-audit-4a4e44 | 525269053 | 2026-11-01 | tree-match 331fdfbfa | - |
| claude/review-prs-146-158-c8724c | 18397a8e7 | 2026-11-02 | tree-match 686ab3ec6 | - |
| feat/aeo-02-compare | 42fb4656b | 2026-11-23 | ancestry | wt,div |
| feat/aeo-02-home | 71b0cdf45 | 2026-11-23 | ancestry | wt,div |
| feat/aeo-02-picks | c34efac0c | 2026-11-23 | ancestry | wt,div |
| feat/aeo-02-redirect | 755f30847 | 2026-11-23 | ancestry | wt,div |
| feat/aeo-02-results | 9dc9fc45d | 2026-11-23 | ancestry | wt,div,reg |
| feat/aeo-llms-pricing-title | b99dc520c | 2026-11-18 | ancestry | reg |
| feat/alt-ladder-sink | c87b23d84 | 2026-11-12 | ancestry | div,reg |
| feat/arm-t-graded-run | d861ba2ea | 2026-11-13 | ancestry | wt,div |
| feat/aut-01-closing-panel | c015e08fc | 2026-11-15 | ancestry | wt,div |
| feat/aut-01-dec1-scoring | a8b112ad2 | 2026-11-19 | ancestry | reg |
| feat/aut-01-evaluator-amendment | 329f63f65 | 2026-11-16 | ancestry | wt,div,reg |
| feat/aut-01-phase0-shadow | e01282fec | 2026-11-16 | ancestry | wt,div |
| feat/aut-01-shadow-runner | 92694fba8 | 2026-11-16 | ancestry | wt,div,reg |
| feat/aut-09-own-account-bettor | 27626848d | 2026-11-16 | ancestry | wt,div,reg |
| feat/aut-10-ownbettor-paper-runner | bf713cdad | 2026-11-16 | ancestry | wt,div,reg |
| feat/aut-11-kalshi-prop-mapping | 5215b7aaf | 2026-11-16 | ancestry | wt,div |
| feat/aut-11-max-coverage | b8e5a312d | 2026-11-16 | tree-match 5215b7aaf | wt |
| feat/aut-12-kalshi-demo-paper-taker | c50dae7d9 | 2026-11-19 | ancestry | reg |
| feat/bettingpros-hr-api | cc617e046 | 2026-06-29 | tree-match 0b60af99e | - |
| feat/bnk-11-action-network-backfill | 5fb138e05 | 2026-11-16 | ancestry | div,reg |
| feat/bnk-11-an-daily-banking | 6f2fccc8a | 2026-11-16 | ancestry | wt,div |
| feat/bnk-14-kalshi-futures-banking | fd78a7737 | 2026-11-19 | ancestry | reg |
| feat/bnk12-canonical-odds-layer | 543b29975 | 2026-11-19 | ancestry | reg |
| feat/clean-copy-cuts | 9c162775c | 2026-11-13 | ancestry | wt,div |
| feat/dec-09-first-scorer-grader | cc9656a08 | 2026-11-16 | ancestry | wt,div,reg |
| feat/dec03-two-stage | a7a629f84 | 2026-11-14 | ancestry | wt,div |
| feat/decisions-client | 1f00298d9 | 2026-11-13 | ancestry | wt,div |
| feat/decisions-compliance-gate | 3db0c59e7 | 2026-11-13 | ancestry | wt,div |
| feat/decisions-correction-sentinel | 44543aa25 | 2026-11-13 | ancestry | wt,div |
| feat/decisions-ladder-adjudicator | 1dbab38fa | 2026-11-13 | ancestry | wt,div |
| feat/decisions-settlement-auditor | d8db927dc | 2026-11-13 | ancestry | wt,div |
| feat/decisions-weather | a500d8235 | 2026-11-13 | ancestry | wt,div |
| feat/first-basket-pbp-mirror | e5be38cdb | 2026-11-12 | ancestry | wt,div |
| feat/first-scorer-outcomes | c9e4355d6 | 2026-11-12 | ancestry | wt,div |
| feat/first-scorer-price-banking | e471aa826 | 2026-11-12 | ancestry | wt,div |
| feat/futures-sleeve-board-feed | cae52c390 | 2026-11-19 | ancestry | reg |
| feat/ia-03-design-pass | 6917f9fd6 | 2026-11-14 | ancestry | wt,div |
| feat/ia-04-logo-mapping | 2128617c9 | 2026-11-14 | ancestry | wt,div |
| feat/ia-07-daily-card-screenshot | 4c7fd1d6c | 2026-11-15 | ancestry | wt,div,reg |
| feat/ia-08-nba-prop-card-view | 9b247cdb2 | 2026-11-18 | tree-match 057a615c5 | wt,div,reg |
| feat/ia-09-card-unification-step1 | 057a615c5 | 2026-11-17 | ancestry | wt,div,reg |
| feat/ia-10-ladder-presentation | 5dbf9004a | 2026-11-19 | ancestry | reg |
| feat/ia-s6-discovery | a9a70cbfb | 2026-11-13 | ancestry | wt,div |
| feat/kalshi-liquidity-probe | f6eaa5b7a | 2026-11-22 | ancestry | wt,div,reg |
| feat/kalshi-resting-engine | 5768310da | 2026-11-11 | ancestry | wt,div |
| feat/kalshi-resting-simulator | 453b2f425 | 2026-11-11 | ancestry | wt,div |
| feat/kalshi-rfq-game-interp | 52fdeab94 | 2026-10-26 | tree-match 89d20096e | - |
| feat/kalshi-rfq-game-legs | 7c706ac60 | 2026-10-26 | tree-match b125d208e | - |
| feat/kalshi-rfq-gcp-recorder | b754658fe | 2026-10-26 | tree-match cae4415e9 | - |
| feat/kalshi-rfq-props-spreads | a83d66836 | 2026-10-26 | tree-match a9f260d53 | - |
| feat/lad-02-frontend-replacement | 8972fe011 | 2026-11-14 | ancestry | wt,div |
| feat/mak-01-settlement-capture | 0fa173c5e | 2026-11-25 | ancestry | wt,div,reg |
| feat/mak-02-rfq-fill-test | 4d9599cff | 2026-11-26 | ancestry | wt,div,reg |
| feat/min-07-injury-pdf-provenance | 61821996c | 2026-11-14 | ancestry | wt,div |
| feat/min-08-t60-capture | 8d66f95c8 | 2026-11-14 | ancestry | wt,div |
| feat/minutes-arm-s-harness | 319a0c6bc | 2026-11-11 | ancestry | wt,div |
| feat/mod-03-all-rows-store | adb9cd372 | 2026-11-25 | ancestry | reg |
| feat/mod-03-combo-joint | bc3ac8a11 | 2026-11-25 | ancestry | reg |
| feat/mod-03-feature-points | 17402fed9 | 2026-11-25 | ancestry | reg |
| feat/mod-03-measurement | 8811aa91a | 2026-11-25 | ancestry | reg |
| feat/mod-04-cluster-a | 3eee22ed7 | 2026-11-25 | ancestry | reg |
| feat/mod-04-cluster-b | 1af885780 | 2026-11-25 | ancestry | reg |
| feat/mod-04-cluster-c | 8c11df17a | 2026-11-25 | ancestry | reg |
| feat/mod-04-cluster-d | 077d98ed3 | 2026-11-25 | ancestry | reg |
| feat/mod-04-cluster-e | b9b57e8a8 | 2026-11-25 | ancestry | reg |
| feat/multisport-bp-features | 687109623 | 2026-10-15 | tree-match d7d4a33bf | - |
| feat/nba-designation-banking | 13836209a | 2026-11-11 | ancestry | wt,div |
| feat/nbcsports-prose-archive | d94055e1c | 2026-11-12 | ancestry | wt,div |
| feat/nhl-trained-model-serving | ed54b7a9a | 2026-11-02 | tree-match 12798aaa8 | - |
| feat/nov03-maker-launch | 7c4dba788 | 2026-11-14 | ancestry | wt,div |
| feat/novig-nhl-taker-wiring | a88fd0412 | 2026-11-12 | ancestry | wt,div |
| feat/odds-logo-size | a40a754d3 | 2026-10-24 | tree-match 9df00a795 | - |
| feat/odds-screen | dd16e129c | 2026-10-22 | tree-match 81225f419 | - |
| feat/ops-10-crawler-policy | 74a8fd9ea | 2026-11-15 | ancestry | wt,div,reg |
| feat/ops-12-mission-hurdle-ledger | dd0098336 | 2026-11-16 | ancestry | wt,div,reg |
| feat/prd-04-slice1-blend-tiers | 97c914bb5 | 2026-11-15 | ancestry | wt,div,reg |
| feat/prd-04-slice2-sharp-consensus | 899ff79d5 | 2026-11-15 | ancestry | wt,div,reg |
| feat/prophetx-live-quotes | 426219894 | 2026-12-12 | ancestry | wt,div,reg |
| feat/reply-ammo-angles | 400684391 | 2026-10-25 | tree-match ef9f98dc6 | - |
| feat/res-08-p4-consensus-outlier-replay | 42afd978d | 2026-11-16 | ancestry | wt,div |
| feat/res-09-discovery-screen | d5af0ac5f | 2026-11-16 | ancestry | wt,div,reg |
| feat/res-10-distribution-pop-screen | fba21a3f2 | 2026-11-16 | ancestry | wt,div |
| feat/res-11-intraday-pop-replay | 4ea85488e | 2026-11-16 | ancestry | wt,div,reg |
| feat/res-11-stage2-shadow | 835b2fcff | 2026-11-16 | ancestry | wt,div |
| feat/res-12-profitable-market-engine | 30135e30e | 2026-11-18 | ancestry | wt,div,reg |
| feat/res-12-rfq-ingest-filter | 2fd644e8d | 2026-11-26 | ancestry | wt,div |
| feat/res17-settlement-alias | b72642df2 | 2026-11-22 | ancestry | reg |
| feat/rfq-nfl-pricing-unlocks | f6030df44 | 2026-11-24 | ancestry | wt,div,reg |
| feat/rfq-prelock-wiring | c28c66198 | 2026-11-24 | ancestry | wt,div,reg |
| feat/rfq-recorder-tape-v2 | 774b6742c | 2026-11-26 | ancestry | wt,div,reg |
| feat/rfq-taker-replay-harness | 647f61552 | 2026-11-18 | ancestry | reg |
| feat/rfq-taker-window2 | 4a65bde5e | 2026-11-19 | ancestry | reg |
| feat/rfq-taker-window2-wiring-rebased | 3ddcec3fb | 2026-11-19 | ancestry | reg |
| feat/rotowire-prose-puller | 3ff4a2d8f | 2026-11-11 | ancestry | wt,div |
| feat/ui-aria-pilot-hyd4 | eda8acb4a | 2026-11-12 | ancestry | wt,div |
| fix/alerts-threads-recap-stats | 4bd9fd034 | 2026-10-21 | tree-match a479f63cd | - |
| fix/dec08-feeds-dockerfile | e0fe9cd18 | 2026-11-14 | ancestry | wt,div |
| fix/gcloudignore-engine-accuracy | 290fe6e28 | 2026-10-25 | tree-match 6d193fab3 | - |
| fix/ia-06-mobile-filters-dates | 28c17793a | 2026-11-14 | ancestry | wt,div,reg |
| fix/kalshi-resting-prereqs | 56353816a | 2026-11-11 | ancestry | wt,div |
| fix/lad-04-odds-banking-nba-markets | 00626e9f3 | 2026-11-16 | ancestry | reg |
| fix/middles-ladder-rungs | 9cbe5a355 | 2026-10-26 | tree-match 8e7dd4b5b | - |
| fix/mod04d-ci-ll-assertion | 0393cf588 | 2026-11-25 | ancestry | reg |
| fix/mod04e-pandas223-missing-status | a2777d795 | 2026-11-26 | ancestry | reg |
| fix/nhl-saves-hardening-reconcile | ddb46a0f1 | 2026-11-13 | ancestry | wt,div |
| fix/odds-screen-thin-rows | d8ad9fbbe | 2026-10-22 | tree-match 81225f419 | - |
| fix/offshore-everywhere | 0acef61ee | 2026-10-21 | tree-match 72c195ee6 | - |
| fix/oidc-callback-roles | 4851f8507 | 2026-12-09 | tree-match 595cfef1f | reg |
| fix/ops-01-bestbook-token-monitor | b066cefca | 2026-11-14 | ancestry | wt,div |
| fix/ops-01-bestbook-write-order | 8cc515161 | 2026-11-15 | ancestry | wt,div |
| fix/ops-05-vercel-origin-transfer | ba295f110 | 2026-11-15 | ancestry | wt,div,reg |
| fix/ops-08-vercel-invocations | aa21654c5 | 2026-11-15 | ancestry | wt,div,reg |
| fix/ops-09-ci-env-failures | a38488bdb | 2026-11-15 | ancestry | wt,div,reg |
| fix/ops-09-poppler-ci | d1d6c8773 | 2026-11-16 | ancestry | reg |
| fix/ops-11-isr-revalidate | 72f4db147 | 2026-11-16 | ancestry | wt,div,reg |
| fix/ops-13-alt-ladder-incremental | edefe0995 | 2026-11-16 | ancestry | wt,div |
| fix/ops-17-ev-games-cdn-cache | f7f747d3b | 2026-11-16 | ancestry | wt,div |
| fix/ops-66-vercel-terminal-cache | f8e70b89a | 2026-12-07 | ancestry | reg |
| fix/picks-surfaces-alignment-v2 | 2e124e181 | 2026-11-13 | ancestry | wt,div |
| fix/prd-03-card-fetch-completeness | 5fbbadbce | 2026-11-15 | ancestry | wt,div,reg |
| fix/prd04-trained-skater-weights-revert | 3d696f758 | 2026-11-18 | ancestry | reg |
| fix/preexisting-test-failures | 8e3068396 | 2026-11-13 | ancestry | wt,div |
| fix/remove-tools-tab-v2 | 44d816556 | 2026-11-13 | ancestry | wt,div |
| fix/rotowire-resolver-typeahead | e36344114 | 2026-11-12 | ancestry | wt,div |
| fix/sgp-linemates-reconcile | f39a3f9d9 | 2026-11-13 | ancestry | wt,div |
| fix/sgp-suppress-bad-nhl-shapes | 9f0c507db | 2026-11-13 | ancestry | wt,div |
| kalshi | a890fe207 | 2026-08-11 | ancestry | reg |
| kr-b4-p1 | 55f1f6310 | 2026-12-07 | ancestry | div,reg |
| nfl/activate-hierarchical-engine | 8c624a54a | 2026-11-02 | tree-match c32d4ec84 | - |
| nfl/hier-real-lines-and-serving-config | 71fda49a1 | 2026-11-02 | tree-match 732d2c924 | - |
| ops-15-scheduler-dispatcher | 97c994265 | 2026-11-16 | ancestry | wt,div,reg |
| ops/beezy-baseline | 020d606a0 | 2026-11-30 | ancestry | reg |
| ops/dockerfile-layer-caching | 031721d89 | 2026-11-30 | ancestry | reg |
| ops15-an-daily-actions | 3ce66a3fa | 2026-11-16 | ancestry | reg |
| ops15/bp-live-parallel | 627ae0515 | 2026-11-16 | ancestry | wt,div |
| perf/api-index-audit | 7e0945006 | 2026-12-01 | ancestry | - |

## KEEP (77): verified open work

| Branch | Tip | Last commit | Evidence |
|---|---|---|---|
| beezy-ops/hillclimb-cons-confirm | 3bfdfdbb0 | 2026-12-20 | checked out in a local worktree |
| beezy-ops/hillclimb-slate-cap | c0a7d0b54 | 2026-12-20 | checked out in a local worktree |
| beezy-ops/mak-02-rfq-dec20-prep | 6f2a57d03 | 2026-12-18 | open PR #490; checked out in a local worktree; local line diverged (3 local-only / 1 remote-only, see diverged table) |
| beezy-ops/mak-04-recorder-matcher | 497247d04 | 2026-12-21 | checked out in a local worktree |
| beezy-ops/mod48-ece-function-fix | 7434551f2 | 2026-12-18 | checked out in a local worktree |
| beezy-ops/mod58-sd-fullgen | 52fb237b0 | 2026-12-21 | checked out in a local worktree |
| beezy-ops/ops-102-first-basket-model | 573f13f8f | 2026-12-08 | open PR #419 |
| beezy-ops/ops-106-parlay-gap-capture | ff764f8be | 2026-12-08 | open PR #420 |
| beezy-ops/ops-133-open-signup | b7f00652a | 2026-12-08 | commits 18d ago not on main |
| beezy-ops/ops-166-slip-clear-fix | aa838c5f9 | 2026-12-10 | commits 16d ago not on main |
| beezy-ops/ops-183-attd-v2 | 84073ba3b | 2026-12-12 | open PR #468; checked out in a local worktree; local line diverged (0 local-only / 300 remote-only, see diverged table) |
| beezy-ops/ops-184-nba-points-thick | 5eed42554 | 2026-12-11 | open PR #467; checked out in a local worktree; local line diverged (0 local-only / 300 remote-only, see diverged table) |
| beezy-ops/ops-185-nba-reb-ast | a58fc1b5f | 2026-12-12 | open PR #469; checked out in a local worktree; local line diverged (2 local-only / 300 remote-only, see diverged table) |
| beezy-ops/ops-186-nhl-points | caba339b2 | 2026-12-12 | open PR #471 |
| beezy-ops/ops-187-nba-threes | 8d829ab0f | 2026-12-12 | open PR #470; checked out in a local worktree; local line diverged (0 local-only / 300 remote-only, see diverged table) |
| beezy-ops/ops-188-nhl-pp-points | 3535f6350 | 2026-12-12 | open PR #472 |
| beezy-ops/ops-191-novig-depth-prints | bc87ad77c | 2026-12-12 | open PR #473; checked out in a local worktree; local line diverged (0 local-only / 2 remote-only, see diverged table) |
| beezy-ops/ops-213-master-resolver | be57492d6 | 2026-12-15 | checked out in a local worktree |
| beezy-ops/ops-223-mak02-nearfair-participation | 837caf458 | 2026-12-23 | open PR #508; checked out in a local worktree; local line diverged (12 local-only / 2 remote-only, see diverged table) |
| beezy-ops/ops-226-tape-keying-join | 1ca0f3365 | 2026-12-27 | checked out in a local worktree |
| beezy-ops/ops-67-b4-republication-ingest | 670f2586f | 2026-12-07 | checked out in a local worktree |
| beezy-ops/ops-69-pmus-native-capture | 4ed4a6d08 | 2026-12-18 | open PR #491; checked out in a local worktree; local line diverged (4 local-only / 2 remote-only, see diverged table) |
| beezy-ops/ops-69-pmus-stage1-fixes | d64f359ef | 2026-12-18 | open PR #488; checked out in a local worktree; local line diverged (2 local-only / 1 remote-only, see diverged table) |
| beezy-ops/ops-72-mod37-generator-side | a983025c5 | 2026-12-07 | open PR #401 |
| beezy-ops/ops-78-roll-aware-bank-guard | fa353b411 | 2026-12-07 | open PR #404 |
| beezy-ops/ops-84-pr1-edge-dot | b8aae3e32 | 2026-12-07 | open PR #405 |
| beezy-ops/ops-84-pr2-analytics-headings | 31ec1f230 | 2026-12-07 | open PR #406 |
| beezy-ops/ops-84-pr3-funnel-copy | 66aa31298 | 2026-12-07 | open PR #407 |
| beezy-ops/ops-84-pr4-label-register | 70321a2b3 | 2026-12-07 | open PR #408 |
| beezy-ops/ops-87-trim1-fast-cadence-shadow | b816813b8 | 2026-12-07 | open PR #416 |
| beezy-ops/ops-87-trim2-streaming-executor | ff5cb65c3 | 2026-12-07 | open PR #411 |
| beezy-ops/ops-88-goals-vnext-v1 | 05587f33e | 2026-12-07 | open PR #410 |
| beezy-ops/ops-91-goals-vnext-v11 | d6ded85fe | 2026-12-07 | open PR #413 |
| beezy-ops/ops-92-reboot-window-teardown-widening | cf655c4cb | 2026-12-07 | open PR #414 |
| beezy-ops/ops-94-first-basket-live-settlement | a632cac97 | 2026-12-07 | open PR #417 |
| beezy-ops/ops-97-goals-vnext-v2 | 61bd63047 | 2026-12-07 | open PR #415 |
| beezy-ops/ops55-cloud-batch-runner | cb5f200ac | 2026-12-04 | open PR #398 |
| beezy-ops/ops59-settlement-capture | c12d5052a | 2026-12-05 | open PR #399 |
| beezy-ops/repo-setup-fixes | de6698773 | 2026-12-21 | checked out in a local worktree |
| beezy-ops/res-52-cbb-opener-banking | 367048091 | 2026-12-07 | open PR #409 |
| docs/context-handoff-catchup-2026-12-23 | 9e84a5458 | 2026-12-24 | open PR #509 |
| docs/modeling-runs-2026-12-24 | 9de05ebc5 | 2026-12-25 | commits 1d ago not on main |
| feat/bestbook-snapshot-cutover | 27a29f284 | 2026-11-30 | open PR #392; local line diverged (1 local-only / 1 remote-only, see diverged table) |
| feat/dec00-join-audit-cleanup | e22d9bd57 | 2026-11-14 | checked out in a local worktree; local line diverged (1 local-only / 1 remote-only, see diverged table) |
| feat/decisions-availability | f7be96ebb | 2026-11-13 | checked out in a local worktree; local line diverged (4 local-only / 2 remote-only, see diverged table) |
| feat/decisions-claim-auditor | b18f86fef | 2026-11-14 | checked out in a local worktree; local line diverged (4 local-only / 2 remote-only, see diverged table) |
| feat/decisions-fixtures-prep | fc83e84df | 2026-11-13 | checked out in a local worktree; local line diverged (1 local-only / 1 remote-only, see diverged table) |
| feat/kalshi-wide-spread-shadow | d761c8a06 | 2026-11-26 | open PR #387; checked out in a local worktree; local line diverged (1 local-only / 37 remote-only, see diverged table) |
| feat/ladders-v1-frontend | e01853fa3 | 2026-11-13 | checked out in a local worktree; local line diverged (2 local-only / 2 remote-only, see diverged table) |
| feat/live-nfl-sniper | 543645e00 | 2026-11-30 | checked out in a local worktree |
| feat/mak-02-combined-deploy | 16cb867cc | 2026-11-27 | commits 29d ago not on main |
| feat/mak-02-gate-relaxation | c1ae5ed75 | 2026-11-27 | checked out in a local worktree |
| feat/mak-02-hydration-fix | 521ef66d6 | 2026-11-27 | checked out in a local worktree |
| feat/mak-02-quoter-wedge-guard | a02a5360c | 2026-11-29 | commits 28d ago not on main |
| feat/mak-02-thin-pricing | 79cbe222a | 2026-11-27 | checked out in a local worktree |
| feat/mak-03-novig-live-maker | b4763cf12 | 2026-11-26 | checked out in a local worktree; local line diverged (0 local-only / 1 remote-only, see diverged table) |
| feat/minutes-arm-t-harness | e9d91e435 | 2026-11-11 | checked out in a local worktree; local line diverged (0 local-only / 1 remote-only, see diverged table) |
| feat/modeling-build1 | 31ba8307b | 2026-11-29 | commits 28d ago not on main |
| feat/modeling-fundamental-rebounds | d88fc07f5 | 2026-11-30 | open PR #391; checked out in a local worktree; local line diverged (2 local-only / 300 remote-only, see diverged table) |
| feat/nfl-engine-stage1-retest | 8a6cd662b | 2026-11-29 | checked out in a local worktree |
| feat/nhl-saves-hardening-d1 | ec79dcd89 | 2026-11-11 | checked out in a local worktree; local line diverged (0 local-only / 1 remote-only, see diverged table) |
| feat/ops20-audit-quarantine | db8ecdb30 | 2026-11-27 | checked out in a local worktree |
| feat/ops20-walkforward-bank | c17984a5d | 2026-11-27 | checked out in a local worktree |
| feat/picks-surfaces-alignment | 26032cc33 | 2026-11-13 | checked out in a local worktree; local line diverged (1 local-only / 1 remote-only, see diverged table) |
| feat/prd-04-slice3-nhl-trained | fefae500f | 2026-11-15 | checked out in a local worktree; local line diverged (0 local-only / 1 remote-only, see diverged table) |
| feat/prd-04-slice4-openers | 12524f4a4 | 2026-11-15 | checked out in a local worktree; local line diverged (0 local-only / 1 remote-only, see diverged table) |
| feat/recorder-intake-fix | 03989323b | 2026-11-28 | open PR #390; checked out in a local worktree; local line diverged (9 local-only / 5 remote-only, see diverged table) |
| feat/remove-tools-tab | 15ec4d887 | 2026-11-13 | checked out in a local worktree; local line diverged (1 local-only / 17 remote-only, see diverged table) |
| feat/res-06-prelec-devig | 2c8e2e857 | 2026-11-14 | checked out in a local worktree |
| feat/sgp-real-linemates | 24ad0553a | 2026-11-13 | checked out in a local worktree; local line diverged (1 local-only / 2 remote-only, see diverged table) |
| kr-b4-p2 | 6adafb926 | 2026-12-07 | checked out in a local worktree |
| main | 6cf8819d5 |  | default branch; local line diverged (0 local-only / 300 remote-only, see diverged table) |
| preserve/mod33-drive-sim-v2-20261207 | 0af6d9c5b | 2026-12-07 | open PR #402; checked out in a local worktree; local line diverged (1 local-only / 2 remote-only, see diverged table) |
| research/mod-cbb-props-extension | fe5d7ca7e | 2026-12-24 | commits 2d ago not on main |
| research/mod-nba-blk-v3 | 063907429 | 2026-12-24 | commits 2d ago not on main |
| research/mod-nba-per-v2 | a365c8fb8 | 2026-12-24 | commits 2d ago not on main |
| research/nfl-fringe-e1 | 175157e85 | 2026-12-25 | commits 1d ago not on main |

## DECISION (35): unique unmerged work, listed individually

| Branch | Commits not in main | Age | What it holds | Registry | Recommendation |
|---|---|---|---|---|---|
| analysis/hr-model-bakeoff | 30 | 131d | 30 commits of HR and all-system model bake-off work (gated out-of-sample CLV scorecards) from August. | none | Archive the tip as a tag, then delete. The bake-off scorecards are finished analysis; the model lines they fed have moved on. |
| analysis/kalshi-ingest | 8 | 156d | Kalshi exchange-mids ingest into odds_history as a sharp reference, plus shared old analysis ancestors. | none | Archive the tip as a tag, then delete. Early Kalshi mids ingest, superseded by the current Kalshi banking and recorder lines. |
| analysis/nrfi-historical-odds | 11 | 180d | NRFI historical-odds toolkit: backtest, market baseline, calibration, 2026 odds extraction. | none | Archive the tip as a tag, then delete. NRFI toolkit; MLB is parked to February, and the tag preserves it for the re-admission pack. |
| chore/og-headshots-cdn | 1 | 71d | Hotlinking MLB headshots in the OG card and dropping 1,315 local image files. | none | Abandon. One unlanded October perf commit; the OG card pipeline has been rebuilt since. |
| claude/beezy-ai-search-audit-bb8620 | 4 | 64d | SEO build-out: entity and pricing JSON-LD, About and compare pages, IndexNow script. | none | Archive the tip as a tag, then delete. SEO work never landed and is two months stale against a moved site. |
| claude/home-page-cleanup-84c276 | 6 | 62d | Dense multi-sport landing page and an MLB player-prop board from banked ParlayAPI snapshots. | none | Archive the tip as a tag, then delete. A landing-page rebuild that never landed; the site design has moved past it. |
| claude/jovial-shirley-7e831a | 1 | 61d | One commit busting the og-card cache so Twitter refetches the default card. | none | Abandon. A single og-card cache-bust fix from October. |
| claude/kalshi-rfq-combo-lay-2b9f5e | 2 | 62d | RFQ market maker with combo-lay engine (demo-only) and the read-only production recorder with env flips. | none | Archive the tip as a tag, then delete. The early RFQ maker and combo-lay engine (demo-only) plus the first production recorder; ancestor of the OPS-223 line, worth keeping as a tagged record, not a live branch. |
| claude/nba-nfl-nhl-props-integration-fcf36e | 4 | 54d | Props pick tracking/announcement integration for NBA, NFL, NHL plus production deploy records. | none | Abandon. Mostly deploy records from Nov 2; the integration it describes was superseded the same week. |
| claude/nba-props-edge-analysis-014662 | 1 | 63d | Price test of the props model against BettingPros history, verdict insufficient data. | none | Abandon. A one-commit analysis whose own verdict was INSUFFICIENT. |
| claude/nfl-props-generative-model-dafff0 | 6 | 54d | Hierarchical generative NFL prop engine (opportunity by efficiency funnels), shipped disabled, with its fix series. | none | Archive the tip as a tag, then delete. The only copy of the hierarchical NFL prop engine variant; it shipped OFF and was never enabled, but the tag keeps it recoverable. |
| claude/odds-api-evaluation-YKFJ8 | 1 | 215d | Wiring sprint_speed into the BATTER_HITS feature builder. | none | Abandon. One feature-builder commit from May 2026. |
| claude/parlay-api-markets-budget-a02d7c | 1 | 54d | NFL sweep pulling 10 ParlayAPI markets including anytime TD, with a rebalanced budget. | none | Abandon. A sweep configuration change superseded by the current banking setup. |
| claude/reply-ammo-weight-analysis-c0b3cd | 1 | 64d | Three-part analysis feature for reply-ammo plays in the tweet drafter. | none | Abandon. A tweet-drafter variant; the drafter was rebuilt on Dec 26. |
| feat/anon-traffic-id | 1 | 50d | Header-level anonymous traffic identification for analytics. | none | Abandon. An analytics feature that never landed and is 50 days stale. |
| feat/bestbook-game-lines | 2 | 54d | BestBook full-game ladders as a second source for the game-line price board, plus the deploy record. | none | Archive the tip as a tag, then delete. BestBook game-line source wiring plus its deploy record; game lines now bank through the live tape. |
| feat/bettingpros-cloud-run-job | 10 | 180d | BettingPros backfill Cloud Run job and shared core, on a stack of old unmerged analysis ancestors. | none | Archive the tip as a tag, then delete. The June BettingPros backfill job; BettingPros history now arrives by other routes. |
| feat/brand-kit-solo-legal | 2 | 70d | The October surface-spec commit (via a merge of PR #82) plus a legal/brand commit. | none | Abandon. Its substance is the same surface-spec commit held by feat/ui-debt-typography; the design system on main has moved past the October spec. |
| feat/confidence-gated-engine-eval | 2 | 51d | Pre-registered gated engine evaluation: protocol, two-stage driver, dev and held-out results, garble-leak verdicts. | none | Archive the tip as a tag, then delete. A finished methodology record (protocol plus verdicts); the tag preserves it. |
| feat/contest-stake-rules-and-turn-on | 2 | 39d | Two CONTEXT.md timestamp bumps only; the stake-rules work itself is not in the unmerged commits. | none | Abandon. The only unmerged commits are two CONTEXT.md timestamp bumps; nothing of substance would be lost. |
| feat/kalshi-rfq-quote-more | 8 | 54d | Long same-game combo quoting with capped SGP buffer and risk-cap flags, point-in-time replay of settled combos, replay join fixes. | none | Archive the tip as a tag, then delete, and do not land it. Combo-quoting scaffolding whose dollar risk caps were deliberately loosened for demo and never gated; the frozen OPS-223 design replaced it. |
| feat/nba-game-models | 5 | 67d | NBA moneyline, spread and totals game models, availability features, games-board payload and API (never deployed). | none | Archive the tip as a tag, then delete. NBA game models and a board that were explicitly never deployed; NBA work continued on other lines. |
| feat/nba-skewed-points-marginal | 2 | 50d | Right-skewed points marginal from the #186 calibration study, plus the PR #191 review fixes. | none | Archive the tip as a tag, then delete. A real model artifact (skewed points marginal plus its PR #191 fixes) that never landed; the tag keeps it revivable if the calibration study reopens. |
| feat/nhl-engine-v2-wiring | 1 | 54d | Market harness for the NHL serving engine with goalie and shooter-xG hooks, default off. | none | Abandon. One harness commit with hooks default-off; NHL serving has moved on. |
| feat/odds-middles | 1 | 61d | Middles view in the Odds Terminal arbitrage mode. | none | Abandon. A middles view for an Odds Terminal that has been rebuilt since. |
| feat/og-card-brand | 1 | 65d | Branded og-card.jpg as the default OG and Twitter card. | none | Abandon. A single branding commit from October. |
| feat/rfq-taker-window2-wiring | 1 | 37d | RES-12 PR-A: Window 2 shadow wiring for the RFQ taker harness. | RES-12 | Abandon. Superseded by the rebased window-2 line; RES-12's later work does not depend on this wiring commit. |
| feat/sgp-proxy-scanner | 1 | 66d | Scanner comparing official market prices against SGP path prices. | none | Abandon. A one-commit analysis scanner from October. |
| feat/ui-debt-typography | 1 | 70d | The October surface spec: 10px type floor and 3-face quant font stack. | none | Abandon. See feat/brand-kit-solo-legal; the pair holds one October design spec that main has moved past. |
| fix/daily-card-tweet-nfl-headshots-offshore | 3 | 66d | Daily-card fixes: all 5 picks in the post, NFL headshots, offshore books hidden. | none | Abandon. The offshore-books fix in it landed through fix/offshore-everywhere (delete-safe above); the rest is October card polish. |
| gcp-cost-optimizations | 1 | 207d | GCP cost reductions: NCCL layer fix, dropping pybaseball, BATTER_HITS column trimming. | none | Abandon. A June cost commit; the infrastructure it tuned has changed repeatedly since. |
| ops15-wif-push-test | 1 | 40d | A plain file probe used to test the push path (OPS-15). | none | Abandon. It is a plain file probe created to test pushing. |
| reference/feature-recipes | 2 | 178d | Feature recipes mined from an external baseball project, including a Log5 odds-ratio matchup primitive. | none | Archive the tip as a tag, then delete. Reference material mined from an external project; the tag preserves it at no branch cost. |
| research/sgp-empirical-rho | 2 | 67d | Empirical Gaussian-copula rho for same-game MLB prop pairs, plus the handoff doc. | none | Archive the tip as a tag, then delete. Finished SGP rho research plus its handoff doc. |
| spike/first-inning-runsim | 2 | 199d | First-inning run-distribution count model spike; concluded FAIL. | none | Abandon. The branch's own verdict is FAIL, do not rebuild. |

## Diverged local lines (154 branches plus main)

Each row: what the local line holds that the remote namesake does not, what the remote holds that the local line does not, and the recommended reconciliation. Subjects are the newest commit on each side. `main` itself is diverged in the harmless direction: the local `main` has 0 unique commits and is simply behind the remote (300+ remote commits past the local snapshot; the count was capped). Nothing local would be lost by fast-forwarding local `main` when a lane next needs it.

| Branch | Local-only | Newest local-only commit | Remote-only | Newest remote-only commit | Recommendation |
|---|---|---|---|---|---|
| beezy-ops/contest-api-fixture-timefix | 1 | Contest API tests: build fixture contest/game relative to runtime | 1 | Contest API tests: build fixture contest/game relative to runtime | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-cadence-astra-policy | 2 | OPS-163: Astra cadence policy - two clocks, five tiers, minute-slot gate, 80s availability cutoff | 3 | OPS-163: Astra cadence policy - two clocks, five tiers, minute-slot gate, 80s availability cutoff | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-cashout-live-grading | 2 | Merge remote-tracking branch 'origin/main' into beezy-ops/contest-cashout-live-grading | 2 | OPS-163: merge main (PR #500 SGP alt legs) into cashout live grading - unified latent carries both alt-leg shi | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-fau-fix | 1 | Contest FAU fix: shared team-name canonicalization for BestBook matching + live display backstop | 1 | Contest FAU fix: shared team-name canonicalization for BestBook matching + live display backstop | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-live-altlines | 1 | Contest: live alt lines validate against the live main quote | 1 | Contest: live alt lines validate against the live main quote | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-live-cadence-fix | 1 | OPS-163: cadence - dormant engine_off no longer starves live quotes while live betting is open | 1 | OPS-163: cadence - dormant engine_off no longer starves live quotes while live betting is open | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-pool-hidden-copy | 1 | OPS-163 Contest: pool hidden legs render as one plain HIDDEN line | 1 | OPS-163 Contest: pool hidden legs render as one plain HIDDEN line | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-pool-settled | 2 | Contest: pool tab Settled column and My Bets leg dots | 3 | Contest: pool tab Settled column and My Bets leg dots | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-pool-settled-layout | 1 | Contest: pool Settled column fits phone widths | 4 | Merge branch 'main' into beezy-ops/contest-pool-settled-layout | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-sgp-alt-legs | 1 | OPS-163: alt legs inside same-game groups - ladder legs price through the shifted latent | 1 | OPS-163: alt legs inside same-game groups - ladder legs price through the shifted latent | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/contest-slip-alt-accumulate | 3 | Snapshot main ebc65c6 (PR #502 union) onto slip-alt-accumulate tree | 4 | OPS-163: bring slip-alt-accumulate tree up to main ebc65c6 (PR #502 union) for merge | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/mak-02-rfq-dec20-prep | 3 | MAK-02: fix rfq_commence_map scoring path per Neon Dec 22 ruling | 1 | MAK-02: Dec 20 RFQ restart prep (SIZE_UNKNOWN target-cost sizing, shadow-gate scorer, Neon Q6 stale-leg bar) | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| beezy-ops/mak-04-freshness-policy | 14 | MAK-04: stage-1 opportunity-viability reporting in the settlement grader (summarize_stage1_decisions + update_ | 2 | MAK-04: paper clock follower, settlement grader, stage-1 reporting (sync of local 1fa045b, e047ef7, c39a852, s | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/mod58-replacement | 1 | MOD-58 replacement: GAM build, pipeline capture/replay, preregistration, control harness, desktop fit job | 1 | MOD-58 replacement: GAM build, pipeline capture/replay, preregistration, control harness, desktop fit job | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/nhl-sog-card-hillclimb | 4 | NHL-09: consensus-confirmation floor dose 2.5pp -> 5.0pp (hillclimb R2-08/R3-01) | 3 | NHL-09: SOG card-layer hillclimb stack (consensus-confirmation floor, per-slate cap 10, consensus floor dose 5 | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-134-rfq-blend-edit | 0 | - | 45 | OPS-134: market-implied SGP correlation blend for the RFQ pricer (prepared, default-off) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| beezy-ops/ops-135-signup-captcha | 1 | OPS-135: allow Cloudflare Turnstile in CSP so Clerk sign-up captcha can load | 1 | OPS-135: allow Cloudflare Turnstile in CSP so Clerk sign-up captcha can load | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-136-landing-tiles | 1 | OPS-136: landing page cleanup, feature tiles replace the gate-chart grid | 1 | OPS-136: landing page cleanup, feature tiles replace the gate-chart grid | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-137-post-signup | 2 | OPS-137: contest app copy pass | 2 | OPS-137: contest app copy pass | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-139-clerk-core3-fix | 1 | OPS-139: replace Clerk SignedIn/SignedOut with useUser pattern (Core 3) | 1 | OPS-139: replace Clerk SignedIn/SignedOut with useUser pattern (Core 3) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-140-witness-board-persist | 1 | OPS-140: witness board survives restarts; fleet deep proof sees frozen boards | 3 | OPS-140: witness board survives restarts; fleet deep proof sees frozen boards | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-143-onboarding-redesign | 1 | OPS-143: onboarding/auth redesign: hosted Account Portal, canonical handoff router, nonce-bound bridge | 8 | OPS-143: remove files deleted in the onboarding/auth redesign | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-144-crossing-performance | 2 | OPS-144: crossing performance: mint at entry, self-contained handoff shell, ClerkJS warm-up | 3 | OPS-144: remove the React handoff shell (replaced by the self-contained shell served from /auth/handoff) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-148-protect-csp | 3 | OPS-148: allow Clerk Protect CDN in both apps' CSP; handoff shell holds one deadline to mint/redirect and reco | 3 | OPS-148: allow Clerk Protect CDN in both apps' CSP; handoff shell holds one deadline to mint/redirect and reco | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-151-clerk-oidc-crossing | 1 | OPS-151: contest crossing becomes OIDC authorization code flow (Clerk as IdP); ClerkJS shell deleted from the  | 1 | OPS-151: contest crossing becomes OIDC authorization code flow (Clerk as IdP); ClerkJS shell deleted from the  | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-155-contest-mobile-ui | 1 | OPS-155: contest mobile sportsbook UI, Bowl Mania nav & bet slip polish | 4 | OPS-155: contest mobile sportsbook UI, Bowl Mania nav & bet slip polish | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-158-parlay-expansion | 1 | OPS-158: contest parlay expansion -- same-game groups, 10-leg cap, (margin,total) latent pricing, rename limit | 1 | OPS-158: contest parlay expansion -- same-game groups, 10-leg cap, (margin,total) latent pricing, rename limit | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-159-sportsbook-polish | 2 | OPS-159: contest sportsbook polish -- ET date strip fade, checkmark fix, floating pill, alt-line shopper, 0 de | 2 | OPS-159: contest sportsbook polish -- ET date strip fade, checkmark fix, floating pill, alt-line shopper, defa | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-161-sgpx | 3 | OPS-161: SGPx as a first-class bet kind -- shape-derived kind in app and backend, stored and rendered end to e | 5 | OPS-161: SGPx as a first-class bet kind -- shape-derived kind in app and backend, stored and rendered end to e | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-162-alt-ladders-keypad | 4 | OPS-162: alt-line ladders, in-app stake keypad, 1-row board controls, My Bets ticket cards | 17 | OPS-165: remove the board.tsx copy pushed under a wrong path | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-164-boost-eligibility | 4 | OPS-164: profit boosts restricted to straights and parlays -- BOOST_KIND refusal for teasers and round robins  | 21 | OPS-165: merge main (OPS-162 + OPS-163) into the OPS-164 branch; slip-panel, contest-client, slip.test.ts and  | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-183-attd-v2 | 0 | - | 300 | MOD-45 WR/TE ITEM 1: RB revert to market baseline in the frozen served blend (frozen_blend.py; outlier card +  | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| beezy-ops/ops-184-nba-points-thick | 0 | - | 300 | MOD-46 demotion: NBA Points blend c = 0.00 in ev.daily_projections BLEND_C_BY_SPORT_STAT (MOD-04 Cluster (d) p | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| beezy-ops/ops-185-nba-reb-ast | 2 | OPS-185 heavy phase: RA grading panel, shared-draw NB fit, beta calibration, holdout grade pipeline (fit pendi | 300 | MOD-47: vendor shared minutes component (Workstream A2, Dec 11, 2026) | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| beezy-ops/ops-187-nba-threes | 0 | - | 300 | MOD-43: vendor shared minutes component (Workstream A2, Dec 11, 2026) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| beezy-ops/ops-191-novig-depth-prints | 0 | - | 2 | OPS-192: renumber OPS-191 -> OPS-192 in comments (OPS-191 was claimed by the sibling data-gap sub-lane) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| beezy-ops/ops-221-cashout-payout-legs | 3 | OPS-221: cashout two leg sets - settled winners stay in the payout | 15 | OPS-221: cashout two leg sets - settled winners stay in the payout | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| beezy-ops/ops-223-mak02-nearfair-participation | 12 | OPS-223 gate-audit fix 7/7: freshness check gains a future bound (frozen candidate, Luc-authorized amendment) | 2 | OPS-223 MAK-02: frozen manifest for mak02_nearfair_participation_v1 | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| beezy-ops/ops-69-pmus-native-capture | 4 | [OPS-69] PMUS prop capture: concurrent fetch workers (thread-local sessions + Date headers) | 2 | OPS-69: PMUS native prop book capture (keyless one-pass L1/L2 banking with OPS-217 fields) | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| beezy-ops/ops-69-pmus-stage1-fixes | 2 | [OPS-69] Stage 1 PMUS fixes per Dec 17 Neon ruling: slug route, per-market tick, combo taker fee, prop mapping | 1 | [OPS-69] PMUS Stage 1 fixes per Dec 17 Neon ruling (with baseline import of the OPS-69 client and OPS-27 venue | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/aeo-02-compare | 2 | [AEO-02] Item 3: compare page real table + BettingPros section | 2 | [AEO-02] Item 3: compare page real table + BettingPros section | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aeo-02-home | 2 | [AEO-02] Item 2: homepage story block (Variant A) + pre-launch banner reconciliation | 2 | [AEO-02] Item 2: homepage story block (Variant A) + pre-launch banner reconciliation | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aeo-02-picks | 3 | [AEO-02] Item 5 fix: render lines freshness from feed age_minutes | 2 | [AEO-02] Item 5: /picks/games SSR header block + sitemap entry; render lines freshness from feed age_minutes | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aeo-02-redirect | 1 | [AEO-02] Item 4: /tools permanent redirect to /ev | 1 | [AEO-02] Item 4: /tools permanent redirect to /ev | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aeo-02-results | 2 | [AEO-02] Item 1 fix: render ledger summary block in the server component so it ships in prerendered HTML | 1 | [AEO-02] Item 1: /results headline ledger summary, All Time default, empty-filter fallback; render summary blo | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/alt-ladder-sink | 1 | Alt-ladder sink: extract the discarded one-sided/ladder quote stream from banked EVSweep raw payloads | 1 | Alt-ladder sink: extract the discarded one-sided/ladder quote stream from banked EVSweep raw payloads | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/arm-t-graded-run | 3 | Arm T graded run: fix dev combiner merge column collision (step 9) | 3 | Arm T graded run: fix dev combiner merge column collision (step 9) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-01-closing-panel | 1 | AUT-01 step c: daily NHL/NBA props closing panel from OddsAccum raw snapshots | 1 | AUT-01 step c: daily NHL/NBA props closing panel from OddsAccum raw snapshots | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-01-evaluator-amendment | 1 | AUT-01: amended Phase 0 evaluator per RUL-20261116-autopilot-clv-drift | 1 | AUT-01: amended Phase 0 evaluator per RUL-20261116-autopilot-clv-drift | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-01-phase0-shadow | 0 | - | 1 | AUT-01 Phase 0 shadow: AUTOPILOT_ELIGIBLE stream, shadow execution ledger, dual-bar CLV evaluation (shadow onl | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/aut-01-shadow-runner | 1 | AUT-01: live shadow runner (ev.autopilot.shadow_job) + provisioning script; arming is the job env only | 1 | AUT-01: live shadow runner (ev.autopilot.shadow_job) + provisioning script; arming is the job env only | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-09-own-account-bettor | 1 | AUT-09 own-account bettor v1: full execution path in dry-run, live switch OFF | 1 | AUT-09 own-account bettor v1: full execution path in dry-run, live switch OFF | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-10-ownbettor-paper-runner | 2 | AUT-10 ownbettor paper operation: scheduled paper runner + tests + deploy script | 2 | AUT-10 ownbettor paper operation: scheduled paper runner + tests + deploy script | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/aut-11-kalshi-prop-mapping | 4 | AUT-11: token-based team agreement for Kalshi's truncated city names | 3 | AUT-11 kalshi-prop-mapping: verified Kalshi player-prop table for AUT-09/AUT-10 | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/bestbook-snapshot-cutover | 1 | OPS-21: BestBook provider path for repo odds snapshots (MLB default stays parlay: no MLB league in catalog; NB | 1 | OPS-21: BestBook provider path for repo odds snapshots (MLB default stays parlay: no MLB league in catalog; NB | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/bnk-11-action-network-backfill | 4 | BNK-11: tail-league GCP jobs (ncaaf/mlb/wnba props+gamelines; soccer/ncaaw gamelines) | 3 | BNK-11: Action Network harvester — client, banker, league probe, deploy scripts, tests | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/bnk-11-an-daily-banking | 6 | BNK-11 daily: grant scheduler-invoker roles/run.invoker per job | 4 | BNK-11 daily: forward Action Network banking — banker lookback window, daily jobs/schedulers setup, window tes | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/clean-copy-cuts | 4 | Remove the Form definition from the board legend | 5 | Remove the Form definition from the board legend | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/dec-09-first-scorer-grader | 1 | DEC-09: first-scorer grader for the DEC-08 banking | 1 | DEC-09: first-scorer grader for the DEC-08 banking (Power-devig book arm, game-clustered bars, D9 key-collisio | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/dec00-join-audit-cleanup | 1 | [DEC-00] Join-audit cleanup: normals v2, designation assertion, errata | 1 | [DEC-00] Join-audit cleanup: normals v2, designation assertion, errata | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/dec03-two-stage | 3 | DEC-03 two-stage live re-eval: run outputs (design KILLED per RUL-20261113 kill rules) | 1 | DEC-03 two-stage claim auditor (RUL-20261113) + eval harness fix + live re-eval record | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-availability | 4 | Build #2: PlayerAvailabilityClassifier with N2 + N6 packs (Decisions-API) | 2 | DEC-02: N6 conditional class-prong exemption (RUL-20261113-dec-gate-design Q3) + live re-eval with constructed | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/decisions-claim-auditor | 4 | N3: research-claim evidence auditor, standalone CLI (Decisions-API) | 2 | DEC-03: evidence-chain packaging + factual-entailment alignment (RUL-20261113-dec-gate-design Q1 step 1) + liv | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/decisions-client | 3 | Decisions evals: shared offline fixture-evaluation harness | 2 | Decisions evals: shared offline fixture-evaluation harness | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-compliance-gate | 4 | Build #3: PublicationComplianceGate (Decisions-API) | 1 | Build #3: PublicationComplianceGate (Decisions-API) + decisions stack (prep, generic client, eval harness) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-correction-sentinel | 4 | N5: post-settlement correction sentinel, shadow-only (Decisions-API) | 2 | DEC-06: lock canonical correction template (RUL-20261113-dec-gate-design Q2) + live re-eval | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-fixtures-prep | 1 | Decisions-API prep: fixtures, question schemas, pre-filters, input capture (N1/N2/N3/N5/N6) | 1 | Decisions-API prep: fixtures, question schemas, pre-filters, input capture (N1/N2/N3/N5/N6) | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/decisions-ladder-adjudicator | 4 | N1: ladder identity adjudicator, shadow/quarantine-only (Decisions-API) | 2 | DEC-05: Snapshot-History Block + short-circuit (RUL-20261113-dec-gate-design Q4) + live gate re-run | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-settlement-auditor | 4 | Build #1: SettlementRulesAuditor (Decisions-API) | 1 | Build #1: SettlementRulesAuditor (Decisions-API) + decisions stack (prep, generic client, eval harness) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/decisions-weather | 4 | Build #4: weather guidance-shift classifier + gate + backtest harness (Decisions-API) | 1 | Build #4: weather guidance-shift classifier + gate + backtest harness (Decisions-API) + decisions stack (prep, | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/first-basket-pbp-mirror | 0 | - | 1 | feat(nba): mirror ESPN play-by-play by default (pbp extra -> core) for first-basket outcomes | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/first-scorer-outcomes | 0 | - | 1 | feat(data): first-scorer outcomes job -- NBA first basket (both variants) + NFL first TD from play-by-play | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/first-scorer-price-banking | 0 | - | 1 | feat(odds): first-scorer micro-market accumulator (first basket + first TD), raw-first, disabled by default | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/ia-03-design-pass | 7 | [IA-03] Alt Ladders: render tests follow the card label casing | 9 | [IA-03] /edge Inspector: sentence-case panel titles, stat pills and matrix headers, no em dashes in analysis c | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ia-04-logo-mapping | 1 | [IA-04] Card logos: league+abbrev mapping | 1 | [IA-04] Card logos: league+abbrev mapping | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ia-07-daily-card-screenshot | 1 | IA-07 Daily Card screenshot pass: strip card copy, compact play rows, five plays in one frame | 1 | IA-07 Daily Card screenshot pass: strip card copy, compact play rows, five plays in one frame | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ia-08-nba-prop-card-view | 0 | - | 2 | Merge pull request #336 from lmaynor/feat/ia-09-card-unification-step1 | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/ia-09-card-unification-step1 | 1 | IA-09 card unification step 1: shared shell, outlier shadow badge + telemetry, prop status pill + dispersion g | 1 | IA-09 card unification step 1: shared shell, outlier shadow badge + telemetry, prop status pill + dispersion g | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ia-s6-discovery | 6 | IA S6: player-entity search (T-4) with /edge inspector deep links, league stat pills (T-2) | 7 | IA S6: player-entity search (T-4) with /edge inspector deep links, league stat pills (T-2) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/kalshi-liquidity-probe | 0 | - | 327 | Kalshi liquidity probe (RUL-20261122 Step 1): read-only pre-game orderbook sampler + classifier + job + deploy | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/kalshi-resting-engine | 1 | feat(kalshi): resting engine — tiered post-only combo maker (demo-only) | 1 | feat(kalshi): resting engine — tiered post-only combo maker (demo-only) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/kalshi-resting-simulator | 1 | feat(kalshi): tape-delayed resting simulator (Argon Prong 2 instrument) | 1 | feat(kalshi): tape-delayed resting simulator (Argon Prong 2 instrument) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/kalshi-wide-spread-shadow | 1 | MAK-01: Kalshi wide-spread NBA prop shadow harness (RUL-20261125 Half 2) | 37 | MAK-01: Kalshi wide-spread NBA prop shadow harness (RUL-20261125 Half 2) | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/lad-02-frontend-replacement | 1 | Ladders v1 frontend: Alt Ladders mode redesign, LadderCard, hybrid seam | 1 | Ladders v1 frontend: Alt Ladders mode redesign, LadderCard, hybrid seam (replacement for #270, composed over I | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ladders-v1-frontend | 2 | Ladders v1 frontend: Alt Ladders mode redesign, LadderCard, hybrid seam (B3+B4+B2 gate) | 2 | Ladders v1 frontend: Alt Ladders mode redesign, LadderCard, hybrid seam | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/mak-01-settlement-capture | 1 | MAK-01 settlement/fee-capture module (RUL-20261124 s.(e)): per-fill ledger, venue fee models, NHL SOG resolver | 19 | MAK-01 settlement/fee-capture module (RUL-20261124 s.(e)): per-fill ledger, venue fee models, NHL SOG resolver | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/mak-02-rfq-fill-test | 1 | fix(rfq-recorder): copy scripts/rfq_tape_finalize.py into the recorder image | 43 | MAK-02 fill test: --espn-base-url placement knob (site.api Akamai-blocked from some egress) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/mak-03-novig-live-maker | 0 | - | 1 | MAK-03: Novig live maker package (built dark, production enablement OFF) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/min-07-injury-pdf-provenance | 2 | MIN-07: parse the current-era NOT YET SUBMITTED placement (reason column) | 11 | MIN-07: injury-PDF ingestion — provenance, quarter-hour grid, era flag fix | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/min-08-t60-capture | 3 | MIN-08: official T-60 injury-report capture — bank each version as published | 18 | MIN-08 stack: carry the MIN-07 fixture-expectation update | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/minutes-arm-s-harness | 0 | - | 1 | feat(nba): Arm S minutes-restriction backtest harness (cases, Ridge walk-forward, pre-registered bars, guarded | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/minutes-arm-t-harness | 0 | - | 1 | feat(nba): Arm T text/decisions backtest harness for minutes-restriction program (code+tests, disabled by defa | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/modeling-fundamental-rebounds | 2 | MOD-04: fix extend_nba_crosswalk rematching for boxscore-late events | 300 | MOD-04: fundamental NBA rebounds model + STACK+E shadow + crosswalk rematch fix | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/nba-designation-banking | 0 | - | 1 | Bank NBA designations: guarded runner, source adapters, poppler in image | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/nbcsports-prose-archive | 2 | fix(nba): generalize NBC player ids (numeric + Brightspot UUID) and add sitemap index extraction | 2 | fix(nba): generalize NBC player ids (numeric + Brightspot UUID) and add sitemap index extraction | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/nhl-saves-hardening-d1 | 0 | - | 1 | feat(nhl): D1 saves hardening — 28d log-odds centering, rolling residual calibration, dual-starter/regime/pric | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/nov03-maker-launch | 2 | [NOV-03] Fix maker job provisioning: create via Run Admin API from the NBA job spec (gcloud rejects secret vol | 2 | [NOV-03] Fix maker job provisioning: create via Run Admin API from the NBA job spec (gcloud rejects secret vol | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/novig-nhl-taker-wiring | 1 | Wire NHL (SOG + saves) into the Novig taker executor | 1 | Wire NHL (SOG + saves) into the Novig taker executor | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/ops-10-crawler-policy | 0 | - | 1 | OPS-10: crawler policy — robots.txt per RUL-20261115-crawler-policy + bare /ev/projections edge cache | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/ops-12-mission-hurdle-ledger | 1 | OPS-12 mission-hurdle profit ledger: three-stream monthly scoreboard | 1 | OPS-12 mission-hurdle profit ledger: three-stream monthly scoreboard | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/picks-surfaces-alignment | 1 | Picks surfaces alignment: Daily Card keeps started plays, truthful tier labels, Results Daily Picks filter | 1 | Picks surfaces alignment: Daily Card keeps started plays, truthful tier labels, Results Daily Picks filter | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/prd-04-slice1-blend-tiers | 0 | - | 1 | PRD-04 slice 1: blend unification, MAX_BLEND_EV cap, tiered officials gate (shadow) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/prd-04-slice2-sharp-consensus | 0 | - | 7 | PRD-04 slice 2: sharp-weighted consensus stamps, fail-closed sharp check, Kalshi fallback (shadow) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/prd-04-slice3-nhl-trained | 0 | - | 1 | PRD-04 slices 2-3 (stacked snapshot): sharp consensus + NHL trained skater path (shadow) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/prd-04-slice4-openers | 0 | - | 1 | PRD-04 slices 2-4 (stacked snapshot): opener cohort machinery (shadow) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/prophetx-live-quotes | 2 | MAK-04: rebuild ProphetX fee model on published maker/taker formulas (0.01/0.025 x C x P x (1-P)) | 138 | MAK-04 ProphetX live two-sided quoting package (built dark, enablement OFF) + fee model rebuild on published m | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/recorder-intake-fix | 9 | One-off Cloud Build config for the recorder fix v3 image | 5 | MAK-02f recorder intake fix: decoupled sharded intake, counted $10 preview drop, intake counters in tape | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/remove-tools-tab | 1 | Remove the Tools tab: delete /tools routes, calculators, bet-tracker and slate/CLV pages | 17 | Remove Tools tab: delete beezy-vip/components/ui/tool-header.tsx | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/res-08-p4-consensus-outlier-replay | 1 | RES-08: consensus-outlier replay (P4 stage 1) — AN closing-panel offline test | 5 | RES-08: consensus-outlier replay (P4 stage 1) — AN closing-panel offline test | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-09-discovery-screen | 1 | RES-09: discovery screen engine + first-scan tests | 3 | RES-09: discovery screen engine + first-scan tests | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-10-distribution-pop-screen | 2 | RES-10 distribution pop screen: frozen production distributions vs every AN book price | 212 | RES-10 distribution pop screen: frozen production distributions vs every AN book price | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-11-intraday-pop-replay | 1 | RES-11 Stage 1: intraday distribution-pop replay (RUL-20261116) | 11 | RES-11 Stage 1: intraday distribution-pop replay (RUL-20261116) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-11-stage2-shadow | 1 | RES-11 Stage 2: forward shadow logger (variant 2, G6 veto) on Cloud Run + scheduler | 1 | RES-11 Stage 2: forward shadow logger (variant 2, G6 veto) on Cloud Run + scheduler | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-12-profitable-market-engine | 3 | RES-12c: Novig waterfall, news sniper, futures sleeve, discovery screen (Batch 3) | 3 | RES-12c: Novig waterfall, news sniper, futures sleeve, discovery screen (Batch 3) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/res-12-rfq-ingest-filter | 1 | fix(rfq-recorder): copy scripts/rfq_tape_finalize.py into the recorder image | 39 | MAK-02 RFQ ingest filter: Window-1 shadow classifier, ratified fire re-grade, shadow pricing, leg-quote + sett | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/rfq-nfl-pricing-unlocks | 1 | feat(rfq): RUL-20261123 item 15 -- NFL pricing unlocks for the taker fair book | 11 | RES-12: RUL-20261123 item 15 -- NFL pricing unlocks for the taker fair book (local 5fb8554) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/rfq-prelock-wiring | 3 | docs(rfq): record Luc's Nov 24, 2026 ratification of settled-fires n_f (RUL-20261123 item 4) | 11 | RES-12: RUL-20261123 pre-lock wiring -- wired shadow, sign guard, isolation, timing, stress inputs, ET days, f | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/rfq-recorder-tape-v2 | 1 | fix(rfq-recorder): copy scripts/rfq_tape_finalize.py into the recorder image | 1 | fix(rfq-recorder): copy scripts/rfq_tape_finalize.py into the recorder image | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| feat/rotowire-prose-puller | 0 | - | 2 | Use a generic browser User-Agent for the RotoWire puller; drop identifying headers and references | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| feat/sgp-real-linemates | 1 | NHL SGP: real even-strength lines for the linemate stack | 2 | Reconcile PR-B with merged PR-A (#248): keep nhl_goal_ast_vs_pts removal, linemate stack restricted to real li | Keep both lines for now; reconcile when the work lands. Do not force-push. |
| feat/ui-aria-pilot-hyd4 | 1 | React Aria pilot: MatchupSelect listbox + four tab strips (audit areas 1-2) | 1 | React Aria pilot: MatchupSelect listbox + four tab strips (audit areas 1-2) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/dec08-feeds-dockerfile | 0 | - | 1 | [DEC-08] Copy first-scorer runners into the feeds image | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| fix/ia-06-mobile-filters-dates | 1 | IA-06 mobile filter scroll, slimmer date chips, filter sheet chips, top-plays fixes | 1 | IA-06 mobile filter scroll, slimmer date chips, filter sheet chips, top-plays fixes | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/kalshi-resting-prereqs | 1 | fix(kalshi): resting-order prerequisites - market_ticker cancel, GTC/post-only venue path, queue reads, amend | 1 | fix(kalshi): resting-order prerequisites - market_ticker cancel, GTC/post-only venue path, queue reads, amend | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/nhl-saves-hardening-reconcile | 1 | feat(nhl): D1 saves hardening, reconciled onto current main (replaces #223) | 1 | feat(nhl): D1 saves hardening, reconciled onto current main (replaces #223) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-01-bestbook-token-monitor | 1 | [OPS-01] BestBook token persistence (browser-gated issuance), monitor_ops feed check, publish history | 1 | [OPS-01] BestBook token persistence (browser-gated issuance), monitor_ops feed check, publish history | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-01-bestbook-write-order | 1 | OPS-01: write BestBook history archive before the latest pointer | 1 | OPS-01: write BestBook history archive before the latest pointer | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-05-vercel-origin-transfer | 1 | OPS-05 live-board proxies revalidate by ETag instead of re-sending full boards on every poll | 1 | OPS-05 live-board proxies revalidate by ETag instead of re-sending full boards on every poll | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-08-vercel-invocations | 0 | - | 1 | OPS-08: cut Vercel function invocations (longer board polls, in-flight dedupe, OG edge caching) | Drop or reset the local branch to the remote tip; the local line holds nothing the remote does not. |
| fix/ops-09-ci-env-failures | 1 | OPS-09: install poppler in CI; N3 source-doc lint treats workspace-absolute citations as external references | 1 | OPS-09: N3 source-doc lint treats workspace-absolute citations as external references | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-11-isr-revalidate | 1 | OPS-11: lengthen ISR revalidate intervals (60s to 300s data pages, 600s quasi-static) | 1 | OPS-11: lengthen ISR revalidate intervals (60s to 300s data pages, 600s quasi-static) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-13-alt-ladder-incremental | 1 | OPS-13 alt-ladder sink: skip re-extraction of unchanged days (fingerprint-gated, output-equivalent) | 1 | OPS-13 alt-ladder sink: skip re-extraction of unchanged days (fingerprint-gated, output-equivalent) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/ops-17-ev-games-cdn-cache | 2 | OPS-17: extend /ev/games CDN cache to canonical navigation variants | 2 | OPS-17: extend /ev/games CDN cache to canonical navigation variants | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/picks-surfaces-alignment-v2 | 2 | Picks surfaces alignment (replacement for #250, reconciled with #247) | 1 | Picks surfaces alignment (replacement for #250, reconciled with #247) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/prd-03-card-fetch-completeness | 1 | PRD-03 card fetch completeness: page loadLedgerBets through the full ledger day so logged officials stop falli | 2 | PRD-03 card fetch completeness: page loadLedgerBets through the full ledger day so logged officials stop falli | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/preexisting-test-failures | 1 | test: parquet engine canary for the game-log fixtures | 1 | test: parquet engine canary for the game-log fixtures | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/remove-tools-tab-v2 | 2 | Remove the Tools tab (replacement for #249, reconciled with #247) | 17 | Remove the Tools tab (replacement for #249): delete beezy-vip/components/ui/tool-header.tsx | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/rotowire-resolver-typeahead | 2 | fix(nba): seed RotoWire archive cursor, void-safe parser, team-calendar case builder | 2 | fix(nba): seed RotoWire archive cursor, void-safe parser, team-calendar case builder | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/sgp-linemates-reconcile | 1 | NHL SGP: real even-strength lines for the linemate stack (PR-B reconciled with PR-A) | 1 | NHL SGP: real even-strength lines for the linemate stack (PR-B reconciled with PR-A #248) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| fix/sgp-suppress-bad-nhl-shapes | 1 | SGP proxies: remove NHL 1G+1A shape, disable fake linemate stack (both engines) | 1 | SGP proxies: remove NHL 1G+1A shape, disable fake linemate stack (both engines) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| kr-b4-p1 | 14 | OPS-67 B4 round 2: trim res11_shadow_incr 1131 -> 1125 lines (kr-b4-p1) | 41 | OPS-67 B4: incremental scoring path for res11-shadow (kaggle-review pilot winner) | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| ops-15-scheduler-dispatcher | 1 | OPS-15 scheduler dispatcher: fire the <=2/day tail from one checked-in table | 1 | OPS-15 scheduler dispatcher: fire the <=2/day tail from one checked-in table | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| ops15/bp-live-parallel | 2 | OPS-15: parallelize BettingPros live crawls under a shared rate limiter | 222 | OPS-15: parallelize BettingPros live crawls under a shared rate limiter | Remote ref goes with the delete-safe group; archive the local-only commit(s) under a tag before the worktree is cleaned, or drop them if that work is finished. |
| preserve/mod33-drive-sim-v2-20261207 | 1 | PRESERVE (MOD-33): snapshot of the drive-sim v2 local workspace in mlb-betting-main | 2 | PRESERVE (MOD-33): snapshot of the drive-sim v2 local workspace in mlb-betting-main | Keep both lines for now; reconcile when the work lands. Do not force-push. |

The four diverged pairs that need real decisions:

- **ops15/bp-live-parallel** (2 local-only / 222 remote-only): the remote namesake ran far ahead in November while the local worktree sat still. The local line's 2 commits are the only question; archive them as a tag, then reset the local branch to the remote tip.
- **kr-b4-p1** (14 local-only / 41 remote-only): both sides did real work in the Kaggle-review line. This one needs a human merge decision, not a reset: compare the 14 local commits against the 41 remote ones and either merge the local line in or archive it as a tag.
- **fix/remove-tools-tab-v2** (2 local-only / 17 remote-only): the remote side is delete-safe (its content is on main), so the remote ref can go; the 2 local commits should be checked against main before the local branch is dropped.
- **feat/prophetx-live-quotes** (2 local-only / 138 remote-only): the remote branch's content is on main (delete-safe); the local checkout is simply old. Archive the 2 local commits as a tag if they are not on main, then drop the local branch.

Ten more diverged pairs have their remote namesakes inside the 211 deletion set, so they are the other lane's scope, listed here only so the local lines are not lost sight of: feat/ia-s1-amendments (1 local-only); feat/ia-s2-gate (2 local-only); feat/ia-s3-picks (3 local-only); feat/ia-s4-tier (4 local-only); feat/ia-s5-cleanup (5 local-only); feat/ladders-v1-backend (1 local-only); feat/min-06-alias-disambiguation (1 local-only); feat/sog-stats-api-backfill (0 local-only); fix/ops-16-ev-projections-cdn-cache (1 local-only); fix/stale-trained-props-gate-test (0 local-only). Once those remote refs are deleted, these become local-only branches; archive their local-only commits as tags before any local worktree cleanup.

## Headline: beezy-ops/ops-223-mak02-nearfair-participation

Disposition: **KEEP both lines. Push the local line under a fresh name. Never force-push.**

What the remote branch is: tip `837caf458`, last commit Dec 23, 2026. It holds exactly 2 commits that are not on `main`: the near-fair participation candidate (dark build) and the frozen manifest for `mak02_nearfair_participation_v1`. It is the head of open PR #508, which stays unmerged by design: the frozen package is a proposal on paper while the runners execute it. Those 2 commits were built through the connector on Dec 23 and exist only on this branch.

What the local line is: the worktree at `~/workspace/mlb-betting-mak02-participation`, and it is the code the live OPS-223 control and OPS-226 S2 runners execute from. Its history parallels the remote's Dec 23 content under different commit SHAs (the candidate, the frozen manifest, and the manifest re-freeze against remote code commit 9a954f1 all exist locally as 595522f, f111a8e, 2148314), then carries every subsequent build: the OPS-223 Astra fix package (c61ec8b), the S1 arm (bf7da20), the S2 target-cost arm (a30d364), the consolidated R1+R2 fix rounds and launch (506d538), the venue-evidence build (880c219), and the first-take fixes (ef31c84). Everything up to ef31c84 is already on GitHub, but only as ancestry of the pushed `beezy-ops/ops-226-tape-keying-join` branch, not of this branch's remote namesake. The 12 newest local commits exist nowhere on GitHub: Amendment 1 (the venue-derived bound basis, Luc's Dec 26 decision), the tape keying join landing, the three gate-integrity fixes, and the seven gate-audit fixes (the seventh landed while this audit ran; the local tip was still moving tonight).

Why not force-push: it would overwrite PR #508's head and destroy the Dec 23 frozen-manifest provenance that the campaign's Jan 20 read cites, in exchange for making one branch name prettier. Why not merge: the two lines carry the same Dec 23 content under different SHAs, so a merge would double-apply the candidate and corrupt the frozen record. Why the local line must be pushed under a fresh name soon: it is the only copy of the code that is quoting live money decisions tonight, including 12 commits that exist on no remote at all. A disk failure on this VM before that push is the single largest code-loss risk in the repo.

Recommended reconciliation, in order: (1) push the local line as `beezy-ops/ops-223-mak02-nearfair-participation-live` through the Git Data API route (only the 12 new commits need uploading; the rest are already server-side), and keep pushing it as the campaign's fixes land; (2) leave the remote branch and PR #508 untouched as the frozen Dec 23 record through the Jan 17 quote stop and the Jan 20 read; (3) after the Jan 20 read, with Luc's call, close PR #508, retire the remote branch (its 2 commits preserved by the PR record and a tip tag), and rename or promote the live line to the canonical name.

## Appendix: local-only branch

One local branch has no remote namesake and so was outside the remote audit: **beezy-ops/ops-227-slip-parlay-default**, created tonight for the contest bet-slip parlay-default fix. It is active work from this evening; push it when Luc approves that deploy. Local `main` is covered in the diverged section.


## Deletion run: the 220 DELETE-SAFE group (Dec 26, 2026, 21:25 CT approval)

Luc approved deleting this group as one bulk action ("Delete the 220 delete-safe branches too," Dec 26, 2026, 21:25 CT). Each branch was re-verified live before any deletion, under the same discipline as the 211 run: tip unchanged since this audit, content still on `main` by the same test this audit used (ancestry compare, or tip tree present among `main`'s commit trees), not the default branch, not the head of an open PR (35 open PRs read fresh), not checked out in any local worktree or clone directory, and not referenced as open work by a registry row. Registry mentions on 30 of the deleted branches were read line by line: every one is a dated historical record of delivered work (the few "PR OPEN" notes are Dec 9-10 snapshots; none of those branches is a live open-PR head, and each passed its content re-test), so they did not count as open-work references.

- **Deleted: 78 branches**, each confirmed gone on a fresh remote listing afterward; zero deletions failed.
- **Skipped: 142 branches, all for the same reason**: each is still checked out in a local worktree or clone directory on this machine. Every other check passed for all 142 (tips unchanged, content on `main`, no open PR, registry mentions historical only), so they can go as soon as their local checkouts are retired, the same follow-up the 211 run left behind.
- **Reconciliation**: remote stood at 365 when this run started (the 211 run's final count; nothing new was created in between or during this run), 365 - 78 = **287 branches** at the finish, verified by a fresh full listing. The 77 KEEP branches and 35 DECISION items were not touched.

Deleted (78): beezy-ops/contest-bets-header-fix, beezy-ops/contest-cashout-live-grading, beezy-ops/contest-cashout-live-grading-v2, beezy-ops/contest-fau-fix, beezy-ops/contest-live-card-layout-fixes, beezy-ops/contest-pool-settled-layout, beezy-ops/dec2-build-program, beezy-ops/mak-04-order-history-fix, beezy-ops/mod58-replacement, beezy-ops/ops-100-witness-panel-fix, beezy-ops/ops-110-contest-odds-passes, beezy-ops/ops-110-contest-tab, beezy-ops/ops-110-seed-matcher, beezy-ops/ops-112-contest-signin-fix, beezy-ops/ops-113-contest-door, beezy-ops/ops-113-contest-standalone-app, beezy-ops/ops-114-signin-bridge, beezy-ops/ops-116-balance-chip, beezy-ops/ops-117-profit-boosts, beezy-ops/ops-121-live-betting-delivery, beezy-ops/ops-122-sgp-cashout, beezy-ops/ops-133-chrome-sweep, beezy-ops/ops-133-open-signup-r2, beezy-ops/ops-134-shadow-activation, beezy-ops/ops-139-clerk-core3-fix, beezy-ops/ops-141-contest-return, beezy-ops/ops-146-wind-alias-fix, beezy-ops/ops-159-sportsbook-polish, beezy-ops/ops-162-alt-ladders-keypad, beezy-ops/ops-164-boost-eligibility, beezy-ops/ops-164-boost-eligibility-on-main, beezy-ops/ops-170-contest-mobile-round, beezy-ops/ops-172-contest-assets, beezy-ops/ops-174-chat-tab, beezy-ops/ops-204-embedded-signin, beezy-ops/ops-206-code-exchange-telemetry, beezy-ops/ops-206-crossing-recovery, beezy-ops/ops-206-stranded-crossing-retry, beezy-ops/ops-41-nba-pbp-cloud-job, beezy-ops/ops60-contest-bestbook-wiring, claude/indexnow-new-key, claude/nhl-props-engine-upgrade-11b452, claude/odds-arbitrage-altline-aab6b5, claude/partycasino-american-book-038e44, claude/recent-commits-audit-4a4e44, claude/review-prs-146-158-c8724c, feat/alt-ladder-sink, feat/bettingpros-hr-api, feat/bnk-11-action-network-backfill, feat/kalshi-rfq-game-interp, feat/kalshi-rfq-game-legs, feat/kalshi-rfq-gcp-recorder, feat/kalshi-rfq-props-spreads, feat/mod-04-cluster-d, feat/multisport-bp-features, feat/nhl-trained-model-serving, feat/odds-logo-size, feat/odds-screen, feat/reply-ammo-angles, feat/rfq-taker-window2-wiring-rebased, fix/alerts-threads-recap-stats, fix/gcloudignore-engine-accuracy, fix/lad-04-odds-banking-nba-markets, fix/middles-ladder-rungs, fix/mod04e-pandas223-missing-status, fix/odds-screen-thin-rows, fix/offshore-everywhere, fix/oidc-callback-roles, fix/ops-09-poppler-ci, fix/ops-66-vercel-terminal-cache, kalshi, kr-b4-p1, nfl/activate-hierarchical-engine, nfl/hier-real-lines-and-serving-config, ops/beezy-baseline, ops/dockerfile-layer-caching, ops15-an-daily-actions, perf/api-index-audit

Skipped, local checkout only (142): beezy-ops/contest-api-fixture-timefix, beezy-ops/contest-cadence-astra-policy, beezy-ops/contest-live-altlines, beezy-ops/contest-live-cadence-fix, beezy-ops/contest-pool-hidden-copy, beezy-ops/contest-pool-settled, beezy-ops/contest-sgp-alt-legs, beezy-ops/contest-slip-alt-accumulate, beezy-ops/mak-04-freshness-policy, beezy-ops/nhl-sog-card-hillclimb, beezy-ops/ops-110-arbitrage-guards, beezy-ops/ops-115-board-search, beezy-ops/ops-119-main-site-cutover, beezy-ops/ops-120-gated-signup, beezy-ops/ops-121-live-betting, beezy-ops/ops-122-sgp-cashout-mirror, beezy-ops/ops-123-membership-repair, beezy-ops/ops-125-onboarding-stepper, beezy-ops/ops-126-login-clerk-csp, beezy-ops/ops-131-bridge-signup-link, beezy-ops/ops-134-rfq-blend-edit, beezy-ops/ops-135-signup-captcha, beezy-ops/ops-136-landing-tiles, beezy-ops/ops-137-post-signup, beezy-ops/ops-140-witness-board-persist, beezy-ops/ops-143-onboarding-redesign, beezy-ops/ops-144-crossing-performance, beezy-ops/ops-148-protect-csp, beezy-ops/ops-151-clerk-oidc-crossing, beezy-ops/ops-155-contest-mobile-ui, beezy-ops/ops-158-parlay-expansion, beezy-ops/ops-161-sgpx, beezy-ops/ops-178-chat-polling, beezy-ops/ops-205-market-close-rule, beezy-ops/ops-215-contest-snapshots, beezy-ops/ops-216-adaptive-cadence-switch, beezy-ops/ops-221-cashout-payout-legs, beezy-ops/ops-222-keypad-fresh-entry, feat/aeo-02-compare, feat/aeo-02-home, feat/aeo-02-picks, feat/aeo-02-redirect, feat/aeo-02-results, feat/aeo-llms-pricing-title, feat/arm-t-graded-run, feat/aut-01-closing-panel, feat/aut-01-dec1-scoring, feat/aut-01-evaluator-amendment, feat/aut-01-phase0-shadow, feat/aut-01-shadow-runner, feat/aut-09-own-account-bettor, feat/aut-10-ownbettor-paper-runner, feat/aut-11-kalshi-prop-mapping, feat/aut-11-max-coverage, feat/aut-12-kalshi-demo-paper-taker, feat/bnk-11-an-daily-banking, feat/bnk-14-kalshi-futures-banking, feat/bnk12-canonical-odds-layer, feat/clean-copy-cuts, feat/dec-09-first-scorer-grader, feat/dec03-two-stage, feat/decisions-client, feat/decisions-compliance-gate, feat/decisions-correction-sentinel, feat/decisions-ladder-adjudicator, feat/decisions-settlement-auditor, feat/decisions-weather, feat/first-basket-pbp-mirror, feat/first-scorer-outcomes, feat/first-scorer-price-banking, feat/futures-sleeve-board-feed, feat/ia-03-design-pass, feat/ia-04-logo-mapping, feat/ia-07-daily-card-screenshot, feat/ia-08-nba-prop-card-view, feat/ia-09-card-unification-step1, feat/ia-10-ladder-presentation, feat/ia-s6-discovery, feat/kalshi-liquidity-probe, feat/kalshi-resting-engine, feat/kalshi-resting-simulator, feat/lad-02-frontend-replacement, feat/mak-01-settlement-capture, feat/mak-02-rfq-fill-test, feat/min-07-injury-pdf-provenance, feat/min-08-t60-capture, feat/minutes-arm-s-harness, feat/mod-03-all-rows-store, feat/mod-03-combo-joint, feat/mod-03-feature-points, feat/mod-03-measurement, feat/mod-04-cluster-a, feat/mod-04-cluster-b, feat/mod-04-cluster-c, feat/mod-04-cluster-e, feat/nba-designation-banking, feat/nbcsports-prose-archive, feat/nov03-maker-launch, feat/novig-nhl-taker-wiring, feat/ops-10-crawler-policy, feat/ops-12-mission-hurdle-ledger, feat/prd-04-slice1-blend-tiers, feat/prd-04-slice2-sharp-consensus, feat/prophetx-live-quotes, feat/res-08-p4-consensus-outlier-replay, feat/res-09-discovery-screen, feat/res-10-distribution-pop-screen, feat/res-11-intraday-pop-replay, feat/res-11-stage2-shadow, feat/res-12-profitable-market-engine, feat/res-12-rfq-ingest-filter, feat/res17-settlement-alias, feat/rfq-nfl-pricing-unlocks, feat/rfq-prelock-wiring, feat/rfq-recorder-tape-v2, feat/rfq-taker-replay-harness, feat/rfq-taker-window2, feat/rotowire-prose-puller, feat/ui-aria-pilot-hyd4, fix/dec08-feeds-dockerfile, fix/ia-06-mobile-filters-dates, fix/kalshi-resting-prereqs, fix/mod04d-ci-ll-assertion, fix/nhl-saves-hardening-reconcile, fix/ops-01-bestbook-token-monitor, fix/ops-01-bestbook-write-order, fix/ops-05-vercel-origin-transfer, fix/ops-08-vercel-invocations, fix/ops-09-ci-env-failures, fix/ops-11-isr-revalidate, fix/ops-13-alt-ladder-incremental, fix/ops-17-ev-games-cdn-cache, fix/picks-surfaces-alignment-v2, fix/prd-03-card-fetch-completeness, fix/prd04-trained-skater-weights-revert, fix/preexisting-test-failures, fix/remove-tools-tab-v2, fix/rotowire-resolver-typeahead, fix/sgp-linemates-reconcile, fix/sgp-suppress-bad-nhl-shapes, ops-15-scheduler-dispatcher, ops15/bp-live-parallel
