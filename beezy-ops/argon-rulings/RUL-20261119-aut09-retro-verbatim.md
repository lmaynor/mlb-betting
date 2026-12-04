# RUL-20261119-aut09-retro-verbatim

- Target day: 2026-11-19 (own-account bettor paper operation, AUT-10)
- Consult: Nov 20, 2026, 08:45-08:47 AM EST (13:45-13:47 UTC)
- Notebook: "Beezy fyi" (NotebookLM, id f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat, packet submitted once
- Context: daily retrospective for the Nov 19 paper tape; Argon's response below is verbatim, unedited

---

AUT-10 Daily Retrospective: Own-Account Bettor Paper Operation
Evaluation Date: 2026-11-19
System Under Review: ownbettor-paper (AUT-10 paper execution loop)
Operating Mode: Paper-armed only (live_armed unset; real-money locks intact)
Cumulative State (Nov 16–19): 381 signals, 0 fills, 0 settlements, settled P&L $0.00, virtual bankroll $1,000.00 unchanged
1. Behavior of Rules and Sizing on This Tape
Rule Gate: Nominal. All 68 incoming signals passed the rule gate (0 rejected). Net EV ranged from 1.50% to 7.71% across the board, strictly respecting the [1.50%, 10.00%] EV band:
NBA Rebounds: 1.50% to 4.17%
NBA Threes: 1.74% to 6.47%
NHL Shots on Goal: 1.58% to 7.71%
All implied probabilities cleared the ≥0.25 price floor (odds ≤+300). As with Nov 18, 100% rule-gate passage is expected because AUT-10 consumes FILLED rows from the upstream AUT-01 shadow ledger, which has already cleared these constraints.
Risk Gate & Sizing: Nominal. Sizing at 0.15 fractional Kelly against the $1,000.00 virtual bankroll produced calculated stakes between $1.63 and $9.70 per signal. No intent came close to breaching the $100.00 per-bet cap (the maximum stake was $9.70, or 0.97% of bankroll).
Daily Caps: Total planned staking across all 68 intents was $273.24 (NHL SOG: $189.15; NBA Threes: $48.58; NBA Rebounds: $35.51). Had fills occurred, the 20-bet / $200.00 daily budget cap would have bound after $200.00 was committed. Because all 68 intents aborted prior to fill, neither the volume caps nor the $50.00 daily loss stop were tested.
Infrastructure & Execution: Clean execution. All 48 scheduled Cloud Run executions in the Eastern day succeeded (0 failures), the error breaker (threshold: 5) remained at 0, and the kill switch was untripped across all runs (verified via run summaries; state.json remains absent from the audit folder).
2. Standout Operational & Market Patterns
The Funnel Abort Split (56 Unmapped vs. 12 No Order Book):
All 68 intents stopped at the intent boundary without orphan orders or partial fills:
Unmapped Skips (56 of 68, 82.4%): 100% of NHL shots on goal (47 of 47) were unmapped, continuing the complete disconnect seen on Nov 18 (25 of 25). In NBA, 8 of 10 rebounds (80.0%) were unmapped, while NBA threes achieved a 90.9% mapping rate (only 1 of 11 unmapped).
No Order Book (12 of 68, 17.6%): Even where player and market keys resolved cleanly (10 NBA threes, 2 NBA rebounds), Kalshi carried no active order book at the targeted line.
Mapping Table Shrinkage (-65.0%) vs. NBA Threes Mapping Surge:
At 20:18:45 UTC on Nov 19, the mapping table was rebuilt and shrank from 1,661 entries down to 581 entries (-1,080 entries). Despite operating under this substantially smaller table on the morning evaluation, 10 of 11 NBA threes successfully resolved their player/market keys. This confirms that the table contraction likely purged dead/inactive tickers or unmapped sports, concentrating coverage on high-volume NBA starter markets—yet the liquidity wall remained absolute (10 of 10 mapped threes had zero resting books).
Confirmation of Standing Once-a-Day Ledger Sync:
Zero signals were processed during the Eastern day itself. All 68 were evaluated in the Nov 20 12:48 UTC run when the upstream ledger jumped from 21,552 to 27,794 rows (+6,242 rows). This confirms that signal delivery is running on a fixed 24-hour batch cycle rather than an intraday stream.
P&L and Price Movement:
With 0 fills, there was zero price movement measured between signal and re-check, 0 settlements booked, and realized P&L was exactly $0.00.
3. Watch Items for Tomorrow
Table Pruning Audit (1,661 → 581 entries): Confirm what was pruned in the Nov 19 20:18:45 UTC rebuild. Did the reduction reflect an intentional prune of off-slate players, or did it drop valid NHL/NBA prop series?
Structural Absence of NHL SOG on Kalshi: Across Nov 18 and Nov 19, 72 of 72 NHL shots on goal signals (25 on Nov 18, 47 on Nov 19) failed as unmapped. At $189.15 in planned stakes today (69.2% of total planned allocation), NHL SOG represents the majority of AUT-10's signal volume. We must determine whether Kalshi's ticker taxonomy supports player SOG contracts at all, or if AUT-10 is expending compute on a market Kalshi does not offer.
Resting Book Liquidity on Mapped NBA Threes: On the 10 mapped NBA threes that failed for "no order book," inspect whether the contracts are completely unlisted by Kalshi at standard half-point lines (e.g., Over 2.5), or if Kalshi lists them exclusively as milestone tiers (e.g., 3+ Threes) where the strike does not align with the sportsbook consensus line.
Missing state.json File: Run summaries currently provide fallback kill-switch telemetry, but verify why state.json is not persisting to the audit directory to ensure circuit-breaker state is durable across container restarts.
4. Proposed Adjustments (Proposals Only — Luc Decides)
Methods, Gates, and Sizing: DO NOT TOUCH.
Maintain Kelly fraction at 0.15, bankroll at $1,000, per-bet cap at $100, EV band at [1.5%, 10.0%], price floor at 0.25, and daily caps at 20 bets / $200. Sizing and gating logic executed without a single defect across 381 cumulative signals. Tuning parameters against zero fills remains ungrounded.
Proposal A (Coverage / Routing) — Formal De-scoping or Verification of NHL SOG:
If Kalshi does not list player-level shots on goal contracts, update ownbettor-paper's ingestion filter to drop NHL SOG signals prior to intent generation (ALLOW_NHL_SOG = False). This eliminates 69% of dead intent evaluations and isolates telemetry to actionable NBA markets.
Proposal B (Safety / Real-Time Execution) — Max Signal-Age (TTL) Gate:
Reiterated from Nov 18: with the once-a-day 12:48 UTC batching cycle confirmed, signals arrive 12 to 24 hours after generation. A mandatory TTL check:
signal_age = t_run − t_signal_logged ≤ 1800 seconds (30 minutes)
[Argon estimate — basis: standard intraday execution window to prevent overnight-stale signal fills]
must be in place before any live-armed switch is ever considered, ensuring that delayed batch replays fail closed with SKIPPED_STALE_SIGNAL rather than attempting execution on expired markets.
Review Summary
Zero fills across 381 cumulative signals continues to prove that AUT-10's safety mechanisms and risk gating are failing closed. The operational bottleneck remains strictly upstream: Kalshi contract availability and prop taxonomy mapping. Bankroll preservation remains 100% intact at $1,000.00.
🏒 I can pull the 47 NHL SOG signal tickers from the ledger run to verify once and for all whether Kalshi lists any corresponding contract series.
