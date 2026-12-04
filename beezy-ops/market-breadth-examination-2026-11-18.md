# RES-15: Full Market-Breadth Examination — all 47 capability-matrix markets

Run Nov 18, 2026, at Luc's direction ("full examination"). Measurement and disposition only: no production code, weights, thresholds, or cadence were changed. Screen outputs and code: `~/workspace/beezy/breadth-exam-outputs/`.

## The short version

We checked every one of the 47 markets in the capability matrix against what is actually banked, what has actually been screened, and what is actually live. The narrowing Luc noticed is real but mostly earned: most of the universe has been measured and found empty, or was never banked at all. After this examination the universe reads:

- **12 markets are ACTIVE** — in a live or dated judgment pipeline (the NBA Tier-1 trio plus first basket, four NFL markets with dated reads, NHL saves / blocked shots / shots on goal, MLB pitcher outs).
- **4 markets are CANDIDATE** — they survived a real screen and are waiting on forward confirmation: NBA assists (as an under, at one book) and NHL goals, assists, and points.
- **7 markets are SCREENED-CLEAN** — a real screen ran and there is nothing there, including the double-double and triple-double proxy constructs, which we re-priced with the corrected correlations in this examination (details below).
- **11 markets are NEEDS-BANKING** — the data to judge them was never banked or never built. Each one now has a dated proposal instead of sitting as an undated gap.
- **13 markets are KILLED** — with the reason on the record for each.

Three findings matter most:

1. **The strongest candidate in the whole universe is a direction the live program does not play.** The best surviving screen result anywhere is NBA player-prop *unders* at BetMGM (12 screen pops, 9 of the 12 Bonferroni survivors across the whole 567-cell screen). The live officials only play overs. Three of the four NBA under stats are already inside active markets, but assists' only live claim is this under family. On fresh data (Nov 15–17) BetMGM's pricing posture is unchanged (median two-sided hold 1.070, same as the screen panel), but BetMGM rows appeared on only 1 of the 3 forward days in the daily banking, so confirmation is accruing slowly.
2. **The corrected double-double / triple-double correlations move prices about 9%, and change nothing.** Re-priced with the measured linkage, double-double fair rises from 9.6% to 10.4% and triple-double fair from 0.51% to 0.56% — but every version of the construct overpredicts how often these actually happen, because the underlying distributions themselves run hot on 10+ rebounds and 10+ assists. The defect is in the marginals, not the linkage. Details in the fresh-work section.
3. **The never-banked families are now verified, not assumed.** Soccer props: confirmed banked nowhere (every soccer folder in the bucket is game lines only). NBA period props: confirmed banked nowhere on the sportsbook side (every banked NBA row is full-game; the feed's market list has no period markets) — yet period legs are roughly 44,000 leg occurrences in Kalshi combo flow. Futures: confirmed no banked futures prices anywhere. Each now has a dated, costed banking proposal (section 4) instead of a standing gap.

## What Luc is being asked to decide

1. **The Dec 1, 2026 banking batch** (all five items ride existing jobs; no new schedulers; the only cost is pull credits, measured in the first week): add rebounds+assists to the Action Network daily banking; add 1Q/1H team game markets to the NBA odds pull; add power-play points to the NHL odds pull; run a 14-day soccer player-props trial on the existing soccer pulls; add championship outrights (futures prices) to the daily pulls. Plus the BNK-09 play-by-play mirror refresh that unblocks NBA first-basket grading.
2. **The Feb 1, 2027 MLB batch**: build walk-forward prediction banks for pitcher strikeouts, home runs, total bases, hits, and stolen bases (prices are already banked back to 2024; the prediction banks are what is missing), so those five markets can be screened before Opening Day 2027.
3. **Whether the BetMGM NBA under family becomes the top confirmation priority** for the Nov 24 / Dec reads. It is the only candidate family with Bonferroni-grade evidence, and it is an under in a program that currently only plays overs.
4. **The 13 kills** stand unless Luc objects to any single one; each reason is in the table and the kill list.

No decision is needed on the double-double / triple-double constructs: the repricing test closes them as an edge source either way. Adopting the measured correlations in the pricer tables is still more accurate than the invented-era values and can ride the next time those tables are touched for another reason, but expect no profit change from it.

## Fresh work run in this examination

### A. Double-double / triple-double repricing with measured correlations

Population: 12,818 NBA player-games carrying all three frozen Form A distributions (points, rebounds, assists) with realized outcomes, Jan 2025 – Nov 2026 (`res10-work/dists.parquet`). Marginals priced with the production pop screen's own tail function; joints from a Gaussian copula under three correlation sets. The copula code was validated against scipy's multivariate normal CDF (max error 2.2e-05) and the independence case reproduces the product formula exactly. Market comparison on the 2,580 player-games that also carry Action Network 10+ milestone prices for all three stats. Full outputs: `breadth-exam-outputs/ddtd/` (`ddtd_reprice.py`, `ddtd_summary.json`, `ddtd_rows.parquet`, `ddtd_calibration.csv`).

Same player-games, mean fair probability vs what actually happened:

| Construct | Realized | Shipped table | Measured correlations | Independence |
|---|---|---|---|---|
| Double-double | 8.87% | 9.62% | 10.42% | 9.03% |
| Triple-double | 0.449% | 0.513% | 0.563% | 0.348% |

- The corrected linkage raises fair prices by +8.4% relative (DD) and +9.6% relative (TD) over the shipped constructs. Direction as expected from Run 1; size is a tenth, not a multiple.
- Every variant overpredicts the realized rate. The cause is upstream: the distributions' own 10+ marginals run hot on this panel (rebounds: fair 9.87% vs realized 8.80%; assists: fair 2.88% vs realized 2.28%; points is clean at 57.7% vs 58.3%). Stacking a bigger correlation on top of hot marginals moves the joint further from reality, not closer.
- Against prices: on the 2,580 player-games with milestone prices, realized DD was 11.6%; the books' three 10+ milestone prices multiplied together imply 16.2% (the one-sided milestone hold LAD-05 already measured), our measured-correlation fair is 14.4%, shipped 13.6%. No version of the construct prices these events below what happened, and there is no banked double-double price series anywhere to fade (Kalshi's KXNBA2D / KXNBA3D legs — 1,285 and 99 leg occurrences — trade only inside combos).
- Verdict: both constructs are SCREENED-CLEAN as edge sources. The residual defect worth remembering is the hot 10+ rebound/assist marginals, which also bears on milestone pricing generally (consistent with LAD-05's across-the-board NO and RES-10's zero NBA milestone pops).

