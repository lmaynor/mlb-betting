# RUL-20261117-profitable-market-spec

- Ruling ID: RUL-20261117-profitable-market-spec
- Source: Gemini conversation "Profitable Market Diagnosis and Path Audit" — https://gemini.google.com/app/543894b23e141538
- Retrieved: Nov 17, 2026, ~11:05 PM CT (browser task ran 11:02-11:06 PM CST)
- Signed in as: Luc Maynor (lmaynor21@gmail.com)
- This is the compiled spec consolidating the conversation's earlier 4 responses (Q1-Q6 diagnosis of the P1-P9 packet; parlay/alt-tail corrections; prop-evaluation corrections; 47-market expansion). It is the 5th and final Gemini response in the conversation.
- No per-message timestamps are shown in the Gemini conversation view. The first user prompt in the conversation is dated Nov 16, 2026, with an update appended Nov 16, 2026, 05:30 CT.
- Fidelity notes: the response as rendered splits the spec across a Markdown block (Modules 0-1.4), prose/code for Modules 2-10, and a final "How to Execute" section outside the code block. Two places were truncated in the source rendering and are marked [truncated in source rendering] below rather than invented: the end of the Module 6 deeplink/UI-placement sentence, and the tail of the Module 4 TailSignal dataclass.

## Latest user prompt (verbatim)

"We've covered a lot of topics. Compile into a spec for Gemini Flash to build with — be prescriptive for how you would code certain functionalities and notate the depth of markets and wrinkles needed. Cover all topics discussed"

## Latest Gemini response (verbatim)

Copy and paste the specification block below directly into Gemini Flash (or your agent CLI). It consolidates all architectural rulings, mathematical formulas, market-specific wrinkles across all 47 covered markets, and exact file-by-file Python/TypeScript blueprints.

