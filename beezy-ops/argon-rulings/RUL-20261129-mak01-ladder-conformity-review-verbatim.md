# RUL-20261129 — MAK-01 Novig Offset Ladder Conformity Review (Neon)

Consult: Nov 29, 2026, 12:46–12:52 AM CT (runtime-measured), Gemini web UI, new chat, Neon High. Operator presented the as-built paper runner (launched Nov 29, 12:39 AM CT; build note ~/workspace/beezy/novig-offset-ladder-note.md) against the ratified pre-registration (~/workspace/beezy/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md) with the builder's twelve ambiguity resolutions and four questions. Response verbatim:

This build does not conform to the ratified pre-registration in substance. While the paper-only isolation, cluster hashing, NBA points mapping, and settlement discipline are faithful, three resolutions (#2, #11, and the #5/#4 staleness asymmetry) materially alter what the experiment measures—most critically, the best bid + 1c cap in #2 collapses the 1c, 2c, and 3c rungs onto the same quoted price across most of the target population.

Q1. Conformity Verdict and Material Deviations

| # | Resolution | Status | Core Issue |
|---|---|---|---|
| 1 | DELTA_FLOOR kept at 0.030 in Control | Within discretion | Preserves true incumbent baseline (see Q2) |
| 2 | best_bid + 1c cap & inside-book gate | Material deviation | Collapses 1c/2c/3c onto identical touch + 1c prices |
| 3 | Hash over (game, league, stat) | Faithful | Verify stat maps 1:1 to stat family (incl. alt lines) |
| 4 | Kill at 65 min; NFL 25m / NHL-NBA 45m gates | Partial deviation | Kill is faithful; 25m NFL gate creates routine dead zones |
| 5 | Control 300s snapshot window vs. Clean 25m/45m | Material deviation | Creates staleness & uptime asymmetry between arms |
| 6 | Sport-parameterized NBA points mapper | Faithful | Matches Stratum 3 scope; preserves protected twins |
| 7 | Side selection & deterministic tie to Over | Moderate deviation | Amplifies #2 collapse; adds directional/flow bias on ties |
| 8 | Injury/goalie gates | Faithful in isolation | Compromised downstream because #11 weakens clean-arm defense |
| 9 | Control sized at $10 liability | Needs owner ruling | Better internal validity, departs from $5 incumbent (see Q2) |
| 10 | Box-score + venue settlement; no guessing | Faithful | Confirm UNRECONCILED treatment in UNKNOWN breaker |
| 11 | 5m shock rule evaluated on ~30m snapshots | Material deviation | Fails as news protection; triggers false positives on drift |
| 12 | Cancel poll N, repost poll N+1 (90s) | Minor in isolation | Interacts badly with #5 to drop Control reposts |

1. Resolution #2: best_bid + 1c Cap and Inside-Book Gate (Severe Material Deviation)

Flooring to Novig's 0.5c tick grid is a faithful venue constraint. Capping clean-rung quotes at best_bid + 1c is not. It breaks the experiment's primary treatment variable—the 1c vs. 2c vs. 3c offset ladder—by collapsing distinct rungs onto the exact same price whenever consensus - best_bid exceeds 2c:

Exact collapse math: For the 1c and 2c rungs to post different prices under a best_bid + 1c cap, best_bid + 1c must exceed consensus - 2c—meaning consensus - best_bid must be strictly under 3c (and at most 2c for the 1c rung to achieve its nominal 1c offset).

Impact on Stratum 1 (spread at least 8c): On any roughly centered 8c–10c book (e.g., bid 45c / ask 55c, consensus 50c), consensus - best_bid is 4c–5c. The pre-registered rungs are 49c, 48c, and 47c, yet all three post at 46c (best_bid + 1c). Unless the book is a stub, Stratum 1 stops testing an offset ladder and tests three identical copies of touch + 1c.

Impact on Strata 2–3 (spread 5c to 7.9c): On a centered 6c book (bid 47c / ask 53c, consensus 50c), best_bid + 1c = 48c. Both the 1c and 2c rungs post at 48c, while the 3c rung wants 47c—sitting at/behind touch and getting dropped by the inside-book gate. Refusing to rest at or behind touch selectively censors the 3c rung on tighter spreads, creating differential participation across arms.

Compounding effect of #7: Selecting the side whose best bid sits furthest below consensus actively maximizes consensus - best_bid, maximizing how often the cap fires.

Faithful encoding: Floor consensus - offset to the 0.5c grid and enforce only the post-only ceiling (best_ask - 0.5c) so quotes never cross the spread. Remove the best_bid + 1c cap entirely. On the lower bound, either allow orders to rest at/behind best bid (literal fixed-offset quoting) or apply a symmetric market-eligibility filter so rungs are evaluated on the same markets.

2. Resolution #11: Shock Guard on ~30-Minute Snapshots (Material Deviation)

Evaluating a pre-registered "2+ books move 1.5pp+ within 5 minutes" rule across ~30-minute snapshot intervals breaks the guard in both directions:

News blind spot: An injury or lineup scratch occurring 2 minutes after publication leaves clean-arm quotes resting naked for up to ~28–30 minutes before detection. By the time the cancel and 5-minute cooldown fire, informed takers have already picked off the quote.

Asymmetric harm via #8: Clean arms omit injury/availability flags specifically because the pre-registration relied on the 5-minute shock guard to protect them, while Control retains NOV-03's injury gates. Stretching detection to 30 minutes asymmetrically exposes clean arms to stale-news adverse selection.

Drift false positives: Under ordinary pregame price diffusion (√(30/5) ≈ 2.45× wider typical moves), normal 30-minute line drift crosses 1.5pp far more often than 5-minute shocks, triggering spurious cancels and cooldowns in active markets.

Faithful encoding: Either ingest sub-5-minute external odds ticks for the shock detector, or—if free consensus data is capped at 30 minutes—pair a fast local shock proxy from the 90-second Novig order book (e.g., Novig mid/touch moving 1.5pp+ within 5 minutes) with a drift-scaled threshold for 30-minute consensus jumps, logged as a pre-launch amendment rather than silently stretching a 5-minute rule.

3. Resolution #5 (with #4 and #12): Entry-Freshness and Uptime Asymmetry (Material Deviation)

Running decide() untouched preserves NOV-03's 300-second snapshot cutoff, but pairing it with 25-minute (NFL) and 45-minute (NHL/NBA) clean-arm freshness gates creates a two-sided confound:

Clean arms initiate quotes on consensus up to 5x to 9x staler than Control (elevating clean-arm adverse selection).

Control can only enter or replace quotes during the first ~5 minutes after each ~30-minute snapshot (suppressing Control uptime and fill velocity whenever quotes fill, cancel, or newly enter T-4h). Worse, under #12, a Control cancel at T+4m pushes repost evaluation 90 seconds later to T+5m30s—past decide()'s 300s cutoff—turning a routine reprice into a ~25-minute blackout.

Faithful encoding: Either enforce a uniform entry-freshness gate across all four arms (isolating pricing formula from quoting cadence), or—if continuous quoting is an intentional feature of the clean arms—explicitly separate cadence effects from pricing effects in the pre-registered analysis and ensure Control cancels do not forfeit their active publication window via a 90s repost lag.

4. Resolution #7: Deterministic "Ties to the Over" (Moderate Deviation)

On a 0.5c grid, symmetric books tie consensus - best_bid between Over and Under frequently. Deterministically breaking ties to the Over introduces two avoidable biases:

Microstructure / flow skew: Bidding the Over makes your counterparty an Under bettor (typically sharper flow in player props), whereas bidding the Under faces recreational Over flow. If Control's decide() breaks ties differently, this creates a direct side-selection confound between Control and clean arms.

Slate correlation: Tied markets accumulate correlated long-Over exposure across games.

Faithful encoding: Deterministic 50/50 hash tie-breaker keyed on (game, league, stat, market_id)—or verified exact parity with decide()'s own tie-breaker.

Q2. Ambiguity 1 (DELTA_FLOOR) and Ambiguity 9 (Control Sizing)

Ambiguity 1 (DELTA_FLOOR: Control at 0.030, Clean Arms at 1c/2c/3c)

Verdict: Within builder discretion — keep as built, with one interpretive disclosure.

The pre-registration contained a literal tension: decide() cannot simultaneously remain unchanged (0.030 internal floor) and adopt a 0.010 floor. Altering Control's floor to 0.010 would have created an untested hybrid benchmark rather than incumbent NOV-03. Keeping decide() untouched preserves the study's external validity ("does the ladder beat what we actually run?").

The owner only needs to acknowledge what each pairwise comparison isolates:

1c / 2c vs. Control measures the bundled effect of fixed-offset pricing plus quoting inside the sub-3c region NOV-03 abstains from.

3c vs. Control isolates pricing-formula differences at a matched 3c floor.

Ambiguity 9 (Control Sized at $10 Liability vs. Incumbent's $5)

Verdict: Requires explicit owner ratification — defensible default, not silent builder discretion.

Standardizing all four rungs to $10 liability is the better choice for internal validity: it keeps dollar P&L, per-market/per-game dollar exposure caps, and order-size thresholds aligned across arms (at $5, Control could take twice as many positions before hitting dollar risk caps). However, it changes what Control represents in two ways the owner must sign off on:

Paper fill-model sensitivity: If the paper venue checks resting ticket size against crossing prints or book depth, doubling Control from $5 to $10 can reduce Control's fill rate or increase partial fills relative to live NOV-03's $5 baseline.

Internal decide() assumptions: Confirm that decide() contains no $5-calibrated constants (e.g., fixed dollar fee offsets, minimum dollar edge gates, or internal cap sizing) that diverge when the downstream wrapper posts $10.

Q3. Day-7 Fill-Velocity Arm Merge (Dec 6 Read)

Verdict: Deliberate application at the Dec 6 read is the right call — do not automate mid-flight.

Automating a live rung-definition merge is risky here for two reasons. First, automated execution cannot tell whether sub-8 fills/day reflects true pricing resistance or plumbing artifacts (NFL freshness blackouts, #2 rung collapse, or #11 drift cooldowns). Second, mutating the hash allocation from 30/30/20/20 to 50/30/20 mid-flight risks mid-game cluster contamination—the same (game, stat) quoting under one rung pre-merge and another post-merge—unless executed cleanly at a zero-open-game slate boundary.

Preserving pre-registration integrity while applying the merge manually requires one strict discipline: keep the merge gate mechanical and blinded to arm EV/P&L. The owner checks data health and executes the pre-registered velocity rule—not whether 1c or 2c is winning money.

Required Contents of the Dec 6 Owner Read

Primary Trigger Table (P&L-Blinded):

Exact combined 1c + 2c confirmed fills and fills/day from launch through Dec 6, with explicit denominator convention (calendar days vs. active game-days, and treatment of partial Day 0 starting 12:39 AM CT Nov 29).

Individual fills/day for all four rungs (1c, 2c, 3c, Control) to verify whether velocity lag is 1c/2c-specific or study-wide.

Plumbing & Confounder Diagnostics:

#2 Cap-Collapse Rate: Percentage of 1c, 2c, and 3c quotes capped at best_bid + 1c, plus mean realized offset vs. nominal offset by stratum. (If 1c and 2c posted identical prices all week, their combined velocity reflects touch + 1c, not 1c+2c.)

League & Stratum Split: Fills/day and eligible-minute quote uptime broken out by Stratum (1, 2, 3) and League (NHL, NBA, NFL), isolating NFL freshness-gate drag.

Guard & Downtime Loss: Market-minutes lost to stale-feed kills, watchdog restarts, #11 shock cooldowns, and current UNRECONCILED/UNKNOWN settlement counts.

Sample-Size Trajectory and the 50/30/20 Allocation Clarification:

Projected calendar date to hit 160 settled fills in the slowest rung under 30/30/20/20 vs. 50/30/20.

Unresolved allocation question: Merging two 30% arms into one 50% arm frees 10% allocation. The read must force an explicit owner ruling on whether 50/30/20 assigns 30% to 3c / 20% to Control or 30% to Control / 20% to 3c (especially critical if Control is fill-starved by #5).

Clean Cutover & Accounting Plan (if triggered):

Scheduled cutover timestamp at an empty slate boundary (zero active/open game clusters).

Explicit handling of pre-Dec 6 fills from 1c and 2c (statistically, pre-merge 1c and 2c fills should be archived and not counted toward the 1.5c arm's 160-fill judging sample unless formally amended).

Signed amendment log entry recording the hash remapping table.

Q4. Silent Population Narrowing and Rung Biases (Dec 4 Checkpoint Disclosures)

All three resolutions introduce silent distortions that the Dec 4 checkpoint must measure and disclose explicitly:

Resolution #4: NFL 25-Minute Freshness Gate on a 30–40 Minute Cadence

Silent distortion: With upstream snapshots publishing roughly every 30 minutes (and running 30–40 minutes old overnight), NFL incurs a structural 5-to-15+ minute quoting blackout every cycle, whereas NHL and NBA (45-minute gate) quote continuously under normal cadence. This silently skews Stratum 3 toward NBA and biases NFL fills toward fresher late-pregame periods rather than full T-4h to T-15m coverage.

Dec 4 disclosure: Share of eligible T-4h to T-15m market-minutes blocked by the freshness gate, broken down by league (NFL, NBA, NHL) and time-to-start bucket (e.g., T-4h to T-2h vs. T-2h to T-15m).

Resolution #5 (Compounded by #12): Control 300s Window vs. Clean 25m/45m Gates

Silent distortion (two-sided):

Against Clean arms: Clean arms enter on consensus snapshots up to 25–45 minutes stale while Control enters exclusively on snapshots 5 minutes old or fresher—systematically loading extra line-drift adverse selection onto clean arms.

Against Control: Outside the ~5-minute post-publication window, Control cannot initiate quotes on newly eligible markets or replace filled/canceled quotes for up to ~25 minutes. Under #12's 90-second repost lag, any Control cancel after T+3m30s risks missing the 300s window entirely, suppressing Control fill velocity and skewing Control fills toward post-publication-aligned timestamps.

Dec 4 disclosure:

Median and 90th-percentile snapshot age at quote creation and snapshot age at fill for each rung.

Active quote uptime (% of eligible market-minutes with a live quote) and post-cancel re-entry latency per rung.

Count of Control repost attempts dropped specifically because #12 crossed the 300-second boundary.

Resolution #11 (Compounded by #8): 30-Minute Shock Detection Without Clean-Arm Injury Gates

Silent distortion (two-sided):

Against Clean arms: Because clean arms rely on the shock guard in place of injury flags (#8), a ~30-minute detection lag leaves clean arms exposed to breaking injury/lineup news while Control's injury gates remain active.

Population narrowing across all arms: Normal 30-minute pregame price drift trips the 1.5pp threshold far more often than genuine 5-minute shocks, disproportionately canceling quotes in higher-volatility games and late-pregame windows—silently tilting the filled sample toward quiet, low-movement markets.

Dec 4 disclosure:

Shock-guard trigger rate per game-day and % of eligible market-minutes spent in shock cooldown, by league and time-to-start.

Count and markout/EV of pre-detection fills (fills occurring in the 30 minutes immediately prior to a shock-guard trip), split by rung and annotated with whether Control's injury gate was already flagged on that player/game.

Because the runner is already live, the highest-priority operational check before Dec 4 is auditing today's quote logs for #2 cap incidence: if a large share of 1c, 2c, and 3c quotes are posting identical best_bid + 1c prices, every day spent running unamended burns calendar time collecting fills that cannot differentiate the offset ladder.
