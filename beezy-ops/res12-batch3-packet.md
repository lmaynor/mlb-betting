# RES-12c — Batch 3 packet (Modules 7, 8, 9 + Module 10 test 4)

Coordinator packet for the agy (Gemini Flash) Batch 3 run.
Source spec (read it, Modules 7–10): ~/workspace/beezy/argon-rulings/RUL-20261117-profitable-market-spec-verbatim.md
Worktree: ~/workspace/mlb-betting-res12, branch feat/res-12-profitable-market-engine.
Batches 1–2 are already built here: ev/capability_mask.py (CapabilityDecision, apply_capability_mask),
ev/lambda_crossing.py, ev/tail_taker_layer.py, ev/combo_taker_scanner.py, ev/kalshi_rfq_pricer.py (fixed),
ev/sgp_book_pricer.py (copula_joint), ev/sgp_proxy_builder.py, ev/props.py ladder_devig_fair.
Luc's decisions on record: D_strike = (1+tau)/P_lambda (accepted); nba_dd_proxy + nfl_td_yds_stack kept.

## PRE-CHECKS (verified by the coordinator on disk — do not contradict these)

1. `ev/novig/map.py` is 90 lines, NFL-only. `STAT_BY_TYPE` has exactly 5 NFL stats
   (rec_yds, rush_yds, pass_yds, receptions, pass_tds). `event_index()` is NFL-only:
   `ev/sports/nfl.py` TEAM_NAMES is the ONLY team-name table in the repo (nba.py / nhl.py have none).
   `NovigLeg` has NO depth fields today.
2. `load_novig_legs` is NOT in map.py — it lives in `ev/novig/exec.py` (line 65) and is hardcoded to
   `list_events("NFL")` / `list_markets("NFL")`. **exec.py is FENCED (see below) and must not be edited.**
   Therefore the Module 7.1 expansion lands in map.py as NEW sport-keyed tables and a NEW
   sport-parameterized mapping helper that takes a caller-supplied events index. Do NOT mutate the
   legacy `STAT_BY_TYPE` dict and do NOT change `map_prop_market` or `event_index` behavior —
   the live NFL loader reads them.
3. Liability caps: `ev/novig/liability.py` LiabilityConfig defaults are bankroll $1000 with
   per_bet 1% ($10), per_player 1.5% ($15), per_game 3% ($30) — matching the spec's $10/$15/$30.
   liability.py is FENCED; the waterfall takes caps as INPUT CONSTANTS, never edits them.
4. `mlb_core/risk/exposure.py` is DB-backed and MLB-specific (bets table). The Module 8 two-sleeve
   ledger must be implemented as PURE functions inside `ev/futures_sleeve.py`. Add NOTHING to
   exposure.py unless a genuine need appears; if it does, new pure functions only, no behavior change.
5. `mlb_core/risk/gates.py` is 57 lines with a single function `is_suppressed()` (GCS-backed).
   The Module 9 decay circuit breaker goes in as NEW PURE functions that take rolling metrics as
   arguments — no GCS reads or writes in the new code, no change to `is_suppressed`.
6. `scripts/discovery_screen.py` does NOT exist on this branch (the branch base predates RES-09,
   whose version of this screen exists on current GitHub main). Create it here per Module 9;
   a reconciliation with the RES-09 version is expected at rebase time. Do not try to fetch main.
7. Devig helpers: `mlb_core/odds/utils.py` already has devig_two_way (method="log" = Power) and
   devig_three_way (method="power"/"shin"). Check for an existing generic n-way power devig before
   writing one; if none exists, implement the small n-way solver (sum_i q_i^k = 1) locally inside
   ev/futures_sleeve.py. Power devig for props = devig_two_way(..., method="log"); the Batch 1
   `ladder_devig_fair` helper in ev/props.py already routes skewed ladder rungs.