### B. RES-10 survivor families on fresh data (Nov 15–17, 2026)

The frozen distribution frames behind RES-10 end Nov 14, 2026, so a fully priced forward re-run of the pop screen is not computable today; extending those frames is the same work the Nov 24 read needs. What fresh data can already settle was checked on the Action Network daily-banking partitions for Nov 15–17 (`breadth-exam-outputs/forward/`, `forward_checks.py`, `forward_summary.csv`, `forward_integrity.json`):

- Accrual is real: every survivor family banked forward rows on all three days (NBA main lines 626–1,402 rows/day/stat; NHL anytime-goal 3,267 rows over the slice; NHL saves 272 rows over 37 goalie-games).
- BetMGM, the book the headline family depends on, appeared only on Nov 15 (291 NBA rows across the four stats, 144 two-sided pairs; zero rows Nov 16–17; near-zero NHL rows). Confirmation of the BetMGM family is therefore accruing at roughly one day in three at the current banking quality. This is a banking-quality observation, not a cadence change.
- BetMGM's pricing posture is unchanged on the fresh slice: median two-sided implied sum 1.070–1.071 across the four NBA stats (screen panel: 1.070; Caesars 1.071, DraftKings/FanDuel 1.060–1.068, bet365 1.058), and its lines still differ from consensus far more often than the big two (its line equals consensus only 24–58% of the time vs 80–94% for DraftKings/FanDuel), with median line difference 0.0. The candidate's premise — a normal hold with its own line placement — holds on fresh quotes.
- Disposition consequence: the survivor families keep CANDIDATE / ACTIVE status on the RES-10 numbers; the priced confirmation read is dated with the Nov 24 cohort once the distribution frames are extended (proposal in section 4).

