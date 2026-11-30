# RUL-20261129 Live NFL sniper design review (Neon, Gemini chat 29809721cb33534e, Nov 29, 2026 ~10:43-10:46 CT)

Overall Ruling: Do not write a single line of live-model code until tonight's read-only measurement tape clears the latency and suspension wall. Live in-play sniping is a latency-arbitrage game first and a modeling game second: with public/credit-polled feeds lagging live stadium action by several seconds and an existing ~1.7-second order-submit path, the default expectation is that institutional makers and exchange suspensions close the window before your order arrives. If tonight's tape proves surviving >3-second stale windows actually exist, build an event-driven only detector and run a strict, latency-adjusted 2-slate paper shadow (Dec 6 and Dec 13) before proposing live money.

Q1. Design Review: Event-Driven vs Continuous Triggers

Plain language: Build event-driven triggers only, firing strictly inside a short post-event window (0 to 20 seconds after a verified major state change) using IOC/FOK limit orders priced at model_fair - fee - 1.0c. Ban continuous sniping in v1.

Why Continuous Sniping Fails Here

Continuous sniping turns a latency-arbitrage test into a standalone live fundamental model competing against synced institutional makers on every routine 2nd-and-6 snap. You already proved pregame Kalshi NFL markets sit within ~1.5c of sharp consensus (inside the ~1.75c taker fee). During quiet live stretches, automated makers stay tightly synced to sharp live books. Whenever a continuous market-free state model disagrees with Kalshi by more than fee + 1.0c (~2.75c at 50/50) outside a fresh event, the disagreement is overwhelmingly unmodeled context (a starting lineman or QB limping off, coach signaling 4th-down intent, weather shift, or model curve error), not a stale quote. Continuous mode also burns polling credits on dead clock (huddles, TV timeouts) and fires straight into adverse selection whenever information hits the market before the play-by-play feed updates.

Failure Modes to Engineer Against in Event-Driven Mode

The Latency Inversion Trap (Flag/Review Adverse Selection): Institutional makers run sub-second venue feeds or courtside scouts; public or credit-polled APIs typically lag real-time plays by 5 to 25 seconds. Combined with a ~1.7-second submit path, if a quote still looks "stale" when your order arrives, there is a high probability that a penalty flag, booth review, or injury already reversed the play and the market knows something your feed has not printed yet.

Suspension Gaming and Cancel-First Speed Bumps: Live sports exchanges commonly suspend books on scoring/turnover snaps and apply brief order-acceptance delays (1 to 3 seconds) where resting makers can cancel before marketable taker orders match. This creates brutal asymmetric fills: on genuine stale quotes, makers cancel during the delay and you get zero fill; on flag-reversed or toxic quotes, makers leave the quote up and you fill 100% of the time.

Feed State Glitches: Out-of-order clock ticks, duplicate play IDs, or delayed possession flips after turnovers cause false triggers on prices that are already accurate.

Mandatory Design Guards for v1

Event whitelist only: Fire exclusively on verified high-impact events (touchdowns, field goals, safeties, turnovers, 4th-down conversion/failure, red-zone explosive plays ≥25 yards, and confirmed QB injuries).

Penalty and review suppression: Block firing if the play payload carries any flag, review, or incomplete-confirmation marker, and require exact sequence continuity (prev_state -> new_state) before computing fair value.

IOC/FOK strict limits only: Never allow a snipe order to rest on the book. If it does not fill immediately at or better than model_fair - fee - 1.0c, it must cancel on arrival so you never get picked off on a delayed flag.

Q2. Paper-Shadow Grading Bars (Before Proposing Live Money)

Plain language: Do not grade paper fills against the price visible at detection time T0; that simulates zero-latency fantasy fills. Every paper trigger must be graded strictly as a latency-adjusted fill against the actual executable Kalshi book observed at T0 + Δt, where Δt = measured order-path RTT + 1.0s buffer (at your current 1.7s submit path, grade against the book 2.7s to 3.0s after detection, marking the trigger MISSED if the market is suspended or the quote vanished during Δt).

Mechanical Pass Bars for Live-Money Proposal

Paper Shadow Length: 2 full Sunday 12-6 CT slates (Dec 6 and Dec 13) covering ≥12 distinct games. Calendar reality: Month 1 of your Feb 14 hurdle starts Dec 15, and only 5 regular-season Sundays remain after today (Dec 6 through Jan 3). Two clean slates is the tightest statistically defensible gate that still allows live execution before regular-season volume ends.

Snipe Frequency: ≥15 latency-adjusted executable triggers per Sunday 12-6 CT slate (≥45 total across the shadow; extend to Dec 20 if 2 slates land at 30 to 44). Below 15 fills/slate, realistic $50 to $100 depth at +2c to +3c net edge cannot move the needle on a $500/month hurdle.

60-Second Net Markout (after 0.07*P*(1-P) taker fee, vs mid at T0+60s): Median ≥+2.0c, Mean ≥+1.5c, 95% game-clustered LCB >+0.5c. Left-tail guard: p10 ≥−8.0c and ≤10% of fills printing <−5.0c. Primary truth metric. Proves you are beating the post-play repricing cleanly after fees and not bleeding out on flag/review traps.

Settlement Markout (after taker fee, vs 0/100 payout): Mean net settlement P&L ≥+1.0c/contract, with 95% game-clustered LCB ≥−1.5c (acknowledging high binary variance on 45 to 100 trades) AND mean settlement P&L within 1.5 standard errors of mean 60s markout. Note on metric hygiene: median settlement markout is meaningless on binary 0/100 contracts (it collapses to roughly +50c or -50c based purely on win rate). Use mean settlement edge plus Brier/log-loss parity against the 60s market to confirm 60s markout is real price discovery rather than temporary overshooting.

