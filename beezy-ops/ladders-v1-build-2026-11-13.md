# Ladders v1 build: 2026-11-13

Outcome: all four build items shipped as two stacked PRs, both open and unmerged for Luc.

- PR #265: backend (B1 + B2 server fields), base `main`: https://github.com/lmaynor/mlb-betting/pull/265
- PR #270: frontend (B3 + B4 + B2 client gate), base `feat/ladders-v1-backend` (stacked on #265; rebase the base to `main` after #265 merges): https://github.com/lmaynor/mlb-betting/pull/270

Sources implemented: the Argon ladders ruling (Q1–Q7), IA Q5(c) + Q7, and the ratified walkthrough decisions (Nov 13, 2026), including the Decision 5 composition (see B3).

## B1: Backend prerequisite (PR #265)

Shipped in `ev/odds_board.py`, `ev/props.py`, `ev/daily_projections.py`:

- Item 1 (per-quote timestamps): `Quote` carries the market `last_update` as `ts`; every book entry on every board row ships its `ts`.
- Item 2 (pre-cap group eligibility): all gate data is computed before the row cap: per-rung `disp` (MAD of de-vigged fairs, the same definition as `ev.props`), `p_cons`, `n_ref`, `n_fresh_ref`, `rung_vig`, and `best_over` / `best_under` with leave-one-out consensus (`p_cons_loo`, `disp_loo`, `n_ref_loo`). Books lagging the rung's freshest quote by more than 120 minutes are excluded from consensus. Per-group: `grp_books_any`, `grp_books_2sided`, `modal_open`, `modal_first_ts`; opens persist across builds in the payload's `ladder_opens` map (previous board fed in by `daily_projections.run_sport`). Book quotes get a `stale_opener` flag (quote within 5 minutes of the group's first sighting while the modal main moved at least 1.5 yards or 0.5 counts).
- Item 4 (group-atomic cap): the `MAX_ROWS` cap now keeps or skips whole (game, player, stat) groups in (min tier, commence) priority order, so a capped single-book tail can never render as a ladder. One existing test was renamed with its comment rewritten: the atomic cap supersedes the old flat-cut guarantee ("mains never evicted by alts"); in production-sized budgets a group is only skipped once the budget is nearly exhausted.
- Item 6 (flags): `is_one_sided` on every row; placeholder caps (at most −5000 or at least +10000) flagged per book side (`over_cap` / `under_cap`) and per row (`is_placeholder_cap`), and excluded from best-price selection.
- Item 3 (curve points): not built: deferred to v1.1 per the ruling. Item 5: not built: stays rejected. The scalar `curve_fair_over` remains for other views; ladders v1 does not use it as a standalone fair.

## B2: The shared `disp` field (PRs #265 + #270)

- Server: `disp` (leave-one-out de-vigged dispersion at the exact line) now ships on every odds-board row (PR #265). The backend outlier gate already enforced 0.06 (`ev.props.scan_book_outliers`, `max_disp`), and `ev/daily_card.py` already gated on it when present; the field is what was missing.
- Client: `computeOutliers` in `lib/odds-screen.ts` now nulls fair and true EV whenever the served `disp` exceeds 0.06, even when a curve fair exists (PR #270). The site outlier gate, the ladders EV gate, and the backend gate now read the same field at the same threshold.

## B3: Alt Ladders mode redesign (PR #270)

The existing `longshots` mode's internals were replaced (`lib/ladders.ts`, `app/ev/ladder-card.tsx`, wired through `use-odds-screen.ts` / `odds-results.tsx`); the old strategy/payout/EV filter blocks in both filter panels are gone, replaced by the mode's own controls. `buildLongshotRows` and friends remain exported for other consumers.

- Segmented control: Two-Sided Curves (default) | One-Sided Milestones | All.
- Decision 5 composition (as directed): the mode's default feed is action-grade only: VERIFIED DISLOCATION groups in the curves segments, milestone groups carrying the payout-premium badge in the milestones segment. The segmented control is the view control; an "All Ladders (Research)" toggle widens the feed past the gate, and the header prints "Showing X of Y ladders" so the two populations are never confused. The two rulings composed cleanly; no conflict to report.
- LadderCard on the OutlierCard skeleton. Three display states, reachable only through the gate code: VERIFIED DISLOCATION (emerald #57F287), MARKET LADDER (sky #38bdf8), MILESTONE-THIN (muted). Verified requires all of: at least 4 leave-one-out reference books, `disp_loo` at most 0.06, at least 4 fresh reference books, target book not a stale opener, target lag at most 30 minutes, and Net EV at or above the noise floor (+2.5% yardage, +5.0% counts). Net EV = (P_cons_exact × dec_ask − 1) × 100 prints mandatorily on verified cards with the method labeled ("Consensus of N books (leave-one-out)") and the rung vig pill beside it.
- Category stat lines: yardage cards draw a survival strip from exact-rung consensus points only (no fitted curve ships in v1, matching the item-3 deferral; the nearest consensus rung is labeled for display and never used in math); counting stats get a step strip with Poisson tail labels ("Tail N%") and milestone anchors (3.5 renders "4+"); anytime TD renders as a one-sided milestone card with the "1-Sided · Overround Unremovable" pill and the +8%/+3% payout-premium badge.
- Suppression rules: rungs under the four-book floor render prices only with the "N/4 ref books · Prices only" pill: no fair, no EV, no curve point anywhere on the card for that rung. Placeholder-cap prices are hidden with a "+N extreme tail caps hidden" note. Plateau rungs carry a "Flat rung" tag.
- Staleness: book bars badge "+Nm older" in amber past 30 minutes and grey out (0.45 opacity, "Stale quote") past 120; stale openers carry the "Unmoved since open" pill; groups are hard-dropped at kickoff. Every card carries the main-line movement subheader ("Main: Open 58.5 -> Now 64.5 (+6)" or "· Unchanged").
- NFL only. Market order in the feed: rec_yds > rush_yds > receptions > pass_yds > pass_tds > anytime_td; verified cards pin to the top of each game window. The banned word never ships (asserted in tests); no em dashes in new copy; the mode footnote was rewritten to state the four-book rule and the noise floors.

## B4: Hybrid seam (folded into PR #270)

Folded into the B3 PR because the seam shares the LadderCard, the grouping lib, and the odds-screen plumbing; splitting it would have meant a third stacked PR touching the same files.

- /ev: the inspect sheet (`MobileCompareSheet`, the surface where a prop expands in /ev) renders the full LadderCard for the inspected prop's group under a "FULL LADDER" heading.
- /edge: `app/edge/page.tsx` fetches the NFL odds board server-side (access-limited and headshot-enriched like /ev), threaded through `EdgeClient` → `Cockpit` → `Inspector` via a `renderLadderSection` prop following the existing `renderMlbExtras` pattern; NFL props get the same LadderCard under the odds matrix. Cockpit rows match on (game_key, player_norm, stat) exactly.
- Non-overlap guard in code: `ladderInlineAllowed(mode)` in `lib/ladders.ts` returns false in the Alt Ladders mode, `use-odds-screen` nulls the inline group there, and the sheet double-checks `item.type !== 'longshots'`: a group renders inline or in the mode, never twice in one view state. Unit-tested.

## Verification

- Python (PR #265): 161 passed across test_odds_board (37 pre-existing + 8 new), test_alt_ladder_sink, test_prop_ladder, test_ev_props, test_daily_projections.
- Jest (PR #270): `tsc --noEmit` clean. New `tests/ladders.test.ts` (18 tests: grouping, each gate flipped individually, count-vs-yardage floors, premium at 4 vs 3 books, caps, feed/segments/sort, flat rung, guard, lag bands), `tests/ladders-render.test.tsx` (server-rendered check of all three card states asserting the mandated strings and the prices-only suppressions), and a disp-gate test appended to `tests/odds-screen.test.ts`. Full suite: 1221 passed, 7 skipped. The only failures under parallel load were the two timing-budget tests in odds-screen.test.ts (including the known computeMiddles flake); both pass standalone (56/56 in that file).
- Rendered check: the three display states were verified by rendering real LadderCards from fixture groups (see the render test above). A live-browser visual pass was not run (subagents cannot drive the browser); Luc gets the first visual on the preview deploy.

## Composed differently / notes for the parent

1. Nearest priced anchor (±25%): v1 labels the nearest consensus rung on the yardage strip for display only. Pricing a rung off an anchor is exactly what the ruling's suppression rules forbid without an exact-line consensus, and curve points are v1.1: so the anchor informs, it never computes. Flagging as a deliberate composition, not an oversight.
2. The /ev inline seam lands in the inspect sheet because that is the only expansion surface /ev has; desktop /ev rows are tables/cards with no inspector today. If Luc wants a desktop inline expansion, that is new /ev surface work for a follow-up.
3. The /edge ladder section reads the board fetched at page load; the cockpit's own polling refresh does not refresh it (same freshness class as the rest of the server-rendered page data).
4. For the IA run (not edited here, per coordination): `lib/ia.ts` and `tests/ia.test.ts` untouched. The mode still registers as `longshots` with the tab label "Alt & Tail Ladders"; if the IA run wants the "Alt Ladders" name or an ia.ts entry for the segment control, that registration is theirs to add. The SGP Proxies mode deletion is also untouched (theirs).
5. Branches: `feat/ladders-v1-backend` (PR #265), `feat/ladders-v1-frontend` (PR #270, stacked). Worktree: `~/workspace/mlb-betting-ladders`. Nothing merged; nothing deployed.
