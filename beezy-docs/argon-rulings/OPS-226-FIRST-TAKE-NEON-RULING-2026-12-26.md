# Neon ruling: RFQ first take (Dec 26, 2026)

Route: NotebookLM "Beezy.FYI" notebook, parent-run browser consult. Pack: ~/workspace/beezy/retro/neon-queue/2026-12-26-rfq-first-take.md. Submitted Dec 26, 2026, 5:38 PM CT. Ruling verbatim below.

---

Constraint Ranking

1. Rank 1 (Binding): (1) Coverage Pipeline (UNMAPPED_LEG / NO_ESPN_STATE / tape-freshness join)
Why it is #1: The Dec 24–26 census shows ~28,000 composite-eligible target-cost baskets/day (32.4% primary fit share at $25, 92% at 120+m, all inside 10–840m). Yet S2 (OPS-226) has run 8,473+ decisions since 13:38 CT with zero quotes sent, matching S1 (OPS-225), which also produced zero quotes specifically on UNMAPPED_LEG / NO_ESPN_STATE. Terms that admit ~28,000 baskets/day cannot produce 0 / 8,473 on their own — the pipeline is silently dropping every quotable basket before pricing.

2. Rank 2 (Secondary): (3) Flow Timing (consensus staleness / thin early books)
Once baskets survive mapping and state checks, 92% of target-cost flow arrives 120+ minutes before tip, when books are thinner and consensus updates can lag > 10m. That will trim quote conversion, but it is a secondary filter behind the pipeline drop killing 100% of decisions today.

3. Rank 3 (Not Binding): (2) Terms (0.603–0.90 primary band, $25 cap, 10–840m window)
The census already proved ~28,000/day baskets pass these exact terms. Touching terms while the pipe outputs 0 / 8,473 changes nothing.

Mechanism to Change First

Fix the UNMAPPED_LEG / NO_ESPN_STATE / tape-join gate in the coverage pipeline (using tonight's live Dec 26 rejection-reason breakdown to

The Change:
1. Decouple pregame quoting from NO_ESPN_STATE: A pregame 10–840m basket does not need a live ESPN game-state object to price. As long as commence_map verifies tip-off is >= 10m away (fail-closed if commence_time is missing/unverified) and the multi-book price tape has fresh consensus quotes, do not drop the basket on NO_ESPN_STATE.
2. Fix the top UNMAPPED_LEG / tape-freshness join defect: Repair the Kalshi-ticker-to-canonical- game_key / selection_id mapping (or stale tape-reader pointer) causing 100% rejection across the 8,473+ decisions.
Safety: Keep commence_time verification, same_game == False, the $25 read-back cap + delete-on-breach, the 10s TTL watchdog, and the 3s last-look confirm guard 100% intact.

Measurement That Settles Whether It Worked

Track a strict three-step funnel on the Dec 26–27 slates (never stop at "first quote"):
1. Plumbing Settled (First Quote): Top coverage drop (UNMAPPED_LEG / NO_ESPN_STATE) collapses from ~100% to < 20%, producing >= 10 live quotes sent within the next active slate window with 0 $25 read-back breaches and 100% clean 10s watchdog cancels.
2. Execution Settled (First Fill): >= 1–5 real fills reconciled in the venue evidence layer (exact ceil_4dp / maker fee verified, 3.000s confirm path clean).
3. Honesty Settled (Fill Quality vs. Fair): Across the first n >= 20–50 fills, verify leg-level closing-line value (CLV_close - CLV_quote >= -0.5c) and Fill_Settle - P_fair_NO > 0. A fill won only because our quote was stale against closing lines fails the honesty test even inside the safety envelope.

What We Reject and Why

Reject changing (2) Terms right now ($25 cap, 0.603–0.90 band, 10–840m window): Widening terms before fixing a 0 / 8,473 coverage failure will still yield zero quotes while adding tail/cap exposure once the pipe opens.
Reject relaxing the 3s last-look confirm guard or blind-widening staleness limits to force a fill: With no scratch signal on the Kalshi comms channel, weakening last-look or stale-leg gates buys an adversely selected fill — violating the "honest first take" requirement.

Can the Frozen Terms Produce a Take? (And Minimum Term Change If Needed)

Plainly: Yes — the frozen S2 (OPS-226) terms CAN produce both quotes and fills on this flow (~28,000/day composite-eligible target-cost baskets, 92% inside 120+m of the 10–840m window).
Only if fixing the coverage pipeline produces steady quotes (>= 50+/day) but still 0 fills (meaning $25 or the 0.603–0.90 band is losing every auction to tighter/larger responders) should you consider the minimum term change.
Minimum change: Raise the per-quote worst-case cap from $25 to $50 (keeping $500 pot, $200 concurrent, $100/game, and 0.603–0.90 unchanged) OR open 0.90–0.95 NO under a $10 sub-envelope — whichever tonight's post-fix funnel shows is actually blocking fills (cap_fit vs. band_edge).
Its risk: $50 doubles single-fill variance (10% of the $500 pot per quote) and increases exposure to a single print-time adverse selection hit; 0.90–0.95 shrinks tick/fee margin (0.035 * p * (1 - p) + 1c tick) so one YES upset wipes out ~10–15 winning fills. Do neither until quotes are actually leaving the pipe.

🔍 Once tonight's live diagnosis finishes on the 8,473+ decisions, share the top 3 rejection reasons and we can pinpoint the exact UNMAPPED_LEG / NO_ESPN_STATE bypass before the next slate opens.

---

Note on fidelity: the Mechanism intro sentence as rendered on the page ends mid-phrase at "breakdown to" before "The Change:" — reproduced exactly as shown rather than inventing a completion. No other part of the answer was truncated; the answer was complete and marked "Reply ready."
