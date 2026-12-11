# Clean-copy review of beezy-vip — proposal only (Nov 12, 2026)

## Skill install

Installed: `~/workspace/custom-skills/clean-copy/SKILL.md` (name: clean-copy), fetched from the raw paste endpoint and verified line by line against the source: frontmatter intact, the 4-rung ladder, the "what survives" list, and the working style all present, no hastebin chrome or line-number artifacts. sha256 `a568ecd85c277768d7b6774d9d4864974f31eb03581bb2dd85397078d734648f`.

## Review basis and counts

Target tree read-only, at the tree of current main `5aa3ddd` (includes the merged React Aria pilot, PR #246). Method: 819 candidate strings machine-extracted (206 `title=` tooltips, labels, hints, placeholders, aria-labels, JSX text, toast/confirm strings), each then read in on-screen context by a reviewer; reviewers added 155 more strings the extractor missed (multi-line JSX, footers, empty-state bodies). Passes are counted, never listed, per the skill.

| Surface | Reviewed | CUTs | Rewrites | Passes | Trend-flags |
|---|---|---|---|---|---|
| Edge board + Cockpit (app/edge/**) | 235 | 3 | 8 | 224 | 2 |
| EV + Games (app/ev/**) | 287 | 6 | 10 | 271 | 0 |
| Tools + member (tools/picks/results/analytics/dashboard) | 145 | 3 | 7 | 131 | 0 |
| Public + shared (landing, pricing, models, legal, components, lib, content/learn) | 307 + 12 articles | 12 | 5 | 299 | 9 |
| **Total** | **974 + 12 articles** | **24** | **30** | **925** | **11** |

Counts are as each reviewer reported them; grouped patterns are counted once (the disclaimer pattern below is one CUT entry covering 11 instances), trend-flag verdicts are also counted as rewrites, and 4 bet-tracker placeholder strings are in "reviewed" but excluded from passes, so the columns do not reconcile to the string by simple addition. Calibration applied throughout: methodology explanations (blend, de-vig, model vs market, CLV, the verified ledger) pass rung 1 for this audience and were not flagged for being explanations. Nothing below has been applied; every item needs Luc's approval first.

---

## Surface 1 — Edge board + Cockpit (app/edge/**)

Counts: reviewed 235, CUTs 3, rewrites 8, passes 224, trend-flags 2. The 144 inventory entries plus 91 strings found by skimming (multi-line JSX, Take/legend/footer sentences, status lines, empty-state bodies, tab/toggle labels, page metadata). Extractor fragments that are code, not copy, were reviewed and counted as passes.

### app/edge/cockpit.tsx

- `app/edge/cockpit.tsx:389` — "No game log is available for this player and stat yet. The line and price above are still live." — rewrite: "No game log is available for this player and stat yet." — rung 3, second sentence is defensive reassurance about a worry the user never had
- `app/edge/cockpit.tsx:318` — "{label} are trending up / trending down / steady: {last 3} over the last 3 games vs {prior} before that." (UsageSparkline takeaway, same wording in its aria-label) — rewrite: "{label}: {last 3} over the last 3 games vs {prior} before that." — [TREND-RULE] trend verdict word used as supporting evidence for the prop; the two averages carry the fact without it
- `app/edge/cockpit.tsx:454` — "Statcast batted-ball charts are not built for this player today." — rewrite: "No Statcast batted-ball charts for this player today." — rung 1, "are not built" explains the product's state; the empty state only needs what is missing
- `app/edge/cockpit.tsx:613` — "Prop data is temporarily unavailable. This page retries every minute." — rewrite: "This page retries every minute." — rung 2, first sentence restates the heading directly above it ("Prop research is temporarily unavailable", cockpit.tsx:611)

### app/edge/edge-client.tsx

- `app/edge/edge-client.tsx:222` — "Cleared the {line} line in {overCount} of {games} ({pct}%) — trending up / cooling off / holding steady." (trend values defined at edge-client.tsx:215; same clause in the no-line variant) — rewrite: "Cleared the {line} line in {overCount} of {games} ({pct}%)." — [TREND-RULE] recent-form trend verdict appended to a hit count as pick rationale; the count is the evidence
- `app/edge/edge-client.tsx:948` — title tooltip on the "Prop Research" H1: "Price, recent form and volume for every flagged prop line, across sports." / "Our model probability vs the market line on every pick." — CUT — rung 2, tooltip restates the heading, the sport tabs and the board's own "Our model / Live line / model edge at this line" labels
- `app/edge/edge-client.tsx:436` — "Lives {spot} — that's where most pitches cross the zone." — rewrite: "Lives {spot}." — rung 2, second clause restates the first ("lives {spot}" already means most pitches go there)
- `app/edge/edge-client.tsx:1025` — title "Jump to the top pick" on the HUD button already labelled "top play" with the pick's name and edge — CUT — rung 2, tooltip restates the button beside it
- `app/edge/edge-client.tsx:1193` — title "Open this pick" on the bet-slip item button that shows the pick's name, market and price — CUT — rung 2, tooltip restates the button's own content

### app/edge/shot-chart.tsx

- `app/edge/shot-chart.tsx:521` — "The shot chart could not be loaded. The line and price above are still live." — rewrite: "The shot chart could not be loaded." — rung 3, second sentence is defensive reassurance about a worry the user never had (same scar-tissue pattern as cockpit.tsx:389)
- `app/edge/shot-chart.tsx:481` — "Shot data ends {date}: this is {label}, not the current season. Shots from games since are not loaded yet." — rewrite: "Shot data ends {date}: this is {label}, not the current season." — rung 2, third sentence restates the first two

### Trend-rule borderline, checked and not flagged

Panel/tab titles "TRENDS" (cockpit.tsx:434) and "OPPORTUNITY AND VOLUME TREND" (cockpit.tsx:391) name statistical views and make no claim. Page metadata naming "last-10 game logs, volume trends" is a feature list, no player, no form claim. "TREND" stat-pill, "L5 avg / L10 avg" legends, "L10 HIT%" sort and the "Last 10" filter chip are labels for computed values. The TrendsBody footer ("Empirical history is not a forecast; it is the evidence to weigh against the price") is methodology scope and passes under the calibration. Note: the "Why we like it" pills (edge-client.tsx:748) are driven by backend notes, so any streak language there would come from the notes feed, not these files.

---

## Surface 2 — EV + Games (app/ev/**)

Counts: reviewed 287, CUTs 6, rewrites 10, passes 271, trend-flags 0. The 259 inventory strings plus 28 found by skimming (footnote paragraphs, LedgerStrip methodology paragraph, game-detail and game-popup footers, SgpNotice body, projections footers, empty-state bodies). Pattern worth naming: most of this surface is clean; the flags cluster on one habit, an "unvalidated / not a signal" defensive tag re-applied after copy that already did its job (chip, legend, notice label), plus tooltips restating their own column header.

### app/ev/games/best-board.tsx

- `app/ev/games/best-board.tsx:54` — "Since the board first saw this game. Market data, not a signal." — rewrite: "Since the board first saw this game." — rung 3, defensive "not a signal" tag; the baseline date is the scope fact that survives
- `app/ev/games/best-board.tsx:148` — "No book has posted game lines for this slate yet. Prices appear as soon as a slate and its lines are posted." — rewrite: "No book has posted game lines for this slate yet." — rung 2, second sentence restates the first
- `app/ev/games/best-board.tsx:158` — "Nothing clears the bar right now. The market is tight on every game below." — rewrite: "Nothing clears the bar right now." — rung 2, second sentence restates the empty state as editorial
- `app/ev/games/best-board.tsx:229` — "Open the card (or double-click the row)" — CUT — rung 2, tooltip on the Card button restates the button's own aria-label; the double-click route is already taught by the hint at :181
- `app/ev/games/best-board.tsx:~146` (missed by extractor) — "Game-line prices are not published yet. Moneyline, spread and total prices refresh with the odds banker; check back shortly." — rewrite: "Game-line prices are not published yet. Check back shortly." — rung 1, internal pipeline detail ("the odds banker") the user never wondered about and cannot act on

### app/ev/games/game-detail.tsx

- `app/ev/games/game-detail.tsx:110` — "Prices are market data; the model is an estimate with no tested edge." — CUT — rung 2/3, tooltip restates the chip it sits on ("Unvalidated model estimate" / "Unvalidated") and adds only a defensive disclaimer
- `app/ev/games/game-detail.tsx:~230` (missed by extractor) — "Green is against the market fair price; blue is our model and is unvalidated. Pinnacle is a reference, never a place to bet. Lines move: check the price at the book." — rewrite: "Pinnacle is a reference, never a place to bet. Lines move: check the price at the book." — rung 2, colour code already legend-ed twice on this same screen (:183-185 and :194); the Pinnacle scope fact and the price-check consequence are new and survive

### app/ev/games/game-popup.tsx

- `app/ev/games/game-popup.tsx:193` — "Market fair price, de-vigged from the books. Shown, never read as a signal." — rewrite: "Market fair price, de-vigged from the books." — rung 3, "never read as a signal" is a permission slip / defensive hedge; the de-vig methodology clause passes calibration and stays

### app/ev/games/ladder-chart.tsx

- `app/ev/games/ladder-chart.tsx:91` — "Our model is above the best price (unvalidated)" — rewrite: "Our model is above the best price" — rung 3, "(unvalidated)" hedge appended to an SVG gap tooltip; the gap explanation itself is needed and stays

### app/ev/games/model-pane.tsx

- `app/ev/games/model-pane.tsx:126` — "Grey is the market fair price, dashed blue is our projection, and a green dot is the best price. Model output is unvalidated." — rewrite: "Grey is the market fair price, dashed blue is our projection, and a green dot is the best price." — rung 3, final sentence is a defensive tag after a legend that fully does its job

### app/ev/odds-filters.tsx

- `app/ev/odds-filters.tsx:226` — "Within 1.5% of break-even: bonus-bet conversion and near zero-hold line shopping" — CUT — rung 2, tooltip restates the pill beside it ("NEAR ARBS (> -1.5%)"); the use-case tail is a selling rationale for a threshold the label already states

### app/ev/odds-results.tsx

- `app/ev/odds-results.tsx:219` — "The single book hanging a number off the market" — CUT — rung 2, tooltip restates the column header beside it ("Outlier book") in other words
- `app/ev/odds-results.tsx:240` — "The side with the higher EV" — CUT — rung 2, tooltip restates the column header beside it ("Best action")
- `app/ev/odds-results.tsx:~290` (missed by extractor) — "No book has posted player props for the games on the board yet." — CUT — rung 2, empty-state body restates its own title directly above it ("No prop prices posted")
- `app/ev/odds-results.tsx:~14` (SgpNotice, missed by extractor) — "Correlation and book hold are assumed constants, so a gap here is a place to look, not an edge." — CUT (second sentence of the notice; the SGP_UNVALIDATED_LABEL sentence before it stays) — rung 2, restates the label sentence it follows

### app/ev/projections/page.tsx

- `app/ev/projections/page.tsx:~140` (missed by extractor) — "…Rows with no line yet are projections only; nothing here is a recommendation, and [league] projections are unvalidated…" — rewrite: cut the clause "nothing here is a recommendation, and" — rung 3, defensive disclaimer embedded in a methodology paragraph whose real content passes calibration and stays

Trend-rule: 0 flags on this surface. Line-movement ("Move") copy was checked and ruled not a violation: it is market price history, not team form. Notable passes: all de-vig / curve / Kelly / Dixon-Coles methodology, the repeated stale-quote "Confirm the price at the book" warnings (a real consequence at the moment of choosing), and the empty states that name the exact filter to loosen.

---

## Surface 3 — Tools + member surfaces (tools, picks, results, analytics, dashboard)

Counts: reviewed 145, CUTs 3, rewrites 7, passes 131, trend-flags 0. The 109 inventory strings plus 36 found by skimming (panel subs, footers, empty states, stat-card subs, dashboard strings). Placeholder note, not laddered: `app/tools/bet-tracker/page.tsx` — all 4 inventoried strings ("Personal Bet Tracker", "Coming soon", "Under construction.", "See pricing") are placeholder copy for an unbuilt page, counted in reviewed and excluded from passes. Trend-rule borderline checked and cleared: "7-day rolling" (results chart) is a statistical window label; "sharp money agreed" in the CLV tracker sits inside a worked methodology example, not a pick rationale.

### app/tools/boost-ev/page.tsx

- `app/tools/boost-ev/page.tsx:42` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, the "; edit them" half is a permission slip instructing the user to edit fields they can already see are editable; the example-data fact is the part that earns its place
- `app/tools/boost-ev/page.tsx:88` — "Positive EV: the boosted price pays more than the fair probability implies. Max out the boost limit if the Kelly fraction supports it." / "Negative EV: even boosted, this price is below fair value. Skip it." — rewrite: "Max out the boost limit if the Kelly fraction supports it." / "Skip it." — rung 2, the first clause of each variant restates the signed Expected value figure rendered directly above it

### app/tools/kelly-calculator/page.tsx

- `app/tools/kelly-calculator/page.tsx:29` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, same permission-slip clause as the other two calculators

### app/tools/odds-calculator/page.tsx

- `app/tools/odds-calculator/page.tsx:25` — "Example values shown; edit them" — rewrite: "Example values shown" — rung 4, same permission-slip clause as the other two calculators

### app/tools/page.tsx

- `app/tools/page.tsx:32` — "3 free calculators · 2 Pro dashboards · 1 coming soon" — CUT — rung 2, a count of the table directly below it, whose Access column already labels every row Free / Pro / Coming soon

### app/tools/slate/slate-client.tsx

- `app/tools/slate/slate-client.tsx:284` — "The slate is built from the MLB Stats API. Check back after 10 AM ET." — rewrite: "Check back after 10 AM ET." — rung 1, no user wonders which API built the slate; the check-back time is what tells them what to do next

### app/tools/clv-tracker/clv-client.tsx

- `app/tools/clv-tracker/clv-client.tsx:190` — "Each dot is a settled pick: edge at bet time (x) against closing line value (y)." — CUT — rung 2, the `title` tooltip on the "CLV Tracker" heading restates the visible subtitle at :191 and the chart's own axis labels

### app/results/results-client.tsx

- `app/results/results-client.tsx:588` — "The same prop flagged at several books shows as one row" — CUT — rung 2, the `title` tooltip restates the checkbox label it is attached to ("One row per prop") in longer words

### app/picks/games/game-picks-table.tsx

- `app/picks/games/game-picks-table.tsx:98` — "Sorted by how far our model sits above the market fair price on each game's main lines. Blue is the model and has no tested edge; green is always against the market fair value. … Not financial advice." — rewrite: keep the sorting and colour-legend sentences, cut the final clause "Not financial advice." — rung 3, defensive boilerplate tacked onto a footer whose real content already survives on its own

### app/dashboard/error.tsx

- `app/dashboard/error.tsx:13` — "Failed to load this page. Data may be temporarily unavailable." — rewrite: "Failed to load this page." — rung 3, the second sentence speculates about a cause the user never asked about, next to the Retry button directly below it (also flagged from the public-surface inventory; one fix)

---

## Surface 4 — Public + shared pages, components, lib, learn articles

Counts: reviewed 307 inventory strings plus the 12 articles in content/learn/*.md scanned for headline/intro/callout-style copy, CUTs 12, rewrites 5, passes 299, trend-flags 9. Grouped patterns are counted once each, per the calibration. Article body prose was not laddered sentence by sentence; only strings functioning as interface or promotional copy were flagged.

### The three grouped patterns (highest-value on this surface)

1. **The unvalidated / paper disclaimer, restated.** The same "unvalidated / paper / not in the public results" disclaimer appears in at least 11 places, sometimes twice on one screen (badge + title + footer note). The fact itself survives the ladder (a scope fact the user cannot see); the repetition is the finding. Keep the badge and one note per surface, cut the rest. Instances: `components/landing/recent-picks-table.tsx:73`, `components/picks/picks-table.tsx:124`, `components/picks/top-picks-table.tsx:82`, `components/picks/top-picks-table.tsx:85`, `components/picks/sport-board-page.tsx:91`, `components/picks/sport-projections-board.tsx:242`, `components/picks/system-page.tsx:102`, `components/picks/market-prices.tsx:52`, `components/models/projection-model-detail.tsx:159`, `components/landing/pricing.tsx:176`, `app/models/page.tsx` (Training Methodology, para 3). Counted as one grouped CUT.
2. **The "this number does not mean what you fear" family.** "It does not mean you make money" (`components/ui/edge-ev-legend.tsx`), "It is not a win probability" (`components/ui/score-legend.tsx`, and again in a title at `components/picks/top-picks-table.tsx:74`), "it says nothing about beating a price" (`components/picks/system-methodology.tsx:71`, `components/models/projection-model-detail.tsx:132`), "Accuracy of the projection, not edge against a price" (`components/picks/systems-table.tsx:66`), "It does not say the information is tradable" (`components/picks/system-methodology.tsx:82`). Keep one canonical instance in each legend; the scattered repeats are rung 3 (pre-empting a worry) and rung 2 (restating the legend on the same page). The legends themselves (`components/ui/edge-ev-legend.tsx`, `components/ui/score-legend.tsx`) are the canonical homes and otherwise pass in full, including the score-legend sample disclosure.
3. **The 200-bet gate / pre-launch fact, repeated per page.** Stated three times on the pricing page alone (header line, Launch waitlist card, footer note at `components/landing/pricing.tsx:176`), twice on the signup page, and again on About, the landing pricing summary, and Login. A plain scope fact survives; the on-page repetition does not. Canonical homes (About, landing summary, login's sign-in-moment box) pass; the redundant instances are the cuts at pricing.tsx:176 and signup below.

### app/cheat-sheet/cheat-sheet-client.tsx

- `app/cheat-sheet/cheat-sheet-client.tsx:267` — "Every past day's plays with their results" — CUT — rung 2, title restates the link it sits on, whose visible text already reads "LAST N DAYS · W-L · +Xu · GRADED HISTORY →"
- `app/cheat-sheet/cheat-sheet-client.tsx:264` — "No cap and no filler: the number is whatever the gate lets through." — rewrite: keep only "{n} Official Play(s) today." — rung 3 (defends against a padding worry the user never had) and rung 2 (the gate is explained in the paragraph directly above, :261)

### app/compare/oddsjam-alternative/page.tsx

- `app/compare/oddsjam-alternative/page.tsx:71` — "Prices and descriptions reflect each vendor's public pages as of October 2026 and may have changed." — CUT (keep the "beezy.fyi pricing" link) — rung 2, restates the intro paragraph on the same page; the "may have changed" tail is also rung 3 hedging

### app/error.tsx

- `app/error.tsx:6` — "An error occurred. Please try again." — CUT — rung 2, restates the heading directly above it ("Something went wrong") and the button directly below it ("Try again")

### app/not-found.tsx, app/signup/page.tsx

- `app/not-found.tsx:9` — "The page you're looking for doesn't exist or has moved." — CUT — rung 2, the "404" numeral and the "Page not found" heading directly above it already say this; "Go home" is the action
- `app/signup/page.tsx:42` — "Paid access launches when systems clear the 200-bet gate." — CUT — rung 2, restates the paragraph directly above it ("Paid access opens once the first system clears a 200-bet validation gate") and the 200-Bet Gate Progress card directly below it, which shows the same fact as data

### components/landing/pricing.tsx

- `components/landing/pricing.tsx:176` — "Models enter paid mode after clearing the 200-bet gate. Projections and signals are in paper mode and not yet part of the public results." — CUT — rung 2, third statement of the gate/pre-launch fact on this one page; also an instance of pattern 1. The "Cancel anytime… not a sportsbook" paragraph below it stays

### components/layout/install-app-button.tsx

- `components/layout/install-app-button.tsx:137` — "Install beezy.fyi to your home screen or dock" — CUT (the title attribute; keep the button text and aria-label) — rung 2, tooltip restates the visible "Install App" button it sits on
- `components/layout/install-app-button.tsx:178` — "Add beezy.fyi to your home screen or dock for fast, full-screen odds scanning with zero browser chrome." — rewrite: "Add beezy.fyi to your home screen or dock." — rung 1/3, the trailing clause is promotional filler defending an install the user already chose

### components/picks/filter-bar.tsx

- `components/picks/filter-bar.tsx:205` — "Select only +EV alerts" — CUT (the title attribute; keep aria-label "Only +EV alerts" at :206) — rung 2, tooltip restates the "+EV alerts" row label and the ONLY button it sits on

### components/picks/sport-projections-board.tsx

- `components/picks/sport-projections-board.tsx:200` — "Model edge is the model's probability minus the market's fair probability: where the model disagrees. Price EV is the best price against the market's own fair probability: whether a book is actually off-market. A big edge with a negative EV means only the model likes the play. Rows with no line are projections only: prices have not posted." — CUT — rung 2, on sport-board pages this footer paragraph sits directly above EdgeEvLegend (`components/picks/sport-board-page.tsx:133`), which defines the same two terms in the same words; the column title tooltips at :177 and :183 also already carry both definitions. Keep the last sentence ("Rows with no line are projections only…") if it moves into the empty/status line; it is the only clause not duplicated on the page
- `components/picks/sport-projections-board.tsx:242` — "Unvalidated model output. Paper only, not in the public results." — CUT — rung 2, repeats, inside the row's own detail panel, the status already carried by the badge and title on that same row (pattern 1 instance)

Grouped-coverage note: `components/picks/picks-table.tsx`, `top-picks-table.tsx`, `sport-board-page.tsx`, `system-page.tsx`, `market-prices.tsx`, `system-methodology.tsx`, `systems-table.tsx`, `components/models/projection-model-detail.tsx`, and `components/landing/recent-picks-table.tsx` carry no standalone findings beyond patterns 1 and 2 above; in top-picks-table.tsx the concrete action is rewriting the :74 title to "Beezy Score {n}" (the ScoreLegend on the same page already carries "It is not a win probability"). Checked and passing on this surface: all 53 legal-page strings (consequence/scope copy), the About disambiguation paragraph (a real scope fact for a name-collision brand), the blocked page, model detail sub-captions that give formulas or units for bare values, and the named lib modules — their 8 inventory hits were extraction false positives (code/comments), and plans/tiers/site-config/model-specs/pick-systems strings are the pricing, footer, and methodology copy reviewed above.

### Articles — content/learn/*.md

- `content/learn/odds-boost-ev.md:40` — "Free money is rare in betting, and boosts are the closest thing." — CUT — promotional outcome promise; the surrounding disclaimer sentence stays
- `content/learn/odds-boost-ev.md:7` — "It is the single most dependable source of positive expected value available to a recreational bettor." — rewrite: "When the boosted price exceeds the market's fair price, the bet is +EV by construction." (the clause already in the same paragraph) — headline-grade superlative promising an outcome, in the article's intro
- No headline in any of the 12 articles promises a win/profit outcome; the odds-boost intro above is the only outcome-promising promotional copy found.

### [TREND-RULE] flags on this surface (9)

Trend/streak/recent-form language used as a selling point or pick rationale, separate from the ladder:

- `components/picks/sport-projections-board.tsx:158` — "Share of the last 5 and last 10 games that landed on the listed side of the line" (the board's "Form" column, L5/L10 hit share) — borderline: the tooltip is a neutral definition, but a hit-rate column headed "Form" functions as a recent-form rationale on the board itself, and the compare page sells beezy.fyi as projecting "instead of recent hit rate" (`app/compare/oddsjam-alternative/page.tsx:58`). Flagged for the contradiction; owner's call, not cut
- `components/picks/lambda-bar.tsx:82` — same string, same borderline call (duplicate component)
- `components/ui/edge-ev-legend.tsx:27` — "Form is the share of recent games that landed on the listed side of the line…" — same borderline call: definitional, but it canonises the Form column
- `content/learn/f5-betting-mlb.md:44` — "Recent form — last 5 starts matter more than season average" (repeated as a worked example at :101, "Scenario 3: Recent Form Divergence") — recent form stated as a decision rule, not a statistic
- `content/learn/mlb-strikeout-props-guide.md:55` — heading "Recent Form" with :56 "A pitcher's last 5 starts matter more than the season average. A guy with a 8.5 K/9 average but 11 K's in each of his last three starts is trending hot."; also :90 heading "Scenario 3: Recent Hot Streak", :92 "(trending hot)", :141 checklist "(recent form)" — streak language used as pick rationale throughout
- `content/learn/mlb-home-run-props.md:85` — "A batter with a hot streak (2+ home runs in last 5 games) is slightly more likely to continue." — streak-continuation claim; the "small effect (2–3% bump)" hedge prices the streak as signal rather than removing it from the rule
- `content/learn/nrfi-betting-strategy.md:133` — "His recent trend is better than season average. This matters. Weight recent form 2x in your analysis." — explicit instruction to weight recent form in pick selection
- `content/learn/what-is-nrfi-betting.md:46` — worked example whose rationale is "he's in a 2-for-25 slump" for betting NRFI at -110 — a slump used as the reason for the example bet
- `content/learn/machine-learning-sports-betting.md:50` — "Team win% after a loss (momentum is small but real)" — borderline: inside a list of micro-patterns a model can price, momentum asserted as a real effect rather than described as something others price

Checked and NOT violations, for the record: `content/learn/closing-line-value-clv.md:9` (explains posted "hot streaks" as variance; anti-streak methodology), `content/learn/machine-learning-sports-betting.md:46` ("Recent form (last 5 games)" listed as what the market prices; descriptive), `lib/model-specs.ts` "Recent Form (L14)" and `app/models/page.tsx` F5 "recent form" (named model inputs in methodology text), `content/learn/what-is-nrfi-betting.md` "Avoid the Traps" (advises rolling averages over last-start recency, the opposite of streak selling). Articles with no findings of any kind: closing-line-value-clv.md, how-to-remove-vig-odds.md, implied-probability-calculator.md, kelly-criterion-sports-betting.md, line-movement-sports-betting.md.

---

## The five highest-value cuts (coordinator's judgment)

1. **Kill the repeated unvalidated/paper disclaimer (grouped pattern 1, Surface 4).** One grouped CUT covering 11+ instances, sometimes two on a single screen as badge + title + footer. The fact is legitimate and survives once per surface; repeated everywhere, it stops reading as honesty and starts reading as the site apologizing on a loop, and it dilutes the one instance a user actually needs. Biggest copy reduction on the site for a single decision.
2. **Cut the footer paragraph at `components/picks/sport-projections-board.tsx:200`.** A full paragraph defining Model edge and Price EV, sitting directly above the legend that defines both terms in the same words, on a page whose column tooltips (:177, :183) carry the definitions a third time. The purest rung-2 failure at paragraph scale; only its last sentence earns a move into the status line.
3. **Strip the trend verdicts off the live product (`app/edge/edge-client.tsx:222`, `app/edge/cockpit.tsx:318`).** "Trending up / cooling off" appended to a hit count, and "are trending up / trending down" in the usage takeaway, are the only two places the shipped product itself breaks the standing no-trend-talk rule, and they sit exactly where a user is deciding. The counts carry the evidence; the verdict words are the violation.
4. **Cut the tooltip at `app/ev/games/game-detail.tsx:110`.** "Prices are market data; the model is an estimate with no tested edge." restates the chip it is attached to and adds only a defensive claim. It is the emblem of the EV surface's one real habit — an "(unvalidated)" / "not a signal" tag re-applied after copy that already did its job (same family at best-board.tsx:54, game-popup.tsx:193, ladder-chart.tsx:91, model-pane.tsx:126). Cutting the emblem and its family ends the pattern, not just the instance.
5. **Drop "; edit them" on all three calculators (`app/tools/boost-ev/page.tsx:42`, `app/tools/kelly-calculator/page.tsx:29`, `app/tools/odds-calculator/page.tsx:25`).** "Example values shown; edit them" is the skill's textbook permission slip: it instructs the user to do something the editable fields already invite, while the half that earns its place ("Example values shown", a scope fact) stays. One pattern, three pages, one-line fix each.

Runner-up: the "Form" column contradiction (Surface 4 trend-flags) is not a cut but a decision: the board sells a last-5/last-10 hit-rate column headed "Form" while the compare page sells beezy as projecting "instead of recent hit rate." One of those two positions has to give, and that call is Luc's, not the ladder's.

*End of review. Nothing has been applied to the site; all 24 CUTs and 30 rewrites are proposals awaiting Luc's approval. Per-surface working files: `~/workspace/beezy/clean-copy-work/findings-*.md`, inventories in the same directory.*
