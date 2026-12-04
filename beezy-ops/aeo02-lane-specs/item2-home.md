# AEO-02 Item 2 — homepage story block (Variant A) + pre-launch banner reconciliation

Worktree: ~/workspace/mlb-betting-aeo02-home (branch feat/aeo-02-home, stacked on feat/aeo-02-results — the `beezy-vip/lib/ledger-summary.ts` module from Item 1 is already on this branch; import it and do NOT redefine it). Read SHARED.md (~/workspace/beezy/aeo02-lane-specs/SHARED.md) and Item 2 of the Neon package (~/workspace/beezy/argon-rulings/RUL-20261123-aeo-fixes-verbatim.md).

DECISION (Luc, Nov 23, 2026): homepage framing is Variant A — live product. The flag defaults to 'A'.

## Build

1. In `beezy-vip/lib/launch.ts`, next to PRE_LAUNCH, add:
   `export const HOMEPAGE_FRAMING: 'A' | 'B' = 'A'`
   with a comment: AEO-02, decided by Luc Nov 23, 2026 — 'A' is the live-product framing; 'B' is the waitlist framing. One-line flip.
2. New server component `beezy-vip/components/landing/story-block.tsx` rendering Neon's Item 2 copy. Both variants live in the component, selected by HOMEPAGE_FRAMING:
   - Shared heading: "Quantitative sports betting projections, +EV scanning, and a public graded ledger" — render as an <h2> (the page already has an <h1> in the Hero).
   - Shared body paragraph with slots from `getLedgerSummary()`: [COVERED_LEAGUES_LIST] = "NFL, NBA, NHL and MLB"; [TOTAL_GRADED_BETS], [TOTAL_ROI], [STAKING_BASIS] = "paper stakes as recorded", [LEDGER_START_DATE]/[LEDGER_END_DATE] from the summary's start/end dates (long format). If the summary is null, render the paragraph with the ledger figures clause omitted — do not render a wrong or invented number. Plans line verbatim: **$0/mo Explorer**, **$19/mo single-sport**, **$39/mo all-access**, **$299/yr annual** (use the PLANS values from `lib/plans` for the prices if they are the single source of truth — check; if the constants match the copy's prices, use them; otherwise hardcode exactly Neon's copy).
   - Variant A closing sentence + CTA: "Get started immediately on the free $0 Explorer tier, or subscribe to a paid plan for full projections, +EV boards, and annual Closing Line Value (CLV) data exports." CTA links: "See Plans ($0–$39/mo) →" to /pricing, "Public Ledger ({total} graded) →" to /results, "Methodology →" to /models. If summary is null, the ledger link reads "Public Ledger →".
   - Variant B closing sentence + CTA: "beezy is currently in pre-launch: use the free $0 Explorer boards now and join the waitlist to lock in launch pricing when paid tiers open." CTA "Join the Waitlist →" to /signup plus the same two links.
3. Wire it into `app/page.tsx`: fetch `getLedgerSummary()` server-side in HomePage and render `<StoryBlock summary={...}/>` between `<Hero />` and `<CommandCenter />`, styled as a compact low-height header card so the live boards stay near the fold. Keep the existing Suspense fallbacks working (the story block may suspend on the summary fetch; wrap it in its own <Suspense fallback={null}> if needed).
4. Pre-launch banner reconciliation (VISIBLE BANNER COPY ONLY — do NOT touch the PRE_LAUNCH flag, nav CTA, footer, signup gating, or the waitlist card; the commerce flip has its own gate criteria in CONTEXT.md s13 and is out of scope for this PR):
   - On `/`: remove the pre-launch footnote in `components/landing/pricing-summary.tsx` ("Pre-launch: paid plans open after the 200-bet gate. Prices lock at launch.") — delete the {PRE_LAUNCH && <p>} line. If PRE_LAUNCH becomes unused in that file, remove the import too.
   - On `/pricing`: in `components/landing/pricing.tsx`, the header span currently reads "Pre-launch: join the waitlist. Prices lock at launch." under PRE_LAUNCH — replace that branch's text with "Cancel anytime in 1 click." (the same line the live branch already shows). Also update the metadata description in `app/pricing/page.tsx` to drop the "Pre-launch: join the waitlist to lock these prices." sentence (keep the prices). Leave the "Launch waitlist" card and the waitlist CTAs exactly as they are.
5. Tests: extend `beezy-vip/tests/aeo.test.ts` (or add `tests/aeo02-home.test.ts(x)`) with render tests of the story block: Variant A copy + links with a fixture summary; Variant B text present when the flag is 'B' (parameterise the component on a `framing` prop for testability, defaulting to HOMEPAGE_FRAMING); null summary renders without figures. Run tsc and the suites; report real counts.

## PR description note (for the coordinator)

State the flag's location (`beezy-vip/lib/launch.ts`, HOMEPAGE_FRAMING) and the one-line flip, and state explicitly that PRE_LAUNCH itself was NOT flipped and the signup/waitlist behaviour is unchanged.
