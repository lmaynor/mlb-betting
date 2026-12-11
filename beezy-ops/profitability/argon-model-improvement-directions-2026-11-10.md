# Argon direction consult: MODEL IMPROVEMENT (Nov 10, 2026, Argon High, Beezy fyi notebook)

Source packet: ~/workspace/beezy/profitability/pack-4-model-improvement.md
Session: New chat in "Beezy.FYI" notebook, mode confirmed "Argon High", signed in as Luc Maynor. No usage limit hit. Chat: gemini.google.com/app/3e31bdda2e0b7cbe
Context: Luc directive Nov 10, Argon needs to make better models if not profitable. NFL hierarchical vs-market audit included: all stats lose to market.

## Headline ruling
Shift every model from standalone outcome estimation to market-anchored residual modeling, fed by compound workload hierarchies and slow-priced availability data. Adopt candidates 1 calibration, 2 market-offset residual training, 3 free deployment/injury feeds, 4 opportunity x rate pooling, 6 decay refits with drift breakers. Reject 5 CLV training targets. Abandon NFL game lines as a betting product, run Kalman fix only as props environment input (7). NBA decay is half structural efficiency, half missing pre-tip injury/tracking (8).

## Ranked directions

D1 NHL saves and blocked shots shift-split workload hierarchy and rolling residual calibration, HIGHEST EV and first build
- Target: NHL saves trained scorer + blocked shots discovery.
- Change: factor into projected 5v5/PK/PP TOI from shift charts x opponent situation shot pace x EB-shrunken save/block rate per 60. Dual-confirmed starter gate (RotoWire + ESPN) plus rest-days interaction. 28-day rolling log-odds centering vs de-vigged median, walk-forward Platt scaling, stat-specific shrinkage c. Weekly calibration refit, daily intercept, pause if 14-day over-rate drifts >4.5%.
- Cost: $0, 9,400-request shift backfill, RotoWire, ESPN, BettingPros. Heavy refit flagged for Luc's Mac (~25 min).
- Test: Nov 24, 2026 offline holdout and Dec 21, 2026 n=400 live saves: LL gain >=+0.0020, Under share 35-65%, median ROI5 >=+2.5%.
- Kill: freeze saves upgrades if holdout fails to beat current 0.0041 baseline. Kill blocked shots if c <0.25 (t<3.0) or ROI5 <+2.0%.

D2 Universal market-prior residual training and concave shrinkage
- Target: cross-sport props pipeline ev/daily_projections.py, mlb_core/risk/calibration.py.
- Change: de-vigged consensus log-odds as fixed offset in LightGBM/penalized logit, trees split only on closing-line error. Features: model-vs-line Z, season avg minus modal line, variance ratio, sharp-vs-median skew. Per-stat isotonic calibration ECE <=0.015, concave damping above 8%. Monthly re-estimate with 180-day half-life decay, pause if PSI >0.25.
- Cost: $0 on banked archives (362k NBA, 195k NHL, 58k NFL), Mac ~20 min.
- Test: Nov 20, 2026 held-out 2024-2025: ECE <=0.015 all stats, LL gain >=+0.0015 over linear blending, positive ROI5 in 6-10% bin.
- Kill: revert stat to linear logit + centering if residual trees fail LL improvement z>=1.96.

D3 NFL data purge, offline 2D Kalman repair, opportunity-compound rebuild
- All four hierarchical stats failed Nov 13 benchmark (LL gain -0.0066 to -0.0447, rec_yds c +0.001, ROI5 -7.7%), remove from live serving now.
- Change: filter quotes to >=15 min pre-kickoff (2025 partitions polluted post-kickoff), 2D Kalman with pace wired, rebuild rush/rec as script x snap/opportunity share x yards per opportunity, activate ff_opportunity, ESPN inactives redistribution, Open-Meteo.
- Cost: $0, Mac 4-min Kalman + 15-min hierarchical refits, weekly after MNF.
- Test: Nov 24, 2026 clean holdout n>=1,500/stat: LL gain >=+0.0010, c >=0.20 (t>=2.5), median ROI5 >+1.5%.
- Kill: keep all NFL props off live; fail Nov 24 = mothball NFL props for rest of 2026-27 season.

D4 NBA rebounds and threes injury-redistribution and attempt-volume residual upgrade
- Only inside soft-book outlier confirmation filter, standalone NBA betting stays dead.
- Change: threes as NegBin 3PA volume x shrunken 3P% (75% 2yr, 25% L20). Rebounds via 3-regime rotation minutes conditioned on blowout hazard and T-60 injury PDFs x hoopR rebound zone share. Residual training, 180-day decay, 21-day centering.
- Cost: $0, injury PDFs + hoopR, Mac training.
- Test: Nov 24, 2026 holdout c >=0.20 (t>=3.5) and positive median ROI5; live Dec 21, 2026 n=75 CLV >=+1.5% (t>=2.0), ROI >+1%.
- Kill: fail holdout vs no-model control or CLV <+0.5% at n=75 = blend weight 0 permanently.

D5 NHL skaters PP deployment upgrade for low-vig exchange filtering
- Target: goals/assists display + Novig/ProphetX/Kalshi shadow cohort only.
- Change: split TOI 5v5/PP1/PP2 from shift charts, opponent PK efficiency, PP1 share x opposing goalie save rate. Platt recalibration on 0.5/1.5 lines, 28-day centering.
- Cost: $0 reusing D1 backfill, Mac 15-min XGBoost.
- Test: Nov 25, 2026 holdout LL gain >=+0.0020 and exchange-filtered ROI >=+2% over control; live shadow Dec 28, 2026 n=150.
- Kill: lift <+0.0008 over current trained model = freeze skaters display-only permanently.

D6 MLB pitcher outs and NRFI workload hierarchy audit
- Change: outs = pitch-count leash (trailing count x rest x bullpen workload) / pitches-per-out (Statcast CSW% x chase/contact x umpire). Replace clamped 0.01 NegBin dispersion with EB per tier, calibrate vs closes.
- Cost: $0 Statcast/umpire/weather/SGO/BettingPros, Mac replay.
- Test: Feb 1, 2027 2024-2026 n>=500/system: LL gain >=+0.0015, c >=0.20 (t>=2.5), control-subtracted median ROI >+2%.
- Kill: fail Feb 1 gate = permanently deleted from 2027 Official Card allowlist.

## Highest-EV first build
Direction 1, saves plus blocked shots shift-split hierarchy with 28-day centering. Saves is the only surface beating the close historically (0.6879 vs 0.6920, n=7,350, c +0.75) and live, and its 91% Under failure is a centering fix plus the free shift backfill that also feeds blocked shots.

## Explicitly not worth building
Game-line models for betting in NFL/NBA/NHL/soccer, CLV/line-movement training targets, NBA points/assists/PRA/steals/blocks resurrection, unvalidated NFL expansion props (pass_yds, receptions, anytime TD, interceptions), legacy empirical_ewm_v2 patching, heavy training in GCP Cloud Run (Mac only, push compact artifacts to GCS).

## Data flags
All D1-D6 are 100% free on existing inventory plus $5 ParlayAPI. Avoid optical tracking (Second Spectrum / NGS XY / NHL Edge, $10k+/yr, not free), barred scrapers (FBref, Stathead, MoneyPuck, Natural Stat Trick, Evolving Hockey), and paid intraday tick archives, rely on live F2 banker forward.