```markdown
================================================================================
MASTER BUILD SPECIFICATION: IMPLEMENTATION SPEC FOR GEMINI FLASH — ARGON/BEEZY EV ENGINE
================================================================================
Version: Consolidates Q1-Q6 Diagnosis, Parlay/Alt-Tail Corrections, Prop Evaluation Corrections, and the 47-Market Expansion.
Objective: Build an EV engine that prices player props, alt ladders, and exchange combos using capability-masked fair probabilities (P_lambda), point-in-time lambda-crossing execution, Power devig, and two-sided Tail/Combo Taker engines.
Stack: Python 3.11+ (FastAPI, NumPy, SciPy, pandas), TypeScript (Next.js), ParlayAPI WebSocket + REST, Kalshi/Novig/ProphetX APIs, Action Network 15.5M-row backfill.
Non-Negotiable Rules (Read First):
1. NEVER trust a raw model probability P_model on alt ladders without the capability mask in Module 1. Drummond 50+ at 1.5% raw model probability is a physical impossibility, not a +EV opportunity.
2. NEVER grade a model on closing line value (CLV) alone. Grade at First-Passage lambda-crossing (t_0), Two-Snapshot Persistent (t_1), and Peak Odds (t_max) (Module 2).
3. NEVER use proportional devig on skewed ladders (p <= 0.35 or p >= 0.65). Use Power devig (method="log") (Module 3).
4. NEVER buy retail YES on a longshot milestone. Take NO on two-sided exchanges (Module 4).
5. NEVER accept a retail parlay at face value. Deconstruct it and lay the NO (Module 5).
6. ALWAYS size with Quarter-Kelly. NEVER full Kelly.
7. ALWAYS enforce the 28-day live decay circuit breaker (Module 9).
8. ALWAYS run the full test suite in Module 10 before any live deployment.

### **Module 0: The 47-Market Capability Matrix (`data/market_capability_matrix.csv`)**
**Purpose:** The single source of truth for every covered market's junk filter, primary execution mode, and combo role. This table is the direct output of the 47-market expansion and MUST be loaded at startup.
**Schema:** `sport, market_group, junk_filter_gate, primary_execution_mode, combo_role`
**Rows (47 markets, abbreviated — implement ALL rows from the expansion table):**
- `nba, "Rebounds, Threes, Points", "Vacated usage, high 3PAr", "Intraday pop, Over ladders", "SGP leg or NO lay"`
- `nba, "Assists, PRA, PR, PA, RA", "Block raw model Overs", "Synthetic SGP proxy or NO lay", "Lay overpriced retail combos"`
- `nba, "DD, TD, First Basket", "Zero low-minute centers", "Synthetic SGP (10+R/10+A)", "Fade public TD lottery legs"`
- `nfl, "Rec Yds, Rush Yds, Carries", "Role gap, OL intact, aDOT", "Split Over/Under ladder taker", "Lay grinder and WR3 traps"`
- `nfl, "Pass Yds, Comp, Att, INT", "Block Over models ( )", "Exchange NO on 300+ yd rungs", "Snipe cannibalistic SGPs"`
- `nfl, "Anytime TD, First TD, Kick", "Power devig vs base rate", "Consensus outlier, Exchange NO", "Lay multi-TD retail parlays"`
- `nhl, "Goalie Saves, Blocked Shots", "Dual starter gate, PK TOI", "Rolling-centered strike", "Low-correlation anchor leg"`
- `nhl, "SOG, Goals, Assists, Points", "iCF gap, PP1 linemate TOI", "Over ladders, Linemate SGP", "1+G/1+A proxy vs 2+ Pts"`
- `mlb, "K, Outs, ER (Pitchers)", "Pitch count, chase, weather", "Main + alt NO lay on 9+ Ks", "Same-game K + NRFI + Under"`
- `mlb, "HR, TB, Hits, SB (Batters)", "Barrel zone, park factor", "HR NO lay, Hit+TB SGP proxy", "Lay 3-to-5 leg HR parlays"`
- `mlb, "NRFI, F5, Full Game", "Opener flag, lineup lock", "Early strike, Kalshi taker", "Copula anchor in MLB combos"`
- `soccer, "EPL/UCL Totals, BTTS, Props", "Require 5+ two-sided books", "Leave-out consensus outlier", "Fade 1X2 hot-hand streaks"`
**Rule:** Standalone game lines in NBA, NFL, and closing NHL remain permanently shut down for direct model betting.

### **Module 1: Capability Mask (`ev/capability_mask.py`)**
**Purpose:** The single most important module. It stops the engine from hallucinating +EV on physically impossible alt lines (the Drummond 50-point error) and routes every row to its correct execution mode.
**1.1 Architecture:** Implement `apply_capability_mask(...)` in `ev/capability_mask.py`. It takes a model probability `P_model`, ... Returns `CapabilityDecision` dataclass: `p_over_masked: float`, `p_under_masked: float`, `routing: Literal["OVER_ELIGIBLE", "ROUTE_TO_NO_TAKER", "SGP_PROXY_ONLY", "CONSENSUS_OUTLIER_ONLY"]`, `reason_code: str`, `disp: float | None`, `edge_pp: float | None`. Apply in three stages, in order: Stage 1 Empirical Ceiling, Stage 2 Archetype Gate, Stage 3 Winner's-Curse Damper. Note: `p_model` is the raw blended probability BEFORE masking; `P_lambda` is the final masked fair probability AFTER all three stages pass (`p_lambda = p_over_masked`).
**1.2 Stage 1 — Empirical Capability Ceiling ("The Drummond 50-Point Rule"):**
Implement `check_empirical_ceiling(line: float, history_values: list[float], minutes_proj: float, minutes_hist: list[float]) -> ...`:
Filter `history_values` to games within `[-6.0, +6.0]` minutes of `minutes_proj` (fallback to trailing 50 games if `< 15` minutes-matched games exist). Compute `q95 = np.percentile(matched_vals, 95)` and `max_obs = max(matched_vals)`.
HARD CEILING RULE: If `line > max(1.15 * q95, max_obs + 1.0)` AND `sum(v > line for v in matched_vals) == 0` across `>= 30` games: The player is physically/role-incapable of clearing `line` in a standard regulation distribution. Clamp `p_over_masked = min(p_over_raw, 0.005)`. Set `p_under_masked = 1.0 - p_over_masked`. Return `routing = "ROUTE_TO_NO_TAKER"`, `reason_code = "CAPABILITY_CEILING_ZERO"`.
**1.3 Stage 2 — Sport & Stat Variance-Generator Archetype Mask:**
Implement `evaluate_archetype_gate(sport: str, stat: str, line: float, main_line: float, features: dict) -> ...`:
Only allow `"OVER_ELIGIBLE"` on alt ladders (`line > main_line * 1.15`) when the player's underlying physical mechanics generate right-skewed fat tails:
- NBA (`sport == "nba"`):
  - `points` (Alt rungs 25+, 30+, 35+, 40+, 50+): Using the closed-form convolution `3 * NegBin(3PM) + Gamma(2PT + FT)`: `OVER_ELIGIBLE` iff: `features.get("fg3a_per_fga", 0.0) >= 0.55` (high 3-point volume wing/guard), `features.get("vacated_usage_share", 0.0) >= 0.04` (confirmed starter OUT), `abs(features.get("spread", 0.0)) <= 5.5` (tight game; full Q4 minutes). `ROUTE_TO_NO_TAKER` iff: `abs(features.get("spread", 0.0)) >= 13.5` (Q4 blowout benching script), OR `features.get("fg3a_per_fga", 0.0) < 0.20` and `line >= 30.0` (interior big), OR Public star hype inflates 40+ or 50+ rungs (e.g. Luka Doncic 50+ at +680 / 12.8c when empirical + Power-devigged ladder fair is <= 4.5%).
  - `rebounds` & `threes`: `OVER_ELIGIBLE` on main and moderate alt rungs subject to `pop_delta <= 0.120` and concave damper above `0.080`.
  - `assists`, `pra`, `pr`, `pa`, `ra`: Default `SGP_PROXY_ONLY` or `ROUTE_TO_NO_TAKER` on standalone model Overs (forward audit proved standalone `assists` -18.8% and `pra` -26.5%). Exception (`OVER_ELIGIBLE` for `assists`): Backup PG when primary ball-handler is confirmed OUT AND `features.get("potential_ast_l5", 0) - features.get("ast_l5", 0) >= 2.5`.
  - `dd` (Double-Double), `td` (Triple-Double): Never buy standalone retail YES (25%-35% novelty hold). Set `SGP_PROXY_ONLY` for Over construction (10+ Reb + 10+ Ast), and `ROUTE_TO_NO_TAKER` when retail includes official TD/DD legs inside exchange combos.
- NFL (`sport == "nfl"`):
  - `rec_yds` & `receptions` (Compound `NegBin(Targets * CatchRate) * Gamma(aDOT + YAC)`): `OVER_ELIGIBLE` on +250 to +1000 ladders (60+, 80+, 100+) iff: `0.08 <= features.get("target_share_l6", 0.0) <= 0.24` (secondary WR/TE), `features.get("adot", 0.0) >= 9.5` (deep threat; lower Gamma shape `k`, fatter tail), `features.get("role_exp_yds", 0.0) - features.get("realized_yds_l4", 0.0) >= 8.0`. `ROUTE_TO_NO_TAKER` iff `features.get("adot", 10.0) < 6.5` and `line >= 79.5` (low-aDOT possession TE/slot on high yardage rung).
  - `rush_yds` & `rush_att` (Compound `NegBin(Carries) * 3-Regime Mixture: 19% Stuffed <=0y, 70% Routine 1-9y, 11% Pareto Breakaway >=10y`): `OVER_ELIGIBLE` on 80+, 100+, 120+ iff: `features.get("breakaway_pct", 0.0) >= 0.28`, `features.get("n_ol_out", 0) == 0` (intact offensive line), `features.get("team_spread", 0.0) <= -4.5` (favored by >= 4.5 pts; Q4 clock-kill script). `ROUTE_TO_NO_TAKER` iff `features.get("n_ol_out", 0) >= 2` OR (`features.get("ypc_l10", 4.5) <= 3.8` and `line >= 89.5`).
  - `pass_yds`, `pass_comp`, `pass_att`, `interceptions`: Clamp model blend weight `c = 0.0` for Overs (`CONSENSUS_OUTLIER_ONLY`). `ROUTE_TO_NO_TAKER` on 300+, 325+, 350+ passing yard rungs when `features.get("wind_mph", 0.0) > 14.0`, opponent plays `two_high_shell_rate >= 0.55`, or `features.get("team_spread", 0.0) <= -7.5` (heavy favorite Q4 handoff script).
  - `anytime_td`, `first_td`, `kicking_pts`: `CONSENSUS_OUTLIER_ONLY` (using Power devig `method="log"`) or `ROUTE_TO_NO_TAKER` when public hype inflates star multi-TD / anytime-TD prices on exchanges.
- NHL (`sport == "nhl"`):
  - `sog` (3+, 4+, 5+, 6+ SOG; `NegBin` from `ev_toi * ev_icf_60 + pp1_toi * pp_icf_60`): `OVER_ELIGIBLE` on 4+, 5+, 6+ rungs (+250 to +800) when trailing 5-game unblocked shot attempts (`iCF`) + PP1 TOI imply `>= +1.1` more SOG/game than trailing realized box-score SOG (`icf_implied_sog_l5 - realized_sog_l5 >= 1.1`).
  - `saves` & `blocked_shots`: Require dual-source starter confirmation (`rotowire_confirmed and espn_confirmed`) for `saves`. Apply rolling 28-day log-odds residual intercept centering (`rolling_28d_logit_bias`) so the 2025 Under regime drift stays calibrated within `ECE <= 0.015`.
  - `goals`, `assists`, `points`, `pp_points`: 2+ Goals (`line == 1.5`): `OVER_ELIGIBLE` strictly on 0%-fee exchanges (Novig/Kalshi) when trailing 10-game `ixG - goals >= 1.8` and player is on PP1. 2+ Points (`line == 1.5`): Route to `SGP_PROXY_ONLY` to compare single-leg Over 1.5 Points vs same-player 1+ Goal + 1+ Assist SGP.
- MLB (`sport == "mlb"`):
  - `k` (Pitcher Strikeouts), `outs` (Pitcher Outs), `er` (Earned Runs): Main lines use calibrated model blend (`K_Pro`, `OUTS_Pro`). Alt ladders 8+, 9+, 10+ Ks: `ROUTE_TO_NO_TAKER` on Kalshi/Novig when projected pitch count `< 92` or opponent chase rate is bottom-quartile.
  - `hr` (Home Runs), `tb` (Total Bases), `hits`, `sb` (Stolen Bases): Execute HR Under 0.5 (HR NO) as a primary Taker/Maker strategy on Novig and Kalshi capturing retail's longshot bias on 1+ and 2+ HRs. Use `SGP_PROXY_ONLY` for 1+ Hit + Over 1.5 Total Bases vs standalone XBH.
- SOCCER (`sport == "soccer"`, EPL & UCL): All match markets (1X2, Totals 1.5..4.5, BTTS, Double Chance) and player props (`sot`, `shots`, `anytime_goal`): Route to `CONSENSUS_OUTLIER_ONLY` requiring `>= 5` two-sided books (3-way Power devig `devig_three_way(..., method="power")` for 1X2; 2-way Power devig for Totals/BTTS). Keep Dixon-Coles xG matrix stamped `validated: False` until walk-forward Pinnacle close gate clears.
**1.4 Stage 3 — Concave Winner's-Curse Damper & Peer Corroboration Gate:**
Implement `apply_winners_curse_damper(p_model: float, q_book: float, p_peer_med: float, n_peer_books: int) -> ...`:
Compute raw gap `pop_delta = p_model - q_book`.
HARD VETO 1 (Upper Divergence Cap): If `pop_delta > 0.120` on an Over, return `(False, q_book)` — divergences `> 12.0pp` are stale injury news or model error.
HARD VETO 2 (Peer Corroboration Lock): Require `n_peer_books >= 2` (or `>= 1` sharp exchange in `{"pinnacle", "novig", "prophetx"}`) AND require the peer median to sit at least `1.5pp` closer to `p_model` than the target book: `(p_peer_med - q_book) >= 0.015` AND `(p_model - p_peer_med) <= 0.060`.
CONCAVE DAMPER: For `0.080 < pop_delta <= 0.120`, damp the effective edge above `0.080` by `50%`: `p_effective = q_book + 0.080 + 0.50 * (pop_delta - 0.080)`.

### **Module 2: Point-in-Time Lambda-Crossing Engine (`ev/lambda_crossing.py` & `scripts/lambda_crossing_eval.py`)**
**WHY:** Grading models only against closing lines (`T-0 CLV`) or a single daily snapshot creates reverse hindsight bias: It misses intraday soft-book openings/pops that crossed our fair threshold lambda (`P_lambda`) at 11:00 AM and steamed away by 5:00 PM. In player props, late retail Over-steaming often pushes the closing line AWAY from fundamental truth.
**CREATE** `ev/lambda_crossing.py` to evaluate chronological point-in-time snapshot series `snapshots: list[QuoteSnapshot]` across `[T-14h, T-5m]`:
**2.1 Core Mathematical Definitions:**
Let `P_lambda` be our capability-masked, peer-corroborated fair probability for `(game_id, player_norm, stat, line, side)` and `tau` be our minimum required EV threshold (default `tau = 0.045` for retail props, `tau = 0.025` for 0%-fee Novig taker). Define the target strike decimal price: `D_strike(lambda, tau) = 1.0 + tau / P_lambda` (Or in implied probability space: `q_book(b, t) = 1 / d_b(t) <= P_lambda - delta_pop`).
For each book `b` across ordered intraday timestamps `t_1 < t_2 < ... < t_M`:
- First-Passage `lambda`-Crossing (`t_tau,0`): The earliest timestamp `t_k` in `[T-14h, T-30m]` where: `d_b(t_k) >= D_strike(lambda, tau)` (or `P_lambda - q_b(t_k) >= delta_pop`), Quote freshness `age_sec(b, t_k) <= 300` (5 minutes), Not inside an active injury/lineup velocity lockout (`|P_cons(t_k) - P_cons(t_{k-1})| < 0.025`).
- Two-Snapshot Persistent `lambda`-Crossing (`t_tau,1`): The next consecutive snapshot `t_{k+1}` satisfying `t_{k+1} - t_k >= 300s` (5 minutes) where `d_b(t_{k+1})` STILL clears `D_strike(lambda, tau)` without an adverse consensus move `>= 1.0pp`. Why: Proves the price was not a 1-second scraper artifact and was physically executable by a human or bot.
- Peak-Odds Oracle Trajectory (`t_max`): `d_b_max = max_{t in [T-14h, T-30m]} d_b(t)`, `Delta t_max = T_start - t_max`. Records the maximum odds offered by book `b` at any point during the day and the exact hour-Before-tip offset `Delta t_max` when that book posts its fattest mispricings.
**2.2 Implementation of `evaluate_intraday_trajectory`:**
```python
@dataclass
class TrajectoryGrade:
    game_id: str
    player_norm: str
    stat: str
    line: float
    side: str
    book: str
    p_lambda: float  # Capability-masked fair prob
    tau: float = 0.045  # Min EV threshold
    crossed_t0: bool = False
    crossed_t1: bool = False
    d_t0: float | None = None
    d_t1: float | None = None
    d_peak: float | None = None
    t_max_offset_min: float | None = None
    # ... [additional fields as shown on page for delta_retention_pct, settled_roi_t0, settled_roi_t1, settled_roi_peak]
    @property
    def dislocation_retention(self) -> float | None:
        if self.d_t0 is None or self.d_peak is None:
            return None
        return ((self.d_peak - self.d_t0) / self.d_t0) * 100.0 if self.d_t0 != 0 else 0.0
