# Argon retrospective — AUT-10 own-account bettor, target day 2026-11-21

- Target day: 2026-11-21
- Consult date/time: Nov 22, 2026, 08:45-08:49 AM EST (browser task ran 8:45-8:49 AM EST; packet submitted 8:46 AM EST, response ready by 8:48 AM EST)
- Notebook: "Beezy fyi" (f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat, packet submitted once, no follow-ups
- Context: Daily retrospective for the own-account bettor's paper operation (AUT-10), covering 2026-11-21. Response complete, no truncation.

---

AUT-10 Daily Retrospective: Own-Account Bettor Paper Operation
Evaluation Date: 2026-11-21
System Under Review: ownbettor-paper (AUT-10 paper execution loop)
Operating Mode: Paper-armed only (live_armed unset; real-money locks intact)
Cumulative State (Nov 16–21): 589 signals, 0 fills, 0 settlements, settled P&L $0.00, virtual bankroll $1,000.00 unchanged
1. Behavior of Rules and Sizing on This Tape
Rule Gate: Nominal. All 116 incoming signals passed the rule gate without a single rejection (0 rejected). Net EV ranged from +1.53% to +9.54%, remaining strictly inside the [1.50%, 10.00%] EV corridor, and all underlying prices cleared the ≥0.25 implied probability price floor (odds ≤+300). 100% rule-gate passage continues to reflect upstream consistency: AUT-10 consumes FILLED rows from AUT-01's shadow ledger, meaning negative-EV and longshot outliers are already stripped before intake.
Risk Gate & Sizing: Nominal. Calculated stakes at 0.15 fractional Kelly across the $1,000.00 virtual bankroll ranged from $1.49 to $11.32 per signal. The $100.00 per-bet cap was never threatened (the maximum stake of $11.32 represents 1.13% of total bankroll).
Daily Caps: Total planned staking across all 116 intents totaled $496.10 (NHL Shots on Goal: $342.07; NBA Rebounds: $118.22; NBA Threes: $35.82). Had all orders filled, the 20-bet / $200.00 daily budget cap would have clamped total filled liability to $200.00 across the first 20 executions. Because all 116 intents stopped at the intent boundary prior to execution, neither the volume caps nor the $50.00 daily loss stop were engaged.
Execution Infrastructure: Clean uptime. All 48 scheduled Cloud Run executions in the Eastern day succeeded (0 failures), the error breaker (threshold: 5 consecutive failures) stayed at 0, and the kill switch remained untripped across all runs (derived from run summaries; state.json remains missing from the audit folder).
2. Standout Operational & Market Patterns
Reversal of the Failure Split (Unmapped Surges to 87.1%):
On Nov 20, REJ_NO_BOOK had temporarily overtaken unmapped skips (60.9% vs. 39.1%) under the 1,357-entry table. On Nov 21, the pattern violently inverted back to unmapped skips:
Unmapped Skips (101 of 116, 87.1%): All 75 NHL shots on goal, 22 of 28 NBA rebounds (78.6%), and 4 of 13 NBA threes (30.8%) failed key resolution.
No Order Book (15 of 116, 12.9%): Only 15 intents (9 NBA threes, 6 NBA rebounds) resolved player/market keys against Kalshi, and all 15 found zero resting liquidity at the target line.
Direct Consequence of Table Contraction (1,357 → 685 entries):
At 21:17:47 UTC on Nov 21, the mapping table was rebuilt, dropping by -49.5% (from 1,357 down to 685 entries).
Under the larger table on Nov 20, NBA Rebounds achieved a 50.0% mapping rate. Under this halved 685-entry table, NBA Rebounds collapsed to a 21.4% mapping rate (only 6 of 28 mapped).
NBA Threes also degraded from 92.1% mapped on Nov 20 down to 69.2% mapped (9 of 13).
The 18 signals processed intraday under the 1,357 table were 100% unmapped anyway, and the 98 morning-batched signals faced the pruned table.
The Structural Dead Zone Solidifies: NHL Shots on Goal (257 for 257 Failure):
With another 75 of 75 NHL SOG signals failing as unmapped, the cumulative record is now an unbroken 257 unmapped rejections out of 257 signals (100.0%) across four distinct table builds (799, 1,661, 581, 1,357, and 685 entries). At $342.07 planned today, NHL SOG represented 68.9% of total intended stake capital, expending substantial compute and ledger volume on contract series that do not exist in Kalshi's active prop taxonomy.
Ledger Expansion & Intraday Ingestion Lag:
The shadow ledger expanded substantially: 27,794 → 34,252 rows (+6,458) on Nov 21, and jumped again to 42,318 rows (+8,066) on Nov 22. Only 18 signals processed during the Eastern day itself; the remaining 98 arrived in the next morning's once-a-day batch refresh. With zero fills, price movement between signal and re-check was zero, settlements were zero, and realized P&L remained exactly $0.00.
3. Watch Items for Tomorrow
Why Does the Mapping Table Keep Oscillating by 50–100% Every 24 Hours?
The table history is swinging wildly: 799 (Nov 17) → 1,661 (Nov 18) → 581 (Nov 19) → 1,357 (Nov 20) → 685 (Nov 21). We need to determine the cause of these massive daily contractions and expansions. Is the generator script pulling only the current evening's active slate rather than an accumulated master dictionary?
Persistence of state.json:
This is the fourth consecutive day where state.json is missing from the audit folder. While run summaries allow us to confirm the kill switch remained untripped, an execution container restart without persistent state risks resetting circuit breakers.
NBA Threes Order-Book Depth:
Even when mapping succeeds for NBA Threes (9 of 13 yesterday), Kalshi order books remain completely dry (REJ_NO_BOOK). We should monitor whether any mapped prop shows a two-sided resting book during the active pre-game window (T-120m to T-15m) before the overnight batch freezes.
4. Proposed Adjustments (Proposals Only — Luc Decides)
Methods, Gates, and Sizing: DO NOT TOUCH.
Maintain Kelly fraction at 0.15, bankroll at $1,000, per-bet cap at $100, EV band at [1.5%, 10.0%], price floor at 0.25, and daily budget caps at 20 bets / $200. The risk engine, Kelly arithmetic, and boundary guards continue to behave with mathematical precision across 589 cumulative signals.
Proposal A (De-scope NHL SOG) — Formal Freeze on Ingestion:
With 257 consecutive unmapped rejections out of 257 signals, continuing to evaluate NHL SOG is burning cycles and cluttering audit files. Propose setting ALLOW_NHL_SOG = False in ownbettor-paper's ingestion filter until a verified Kalshi SOG ticker spec is produced. This immediately frees up ~69% of daily intent evaluations.
Proposal B (Mapping Table Architecture) — Decouple Master Registry from Daily Active Slate:
The mapping table should be an additive, append-only master lookup rather than an ephemeral daily scrape that swings from 1,357 to 685 entries based on how many games are on the board that night. A player mapped on Tuesday must not become unmapped on Wednesday simply because their game tipped off later.
Proposal C (Safety) — Max Signal-Age (TTL) Gate:
Reiterating the safety prerequisite: because 98 of 116 signals were evaluated in the 12:48 UTC batch refresh the following day, a hard gate rejecting signals older than 30 minutes (signal_age > 1800s) remains an absolute requirement before any live-armed key is toggled.
Review Summary
The system continues to fail safely and preserve bankroll: $1,000.00 remains completely intact. The primary operational story of Nov 21 is that the mapping table's contraction back to 685 entries re-choked the NBA prop pipeline, while NHL shots on goal proved conclusively (257 for 257) that Kalshi does not offer that market under our current query structure.
🏒 I can write a quick diagnostic script to inspect the diff between the 1,357 and 685-entry mapping tables to see exactly which NBA players were dropped between Nov 20 and Nov 21.
