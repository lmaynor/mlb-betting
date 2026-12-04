# AEO-02 citable-pages — build prep + blocker record, Nov 23, 2026

## BLOCKER (needs Luc's explicit go)

The coordinator's `git fetch origin main` (new head 33d3750, the PR #358 merge) tripped an execution-risk check on the fetched repo content. Under that notice the coordinator may not run, check out, build, test, or push that content, and may not run git/package commands inside it. All five code builds, local-build SSR acceptance checks, and connector pushes are therefore paused until Luc explicitly approves processing the fetched repo content. Read-only work (registry, web verification, memos) proceeded.

## Registry (done)

- AEO-02 `aeo-citable-pages` — the five-fix package (RUL-20261123-aeo-fixes), status building, blocker noted.
- AEO-03 `aeo-retest-loop` — monthly 22-prompt retest (10 buyer + 12 simple), baselines 0/10 and 0/12, files `aeo-retest-YYYY-MM-DD.md`, first retest ~Dec 22, 2026 after AEO-02 merges.

## Item 3 competitor-slot verification (checked Nov 23, 2026 — this is the [COMPARE_LAST_VERIFIED_DATE])

Primary sources fetched live today: OddsJam's own subscribe page (oddsjam.com/subscribe, crawled 2026-11-23 12:57 UTC) and BettingPros' own premium page (bettingpros.com/premium/, crawled 2026-11-23 12:57 UTC). Corroboration: the vendors' own App Store / Google Play listings returned in search.

### OddsJam (9 slots)

| Slot | Value for the table | Source |
|---|---|---|
| ODDSJAM_BILLING_CADENCE | per month; monthly or yearly billing (yearly saves 15%). Core sportsbook plans $199.99–$499.99/mo (Sharp Money $6.60/day billed monthly; Platinum $20/day after a discounted first month) | oddsjam.com/subscribe (live) + App Store listing |
| ODDSJAM_FREE_TIER_STATUS | No permanent free tier — 7-day free trial on all plans | oddsjam.com/subscribe ("Get 7 days on us") + App Store listing |
| ODDSJAM_CORE_METHOD | Market-based odds scanning across 40+ books: arbitrage, positive EV, middles, low holds, promo conversion (no proprietary model projections claimed) | oddsjam.com/subscribe feature lists |
| ODDSJAM_EV_SCANNER_STATUS | Yes — Positive EV screen (listed on the Platinum plan; also sold as its own "Positive EV" subscription in the app) | oddsjam.com/subscribe + App Store IAP list |
| ODDSJAM_PUBLIC_LEDGER_STATUS | UNVERIFIED — no public timestamped auto-graded ledger is claimed anywhere on OddsJam's own pricing/feature pages checked today. At build: use neutral "Not published" only if the build lane re-confirms the silence on the features pages; otherwise drop the cell content. | (silence on oddsjam.com/subscribe) |
| ODDSJAM_CLV_DETAILS | UNVERIFIED this session — Neon's copy asserts OddsJam shows CLV, but the scope was not confirmed from a live OddsJam page today. Must be checked at build before shipping; drop the parenthetical if it cannot be confirmed. | — |
| ODDSJAM_METHODOLOGY_STATUS | UNVERIFIED from a live page this session. Check at build; otherwise neutral/drop. | — |
| ODDSJAM_PLATFORM_STATUS | Web, iOS, and Android apps | App Store + Google Play vendor listings |
| ODDSJAM_BEST_FIT | High-volume bettors who want arbitrage and +EV scanning across many books (editorial line built only from the verified features above) | derived from verified rows |

### BettingPros (7 slots)

| Slot | Value for the table | Source |
|---|---|---|
| BETTINGPROS_PAID_PRICE | Plus $29.99/mo month-to-month or $119.99/yr ($9.99/mo); Elite $49.99/mo or $199.99/yr ($16.67/mo) | bettingpros.com/premium/ FAQ (live) |
| BETTINGPROS_FREE_TIER_STATUS | Yes — free account/app (bet tracking, sportsbook sync, select picks per secondary sources; the premium page itself does not enumerate free features) | App Store listing ("Free · In-App Purchases") + premium page; feature scope corroborated by review sites, flagged as the softest verification in this table |
| BETTINGPROS_EV_SCANNER_STATUS | Market EV ratings included on Plus/Elite; not a live +EV odds scanner | bettingpros.com/premium/ FAQ (live) |
| BETTINGPROS_PUBLIC_LEDGER_STATUS | UNVERIFIED — not claimed on the premium page checked today. BettingPros publishes expert pick records elsewhere on its site, but that was not verified from a live page this session; check at build or use neutral/drop. | (silence on bettingpros.com/premium/) |
| BETTINGPROS_CLV_STATUS | UNVERIFIED from a live page this session. Check at build; otherwise neutral/drop. | — |
| BETTINGPROS_METHODOLOGY_STATUS | Partially verified: premium page states every prop gets a 1–5 star Bet Rating "based on our model's edge vs the line"; the consensus-projection basis is Neon's supplied copy. Full methodology disclosure not verified from a live page. | bettingpros.com/premium/ FAQ (live) |
| BETTINGPROS_PLATFORM_STATUS | Web, iOS, and Android apps — one subscription covers all | bettingpros.com/premium/ FAQ (live) |

Unverified slots (5): ODDSJAM_PUBLIC_LEDGER_STATUS, ODDSJAM_CLV_DETAILS, ODDSJAM_METHODOLOGY_STATUS, BETTINGPROS_PUBLIC_LEDGER_STATUS, BETTINGPROS_CLV_STATUS. None may ship as a factual claim; each is either verified at build from a live page, rendered as a checked neutral ("Not published"), or dropped.

## What remains once Luc approves processing the repo content

1. Create one worktree per item off main 33d3750 (beezy-vip is the site app dir; AEO-01 touched beezy-vip + tests/aeo.test.ts).
2. Fan out agy lanes per item with Neon's package as the spec; Item 1 first (shared ledger summary payload feeds Items 2, 3, 5).
3. Coordinator verification: targeted Jest suites + tsc per PR, local `next build` + SSR curl/grep acceptance on /results, /, /compare/oddsjam-alternative, /picks/games; redirect config check for Item 4 (post-merge curl noted in that PR).
4. Push each branch via the GitHub connector snapshot flow, open PRs titled `[AEO-02] …`, read back, leave UNMERGED.
5. Update the AEO-02 registry row with PR numbers and verification counts.

## DECISION — Nov 23, 2026 (Luc, via Iggy)

Homepage framing: **Variant A — live product.** The Item 2 framing flag defaults to Variant A, not B. Per Neon's build note for Variant A: in the same release, remove or reconcile the existing pre-launch banner on / and /pricing so the homepage does not contradict itself (live-product block above a pre-launch banner). Luc made this call Nov 23, 2026, 07:04 CT.