```
**2.3 Build CLI Runner `scripts/lambda_crossing_eval.py`:**
Scans banked `OddsAccum`, `AUT-01`, `PRD-04`, and the 15.5M-row Action Network backfill partitions. Applies Module 1's `CapabilityDecision` mask first. Outputs side-by-side game-day-clustered performance tables comparing: Unmasked Close ROI vs Capability-Masked Close ROI, First-Passage (t_0) Settled ROI, Two-Snapshot Persistent (t_1) Settled ROI, Peak-Odds (t_max) Settled ROI (grouped by `(book, hour_before_tip)` to build an automated Book Posting Vulnerability Heatmap showing when each soft book hangs its softest prices). Realized Calibration Gap: `y_bar_fired - P_bar_lambda,fired` (enforcing the `>= -3.0pp` winner's-curse floor).

### **Module 3: Power Devig Engine (`mlb_core/odds/utils.py` & `ev/props.py`)**
**WHY:** Proportional devig under-allocates hold to longshots on skewed ladders (`p <= 0.35` or `p >= 0.65`), fabricating phantom +EV on Overs and hiding true +EV on NO lays. Furthermore, inverse-then-normalize Prelec couples nonlinear distortion to the book's hold, while Power devig (`method="log"`, solving `sum_i q_i^k = 1`) scales automatically with hold and beat Prelec out of sample (`0.3703` vs `0.3766` on ladders).
**3.1 Two-Way Power Devig Routing in `mlb_core/odds/utils.py` & `ev/props.py`:**
Ensure `devig_two_way(p_over_raw, p_under_raw, method="log")` solves for power exponent `k > 0` via 20-step Newton-Raphson / bisection such that: `q_over^k + q_under^k = 1.0`, `p_fair,over = q_over^k`. Routing rule in `ev/props.py`: Define `LADDER_DEVIG_BOOKS = {"novig", "fanduel", "hardrock", "draftkings", "bet365"}`. On skewed continuous-stat rungs (`pass_yds`, `rec_yds`, `receptions`, `rush_yds`, `pts`, `reb`, `sog`) where proportional fair sits in `p_prop <= 0.35` or `p_prop >= 0.65`, compute `p_fair` using `method="log"` (Power devig). Run a rolling 14-day shadow circuit breaker by `(book, sport, stat)`: if rolling 14-day signed tail bias `(y_bar - p_bar_fair) < -0.020` (`n >= 100`) or paired `Delta LL > +0.002` (`n >= 150`), auto-revert that slice to `"proportional"`.
**3.2 Three-Way Devig (1X2 Soccer & Kalshi Home/Tie/Away) in `mlb_core/odds/utils.py` and `beezy-vip/lib/ev-math.ts`:**
Implement `devig_three_way(p_home: float, p_draw: float, p_away: float, method: str = "power") -> tuple[float, ...]`: Solve `p_H^k + p_D^k + p_A^k = 1.0` on `k in [0.5, 5.0]` so `f_i = p_i^k` and `sum_{i in {H, D, A}} f_i == 1.0` within `1e-9`. Also support `method == "shin"` and `method == "proportional"`.

### **Module 4: Two-Sided Tail Taker / Layer (`ev/tail_taker_layer.py`)**
**WHY:** `LAD-05` proved retail one-sided milestones (+150 to +300) over-imply hitting probability by 4.5 to 5.4pp (-2.5% to -5.7% ROI for the Over buyer). On a two-sided exchange (Kalshi, Novig) or two-sided ladder book (FanDuel, Hard Rock) — taking the other side converts that retail error into our edge: (A) LAY OVERPRICED TAILS (Take NO / Under as a Taker): When retail pushes Luka Doncic 50+ points to +680 (12.8c YES) while true probability is ~4.0%, we take NO at 87.2c (-680) for a +9.5% ROI over 3 hours. On Kalshi, buying NO at 90c pays only 0.70% fee relative to stake (vs 6.3% for the 10c YES buyer), and 0.00% pre-game on Novig! (B) SMASH FAT-TAIL UNDERPRICINGS (Buy YES / Over as a Taker): When an archetype-eligible fat-tail player (Module 1.3 `"OVER_ELIGIBLE"`) is hung at +2000 (4.76% implied) while the Power-devigged two-sided ladder + production-gap convolution prices him at +1150 (8.0% fair), we smash YES!
**CREATE** `ev/tail_taker_layer.py`:
```python
@dataclass(frozen=True)
class TailSignal:
    mode: Literal["TAIL_NO_LAY", "TAIL_YES_SMASH"]
    venue: str  # ... [truncated in source rendering]
    # ...
