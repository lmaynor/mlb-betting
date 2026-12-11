# Kalshi NBA Prop Singles TAKER Desk (Shadow)

Status as of Nov 29, 2026, ~10:30 PM CT: built, validated, and running in shadow mode. No orders, no credentials, public GET endpoints only. Live arming is a separate owner step that has not been taken.

## The short version

- The desk takes (crosses) Kalshi KXNBAREB markets when our strike probability beats Kalshi's takeable price by at least 2.5 points after the exact taker fee. It sizes at quarter Kelly on the market-blended probability, with same-player exposure treated as one combined position.
- One hard constraint shapes everything: the validated model's probabilities for a slate only exist the morning AFTER its games, because the BettingPros daily file the model scores lands once, at about 13:02 UTC the next day. So tonight the desk banks pregame Kalshi books for the Nov 30 and Dec 1 slates, and each slate's shadow decisions are produced by replay the next morning. A same-day pregame version needs a probability bridge that has not been built or validated yet (specified below).
- Validation replay on the Nov 28 slate (the most recent slate with both probabilities and any Kalshi price record): 601 contract evaluations, 13 shadow fires, $249.87 of would-be stake, graded result minus $68.04 on 11 graded fires (2 ungraded). All 13 fires were over bets. An independent calibration check on Nov 27 and 28 explains the direction: the model's repriced surface overstates over-probabilities in the 0.20 to 0.45 range by roughly 4 to 9 points on those two slates. Small samples, one slate of fires: this is evidence to accumulate, not a verdict. It is also exactly what a shadow desk exists to measure before any money moves.

## What this desk is not

- It is NOT Book A. Book A is the resting, edge-only KXNBAREB lane inside the Kalshi singles study, governed by the Dec 2 checkpoint (N5 markout bar, capacity bar). This desk is the taker side. The study, its captures, and its protocol were not touched.
- It is not the NBA game-line paper desk or the Dec 2 to 4 engine. Different surface (player props), different probability source (the Build 1 rebounds close predictor).
- Points (KXNBAPTS) is NOT admitted. The family switchboard in desk_core.py carries it as present-but-refused: no validated fundamental Points model exists, and the core will not evaluate it until a probability provider is registered for it. Admitting it later is config plus a provider; the decision core does not change.

## Design

Directory: `props_taker_desk/` in this folder.

| Piece | File | Job |
|---|---|---|
| Probability provider | `probabilities.py` | Scores a slate with the frozen STACK+E model and emits one row per evaluated player-game |
| Decision core | `desk_core.py` | Family admission, gate, blend, sizing, exposure caps. Pure functions, no IO beyond config |
| Witness | `witness.py` | BestBook sportsbook panel (live) or BettingPros panel anchor (replay); never a model input |
| Blend weights | `blend_weights.json` | Per-family model weight and per-book witness weights. PROVISIONAL, see below |
| Main loop | `desk.py` | Discovers pregame slates (ESPN), banks books, builds probabilities when files land, evaluates, logs |
| Replay | `replay.py` | Re-runs the desk rule over a past slate using Kalshi candlesticks |
| Validation | `validate_extraction.py` | Parity, repricer identities, surface calibration |
| Supervisor | `run_props_taker_desk.sh` | flock single-instance, restart on crash, hard stop 2026-12-16T08:00Z |

Running state: launched Nov 30, ~04:21 UTC. The fleet watchdog itself started it from the registry entry (name `nba-props-taker-desk`, capture-class, proof file `props_taker_desk.log`, 1800s freshness), which also proves the registry wiring works end to end. First cycles: 26 pregame games covered, 57 KXNBAREB tickers banked, book tape growing in `props_taker_books.jsonl`.

Desk state is its own: probabilities, crosswalk state, injury cache, and decisions live under `props_taker_desk/` and nothing writes into the rebounds shadow's directory.

## Probability extraction

The brief's warning was correct: the shadow emits bet/no-bet on sportsbook lines, not a Kalshi strike surface. The extraction built here is the shadow's own machinery, reused rather than reinvented:

1. `probabilities.py` mirrors the prediction half of the shadow's `score_shadow_day` step for step (same daily BettingPros file, same open/close panel build, same feature build, same frozen artifact: GLM + calibration + phi table, fit cutoff Nov 25). It emits, per player-game: the sportsbook open line, the model's P(over the open line) `p_glm`, the implied NegBin mean, the injury context, and whether STACK+E itself fired.
2. Strike probabilities come from `reprice_rebounds_nbinom`, the exact function the shadow's Kalshi mapper uses: invert `p_glm` at the open line through a negative binomial (phi from the frozen phi table) to an implied mean, then evaluate the count distribution at any Kalshi floor strike. P(YES on floor strike s) = P(rebounds > s).
3. The desk emits probabilities for EVERY evaluated player-game, not only STACK+E fires. The fire rule is the sportsbook bet-selection rule; the desk's gate is probability versus Kalshi price, which is a wider and different set. The two must not be conflated, and decision rows record `stack_e_fired` so the overlap can be measured.

