# Argon direction consult: DATA SOURCES AND METHODS (Nov 10, 2026, Argon High, Beezy fyi notebook)

Source packet: ~/workspace/beezy/profitability/pack-3-data-methods.md
Session: New chat in "Beezy.FYI" notebook, mode confirmed "Argon High", signed in as Luc Maynor. No usage limit hit. Chat: gemini.google.com/app/53922527f2ba2974

## Headline ruling
Binding constraint is (1) markets chosen first: game lines and primary scoring props are vig-absorbed. Inside soft prop markets, (2) data and (3) methods co-bind equally. Models carry real information (c > 0.08) on NHL saves, NHL skaters, NBA rebounds/threes, NFL rush_yds, but static uncalibrated methods plus missing closing-line and availability data turn signal into negative or regime-unstable ROI.

## Source rulings
- ParlayAPI: Keep and reallocate. $5 base verified, 100k plan price unverified, audit invoice first. Primary spine, shift surplus to closing snapshots.
- The Odds API: Keep at $0 free, do NOT pay $30. Use 500 free credits for Pinnacle close checks.
- SportsGameOdds: Keep at $0 Amateur, sole MLB inning derivatives source.
- RotoWire NHL: Keep and harden, get written consent, add ESPN backup.
- BestBook: Conditional keep, Pinnacle and price history, owner ToS risk noted.
- BettingPros / Kalshi / Novig: Keep at $0.
- League/open feeds: Keep NHL, hoopR, nflverse, MLB, Open-Meteo. Drop dormant nbadb.
- ParlayAPI reallocation: NBA/NHL accumulators capped 34,400 each, pacing ~20,000. Early saves polls burn credits pre-confirmation, 1,200 credits to EPL/UCL game lines. Reallocate surplus to T-15 closing snapshots.

Free additions ranked: F2 prop closing-line banking, F1 NHL shift/TOI backfill, F7 ESPN availability + NBA injury PDFs, F6 Kalshi candlesticks, F8 ff_opportunity, F3/F4/F5 PropLine/OddsPapi/Odds API spot checks, F9 hoopR PBP nightly, F10-F12 soccer parked offline only, do not scrape FBref.

## Directions (execution order)
D1 Prop closing-line banker and ParlayAPI reallocation: audit invoice and record verified 100k cost in nba/config.py and docs/DATA_LICENSES.md. Gate NHL saves pulls until confirmed goalie or 12pm ET, reallocate 10,000 credits to T-15 closing snapshot job. Bank ParlayAPI + BettingPros grace + BestBook + Kalshi mids into unified closing table. Persist price-ratio CLV on every settled row. Odds API free Pinnacle spot-checker weekly.
D2 NHL saves workload backfill, dual-source starter gate, regime centering: compute missing median-book ROI5, shopping control ROI5, 28-day log-odds residual on 7,350 rows. Run ~9,400-request shift/TOI backfill at 1s pacing, nightly thereafter. Build ESPN NHL availability fetcher, block saves unless RotoWire Confirmed AND ESPN not scratched/backup. Subtract trailing 28-day mean log-odds residual before blending. Regime breaker: suppress officials when trailing 21-day realized over-rate deviates >4.0pp from mean de-vigged market prob.
D3 NBA decay blending, constants sync, injury/PBP banking: fit decay kernel half-life 180 days on 362,777 rows, score 2024/2025 with T-60 injury PDFs. Replace pooled fits with decay-weighted, overwrite BLEND_C constants (.25/.18/.18/.12/.10 overstated). Kill NBA assists (c +0.07 in 2025, ROI -1.8% blend, -18.8% forward n=133). Add poppler-utils for injury PDFs, nightly hoopR backfill. Delete nbadb, stop SportsBlaze for 2026-27.
D4 Winner's curse shrinkage and pre-blend calibration: kill EDGE/COMBO, prohibit model_edge-only scoring. Fit isotonic/temperature scaling pre-blend to ECE <=0.015, over bias within +-0.005. Concave damping above 8% gap: edge_shrunk = edge_blend * exp(-max(0,|gap|-0.08)/0.04). Cap Official Card 3.5% to 10% EV, >=4 books, sharp agreement.
D5 NFL hierarchical vs-market audit and ff_opportunity: diagnose 80-100% row drop in Oct 15 study, compute vs-market LL gain, c/t, median ROI for rec_yds/pass_tds/rush_yds on repaired 2022-2025 data. Drop any stat with c <0.12 or t <2.0. Enable ff_opportunity, test expected yards/TDs. Add ESPN inactives, retire legacy engine.
D6 NFL Kalman split, offline only: 2D home/away points observation replacing margin-only (+1,+1,-1,-1) that forced 47.00 constant. Wire seconds_per_play into TeamRollingProfile, theta[4], compute_means, plus schedule/weather.
D7 MLB quarantine and closing-line audit: empty VALIDATED_MLB_SYSTEMS now. Run market_scoring + gated eval with garble check on all 9 systems, 2024-2026, compute n, LL gain, c, median ROI, control.
D8 PropLine and OddsPapi soak: 7-day PropLine free (1,000 req/day) vs ParlayAPI on saves and NBA/NFL props for coverage/latency. OddsPapi free (250/mo) spot-check Pinnacle closes on 50 flagged plays/mo, audit stale quotes. Use declared Beezy Research User-Agent.