8. Novig marketType strings for NBA/NHL/MLB are NOT verified against the live catalog anywhere in
   this repo. Use the existing SNAKE_UPPER convention (e.g. SHOTS_ON_GOAL, POINTS, REBOUNDS) and mark
   every non-NFL entry `# UNVERIFIED marketType string — confirm against live Novig catalog` in a
   comment. Mapping stays fail-closed (MapFail), so an unverified string can never mis-map a market.

## SCOPE

### Module 7.1 — ev/novig/map.py expansion (additive only)
- New `STAT_BY_TYPE_BY_SPORT: dict[str, dict[str, str]]` keyed by sport ("nfl", "nba", "nhl", "mlb").
  NFL entry: the existing 5 PLUS `pass_comp`, `rush_att`, `anytime_td` per spec.
  NBA: points, rebounds, threes, assists, pra, pr, pa, ra, blocks, steals.
  NHL: sog, saves, goals, assists, points, blocked_shots.
  MLB: k, outs, hr, tb, hits, sb, nrfi, f5, game (nrfi/f5/game are game-level markets — map them as
  stat keys on a game-level leg shape or mark them clearly as game markets in the table comment;
  do not force them through the player-prop description parser).
- New sport-parameterized mapping helper (e.g. `map_prop_market_for_sport(m, events, sport)`) that
  reuses the existing strict validation shape (status OPEN, half-point strike for O/U props,
  description/strike/type agreement, exactly Over/Under outcomes, voids check) but reads the
  sport's stat table. The events index is supplied by the caller (this branch has no NBA/NHL/MLB
  team tables — do not invent team-name maps).
- Depth persistence at the map layer: add `ask_size`, `bid_size`, `quote_ts` as OPTIONAL fields
  (default None) at the END of the `NovigLeg` dataclass, and have the NEW helper populate them
  when the raw market dict carries them (look for outcome-level size/price fields and a market
  timestamp under tolerant key names). Existing construction of NovigLeg must keep working
  unchanged. Do not restructure any collector.

### Module 7.2 — CREATE ev/novig/waterfall.py (pure decision function, NO orders)
Implement `evaluate_waterfall(...) -> WaterfallDecision` (dataclass: state, rationale/reason_code,
p_fair_floor, p_bid | None, notional, cancel_resting: bool as DATA only).
Anchor: `P_fair_floor = min(P_cons, P_blend)`, valid only with n_books >= 4 and disp <= 0.06.
Evaluate in this order:
- STATE 4 ABSTAIN first when any abstain condition holds: n_books < 4, disp > 0.06,
  |P_model - P_cons| > 0.15, or inside a 20-minute post-injury-news blackout (input flag/timestamp).
- STATE 1 TAKER: fee_charged == "WHEN_LIVE", L1_ask_dollars >= 25.0, and
  P_fair_floor - P_novig_ask >= 0.025. Decision carries cancel_resting=True as data (a wide bid
  never blocks a cheap ask).
- STATE 2 MAKER_WIDE_STINK_BID: State 1 did not fire, yes_spread >= 0.08, |P_model - P_cons| <= 0.15,
  and (lineup_confirmed OR delta applied). delta = max(0.035, delta_0 + 0.50*disp_books +
  delta_time + delta_news); delta_0 = 0.025 for count props, 0.035 for yardage/saves props
  (input: stat kind); delta_time = +0.015 if minutes_to_start > 180; delta_news = +0.020 if any
  teammate Questionable. P_bid = min(floor_to_0.005_tick(P_fair_floor - delta), P_novig_bid + 0.010).
  Emit the bid decision ONLY if P_bid >= P_novig_bid (Q = 0 rule); otherwise return State 2 with a
  no-bid rationale (or fall through per your documented choice — state it in the docstring).
  Notional $5.00; caps as input constants (per_bet $10, per_player $15, per_game $30, matching
  liability.py defaults — take them as parameters with those defaults, do not import-edit liability).
  If minutes_to_start < 5, decision must carry cancel_resting=True (T-5m hard-cancel as data).
