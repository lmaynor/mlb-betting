# Clean-copy findings — public & shared surfaces (proposal only, no files edited)

Counts: reviewed 307 inventory strings (+ 12 articles in content/learn/*.md scanned for headline/intro/callout-style copy), CUTs 12, rewrites 5, passes 299, trend-flags 9

Notes on counting: passes = inventory strings not flagged (307 − 8 flagged inventory strings). CUT/rewrite totals also include a small number of adjacent strings found by opening the file around a flagged inventory line (marked †) and the article findings, which sit outside the 307. Grouped patterns are counted once as one entry, per the calibration instruction. Trend flags are separate: a flagged string is not also counted as a CUT/rewrite unless it independently fails the ladder. Methodology explanations (blend, de-vig, CLV, model vs market, verified ledger) were passed per calibration, including where they are long.

## Highest-value patterns (read these first)

1. The same "unvalidated / paper / not in the public results" disclaimer is restated in at least 9 places, sometimes twice on one screen (badge + title + footer note). The fact itself survives the ladder (it is a scope fact the user cannot see); the repetition is the finding. Keep the badge and one note per surface, cut the rest. Instances: components/landing/recent-picks-table.tsx:73, components/picks/picks-table.tsx:124, components/picks/top-picks-table.tsx:82, components/picks/top-picks-table.tsx:85, components/picks/sport-board-page.tsx:91, components/picks/sport-projections-board.tsx:242, components/picks/system-page.tsx:102, components/picks/market-prices.tsx:52, components/models/projection-model-detail.tsx:159, components/landing/pricing.tsx:176, app/models/page.tsx (Training Methodology, para 3).
2. The same "this number does not mean what you fear" disclaimer family repeats across surfaces: "It does not mean you make money" (components/ui/edge-ev-legend.tsx), "It is not a win probability" (components/ui/score-legend.tsx and again in a title at components/picks/top-picks-table.tsx:74), "it says nothing about beating a price" (components/picks/system-methodology.tsx:71 and components/models/projection-model-detail.tsx:132), "Accuracy of the projection, not edge against a price" (components/picks/systems-table.tsx:66), "It does not say the information is tradable" (components/picks/system-methodology.tsx:82). Keep one canonical instance in each legend; the scattered repeats are rung 3 (pre-empting a worry) / rung 2 (restating the legend on the same page).
3. The 200-bet gate / pre-launch fact is stated three times on the pricing page alone (header line, Launch waitlist card, footer note at components/landing/pricing.tsx:176), twice on the signup page, and again on About, the landing pricing summary, and Login. A plain scope fact survives; the on-page repetition does not.

## app/about/page.tsx

Passes: all 9 inventory strings. The disambiguation paragraph ("not affiliated with PicksBeezy, Breezy HR, beezy.net… not a sportsbook") is a real scope fact for a name-collision brand, rung 1 survives; the pre-launch line is counted in pattern 3 above, not cut here (About is a canonical home for it).

## app/blocked/page.tsx

Passes: 1/1. Scope fact plus what remains available plus what to do next — textbook survivor.

## app/cheat-sheet/cheat-sheet-client.tsx

- app/cheat-sheet/cheat-sheet-client.tsx:267 — "Every past day's plays with their results" — CUT — rung 2: title restates the link it sits on, whose visible text already reads "LAST N DAYS · W-L · +Xu · GRADED HISTORY →".
- app/cheat-sheet/cheat-sheet-client.tsx:264 † — "No cap and no filler: the number is whatever the gate lets through." — rewrite to nothing; keep only "{n} Official Play(s) today." — rung 3 (defends against a padding worry the user never had) and rung 2 (the gate is already explained in the paragraph directly above at line 261).

Passes: the rest, including the "What is this" gate explanation (calibration: methodology carries credibility here), the empty state at :310 (what a blank state means), and the Score legend (this card is a standalone share surface, so its legend is not a same-screen duplicate).

## app/compare/oddsjam-alternative/page.tsx

- app/compare/oddsjam-alternative/page.tsx:71 — "Prices and descriptions reflect each vendor's public pages as of October 2026 and may have changed." — CUT (keep the "beezy.fyi pricing" link) — rung 2: restates the intro paragraph on the same page ("read from those pages on October 24, 2026… prices change, so confirm current pricing with the vendor"); the "may have changed" tail is also rung 3 hedging.

Passes: the rest. Note the vs Props.cash framing ("beezy.fyi projects… instead of recent hit rate") is positioning, not a trend-rule violation — it argues against trend-based picking.

## app/dashboard/error.tsx (in inventory; outside the named surface list, flagged as supplied)

- app/dashboard/error.tsx:13 — "Failed to load this page. Data may be temporarily unavailable." — rewrite: "Failed to load this page." — rung 3: "may be temporarily unavailable" hedges about a failure mode the user cannot act on.

## app/dashboard/picks/page.tsx (in inventory; outside the named surface list)

Passes: all 8. The empty state at :74-75 ("No qualifying picks for today yet. / Model runs in Central Time after lineups post.") says what the blank means and when it changes — survives. "Today's Picks" as both StatCard label (:60) and heading (:68) is a label/heading pair, not a caption restating a label.

## app/error.tsx

- app/error.tsx:6 — "An error occurred. Please try again." — CUT — rung 2: restates the heading directly above it ("Something went wrong") and the button directly below it ("Try again"). Heading + button carry the whole state.

## app/learn/page.tsx

Passes: 1/1. "Data-driven betting education. No gut-feel advice." is a positioning headline, not a caption.

## app/legal/* (privacy, refunds, responsible-gambling, terms)

Passes: all 53 inventory strings across the four legal pages. Legal copy is consequence/scope copy the user cannot infer; the refund and responsible-gambling statements in particular survive rung 1. The repeated "Cancel anytime in 1 click" claim is consistent between refunds:10 and pricing, and is a real consequence at the moment of choosing — not flagged.

## app/login/page.tsx, app/signup/page.tsx, app/not-found.tsx

- app/not-found.tsx:9 — "The page you're looking for doesn't exist or has moved." — CUT — rung 2: the "404" numeral and the "Page not found" heading directly above it already say this; "Go home" is the action.
- app/signup/page.tsx:42 † — "Paid access launches when systems clear the 200-bet gate." — CUT — rung 2: restates the paragraph directly above it ("Paid access opens once the first system clears a 200-bet validation gate") and the 200-Bet Gate Progress card directly below it, which shows the same fact as data.

Passes: login page including its pre-launch box (scope fact at the sign-in moment: paid plans are not open, content is free to read — survives rung 1).

## app/models/page.tsx

Passes: all 16 inventory strings, including Training Methodology (calibration pass) and "Data gap: not projected yet." (status fact replacing a description). The F5 card description's "recent form" is a named model input in methodology text — not a trend-rule violation; see the borderline note under Articles.

## app/models/[slug]/page.tsx

Passes: all 14. Sub-captions checked in context and kept: "W / (W+L)" (formula for a bare %), "Settled bets" under Sample Size (unit for a bare number), "Model vs implied" under Avg Edge (defines the %), "Well-calibrated: bar width should match bucket label" (how to read a chart whose direction is not inferable).

## components/landing/*

- components/landing/pricing.tsx:176 † — "Models enter paid mode after clearing the 200-bet gate. Projections and signals are in paper mode and not yet part of the public results." — CUT — rung 2: third statement of the gate/pre-launch fact on this one page (header line and Launch waitlist card above it already carry it); also an instance of pattern 1. The "Cancel anytime… not a sportsbook" paragraph below it stays (legal footer for the page).

Passes: hero (including "Verified public ledger · 1/4 Kelly sizing · From $19/mo" — scope/scale facts), how-it-works (step 03 "We never take or hold wagers" is the one plain-language home for that fact outside legal — kept), command-center empty state (blank-state meaning + when it fills), hero-perf-card "(1/4 Kelly)" (scale on a bare curve), pricing-summary pre-launch line (landing is a canonical home; the repetition finding is counted once at pricing.tsx:176).

## components/layout/*

- components/layout/install-app-button.tsx:137 — "Install beezy.fyi to your home screen or dock" — CUT (the title attribute; keep the button text and aria-label) — rung 2: tooltip restates the visible "Install App" button it sits on.
- components/layout/install-app-button.tsx:178 † — "Add beezy.fyi to your home screen or dock for fast, full-screen odds scanning with zero browser chrome." — rewrite: "Add beezy.fyi to your home screen or dock." — rung 1/3: the trailing clause is promotional filler defending an install the user already chose to click.

Passes: nav, footer, live-ticker, remaining install aria-labels (the modal at :163 has both aria-labelledby and aria-label "Install beezy.fyi" — redundant attributes, but that is markup, not copy; noted only).

## components/models/projection-model-detail.tsx

Covered by patterns 1 and 2 (the :132 "says nothing about beating a price" clause and the :159 "Record… Paper mode." paragraph are instances; keep this page's StatBlock subs, which are units/definitions). No standalone CUT beyond the grouped entries.

## components/picks/filter-bar.tsx

- components/picks/filter-bar.tsx:205 — "Select only +EV alerts" — CUT (the title attribute; keep aria-label "Only +EV alerts" at :206) — rung 2: tooltip restates the "+EV alerts" row label and the ONLY button it sits on.

Passes: search placeholder/aria pairs (the desktop field has no visible label, so the placeholder is the label), "Choose your books on the Odds Terminal first." (shown only in the MY-books-with-none-set state: what to do next — survives), "Sort by" (label for a bare control group).

## components/picks/market-prices.tsx

Passes as the canonical instance for its section: the "Preview." note at :52 states scope (prices beating consensus; not yet tracked) once, where the rows it describes appear. Empty state at :56 survives (what the blank means + when rows appear + a CTA).

## components/picks/picks-table.tsx, top-picks-table.tsx, sport-board-page.tsx

Covered by pattern 1 (UNVALIDATED · PAPER / SHADOW · CALIBRATING badges and their long defensive titles at picks-table.tsx:124, top-picks-table.tsx:82, top-picks-table.tsx:85, sport-board-page.tsx:91) and pattern 2 (top-picks-table.tsx:74 title clause "Not a win probability." — rewrite that title to "Beezy Score {n}"; the ScoreLegend on the same /picks page already carries the sentence). No standalone CUTs beyond the grouped entries, except:

## components/picks/sport-projections-board.tsx

- components/picks/sport-projections-board.tsx:200 — "Model edge is the model's probability minus the market's fair probability: where the model disagrees. Price EV is the best price against the market's own fair probability: whether a book is actually off-market. A big edge with a negative EV means only the model likes the play. Rows with no line are projections only: prices have not posted." — CUT — rung 2: on sport-board pages this footer paragraph sits directly above EdgeEvLegend (sport-board-page.tsx:133), which defines the same two terms in the same words; the column title tooltips at :177 and :183 also already carry both definitions. Keep the last sentence ("Rows with no line are projections only…") if it moves into the empty/status line — it is the only clause not duplicated on the page.
- components/picks/sport-projections-board.tsx:242 — "Unvalidated model output. Paper only, not in the public results." — CUT — rung 2: repeats, inside the row's own detail panel, the status already carried by the badge and title on that same row (pattern 1 instance, counted here).

Passes: the remaining tooltips, checked against their values — :136 (defines an ambiguous % beside the projection), :162 (defines L10 avg / szn), :177 and :183 (the "not the model's" clause in :183 is a real distinction between two adjacent columns), :122 "The feed does not name this player's team" (explains a visible anomaly in the Team column — the user can see matchup-instead-of-team and would wonder why).

## components/picks/system-methodology.tsx, systems-table.tsx

Covered by pattern 2: system-methodology.tsx:71 and systems-table.tsx:66 carry repeat instances of the "not edge against a price" clause (grouped CUT above). The BLEND c title at system-methodology.tsx:82 ("It does not say the information is tradable") is the last instance of that family — borderline, kept in the group count only, because on this component it is the sole statement of the blend-vs-tradable distinction. All other titles here define genuinely ambiguous headers (MAE pairs, CRPS, blend) and pass under calibration.

## components/ui/*

- edge-ev-legend.tsx and score-legend.tsx are the canonical homes for patterns 1/2 language and otherwise pass in full: the definitions, the Score weights, and the score-legend sample disclosure ("On 7,259 graded +EV alerts… cut points were set on that same sample, so expect them to shrink") are credibility-carrying methodology for this audience, not hedges to cut.
- Passes: bankroll-input (placeholder "1000" is format on a bare field; both error strings are actionable), waitlist-form (placeholder is format; aria-label is the field's only label), lock-glyph / mobile-sheet / sport-assets aria-labels, league-filter, tool-header.

## lib/* (model-specs, prop-model-specs, plans, tiers, site-config, pick-systems, articles-static)

The 8 inventory hits in lib/ are extraction false positives (code and comments, e.g. lib/tokens.ts:318, lib/access.ts:45) — not rendered strings, counted as passes. The named copy-bearing modules were read directly: plans/tiers/site-config strings render as the pricing and footer copy already reviewed above; model-specs and pick-systems feature names and descriptions are methodology text and pass under calibration, including "Recent Form (L14)" as a named model input (a feature, not a selling claim). articles-static.ts mirrors the .md files reviewed below; fix articles in the .md sources.

## Articles — content/learn/*.md (headings, intros, callout-style strings only)

- content/learn/odds-boost-ev.md:40 — "Free money is rare in betting, and boosts are the closest thing." — CUT — promotional outcome promise; the surrounding disclaimer sentence stays.
- content/learn/odds-boost-ev.md:7 — "It is the single most dependable source of positive expected value available to a recreational bettor." — rewrite: "When the boosted price exceeds the market's fair price, the bet is +EV by construction." (the clause already in the same paragraph) — headline-grade superlative promising an outcome, in the article's intro.
- content/learn/odds-boost-ev.md:25 — "This is why sharp bettors max out every qualifying boost they see" — passes as math explanation in context (the +30% worked example), noted only; "Always max the stake cap" in Rules of thumb is prescriptive advice inside editorial body prose, outside this pass's scope.

[TREND-RULE] flags (trend/streak/recent-form used as a selling point or pick rationale):

- [TREND-RULE] components/picks/sport-projections-board.tsx:158 — "Share of the last 5 and last 10 games that landed on the listed side of the line" (the board's "Form" column, L5/L10 hit share) — borderline: the tooltip itself is a neutral definition, but a hit-rate-over-last-5/10 column headed "Form" functions as a recent-form rationale on the board itself — and the compare page (app/compare/oddsjam-alternative/page.tsx:58) sells beezy.fyi as projecting "instead of recent hit rate." Owner's call; flagged for the contradiction, not cut.
- [TREND-RULE] components/picks/lambda-bar.tsx:82 — "Share of the last 5 and 10 games that landed on the listed side of the line" — same string, same borderline call as above (duplicate component).
- [TREND-RULE] components/ui/edge-ev-legend.tsx:27 — "Form is the share of recent games that landed on the listed side of the line…" — same borderline call: definitional, but it canonises the Form column.
- [TREND-RULE] content/learn/f5-betting-mlb.md:44 — "Recent form — last 5 starts matter more than season average" (repeated as a worked example at :101, "Scenario 3: Recent Form Divergence") — recent form stated as a decision rule, not a statistic.
- [TREND-RULE] content/learn/mlb-strikeout-props-guide.md:55 — heading "Recent Form" with :56 "A pitcher's last 5 starts matter more than the season average. A guy with a 8.5 K/9 average but 11 K's in each of his last three starts is trending hot."; also :90 heading "Scenario 3: Recent Hot Streak", :92 "(trending hot)", :141 checklist "(recent form)" — streak language used as pick rationale throughout.
- [TREND-RULE] content/learn/mlb-home-run-props.md:85 — "A batter with a hot streak (2+ home runs in last 5 games) is slightly more likely to continue." — streak-continuation claim; the "small effect (2–3% bump)" hedge does not remove it from the rule, it prices the streak as signal.
- [TREND-RULE] content/learn/nrfi-betting-strategy.md:133 — "His recent trend is better than season average. This matters. Weight recent form 2x in your analysis." — explicit instruction to weight recent form in pick selection.
- [TREND-RULE] content/learn/what-is-nrfi-betting.md:46 — worked example whose rationale is "he's in a 2-for-25 slump" for betting NRFI at -110 — a slump used as the reason for the example bet.
- [TREND-RULE] content/learn/machine-learning-sports-betting.md:50 — "Team win% after a loss (momentum is small but real)" — borderline: inside a list of micro-patterns a model can price, momentum is asserted as a real effect; flagged because it endorses the effect rather than describing that others price it.

Checked and NOT trend-rule violations (borderline calls, for the record): content/learn/closing-line-value-clv.md:9 ("Most 'hot streaks' you see posted online are exactly this" — the article explains streaks as variance; anti-streak methodology), content/learn/machine-learning-sports-betting.md:46 ("Recent form (last 5 games)" in a list of what the market/books price — descriptive), lib/model-specs.ts "Recent Form (L14)" feature name and app/models/page.tsx F5 "recent form" (named model inputs in methodology text), content/learn/what-is-nrfi-betting.md "Avoid the Traps" (advises rolling averages over last-start recency — the opposite of streak selling).

Articles with no findings: closing-line-value-clv.md, how-to-remove-vig-odds.md, implied-probability-calculator.md, kelly-criterion-sports-betting.md, line-movement-sports-betting.md, nrfi-betting-strategy.md (trend flag above only), what-is-nrfi-betting.md (trend flag above only). No headline in any of the 12 promises a win/profit outcome; the odds-boost intro above is the only outcome-promising promotional copy found.
