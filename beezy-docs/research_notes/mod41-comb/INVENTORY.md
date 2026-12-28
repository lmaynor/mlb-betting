# Inventory, MOD-41 comb (nfl-qb-anchor), 2026-12-27

Read-only. Stars, licence and last push are from the GitHub search/metadata API fields as returned by the shared helper. "Depth" means README evaluation sections read (plus one results CSV for CarterPointon); no code read anywhere. "Listing" means search-listing level only (name, description, stars, licence, last push); the verdict there is a triage call from the description, not an inspection.

## Query record

Repo searches (13 of 14 budget):
1. nfl quarterback adjustment (5 results)
2. nfl qb epa model (6 results)
3. nfl backup quarterback spread (0)
4. nfl spread model brier (0)
5. nfl win probability walk-forward (12 results)
6. nfl game prediction log loss (0)
7. nfl quarterback injury impact (0)
8. nfl starting quarterback rating spread (0)
9. nfl elo quarterback adjustment (0)
10. nfl ats model calibration (1 result)
11. nfl closing line value model (0)
12. nflverse game model (9 results)
13. nfl backup qb (1 result)

Code searches (4 attempted):
1. backup quarterback adjustment spread (20 results, vocabulary/text files only, noise)
2. starting quarterback EPA shrinkage (20 results, mostly vocabulary files; two NFL-looking paths listed, bobnapor/VSCodeWorkspace nfl/nfl_research_validate.py and ryanpmcintire/nfl_py3 docs/modeling.md, not opened)
3. nfl brier closing line (rate-limited, HTTP 429, no result, not retried)
4. qb_change nfl (rate-limited, HTTP 429, no result, not retried)

Repo metadata/README/file reads (not searches): repo + readme for Damepivot/nfl-game-model; tree for Damepivot/nfl-game-model; readme for jackc625/nfl-predict, CarterPointon/nfl-win-probability, stevopotpie/gridline, Thekid333/NFL-Elo-Predictor, AndriannaMitchell/football-predictor, jleb4/QBO, TreMatt03/nfl-game-predictor, riskywindow/NFL-Wins-Above-Replacement, Risky-Scout/nfl-predictions-pricing; repo metadata for jackc625, CarterPointon, stevopotpie; file CarterPointon/nfl-win-probability reports/experiments_round3.csv.

## Inspected in depth (10)

| Repo | Stars | Licence | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| TreMatt03/nfl-game-predictor | 0 | MIT | 2026-09-29 | Borrow ideas (items 2, 3) | Walk-forward 2012-2025, per-passer EPA/dropback, Week-18-rest starter pitfall, committed starter overrides, draft-slot prior with survivorship warning; loses to closing line by its own table (LL 0.622 vs 0.609, claims) |
| CarterPointon/nfl-win-probability | 0 | none | 2026-12-27 | Borrow ideas (items 1, 2, 5a) | Weekly walk-forward, paired gain with SE per candidate, QB shrinkage sweep 50/200/400 plays, usual-starter and new-QB flags, override CSV; market-informed variant tested and left out; loses to market (LL 0.623 vs 0.609, claims); unlicensed so ideas only |
| stevopotpie/gridline | 1 | none | 2026-12-28 | Plausibility band only (item 4) | QB EPA/dropback (12 starts) claimed 1.4-1.8 spread pts per SD; ATS hit rates are the headline; stronger variants take closing lines as inputs (doctrine-incompatible); factors chosen on eval seasons |
| Damepivot/nfl-game-model | 0 | none | 2026-08-27 | Borrow process only (item 5a) | Write-once 2023-25 holdout (816 games), truncation-rebuild exactness test, Brier 0.2182, no market comparison; QB rolling EPA over 16 games |
| jackc625/nfl-predict | 2 | MIT | 2026-12-22 | Borrow process only (item 5b) | Pre-registration with git-ancestry test, information lock, pinned data hashes; blends market into outputs (incompatible as a model); states no demonstrated edge and that earlier results used defective inputs |
| AndriannaMitchell/football-predictor | 0 | MIT | 2026-12-27 | Pass (architectural echo noted) | Accuracy-led metrics; "only lineup changes move the prediction" matches MOD-41's change-sides design (claim); line beats it on accuracy (68.0% vs 66.7%) |
| Thekid333/NFL-Elo-Predictor | 0 | none | 2026-03-27 | Pass | Hand-set 3x QB injury multiplier; no metrics seen in first 6,000 README characters; 85/15 split then refit on all |
| jleb4/QBO | 1 | CC-BY-SA-4.0 | 2026-12-24 | Pass | Descriptive QB rating, no game forecasting, no market; share-alike licence |
| riskywindow/NFL-Wins-Above-Replacement | 0 | none | 2026-08-11 | Pass | Descriptive QB metrics (split-half r 0.470 claimed), no game forecasting |
| Risky-Scout/nfl-predictions-pricing | 0 | none | 2026-11-15 | Pass | Production runs legacy market-baseline path; learned engine under remediation after audit found leakage defects; no results quoted |

