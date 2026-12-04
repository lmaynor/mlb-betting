# Full-sweep number provenance — registry-wide coverage map

Nov 18, 2026. Read-only audit. Sources: the registry (`~/workspace/beezy/WORKSTREAMS.md`, read in full), the code in `~/workspace/mlb-betting-fixes` (post-merge main, PR #342 + #343), the Argon verbatim archive, and the flaws audits. Every provenance claim below was checked against the actual file or ruling; anything unverified is labeled UNKNOWN, never guessed.

## Plain-language summary

Luc asked whether the three measurement runs now in flight cover everything, or whether some work streams are still running on numbers nobody has ever measured. The answer: the three runs cover the new prop-pricing core only. Across the whole registry there are **68 operative numbers or tight parameter families**. Of those:

- **17 are MEASURED** — computed from our own banked data, with the dataset named.
- **43 are ARGON-EST** — Argon estimates, ruling parameters, or judgment bars, never measured on our data. Most of these are decision bars (pass/fail thresholds), which is fine; the dangerous subset is the dozen or so that *price* things or *gate* live rows.
- **2 are STALE** — measured once, then superseded by newer refits or transplanted from one engine to another.
- **2 are LUC's own choices** — staking and the mission hurdle, not computation targets.
- **1 is RESOLVED** — the invented 0.37% drag, removed by PR #343.
- **1 is UNKNOWN** — the live sharp tolerance 0.010, no provenance found anywhere.
- **2 are SCHEDULED** — evaluations dated Nov 20, not yet run.

The worst gaps, ranked by impact times computability, are at the end of this memo (and in the report to the parent). The single worst is live in code right now: the NHL skater blend weights 0.10/0.12/0.12 that the shadow gate uses to price Tier-2 skater rows are numbers Argon admitted were invented in the meeting, and they override measured values (0.37/0.34/0.175) that already exist. The second worst is the winner's-curse shrink applied to every official play's edge (knee 0.08, tau 0.04) — an Argon formula that has never been fitted to our ledger, even though the ledger it would be fitted on already exists.

Streams that need nothing: MIN (closed, grades measured), OPS cost numbers (measured from real billing), AUT-09/AUT-10 staking and caps (Luc's), OPS-12 hurdle (Luc's), DEC program eval bars (concluded, frozen, or killed), AEO (no operative numbers), VND prices (contract facts; soaks due Nov 25, not overdue), and the closed verdict studies RES-07, RES-08, RES-10, LAD-04, LAD-05, NOV-04 (all measured, all closed).

Two things the three runs do NOT cover that Luc should know: (1) the discovery screen file Run 3 rewires contains two fail-open defaults — a t-stat assigned by rule (2.5 if c ≥ 0.25 else 1.0) when the clustered standard error cannot be computed, and a consensus-only ROI default of 0.02 when the input column is missing; Run 3's wiring pass should remove or harden both, and (2) the live Novig maker study (running to Nov 28) labels DraftKings and FanDuel as sharp books in `ev/novig/maker.py`, contradicting Luc's standing doctrine and PRD-04's sharp set — a code/ruling inconsistency to note, not touch (gated module).

## How to read the table

- **Provenance:** MEASURED / STALE / ARGON-EST / LUC / RESOLVED / UNKNOWN / SCHEDULED. ARGON-EST covers both "Argon estimated this quantity" and "Argon set this decision bar." The distinction matters: a bar is a rule we chose; an estimate is a claim about the world. Both are flagged, but only estimates can be wrong in a way that misprices bets.
- **Computable:** the exact banked dataset that could measure or re-measure it, or "no data" when none exists.
- **Run cover:** which of the three in-flight runs covers it (1 = pair correlations, 2 = mask census, 3 = screen wiring + real run), or "—" when none does.

## RES-12 — profitable-market engine (Argon spec RUL-20261117)

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 1 | Capability-mask damper / veto | veto pop_delta > 0.120, 50% damper above 0.080 — `ev/capability_mask.py:328-358` | ARGON-EST (spec Module 1) | RES-10 pop grid + RES-11 shadow triggers (banked pop deltas + outcomes) — pure measurement | — (Run 2 counts mask survival, not threshold validity) |
| 2 | Capability-mask peer gate | peer median ≥ 1.5pp closer (0.015), model corroboration ≤ 0.060 — `capability_mask.py:326-350` | ARGON-EST (spec Module 1) | Same fired-slice banks as #1 | — |
| 3 | Capability-mask archetype gates | e.g. fg3a ≥ 0.55 + vacated ≥ 0.04 + spread ≤ 5.5; tgt_share 0.08–0.24 + adot ≥ 9.5 + gap ≥ 8.0; breakaway ≥ 0.28; wind > 14; shell ≥ 0.55; ixg_gap ≥ 1.8 — `capability_mask.py:170-270` | ARGON-EST (spec Module 1) | NBA: banked game logs (hoopR mirror / sports-leader game logs); NHL: shift-chart + goalie banks; NFL context thinner | — |
| 4 | Lambda-crossing tau + velocity lockout | tau 0.045 retail / 0.025 Novig; velocity lockout 0.025 — `ev/lambda_crossing.py:50,104,145` (D_strike = (1+tau)/P_lambda, Luc's corrected form) | ARGON-EST (spec Module 2) | RES-11 OddsAccum intraday frame (Oct 15–Nov 16) via `scripts/lambda_crossing_eval.py` on real data — input prep needed, script exists | — (not in Runs 1–3) |
| 5 | Tail-taker triggers | TAIL_NO_LAY edge ≥ 0.025 + ROI_collateral ≥ 0.030; TAIL_YES_SMASH d_over ≥ 3.50, edge ≥ 0.020 + net EV ≥ +5.0% — `ev/tail_taker_layer.py:137-172` | ARGON-EST (spec Module 4) | Partially: LAD-04 Novig rung bank (Oct 16–Nov 15) for the NO-lay side; Kalshi tail prices not banked | — |
| 6 | Combo-taker triggers | ROI_no_taker ≥ +3.0%, per-contract edge ≥ 0.025, rotten-leg q−pλ ≥ 0.050 — `ev/combo_taker_scanner.py:117,155-158` | ARGON-EST (spec Module 5) | No banked Kalshi combo quote tape — not computable today | — |
| 7 | Combo liability caps | $75/player, $150/game, $15/combo — `combo_taker_scanner.py:192-201` | ARGON-EST (spec risk parameters) | Risk choice, not a measurement; caps are Luc-adoptable as-is | — |
| 8 | Futures sleeve entry / exit | entry \|P_sim − q\| ≥ 0.080 AND EV ≥ +12%; exit at q + 0.75·(P_sim − q) — `ev/futures_sleeve.py:194-200` | ARGON-EST (spec Module 8); the 0.080 was admitted as an illustrative threshold presented as a measurement (audit Answer 1) | No banked futures prices; no P_sim source banked — needs a build (futures banking + season simulator) | — |
| 9 | Futures sleeve split | daily 0.80–0.85, default 0.825 — `futures_sleeve.py:57-72` | ARGON-EST (spec Module 8, allocation choice) | Allocation choice, not a measurement | — |
| 10 | Novig waterfall states | taker edge ≥ 0.025 + L1 ask ≥ $25; maker delta = max(0.035, delta_0 + 0.50·disp + time/news terms), cap +0.010 over book bid, $5 notional — `ev/novig/waterfall.py:72,135,154-161` | ARGON-EST (spec Module 7) | NOV-03 maker-study bank — evaluable after the study closes Nov 28 (gated until then) | — |
| 11 | Discovery-screen classification thresholds | c_stat ≥ 0.25, t ≥ 2.0, ΔLL < 0, ECE ≤ 0.015, ΔROI ≥ +2.0%; outlier-only at P4 ROI ≥ +2.5%; eligibility ≥ 4 books / ≥ 1,000 rows / ≥ 40 dates — `scripts/discovery_screen_res12.py:5-12,62-88` | ARGON-EST (spec Module 9); ECE ≤ 0.015 is also the standing house doctrine | The run itself reports how many cells pass; whether the bars are right is a separate calibration question on the same banks | Run 3 (wiring + first real run) |
| 12 | 47-market capability matrix | 47 rows (NBA 11, NFL 10, NHL 7, MLB 10, soccer 9), qualitative gates/modes — `data/market_capability_matrix.csv` | ARGON-EST (spec Module 0, qualitative assignments) | Banked-data check per group: NBA props rich (AN+BP+OddsAccum); NHL props banked; NFL history VOID (AN replication), forward capture only; MLB prices banked 2024+ but production distributions mostly absent; soccer props (Shots, Shots on Target, Anytime Goal) never banked — only gamelines; NBA DD/TD are proxy constructs, not banked markets | — (matrix coverage is this sweep's job) |

## PRD-04 — officials gate and pricing (RUL-20261115 R2+R3, adopted)

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 13 | NBA core blend weights | threes .07, rebounds .14, points .06, pra .06, assists 0.00 — `ev/daily_projections.py:224-231` (BLEND_C_BY_SPORT_STAT) | STALE — measured walk-forward Nov 10 (Argon D3 direction), but Nov 16 refits disagree: NBA-05 plain walk-forward threes +0.18 / rebounds +0.13, decay form threes +0.12 / rebounds +0.07 | Re-fit from the walk-forward harness (`scripts/nba_engine_vs_market.py`) on the enlarged bank | — |
| 14 | NHL board priors | sog .30, saves .15 — `daily_projections.py:224-231`, flagged BLEND_PRIOR_PENDING_BOARD_FIT | STALE/transplant — sog .30 is the *trained* model's measured c applied to board rows; saves .15 is a prior kept against a regime-dependent pooled fit (+0.48 pooled, −0.23/+0.84/+0.19 by season) | Board-engine fit from banked projections history + outcomes (RES-07 frame + board payloads); unlocks the Tier-2 48→42 floor (needs c ≥ 0.15 at t ≥ 2.5) | — |
| 15 | BLEND_C_TRAINED | goals .37 (t 5.8), assists .34 (t 6.9), points .175 (t 3.5), saves .35 (weakest season of pooled +.75) — `daily_projections.py:239` | MEASURED — walk-forward refits, BettingPros Oct 2022–Oct 2026 (`docs/analysis/nhl_trained_serving_2026-11-01.md`) | Already measured; re-fit on accrual is the Nov 24/Dec 21 schedule | — |
| 16 | Skater R3 weights | goals .10 / assists .12 / points .12 — `ev/prd04_officials.py:135` (TRAINED_SKATER_WEIGHTS), repricing Tier-2 skater rows in the shadow gate | ARGON-EST — **admitted invented** in audit Answer 2 ("invented in-turn heuristic shrinkage presented as a binding spec, withdrawn in full"); overrides the measured .37/.34/.175 in the shadow gate | Measured alternative already exists (#15); re-fit from banked NHL trained props if a new number is wanted | — |
| 17 | shrink_edge | knee 0.06, tail slope 0.35, cap 0.10 — `mlb_core/risk/calibration.py:87-91` | MEASURED-informed — graded +EV alerts in the 12%+ bucket claimed 61.6% but hit 49.9% (n=2,474, Oct 16 quant audit); knee/slope/cap are round-number parameterizations of that measurement | Re-fit the calibration curve from the graded PROPS ledger (banked) | — |
| 18 | concave_shrink_edge (winner's curse) | knee 0.08, tau 0.04 — `mlb_core/risk/calibration.py:281-300` (WINNERS_CURSE_KNEE/TAU), applied to every official EV in the picks path | ARGON-EST — "Argon data-methods D4, exact form"; never fitted to our data | Fit knee/tau on the graded PROPS ledger (realized hit rate vs raw gap) — pure measurement | — |
| 19 | Sharp-weighted consensus | sharp 2.0 / primary retail 1.0 / secondary 0.5 / DFS-offshore 0.0; sharp earns 2.0 only at hold ≤ 6.5% — `daily_projections.py:1257-1278` (PRD04_SHARP_WEIGHT etc.) | ARGON-EST (RUL-20261115 R2, adopted) | Weighting fit from the ClosingPanel bank (Nov 15+, per-book closes + outcomes) — moderate build; note AN panels carry no Pinnacle/Novig, so the sharp half of the test needs the closing panel | — |
| 20 | Live sharp tolerance | SHARP_TOLERANCE = 0.010 — `daily_projections.py` (live fail-open sharp_agrees check) | UNKNOWN — no provenance found in code comments, rulings, or memos | Re-derive from the graded-alerts ledger | — |
| 21 | Tier floors / caps / bands | Tier 1 floor 40, Tier 2 floor 48→42, MAX_BLEND_EV 0.100, band floor 0.025, +500 odds ceiling, market_ev band [3%, 10%], model_edge 1.5%, MIN_BOOKS 4 — `ev/prd04_officials.py:44-135` | ARGON-EST (RUL-20261115 R1–R3, adopted by Luc; floors/caps are decision bars) | The shadow week (running to Nov 24) is the measurement; day-8 read judges them | — (shadow in progress) |
| 22 | Fail-closed sharp check + Kalshi fallback | p_blend within +2.5pp of sharp ref AND ref clears +0.5% EV; Kalshi fallback: spread ≤ 0.04, depth ≥ 500, age ≤ 900s, mid 0.15–0.85, veto at \|gap\| > 0.030 — `prd04_officials.py:88-113` | ARGON-EST (RUL-20261115 R2+R3, adopted) | Shadow tape (sharp_status fields banked per row); Kalshi fallback cannot activate on ParlayAPI feed (no depth/trade tape — fail-closed by construction, per PR body) | — (shadow in progress) |
| 23 | Opener cohort params | NBA 22:30–01:30 / 09:00–13:00 CT, NFL Wed 12:00–16:00 / Sun 07:30–10:00, 10-min polls, disp ≤ 0.045 @3 books / ≤ 0.060 @4+, mins_to_start ≥ 180 / ≥ 600 overnight — `ev/prd04_openers.py` | ARGON-EST (RUL-20261115 R2, adopted) | The 14-day opener shadow test (proof bars in the ruling) is the measurement | — (shadow in progress) |

## AUT — autopilot and own-account bettor

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 24 | AUT-01 design gates | net EV floor 1.5% (Kalshi gross form 2.30%), EV cap 10%, odds ceiling +300, anchor n_books ≥ 4, dispersion (MAD) ≤ 0.04, thin-anchor range ≤ 5.0pp, consensus-age caps (median ≤ 25m / oldest ≤ 45m; ≤ 15m / ≤ 30m inside T-60), target quote ≤ 5m, slippage cap 1.0pp — `ev/autopilot/config.py:89-115` | ARGON-EST (RUL-20261115-autopilot-design §3/§5 + CLV definition ruling; decision gates) | The Dec 1 scoring judges outcomes under these gates; whether the gate values are optimal is a later sensitivity question on the banked ledger | — |
| 25 | AUT-01 CLV bars (amended) | Bar 1 n ≥ 150 across ≥ 7 game days, per-slice n ≥ 40; Bar 4 all-intent drift ≥ −0.50pp; Bar 5 filled drift ≥ −1.00pp; Bar 6 retention ≥ 0.50; Active-Exchange cutoff ≥ 80% move rate, hold ≤ 4.5% — `ev/autopilot/config.py:118-135` | ARGON-EST (RUL-20261116-autopilot-clv-drift) | Dec 1 scoring pass (scheduled) | — |
| 26 | Fill-cost drag | 0.0 — `ev/autopilot/config.py:89` (`fill_cost_drag`) | RESOLVED — the 0.0037 Argon figure was admitted invented (audit Q1) and removed by PR #343; net == gross until a measured cost is banked | A measured cost is computable from NOV-01/NOV-03 banked fills (Novig pre-game fees are modeled 0; Kalshi fee 0.07·p·(1−p) is a venue fact) | — (fixed) |
| 27 | Ownbettor rule gate | net EV ≥ 1.5%, odds ceiling +300, limit orders only — `ev/ownbettor/rules.py:5-8` | ARGON-EST origin (RUL-20261115 §3/§5), adopted as the standing rule | Same as #24 | — |
| 28 | Ownbettor staking | bankroll $1,000, per-bet hard cap $100, daily caps 20 bets / $200 filled, daily loss stop $50 — `ev/ownbettor/config.py:34-48` | LUC (Nov 16 amendment; loss stop = the repo's standing 5%-of-bankroll convention) | Not a computation target | — |
| 29 | Kelly fraction | 0.15 — `ev/ownbettor/config.py:36`, `ev/autopilot/config.py` (kelly_fraction) | ARGON-EST origin (RUL-20261115 standing fraction), adopted; a risk-appetite parameter | Not a computation target (risk choice) | — |

## NHL / NBA — model programs

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 30 | NHL saves blend c | study fit +0.75; serving table 0.35 (weakest season) — `daily_projections.py:239` + saves hardening | MEASURED — pooled LL 0.6879 vs market 0.6920, n=7,350 (study); serving value is the weakest-season measurement | Dec 21 promotion read at n=400 | — (scheduled read) |
| 31 | NHL saves price gate | model must beat ≥ 4-book median consensus by ≥ 3.0pp — `nhl/props/saves_hardening.py:66-67` (PRICE_GATE_MIN_EDGE 0.03, MIN_BOOKS 4) | ARGON-EST ("Props D1(iv)" direction) | Sensitivity-checkable on the same saves bank (LL/ROI by gate width) | — |
| 32 | NHL saves promotion bar | promote iff LL gain ≥ +0.0020 and ROI > 0 at n=400, Dec 21 — NHL-02 | ARGON-EST (Pack 3 direction D2; decision bar) | Dec 21 read (scheduled) | — |
| 33 | NHL SOG headline | LL 0.6806 vs Pinnacle close 0.6823, n=16,267; soft-layer ROI +5.1% [+0.2, +10.0] at the 3–12pp gate, n=1,653 — NHL-01 | MEASURED — Nov 11 replication on banked data | Re-judged with the Nov 24 cohort (standing schedule) | — |
| 34 | NHL SOG cohort bar (H2) | 0.0010 LL bar, Nov 24 — NHL-05 | ARGON-EST (pre-registered judgment bar) | Nov 24 read (scheduled) | — |
| 35 | NBA trio Dec 15 gate | n=75 per market — NBA-04 / RES-05 (note: RUL-20261116 replaced the Dec 15 gate form with a pooled calibration-and-edge read + INSUFFICIENT_N rule; NBA-05 showed the forward gate fires too rarely to reach n=75 — projected n≈12/9/0–2) | ARGON-EST (judgment bar, form since amended) | Dec 15 read as amended | — |
| 36 | RES-07 promotion audit | saves LL gain +0.0032 / ROI5 median +3.3% / c +0.63 (gate terms met, season split fails); SOG LL gain +0.0009, ECE 0.008; NBA points/rebounds/threes c refits +0.01/+0.13/+0.23 — `promotion-audit-softline-2026-11-16.md` | MEASURED — uniform audit on banked data, Nov 16 | Done; feeds Dec 21 (saves) and Dec 15 (NBA) | — |

## RES — methodology

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 37 | RES-01 screen bars | promote at c ≥ 0.25 and median-book ROI5 ≥ +3% — RES-01, Nov 24 | ARGON-EST (standing screen standard) | Nov 24 screen (scheduled) | — |
| 38 | RES-09 engine + first scan | floors ≥ 4 books / ≥ 1,000 rows / ≥ 40 dates; first scan: 84 cells, 10,624 settled rows, 0 passing — `scripts/discovery_screen.py` | Thresholds ARGON-EST (RUL-20261116 Q3); the scan results MEASURED | Done; engine kill rides RES-01 Nov 24 | — |
| 39 | RES-10 pop screen | delta grid 3/5/8pp; 567 cells, 43 pops, 12 Bonferroni survivors — `distribution-pop-screen-2026-11-16.md` | Grid ARGON-adopted design; the pop counts MEASURED on the genuine AN panels (Nov 16) | Done; pops are confirmation candidates on forward banking | — |
| 40 | RES-11 deltas + Stage 2 bars | deltas {0.030, 0.045, 0.060, 0.080}, primary 0.045 — `ev/res11_pop.py:50-51`; Stage 2 bars N ≥ 400, G ≥ 14, retention ≥ 0.50, CLV ≥ +1.50% (lo CI > +0.50%), drift ≥ −0.50pp, ROI ≥ +1.5% (Dec 13) | ARGON-EST (RUL-20261116-intraday-pop-approach); Stage 1 measured per-delta performance on the replay frame (retention 0.83 at 0.045 variant 1; variant 2 chosen by Luc) | Dec 13 judgment (scheduled; shadow running) | — |
| 41 | RES-06 Prelec alpha + bake-off | alpha 0.92 (fitted on the Nov 14 frozen panel, 1,328 quotes / 24 games / 7 dates); bake-off: Power log-loss 0.3703 / tail ECE 0.0244 vs cap 0.020; Prelec tail signed bias −0.0160 vs floor −0.015 — `res06-bakeoff-2026-11-14.md` | Alpha MEASURED (small sample); bars ARGON-EST (RUL-20261114, since reconciled Nov 18: bake-off = selection gate, 35 dates = admissibility, LOO unified at 250) | Nov 25 re-run (scheduled, instructions already amended) | — |
| 42 | RES-08 kill bars + result | kill at pooled ROI < +2.0% (or lower CI < 0) or mean price-ratio CLV < +1.0%; result: killed as specified (config A +2.36% at delta 0.03 but lower CI < 0 at every delta) — `p4-consensus-outlier-replay-2026-11-16.md` | Bars ARGON-EST (RUL-20261116 Q1/Q3); the replay results MEASURED on the AN backfill panel | Done (closing-board form killed) | — |
| 43 | RES-05 confluence judgment | Dec 15 at n=75 | ARGON-EST (judgment bar) | Dec 15 read (scheduled) | — |
| 44 | RES-02 / RES-03 tests | residual-training test; calibration/shrinkage test (ECE ≤ 0.015 + concave shrinkage) — both scheduled Nov 20 | SCHEDULED — promised evaluations not yet computed (not overdue) | Nov 20 runs | — |
| 45 | RES-04 H1 audit | tool built (PR #232), frozen until Dec 21, never run | SCHEDULED — promised evaluation never computed (by design, frozen) | Dec 21 | — |

## LAD — ladders

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 46 | Ladder devig routing | LADDER_DEVIG_BOOKS {novig, fanduel, hardrock, draftkings, bet365} + skewed-stat set + skew band p ≤ 0.35 / ≥ 0.65 — `ev/props.py:388-414` (`ladder_devig_fair`, unused by live paths) | ARGON-EST (RES-12 spec Module 3) — and in conflict with the RES-06 ruling, which set LADDER_DEVIG_BOOKS = {"novig"} on promotion; two Argon texts disagree, code follows the later one. Inert today (helper unwired, RES-06 never promoted) | The Nov 25 RES-06 re-run settles Power-vs-proportional; the book-set conflict needs a ruling call at promotion time | — (adjacent: Nov 25 re-run) |
| 47 | LadderCard display gates | VERIFIED DISLOCATION: ≥ 4 two-sided ref books at the exact line, disp ≤ 0.06, fresh ≤ 30m, not unmoved-since-open, Net EV ≥ +2.5% yards / +5.0% counts — `beezy-vip/lib/ladders.ts:5` (LADDER_DISP_MAX 0.06) + RUL-20261116-card-taxonomy | ARGON-EST (ladder tab + taxonomy rulings); display gates, not betting gates — the underlying economics were measured by LAD-04/LAD-05/RES-10 (mostly NO) | Covered economically by the closed studies | — |
| 48 | LAD-04 watch cell | NHL SOG +180..+220 at 5pp gate: +65.0%, n=20; replicated in RES-10 (pooled +30.4% [+4.1, +55.3], n=190) | MEASURED (two independent panels) | Forward banking accrues the same surface | — |
| 49 | LAD-05 verdict numbers | focus band +150..+300 at 3pp gate: points −2.5%, rebounds −5.7%, threes −3.1%, assists control −12.1% (1.6M quote rows, 273 dates) | MEASURED — closed NO verdict | Done | — |

## DEC — Decisions-API jobs

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 50 | DEC-02 exemption bars | exempt trio iff P(pp_only) ≥ 0.80 and both change classes < 0.20 — RUL-20261113-dec-gate-design Q3 | ARGON-EST (gate-design ruling; fixture eval bars) | Fixture-measured at build (leakage 0/59 after fix) — concluded | — |
| 51 | DEC-03 Stage 2 bar | block iff P_confirm > 0.20 — RUL-20261113-dec-03-contradiction | ARGON-EST (ruling); design KILLED under its own kill rules Nov 14; bars are historical | Concluded (killed) | — |
| 52 | DEC-06 recall bar | recall ≥ 23/25 (0.90+); measured 22/25 twice — DEC-06 | ARGON-EST bar; the recall measurements are MEASURED on fixtures | Next evidence is the 500-item corpus (scheduled evidence, not a missing number) | — |
| 53 | DEC-08/09 grading bars + accrual | D1 beats base by ≥ 0.02 LL; blend beats book-only by ≥ 0.010 LL; top-choice staking ≥ +3% ROI; interim n=150, full n=300 — `ev/first_scorer_grader.py` header (pre-registered in the Nov 11 spike; Power-devig amendment RUL-20261116) | Bars: pre-registered design (not Argon-attributed in the spike record); accrual state Nov 16: NFL 10 settled / 6 LL-graded; NBA 14 priced / 0 settled — **settlement blocked on the stale PBP outcomes mirror (bank ends Nov 10)**; NFL interim n=150 unreachable until ~Sep 2027 on the memo's own projection | NBA: refresh the PBP outcomes mirror (BNK-09) — a build, then accrual is automatic; NFL: time only | — |

## NOV — Novig

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 54 | Maker delta formula (live study) | delta = max(0.030, delta_0 + 0.50·disp + delta_time + delta_news) — `ev/novig/maker.py:26` (note: RES-12 waterfall uses a 0.035 floor for the same formula family) | ARGON-EST (RUL-20261112-novig-market-making) | The study's own fills (banking to Nov 28) measure pickoff/markout under these deltas; alternative deltas are a post-study replay question | — (gated to Nov 28) |
| 55 | Maker StatCfg c values | NHL sog 0.31, saves 0.75, NBA rebounds 0.13, threes 0.19 (delta_0 0.025/0.035 per stat) — `ev/novig/maker.py:81-90` | The c values match MEASURED study values (sog trained .30/.31, saves +.75, rebounds WF +0.13, threes +0.19 single-study); delta_0 assignments ARGON-EST (ruling Q2). **Inconsistency flagged:** maker.py's SHARP_BOOKS = {pinnacle, fanduel, draftkings} contradicts Luc's standing doctrine (DK/FD are not sharp) and PRD-04's sharp set {pinnacle, novig, prophetx} — note only, gated module | c values already measured; the sharp-set conflict is a ruling/code reconciliation, not a computation | — |
| 56 | Maker study bars | window Nov 14–28 or n=150 fills; pickoff drift mean ≤ 1.50pp, upper CI ≤ 2.00pp; kill at mean > 2.00pp with ≥ 45 fills — `ev/novig/maker_study.py:33,50-61` | ARGON-EST (RUL-20261112 falsification bars; decision bars) | The study itself (running; closes Nov 28) | — |
| 57 | NOV-04 pickoff | +6.71pp vs ≤ +2.0pp bar, n=49 — killed Nov 11 | MEASURED (the kill measurement) | Done | — |

## IA — site and cards

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 58 | Card admission gate | priced rows only, n_books ≥ 3, market_ev > 0 OR beezy_score ≥ 35; sort Net EV desc — RUL-20261116-card-view, shipped in PR #335 | ARGON-EST (card-view ruling; display gate) | Display gate; no computation owed | — |
| 59 | Beezy Score v2 | weights edge 60 / consensus 20 / hit-prob 20; tier cuts STRONG 70 / LEAN 45 — `beezy-vip/lib/beezy-score.ts` | MEASURED — on 7,259 graded +EV alerts, tier ROIs +25.8% / +6.4% / +3.5% monotonic (Oct 15 handoff); the file itself flags: cut points chosen on the same sample (in-sample), unvalidated for model bets | Out-of-sample re-grade from the graded-alerts ledger as it accrues | — |
| 60 | Outlier taxonomy gates | payout premium ≥ +8.0% vs peer average AND ≥ +3.0% vs runner-up (or net edge +3% to +10%); disp ≤ 0.06 (≤ 0.045 at n=4); quote age ≤ 30m; leave-out n ≥ 4 — RUL-20261116-card-taxonomy | ARGON-EST (taxonomy ruling). Not found in the board code (grep of `ev/odds_board.py`, `ev/game_odds_board.py`, `ev/daily_projections.py`): IA-09 Step 1 was presentation-only, so these admission gates appear to live in the ruling only; graduation rides the Dec 13 RES-11 judgment | Dec 13 (scheduled) | — |
| 61 | Anytime directory rules | n_books ≥ 4, quote age ≤ 30m, price < +10000; implied % labeled vig-included, no fair/EV claims — RUL-20261116-card-taxonomy | ARGON-EST (taxonomy ruling; display rules) | Display rules; no computation owed | — |

## BNK / OPS / other programs

| # | Number | Value / where | Provenance | Computable from | Run cover |
|---|---|---|---|---|---|
| 62 | BNK-05 early-market logger bars | early kill only if mean CLV ≤ 0 with n_clv ≥ 20; binding at n=200; checkpoint Jan 15, 2027 — `nhl-early-market-logger-spec-2026-11-11.md` | ARGON-EST (workstream C spec; decision bars) | The logger's own bank (accruing) | — |
| 63 | OPS cost numbers | Oct actual $62.07; Nov 1–16 $66.09; corrected fleet run-rate ~$111–135/mo; lowest honest steady state ~$83–85/mo — OPS-13/14/15 memos | MEASURED — from real billing and 5,592 real executions. Exception: OPS-16/17 savings are mechanism ESTIMATES (labeled as such in their rows), verification = the Dec 7 usage read | Dec 7 read (scheduled) | — |
| 64 | OPS-12 mission hurdle | ≥ $500/month combined net profit sustained 2 consecutive months by Feb 14, 2027 — OPS-12 / MISSION.md | LUC (mission adoption Nov 16) | Not a computation target | — |
| 65 | NFL-02 holdout bar | 0.0015 LL bar, Nov 24 (kneel ablation) — NFL-02 | ARGON-EST (pre-registered judgment bar) | Nov 24 read (scheduled) | — |
| 66 | SOC-04 spike numbers | EPL walk-forward n=1,090: 1X2 LL SSM 0.9998 vs DC 0.9952; blend c −0.10 home / +0.15 over 2.5 (t < 1); fails the c ≥ 0.25 screen bar | MEASURED — closed spike, no promotion | Done | — |
| 67 | VND prices | ParlayAPI 100,000 credits at $20/mo (confirmed Nov 10); Odds API $30/mo benched | MEASURED (contract/list facts, verified) | Soak judgments Nov 25 (scheduled, not overdue) | — |
| 68 | MIN program grades | MIN-02 killed on measured grade (rel +1.78% vs 10% bar; log-loss −0.2210 nats); MIN-01 canonical re-grade MAE 4.9503 / calib 0.0429 | MEASURED — program closed; MIN-01 is a serving reference, no operative estimate outstanding | Nothing owed | — |

## Notes on the three in-flight runs

- **Run 1 (pair correlations)** covers the pair tables in `ev/sgp_book_pricer.py` and `ev/kalshi_rfq_pricer.py`, including the admitted-estimate cells (nba_reb_ast_10_10 rho_true 0.22, nba_dd_proxy 0.18) and the Batch-2 archetype rhos (nfl_td_yds_stack 0.32, mlb_qs_proxy 0.48, mlb_hit_tb_proxy 0.72). It does NOT cover BLEND_C_TRAINED (#15, already measured anyway) or any PRD-04 weight.
- **Run 2 (mask census)** covers how much of the banked prop population survives the mask. It does NOT test whether the mask's own thresholds (#1–#3) are right — that is a separate fired-slice measurement on the RES-10/RES-11 banks.
- **Run 3 (screen wiring + real run)** covers `scripts/discovery_screen_res12.py` end-to-end. Two fail-open defaults in that file should be hardened in the wiring pass: the t-stat fallback (`t_stat = 2.5 if c_stat >= 0.25 else 1.0` at lines 186–188, firing when the clustered SE cannot be computed or dates ≤ 2 — eligibility requires ≥ 40 dates, but a passing t should never be assigned by rule) and the consensus-only ROI default (`pd.Series([0.02])` at line 238 when the input column is missing).