```
**4.1 Exact Decision Rules in `scan_two_sided_tails`:**
Anchor Calculation (`p_tail_fair_over`): If `>= 3` two-sided books quote the exact alt rung (`fanduel`, `hardrock`, `novig`, `bet365`, `draftkings`), compute leave-target-out Power-devigged (`method="log"`) consensus fair `p_cons_power_over`. Blend with the Module 1 capability-masked model probability `p_over_masked`: If `CapabilityDecision.routing == "ROUTE_TO_NO_TAKER"`: `p_tail_fair_over = min(p_cons_power_over, p_over_masked)` (strictly conservative ceiling for NO laying). If `CapabilityDecision.routing == "OVER_ELIGIBLE"`: `p_tail_fair_over = min(p_cons_power_over, p_blend_over)` with `disp <= 0.06` across reference books.
Branch A — `TAIL_NO_LAY` (Taking NO / UNDER on Overpriced Tails): Eligible when `p_tail_fair_over <= 0.30` (longshot Over rung) AND `CapabilityDecision.routing in ("ROUTE_TO_NO_TAKER", "CONSENSUS_OUTLIER_ONLY")`. For exchange `v in ("novig", "kalshi")` or two-sided book offering Under/NO at raw implied probability `q_no = ask_no` (where `implied_yes = 1.0 - ask_no`): Compute fee drag: `novig` (pre-game `WHEN_LIVE`): `fee_drag = 0.0`; `kalshi`: `fee_drag = 0.07 * ask_no * (1.0 - ask_no)`; Retail sportsbook Under: `fee_drag = 0.0` (vig already in `q_no = 1 / dec_under`). Compute `p_fair_no = 1.0 - p_tail_fair_over`. Trigger `TAIL_NO_LAY` when: `(p_fair,no - q_no - fee_drag) >= 0.025` AND ROI_collateral = `(p_fair,no - q_no - fee_drag) / q_no >= 0.030`.
Branch B — `TAIL_YES_SMASH` (Taking YES / OVER on Extreme Underpriced Tails): Eligible ONLY when `CapabilityDecision.routing == "OVER_ELIGIBLE"` (passed Stage 1 empirical ceiling + Stage 2 fat-tail archetype gate + Stage 3 peer corroboration with `>= 2` reference books or Power-devigged ladder curve). Trigger `TAIL_YES_SMASH` when `d_over >= 3.50` (+250 or higher, e.g. +2000) AND after subtracting `fee_drag`, net EV clears `+5.0%` (`net_ev_pct >= 5.0`) and `p_tail_fair_over - q_yes >= 0.020`.

### **Module 5: Combo "NO" Deconstructor (`ev/combo_taker_scanner.py` & `ev/kalshi_rfq_pricer.py`)**
**WHY:** Retail bettors string together 3 to 8 legs on Kalshi MVE combos and Novig parlays, overpaying by ... the NO layer (+9.0c/contract gross on Kalshi combos >10m post-creation). Even better: as a NO Taker on a +1150 (8c YES / 92c NO) retail combo, Kalshi's quadratic fee is only 0.56% of your 92c stake (and 0.00% on Novig)!
**5.1 Fix the 6 Bugs in `ev/kalshi_rfq_pricer.py` First:**
Set `allow_same_game_combos: bool = True` in `PricerConfig` (previously `False`, which rejected 75%+ of retail SGPs and blocked the +12.5c/contract segment). Replace the blanket same-player rejection (`REJ_SGP_SAME_PLAYER`) with an allowlist of validated non-collinear same-player stat pairs: ALLOW same-player pairs with empirical Gaussian copula `rho`: NFL `(rec_yds, receptions)`: `rho = +0.68` (1.30x empirical lift vs 1.53x market charge); NFL `(rush_yds, anytime_td)`: `rho = +0.32`; NFL `(rec_yds, anytime_td)`: `rho = +0.32`; NBA `(pts, reb)`: `rho = +0.18`, `(pts, ast)`: `rho = +0.15`, `(reb, ast)`: `rho = +0.22`; NHL `(goals, assists)`: `rho = +0.18`, `(sog, goals)`: `rho = +0.35`; MLB `(hits, tb)`: `rho = +0.72`, `(k, outs)`: `rho = +0.48`. KEEP HARD-REJECTED (`REJ_SGP_COLLINEAR`): same-player same-stat legs, component + own combo (`pts + pra`), NHL `goals + points`, and NBA `(pts, threes)` unless padded by `rho_pad = +0.05` (where 1.58x realized lift exceeds 1.53x market lift). Add Game-Line x Player-Prop correlations to `SGP_CORR_TABLE` (signed by whether the player is on the favored/over team or underdog/under team): `(team_ml_win, qb_pass_tds_over)`: `+0.28`, `(team_ml_win, rb_rush_yds_over)`: `+0.31`, `(team_ml_win, qb_pass_yds_over)`: `-0.08` (favorites pass less in Q4!), `(game_total_over, qb_pass_yds_over)`: `+0.34`, `(game_total_over, wr_rec_yds_over)`: `+0.26`, `(game_total_under, any_scoring_or_yds_over)`: `-0.28` to `-0.35`! `(same_team_rb1_rush_yds, same_team_rb2_rush_yds)`: `-0.14` (cannibalistic!), `(same_team_wr1_rec_yds, same_team_wr2_rec_yds)`: `-0.09` (target share competition!). STOP zeroing out negative correlations when computing `p_true` in `_pair_rho`! Split `_pair_rho` into `pair_rho_true(a, da, b, db)` (which preserves negative correlations `rho_ij in [-0.60, +0.85]` so self-cannibalizing retail parlays like `Under 41.5 + QB Over 275.5 Pass Yds` or `Teammate A 30+ Pts + Teammate B 30+ Pts` show their true tiny joint probability `P_true << prod p_i`) and `pair_rho_cons(a, da, b, db)` (which adds a `+0.03` positive correlation safety buffer when computing `p_cons_yes` for our strike ceiling). Fix `fee_mult` in `PricerConfig`: Set `maker_fee_mult: float = 0.5` for resting MVE maker quotes (0.0 on eligible NFL zero-fee maker promos) and `taker_fee_mult: float = 1.0` for immediate Taker NO fills, instead of penalizing maker quotes by 2x. Ensure `<SERIES>PROT` protected tickers (`KXNFLRECYDSPROT`, `KXNBAPTSPROT`, etc.) map cleanly through Module 1's capability mask and `LegFairValue`.
**5.2 Create `ev/combo_taker_scanner.py` (The 4-Blade Retail Parlay Deconstructor):**
Scans active Kalshi MVE combo order books (`age_since_creation_sec >= 600` for resting/secondary combos, or live RFQ book asks) and Novig multi-leg parlays to fire Immediate-or-Cancel NO orders:
- BLADE 1 — Single "Rotten-Leg" Contagion Detector: Decompose the `k`-leg combo into legs `i in {1..k}`. Price each leg `i` via Module 1 (`CapabilityDecision`) + Module 3 (Power devig). Flag `has_rotten_leg = True` if ANY single leg `i` is a capability-masked junk leg (`routing == "ROUTE_TO_NO_TAKER"`) OR has single-leg overpricing `q_implied,i - P_lambda,i >= 0.050`. Math: Even if legs `1..k-1` are dead-even fair, a single leg where retail implies 22% and true fair is 12% slashes true joint combo probability by 45.5% (`0.12 / 0.22 = 0.545`).
- BLADE 2 — Cannibalistic / Negative-Correlation SGP Detector: Compute the Gaussian copula joint probability `P_copula(YES)` using `mlb_core/risk/copula_parlay.py` (15-point Gauss-Hermite quadrature / multivariate normal CDF with signed correlation matrix `Sigma_true`) and compare against naive independence `P_indep = prod_{i=1}^k P_lambda,i`. Flag `is_cannibalistic = True` when `P_copula(YES) <= 0.85 * P_indep` (e.g., Game Under + Player Overs, RB 100+ Rush Yds + QB 300+ Pass Yds, or two teammates competing for rebounds/points).
- BLADE 3 — Conservative Taker NO Strike Formula: Let `Ask_NO = 1.0 - Bid_YES` be the executable price to buy NO right now. Compute per-leg safety-padded probability: `p_i^cons = min(0.99, P_lambda,i + 0.008)`. Compute conservative joint YES probability `P_cons_yes = Phi_{Sigma_cons}(Phi^{-1}(p_1^cons), ..., Phi^{-1}(p_k^cons))`. Compute net collateral ROI after venue taker fee (`Fee_taker = 0.0` on Novig pre-game; `0.07 * Ask_NO * (1 - Ask_NO)` on Kalshi): `ROI_no_taker = ((1.0 - P_cons_yes) - Ask_NO - Fee_taker) / Ask_NO`. FIRE TAKER NO ORDER iff: `ROI_no_taker >= +0.030` (+3.0% net return on collateral), `(1.0 - P_true_yes) - Ask_NO - Fee_taker >= 0.025` (+2.5c net edge per contract), Zero legs have an active injury scratch (`is_hot_scratch == False` across all players/teams in the combo within the last 20 minutes), All game start times are `>= 15` minutes in the future.
- BLADE 4 — Marginal Player & Game Liability Guard (`RFQRiskGate`): Track cumulative NO liability across all taken combos by `player_norm` and `game_id`. Sort qualifying Combo NO takes by `ROI_no_taker` descending and enforce hard caps: `max_exposure_per_player_dollars = 75.00`, `max_exposure_per_game_dollars = 150.00`, `max_per_combo_liability_dollars = 15.00`. This prevents taking 30 separate retail parlays that all hinge on the same star player staying under ... [text continues in source; tail not captured in rendering]

### **Module 6: Cross-Game Parlay Amplifier & Synthetic SGP Pricer (`ev/sgp_book_pricer.py` & `ev/sgp_proxy_builder.py`)**
**WHY:** When individual legs are genuinely +EV after Power devig and capability masking, parlaying independent legs compounds edge multiplicatively `EV_parlay = prod_{i=1}^k (1 + e_i) - 1`. And within the same game, sportsbooks tax official novelty markets (Triple-Double, Double-Double, PRA, Over 1.5 Points) at 25%-35% holds while their static Gaussian copula SGP engines price component alt rungs (10+ Reb + 10+ Ast, 1+ Goal + 1+ Assist) at +1800 to +2200 (+25% to +37% higher payout)!
**6.1 Create `ev/sgp_book_pricer.py`:**
Implement bivariate and trivariate Gaussian copula pricing (`copula_joint_prob`) evaluating 1,000 pairs in `< 15ms` via Drezner-Wesolowsky / 15-point Gauss-Hermite quadrature. Implement `predict_book_sgp_odds(book, archetype, leg_implied_probs)`: `P_SGP_implied = min(0.99, (1.0 + h_book) * P_copula(q_1, q_2, [q_3]; rho_book))`. Implement `fit_book_sgp_params(quotes_df)` using `scipy.optimize.curve_fit` (bounded `rho_book in [-0.50, 0.85]`, `h_book in [0.0, 0.45]`) to calibrate each book's internal SGP parameters from 10-15 observed quotes in `data/sgp_quotes.csv` and persist to `data/sgp_book_params.json`. Register canonical archetypes in `SGP_ARCHETYPES`: `nba_reb_ast_10_10` (10+ Reb + 10+ Ast [+ 10+ Pts] vs Official Triple-Double, `rho_true = +0.22`); `nba_dd_proxy` (10+ Pts + 10+ Reb or 10+ Pts + 10+ Ast vs Double-Double, `rho_true = +0.18`); `nba_pts_reb_vs_pr`, `nba_pts_ast_vs_pa`, `nba_reb_ast_vs_ra` (2-leg component SGP vs direct PR / PA / RA line); `nhl_goal_ast_vs_pts` (1+ Goal + 1+ Assist vs Over 1.5 Points, `rho_true = +0.18`); `nhl_pp1_linemate_stack` (Top-line forward 1+ Pt + PP1 defenseman 1+ Pt, `rho_true = +0.36` vs book generic 0.12); `nfl_qb_wr_stack` (QB Over Pass Yds + Same-Team WR1 Over Rec Yds, `rho_true = +0.35`); `nfl_td_yds_stack` (Anytime TD + Over Rush/Rec Yds, `rho_true = +0.32`); `mlb_qs_proxy` (Pitcher 6+ Ks + 18+ Outs, `rho_true = +0.48`); `mlb_hit_tb_proxy` (Batter 1+ Hit + Over 1.5 Total Bases, `rho_true = +0.72`).
**6.2 Create `ev/sgp_proxy_builder.py`:**
Function 1 — `build_synthetic_sgp_proxies(board_rows)`: Runs the Two-Stage Pre-Filter on already-banked `ev/odds_board.py` rows (zero extra ParlayAPI credits). Emits `SgpProxyCandidate` whenever `ev_pct >= 3.0%` AND (if a direct combo market exists) `est_sgp_dec > direct_best_dec`.
Function 2 — `build_cross_game_parlay_amplifiers(ev_signals, max_legs=3)`: Takes the day's top independent single-leg +EV plays (`ev >= +4.0%`, different games, passing Module 1 & Module 3 gates) available at the same sportsbook or Novig. Computes multiplicative parlay EV: `EV_parlay = prod_{i=1}^k (P_lambda,i * d_book,i) - 1.0`. Sizes stakes via multi-leg fractional Quarter-Kelly: `f_quarter* = 0.25 * EV_parlay / ((prod_{i=1}^k d_book,i) - 1.0)`.
Function 3 — `build_sgp_deeplink(book, event_id, outcomes)`: DraftKings: `https://sportsbook.draftkings.com/event/{event_id}?outcomes={sid_1},{sid_2}`; FanDuel: `https://sportsbook.fanduel.com/addToBetslip?marketId[0]={m1}&selectionId[0]={s1}&marketId[1]={m2}&se...` UI Placement Rule (Honoring IA Decision 19): Attach `sgpProxies` to the Player Inspector (`/edge`) and Game Deep-Dive Drawer (`/ev/games`) as an inline "Synthetic SGP & Combo Upgrade" callout card whenever a 2-leg proxy beats the direct co... [truncated in source rendering] ... `/ev` mode tab).