Minimum Executable Depth: Median ≥$100 resting at or better than limit price at T0+Δt, with ≥70% of triggers having ≥$50. Sub-$50 resting liquidity turns +3c edge into pennies per trade after partial fills and fees.

Single-Game Concentration: ≤25% of total cumulative 60s net markout from any single game (≤30% for settlement P&L) and ≤50% from any single slate. Prevents one broken feed or one crazy overtime game from disguising a flat strategy.

Q3. Scope: Sunday 12-6 CT vs SNF, MNF, and TNF

Plain language: Sunday 12:00 PM to 6:00 PM CT is strictly the right primary window. Primetime island games (SNF, MNF, TNF) are structurally worse for latency sniping and should not receive engineering or credit priority unless tonight's SNF measurement proves passive retail orders actually sit stale on island books.

Market-Structure Reasoning

Market-Maker and Attention Fragmentation: During the noon CT slate (6 to 9 concurrent games), secondary makers, semi-automated risk managers, and retail bettors are split across multiple screens during RedZone scoring bursts. On SNF, MNF, and TNF, 100% of institutional maker infrastructure, low-latency bots, and sharp syndicate attention concentrates onto a single game, compressing repricing windows and tightening suspension reflexes.

Event Density per API Credit: A Sunday 12-6 CT window packs 9 to 12 games (~80 to 120 major WP-moving events) into 6 hours. One primetime game delivers roughly 6 to 10 major events across 3.5 hours: roughly 10x worse event density per hour of live odds/play-by-play credit burn.

The One Counter-Force (Retail Depth): Island games pull higher retail volume into a single order book, producing thicker resting dollar depth at top of book. That only helps you if passive retail limit orders survive past Kalshi's automated sweepers for >3 seconds after a big play. Tonight's SNF read-only capture tests that exact hypothesis for free; treat primetime as a conditional add-on only if 12-6 CT validates first.

Mandatory Calendar Warning

Count the remaining Sundays carefully against your February 14, 2027 hurdle. After today (Nov 29), only five regular-season Sundays remain (Dec 6, Dec 13, Dec 20, Dec 27, Jan 3). Month 2 of your hurdle (Jan 15 to Feb 14, 2027) contains zero multi-game 12-6 CT NFL Sundays (only 7 playoff games total: Divisional, Conference Championships, Super Bowl). Even if NFL live sniping validates cleanly, it cannot carry Month 2 alone; treat it as a December/early-January profit bridge whose event-sniping architecture must port to NBA if it proves out.

Q4. Kill Criteria (Tonight's Measurement + Upcoming Paper Shadow)

Plain language: Split the kill switch into two mechanical gates. Tonight's read-only tape decides whether a tradeable window exists at all before you build the live state model; the Dec 6 and Dec 13 shadow decides whether your latency-adjusted execution survives adverse selection.

Gate A: Kill Outright Tonight (Nov 29, Post-SNF) Before Building the Model

Kill the lane immediately if any one of these four conditions hits on today's 12-6 CT measurement tape:

Latency Wall: Median time from your feed printing a major event (TD, turnover, starter injury) to Kalshi repricing within fee + 1.0c of the new consensus/market level is <3.0 seconds, OR <15% of major events remain executable and stale by > fee + 1.0c at T_feed + 3.5s. (With a 1.7s submit path plus ~0.5s detection overhead, sub-3s windows are physically unreachable without paid colocation/websocket infrastructure.)

Suspension Wall: Kalshi suspends the market (or spreads widen past 10c) on ≥80% of major events before your feed prints the event, and reopens already repriced within fee + 1.0c.

Volume Floor: Fewer than 10 unsuspended, > fee + 1.0c stale-price opportunities survive to T_feed + 2.5s across the entire Sunday 12-6 CT slate.

Depth Mirage: Across opportunities surviving to T_feed + 2.5s, median executable resting depth at the stale price is <$25, OR total theoretical gross slate EV (sum(net_edge * resting_depth)) across all 12-6 CT games is <$50.

Gate B: Kill Outright During Paper Shadow (Dec 6 and Dec 13)

If tonight's tape passes Gate A and you build the paper shadow, kill the lane immediately if any one of these conditions hits:

Early Hard Kill (After Slate 1, Dec 6): Mean latency-adjusted 60-second net markout is <−1.0c across ≥15 triggers (proves structural adverse selection / flag traps), OR fewer than 5 latency-adjusted executable triggers fire across the entire 12-6 CT slate. Do not burn Dec 13 on a visibly toxic or empty pipe.

Full Shadow Kill (After Slate 2, Dec 13):

Cumulative latency-adjusted executable triggers <30 across both Sundays.

Mean 60-second net markout ≤+0.5c, OR 95% game-clustered lower confidence bound ≤0.0c.

Toxic adverse-selection tail: >15% of latency-adjusted fills print 60-second net markout <−5.0c.

Capacity collapse: Median executable depth at T0+Δt is <$50 (implying realistic net profit capacity <$100/month across 4 Sundays).

Order-Path Latency Wall: If tonight's tape shows the surviving window is narrow (3.0s to 4.5s) and an API submit-path audit before Dec 13 cannot cut order submission RTT from 1.7s down to <0.8s, kill the lane rather than deploying into guaranteed cancel-first adverse selection.
