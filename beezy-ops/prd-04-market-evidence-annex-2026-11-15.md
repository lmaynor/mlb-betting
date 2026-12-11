# PRD-04 market evidence annex — Nov 15, 2026

Purpose: the all-markets evidence base for the PRD-04 round-2 Argon consult. Every number is sourced to a file. Where a number could not be found, the annex says so rather than estimating.

Source-code state: gate code read at the main checkout `~/workspace/mlb-betting-main` (b044e99), the same code the PRD-04 replay verified. One exception, flagged where it matters: `nhl/props/saves_hardening.py` exists in the audit worktree (`~/workspace/mlb-betting-card-audit`, 4b5baaa) and not in this checkout.

Two blend tables exist in production code and they do not agree. Both are cited throughout:

- **Study table** — `mlb_core/risk/calibration.py` `BLEND_C` (lines 113–121): fitted in the 2026-10-15 BettingPros walk-forward study (`docs/analysis/bettingpros_model_vs_market_2026-10-15.md`). This is the table the PRD-04 replay's Variant B used.
- **Live board table** — `ev/daily_projections.py` `BLEND_C_BY_SPORT_STAT` (lines 215–219) plus `BLEND_C_TRAINED` (line 225): the weights that actually produce the board's `p_blend` / `blend_ev` today. For the five core NBA stats these were replaced on 2026-11-10 (Argon props direction D3) with empirical walk-forward values from `docs/analysis/nba_engine_vs_market_2026-11-01.md`. Same stats, different numbers: threes .28 (study) vs .07 (live), assists .18 vs .03, rebounds .19 vs .14, points .07 vs .06, pra .05 vs .06.

## A) Per-market evidence table

Replay counts are officials/week at final board state with the allowlist removed (Variant A), post-dedupe, from `~/workspace/beezy/prd-04-threshold-calibration-2026-11-15.md` Q1. A stat not listed in a threshold's mix scored 0 at that threshold. Coverage is Novig's two-sided coverage in the BettingPros panel (the only coverage table in the records), from `~/workspace/beezy/novig-prop-analysis-2026-11-12.md`; "contested" = prop-days with ≥3 two-sided books.

### NBA