- STATE 3 WITNESS_SINK_A: yes_spread < 0.08 (tight) and neither side cleared State 1. Rationale
  records that the de-vigged Novig midpoint feeds consensus at 2.0x weight (data only — do not
  wire it into any consensus code).
The module must import NO venue client and make NO network/order calls. Pure inputs -> decision.

### Module 7.3 — CREATE ev/news_sniper.py (library only, NO poller/daemon)
- Dataclasses for an availability transition event (player/team, sport, prev_status, new_status,
  news_ts, source) and a quote snapshot (venue/book, game_key, player_norm, stat, line, side,
  price/ask, quote_ts).
- `find_stale_quote_candidates(events, quotes, window_minutes=10)`: for each transition to OUT
  (or backup-goalie-confirmed), return candidates whose quote_ts PREDATES the news_ts and whose
  game/player matches the transition's scope, inside the [news_ts, news_ts + 10m] evaluation window.
- Accept an optional `recompute` callback (player/game -> new P_lambda) and, when supplied, attach
  the recomputed P_lambda to the candidate; when absent, candidates are returned with stale quotes
  flagged only. No timers, no loops, no fetching.

### Module 8 — CREATE ev/futures_sleeve.py (pure functions over supplied snapshots)
- Sleeve split: SLEEVE_A_DAILY_TURNOVER share in [0.80, 0.85], SLEEVE_B_SWING_FUTURES = 1 - A.
  `sleeve_allocation(total_bankroll, sleeve_a_share=0.825) -> (a_dollars, b_dollars)` with
  validation of the share band.
- `bank_futures_board(snapshots)`: pure normalizer over supplied snapshot rows (venue, series/market,
  outcome, implied prob q, ts) -> board rows grouped by market with n-way Power-devigged fair
  probabilities (reuse existing helpers / local n-way solver per pre-check 7). No fetching.
- Entry gate: `evaluate_futures_entry(p_sim, q_market, ev_net)` -> fires iff
  |P_sim - q_market| >= 0.080 AND EV_net >= 0.12. Also provide `futures_ev_net(p_sim, q)` helper
  (decimal-payout EV: p_sim / q_market - 1 for a YES buy; document the NO-lay symmetric form).
- Exit: `take_profit_exit_price(q_entry, p_sim) = q_entry + 0.75 * (P_sim - q_entry)`.
- Position record dataclass (market, side, q_entry, p_sim, exit_price, sleeve="B") — data only,
  no order placement, no venue calls.

### Module 9 — CREATE scripts/discovery_screen.py (offline; --synthetic dry-run)
- Cell screen over supplied/loaded rows: eligibility >= 4 two-sided books, >= 1,000 settled rows,
  >= 40 game dates per (league, stat) cell.
- Pipeline per cell: capability mask (ev/capability_mask.py), Power devig (method="log"),
  walk-forward Empirical-Bayes logit blend logit(P_blend) = a + b*logit(P_cons) +
  c_stat*(logit(P_model) - logit(P_cons)) fit on earlier dates, evaluated on later dates.
- Four game-clustered metrics: c_stat with t-stat (G-1 dof), paired Delta LL vs de-vigged
  consensus, blend ECE, and control-subtracted best-price ROI at close AND at first-passage
  lambda-crossing (reuse ev/lambda_crossing.py where it fits; a simplified first-crossing over
  supplied snapshot series is acceptable — document which).
- `classify_cell(metrics, p4_roi)`: MODEL_CONFLUENCE_ACTIVE iff c_stat >= 0.25 AND t >= 2.0 AND
  Delta LL < 0 AND ECE <= 0.015 AND Delta ROI_model >= +0.020. Else if P4 consensus-outlier ROI
  >= +0.025: CONSENSUS_OUTLIER_ONLY with c_stat clamped to 0.0. Else INACTIVE/NO_ROUTE
  (name it clearly).
- CLI with `--synthetic` mode that generates a small deterministic synthetic dataset and runs the
  whole pipeline printing the classification table. Default mode must refuse to run without an
  explicit input path (no production bucket access in this batch — no GCS reads at all).
