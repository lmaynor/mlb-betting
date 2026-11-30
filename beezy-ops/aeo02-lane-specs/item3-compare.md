# AEO-02 Item 3 — /compare/oddsjam-alternative real table + BettingPros section

Worktree: ~/workspace/mlb-betting-aeo02-compare (branch feat/aeo-02-compare, stacked on feat/aeo-02-results — the `beezy-vip/lib/ledger-summary.ts` module from Item 1 is already on this branch; import it and do NOT redefine it). Read SHARED.md (~/workspace/beezy/aeo02-lane-specs/SHARED.md), Item 3 of the Neon package (~/workspace/beezy/argon-rulings/RUL-20261123-aeo-fixes-verbatim.md), and the competitor verification record (~/workspace/beezy/aeo-02-build-prep-2026-11-23.md, section "Item 3 competitor-slot verification").

## Verified slot values — use exactly these (verified Nov 23, 2026; [COMPARE_LAST_VERIFIED_DATE] = "November 23, 2026")

- ODDSJAM_BILLING_CADENCE → "per month; monthly or yearly billing, yearly saves 15%". Table cell: "$199.99–$499.99 per month; monthly or yearly billing, yearly saves 15%". (Neon's "$199–$499" range is refined to the verified $199.99–$499.99 — report as a refinement.)
- ODDSJAM_FREE_TIER_STATUS → "No permanent free tier — 7-day free trial on all plans"
- ODDSJAM_CORE_METHOD → "Market-based odds scanning across 40+ books: arbitrage, positive EV, middles, promo conversion"
- ODDSJAM_EV_SCANNER_STATUS → "Yes — Positive EV screen (Platinum plan; also a standalone app subscription)"
- ODDSJAM_PLATFORM_STATUS → "Web, iOS, Android"
- ODDSJAM_BEST_FIT → "High-volume bettors wanting arbitrage and +EV scanning across many books"
- BETTINGPROS_PAID_PRICE → "Plus $29.99/mo month-to-month or $119.99/yr ($9.99/mo); Elite $49.99/mo or $199.99/yr ($16.67/mo)"
- BETTINGPROS_FREE_TIER_STATUS → "Yes — free account and app"
- BETTINGPROS_EV_SCANNER_STATUS → "Market EV ratings included on Plus/Elite; not a live +EV odds scanner"
- BETTINGPROS_METHODOLOGY_STATUS → "1–5 star Bet Ratings based on their model's edge vs the line; consensus projections"
- BETTINGPROS_PLATFORM_STATUS → "Web, iOS, Android"

## The 5 held slots — check from the vendors' live pages during this build

Check these yourself from the vendors' own pages (use browser fetch/text read of oddsjam.com and bettingpros.com pages; do not guess URLs — search for the pages or follow links from oddsjam.com/subscribe and bettingpros.com/premium/):
- ODDSJAM_PUBLIC_LEDGER_STATUS — does OddsJam publish a public, timestamped, auto-graded model ledger? If no such claim exists on their pages after a real check → cell "Not published".
- ODDSJAM_CLV_DETAILS — COORDINATOR PRE-VERIFIED Nov 23, 2026: OddsJam's own tools page (https://oddsjam.com/betting-tools) states "Closing Line Value tracking — OddsJam's bet tracker automatically tracks CLV (closing line values) from the sharpest book in the world". Fill the parenthetical as: "per-bet CLV in its Bet Tracker, tracked against the sharpest book's closing line". You may rely on this citation; still glance at the page yourself if your tooling allows.
- ODDSJAM_METHODOLOGY_STATUS — walk-forward validation / out-of-sample disclosure? If their pages are silent → "Not published".
- BETTINGPROS_PUBLIC_LEDGER_STATUS — does BettingPros publish a public, timestamped, auto-graded MODEL ledger? (Expert pick records/leaderboards are not that — if only expert records exist, the cell reads "Expert pick records published; no auto-graded model ledger".)
- BETTINGPROS_CLV_STATUS — does BettingPros show CLV (bet tracker / premium pages)? If confirmed, state the scope; if their pages are silent → "Not published".

Rules: no bracketed slot may ship; no guessed claim may ship; every "Not published" must name the pages you actually checked (list them in your final report). If a held slot still cannot be settled after a real check, drop that cell's content (render the cell as "—") and report it as dropped — never leave a bracket and never invent.

## Build

1. Page file: `beezy-vip/app/compare/oddsjam-alternative/page.tsx`. Keep the existing page intact (its multi-tool ROWS table and the vs OddsJam / Props.cash / Outlier / Unabated / Pikkit / Betstamp sections carry verified Oct 24, 2026 content), then:
   - Add Neon's intro addition immediately after the existing first intro paragraph (beezy pricing at a glance, with the verified date).
   - Add Neon's 4-column comparison table (real semantic <table> with <th> row and column headers, using the same inline style constants the file already defines) directly below the intro addition, before the existing ROWS table.
   - Keep the existing "beezy.fyi vs OddsJam" section where it is. Append Neon's new "beezy vs. BettingPros for Player Prop Projections" section AFTER the existing sections, before the final pricing link; merge its closing links with the existing link (links to /results and /pricing per Neon's copy).
   - Update the metadata title/description to Neon's suggested form: title "beezy vs. OddsJam & BettingPros: Pricing, Projections & Public Ledger ($0–$39/mo)", description referencing both OddsJam and BettingPros.
   - Update the existing beezy ROWS price cell to drop "(pre-launch)" (Variant A reconciliation on this page; report it).
   - Ledger slots in the new copy ([TOTAL_GRADED_BETS], [TOTAL_ROI], [STAKING_BASIS] = "paper stakes as recorded", dates, [GRADED_LEAGUES_LIST] = "MLB", [UNSETTLED_SPORTS_LIST] = "NFL, NBA and NHL") come from `getLedgerSummary()` — fetch it server-side in the page component. If the summary is null, the page must still render; omit the numeric ledger clause rather than invent figures (report if this happens).
   - Table note verbatim: "beezy performance figures are paper-tracked model results, not real-money fills. Competitor pricing and features verified November 23, 2026."
2. Tests: extend `beezy-vip/tests/aeo.test.ts` (or add `tests/aeo02-compare.test.ts(x)`) asserting the rendered page contains the table headers, the verified prices, the "Not published" cells you shipped (if any), and contains NO bracketed slot pattern (`[A-Z_]+`) in its source or rendered text. Run tsc and the suites; report real counts.

## Final report must include

The final disposition of all 16 slots (value → source page URL you read, or "Not published (pages checked: …)" or "dropped").