| Market | Fitted c, study table (t, n) | Live board blend weight | Other validation (sourced, one line each) | Novig 2-sided coverage | Replay officials/wk @40 / @45 / @50 | Serving status |
|---|---|---|---|---|---|---|
| points | +0.07 (t +2.99, n=43,541) — `calibration.py` BLEND_C; study table in `bettingpros_model_vs_market_2026-10-15.md` | .06 (walk-forward replacement, D3) | Board engine c +0.02 no-absence / +0.03 oracle, n=77,513, LL engine 0.7346 vs market 0.6921 (`nba_engine_vs_market_2026-11-01.md`); forward audit ROI −9.5% (n=229, `props_forward_audit_2026-11-02.json`) | 46.7% (63.3% contested) | 1 / 1 / 1 | Served; display-only for officials (excluded on evidence, `ev/model_picks.py` header) |
| rebounds | +0.19 (t +7.71, n=44,276) | .14 (walk-forward replacement, D3) | Board engine c +0.13 no-absence (refit t 9.4), LL engine 0.7045 vs market 0.6876 (`nba_engine_vs_market_2026-11-01.md`; refit in `props_signal_gating_and_blend_refit_2026-11-02.md`); forward audit ROI −7.2% (n=259) | 59.3% (70.1%) | 5 / 2 / 0 | Served; **official-eligible** (`PROPS_SIGNAL_ALLOWLIST`) |
| assists | +0.18 (t +7.65, n=42,723; the 210,886 figure in Argon's round-1 ruling is the pooled all-stats n in the study, not the assists n) | .03 (walk-forward replacement, D3; a blend weight, not eligibility) | Board engine c +0.09 no-absence (refit .085, t 5.7); 2025 walk-forward c +0.01, "now noise" (`ev/model_picks.py` D3 note); forward audit ROI −18.8% (n=133, CI [−36.6, −3.0]) | **0.0%** (24,967 prop-days) | 7 / 5 / 3 | Served; display + tracked only (removed from allowlist 2026-11-10, Argon D3) |
| threes | +0.28 (t +8.32, n=40,639) | .07 (walk-forward replacement, D3) | Board engine c +0.19 no-absence (refit .190, t 8.4), LL engine 0.6798 vs market 0.6735; forward audit ROI −3.5% (n=225) | 67.1% (79.6%) | 1 / 1 / 0 | Served; **official-eligible** (`PROPS_SIGNAL_ALLOWLIST`) |
| pra | +0.05 (t +2.52, n=39,707) | .06 (walk-forward replacement, D3) | Board engine c +0.02 no-absence / +0.04 oracle, n=60,719; forward audit ROI −26.5% (n=107, CI [−48.0, −1.5]) | 0.9% | 3 / 0 / 0 | Served; display-only for officials (excluded on evidence) |
| pr | no fitted weight (BettingPros carries no pr lines — `ev/model_picks.py` "NOT measured at all") | .06 (prior, set at/below components' measured c) | Forward audit ROI −1.7% (n=79, CI spans 0) — the only other evidence found | not reported in the coverage doc | 1 / 0 / 0 | Served + tracked; never official-eligible (unmeasured) |
| pa | no fitted weight (same as pr) | .05 (prior) | Forward audit ROI +14.8% (n=41, CI [−16.8, +45.3] spans 0) | not reported | 0 / 0 / 0 | Served + tracked; never official-eligible (unmeasured) |
| ra | no fitted weight (same as pr) | .11 (prior) | Forward audit ROI +1.3% (n=67, CI spans 0) | not reported | 0 / 0 / 0 | Served + tracked; never official-eligible (unmeasured) |
| steals | no fitted weight (no BettingPros lines) | .05 (prior) | Forward audit ROI 0.0% (n=35) — the only other evidence found | not reported | 0 / 0 / 0 | Served + tracked; never official-eligible (unmeasured) |
| blocks | no fitted weight (no BettingPros lines) | .05 (prior) | Forward audit ROI −30.9% (n=22, CI spans 0) | not reported | 0 / 0 / 0 | Served + tracked; never official-eligible (unmeasured) |
| turnovers / stocks / minutes / double_double / triple_double | no fitted weight | no per-stat entry (generic fallback, see gaps) | No validation found in `docs/analysis/`; no picks in the forward audit. Quote keys are mapped in `ev/props.py` `STAT_KEYS_BY_SPORT["nba"]` only | not reported | 0 / 0 / 0 | Quote-mapped; no official path |

### NHL

| Market | Fitted c, study table (t, n) | Live board blend weight | Other validation (sourced, one line each) | Novig 2-sided coverage | Replay officials/wk @40 / @45 / @50 | Serving status |
|---|---|---|---|---|---|---|
| sog | +0.30 (t +4.9, n=30,625 scored) — BLEND_C; grace-window rerun fit c +0.34 (t +8.2, n=72,485) (both in `bettingpros_model_vs_market_2026-10-15.md`) | .30 (the trained SOG model's measured c applied as a prior to the board engine) | Model LL 0.6806 vs Pinnacle close 0.6823 (n=16,267) and soft-layer blend ROI +5.1% [+0.2, +10.0] at the 3–12pp gate, n=1,653 gated bets (`~/workspace/beezy/sog-replication-2026-11-11.md`; also `~/workspace/beezy/github-metric-sweep-2026-11-11.md`); first study: NO_EDGE, c +0.10 ± 0.11 on ~3 months of training (`nhl_sog_validation_2026-10-14.md`); forward audit ROI +1.7% (n=447) | 80.0% | 15 / 5 / 2 | Served (empirical board engine); **not** official-eligible — `ev/model_picks.py`: "NOT measured at all: NHL sog on the board engine"; display + tracked |
| saves | no entry in BLEND_C (production blend via the live board table) | .15 board engine (prior kept because the fit is regime-dependent); .35 for trained rows (`BLEND_C_TRAINED`, weakest season's value) | Board engine c +0.48 pooled (t 4.5, n=7,287; by season −0.23 / +0.84 / +0.19), LL 0.6919 vs market 0.6920, ROI5 +1.5% (n=2,575) (`nhl_engine_vs_market_2026-11-01.md`); trained model c +0.75 (t 7.3, n=7,350), LL 0.6879 vs market 0.6920, ROI5 +7.2% (n=3,530), regime-dependent (`nhl_trained_serving_2026-11-01.md`); xG-study c +0.69 (t 6.9, n=7,348), gap≥5pp ROI +6.7% pooled but −1.0% in 2025 (`nhl_xg_saves_goals_validation_2026-10-16.md`); forward audit ROI +1.0% (n=43) | 63.1% (78.9% contested) | 0 / 0 / 0 (zero at every threshold; rows fail earlier checks) | Served; **official-eligible** (sole NHL allowlist entry), plus the `saves_hardening` gates (dual-confirmed starter, residual centering, regime gate; file in the audit worktree) |
| goals | no entry in BLEND_C | .03 board engine; .37 trained rows | Board engine c +0.03 (t 1.0, n=52,481), LL 0.4186 vs market 0.4113, ROI5 −4.1% (n=18,454) (`nhl_engine_vs_market_2026-11-01.md`); trained model c +0.37 (t 5.8, n=52,783), LL 0.4094 vs market 0.4107, ROI5 −0.2% (n=4,039) (`nhl_trained_serving_2026-11-01.md`); xG study c +0.38 (t 5.9), gap≥5pp ROI −0.0% (n=3,975); forward audit ROI −7.7% (n=310) | 34.5% | 0 / 0 / 0 | Served; display + tracked; D4 shadow cohort on trained rows only (exchange/soft prices, hold < 4.5%, judged 2026-12-28 or n=150) |
| assists | no entry in BLEND_C | .06 board engine; .34 trained rows | Board engine c +0.06 (t 2.7, n=68,763), LL 0.6352 vs market 0.6239, ROI5 −3.8% (`nhl_engine_vs_market_2026-11-01.md`); trained c +0.34 (t 6.9, n=68,898), LL 0.6245 vs market 0.6238, ROI5 −0.3% (n=16,403); xG study c +0.34 (t 7.0), gap ROI −0.5% (n=16,344); forward audit ROI +2.7% (n=286) | 86.8% | 3 / 0 / 0 | Served; display + tracked; D4 shadow cohort (same terms as goals) |
| points | no entry in BLEND_C | .03 board engine; .175 trained rows | Board engine c +0.03 (t 0.9, n=65,944), LL 0.6801 vs market 0.6709, ROI5 −4.0% (`nhl_engine_vs_market_2026-11-01.md`); trained c +0.175 (t 3.5, n=66,054), LL 0.6735 vs market 0.6709, ROI5 −1.5% (n=16,164); xG study c +0.19 (t 4.0), gap ROI −1.6% (n=17,053); forward audit ROI +4.4% (n=282) | 72.3% | 4 / 0 / 0 | Served; display + tracked only (no shadow cohort, per Argon D4) |
| blocked_shots | no fitted weight (no BettingPros line) | .10 (prior) | No validation found in `docs/analysis/` | 0.0% (Novig never appears; DraftKings 88.9%) | 0 / 0 / 0 | Quote-mapped (`ev/props.py`); no official path |
| pp_points | no fitted weight (no BettingPros line) | .05 (prior) | No validation found in `docs/analysis/` | not reported | 0 / 0 / 0 | Quote-mapped; no official path |
| hits / pim | no fitted weight | no per-stat entry (generic `BLEND_C = 0.10` fallback in `blend_c()` if priced) | No validation found in `docs/analysis/` | not reported | 0 / 0 / 0 | Quote-mapped in `ev/props.py` only |

Note on the trained NHL rows: the trained models (`nhl_trained_serving_2026-11-01.md`) are built and their scoring jobs run in shadow, but the board serves them only with `NHL_TRAINED_PROPS=1`, which is unset — the served board runs the empirical engine, and the trained fits above describe a model the card does not currently price from.

### NFL

Production treats every NFL stat as c = 0 (`calibration.py` comment on BLEND_C: "Anything not listed (every NFL stat, every unlisted stat) gets c=0, i.e. the market itself"). No NFL row can be official: `PROPS_SIGNAL_ALLOWLIST` has no NFL key and `NFL_HIER_SIGNAL` is empty (`ev/model_picks.py`). Hierarchical-engine rows are additionally gated out of the published board entirely (`ev/daily_projections.py` NFL live-serving gate, Argon D3 2026-11-10); legacy-engine rows are served.

| Market | Fitted c (t, n) | Live board blend weight | Other validation (sourced, one line each) | Novig 2-sided coverage (2026 panel) | Replay officials/wk @40 / @45 / @50 | Serving status |
|---|---|---|---|---|---|---|
| pass_yds | Fitted in the study, **not adopted**: c +0.43 (t +2.01, n=594), judged not significant after a multiplicity allowance over ~10 comparisons (`bettingpros_model_vs_market_2026-10-15.md` NFL section) | none (generic fallback 0.10 in `blend_c()`; officials' blend table has no NFL entries) | Model Brier 0.2508 vs market 0.2502 (study, same rows); forward audit ROI +1.0% (n=2 — no information) | 15.5% (37.9% contested) | 0 / 0 / 0 | Served (legacy engine); never official |
| rush_yds | BettingPros fit c +0.03 (t +0.27, n=1,493) — fitted, indistinguishable from zero, not adopted | none | Hierarchical-engine real-line study: c +0.25 (t 2.9) and allowlist log-score gain +0.0656 (SE 0.0153, n=1,303, holdout-confirmed) (`nfl/props/hierarchical_allowlist.json`; cited in `ev/daily_projections.py` provenance comment); forward audit ROI +49.8% (n=11 — no information) | 24.5% (49.4%) | 0 / 0 / 0 | Legacy rows served; hierarchical rows gated out of the board; never official |
| rec_yds | BettingPros fit c +0.02 (t +0.20, n=3,688) — fitted, ~zero, not adopted | none | Hierarchical allowlist log-score gain +0.1766 (SE 0.0129, n=3,329, holdout-confirmed) (`hierarchical_allowlist.json`); forward audit ROI +10.2% (n=24, CI spans 0) | 22.1% (47.5%) | 1 / 0 / 0 (the one Score-40 row is a hierarchical-engine archive row; production's serving gate would exclude it) | Same as rush_yds |
| receptions | BettingPros fit c +0.10 (t +1.15, n=3,878) — fitted, insignificant, not adopted | none | Forward audit ROI +19.6% (n=79, CI [+7.5, +45.5]) — the one positive forward cell, 6 days, legacy engine (`props_forward_audit_2026-11-02.json`) | 66.0% (84.3%) | 0 / 0 / 0 | Served (legacy engine); never official |
| pass_tds | no BettingPros blend fit (not among the four NFL stats the study reviewed; the study notes the other stats "are in the generated report but were not read") | none | Hierarchical allowlist log-score gain +0.0237 (SE 0.0067, n=1,075, holdout-confirmed) (`hierarchical_allowlist.json`); forward audit ROI −4.3% (n=16) | 85.6% (90.5%) | 0 / 0 / 0 | Same as rush_yds |
| anytime_td | never fitted (one-sided "Yes" market; no two-sided consensus exists to fit against — `pick_main_line` returns no consensus for one-sided-only players) | none | Forward audit: 0 picks. PRD-04 Q4: the week's one +2000-or-longer anytime_td row failed confluence and scored 0 | Novig present on 100% of 2026 event-days (16/16) — event presence, not two-sided prop coverage | 0 / 0 / 0 | Quote-mapped; no consensus, no official path |
| pass_attempts | never fitted (not reviewed in the study) | none | Forward audit ROI +108.5% (n=2 — no information) | 0% in the 2026 panel (DraftKings lists 27–56% on this stat family) | 0 / 0 / 0 | Served (legacy engine); never official |
| pass_completions | never fitted | none | Forward audit ROI +50.8% (n=8 — no information) | 0% in the 2026 panel | 0 / 0 / 0 | Served (legacy engine); never official |
| rush_attempts | never fitted | none | Forward audit ROI −51.9% (n=9, CI [−100, −28.4]) | 0% in the 2026 panel | 0 / 0 / 0 | Served (legacy engine); never official |
| interceptions | never fitted | none | Forward audit: 0 picks | 70.0% in the 2025 panel, 0% in the 2026 panel (panel change or Novig dropping the market is undecidable from the archive) | 1 / 0 / 0 (legacy-engine archive row) | Served (legacy engine); never official |

Pooled NFL check: the market-residual study (`docs/analysis/props_market_residual_2026-11-05.md`) found no out-of-sample gain for NFL props as a group (held-out 2025 d log loss −0.00001, z −0.0, ridge; −0.00014, z −0.5, GBDT; 9 markets, 33,434 props).

## B) Consensus and sharpness definitions, from the gate code

### Which books enter the consensus fair, and how it is computed

`ev/props.py` `build_consensus()` (lines 247–285), fed by `parse_event_props()` on the ParlayAPI event payload:

- One group per (player, stat, point). Every bookmaker in the payload with a **two-sided** quote at that point contributes its own proportional de-vigged fair P(over) (`devig_two_way`, default method "proportional"; a Prelec `devig_alpha` parameter exists in the plumbing and defaults off).
- The consensus fair is the **unweighted median** of the per-book fairs. `n_books` = the number of contributing books; `disp` = the median absolute deviation of the per-book fairs.
- **DFS / pick'em books are excluded** from the median (sleeper, underdog, prizepicks, dabble, betr, fliff — `DFS_BOOKS`), counted separately as `n_dfs`. One-sided quotes are counted (`n_onesided`) but never used: they cannot be de-vigged without an assumed vig.
- **Offshore books, Pinnacle included, DO enter the consensus** as reference prices (`ev/props.py` lines 33–36: "They still count as REFERENCE prices in the consensus (Pinnacle is the sharpest line in the pack)"). They are excluded only from `best_prices()` — the bettable best price is onshore-only (`ev/daily_projections.py` `best_prices()` docstring). On the two display odds boards (not the projection board) non-Pinnacle offshore books are dropped at the source (`JUNK_OFFSHORE_BOOKS`, owner decision 2026-11-02).
- Kambi clones are folded into one book (sugarhouse → betrivers) so a clone never double-counts.
- **Novig and ProphetX enter as ordinary ParlayAPI bookmakers** whenever the payload carries them, on the same median terms as DraftKings or FanDuel. There is no book weighting anywhere in the function.
- **Kalshi does not enter this consensus at all.** It is not a bookmaker in the ParlayAPI prop path; Kalshi props live in separate modules (`ev/kalshi_props.py` and the RFQ pricers) and never reach `build_consensus`. Its only appearance in `ev/daily_projections.py` is as a label in the NHL shadow-cohort book set.
- **Pinnacle's presence is payload-dependent**: the code admits it whenever ParlayAPI carries it ("when one quotes" — `ev/model_picks.py` line 214 comment). In the historical BettingPros study feed Pinnacle never quotes props at all (`props_signal_gating_and_blend_refit_2026-11-02.md`: "Pinnacle never does there (only ParlayAPI may carry it)"). The historical-study consensus also differed from the live one in one respect: it explicitly excluded Kalshi rows (`bettingpros_model_vs_market_2026-10-15.md` Inputs: "Kalshi, DFS, BettingPros-consensus and open rows excluded").
- The board's main line is the point with the most two-sided real books (ties: closest to a coin flip) — `pick_main_line()`, `ev/daily_projections.py` line 1261. A player with only one-sided prices gets a point and **no consensus**.

### What `sharp_agrees` compares, and which books count as sharp

`ev/daily_projections.py` lines 231–234 and `sharp_fields()` lines 1182–1201:

- `SHARP_BOOKS = {"pinnacle", "novig", "prophetx"}` — in code, "an exchange / the sharpest offshore line". DraftKings and FanDuel are not in the set.
- `p_sharp_over` = the median of the sharp books' per-book fair P(over) from the consensus, **excluding the book we would bet at** (a venue cannot confirm its own price).
- `sharp_agrees` is False only when at least one sharp book quotes AND that median prices our side more than `SHARP_TOLERANCE = 0.010` (1 point) below the whole pack's consensus side probability.
- It is **fail-open**: no sharp quote → `sharp_agrees = True`, `n_sharp = 0`. The code comment states plainly: "UNVALIDATED as a filter." In `ev/model_picks.py` `qualifies()` (line 217), `sharp_agrees is False` demotes a play from official to tracked.

### What `confluence` is

`ev/daily_projections.py` `edge_fields()` lines 1305–1323. The model's side is over if `p_model ≥ p_mkt`, else under. Then:

- `model_edge = p_model(side) − p_mkt(side)`
- `market_ev = p_mkt(side) × best_decimal_price(side) − 1` (best onshore price on that side)
- `edge_capped = model_edge > EDGE_CAP or market_ev > EDGE_CAP`, with `EDGE_CAP = 0.15` (line 342)
- `confluence = model_edge > 0 AND market_ev > 0 AND NOT edge_capped AND n_books ≥ CONFLUENCE_MIN_BOOKS`, with `CONFLUENCE_MIN_BOOKS = 3` (line 159)

So confluence is a board-row boolean requiring: model and market on the same side, both edges positive, neither edge above 15%, and at least 3 consensus books. It is the single largest killer in the funnel (PRD-02: 11,117 of 12,600 lined rows die on it). Note the two different book floors: confluence itself needs ≥3 books; the Tier-1 card gate needs ≥4.

### How `market_ev` is computed, and the exact EV constants in code today

`market_ev` prices the **bare consensus fair** (the median above, before any model blend) at the best onshore price on the model's side: `p_mkt × decimal − 1`. Its blended counterpart `blend_ev` prices the same best quote at `p_blend` (`blend_side_ev()`, lines 1205–1213), where `p_blend` uses the live board blend table (section A preamble) with the posterior clamped to the market ± `BLEND_MAX_SHIFT = 0.08`.

Constants in the gate path today:

| Constant | Value | Where |
|---|---|---|
| Tier-1 card band on market_ev | 0.030 ≤ market_ev ≤ 0.100 | `ev/daily_card.py` `is_confluence_play()` |
| Tier-1 model_edge floor | ≥ 0.015 | same |
| Tier-1 book floor | n_books ≥ 4 | same |
| Tier-1 score floor | beezy_score ≥ 40 (`CONFLUENCE_MIN_SCORE`) | `ev/daily_card.py` line 51 |
| Confluence edge cap | model_edge or market_ev > 0.15 kills confluence | `ev/daily_projections.py` `EDGE_CAP` |
| Official blend_ev floor | blend_ev ≥ 0.025 (`OFFICIAL_MIN_BLEND_EV`) | `ev/model_picks.py` line 62 |
| Tier-2 outlier band | 0.025 ≤ market_ev ≤ 0.150, n_books ≥ 3, disp ≤ 0.06 | `ev/daily_card.py` `is_ev_outlier()` |
| Dislocation fallback (only when <2 confluence plays on the slate) | n_books ≥ 5, disp ≤ 0.035, 0.040 ≤ ev ≤ 0.095, book not offshore | `ev/daily_card.py` `is_dislocation_fallback_play()` |

**Discrepancy flagged for the consult:** the PRD-04 calibration record (Q4) states that "the D4 caps cap blended EV at 10%". No such cap exists in the Python gate code at this checkout: `blend_ev` has a floor (0.025) and **no upper bound** in `ev/model_picks.py` or `ev/daily_card.py`. The 10% ceiling that does exist is on `market_ev` in the Tier-1 band. Argon's round-1 ruling ("Keep MAX_MARKET_EV = 0.10 and MAX_BLEND_EV = 0.10 absolute") therefore describes a blend cap the code does not currently enforce.

Beezy Score construction (`mlb_core/alerts/beezy_score.py`): edge up to 60 points (4 points per 1% of edge, full at 15%), consensus up to 20 (3 books = 0, 12+ = 20), hit probability up to 20 (15% = 0, 50%+ = 20); the consensus and hit components are scaled by min(edge / 2%, 1), and on confluence rows the scored edge is min(model_edge, market_ev) (`score_inputs()`).

### Opening prices vs later prices

The gate makes **no distinction between an opening price and a later price** anywhere. What exists instead:

- The picks job (`props-model-picks`) runs **hourly at :40 UTC**; the board refreshes at :25/:55 (`deploy/setup_model_picks.sh` line 4).
- A pick is logged at its **first qualifying sighting** with that sighting's price and is never re-priced or re-logged: `_already_logged()` — "First qualifying sighting wins (never re-priced or re-logged), so the record cannot be cherry-picked after the fact" (`ev/model_picks.py` module docstring and lines 296–306).
- Freshness: a board payload older than 45 minutes logs nothing (`MAX_PAYLOAD_AGE_MIN = 45.0`); a row needs `mins_to_start ≥ 30` (`MIN_MINS_TO_START`).
- The published Daily Card snapshot is write-once per day (`save_locked_card()` skips when the day's locked card exists).
- CLV is measured after the fact, not gated on: `capture_closing()` compares the logged price to the board archive's **last pre-game state at the same line** (a moved line is not a comparable close).

Net effect: the system takes whichever qualifying price the hourly job sees first after a board refresh. In practice that is often an early or intraday price rather than a close, but nothing in the code targets openers as such, and nothing waits for confirmation from later prices.

## C) Evidence gaps

For every market with no fitted weight in the study table, what has and has not been run, on the documents' own wording:

- **NBA pr / pa / ra** — never fitted: "BettingPros carries no NBA pr / pa / ra lines" (`ev/model_picks.py`); "NOT measured at all (no real lines to test them on)". The live board weights (.06 / .05 / .11) are priors "set at or below the components' measured c" (`ev/daily_projections.py` provenance comment). The only outcome evidence is the 13-day forward audit (n=79 / 41 / 67, every CI spans 0).
- **NBA steals / blocks** — never fitted (no BettingPros lines, same note). Live weights (.05 / .05) are priors. Forward audit only (n=35 / 22).
- **NBA turnovers / stocks / minutes / double_double / triple_double** — never fitted; no study in `docs/analysis/` mentions validating them; no forward-audit picks. Quote keys exist in `ev/props.py` and nothing else was found.
- **NHL blocked_shots** — never fitted ("no NHL blocks line" in BettingPros, per the `ev/daily_projections.py` provenance comment). Live weight .10 is a prior. Novig coverage 0.0%.
- **NHL pp_points** — never fitted (same note). Live weight .05 is a prior.
- **NHL hits / pim** — never fitted; not even a per-stat prior (generic 0.10 fallback if ever priced). No validation found.
- **NHL sog on the board engine** — a distinct gap: the fitted weights (+0.30 / +0.34) belong to the trained research model and the BettingPros study; `ev/model_picks.py` states the stat is "NOT measured at all … on the board engine", and the live board weight (.30) is the trained model's c applied to the empirical engine as a prior. The board engine that actually serves SOG rows has never had its own blend fit.
- **NHL saves** — fitted, but the answer depends on the engine: board engine +0.48 pooled with season values −0.23 / +0.84 / +0.19 (regime-dependent, `nhl_engine_vs_market_2026-11-01.md`); trained model +0.75 with the same regime pattern. No single stable fit exists; the live board weight (.15) is a deliberately conservative prior, not a fit.
- **NFL pass_tds** — no blend fit was read: the BettingPros study reviewed only four NFL stats and states the others "are in the generated report but were not read". What exists instead is a different measurement on a different engine: the hierarchical model's log-score gain at real book lines (+0.0237, n=1,075, holdout-confirmed, `hierarchical_allowlist.json`). That engine's rows are gated out of the served board, so the evidence and the serving path do not currently meet.
- **NFL anytime_td** — never fitted and structurally un-fittable in this framework: the market is one-sided, so no two-sided consensus fair exists to fit a blend against.
- **NFL pass_attempts / pass_completions / rush_attempts / interceptions** — never fitted (not among the four reviewed stats). Evidence is the forward audit only, at n ≤ 9 per stat.
- **NFL fitted-but-not-adopted (distinct from never fitted)** — pass_yds (+0.43, t +2.01, n=594: dismissed on multiplicity), receptions (+0.10, t +1.15), rec_yds (+0.02, t +0.20), rush_yds (+0.03, t +0.27 on the BettingPros feed; +0.25, t 2.9 on the hierarchical engine's real lines — two different engines, two different answers). Production applies c = 0 to all four. The study's own caveat also applies to all NFL fits: the model scored only 6–20% of consensus rows in 2022–24 and about 0 in 2025 in that build, so "NFL results below are therefore thin and should not be read as a verdict".

---

*Compiled Nov 15, 2026 from: `mlb_core/risk/calibration.py`; `ev/props.py`, `ev/daily_projections.py`, `ev/model_picks.py`, `ev/daily_card.py`; `mlb_core/alerts/beezy_score.py`; `nfl/props/hierarchical_allowlist.json`; `docs/analysis/` (bettingpros_model_vs_market_2026-10-15, nba_engine_vs_market_2026-11-01, nhl_engine_vs_market_2026-11-01, nhl_trained_serving_2026-11-01, nhl_sog_validation_2026-10-14, nhl_xg_saves_goals_validation_2026-10-16, props_signal_gating_and_blend_refit_2026-11-02, props_forward_audit_2026-11-02.json, props_market_residual_2026-11-05); `~/workspace/beezy/novig-prop-analysis-2026-11-12.md`; `~/workspace/beezy/prd-04-threshold-calibration-2026-11-15.md`; `~/workspace/beezy/sog-replication-2026-11-11.md`.*