### C. Banking verifications (bucket-checked, not repeated from memos)

- **Soccer props**: `Soccer/` holds only `football_data/` (match results + game-line odds) and `understat/` (season pages). Every Action Network soccer league folder (EPL, LaLiga, Serie A, Bundesliga, MLS) contains `gamelines/` and `checkpoints/` only. OddsAccum soccer folders carry game-lines CSVs only, no props files. Soccer player props are banked nowhere. Understat does bank player shots and goals (outcome side exists); shots-on-target outcomes are not a standard understat field and must be confirmed in the trial.
- **NBA period props**: no period market folder in any Action Network league; the OddsAccum NBA puller's own market list (from its banked metadata) is player_points / rebounds / assists / threes / points_rebounds_assists plus alternates — no period markets; EVSweep game boards are full-game only; and across all 26,788 forward NBA/NHL partition rows downloaded for this examination, the `period` field is `event` on every row. Sportsbook period data banked: zero. Kalshi combo flow, by contrast, carries ~43,700 NBA period leg occurrences (KXNBA1Q / 1QSPREAD / 1QTOTAL / 1H / 1HSPREAD / 1HTOTAL).
- **Futures**: the bucket's `Kalshi/` prefix holds only `rfq_tape/`; no futures or outrights prefix exists in any odds bank. No banked futures prices, and no simulation source for the sleeve's P_sim. The RES-12 Module 8 entry thresholds (|Δ| ≥ 0.080, EV ≥ +12%) were Argon's admitted-illustrative numbers.
- **NHL blocked shots / power-play points**: the AN harvester's verified NHL market list (probed Nov 14, 2026) contains neither. Blocked shots do arrive via the odds pull (EVSweep census saw 397 rows) and both blocked shots and power-play points are banked as outcomes in the skater box-score master. PP points' only gap is prices.
- **NBA rebounds+assists (RA)**: the one NBA combo stat with no AN folder at all (assists, points, rebounds, threes, PA, PR, PRA all bank). It exists only as EVSweep best-price rows.
- **MLB earned runs**: prices banked, but RES-09 established there is no outcome mapping (earned/unearned attribution is not derivable from the banked Statcast master). An external free export we tested Nov 17 carries pitcher game logs, but it is not banked or integrated.

## The 47 dispositions

Counts: **ACTIVE 12 · CANDIDATE 4 · SCREENED-CLEAN 7 · NEEDS-BANKING 11 · KILLED 13.**

### NBA (11)