### **Module 7: Novig 4-State Waterfall & Availability Sniper (`ev/novig/`)**
**WHY:** Pre-game taker fees on Novig are $0.00, and Novig was the #1 best-price venue on NHL SOG (37.1% of props). Meanwhile, Novig's median prop spread is 44.5c (0.445) with 0.5c ticks. By wiring all 5 sports into `ev/novig/map.py` and enforcing the 4-State Waterfall + Post-Lineup Wide Quoting, we capture 0%-fee Taker edges first ... (Q = 0) when lineups are locked so there is zero news-pickoff harm!
**7.1 Upgrade `ev/novig/map.py` (Fix the NFL-Only Bottleneck):**
Expand `ev/novig/map.py` and `load_novig_legs` from 5 NFL stats to ALL covered leagues and prop families: NHL: `sog`, `saves`, `goals`, `assists`, `points`, `blocked_shots` (resolving the 80% archive vs 38% live NHL SOG mapping drop!). NBA: `points`, `rebounds`, `threes`, `assists`, `pra`, `pr`, `pa`, `ra`, `blocks`, `steals`. NFL: `rec_yds`, `rush_yds`, `receptions`, `pass_yds`, `pass_tds`, `pass_comp`, `rush_att`, `anytime_td`. MLB: `k`, `outs`, `hr`, `tb`, `hits`, `sb`, `nrfi`, `f5`, `game`. Persist Novig L1/L2 `ask_size`, `bid_size`, and `quote_ts` in every collector snapshot so depth-stratified slippage (L1 ask >= $50) is banked automatically.
**7.2 Implement the Deterministic 4-State Waterfall (`ev/novig/waterfall.py`):**
For every `(game_key, player_norm, stat, line, side)` on each sweep pass: Compute the conservative fair anchor: `P_fair_floor = min(P_cons, P_blend)` with `n_books >= 4` and `disp <= 0.06`.
STATE 1 — TAKER (Execute Immediately at 0% Pre-Game Fee): Condition: `fee_charged == "WHEN_LIVE"` ($0.00 pre-game fee), `L1_ask_dollars >= 25.0`, and `P_fair_floor - P_novig_ask >= +0.025` (+2.5c net edge, with `allow_wide_book_on_consensus = True` so a wide bid never blocks a cheap ask). Action: Cancel any resting bid on this prop and fire immediate Taker order.
STATE 2 — MAKER_WIDE_STINK_BID (Zero-Harm Wide Resting Bid at Q = 0): Condition: State 1 did not fire, `yes_spread >= 0.08` (wide Novig book), `|P_model - P_cons| <= 0.15`, AND the prop passes the Post-Lineup / News-Shield Gate: Inside the confirmed lineup window (NHL: starter confirmed by RotoWire + ESPN; NBA: inside T-60m after official injury PDF with zero Questionable usage peers unresolved; NFL: inside T-90m post-inactives), OR We apply the dynamic half-spread offset `delta`: `delta = max(0.035, delta_0 + 0.50 * disp_books + delta_time(t) + delta_news)` where `delta_0 = 0.025` (count props) or `0.035` (yardage/saves props), `delta_time = +0.015` if `t > 180m`, and `delta_news = +0.020` if any teammate is Questionable. Price & Queue Placement: `P_bid = min(floor(P_fair_floor - delta)_0.005, P_novig_bid + 0.010)`. Post one-sided resting bid ($5.00 notional liability, governed by `ev/novig/liability.py` caps: $10/bet, $15/player, $30/game) ONLY if `P_bid >= P_novig_bid` (putting us at queue position Q = 0). Hard-cancel all resting quotes at T-5m or within <200ms of a lineup/injury delta.
STATE 3 — WITNESS_SINK_A (Use Novig as Sharp Reference Only): Condition: `yes_spread < 0.08` (tight Novig market, 1.5%-2.2% hold) and neither side clears State 1. Action: Do not trade on Novig; feed Novig's tight de-vigged midpoint into `P_cons` (weighted 2.0x alongside Pinnacle) to snipe lagging retail books (DraftKings, FanDuel, BetMGM, Caesars, Hard Rock).
STATE 4 — ABSTAIN: Condition: `n_books < 4`, `disp > 0.06`, `|P_model - P_cons| > 0.15`, or inside an active 20-minute post-injury-news repricing blackout. Action: Pull all quotes and abstain.
**7.3 Event-Triggered [0, +10m] Availability Micro-Window Sniper (`ev/news_sniper.py`):**
Wire a 60-second poller on deterministic availability feeds (NHL RotoWire + ESPN goalie confirmations, NBA official injury status changes, NFL T-90m inactives, MLB confirmed starting lineups). The moment a starter transitions Questionable/Expected -> OUT (or backup goalie is confirmed), recompute `P_lambda` with the vacated usage/workload redistribution and run an immediate [0, +10m] Taker sweep across Novig and soft books to snipe quotes whose `quote_ts` predates the news timestamp!