## Seen at listing level only (not inspected)

| Repo | Stars | Licence | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| ISUNick/NFL-Play-by-Play-Game-Simulator | 2 | none | 2026-10-29 | Pass for this row; flag for a MOD-33 (drive/play simulator) comb | Play-level NFL simulator on nflverse; no evaluation seen |
| whoizJAKE/nfl-predictor | 0 | none | 2026-10-08 | Not inspected | Team-level win prob and spread, walk-forward, no lookahead (description) |
| josh-silverman/nfl-ats-predictor | 0 | none | 2026-12-27 | Not inspected | Elo with locked live 2026 ledger; Elo only, no QB term in description |
| zachwelch98/nfl-survivor | 0 | none | 2026-09-30 | Pass | Survivor-pool optimizer using market among inputs |
| JonJonz7/sports-betting-analytics | 0 | none | 2026-11-06 | Pass | Warehouse plus Elo, "vs the betting market" |
| henry-tlai/nfl-predictor | 0 | none | 2026-12-22 | Not inspected | Winner classifier with calibrated probabilities |
| swcrockett/nfl-win-probability-model | 0 | MIT | 2026-12-23 | Not inspected | Winner and win-probability model |
| ethkrug/nfl-margin-model | 1 | MIT | 2026-11-26 | Not inspected | XGBoost on margin, opponent-adjusted |
| ShivamZal/nfl-analytics | 0 | MIT | 2026-12-27 | Not inspected | Game and prop forecasting, timestamped nflverse pipeline, leakage-safe, walk-forward (description); worth a look if a prop comb needs it |
| MasonLui/NFL-Predictor | 1 | none | 2026-08-11 | Pass | App with Ridge/XGBoost margins and fantasy usage |
| mareah78-boop/nfl--matchup-model | 0 | MIT | 2026-09-22 | Pass | Streamlit matchup engine |
| pharish2024S/nfl-rest-performance-stat3274 | 0 | none | 2026-12-01 | Pass | Rest analysis, not a forecaster |
| JakobAshfield/nfl-matchup-analytics | 0 | none | 2026-08-07 | Pass | Analytics platform, simulation |
| mateov-07/rbs-with-backup-qbs | 1 | none | 2026-12-09 | Pass | RB performance with backup QBs (adjacent to QB-change effects but about RBs) |
| aryanmo15/nfl-qb-dashboard | 0 | none | 2025-10-18 | Pass | Dashboard |
| vinleetcode/qb-performance-analytics | 0 | MIT | 2026-11-19 | Pass | QB analytics and ML prediction, description only |
| M1kevic/NFL-QB-Rankings | 0 | none | 2026-09-01 | Pass | QB ranking, descriptive |
| Lpchaitin/nfl-qb-analysis | 0 | MIT | 2026-06-08 | Pass | QB evaluation beyond passer rating, descriptive |
| joshwhite258/ScoreBot | 0 | none | 2026-11-05 | Pass | Discord bot with Elo + EPA + QB |
| kennethho193/nfl-skill-positions-aging-curve | 0 | none | 2026-08-16 | Pass | Aging curves, not game forecasting |
| edwinbudding/using-nns-to-predict-qb-war-and-contracts | 0 | none | 2025-12-13 | Pass | QB value/contracts |
| heislk/Superbowl-Predictor | 0 | MIT | 2026-02-05 | Pass | Season-end ensemble forecast |