- Decay circuit breaker: NEW pure functions in mlb_core/risk/gates.py —
  `rolling_decay_status(ece_28d, delta_ll_28d, c_stat, *, ece_limit=0.015, ll_limit=0.002)` returning
  a decision (ok / center / clamp) and `logit_intercept_centering(pairs)` computing the 28-day
  rolling log-odds intercept shift from supplied (p_pred, y) pairs, plus an `apply_centering(p, shift)`
  helper. Rule: ECE > 0.015 -> apply centering; if Delta LL > +0.002 persists -> clamp c_stat to 0.0.
  Pure functions only; `is_suppressed` untouched.

### Module 10 — CREATE tests/test_sgp_and_waterfall.py
- Waterfall: TAKER assigned when P_fair_floor - ask >= 0.025 at $0 pre-game fee (WHEN_LIVE,
  L1 ask $ >= 25); MAKER_WIDE_STINK_BID at Q=0 when yes_spread >= 0.08 post-lineup (assert P_bid
  formula + tick floor + P_bid >= book bid in the fixture); tight spread (< 0.08) routes to
  WITNESS_SINK_A; ABSTAIN on n_books < 4 and on disp > 0.06 (separate cases).
- SGP half of Module 10 test 4: sgp_book_pricer recovers (rho_hat, h_hat) within 0.01 on synthetic
  FanDuel quotes via fit_book_sgp_params, and the 10+ Reb + 10+ Ast proxy (+1850) is flagged over
  standalone Triple-Double (+1350) — reuse the existing Batch 2 pricer APIs; if an equivalent test
  already exists in tests/test_sgp_book_pricer.py, write only the missing half and say so.
- Futures: entry gate fires at |P_sim - q| = 0.09 with EV >= 12% and does NOT fire at 0.07 or at
  EV < 12%; exit price math exact (q=0.40, P_sim=0.56 -> 0.52); sleeve split respects the band.
- Discovery: classify_cell promotes a passing metrics dict to MODEL_CONFLUENCE_ACTIVE, routes a
  failing-c_stat cell with P4 ROI 3% to CONSENSUS_OUTLIER_ONLY with c_stat 0.0, and the
  --synthetic path of the screen runs end-to-end on a tiny fixture (call the underlying function,
  not a subprocess, if cleaner).
- Decay breaker: ECE 0.02 -> center decision; Delta LL 0.003 after centering -> clamp to 0.0;
  healthy metrics -> ok and c_stat unchanged.

## HARD FENCES (violating any of these fails the batch)
- DECISION-ONLY: no order placement/posting/cancellation calls, no venue client imports in new code.
- DO NOT EDIT: ev/novig/exec.py, ev/novig/gate.py, ev/novig/liability.py, ev/novig/client.py,
  ev/novig/paper_orders.py (NOV-03 gated window to Nov 28). Their diffs must stay EMPTY.
- No deployment, no Cloud Run jobs, no schedulers, no crons, no GCS access in new code.
- No wiring into live/served paths, officials, AUT-01, RES-11, PRD-04. New modules are imported
  by nothing in production paths.
- No TypeScript/site changes. No fetch, no rebase — the branch base is stale by design in this run.
- Existing-file edits (map.py, gates.py only, plus exposure.py only if genuinely needed) must be
  additive with zero behavior change to existing functions.

## VERIFY BEFORE YOU FINISH
Run with ~/workspace/.minutes-venv/bin/python -m pytest (or the repo's usual venv):
tests/test_sgp_and_waterfall.py (new) plus tests/test_capability_mask.py tests/test_lambda_crossing.py
tests/test_tail_and_combo_taker.py tests/test_sgp_book_pricer.py and any existing novig tests
(tests/test_novig*.py if present). Report exact pass/fail counts. Known pre-existing failures on
this stale base: 3 TestExposureCap failures in tests/test_odds_math.py — do not chase them.