### **Module 8: Slow Markets / Futures Swing Sleeve (`ev/futures_sleeve.py`)**
**WHY:** On modern prediction markets (Kalshi, Novig), season-long Division, Playoff, Championship, Win Total, and Awards markets are ... with >= 8.0pp dislocation and exit via mark-to-market limit orders once the market converges 75%+ toward our fair price!
**CREATE** `ev/futures_sleeve.py`:
Two-Sleeve Bankroll Ledger (`mlb_core/risk/exposure.py`): SLEEVE_A_DAILY_TURNOVER (80%-85% of total bankroll): funds daily single-leg lambda-crossings, Tail Taker/Layers, Combo NO takes, and +EV Parlay Amplifiers. SLEEVE_B_SWING_FUTURES (15%-20% of total bankroll): dedicated to multi-week position trades across NBA, NFL, NHL, MLB, and EPL/UCL futures.
Daily Banking & Valuation (`bank_futures_board`): Collect daily snapshots of Kalshi (`KXNBA*`, `KXNFL*`, `KXNHL*`, `KXMLB*`, `KXEPL*`, `KXUCL*`), Novig futures, and sportsbook futures (`outrights`). De-vig multi-way outright markets via n-way Power devig (`sum_{i=1}^M q_i^k = 1.0`). Compare against our rest-of-season Monte Carlo simulation fair `P_sim` (incorporating current Elo/xG/net-rating, remaining strength of schedule, and key roster injury returns).
Entry & Mark-to-Market Exit Rules: Entry Gate: Trigger a Swing Sleeve buy (or NO lay on overhyped public favorites like Lakers/Cowboys/Yankees) when: `|P_sim - q_market| >= 0.080` AND `EV_net >= +12.0%`. Automated Profit-Taking Exit Order: Immediately post a resting Take-Profit sell/close limit order at: `P_exit = q_entry + 0.75 * (P_sim - q_entry)` locking in the swing gain as soon as a 2-week hot streak or division injury reprices the contract.

