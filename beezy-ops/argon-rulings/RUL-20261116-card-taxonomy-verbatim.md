Per-Family Card Rulings
A. Main-Line Player Props (NBA, NHL, NFL Count & Yardage)

Ruling: Confirm PropCard (IA-08) as the canonical base grammar (PropCardShell), with two bounded alignment fixes so it matches Stage S4/S5/S6 contracts [cite: 1, 4, 6]:

1. Factual Pipeline/Source Tag in Header: Every card carries its origin/status pill (MODEL PROJECTION, CANDIDATE · CONFLUENCE, or OFFICIAL PLAY), using numeric Beezy Score rather than retired tier words (STRONG, LEAN, WATCH) [cite: 1, 4].

2. Dispersion & Cutoff Guard on Action Badges: Highlighted Net EV % action styling requires disp <= 0.06 (once disp is wired into the served row payload per Q5c) and mins_to_start >= 30 (or pre-commence > 0 with stale warning when quote age > 30m) [cite: 2, 4].

Fields: Matchup + kickoff time, player name + headshot (grey-silhouette fallback) [cite: 19], team logo [cite: 19], market + line (Over 24.5 Points), hero best live price + book logo [cite: 19], muted fair price beneath (Fair -108), blended probability (Blended 54.2%), Net EV % badge (+4.1% Net EV), source/pipeline tag, and footer with projection (Proj 26.4) and engine (hierarchical / daily_projections) [cite: 7]. Zero L5/L10 hit-rate, streak, or recent-form text anywhere.

Evidence Element: 80% Model Distribution Strip (P10 / Line / Proj / P90 markers on a horizontal range track).

Admission Gate: Priced on board, n_books >= 3 (board display floor; n_books >= 4 + disp <= 0.06 required for Confluence/Official promotion) [cite: 4, 8], Net EV > 0 OR Beezy Score >= 35, valid [P10, P90] projection range, and commence_ts > now [cite: 2].

Default Sort: Net EV % descending (tie-break: Beezy Score descending, then kickoff time soonest).

Tap Action: Opens the Cockpit Inspector (full-screen sheet below 960px, sticky right rail at >= 960px, or deep-links to /edge?sport=<league>&prop=<row_id>) [cite: 1, 6, 19], which exposes the inline LadderCard expansion when alt rungs exist [cite: 2, 4].

B. Alt Ladders (rec_yds, rush_yds, pass_yds, receptions, pass_tds)

Ruling: Keep LadderCard as its own grouped (game, player, stat) variant. Do not fold rungs into PropCard's 80% projection strip, and do not explode ladders into one card per rung [cite: 2].

Why: Exploding 15–24 rungs per player floods mobile feeds with redundant cards [cite: 2]. Conversely, PropCard represents a model projection range (P10..P90), whereas LadderCard is governed by exact-rung multi-book consensus (n_two_sided_ref_books >= 4 at that exact line, disp <= 0.06, Rung Vig: X.X%, quote lag, and stale-opener detection) [cite: 2]. Attaching rungs onto a standalone projection strip violates the Nov 11/12 rulings against anchoring alt rungs without 4 exact reference books [cite: 2].

Rung Presentation:

Grouped at (game, player, stat) with interactive rung selector pills in ascending line order (39.5, 49.5, 59.5...), defaulting to the highest-EV qualifying rung [cite: 2].

Main-line movement anchor in subheader (Main: Open 58.5 -> Now 64.5 (+6.0)), mandatory because 83%–94% of off-main deviations >= 3pp are unmoved openers [cite: 2].

Placeholder caps (<= -5000 or >= +10000, e.g., -99900, +15000) excluded from the pill strip (+N extreme tail caps hidden) [cite: 2]; consecutive identical-price plateau rungs shown with a Flat rung tag [cite: 2].

Evidence Element (Dynamic by Stat Category):

Continuous yardage (rec_yds, rush_yds, pass_yds): Survival probability strip (P(Over) across rungs) drawn strictly within [speak_lo, speak_hi] and <= 1.5 model SDs, paired with horizontal per-book comparison bars for the selected rung and mandatory Rung Vig: X.X% pill [cite: 2].