### Validation of the extraction (`validation/validation_report.json`)

- Parity: on 2026-11-27, the provider's `p_glm` matches the shadow's saved smoke panel exactly (max abs diff 0.0 across all 139 shared player-games; `p_open` also exact). The provider emits the full 153-row panel; the shadow's saved panel is a filtered subset.
- Repricer identities: repricing to the open line returns `p_glm` with max error 0.0; zero monotonicity violations across 1,084 strike evaluations.
- Surface calibration (Nov 27 + 28 panels, 218 player-games, strikes at open line −2..+2): model Brier 0.1922 vs the market's own repriced surface 0.1915, a tie within noise. Reliability by bin shows the shape that matters: predicted 0.277 realized 0.190 in the 0.20 to 0.35 bin; 0.393 vs 0.357 at 0.35 to 0.45; near-perfect 0.45 to 0.80; 0.849 vs 0.903 at the top. On these two slates the surface runs hot on mid-range overs and slightly cold at the very top. Mean predicted over-rate 0.503 vs realized 0.471.
- Caveat carried from the shadow's own design: the mapper (and therefore this desk) reprices from raw `p_glm`, not the calibrated head. The calibration gap above is measured on exactly the quantity the desk trades, so it is the right gap to watch as slates accumulate.

## Decision rule as implemented

Per contract (player, strike, side), evaluated on every fresh pregame book:

1. Book checks: two-sided book present, book age at most 180s, takeable ask inside the 0.20 to 0.80 band (the live-props ruling's entry band), at least 1 contract of depth at the ask. Depth comes from the resting bids on the opposite side (orderbook_fp semantics, same as the Stage 0 audit).
2. Injury veto: the contract is passed only when the player's OWN injury status worsened after the sportsbook open (the detail string's `own:` entries: to Out, Doubtful, or Questionable). Teammate changes (`tm(...)` entries) do NOT veto: a teammate going out is the model's opportunity context and is inside its evidence base. The full injury context string is logged on every evaluated row either way. (First implementation vetoed on any flag; on Nov 28 that suppressed 70 percent of the surface, including spots the model is specifically built to price. The own-only rule suppressed 44 of 601.)
3. Trigger (probability-first): model net edge = our P(side) − ask − exact taker fee per contract, fee = ceil to the centicent of 0.07 × P × (1−P) at multiplier 1.0 (the shadow's convention; `mlb.execution.kalshi.fees.taker_fee`). FIRE requires net edge at least +2.5 points. Net edge between 0 and +2.5 is logged as NEAR_MISS. The sportsbook panel never triggers anything.
4. Blend and sizing: the witness panel's fair P(over) at the strike (each book devigged, repriced to the strike through the same NegBin machinery, combined by the config weights) blends with the model prob in logit space: logit(p) = logit(market) + c × (logit(model) − logit(market)). Quarter Kelly on the blended probability at the all-in cost (ask + fee), bankroll $1,000, per-bet cap 5 percent. If the blend does not beat the all-in price, size is zero (FIRE_BLOCKED_BLEND: the trigger fired on the raw model prob, the blend vetoed the size; the disagreement is the log-growth doctrine working as written). If no witness exists, size is zero (FIRE_NO_WITNESS).
5. Correlated exposure (log-growth rule 5): all strikes and sides on one player-game are one combined position. The group's total shadow stake is capped at 5 percent of bankroll ($50) and the slate day at 25 percent ($250); excess fires are scaled down (FIRE_CAPPED_EXPOSURE) or zeroed (FIRE_BLOCKED_EXPOSURE). This cap is the conservative v1 approximation. The exact joint Kelly over the player's own NegBin count distribution is computable from the same machinery and is the named upgrade.
6. Refire control: same ticker and side cannot fire twice within 15 minutes unless the ask improves by at least 1 cent.
7. Logging: every FIRE-class row (FIRE, FIRE_CAPPED_EXPOSURE, FIRE_BLOCKED_BLEND, FIRE_NO_WITNESS, FIRE_BLOCKED_EXPOSURE, FIRE_SUPPRESSED_COOLDOWN) and every NEAR_MISS is written to `shadow_decisions.jsonl` with our prob, Kalshi bid/ask, fee, blend prob, blend weights version, witness summary (book count, weighted and median panel prob, range), size, and reason code. Plain passes are counted per cycle in the desk log rather than written individually; at roughly 600 evaluations per slate that file would be noise, and every pass reason is recoverable from the banked books plus the probability files.

Pregame only: once ESPN marks a game in progress, the live loop stops evaluating it. In-play prop taking is Phase 2 under the live-props ruling and is not shadowed here either.

## Blend weights: PROVISIONAL

Owner decision, Nov 29, 2026: the desk's blend weights are provisional. A dedicated weights study, launched the same night, is deriving per-family blend weights from our own BettingPros bank and scoring Matt Downs' published prop weights head-to-head on the same walk-forward test. Its recommendation goes to the owner before any weights are adopted.

Implementation: weights live in `blend_weights.json`, not in code. Per family it carries the model weight `c` and per-book witness weights. The desk reads it at process start; changing weights is an edit plus a restart, and every FIRE-class decision row records the weights version it was sized under.

The provisional set shipped tonight:

- Model weight c = 0.14 for rebounds: the repo's existing walk-forward constant for NBA rebounds (BLEND_C_BY_SPORT_STAT). It was measured for the research engine, not for this desk's STACK+E strike surface; the study re-derives it for this surface. Verified tonight: the config-driven blend is bit-identical to the repo table path at this value.
- Book weights: uniform (1.0 for every book). No per-book evidence exists yet, so the witness aggregate is a plain weighted mean of devigged, strike-repriced book probs, with the median still reported alongside. Inventing per-book weights ahead of the study would be decoration, not evidence.

Nothing in the gate, the fee math, or the sizing depends on these weights being final; only the blend and the witness aggregate consume them.

## Validation replay: Nov 28 slate

Why Nov 28 and not Nov 29: the brief asked for a Nov 29 replay, and Nov 29 cannot be replayed tonight for two independent reasons. Its probabilities do not exist until the BettingPros file lands Nov 30 at about 13:02 UTC, and no pregame Nov 29 KXNBAREB books were captured anywhere (the props poller's tape for Nov 29 is empty; it only ran in-play windows on later slates, one strike per player). Nov 28 is the most recent slate with model probabilities, and its Kalshi prices survive only as hourly candlesticks via the public API. `replay.py --date 2026-11-29` becomes runnable on Nov 30 after about 13:05 UTC, and every later slate is replayable at full book granularity from the desk's own tape.

Replay semantics, stated plainly: decision book = the last hourly candle that closed before tip (yes_ask close as the takeable price); depth is not in candles, so sizes are upper bounds; one decision per (player, strike, side); witness = the BettingPros panel's fair open prob repriced to the strike (the shadow sizing's own anchor); the desk's exposure caps applied; fires settled against actual rebounds from the boxscore asset.

Results (`replay/replay_summary_2026-11-28.json`, full rows in `replay/replay_decisions_2026-11-28.jsonl`):

- 75 probability rows, 601 contract evaluations. Reason counts: PASS_PRICE_BAND 252, PASS_NO_EDGE 187, NEAR_MISS 45, PASS_INJURY_FLAG 44, FIRE_BLOCKED_EXPOSURE 39, REPLAY_NO_CANDLES 21, FIRE 10, FIRE_CAPPED_EXPOSURE 3.
- 13 fires, all YES (over), total stake $249.87 (the $250 day cap bound exactly). Graded P&L: **minus $68.04** on 11 graded fires ($200.04 graded stake). Two fires on Moussa Diabate ($49.83) are ungraded: his boxscore row exists with an empty rebounds cell, and grading an ambiguous DNP as a loss would manufacture evidence.
- The two wins were the two highest-conviction overs (Day'Ron Sharpe over 7.5 at 0.42, model 0.574, actual 12, +$64.18; Julius Randle over 5.5, +$7.97). The losses concentrate where the calibration check says the surface runs hot: model probs 0.27 to 0.61 at low strikes on bench players (Mikel Brown Jr., Sion James, Kelly Oubre Jr.), plus Naz Reid, whose three strikes all fired into a 4-rebound night and were only contained by the group cap.
- Read: the machinery is faithful (caps bit, vetoes bit, the blend vetoed nothing here because the trigger population was already model-long). The signal content on this one slate is negative and one-sided, consistent with the independently measured surface bias. One slate, 11 graded fires: this neither kills the lane nor argues for arming it. It argues for exactly what is now running: banked books and accumulated replays under the Dec 13 shadow read.

## Which slates run, and when

- Nov 29 slate: probabilities land Nov 30 ~13:02 UTC; replay runnable after that (`replay.py --date 2026-11-29`, candlestick books).
- Nov 30 slate: books are banking now from the desk's own poller (full strike ladders, all listed players in covered events, not just starters). Probabilities land Dec 1 ~13:02 UTC; replay then runs at full book granularity against `props_taker_books.jsonl`.
- Dec 1 slate: same pattern, one day later. Books banking from tonight.
- Live (same-day, pregame) decisions: not possible on the validated path until a pregame probability source passes parity. The named next build is a bridge from the hourly BettingPros live feed (`Odds/bettingpros_live/nba/latest.json`, Odds-API shape, per-book prop quotes): accumulate its snapshots across a day, synthesize the panel the model expects, and prove or kill the bridge by comparing its Nov 30 probabilities against the true Nov 30 panel scored Dec 1 (the same row-for-row parity standard used tonight). If parity passes, Dec 1 slate probabilities could be served pregame on Dec 1 evening. Until then, any pregame probability would be an unvalidated feature definition wearing the frozen model's name, and this desk will not ship that.

## Evidence this desk produces

For the Dec 2 Book A checkpoint (which judges the resting lane on its N5 markout and capacity bars; this desk replaces neither):

- A taker-side counterfactual on the same family and overlapping slates: how often Kalshi's pregame KXNBAREB book sat at least 2.5 points stale against the validated probability, at what prices, in what sizes, and what crossing it would have returned. If Book A fails its bars while the taker side shows repeated, capturable staleness, the family conversation is about mechanism, not about the probability. If both sides show nothing, that is family-level evidence too.
- The near-miss band (45 on Nov 28) measures how much flow sits just under the bar, which is the input for any future bar-setting discussion.

For the Dec 15 live-props liquidity gate:

- A pregame book tape for KXNBAREB (and, through the existing props poller, the in-play tape) with full ladders and depth at the ask: openness, spread, and depth distributions for the rebounds family from Nov 30 forward, banked by a process that will still be running at the gate (hard stop Dec 16).
- Pregame staleness base rates for rebounds: the share of evaluations with model net edge at or above the fee + 2.5c bar, by price band. The gate's stale-book criterion is stated for live minutes; the pregame analogue is the closest available prior until Phase 2.

Owner decision, Nov 30, 2026: STACK+E is ratified as a Month 1 market-microstructure exception (RUL-20261130), tradable live only under the ruling's amended-Q2 canary conditions and strictly under the consensus floor; see BRIDGE.md, Owner decisions (Nov 30, 2026).

## What a live canary would require beyond tonight

1. Owner arming decision, separate from this build, with the Dec 13 STACK+E decision read in hand and the accumulated desk replays (Nov 29, 30, Dec 1, and onward) graded.
2. A pregame probability path that has passed parity (the bridge above), or an explicit owner decision to run the canary in next-morning replay-confirmed mode only, which is not live taking at all.
3. The weights study's recommendation adopted or the provisional weights explicitly ratified by the owner for the canary.
4. An executor: the desk deliberately holds no credentials and places no orders. The NBA executor lane (built dark, two-key live lock) is the natural home; it would consume this desk's decision rows rather than reimplementing the rule.
5. Canary sizing and stops set by the owner (the shadow rule's $1,000 bankroll, $50 group cap, $250 day cap are paper parameters, not a live risk decision), plus the fleet rule from the Nov 29 NFL session: any live-money process gets a flock supervisor and watchdog coverage before money is armed, and stays out of fleet auto-relaunch.

## Defect found in passing (not fixed here)

The rebounds shadow's own Nov 28 slate scored zero fires because its panel was empty, not because the model saw no edge. Cause: `game_matches_nba.csv` rows for the five Nov 28 events were persisted with no game_id by an extension run that happened before the day's boxscores landed, and `extend_nba_crosswalk` treats existing event rows as known and never rematches them. The desk's provider repairs its own state copy (unmatched rows are dropped so the matcher retries; with the repair, Nov 28 yields 75 evaluated player-games and 1 STACK+E fire). The shadow's state carries the same poisoned rows, so any future shadow day whose events were pre-registered before boxscores land can silently score empty. Whether and how to repair the shadow's state is the parent's call; it bears directly on the Dec 13 decision read, since Nov 28 currently reads as a no-edge day in the shadow's log when it was actually a no-data day.