### **Module 9: Standing Discovery Screen Engine (`scripts/discovery_screen.py`)**
**CREATE** `scripts/discovery_screen.py` to industrialize P8 across all 14 leagues in the 15.5M-row Action Network backfill + ParlayAPI + league outcome masters:
For every `(league, stat)` cell with `>= 4` two-sided books and `>= 1,000` settled rows across `>= 40` game dates: Apply Module 1's `CapabilityDecision` mask and Module 3's Power devig. Fit walk-forward out-of-sample Empirical-Bayes logit blend: `logit(P_blend) = a + b * logit(P_cons) + c_stat * (logit(P_model) - logit(P_cons))`. Compute four game-clustered metrics (G - 1 degrees of freedom): Out-of-sample blend weight `c_stat` and `t`-statistic; Paired `Delta LL` vs de-vigged consensus; Blend Expected Calibration Error (ECE); Control-Subtracted Best-Price ROI at Both Close AND First-Passage `lambda`-Crossing: `Delta ROI_model = ROI_best,model+consensus - ROI_best,consensus_only`.
Auto-Classification Rule: If `c_stat >= 0.25` (`t >= 2.0`), `Delta LL < 0`, `ECE <= 0.015`, and `Delta ROI_model >= +2.0%`: promote cell to `MODEL_CONFLUENCE_ACTIVE`. If `c_stat < 0.25` or `Delta ROI_model <= 0.0%` but pure consensus outlier harvesting (P4) achieves settled ROI `>= +2.5%`: clamp `c_stat = 0.0` and route cell permanently to `CONSENSUS_OUTLIER_ONLY` + `TAIL_NO_LAY`!
Rolling 28-Day Live Decay Circuit Breaker (`mlb_core/risk/gates.py`): Monitor rolling 28-day live ECE and log-loss gain on every promoted model; if `ECE > 0.015`, automatically apply the 28-day rolling log-odds intercept centering transform (NHL saves fix), and if rolling paired `Delta LL > +0.002` persists after centering, auto-clamp `c_stat -> 0.0` so decaying models never bleed bankroll.