Discrete counts (receptions, pass_tds): Discrete integer step strip (no smooth continuous curve, avoiding ~5pp integer quantization noise) paired with horizontal per-book comparison bars for the selected rung [cite: 2].

Admission Gate & 'All Ladders (Research)' Toggle:

Action-grade default feed (/ev?view=longshots default): VERIFIED DISLOCATION only — at least one rung has n_two_sided_ref_books >= 4 at that exact line, disp <= 0.06, fresh consensus (<= 30m board / <= 15m live, target lag <= 30m), not flagged as Unmoved since open, not a placeholder cap, and Net EV clears the market noise floor (>= +2.5% yards, >= +5.0% counts) [cite: 2].

How 'All Ladders (Research)' survives: Lives inside /ev?view=longshots as a two-state toggle (Verified Dislocations (Default) | All Ladders (Research)) alongside Two-Sided Curves | One-Sided Milestones [cite: 2, 4]. Enabling it widens past the VERIFIED DISLOCATION gate to render MARKET LADDER cards (2–3 two-sided books, or Novig deep two-sided ladders badged Novig Exchange Shape · Uncorroborated (N ref books)), displaying raw prices, Rung Vig: X.X%, and peer payout bars (+% vs Mkt) with zero Net EV % or Edge claims [cite: 2].

Inline Inspector (/ev inspect sheet & /edge Inspector): No dislocation gate required — opens that player's full ladder in MARKET LADDER state whenever >= 2 rungs exist, suppressing EV/Edge claims on any rung with < 4 two-sided ref books (N/4 ref books · Prices only) [cite: 2, 4].

Default Sort: Ascending rung order inside each card (39.5, 49.5, 59.5) [cite: 2]; across feed, VERIFIED DISLOCATION pinned first sorted by Net EV % descending (within soonest kickoff window), followed by MARKET LADDER cards sorted by two-sided book count descending [cite: 2].

Tap Action: Tapping a rung pill switches the active rung's book bars and vig readout in place; tapping the card header in /ev?view=longshots opens the /edge Inspector sheet for that player-market [cite: 2, 4].

C. Consensus Outliers (Market Outliers on /ev + RES-10/11 Pops)

Ruling: Keep OutlierCard as a distinct variant sharing the IA-08 PropCardShell frame, rather than folding it into PropCard. An outlier signal exists purely on cross-book price dislocation without requiring a model [P10, P90] projection range [cite: 4]; forcing it into PropCard would leave a blank projection strip on every MARKET SWEEP row [cite: 1, 4].

Fields:

Header: Matchup + kickoff, player name + headshot (grey-silhouette fallback) [cite: 19], team logo [cite: 19], prop line (with [ALT] tag where applicable) [cite: 2], and mandatory shadow badge (MARKET SWEEP · FORWARD SHADOW) [cite: 1, 9].

Hero: One big Outlier Price (+145) + book logo [cite: 2, 19], paired with muted Leave-Out Consensus Fair (Cons Fair +118 / 45.9%) beneath [cite: 2].

Telemetry badges: Dislocation badge (+11.4% vs Mkt payout premium, plus +% vs Cons when n >= 4 & disp <= 0.06), Quote Age pill (Updated 4m ago or amber +38m behind mkt), and Snapshot Persistence pill (Persisted · 2+ snapshots vs 1st sighting).

Footer: N ref books · Disp 0.032 and ungraded shadow notice [cite: 2, 4].

Evidence Element: Per-book horizontal payout comparison bars (BookComparisonBars from computeOutliers) anchored with a vertical marker at leave-one-out Consensus Fair, showing every book's price, quote lag, and outlier spread [cite: 2].

Pre-Dec 13 Labeling Rules (Shadow / Forward-Confirmation Governance):

Consensus/distribution pops remain in Stage 2 forward shadow through Dec 13, 2026 (N >= 400 settled shadow triggers, R_ret >= 0.50, ROI >= +1.5%) [cite: 9].

MAY claim before Dec 13: Raw book prices, leave-one-out consensus fair (n >= 4 books), payout premium (+% vs Mkt), net price-vs-consensus spread (+% vs Cons), quote age/lag, and snapshot persistence count [cite: 2, 9].

