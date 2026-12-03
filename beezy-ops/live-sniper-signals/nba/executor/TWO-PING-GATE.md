# Two-Ping Confirmation Gate — Owner Decision (Luc, Dec 1, 2026, 17:06 CT)

## The rule
No in-play bet fires on a first ESPN publication. Before any order, the executor must observe **two consecutive ESPN polls that agree on score and period** for the game state the signal was computed from. The second, confirming poll is the **final gate** in the stack: everything else may pass, and the bet still waits for it.

## Why (owner reasoning, ratified)
- Kills the worst error class: betting on a score ESPN revises one poll later (2-vs-3 corrections, goals under review, state-diff artifacts of the kind that produced the Nov 30 post-reboot burst).
- Biases the lane toward dead-ball and break states without hard-coding breaks only: a confirmed score sitting in a stoppage passes by construction, and commercial-break windows open fully at zero added cost because nothing changes between pings there.
- The cost is one poll cycle (seconds) against a measured 44.0s median ESPN publication lag (Nov 30 shootout). The surviving edge was never first sight; it is incomplete Kalshi repricing plus model disagreement at a confirmed state, and both survive the wait.

## Gate definition (build spec)
- Match fields: **score (both teams) + period**. The game clock is explicitly NOT a match field; it legitimately advances between polls during live play.
- If the second poll disagrees on score or period, the signal is discarded (not deferred): log it as a revised-away signal with both poll payloads' score/period and timestamps.
- Position in the stack: downstream of, and in addition to, the RUL-20261201 co-gates — Stern concordance, divergence breaker, STATE_INCOMPLETE lockout, 60s cooldown, WARMUP_STATE_SYNC quiescence. This gate replaces none of them.
- Applies to every in-play signal the executor can emit, all quarters (the Q3/Q4 event restriction in the Nov 30 config is a separate cap, unchanged).

## Shadow grading (required instrumentation)
For every candidate signal, log one row: first-ping timestamp + score/period, second-ping timestamp + score/period, outcome (CONFIRMED / REVISED_AWAY), and the Kalshi touch at both pings. The Dec 10–11 canary decision reads two numbers off this log: (1) how many first-ping signals the gate killed, (2) the mean CLV cost of the confirmation wait on confirmed signals.

## Build window
Lands in the Dec 2–4 engine window with the rest of the RUL-20261201 re-arm fix list (quote_id audit rows, WARMUP_STATE_SYNC, mandatory audit fields). The executor stays locked (LIVE.LOCK) until the fix list and the Tier 2 gate clear, per RUL-20261201.

## AMENDMENT — RUL-20261202 (Neon review, Dec 1, 2026): Phase 2 freeze rule REPLACED

The 45-second wall-clock ESPN drift freeze is structurally broken at a 24.8s median Fox lead (false freezes on normal ESPN lag; late freezes on real Fox errors). It is replaced with a game-clock-anchored reconciliation rule:

- IMMEDIATE DIVERGENCE FREEZE (0s delay): the instant ESPN's (period, game_clock) advances at or past the (period, game_clock) of a Fox scoring state while still disagreeing on score, trip a hard DRIFT FREEZE (offensive fires halt; defensive cancels stay active).
- ESPN-BEHIND HOLD: while ESPN's (period, game_clock) remains behind Fox's scoring state, classify as WITNESS_LAGGING (not drift); cap offensive exposure to 1 ESPN-unconfirmed entry per game until ESPN's clock crosses and confirms; trip WITNESS_DEAD only if ESPN's clock fails to advance at all for 90s wall-clock.
- Hygiene: the two Fox offensive polls must verify a fresh non-cached response (distinct upstream timestamp/sequence or >= 2s poll spacing) plus non-STATE_INCOMPLETE status, so two hits on a cached Fox CDN object cannot satisfy the gate.

Full text: ~/workspace/beezy/argon-rulings/RUL-20261202-neon-stage0-close-refit-review.md, Part 2(d).