### **Module 10: Tests & Verification Gates (`tests/`)**
Create and run the following offline `pytest` and `npm test` suites:
1. `tests/test_capability_mask.py`: Verify Andre Drummond (`q95 = 18.0 pts`) on a 50+ pts (49.5) rung is clamped to `p_over_masked <= 0.005` and routed to `"ROUTE_TO_NO_TAKER"`. Verify high-3PAr wing (`fg3a_per_fga = 0.60`, `vacated_usage_share = 0.06`, `spread = -3.0`) on 30+ pts routes to `"OVER_ELIGIBLE"`, whereas the same player in a `spread = -15.5` blowout routes to `"ROUTE_TO_NO_TAKER"`. Verify secondary high-aDOT WR (`target_share = 0.16, adot = 11.2, gap = +9.5`) routes to `"OVER_ELIGIBLE"` on 80+ rec_yds, while a low-aDOT TE (`adot = 5.1`) routes to `"ROUTE_TO_NO_TAKER"`. Verify winner's-curse damper blocks `pop_delta > 0.120` and requires `>= 2` peer books (or 1 sharp exchange) at least 1.5pp closer to `p_model`.
2. `tests/test_lambda_crossing.py`: Construct a synthetic 20-snapshot intraday timeline `[T-12h .. T-5m]` where a soft book opens at +145 (crossing `D_strike(lambda, tau)` at `t_0` and persisting at `t_1 = t_0 + 6m`), peaks at +155 at `t_max`, and steams to +105 by close. Verify `evaluate_intraday_trajectory` records `crossed_t0 = True`, `crossed_t1 = True`, `d_t0 = 2.45`, `d_peak = 2.55`, and computes accurate `dislocation_retention` and settled ROI across all 4 evaluation points.
3. `tests/test_tail_and_combo_taker.py`: Verify Luka Doncic 50+ pts at +680 (12.82% implied YES / 87.18c NO) against a 4.0% Power-devigged fair triggers `TAIL_NO_LAY` with +9.5% expected ROI and proper Kalshi (0.63c on 87.2c = 0.72%) vs Novig (0.0%) fee math. Verify `combo_taker_scanner.py` catches: A 4-leg Kalshi combo containing 3 fair legs + 1 "Drummond-type" rotten leg (Blade 1 contagion), A cannibalistic Game Under + QB Over 300 Pass Yds SGP using signed negative correlation `rho = -0.35` in `_pair_rho` (Blade 2), Enforces $75/player and $150/game marginal liability caps (Blade 4).
4. `tests/test_sgp_and_waterfall.py`: Verify `sgp_book_pricer.py` recovers `(rho_hat_book, h_hat_book)` via `scipy.optimize.curve_fit` within 0.01 on synthetic FanDuel quotes and flags 10+ Reb + 10+ Ast (+1850) over standalone Triple-Double (+1350). Verify `ev/novig/waterfall.py` assigns TAKER when `P_fair_floor - P_ask >= 0.025` at $0 pre-game fee, falls back to `MAKER_WIDE_STINK_BID` at queue position Q = 0 when `yes_spread >= 0.08` post-lineup lock, and routes tight spreads to `WITNESS_SINK_A`.
5. Run `pytest`, `npm test`, and `npx tsc --noEmit` to confirm 100% green build.
=======================================================================
=======================================================================
```

### How to Execute This With Gemini Flash
1. **Batch 1 (Core Math & Filters):** Have Flash build **Modules 1, 2, and 3** (`ev/capability_mask.py`, `ev/lambda_crossing.py`, `mlb_core/odds/utils.py` / `ev/props.py`) first, then run `pytest` to confirm the Drummond and Luka tail cases pass.
2. **Batch 2 (Taker & Combo Engines):** Have Flash build **Modules 4, 5, and 6** (`ev/tail_taker_layer.py`, `ev/combo_taker_scanner.py` / `ev/kalshi_rfq_pricer.py`, `ev/sgp_book_pricer.py` / `ev/sgp_proxy_builder.py`) — the live money-making engines.
3. **Batch 3 (Venues, Futures & Screen):** Have Flash build **Modules 7, 8, and 9** (`ev/novig/` waterfall, `ev/futures_sleeve.py`, `scripts/discovery_screen.py`), then run the full test suite in **Module 10** for a 100% green build.

— END OF LATEST GEMINI RESPONSE —

---

## Addendum — Nov 18, 2026: both truncated spots recovered in full

On the archival re-pull of the full conversation (Nov 18, 2026), both spots that were truncated in the original capture above were recovered in full. Full conversation archive: `RUL-20261117-profitable-market-conversation-verbatim.md` (same folder), which carries Responses 1–4 verbatim and these recovered spots at its end.

**1. Module 4 — TailSignal dataclass.** The definition ends at `reason: str` with no further fields. Full definition, as rendered:

```python
@dataclass(frozen=True)
class TailSignal:
    mode: Literal["TAIL_NO_LAY", "TAIL_YES_SMASH"]
    venue: str          # "novig", "kalshi", "fanduel", "hardrock", etc.
    game_id: str
    player_norm: str
    stat: str
    line: float
    side_to_bet: Literal["NO", "UNDER", "YES", "OVER"]
    entry_price_prob: float    # e.g. 0.872 for NO at -680, or 0.0476 for YES at +2000
    entry_american: int
    p_fair_side: float         # Power-devigged + capability-masked fair prob of side_to_bet
    fee_prob_drag: float       # Kalshi quadratic fee or 0.00 for Novig pre-game / retail
    net_ev_pct: float          # ((p_fair_side - entry_price_prob - fee_prob_drag) / entry_price_prob) * 100
    kelly_quarter_stake_pct: float
    reason: str
```

**2. Module 6 — deeplink / UI placement.** The sentence ends "...beats the direct combo market (never as a top-level /ev mode tab)". Full recovered text:

> Function 3 — build_sgp_deeplink(book, event_id, outcomes):
> - DraftKings: https://sportsbook.draftkings.com/event/{event_id}?outcomes={sid_1},{sid_2}
> - FanDuel: https://sportsbook.fanduel.com/addToBetslip?marketId[0]={m1}&selectionId[0]={s1}&marketId[1]={m2}&selectionId[1]={s2}
>
> UI Placement Rule (Honoring IA Decision 19):
> "Attach sgpProxies to the Player Inspector (/edge) and Game Deep-Dive Drawer (/ev/games) as an inline \"Synthetic SGP & Combo Upgrade\" callout card whenever a 2-leg proxy beats the direct combo market (never as a top-level /ev mode tab)."
