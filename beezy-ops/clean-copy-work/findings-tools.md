# Clean-copy findings — Tools and member surfaces

Counts: reviewed 145, CUTs 3, rewrites 7, passes 131, trend-flags 0

Reviewed = 109 inventory strings + 36 found by skimming the directories (multi-line JSX, panel subs, footers, empty states, stat-card subs, dashboard strings the extractor missed entirely). Passes are counted, never listed.

Placeholder note (not laddered, counted in reviewed, excluded from passes): `app/tools/bet-tracker/page.tsx` — all 4 inventoried strings ("Personal Bet Tracker", "Coming soon", "Under construction.", "See pricing") are placeholder copy for an unbuilt page, not real copy.

Trend rule: no [TREND-RULE] flags. No trend/streak/recent-form language is used as a selling point or pick rationale anywhere on this surface. Borderline checked and cleared: "7-day rolling" (`app/results/results-client.tsx`, edge-vs-ROI chart) is a statistical window label on a chart, not a rationale; "sharp money agreed, moving the line in the same direction" (`app/tools/clv-tracker/clv-client.tsx` info panel) sits inside a worked CLV methodology example explaining what a line move means, not a claim that a pick is good because of form or a streak.

## app/tools/boost-ev/page.tsx

- `app/tools/boost-ev/page.tsx:42` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, the "; edit them" half is a permission slip instructing the user to edit fields they can already see are editable; the example-data fact is the part that earns its place.
- `app/tools/boost-ev/page.tsx:88` — "Positive EV: the boosted price pays more than the fair probability implies. Max out the boost limit if the Kelly fraction supports it." / "Negative EV: even boosted, this price is below fair value. Skip it." — rewrite: "Max out the boost limit if the Kelly fraction supports it." / "Skip it." — rung 2, the first clause of each variant restates the signed Expected value figure rendered directly above it; the action guidance is what survives.

## app/tools/kelly-calculator/page.tsx

- `app/tools/kelly-calculator/page.tsx:29` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, same permission-slip clause as the other two calculators.

## app/tools/odds-calculator/page.tsx

- `app/tools/odds-calculator/page.tsx:25` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, same permission-slip clause as the other two calculators.

## app/tools/page.tsx

- `app/tools/page.tsx:32` — "3 free calculators · 2 Pro dashboards · 1 coming soon" — CUT — rung 2, a count of the table directly below it, whose Access column already labels every row Free / Pro / Coming soon.

## app/tools/slate/slate-client.tsx

- `app/tools/slate/slate-client.tsx:284` — "The slate is built from the MLB Stats API. Check back after 10 AM ET." — rewrite: "Check back after 10 AM ET." — rung 1, no user wonders which API built the slate; the check-back time is the part that tells them what to do next.

## app/tools/clv-tracker/clv-client.tsx

- `app/tools/clv-tracker/clv-client.tsx:190` — "Each dot is a settled pick: edge at bet time (x) against closing line value (y)." — CUT — rung 2, the `title` tooltip on the "CLV Tracker" heading restates the visible subtitle at :191 ("Edge at bet time vs closing line value") and the chart's own axis labels.

## app/results/results-client.tsx

- `app/results/results-client.tsx:588` — "The same prop flagged at several books shows as one row" — CUT — rung 2, the `title` tooltip restates the checkbox label it is attached to ("One row per prop") in longer words.

## app/picks/games/game-picks-table.tsx

- `app/picks/games/game-picks-table.tsx:98` — "Sorted by how far our model sits above the market fair price on each game's main lines. Blue is the model and has no tested edge; green is always against the market fair value. … Not financial advice." — rewrite: keep the sorting and colour-legend sentences, cut the final clause "Not financial advice." — rung 3, defensive boilerplate tacked onto a footer whose real content (sort order, what the colours mean, the untested-edge fact) already survives on its own.

## app/dashboard/error.tsx

- `app/dashboard/error.tsx:13` — "Failed to load this page. Data may be temporarily unavailable." — rewrite: "Failed to load this page." — rung 3, the second sentence speculates about a cause the user never asked about and adds nothing next to the Retry button directly below it.