MUST NEVER claim before Dec 13: Never label as OFFICIAL PLAY, PICK, RECOMMENDED, MISPRICED, or VERIFIED EDGE; never attach Kelly stake sizing or a Daily Card badge; always display FORWARD SHADOW · UNGRADED [cite: 1, 2, 4, 9].

Admission Gate: Leave-self-out n_books >= 4 [cite: 2, 4], disp <= 0.06 (<= 0.045 when n_books == 4) [cite: 4, 6], target quote age <= 30 min (hard drop if lag > 120 min or commence_ts <= now) [cite: 2], not flagged Unmoved since open after a main-line move >= 1.5 stat units [cite: 2], and payout premium >= +8.0% over peer decimal average and >= +3.0% over runner-up (or net edge vs consensus >= +3.0% capped at <= +10.0% phantom-longshot guard) [cite: 2, 8].

Default Sort: Net price-vs-consensus spread (+% vs Cons) descending, ranking persisted (2+ snapshots) rows above first sightings.

Tap Action: Opens the /edge Cockpit Inspector for that (sport, player, stat, line) row [cite: 1, 6, 19].

D. Milestones (Binary Over-Threshold Markets, e.g., 5+ SOG, 30+ Points, 100+ Rush Yds)

Ruling: Conditional split by ladder depth — never a standalone fourth card design:

Multi-Rung Threshold Ladders (3+ / 4+ / 5+ / 6+ SOG, 25+ / 30+ / 35+ Pts, 60+ / 80+ / 100+ Yds): CARD (LadderCard Category 1 or Category 2) [cite: 2, 17]. Integer milestones (5+ SOG, 30+ Points) are mathematically identical to Over 4.5 and Over 29.5 and render as discrete threshold pills inside LadderCard [cite: 2, 17, 20]. Do not put a 30+ Points tick onto a player's main-line PropCard (P10..P90), which would duplicate cards on the board and invite proportional de-vig tail inflation [cite: 8, 13].

Standalone Single-Threshold / One-Sided Milestones (e.g., 2+ TDs or isolated 5+ SOG with < 2 rungs and < 4 two-sided books): NO CARD on main Projections / +EV Scanner boards; accessible only in /ev?view=longshots under One-Sided Milestones (LadderCard Category 3 raw price directory) [cite: 2].

Fields (Multi-Rung in LadderCard): Matchup + kickoff, player + headshot [cite: 19], main-line anchor (Main: 3.5 -> 3.5), threshold pills (3+, 4+, 5+, 6+), hero best price (+240), Rung Vig: X.X%, and VERIFIED DISLOCATION or MARKET LADDER state tag [cite: 2].

Evidence Element: Discrete integer step strip (counts) or survival probability strip within [speak_lo, speak_hi] (yards) + horizontal per-book comparison bars for the selected threshold [cite: 2].

Admission Gate: For VERIFIED DISLOCATION action badge: n_two_sided_ref_books >= 4 at that exact threshold (Over 4.5 / 5+), disp <= 0.06, fresh quotes (<= 30m), and Net EV >= +5.0% (counts) or >= +2.5% (yards) [cite: 2].

Default Sort: Ascending threshold order within card (3+, 4+, 5+); VERIFIED DISLOCATION pinned first across cards, then two-sided book count descending [cite: 2].

Tap Action: Switches active threshold rung in place; header tap opens /edge Inspector [cite: 2, 4].

E. Anytime Scorer and First Scorer (NFL Anytime/First TD, NHL Anytime/First Goal, NBA First Basket)

Ruling:

First Scorer: NO CARD (fenced out to backend accrual research). Zero two-sided books, extreme tail variance, and unvalidated pricing make any card presentation pure lottery noise [cite: 2, 8].

Anytime Scorer: NO CARD on main Projections / +EV Scanner boards; conditional 1-Sided Directory Card (OutlierCard / LadderCard Cat-3 stripped mode) ONLY inside /ev?view=longshots (One-Sided Milestones segment) and /edge when >= 4 books quote the player.

Why no probability bar against fair: anytime_td has 0.0% two-sided quotes across all 27,170 banked rows [cite: 2], and NHL goals (o0.5) carries c = +0.03 (zero validated board signal) [cite: 7]. Without two-sided quotes, two-way vig cannot be removed (1-Sided · Overround Unremovable), so rendering a fair-probability bar would display fabricated fair odds [cite: 2].