| Market | Disposition | Evidence |
|---|---|---|
| Rebounds | ACTIVE | PRD-04 Tier 1 (day-8 read Nov 24, 2026; day-30 Dec 16); RES-11 Stage 2 live, judgment Dec 13, 2026. RES-10 also popped BetMGM unders here (Bonferroni at 3pp and 5pp). |
| Threes | ACTIVE | Same pipeline as rebounds (Tier 1; RES-11 Stage 2, Dec 13). RES-10 BetMGM under pops at 3pp (Bonferroni), 5pp, 8pp. Run 1: points×threes correlation confirmed (0.622 vs 0.70 table). |
| Points | ACTIVE | Tier 1; RES-11 Stage 2 (its Stage 1 ROI was negative, −3.5% — the Dec 13 read decides). RES-10 BetMGM unders popped at all three gates, all Bonferroni survivors. |
| Assists | CANDIDATE | Overs are dead (PRD-04 weight 0.00 / Tier 3; LAD-04 and LAD-05 NO; Run 3: all 611 out-of-sample rows SGP-proxy-only). The under is the screen's #1 family: BetMGM assists unders +28.9% [+20.8, +38.0] at 3pp, n=481, Bonferroni survivor at 3/5/8pp, positive both seasons. Confirmation accruing on BNK-11 banking (see fresh work B). |
| PRA | SCREENED-CLEAN | RES-10 rebuilt the PRA distribution frame (27,377 player-games) and priced it across the full grid: zero pops at any book, side, or gate. RES-09 scan: insufficient (OOS n=208). Run 3: 100% SGP-proxy routing. |
| PR | SCREENED-CLEAN | RES-09 scan ran it: 491 settled, OOS n=206, fitted blend weight −1.62 (negative). No distribution frame in RES-10; nothing since contradicts the null. |
| PA | SCREENED-CLEAN | RES-09 scan: 397 settled, OOS n=163, c +0.70 but t=1.1 and ECE 0.116 — fails the registered standard. Run 3 confirms proxy-only routing. |
| RA | NEEDS-BANKING | Never banked by AN (the only NBA combo stat with no folder) and therefore never screened; its two screened siblings (PR, PA) found nothing, so this is a cheap completeness item, not a hope. Proposal P1 (Dec 1, 2026). |
| Double-Double | SCREENED-CLEAN | Repricing test in this examination (n=12,818 player-games; market subset n=2,580): measured correlations raise fair +8.4% relative but every variant overpredicts the realized 8.87% DD rate; no banked DD price series exists to trade against. See fresh work A. |
| Triple-Double | SCREENED-CLEAN | Same test: measured fair 0.563% vs realized 0.449%; the shipped 0.22 construct (0.513%) was already the closest. "Fade the TD lottery" has no banked price series to fade (Kalshi TD legs trade only inside combos, 99 leg occurrences). See fresh work A. |
| First Basket | ACTIVE | DEC-08 banking live since Nov 13, 2026; DEC-09 grader built, first grade run Nov 16, 2026; judged at n=300. NBA settlement is currently blocked on the BNK-09 play-by-play mirror refresh (banked data ends Nov 10, 2026) — proposal P6. |

### NFL (10)

| Market | Disposition | Evidence |
|---|---|---|
| Receiving Yards | ACTIVE | NFL-02 holdout with kneel ablation, judged Nov 24, 2026 (0.0015 log-loss bar). Run 1 confirmed the receiving-yards × receptions correlation (0.805 measured vs 0.78 table). Historical AN panel is void (RES-09 finding); forward capture only. |
| Rushing Yards | ACTIVE | Same Nov 24, 2026 holdout (kneel ablation is a rushing/receiving-yardage question). |
| Carries (rushing attempts) | ACTIVE | RES-01's Nov 24, 2026 screen covers rushing attempts including the NFL-08 structural arm (promote at c ≥ 0.25 and median-book ROI5 ≥ +3%); also inside the NFL-02 holdout. |
| Passing Yards | KILLED | The shipped capability mask routes every NFL passing over to consensus-only by design (554 census rows, NFL_PASS_OVER_MODEL_CLAMP) — no model edge is claimed for this family anywhere in the stack. RES-09 panel void (0 settled); Run 3 produced zero NFL input rows; no dated read covers passing. The Nov 24 holdout is the yardage program only. |
| Pass Completions | KILLED | Same basis as passing yards (mask clamp; RES-09 settled 2 rows on a void panel; nothing measured, nothing scheduled). |
| Pass Attempts | KILLED | Same basis (RES-09 settled 0; mask clamp). |
| Interceptions | KILLED | Same basis (RES-09 settled 6 on a void panel; mask clamp family; no program, no dated read). |
| Anytime TD | KILLED | Its only assigned mode was the closing-board consensus-outlier form, which RES-08 killed. Run 2 census: all 1,826 forward rows route CONSENSUS_OUTLIER_ONLY. One-sided market, excluded by construction from RES-09; never priced by any distribution screen. (Kalshi KXNFLTD legs remain taker-side combo flow, not a sportsbook market program.) |
| First TD | ACTIVE | DEC-09 accrual pipeline: 10 settled / 6 log-loss-graded by Nov 16, 2026. The interim n=150 read is unreachable until ~Sep 2027 at current accrual — that is the honest date on this row. |
| Kicking Points | NEEDS-BANKING | Prices bank in AN (kicking_points folder) but the historical panel is the void football replication (RES-09 settled 0). Forward capture-dated banking is truthful from Nov 15, 2026, and nflverse carries the outcomes — what is missing is accrual plus a first screen. Proposal P7 (first screen Feb 1, 2027). |

