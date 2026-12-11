# Brief for Neon — AEO fixes implementation package (Nov 23, 2026)

Luc has approved five fixes from the AEO diagnostic (attached: aeo-diagnostic-2026-11-22.md and aeo-supplement-simple-queries-2026-11-22.md). Your job: produce the implementation package the code hand will build from — final copy, placement, and structure for each item. You cannot touch the repo; Iggy pastes your output into the workspace and verifies it before anything is built.

## Hard constraints (from the diagnostic, not negotiable)

- **Never invent a number.** Where a figure must come from beezy's ledger, write it as a bracketed slot, e.g. [TOTAL_GRADED_BETS], and list every slot you used at the end. One verified citable statistic already lives on the site and may be reused as the pattern: /picks/mlb states "7,259 graded +EV alerts" with tier returns "+25.8% STRONG / +6.4% LEAN / +3.5% WATCH, paper".
- **Claims are bounded by the real record.** The record is a paper record and parts of it are negative. Every performance statement must carry its honest label (paper, date range). No superlatives the record does not support. llms.txt already flirts with overstatement; do not add to it.
- **Existing routes only.** No new top-level pages. The five items below are the whole scope.
- Prices are known and may be stated: $0 Explorer, $19/mo single-sport, $39/mo all-access, $299/yr.

## The five items

1. **/results numbers block.** The page currently renders "0 bets shown" with zero numbers in its default view — the single biggest reason beezy is absent from answers to "who has a verified track record" questions (a competitor won that question with a dated page stating ROI, win rate, and 8,571 graded picks). Spec: a dated headline block (total graded, per-sport record/ROI, date range, one verification sentence, average CLV, methodology link) plus the fix for the empty default view. Deliver: the block's exact copy with number slots, its placement, and what the default view should show instead of "0 bets shown".

2. **Homepage story block.** The homepage's text layer is live tables plus a pre-launch banner, with no sentence saying what beezy is. Spec: one compact block — what it is, who it serves, the prices, the ledger count. One open choice is Luc's alone: launch framing (live product vs waitlist). Draft BOTH variants, labeled, identical except for framing, so he picks at review.

3. **Compare page completion.** The page exists but has no real table, and llms.txt describes a table that does not exist. Spec: a real price/feature comparison table (beezy's own price stated on the page), a BettingPros section, and the rows/columns the table needs. Use competitor facts only as given in the attached diagnostic; slot anything else.

4. **H1 — /tools redirect.** /tools returns 404 and is the page Google associates with "free betting picks". Recommend the redirect target among existing live pages and say why in one line. (Redirect only; do NOT design a free-picks landing page.)

5. **H2 — /picks/games header block.** The page is a live table, every row tagged "Unvalidated", no date, no record, and it is absent from the sitemap. Spec: a server-rendered header block on the /picks/mlb pattern — what the page is, today's date, publish time, one record line reusing item 1's numbers (slots are fine). Also state the sitemap fix in one line.

## Output shape

One section per item: final copy (verbatim-ready), placement/structure notes, and any build notes the code hand needs. End with: (a) the full list of number slots used, (b) anything you needed that was not in the pack, stated as missing rather than assumed. Cite the work as AEO (the diagnostic/retest loop has no registry row yet; do not invent an ID).