Fields (Anytime Scorer directory card only): Matchup + kickoff, player + headshot [cite: 19], team logo [cite: 19], market label (Anytime TD / Anytime Goal), [1-SIDED · FORWARD CONFIRMATION] badge, hero best price (+165), raw unadjusted implied probability (37.7% implied · vig included), and Market avg · N books [cite: 2].

Evidence Element: Cross-book raw payout bars only (BookComparisonBars showing raw American odds across books, with no fair-value line, no distribution strip, and no Net EV % badge) [cite: 2].

Pre-Confirmation Labeling Rules:

MAY claim: Best book price, cross-book payout spread (+% vs Mkt when n_books >= 4, >= +8.0% over peer avg, and >= +3.0% over runner-up), raw unadjusted implied probability (1 / decimal), and quote freshness [cite: 2].

MUST NEVER claim: Fair Odds, Model Prob, Net EV %, Edge %, Official Play, or Pick [cite: 1, 2]. Must carry 1-SIDED · FORWARD CONFIRMATION (NO FAIR) [cite: 2].

Admission Gate: n_books >= 4 quoting the exact player anytime scorer market, commence_ts > now, quote age <= 30 min, and price < +10000 [cite: 2].

Default Sort: Payout premium (+% vs Mkt) descending, then kickoff time soonest [cite: 2].

Tap Action: Expands full book list in place or opens /edge Inspector in read-only price-comparison mode.

F. Game Lines (Moneyline, Spread / Puck Line / Run Line, Game Totals)

Ruling: NO CARD in the player-prop card system. Confirm fenced inside /ev/games (Game Lines tab) using its dedicated institutional table + Game Deep-Dive Drawer [cite: 4, 7].

Why: Game lines are a closed two-instrument null on the prop engine (no player entity or headshot, and standalone game lines never validated as a prop-card lane), and /ev/games already owns the Game Deep-Dive Drawer (5-cell KPI strip, Model Drivers strip, interactive Moneyline/Spread/Total ladder chart, and Multi-Book Bullet Matrix) [cite: 4, 7]. Even below 900px on mobile, /ev/games renders a compact matchup row opening the Game Deep-Dive Drawer—never PropCard, OutlierCard, or LadderCard [cite: 4, 7, 19].

Fields / Evidence / Gate / Sort / Tap (on /ev/games): [logo] AWY @ [logo] HOM matchup token [cite: 19], kickoff time, Moneyline | Spread | Total switcher, consensus line, best price, model margin/total (Model margin: FLA -1.3 | Total: 6.2), commence_ts > now with max_staleness_sec = 1500s [cite: 7, 15], sorted by kickoff time ascending; tap opens the Game Deep-Dive Drawer (never /edge) [cite: 1, 7].

G. Residual / Unlisted Markets We Serve (Named & Ruled)

G1. MLB Scored Model-Board Props (K, Outs, ER, TB, Hits) & MLB Game Derivatives (NRFI, F5) [cite: 1, 14]:

MLB Props (K, Outs, ER, TB, Hits): PropCard (IA-08 Base Shell) once the Cockpit Schema Merge lands (loadCockpit currently excludes unmerged MLB model-board rows so /edge?sport=mlb&prop=<row_id> does not break) [cite: 1]. MLB HR and SB follow Family E (1-Sided Directory if >= 4 books; NO CARD on main board) [cite: 2, 14]; NRFI and F5 follow Family F (/ev/games only) [cite: 4, 14].

G2. NBA Combo Props (PRA, PR, PA, RA), NHL Saves, & Unvalidated c = 0 Stats [cite: 7, 8, 14]:

NBA Combos (PRA, PR, PA, RA): PropCard (IA-08 Base Shell) — already in the priced projection feed with [P10, P90]; build now.

NHL Saves: PropCard (IA-08 Base Shell) with a mandatory CANDIDATE · SAVES GATE (DEC 21) badge until the Dec 21 saves judgment clears (). Because `NHL Saves` signals lock intraday and vanish by final board state (), cards must display Quote ts and drop immediately on goalie-scratch or commence_ts <= now [cite: 2, 8].

