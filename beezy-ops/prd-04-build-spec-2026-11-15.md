# PRD-04 build spec: consolidated binding configuration (Nov 15, 2026)

Luc ADOPTED the full configuration on Nov 15, 2026, CLV bar included. Sources: RUL-20261115-prd04-officials-scope (round 1), RUL-20261115-prd04-officials-scope-R2 (round 2), RUL-20261115-prd04-officials-scope-R3 (round 3). Verbatim rulings in ~/workspace/beezy/profitability/. Evidence annex: ~/workspace/beezy/prd-04-market-evidence-annex-2026-11-15.md. Calibration replay: ~/workspace/beezy/prd-04-threshold-calibration-2026-11-15.md.

## Hard requirement: shadow mode first

Everything in this spec ships behind a shadow flag. The new gate computes and logs would-be officials alongside the live ones; the live Daily Card does not change until the 7-day shadow bars pass and Luc approves the cutover. No slice may alter live card behavior on merge.

## Slice 1: Blend unification, caps, tiered gate (shadow)

1. Unify blend weights onto the live walk-forward table in ev/daily_projections.py (BLEND_C_BY_SPORT_STAT). Retire mlb_core/risk/calibration.py BLEND_C as a live input. In the unified table: NBA assists = 0.00; every unfitted market = 0.00; nhl:sog = 0.30 and nhl:saves = 0.15 flagged "prior_pending_board_fit".
2. Add a real blended-EV cap: officials require 0.025 <= blend_ev <= 0.100 (MAX_BLEND_EV = 0.100; the floor already exists as OFFICIAL_MIN_BLEND_EV).
3. Odds ceiling: MAX_OFFICIAL_AMERICAN_ODDS = +500. Existing 10% EV caps stay absolute.
4. Tiered officials gate (replaces the 3-market allowlist and the single floor):
   - Tier 1, floor 40: nba:rebounds (c .14), nba:threes (c .07), nba:points (c .06).
   - Tier 2, floor 48: nhl:sog (.30 prior), nhl:saves (.15 prior; intraday first-sighting only, goalie_confirmed required). Tier 2 floor drops to 42 once NHL_TRAINED_PROPS=1 serves or a board-engine fit confirms c >= 0.15 at t >= 2.5.
   - Tier 3, BLOCKED (shadow-log only): nba:assists, nba:pra, nba:pr/pa/ra/steals/blocks, board-engine NHL goals/assists/points, all production NFL markets, anytime_td.
   - Tier 3 re-entry bar: held-out walk-forward c >= 0.10 (t >= 2.5) on the served engine against the sharp-weighted consensus, plus n >= 100 shadow plays with mean CLV >= +1.00% and ROI CI not excluding 0 from below.
   - Fallback guardrail from round 1: c=0 markets producing > 2 locked plays/week triggers a signal floor review.

## Slice 2: Sharp-weighted consensus, fail-closed sharp check, Kalshi fallback

1. Consensus becomes a sharp-weighted median of de-vigged fairs at the modal line: sharp books weight 2.0 (only books with hold <= 6.5% qualify as sharp for weighting), primary US retail (DK/FD/BetMGM/Caesars/ESPNBet/BetRivers) 1.0, secondary/soft 0.5, DFS and offshore 0.0.
2. sharp_agrees becomes FAIL-CLOSED. p_sharp_ref priority: Pinnacle, else lowest-hold Novig/ProphetX. A play requires p_blend - p_sharp_ref <= +2.5pp AND p_sharp_ref * dec_best >= 1.005. OPENER plays with n_sharp = 0 may bypass only at n_books >= 3 and disp <= 0.045, tagged OPENER_UNCONFIRMED_SHARP.
3. Kalshi p_sharp_ref_fallback (round 3): active only when n_sharp = 0 AND spread <= 0.04 AND min(depth_bid, depth_ask) >= 500 contracts AND quote age <= 900s with at least one trade in the trailing 30 min AND 0.15 <= p_mid <= 0.85. When active it is a veto only: fail the play if |p_blend - p_kalshi_mid| > 0.030 or the bet side clears less than +0.5% EV against p_kalshi_mid. Kalshi never enters p_cons or SHARP_BOOKS and never raises a candidate's EV.
4. Shadow validation: sharp_agrees=True rows must beat sharp_missing rows by >= +0.50% CLV over the shadow week; report both cohorts.

## Slice 3: NHL trained skater path

