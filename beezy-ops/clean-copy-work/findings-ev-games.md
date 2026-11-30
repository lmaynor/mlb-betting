# Clean-copy findings — EV and Games surfaces (app/ev/**)

Proposal only, read-only review. Method: clean-copy ladder (1 = never wondered, 2 = restates label/field/value beside it, 3 = scar tissue / defensive hedge, 4 = rewrite or delete). Calibration applied: methodology explanations for sharp bettors (de-vig, model vs market, CLV/ledger, blend/curve mechanics) pass rung 1 where a consumer caption would fail; only restatements, hedges, defensive copy, and bug scar tissue are flagged.

Reviewed 287, CUTs 6, rewrites 10, passes 271, trend-flags 0

Reviewed = 259 inventory strings + 28 strings the extractor missed, found by skimming app/ev (multi-line JSX paragraphs, footnote blocks, and empty-state bodies defined in use-odds-screen.ts). The 28 added: ledger-strip methodology paragraph (1), odds-footnote mode paragraphs + trailing disclaimer (6), game-detail footer (1), game-popup footer (1), best-board "Edges now" subheader (1), best-board prices-not-published empty state (1), projections page footers (2) and no-rows empty body (1), game-prices footnote paragraph (1), soccer Kalshi paragraphs (2 instances), soccer Dixon-Coles footnote (1), SgpNotice body (1), odds-results empty-state bodies (2), use-odds-screen emptyBody bodies (6). One inventory entry (game-popup.tsx:141, "ALT_WINDOW &&") is an extractor artifact, not user copy; counted as reviewed/pass. Inventory entries model-pane.tsx:126 (two fragments) are one on-screen paragraph and are treated as one finding below.

## Findings

### app/ev/games/best-board.tsx
- `app/ev/games/best-board.tsx:54` — "Since the board first saw this game. Market data, not a signal." — rewrite: "Since the board first saw this game." — rung 3, defensive "not a signal" tag; the baseline date is the scope fact that survives
- `app/ev/games/best-board.tsx:148` — "No book has posted game lines for this slate yet. Prices appear as soon as a slate and its lines are posted." — rewrite: "No book has posted game lines for this slate yet." — rung 2, second sentence restates the first (prices appear when they are posted)
- `app/ev/games/best-board.tsx:158` — "Nothing clears the bar right now. The market is tight on every game below." — rewrite: "Nothing clears the bar right now." — rung 2, second sentence restates the empty state as editorial about the games below
- `app/ev/games/best-board.tsx:229` — "Open the card (or double-click the row)" — CUT — rung 2, tooltip on the Card button restates the button's own aria-label ("Open the card for …"); the double-click route is already taught by the "Double-click any game to open its card" hint at :181
- `app/ev/games/best-board.tsx:~146` (added, missed by extractor) — "Game-line prices are not published yet. Moneyline, spread and total prices refresh with the odds banker; check back shortly." — rewrite: "Game-line prices are not published yet. Check back shortly." — rung 1, internal pipeline detail ("the odds banker") the user never wondered about and cannot act on

### app/ev/games/game-detail.tsx
- `app/ev/games/game-detail.tsx:110` — "Prices are market data; the model is an estimate with no tested edge." — CUT — rung 2/3, tooltip restates the chip it sits on ("Unvalidated model estimate" / "Unvalidated") and adds only a defensive disclaimer
- `app/ev/games/game-detail.tsx:~230` (added, missed by extractor) — "Green is against the market fair price; blue is our model and is unvalidated. Pinnacle is a reference, never a place to bet. Lines move: check the price at the book." — rewrite: "Pinnacle is a reference, never a place to bet. Lines move: check the price at the book." — rung 2, colour code already legend-ed twice on this same screen (:183-185 "Market fair / Our projection / Best price" and :194); the Pinnacle scope fact and the price-check consequence are new and survive

### app/ev/games/game-popup.tsx
- `app/ev/games/game-popup.tsx:193` — "Market fair price, de-vigged from the books. Shown, never read as a signal." — rewrite: "Market fair price, de-vigged from the books." — rung 3, "never read as a signal" is a permission slip / defensive hedge; the de-vig methodology clause passes calibration and stays