Unvalidated c = 0 or unpriced stats (NHL Skater Points/Assists/Goals/Blocked Shots, NFL Interceptions/Kicking Points, NBA Steals/Blocks lacking [P10, P90]): NO CARD — remain strictly inside /ev/projections league census table [cite: 4, 7, 8].

G3. Arbitrage, Middles, & SGP Proxies [cite: 1, 2, 4]:

SGP Proxies: NO CARD / never — removed from UI/modes in Stage S5 (PR #273) [cite: 1].

Arbitrage & Middles (/ev?view=arb, /ev?view=middles): Keep existing compact two-book pair row (Book A Over + Book B Under, Arb % / middle width, both quotes <= 15m old, commence_ts > now) inside /ev modes; never render as PropCard or OutlierCard.

G4. Period / Quarter / Half Props (1Q, 1H, 2H, 3Q, 4Q, Drive, Inning):

NO CARD / never — quarantined from full-game ladders and boards per DEC-05 to prevent scope corruption [cite: 5].

Component Sharing: IA-08 Shell vs. Dedicated Components

Shared IA-08 Base Shell (PropCardShell) + Shared BookComparisonBars Primitive:

PropCard (Families A, G1 post-merge, G2 priced combos & NHL Saves): Uses PropCardShell + DistributionStrip80 (P10 / Line / Proj / P90) + Net EV % badge. (Already built in IA-08.)

OutlierCard (Family C Consensus Outliers & Family E Anytime Scorer 1-Sided Directory): Refactored to wrap PropCardShell + BookComparisonBars + DislocationBadge (+% vs Mkt / +% vs Cons) + PersistenceBadge (Persisted · 2+), omitting DistributionStrip80. (Presentation-only refactor of existing OutlierCard onto PropCardShell.)

Dedicated Multi-Rung Component:

LadderCard (Family B Alt Ladders & Family D Multi-Rung Milestones): Built Nov 13 [cite: 2]. Reuses Headshot, BookLogo, and BookComparisonBars, but keeps its own LadderCard body (MainLineAnchor + interactive RungPillStrip + SurvivalCurveStrip [yards] / DiscreteStepStrip [counts] + RungVigBadge) because it aggregates an entire ladder per (game, player, stat) rather than a single line [cite: 2].

Fenced Out (NO CARD):

Family E First Scorer, Family F Game Lines (/ev/games uses its own Game Deep-Dive Drawer [cite: 7]), Family G2 c = 0 unvalidated props (/ev/projections table only [cite: 4]), Family G3 SGP Proxies (deleted [cite: 1]), and Family G4 Period/Half props (quarantined ``).

Card System Taxonomy Table

| Market Family | Card Variant | Evidence Element | Admission Gate | Default Sort | Tap Action | Status |
|---|---|---|---|---|---|---|
| A. Main-line player props (NBA/NHL/NFL count & yardage) | PropCard (IA-08 base shell) [cite: 1] | 80% model distribution strip (P10 / Line / Proj / P90) | Priced, n_books >= 3 (>= 4 + disp <= 0.06 for Confluence/Official), Net EV > 0 or Score >= 35, valid [P10, P90], commence_ts > now [cite: 2, 4, 8] | Net EV % desc (tie-break: Beezy Score desc) [cite: 1] | Opens /edge Cockpit Inspector (sheet on mobile, sticky rail on desktop) [cite: 1, 6, 19] | Build now (shipped; minor badge/disp polish) |
| B. Alt ladders (rec_yds, rush_yds, pass_yds, receptions, pass_tds) | LadderCard (grouped (game, player, stat)) [cite: 2] | Survival P(Over) curve within [speak_lo, speak_hi] (yards) or discrete step strip (counts) + per-book bars + Rung Vig [cite: 2] | Default feed: >= 1 rung with n_two_sided_ref >= 4, disp <= 0.06, fresh (<= 30m), not Unmoved since open, Net EV >= +2.5% (yds) / +5.0% (counts). Research toggle widens to >= 2 books (prices only) [cite: 2] | Ascending rungs inside card; VERIFIED DISLOCATION pinned first by Net EV % desc, then 2-sided books desc [cite: 2] | Rung pill updates book bars in place; card header opens /edge Inspector [cite: 2, 4] | Build now (shipped Nov 13; wire disp & stale-opener pills) |
| C. Consensus outliers (/ev Outliers + RES-10/11 pops) | OutlierCard (IA-08 PropCardShell + book bars) [cite: 2] | Per-book horizontal payout bars anchored at leave-out Consensus Fair + quote-age & persistence pills [cite: 2, 9] | Leave-out n_books >= 4, disp <= 0.06 (<= 0.045 at n = 4), quote age <= 30m, not Unmoved since open, payout premium >= +8.0% vs peer avg (>= +3.0% vs 2nd) or 3%–10% net edge [cite: 2, 4, 6, 8] | +% vs Cons desc, persisted (2+ snapshots) pinned above 1st sightings | Opens /edge Cockpit Inspector for that prop [cite: 1, 6, 19] | Build now (shadow-labeled); after Dec 13, 2026 to graduate out of FORWARD SHADOW [cite: 9] |
| D1. Multi-rung milestones (5+ SOG, 30+ Pts, 100+ Yds) | LadderCard (Cat-1 yards / Cat-2 counts) [cite: 2, 17] | Discrete integer step strip or survival curve + per-book bars + Rung Vig [cite: 2] | Same exact-rung 4-book two-sided gate as Family B (N+ mapped deterministically to Over N - 0.5) [cite: 2, 20] | Ascending thresholds inside card; VERIFIED DISLOCATION first [cite: 2] | Switches active threshold rung in place; header opens /edge Inspector [cite: 2, 4] | Build now (covered by LadderCard) |
| D2. Standalone 1-sided milestones (2+ TDs, isolated 5+ SOG) | NO CARD on main boards (LadderCard Cat-3 directory in /ev?view=longshots only) [cite: 2] | Cross-book raw payout bars only (zero fair odds, zero curve, zero EV) [cite: 2] | >= 2 books quoting exact milestone (+% vs Mkt badge only if >= 4 books & >= +8.0%), commence_ts > now [cite: 2] | +% vs Mkt desc, then kickoff time asc [cite: 2] | Expands book prices in place | Build now (directory-only) |
| E1. Anytime scorer (NFL Anytime TD, NHL Anytime Goal) | NO CARD on main boards (OutlierCard / LadderCard Cat-3 1-sided directory in /ev?view=longshots only) [cite: 2] | Cross-book raw payout bars + raw implied % (vig included, zero fair bar) [cite: 2] | n_books >= 4 quoting exact anytime scorer, quote age <= 30m, price < +10000, commence_ts > now [cite: 2] | +% vs Mkt desc, then kickoff time asc [cite: 2] | Expands book prices in place / read-only /edge sheet | Build now (1-sided directory only; EV claims gated on forward confirmation) |
| E2. First scorer (First TD / Goal / Basket) | NO CARD | None (backend accrual research only) | Blocked from UI cards | N/A | N/A | Never (until research graduates) |
| F. Game lines (ML, Spread/Puck/Run Line, Totals) | NO CARD (fenced into /ev/games Game Deep-Dive Drawer) [cite: 4, 7] | None in card system (/ev/games uses interactive line chart + bullet matrix) [cite: 7] | Active pre-game matchup (commence_ts > now, staleness <= 1500s) on /ev/games [cite: 15] | Kickoff time asc [cite: 2] | Opens Game Deep-Dive Drawer on /ev/games (never /edge) [cite: 1, 7] | Never in prop card system |
| G1. MLB scored model-board props (K, Outs, ER, TB, Hits) | PropCard (IA-08 base shell) [cite: 1, 14] | 80% model distribution strip (P10 / Line / Proj / P90) | Cockpit schema merge (loadCockpit MLB ID resolution) + Family A gate [cite: 1] | Net EV % desc [cite: 1] | Opens /edge?sport=mlb&prop=<row_id> [cite: 1] | After Cockpit Schema Merge (pre-Opening Day 2027) |
| G2a. NHL Saves | PropCard (IA-08 base shell, SAVES GATE badge) [cite: 7, 8] | 80% model distribution strip (P10 / Line / Proj / P90) | Family A gate + live goalie-confirmation check + intraday Quote ts [cite: 2, 8] | Net EV % desc [cite: 1] | Opens /edge Cockpit Inspector [cite: 1, 19] | After Dec 21, 2026 (saves judgment; shadow-badged intraday until then) |
| G2b. Unvalidated c = 0 props (NHL skater pts/ast/goals, NFL int/kick) | NO CARD (census row in /ev/projections table only) [cite: 4, 7, 8] | None | Blocked from /ev & /edge cards [cite: 4, 8] | N/A | /ev/projections row only [cite: 4] | Never (unless promoted by validation study) |
| G3. Arbitrage, Middles, & SGP Proxies | Compact 2-book Arb/Middle row in /ev modes; NO CARD for SGP Proxies [cite: 1, 2] | Opposite-book 2-sided price pair (Over + Under) | Arb > 0% or valid middle gap, both quotes <= 15m old, commence_ts > now | Arb % / middle width desc | Opens 2-book execution sheet | Build now (Arb/Middles live); Never (SGP Proxies deleted [cite: 1]) |
| G4. Period / Quarter / Half props (1Q, 1H, 2H, 3Q, 4Q, Inning) | NO CARD | None (quarantined in DEC-05) [cite: 5] | Quarantined from full-game ladders and boards [cite: 5] | N/A | N/A | Never (until period parser & model validate) |

Build Sequence (Honest to ~30% Site-Work Cap)

Step 1 — Presentation-Only Unification on Existing Data (Build Now, ~15% Site Effort):

Refactor OutlierCard onto IA-08's PropCardShell and BookComparisonBars so PropCard and OutlierCard share one header, grey-silhouette headshot fallback, book chip, and tap-to-inspector pipeline (``).

Surface already-emitted telemetry on OutlierCard and LadderCard: relative quote-lag badges (+Xm older), Unmoved since open flags [cite: 2], Persisted · 2+ badges, and disp <= 0.06 gating once disp is exposed in the row payload [cite: 4].

Enforce standing copy rules across all three card components: strip any residual mispriced, L5/L10 hit-rate/streak text, and Tier labels, and lock FORWARD SHADOW · UNGRADED on all Family C outlier cards [cite: 1, 2, 4].

Expose Anytime Scorer (>= 4 books) inside /ev?view=longshots (One-Sided Milestones segment) using the 1-sided directory variant with zero fair-value or EV claims [cite: 2].

Step 2 — Judgment-Date Unlocks (After Named Dates, ~15% Site Effort Post-Gate):

After Dec 13, 2026 (Outliers Stage 2 Forward-Shadow Judgment ``): If Stage 2 passes (R_ret >= 0.50, `ROI >= +1.5%`), flip qualifying persisted `OutlierCard` rows (`n >= 4`, `disp <= 0.06`) from `FORWARD SHADOW` to `VERIFIED OUTLIER` with `+% Net EV` `[cite: 2, 9]`; if it fails, freeze Family C permanently as raw cross-book price comparison (`+% vs Mkt` only) `[cite: 2]`.

After Dec 16, 2026 (Projections Day-30 Judgment): Update PropCard confluence/official badge eligibility per day-30 calibration results (e.g., whether held-out NBA stats graduate or remain shadow-badged) [cite: 3, 9].

After Dec 21, 2026 (NHL Saves Judgment): Either promote intraday NHL Saves PropCard rows to full action/official badge status or restrict them to research-only [cite: 7, 8].

Pre-Opening Day 2027 (MLB Cockpit Schema Merge ``): Enable PropCard for MLB scored model-board props (`K`, `Outs`, `ER`, `TB`, `Hits`) once `loadCockpit` resolves `/edge?sport=mlb&prop=<row_id>` `[cite: 1]`.

Step 3 — Fenced Out (Never, 0% Site Effort):

Do not build cards for First Scorer, Game Lines (/ev/games keeps its dedicated Game Deep-Dive Drawer [cite: 7]), unvalidated c = 0 props (/ev/projections table only [cite: 4]), Period/Quarter/Half props [cite: 5], or deleted SGP Proxies [cite: 1].