## Pre-registered tests
- D1: Nov 24, 2026, 14-day run, >=92% settled props with valid paired CLV, zero credit overruns.
- D2: Dec 28, 2026 or n=400 paper / n=30 official saves, LL gain >=+0.0020, Under share 35-65%, CLV >=+1.5% (t>=2.0), median ROI >0.
- D3: Offline fit Nov 16, 2026 positive holdout ROI; live Dec 21, 2026 or n=75, CLV >=+1.5% (t>=2.0), ROI >+1%.
- D4: Nov 20, 2026 holdout 2024-2025, ECE <=0.015 all surfaces, non-negative CLV in 6-10% shrunk bucket.
- D5: Nov 18, 2026 historical kill at c<0.12/t<2.0, ff_opportunity keep only if holdout z>=1.96; live Dec 22, 2026 n=100 paper/n=25 official, CLV >=+1.0%, ROI >0.
- D6: Nov 17, 2026 n=541 held-out, bias within +-0.50, LL gain >+0.001 Holm p<0.05, blend z>1.645 or stay disabled.
- D7: Feb 1, 2027 n>=500/system, re-admit only if garble clean, LL gain >=+0.0015, c>=0.15 (t>=2.5), control-adjusted median ROI >+2%.
- D8: Nov 25, 2026 7-day soak n>=5,000, >=99% uptime, >=100% book parity, zero stale timestamps to advance to failover.

## Kills
Live game-line betting NBA/NHL/NFL, NHL board engine all stats, NHL trained skaters as officials, NBA points/PRA/assists, NFL legacy engine, EDGE/COMBO and model-edge-only scoring, dormant nbadb and barred scrapers (MoneyPuck, Natural Stat Trick, Evolving Hockey, Stathead, FBref).

## EV ranking (Argon)
D2 saves highest, then D1 CLV banker, D4 calibration/shrinkage, D3 NBA decay, D5 NFL audit, D7 MLB audit, D8 soak, D6 NFL Kalman lowest direct EV.

## Unmeasurable / mis-measured
True prop CLV unmeasured historically (single snapshots), best-price ROI flattered without shopping control, NFL hierarchical admitted vs legacy not vs market, NFL Oct 15 coverage drop corrupted, NBA injury bracketing ORACLE vs NONE mis-specified and forward audit population mismatch, MLB systems completely unmeasured, ParlayAPI 100k cost and RotoWire license unverified.
