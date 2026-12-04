# RUL-20261120-aut09-retro-verbatim

- Target day: 2026-11-20 (own-account bettor paper operation, AUT-10)
- Consult: Nov 21, 2026, 08:45-08:48 AM EST (13:45-13:48 UTC)
- Notebook: "Beezy fyi" (NotebookLM, id f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat, packet submitted once
- Context: daily retrospective for the Nov 20 paper tape; Argon's response below is verbatim, unedited

---

AUT-10 Daily Retrospective: Own-Account Bettor Paper Operation
Evaluation Date: 2026-11-20
System Under Review: ownbettor-paper (AUT-10 paper execution loop)
Operating Mode: Paper-armed only (live_armed unset; real-money locks intact)
Cumulative State (Nov 16–20): 473 signals, 0 fills, 0 settlements, settled P&L $0.00, virtual bankroll $1,000.00 unchanged
1. Behavior of Rules and Sizing on This Tape
Rule Gate: Nominal. All 92 incoming signals cleared the rule gate without a single rejection (0 rejected). Net EV spanned +1.50% to +9.67%, fully contained within the authorized [1.50%, 10.00%] EV band, and all implied probabilities cleared the ≥0.25 price floor (odds ≤+300). Because AUT-10 strictly ingests FILLED rows from the upstream AUT-01 shadow ledger, 100% rule-gate passage confirms that the upstream filtering layer continues to behave predictably.
Risk Gate & Sizing: Nominal. Calculated stakes on 0.15 fractional Kelly across the $1,000.00 virtual bankroll ranged from $1.42 to $9.67 per signal. The per-bet ceiling of $100.00 was never threatened (maximum stake was $9.67, or 0.97% of total bankroll).
Daily Caps: Total planned staking across all 92 intents totaled $368.53. In a scenario where all orders filled, the 20-bet / $200.00 daily budget cap would have clamped total committed risk at $200.00 across the first 20 executions. Because all 92 intents terminated prior to fill, neither the daily volume caps nor the $50.00 daily loss stop were engaged.
Execution Infrastructure: Clean execution. All 48 scheduled Cloud Run executions in the Eastern day succeeded (0 failures), the error breaker (threshold: 5) remained at 0, and the kill switch was untripped across all runs.
2. Standout Operational & Market Patterns
The Inversion: Mapping Improves, Liquidity Wall Dominates:
For the first time across the multi-day audit, REJ_NO_BOOK surpassed REJ_UNMAPPED as the primary point of failure:
No Order Book (56 of 92, 60.9%): 35 NBA threes and 21 NBA rebounds resolved their player and market keys cleanly against Kalshi, but found zero active resting order books at the targeted line.
Unmapped Skips (36 of 92, 39.1%): 21 NBA rebounds, 3 NBA threes, and all 12 NHL shots on goal failed key resolution.
Direct Impact of Mapping Table Re-Expansion (581 → 1,357 entries):
At 20:47:54 UTC on Nov 20, the Kalshi prop mapping table expanded by +133.6% (from 581 entries back to 1,357). Under this table:
NBA Threes reached a 92.1% mapping rate (35 mapped vs. 3 unmapped out of 38).
NBA Rebounds reached a 50.0% mapping rate (21 mapped vs. 21 unmapped out of 42).
This proves that the table expansion successfully resolved player identity and contract syntax for NBA props. However, converting mapped signals into fills remains completely blocked because Kalshi's order books at these specific half-point lines carry zero resting liquidity.
Structural Dead Zone: NHL Shots on Goal (84 for 84 Failure):
All 12 NHL shots-on-goal signals were rejected as REJ_UNMAPPED. Across the cumulative history:
Nov 18: 25 of 25 unmapped
Nov 19: 47 of 47 unmapped
Nov 20: 12 of 12 unmapped
84 out of 84 cumulative NHL SOG signals (100.0%) have failed key resolution across every table iteration (799, 1,661, 581, and 1,357 entries). This confirms that Kalshi does not offer player-level shots-on-goal contract series under the naming conventions or market formats AUT-01 is targeting.
Pipeline Timing & Settlement:
Zero signals were evaluated during the Eastern day; all 92 arrived in the morning batch refresh. Realized P&L remained exactly $0.00 with 0 settlements booked and 0 fills recorded.
3. Watch Items for Tomorrow
Anatomy of the 56 REJ_NO_BOOK NBA Events: With 56 NBA props successfully mapped, examine whether Kalshi is listing these markets with completely empty order books (bids: 0, asks: 0), or if Kalshi's strikes are structured differently (e.g., milestone whole numbers like 4.0 or 10+ rather than half-point 3.5 lines), preventing an exact line match.
Definitive Ruling on NHL Shots on Goal: With an unbroken 84-signal failure streak across 3 consecutive days, we need to confirm whether Kalshi lists NHL player SOG contracts at all. If not, keeping NHL SOG in AUT-10's intake generates false telemetry and unnecessary mapping lookups.
Audit State Persistence: Confirm whether state.json has landed in the audit directory or if kill-state tracking continues to rely entirely on ephemeral run summaries.
4. Proposed Adjustments (Proposals Only — Luc Decides)
Methods, Gates, and Sizing: DO NOT TOUCH.
Maintain Kelly fraction at 0.15, bankroll at $1,000, per-bet cap at $100, EV band at [1.5%, 10.0%], price floor at 0.25, and daily caps at 20 bets / $200. Sizing, math, and gate logic performed nominally across all 473 cumulative signals. Parameter adjustments in the absence of market fills remain unwarranted.
Proposal A (De-scope Inactive Venue Markets) — Suspend NHL SOG from Kalshi Intake:
Given 84 unmapped rejections out of 84 attempts across all table revisions, propose adding an explicit intake filter in ownbettor-paper:
EXCLUDED_VENUE_MARKETS = {
    ("nhl", "shots_on_goal"),
}
This eliminates dead mapping overhead and focuses daily execution telemetry entirely on markets that Kalshi actually lists.
Proposal B (Execution Telemetry) — Order-Book Strike & Depth Logging:
For signals triggering REJ_NO_BOOK, log whether the contract ticker exists on Kalshi with an empty book versus whether the line itself was unavailable. This will clarify whether the choke point is market liquidity (no one making markets) or strike alignment (Kalshi offering 3.0/4.0 while books price 3.5).
Proposal C (Stale-Batch Rejection) — Enforce 30-Minute Signal TTL:
Reiterating the safety gate from prior days: because signals arrive in a 24-hour batch refresh, a mandatory check rejecting signals where signal_age > 1800s must be wired before any live capital switch is ever enabled.
Review Summary
The 1,357-entry mapping table solved the key-resolution bottleneck for NBA threes (92.1% mapped) and rebounds (50.0% mapped), shifting the primary abort cause from unmapped keys to absent Kalshi order books (REJ_NO_BOOK). The system's risk gates and fail-closed architecture continue to operate flawlessly, preserving the $1,000.00 bankroll without leakage.
🏒 If helpful, I can draft the one-line intake filter to suppress the dead NHL shots-on-goal signals so tomorrow's ledger cleanly isolates the NBA liquidity checks.
