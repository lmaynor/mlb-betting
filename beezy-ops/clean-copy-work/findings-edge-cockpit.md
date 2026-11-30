# Clean-copy findings: Edge board and Cockpit (app/edge/**)

Counts: reviewed 235, CUTs 3, rewrites 8, passes 224, trend-flags 2

Reviewed = the 144 inventory entries in inventory-edge-cockpit.json plus 91 user-facing strings the extractor missed, found by skimming app/edge/cockpit.tsx, edge-client.tsx, trends.tsx, shot-chart.tsx, shot-views.tsx, loading.tsx and page.tsx (multi-line JSX text, Take/legend/footer sentences, status-line and empty-state bodies, tab/toggle labels, metadata descriptions). Extractor fragments that are code, not copy (e.g. cockpit.tsx:38, cockpit.tsx:109, shot-chart.tsx:296, trends.tsx:211) were reviewed and counted as passes. Passes are counted, never listed, per the skill. Proposal only: no site file was edited.

## app/edge/cockpit.tsx

- `app/edge/cockpit.tsx:389` — "No game log is available for this player and stat yet. The line and price above are still live." — rewrite: "No game log is available for this player and stat yet." — rung 3, second sentence is defensive reassurance about a worry the user never had
- `app/edge/cockpit.tsx:318` — "{label} are trending up / trending down / steady: {last 3} over the last 3 games vs {prior} before that." (UsageSparkline takeaway, same wording in its aria-label) — rewrite: "{label}: {last 3} over the last 3 games vs {prior} before that." — [TREND-RULE] trend verdict word used as supporting evidence for the prop; the two averages carry the fact without it
- `app/edge/cockpit.tsx:454` — "Statcast batted-ball charts are not built for this player today." — rewrite: "No Statcast batted-ball charts for this player today." — rung 1, "are not built" explains the product's state; the empty state only needs what is missing
- `app/edge/cockpit.tsx:613` — "Prop data is temporarily unavailable. This page retries every minute." — rewrite: "This page retries every minute." — rung 2, first sentence restates the heading directly above it ("Prop research is temporarily unavailable", cockpit.tsx:611)

## app/edge/edge-client.tsx

- `app/edge/edge-client.tsx:222` — "Cleared the {line} line in {overCount} of {games} ({pct}%) — trending up / cooling off / holding steady." (trend values defined at edge-client.tsx:215; same clause in the no-line variant) — rewrite: "Cleared the {line} line in {overCount} of {games} ({pct}%)." — [TREND-RULE] recent-form trend verdict appended to a hit count as pick rationale; the count is the evidence
- `app/edge/edge-client.tsx:948` — title tooltip on the "Prop Research" H1: "Price, recent form and volume for every flagged prop line, across sports." / "Our model probability vs the market line on every pick." — CUT — rung 2, tooltip restates the heading, the sport tabs and the board's own "Our model / Live line / model edge at this line" labels
- `app/edge/edge-client.tsx:436` — "Lives {spot} — that's where most pitches cross the zone." — rewrite: "Lives {spot}." — rung 2, second clause restates the first ("lives {spot}" already means most pitches go there)
- `app/edge/edge-client.tsx:1025` — title "Jump to the top pick" on the HUD button already labelled "top play" with the pick's name and edge — CUT — rung 2, tooltip restates the button beside it
- `app/edge/edge-client.tsx:1193` — title "Open this pick" on the bet-slip item button that shows the pick's name, market and price — CUT — rung 2, tooltip restates the button's own content

## app/edge/shot-chart.tsx

- `app/edge/shot-chart.tsx:521` — "The shot chart could not be loaded. The line and price above are still live." — rewrite: "The shot chart could not be loaded." — rung 3, second sentence is defensive reassurance about a worry the user never had (same scar-tissue pattern as cockpit.tsx:389)
- `app/edge/shot-chart.tsx:481` — "Shot data ends {date}: this is {label}, not the current season. Shots from games since are not loaded yet." — rewrite: "Shot data ends {date}: this is {label}, not the current season." — rung 2, third sentence restates the first two

## Trend-rule: borderline, not flagged

These use trend/form words as names for statistical views or features, with no directional claim about a player and no pick rationale, so they are not violations:

- Panel and tab titles "TRENDS" (cockpit.tsx:434) and "OPPORTUNITY AND VOLUME TREND" (cockpit.tsx:391): titles of a statistics panel, not a claim.
- Page metadata descriptions (page.tsx) naming "last-10 game logs, volume trends" and "price, form and volume": feature lists for the page, no player, no form claim. The same "recent form" phrase in the edge-client.tsx:948 tooltip is cut above on rung 2, not on the trend rule.
- "TREND" stat-pill label and the "L5 avg / L10 avg" legends, "L10 HIT%" sort and pills, and the "Last 10" shot-chart filter chip: labels for computed values and windows, no trend language beyond the label.
- Trends footer (trends.tsx, TrendsBody): "Empirical history is not a forecast; it is the evidence to weigh against the price." Methodology scope for a history panel, protected by the calibration; it makes no form claim about the player.

Note: the "Why we like it" note pills (edge-client.tsx:748) are data-driven from backend notes, not strings in these files; any streak/hot language there would originate in the notes feed, which is outside this surface.