0. FIRST, read-only: verify whether NHL_TRAINED_PROPS is set in the Cloud Run worker environment. Report the finding before building anything on it.
1. Engine invariant: skater rows admitted only when nhl_model == "trained_v1"; any empirical_ewm_v2 row is rejected.
2. Tier 2 placement, floor 48 (drops to 42 if the 7-day shadow cohort for these markets reaches mean CLV >= +1.00%).
3. Unified weights: goals c = 0.10, assists c = 0.12, points c = 0.12.
4. Bounds: 0.030 <= blend_ev <= 0.100 and 0.030 <= market_ev <= 0.100.
5. Skater odds ceiling: bet-side American odds <= +250 (tighter than the global +500).
6. Lineup integrity: hard-block when status_uncertain is true or unconfirmed line changes/scratches are detected.

## Slice 4: Opener cohort machinery

1. Polling windows (CT): NBA Wave 1 22:30-01:30, NBA Wave 2 + NHL mornings 09:00-13:00, NFL Wed 12:00-16:00 and Sun 07:30-10:00. Ten-minute polls inside windows; the existing hourly baseline continues outside them. Freshness: payloads <= 900s old in windows, <= 1800s intraday.
2. OPENER cohort definition: market_age <= 45 min since the first >= 3-book sighting; mins_to_start >= 180 (>= 600 for overnight NBA); Tier 1 and Tier 2 markets only; n_books >= 3; disp <= 0.045 at exactly 3 books, <= 0.060 at >= 4 books; unconfirmed-sharp buffer (market_ev >= 3.5% and blend_ev >= 3.0% when sharp_status is unconfirmed); injury guard (no locks with Q/D/GTD status; back-to-back data < 60 min old blocks).
3. Cohort locking: the first qualifying sighting in a cohort locks at that price; an OPENER lock suppresses the INTRADAY duplicate (one play per game/player/stat/side); rows rejected at open remain INTRADAY-eligible.
4. Logging fields on every cohort row: lock_cohort, n_books_at_lock, disp_at_lock, sharp_status_at_lock, open_cons_fair, CLV_to_1h, CLV_to_close, Control_Delta_CLV, Adverse_News_Rate. The c = 0 line-shopping control (best soft book beating leave-self-out consensus by >= +3.0%) is computed and logged on the same slates for the attribution comparison.

## Judgment: shadow week and opener proof

7-day shadow bars (all must pass for the day-8 cutover):
- Volume: 18-45 shadow officials/week, <= 10/day. Volume-only failure -> raise the floor to 48 and re-run; other bars passing still ship.
- c = 0 leakage: 0 target, <= 5% tolerated.
- Mean CLV >= +0.25% at n >= 20 (pooled), with a -0.50% per-market floor: a market below the floor is held out at cutover while the others ship.
- Integrity breaches: 0.
30-day sustaining bar: pooled mean CLV >= +1.00% at n >= 100, t >= 1.65; failure auto-tightens that tier's floor by +5.

Opener promotion (separate from the intraday cutover; INTRADAY can cut over alone):
- Cohort promotion bar (day 8, or n >= 25 across weeks 1-2 with >= 15 in week 1): CLV_to_close >= +0.50%, CLV_to_1h >= +0.25%, unconfirmed-sharp sub-cohort CLV_to_close >= 0.00%.
- 14-day opener proof (round 3, final form): n >= 150 opener sightings across >= 14 dates; Prong 1 mean price-ratio CLV vs T-15m close >= +1.50% (t >= 2.0); Prong 2 mean CLV(p_blend) minus mean CLV(c = 0 control) >= +0.50%. No log-loss bar. Failure consequences per round 3: Prong 1 fail -> opener stays shadow; Prong 2 fail with Prong 1 pass -> the opener product ships as a pure line-shopping scraper without the model.

## Build discipline

One PR per slice, in order, each open and UNMERGED (Luc merges). PR titles open with "PRD-04". Every PR: full Jest suite green (computeMiddles timing flake in tests/odds-screen.test.ts is the only tolerated failure, and only if it passes standalone), tsc clean, next build OK, and the Python suite state reported honestly (it is red on main today for the unrelated OPS-01 write-order test until that PR merges; do not let PRD-04 PRs claim a green Python suite they did not produce). Update the PRD-04 row in ~/workspace/beezy/WORKSTREAMS.md as each slice lands. Verify each slice's diff on disk before reporting it.