### NHL (7)

| Market | Disposition | Evidence |
|---|---|---|
| Goalie Saves | ACTIVE | The one proven edge (trained blend c +0.75, t 7.3). Promotion decision Dec 21, 2026 at n=400; also in RES-11 Stage 2 (Dec 13). RES-10 saves unders popped at 11 cells across five books but are season-unstable (+11.1% 2024-25, −2.0% 2025-26) — the candidate-grade under slice rides inside this active market's reads, not as a separate claim. |
| Blocked Shots | ACTIVE | RES-01's screen is scheduled Nov 24, 2026 on its own panels (promote at c ≥ 0.25, ROI5 ≥ +3%). Prices arrive via the odds pull (397 census rows); outcomes banked in the skater master. Never screened before — Nov 24 is its first real read. |
| Shots on Goal | ACTIVE | RES-11 Stage 2 judgment Dec 13, 2026; NHL-01 cohort read Nov 24, 2026; PRD-04 Tier 2. RES-10's SOG milestone-Yes family replicated the LAD-04 carry-in on the independent AN panel (pooled +30.4% [+4.1, +55.3], n=190) — that tail cell rides this market's pipeline. Run 1: sog×goals measured 0.459 vs 0.35 table. |
| Goals (anytime scorer) | CANDIDATE | RES-10 rung screen at Open: +13.8% [+5.1, +23.7] at 3pp (n=4,284) and +22.2% at 5pp, positive in all three seasons. Forward accrual verified (3,267 rows Nov 15–17). Separately, RES-14's board fit nominated the NHL goals board weight (0.03 → 0.20) — adopting it is Luc's call after the Dec reads, not part of this disposition. |
| Assists | CANDIDATE | RES-10 BetMGM unders: +17.3% at 3pp (Bonferroni survivor) and +18.0% at 5pp. Overs found nothing anywhere (RES-09 c −1.20). |
| Points | CANDIDATE | RES-10 BetMGM unders popped at 3pp (+16.3%) and 5pp (+19.2%), not Bonferroni-grade; the one over pop (Open, 8pp) is a wide-interval variance artifact and is excluded. Weakest of the three NHL candidates. |
| Power-Play Points | NEEDS-BANKING | Outcomes are banked (skater master carries power_play_points) but prices exist in no pull: absent from the AN verified market list and from the odds pull's NHL markets. Proposal P3 (Dec 1, 2026). |

### MLB (10)

| Market | Disposition | Evidence |
|---|---|---|
| Pitcher Strikeouts | NEEDS-BANKING | Prices banked 2024+ (AN strikeouts + milestones). What is missing is a walk-forward prediction bank: RES-10 excluded strikeouts because K Pro v1 was retrained Oct 26, 2026 over rows spanning the whole panel, so pricing the panel would grade the model on its own training data. Proposal P8 (Feb 1, 2027). |
| Pitcher Outs | ACTIVE | RES-01's Nov 24, 2026 screen covers MLB pitcher outs on its own standard. Prior from RES-10: the single pop (consensus under, +5.9%) is explained by the outs proxy's own −3.6pp calibration bias — RES-01's read is the deciding one. |
| Earned Runs | KILLED | Ungradeable from our banks: RES-09 established earned/unearned attribution is not derivable from the banked Statcast master, and no other banked outcome source carries it. Prices without outcomes are inventory, not a market. (A free external export carries pitcher game logs but is not banked or integrated; reviving this row would start there.) |
| Home Runs | NEEDS-BANKING | Prices banked (AN home_runs + milestones); HR_Pro_System features banked; no walk-forward distribution bank, never screened (RES-09: 0 post-gate rows). Proposal P8 (Feb 1, 2027). |
| Total Bases | NEEDS-BANKING | Same shape: prices + BATTER_TB_System features banked; RES-09 settled 184 with zero out-of-sample rows; never actually screened. Proposal P8. |
| Hits | NEEDS-BANKING | Same shape: BATTER_HITS_System features banked; RES-09 settled 229, OOS 0. Proposal P8. |
| Stolen Bases | NEEDS-BANKING | Same shape: SB_Pro_System + an SB box-score outcome master banked; RES-09: 0 post-gate rows. Proposal P8. |
| NRFI | KILLED | A game-line market; game lines are a measured two-instrument null in all sports. As a Kalshi leg (KXMLBRFI, 283 occurrences) it is taker combo flow, not a standalone market program. |
| F5 (first five innings) | KILLED | Same game-line null. No F5-specific model or screen has ever produced a positive read. |
| Full Game (lines) | KILLED | Same game-line null, measured twice (two instruments). The Kalshi taker grades game-line legs inside combos; the sportsbook game-line direction is closed. |