### app/ev/games/ladder-chart.tsx
- `app/ev/games/ladder-chart.tsx:91` — "Our model is above the best price (unvalidated)" — rewrite: "Our model is above the best price" — rung 3, "(unvalidated)" hedge appended to an SVG gap tooltip; the gap explanation itself is needed and stays

### app/ev/games/model-pane.tsx
- `app/ev/games/model-pane.tsx:126` — "Grey is the market fair price, dashed blue is our projection, and a green dot is the best price. Model output is unvalidated." — rewrite: "Grey is the market fair price, dashed blue is our projection, and a green dot is the best price." — rung 3, final sentence is a defensive tag after a legend that fully does its job; "unvalidated" is already carried by the pane's badges/notices

### app/ev/odds-filters.tsx
- `app/ev/odds-filters.tsx:226` — "Within 1.5% of break-even: bonus-bet conversion and near zero-hold line shopping" — CUT — rung 2, tooltip restates the pill beside it ("NEAR ARBS (> -1.5%)"); the use-case tail is a selling rationale for a threshold the label already states

### app/ev/odds-results.tsx
- `app/ev/odds-results.tsx:219` — "The single book hanging a number off the market" — CUT — rung 2, tooltip restates the column header beside it ("Outlier book") word for word in other words
- `app/ev/odds-results.tsx:240` — "The side with the higher EV" — CUT — rung 2, tooltip restates the column header beside it ("Best action"); which side is best is the value in the cell, not the header's job to re-define
- `app/ev/odds-results.tsx:~290` (added body, missed by extractor) — "No book has posted player props for the games on the board yet." — CUT — rung 2, empty-state body restates its own title directly above it ("No prop prices posted"); the title alone is a complete empty state
- `app/ev/odds-results.tsx:~14` (added, SgpNotice, missed by extractor) — "Correlation and book hold are assumed constants, so a gap here is a place to look, not an edge." — CUT (second sentence of the notice; the SGP_UNVALIDATED_LABEL sentence before it stays) — rung 2, restates the label sentence it follows, which already says assumed correlation and modelled-not-quoted

### app/ev/projections/page.tsx
- `app/ev/projections/page.tsx:~140` (added props footer, missed by extractor) — "…Rows with no line yet are projections only; nothing here is a recommendation, and [league] projections are unvalidated…" — rewrite: cut the clause "nothing here is a recommendation, and" — rung 3, defensive disclaimer embedded in a methodology paragraph whose real content (lambda, 10th–90th range, no-line rows, tracked vs untracked) passes calibration and stays

## Trend-rule check

[TREND-RULE] flags: 0. No trend, streak, recent-form, "last N games", ATS-run, or momentum language is used anywhere on this surface as a selling point or pick rationale, in the inventory or in the skimmed files (including the dynamic gameHeadline in lib/game-shop.ts, which states only price vs market fair). Borderline, not a violation: "Move" / line-movement copy (best-board.tsx, game-popup MovePane, game-detail movement section) describes market price history, a market-data fact, not team recent form used to sell a pick — statistical/market reference, not a trend rationale.

## Notable passes (counted above, not findings)

- All de-vig, fair-value, curve, Kelly, arb/middle and Dixon-Coles methodology tooltips and footnotes pass under the calibration: they answer how a number was made, which this audience genuinely asks.
- The repeated stale-quote warnings ("often a stale quote. Confirm the price at the book.", best-board.tsx:170, game-detail.tsx:212, game-popup.tsx:42/66) pass: a real consequence at the moment of choosing, not scar tissue — the price on screen may not be bettable.
- Empty states that name what is missing plus the exact filter to loosen (use-odds-screen.ts emptyBody set, model-pane.tsx:53) pass and are the model for the ones flagged above.
- Legal/responsible-gambling copy (odds-footnote.tsx trailing lines, odds-filters.tsx:218 link) was not flagged.
