# RUL-20261129-bestbook-panel-maker-sequencing

Source: Neon High, Gemini web app chat "NFL In-Play Trading Desk Rules" (https://gemini.google.com/app/78d55e6e4be3451d), consulted 2026-11-29 ~11:18-11:22 PM CT by Iggy at Luc's direction ("Do we need to consult argon for how to achieve"). Verbatim response below; the consult prompt is preserved in the chat.

---

NEON ARCHITECTURE RULING - BESTBOOK PANEL INTEGRATION & HURDLE SEQUENCING (2026-11-29)

Q1. Game-Line Maker Fair Construction (Devig, Books, Weights)

Verdict: Prop-family weights DO NOT transfer to game lines. FLAG: EVIDENCE TOO THIN TO LOCK FINAL GAME-LINE WEIGHTS TONIGHT (1 night of BestBook tape, 0 Pinnacle live leads). Ship a Provisional v1 Maker Fair for MAK-01 paper shadow on Dec 4, then derive final empirical weights from banked BestBook tape before live quoting.

Devig method (mandatory): Power devig (p1^k + p2^k = 1) on every two-way game-line market. Prohibit multiplicative devig outside 35c to 65c; multiplicative devig systematically overprices 20c to 30c underdogs by 1.5c to 3.0c, which directly amplifies the 26.1c tail-buying error seen tonight. Drop any quote with two-way overround > 6.5% (pregame) or > 8.5% (in-play), and drop all one-sided quotes.

Quoting Fair vs. Taking Witness (strict split):

Maker Quoting Fair (for venue V, e.g., Novig or ProphetX):

Self-exclusion rule: Strictly exclude target venue V from its own quoting fair to prevent circular anchoring when a toxic taker sweeps V.

Book set and Provisional v1 weights:

Tier 1 (weight 2.0 each): Peer exchanges (Kalshi, ProphetX, Polymarket, excluding self V) plus sharp books present in BestBook (Pinnacle, Circa, Bookmaker/CRIS).

Tier 2 (weight 1.0 each): Fast repricing market makers (FanDuel, DraftKings; FanDuel printed 75 live leads tonight).

Tier 3 (weight 0.0 - EXCLUDED): Slow retail books (BetMGM, Caesars, BetRivers, ESPN Bet, Hard Rock, etc.). Slow books drag maker fairs behind live action and manufacture adverse selection.

Aggregation: Weighted median of devigged probabilities (never raw mean, so one stuck tick cannot drag your quote). Require at least K ≥ 3 fresh non-self books (quote age ≤ 30s pregame; active game updates within ≤ 60s in-play) and cross-book dispersion (max minus min across Tier 1+2) ≤ 3.0c.

Taker Witness (for screener / event gate): Include all non-target Tier 1 + Tier 2 books (excluding the sniped venue, e.g., Kalshi), aggregated by weighted median, plus a hard multi-book confirmation requirement (≥ 3 independent books moved in the same direction, including at least 1 peer exchange or FanDuel/Pinnacle).

Empirical Weight Derivation Gate (before live money on MAK-03/MAK-04): Bank 7 full slates of BestBook tape (≥ 50 games, ≥ 500 pregame markets, ≥ 5,000 in-play 60-second snapshots). Score every book separately for pregame and in-play on (1) outcome Brier/log-loss and (2) 30-second forward consensus information share. Retain only books with positive marginal Brier or lead-lag lift; zero-weight lagging books.

Q2. Maker Reprice/Pull Triggers and Dark-Feed Rule

Verdict: Separate instant toxic-cancel pulls (0 ms) from hysteresis reprices (2.0s throttle). Fail closed on feed loss: pull all in-play quotes at 5.0 seconds of silence (never widen blindly mid-game).

Let F_new be the incoming panel fair, Q our resting quote price, m_fee the venue maker fee (0c on Novig; 0.0175 ⋅ P(1−P) on Kalshi sports), and net buffer B = F_new − Q − m_fee (for a YES bid; invert sign for YES ask).

Event-Driven Pull and Reprice Triggers

Toxic-Edge Hard Cancel (0 ms, instant cancel): Cancel immediately if B < +0.5c (pregame) or B < +1.0c (in-play), OR if F_new touches/crosses Q.

Leader-Velocity Anti-Steam Pull (0 ms, instant cancel on exposed side): Cancel immediately before median convergence if:

Any single Tier-1 Peer Exchange, FanDuel, or Pinnacle moves ≥ 2.5c (pregame) or ≥ 3.5c (in-play) against our resting side on a single tick, OR

≥ 2 panel books move ≥ 1.5c in the same direction within a 3.0-second rolling window.

Cooldown: Stay pulled for 5.0 seconds (pregame) or 10.0 seconds (in-play), and re-post only once panel dispersion drops back to ≤ 2.5c.

Normal Reprice (hysteresis band): Cancel/replace only when |F_new − F_quoted| ≥ 1.0c (pregame) or ≥ 1.5c (in-play), subject to a 2.0-second minimum replace interval per market to preserve queue priority and rate limits.

Dark-Feed and Stale-Panel Rule

Global WebSocket Silence (no BestBook tick or heartbeat across all 27 books):

In-play: PULL ALL QUOTES at T = 5.0 seconds (zero widening, zero hold).

Pregame: Hold up to 15.0 seconds, then PULL ALL QUOTES at T = 15.0 seconds.

Re-arm: Require 10.0 continuous seconds of live WS messages plus fresh quotes from ≥ 3 non-self books before re-posting.

Per-Game Degradation (WS alive, specific game degrades):

Active non-self books drop from ≥ 3 to 2: widen half-spread by +1.0c (pregame) or +2.0c (in-play) for a hard TTL of 30 seconds; if still < 3 books at 30s, PULL ALL QUOTES on that game.

Active non-self books drop to < 2, OR panel dispersion exceeds 4.0c (pregame) / 6.0c (in-play), OR zero non-self updates arrive on an active in-play game for 45 seconds outside halftime/timeouts: PULL ALL QUOTES IMMEDIATELY.

Q3. MAK-01 Sequencing at Dec 4 Checkpoint

Verdict: Run panel-fair quoting as an additional parallel arm (Arm B) alongside the existing MAK-01 reference ladder (Arm A) starting Dec 4. Do NOT overwrite Arm A before the Dec 6 merge read.

Why commit to parallel arms: Overwriting Arm A on Dec 4 destroys like-for-like attribution on Dec 6 by confounding fair-price changes with slate-to-slate NBA variance. Because MAK-01 is paper-only, running Arm A and Arm B concurrently on the exact same Dec 4 to Dec 6 games and Novig books costs zero capital and produces a clean paired A/B read.

Dec 6 Merge-Read Promotion Rule: Promote Arm B (BestBook provisional panel fair + Q2 pull triggers) as the sole reference for MAK-03 live ONLY if across the paired Dec 4 to Dec 6 window (≥ 15 games, ≥ 100 simulated fills per arm), Arm B beats Arm A on 60-second post-fill adverse selection by ≥ 0.5c/contract OR beats Arm A on net paper PnL per filled contract while retaining at least 50% of Arm A's fill volume.

Owner dependency flag: Re-storing the corrupt Novig key ID for MAK-03 must happen on or before Dec 5 so a clean Dec 6 merge read transitions directly to micro-live canary on Dec 7 without losing Month 1 calendar days.

Q4. Arming Criteria for Mechanical Taking by Leader Class

Verdict: HARD BAR ON ALL LEADER CLASSES TODAY. FLAG: EVIDENCE TOO THIN TO RULE ANY CLASS VIABLE (effectively n = 1 game due to 123/124 MIN@SAC concentration; Pinnacle-led n = 0 and FanDuel-led n = 5 are unscorable). Fix four screener defects first before counting a single qualifying slate.

Night one (-$962 on $1,224 staked, 12/124 wins, -$224.73 mark-to-close, negative in every leader class, steam worse than non-steam) proves the current screener is buying adverse selection on moving totals at 26.1c mean entry and re-firing ~6.5x into the same losing strikes.

Mandatory Screener Fixes (Before Slate 1 Counts)

Position deduplication: Max 1 entry per (game, market_type, strike, side) per 15-minute cooldown, and max 1 concurrent open position per (game, market_type).

Power devig + price bounds: Replace multiplicative devig with Power devig and restrict entries to 20c to 80c (blocks 26c longshot tail traps).

Dual exit grading: Grade both (a) active exit (passive TP / 60s time stop / -6c adverse stop) and (b) mark-to-episode-close (+5 min) and (c) hold-to-settlement, charging exact Kalshi taker fees plus 1.0c slippage.

Strict stratification: Score every (market_type: ML | Spread | Total) x (leader_class) cell independently. Never pool Totals with Moneylines.

Per-Cell Arming Criteria (Must Clear All Six Independently)

Slates: ≥ 7 distinct nightly slates.

Clustered sample size: ≥ 40 distinct (game, market_type) clusters and ≥ 60 deduplicated trades across ≥ 20 distinct games, with no single game exceeding 20% of trades or 35% of total PnL.

Mark-to-close / active-exit profitability (primary gate): Net PnL ≥ +1.5c/contract after full round-trip fees + 1.0c slippage, net positive on ≥ 5 of 7 slates, and game-clustered 90% bootstrap lower confidence bound > 0.0c.

Settlement sanity check (anti-noise gate): Hold-to-settlement net PnL ≥ +1.0c/contract (or ROI ≥ +2.0%) with settlement Brier strictly better than Kalshi entry ask.

Directional accuracy: Kalshi mid moves in the predicted direction within 60 seconds on ≥ 60% of distinct clusters.

Zero steam-inversion: Steam episodes must outperform or match non-steam episodes within the armed class; any class where steam remains worse than non-steam stays BANNED.

Canary Size and Halt (Once a Cell Clears All Six)

Per-trade cap: min(5 contracts, $5.00 all-in), max 1 position per game, max $25.00 concurrent outlay across the slate.

Daily loss halt: -$15.00 (realized + unrealized), matching the locked NBA executor.

Canary kill: Auto-halt after 15 live trades if realized entry slippage exceeds 1.5c vs. signal ask or realized mark-to-close trails shadow by > 2.5c/contract.

Q5. Build Sequencing Against the Feb 14 Hurdle

Verdict: Execute strictly in order (c) -> (b) -> (a). DEFER (d) past February 14. Also defer MAK-04 (ProphetX) past December 14 until Novig MAK-03 is live and profitable.

Rank 1: (c) Gambly best-price routing into Luc's rec flow — Build Time: 0.5 to 1.0 day (read path verified) — Target Window: Nov 30 — Expected Net Impact (Month 1): +$50 to +$200/mo immediately (counts toward hurdle; +1% to +2% line-shop EV on rec handle, zero shadow delay) — Expected $/Mo per Build-Week: ~$350 to $1,000+ — Ruling: BUILD FIRST

Rank 2: (b) KXNBAREB live order path (dark executor clone) — Build Time: 1.5 to 2.0 days — Target Window: Dec 1 PM to Dec 2 (gated on Dec 1 13:25Z pass) — Expected Net Impact (Month 1): +$100 to +$250/mo (~$526/slate canary capacity at ≤$10/mkt on our ONLY validated model; pregame, no latency race) — Expected $/Mo per Build-Week: ~$300 to $800 — Ruling: BUILD SECOND

Rank 3: (a) Maker fair wiring into MAK-01 (Arm B) — Build Time: 1.5 to 2.0 days — Target Window: Dec 2 to Dec 4 (hard checkpoint) — Expected Net Impact (Month 1): +$150 to +$400/mo once MAK-03 key is fixed and Dec 6 merge passes (zero Novig maker fees + Maker Credits) — Expected $/Mo per Build-Week: ~$250 to $600 — Ruling: BUILD THIRD (LOCK DEC 4)

Rank 4: (d) Screener spread-ladder mapping — Build Time: 2.0 to 3.0 days — Target Window: Post-Feb 14 — Expected Net Impact (Month 1): $0/mo (taker screener lost -$962 tonight across every class; 0 armed cells; spreads failed -187c in NFL) — Expected $/Mo per Build-Week: ~$0 — Ruling: DEFER PAST FEB 14

Execution Rules for This Sequence

Dec 1 13:25Z contingency: If the BettingPros rebound bridge fails its max prob diff <= 0.001 admission test on Dec 1, pause (b) immediately to debug the bridge and pull (a) forward to Dec 1 afternoon so the Dec 4 MAK-01 checkpoint never slips.

Hard deferrals to protect Month 1 (Dec 14 to Jan 14):

Defer (d) spread-ladder mapping past Feb 14 (re-admit earlier ONLY if Moneyline screener clears all six Q4 arming gates across 7 slates first).

Defer MAK-04 (ProphetX, 4 outstanding blockers) past Dec 14: Do not split engineering across two maker venues before Novig MAK-03 is unblocked, live, and proving positive realized PnL. Revisit MAK-04 in January only if MAK-03 clears canary and hits capacity ceilings.