### Soccer (9)

| Market | Disposition | Evidence |
|---|---|---|
| Totals (EPL/UCL) | SCREENED-CLEAN | SOC-04 spike (paired EPL walk-forward, n=1,090): the state-space model beat Dixon-Coles on totals (Δ −0.0084 log-loss) but the blend weight against the Pinnacle close was ~0 — no bettable edge, no promotion. UCL was never separately modeled; it shares this row's verdict on the EPL null, stated plainly. |
| BTTS | KILLED | Never screened; its only assigned mode was the consensus-outlier form RES-08 killed, and no soccer model program survived SOC-04 to give it another one. Prices bank (game lines) but a price bank with no model and a dead mode is not a market. |
| 1X2 | SCREENED-CLEAN | SOC-04: 1X2 log-loss tie (SSM 0.9998 vs DC 0.9952, CI spans 0), blend c vs Pinnacle close −0.10/+0.1 by side. Screened, nothing there. |
| Double Chance | KILLED | A derivative of 1X2; inherits the measured 1X2 null. Never separately screened, only assigned mode killed by RES-08. |
| Asian Handicap | KILLED | Never screened; only assigned mode killed by RES-08; derivative of the same match-result distribution that produced the 1X2/totals nulls. |
| Team Totals | KILLED | Never screened (SOC-04's totals read was match totals, not team totals); only assigned mode killed by RES-08; no model program. |
| Shots on Target | NEEDS-BANKING | Prices banked nowhere (verified, fresh work C). Outcomes are the weak leg: understat banks shots, but shots-on-target is not a standard understat field — the trial must confirm an outcome source or this row alone dies. Proposal P4 (trial starts Dec 1, 2026). |
| Shots | NEEDS-BANKING | Prices banked nowhere; outcomes banked (understat player shots). Proposal P4 (Dec 1, 2026 trial). |
| Anytime Goal | NEEDS-BANKING | Prices banked nowhere on the sportsbook side; outcomes certain (understat + football_data goals). Kalshi already prices goal legs (KXEPLGOAL 733 occurrences, KXUCLGOAL 1,235) — the missing asset is the sportsbook price panel to build and grade against. Proposal P4. |

## Dated banking proposals

All proposals ride existing jobs and pulls. None creates a scheduler. Credit costs are measured in the first week of each trial against the puller's remaining balance (~61.5k credits as of Nov 18, 2026).

| # | Proposal | Start | First read |
|---|---|---|---|
| P1 | Add rebounds+assists (RA) to the Action Network daily banking market list (discovery-driven harvester; if the probe finds no RA market, the row closes automatically). | Dec 1, 2026 | Next RES-09 quarterly re-run |
| P2 | Add period team game markets (1Q and 1H moneyline / spread / total) to the existing OddsAccum basketball_nba game-lines pull. This is the sportsbook panel the ~43,700 Kalshi period combo legs have never had. Player period props are not offered by the feed and stay unbanked. | Dec 1, 2026 (30-day accrual) | Jan 2027, with the quarterly screen |
| P3 | Add power-play points to the OddsAccum NHL props pull (same pull that already delivers blocked shots). Outcomes already banked in the skater master. If the feed's NHL list lacks the market, the row dies at the Feb 1, 2027 review. | Dec 1, 2026 | Feb 1, 2027 (after ~60 days of accrual) |
| P4 | Soccer player props: configure the existing soccer_epl / soccer_uefa_champs_league pulls to also request player-props markets (anytime goal, shots, shots on target) for a 14-day trial; measure credit burn; confirm the shots-on-target outcome source (understat) during the trial or kill that one row. | Dec 1, 2026 trial | Trial verdict at the Dec 16, 2026 read; standing banking only if the trial shows coverage at acceptable credit cost |
| P5 | Futures prices: add championship/conference outrights to the daily odds pulls (one snapshot per day is enough; outrights move slowly). Prices cannot be backfilled later, which is the whole case for banking them before a model exists. The sleeve's simulation source (P_sim) remains unbuilt and is the second half of any future futures proposal. | Dec 1, 2026 | Feb 1, 2027 inventory read |
| P6 | BNK-09 play-by-play mirror refresh (build): extend the NBA PBP outcomes mirror past Nov 10, 2026 so DEC-09 first-basket grading can settle current games. | Build proposed for the Dec 1, 2026 batch | On completion; DEC-09 accrual then grades continuously |
| P7 | NFL kicking points: no new banking needed (BNK-11 forward capture is already truthful); the dated item is the first screen, on the forward panel with nflverse outcomes. | Banking already live | First screen Feb 1, 2027 (~11 weeks of accrual, ~150 games) |
| P8 | MLB walk-forward prediction banks for strikeouts, home runs, total bases, hits, stolen bases, built from the banked per-stat feature systems over the banked 2024+ price panels, inside the standing Feb 1, 2027 MLB re-admission. | Feb 1, 2027 | Screens complete before Opening Day 2027 |

Addendum (not matrix rows): NBA period props and the futures sleeve are dispositioned by proposals P2 and P5 above. The RES-10 survivor confirmation read (priced, on extended distribution frames) is dated with the Nov 24, 2026 cohort work.

## Kill list (13)

- **NFL Passing Yards, Pass Completions, Pass Attempts, Interceptions** — the stack claims no model edge for NFL passing overs (the capability mask clamps them to consensus-only by design); every panel that could see them was void or empty; no dated read covers them.
- **NFL Anytime TD** — its only mode was the consensus-outlier form killed by RES-08; never priced by any distribution screen.
- **MLB Earned Runs** — no outcome source in our banks; ungradeable.
- **MLB NRFI, F5, Full Game** — game lines are a measured two-instrument null in all sports.
- **Soccer BTTS, Double Chance, Asian Handicap, Team Totals** — never screened, only assigned mode killed by RES-08, no surviving soccer model program after SOC-04; Double Chance and Asian Handicap additionally inherit the measured 1X2 null.

## Methods and reproducibility

- Dispositions rest on: the capability matrix (`data/market_capability_matrix.csv`, RES-12 Module 0); the Nov 18 provenance sweep (item 13); RES-09's first scan (84 cells, 10,624 settled rows); RES-10's pop screen (567 cells, 43 pops, 12 Bonferroni survivors; grid re-read directly from `res10-work/out/grid.csv` for this memo); RES-12 Run 1 measured correlations, Run 2 census (55,446 rows), Run 3 screen; the RFQ full-bank gating analysis; RES-13 / RES-14 (Nov 18); and fresh bucket listings of every relevant prefix taken during this examination.
- Fresh computations are in `~/workspace/beezy/breadth-exam-outputs/` (`ddtd/`, `forward/`) with the exact code used. The DD/TD copula was validated against scipy (max error 2.2e-05) and its headline means were recomputed from the saved rows on complete cases (12,680 of 12,681; one degenerate row) with identical results.
- Process note, for the record: two agy runs were dispatched for the fresh computations and both were killed by a runtime restart before writing any output (the forward lane's partition downloads survived and were reused). The coordinator wrote and ran the two scripts directly and verified the outputs as described above.
- Registry: this examination is RES-15 in `WORKSTREAMS.md`; dated disposition notes were added to the RES-09, RES-10, RES-12, SOC-04, DEC-09, and BNK-11 rows.
