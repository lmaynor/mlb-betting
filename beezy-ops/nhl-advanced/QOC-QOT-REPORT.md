# QoC / QoT from shift charts: build report (BNK-21)

Computed Dec 2, 2026. This lane closes the one gap BNK-18 left open: quality of competition (QoC) and quality of teammates (QoT) for NHL skaters, for 2023-24, 2024-25, and 2025-26. The BNK-19 keyed-API lane has since confirmed that Natural Stat Trick exposes no QoC/QoT field in any entitled response, so these shift-chart tables are the primary source for both metrics, not a cross-check waiting on NST.

## The short version

QoC and QoT are banked for every skater in all three seasons: 5,568 rows in `qoc_qot.csv` (2,784 player-seasons, each at two scopes, 5v5 and all situations), with two quality flavors for each metric and full TOI denominators. The build pulled all 3,936 regular-season shift charts, reconstructed the exact on-ice skater sets second by second, and accumulated shared ice time between every pair of players. Reconstructed 5v5 TOI reconciles with the BNK-18 MoneyPuck bank at a median difference of about half a percent low, with 99.7 to 99.9 percent of player-seasons within 5 percent. As a byproduct, exact WOWY attempt splits (Corsi with and without each of a player's top 3 linemates, at 5v5 and all situations) are banked in `wowy_splits.csv`, 15,906 rows, and their underlying attempt totals reconcile with MoneyPuck's on-ice attempt counts at a median difference under 2 percent.

## Definitions, exactly as banked

- Intervals: for each game, each skater's shifts (goalies excluded, identified by the MoneyPuck goalie player-id lists) are union-merged per period, then swept into elementary segments in which the on-ice skater set of each team is constant. Shootout rows are excluded; overtime counts in the all-situations scope only.
- Scope 5v5: segments where both teams have exactly 5 skaters on ice. Scope all: every segment.
- QoC: for a player-season and scope, take every opposing skater he shared the ice with, weight each opponent's quality by their shared seconds, and divide by total shared seconds against all opponents (the `opp_toi_sec` column, roughly 5x his own TOI at 5v5). QoT: the same construction over teammates excluding himself (denominator `mate_toi_sec`, roughly 4x own TOI at 5v5).
- Flavor (a), `qoc_toi_share` / `qot_toi_share`: the other player's TOI share, defined as his total all-situations TOI divided by his team's total skater TOI that season, computed from this reconstruction. For traded players the share is computed per team stint and averaged with stint TOI weights. This is the NST-style proxy: players who earn a bigger slice of their team's minutes rate as stronger competition and stronger teammates. League range at 5v5 is roughly 0.043 to 0.053.
- Flavor (b), `qoc_xgf` / `qot_xgf`: the other player's on-ice xGF% from the BNK-18 MoneyPuck bank (the 5on5 situation row for the 5v5 scope, the all row for the all scope; the source's headline `xgf_pct`, not our adjusted variant). League range at 5v5 is roughly 0.487 to 0.511. Every skater in the reconstruction appears in the BNK-18 bank, so no league-mean fills were needed in the final tables.
- Goalies are never QoC/QoT subjects. An opposing-goalie covariate table was not built (see the last section).

## Coverage and data repairs

- 3,936 of 3,936 regular-season games processed (1,312 per season). The JSON pull (resumable, per-game files under `raw_shifts/`) hit the known shiftcharts feed-gap trap once: games 2024021235 to 2024021291 (57 games, late 2024-25) returned empty. All 57 were recovered from the official HTML TOI reports with names resolved to player ids (43,224 shift rows, zero unresolved after fixing two name traps: boxscore short-form names, and mojibake spellings in the JSON bank such as SlafkovskÃ½). The recovered games sit in `qoc_shifts_html_2024.parquet`. The other two seasons had no empty games.
- Two games (2024021000, 2025020688) failed mid-download with chunked-encoding errors and were refetched cleanly.
- One game, 2025020565, arrived corrupt at the source: 2,179 rows interleaving a complete BUF vs NJD game (1,503 rows, all periods ending at 1200 seconds, 38 players) with a partial VGK vs SJS game. The banked file keeps only the BUF/NJD rows; the original response is preserved as `corrupt-original-2025020565.json` in this folder.
- Interval coverage: in all 3,936 games the reconstructed segments cover the full played game (60 minutes plus overtime where played) with a worst shortfall of 0.0 seconds.

## Validation

1. TOI reconciliation against BNK-18 `player_strength_toi` (5v5 TOI, player-seasons with at least 600 banked seconds):

| Season | n | Median diff | Within 2% | Within 5% |
|---|---|---|---|---|
| 2023-24 | 905 | -0.50% | 92.7% | 99.7% |
| 2024-25 | 907 | -0.41% | 92.8% | 99.9% |
| 2025-26 | 929 | -0.42% | 84.9% | 99.8% |

The small consistent negative sign is definitional: MoneyPuck attributes a few boundary seconds (delayed penalties, goalie-pull transitions) to 5v5 that a strict both-teams-at-5-skaters rule assigns elsewhere. The 2025-26 within-2% share is lower because that season's bank carries more short-stint player-seasons, where a few seconds move the percentage.

2. Sanity tails (5v5, xGF flavor, skaters with at least 30,000 seconds). The hardest deployment in the league reads exactly as it should: Jason Dickinson, Chicago's checking center, has the highest 2025-26 QoC at 0.5087 with a 0.261 offensive-zone start share; Connor Murphy (2023-24, 0.5087, zone starts 0.325) and Vincent Trocheck (2025-26, 0.5064) sit in the same tail. The most sheltered tail is offensive specialists on managed minutes: Nils Lundkvist (2023-24, 0.4867, zone starts 0.603), Stefan Noesen (2023-24, 0.4875, zone starts 0.672), and Mike Reilly (2025-26, 0.4892, zone starts 0.726). Low zone-start share and high QoC travel together in the tails, as they should if both measure deployment.

3. The two flavors agree moderately on QoC and less on QoT. Correlations across skaters with at least 18,000 seconds of 5v5 TOI: QoC 0.61 (2023-24), 0.70 (2024-25), 0.48 (2025-26); QoT 0.50, 0.43, 0.25. Read: who a player faces is fairly consistent whether you grade opponents by minutes earned or by on-ice results; who he plays with is not, because a big-minutes defensive partner scores high on the TOI-share flavor and middling on the xGF flavor. Both flavors are banked so model work can choose, and neither should be treated as a copy of the other.

## WOWY byproduct

The same segments attribute every shot attempt in the res07 PBP bank (goals, shots on goal, misses, blocks) to the exact on-ice sets. For each player and his top 3 linemates by shared TOI, `wowy_splits.csv` carries attempts for and against with the mate on ice and without him, plus CF% for both sides, at 5v5 and all situations, for pairs sharing at least 600 seconds. 15,906 rows across the three seasons. Soundness: the pass's per-player 5v5 attempt totals (which the WOWY splits sum from) reconcile with BNK-18's MoneyPuck on-ice attempt counts at a median absolute difference of 1.8 to 2.0 percent per season, with about 84 percent of players within 5 percent on both directions; the residual is PBP-parse and boundary-second definitional difference, the same effect as the TOI reconciliation. Example, 2024-25 Connor McDavid at 5v5: CF% 0.608 with Zach Hyman on ice, 0.567 without him. Unlike the BNK-18 linemates table, which is built from listed line combos at 5v5 only, these splits are exact at every strength state; the all-situations scope has no other source in our banks.

## What is not in this build

- Opposing-goalie identity is not tracked as a covariate table. Goalie ids were used only to exclude goalies from the skater sets. A follow-up pass over the same segments could bank, per player-season, the TOI-weighted identity and quality of opposing goalies; the machinery supports it, it simply was not required here.
- QoC/QoT are season aggregates. Nothing here speaks to within-season deployment changes beyond what the season totals average over, and traded players carry one row per season (their flavor (a) quality is stint-weighted; their QoC/QoT mix all stops).
- Flavor (b) inherits MoneyPuck's xG model. If the NST keyed API's uninspected relative table ever opens and carries an NST-flavored QoC, these tables are the independent check on it, and a definitional gap of the same kind as the xGF model gap (BNK-19 cross-checks) should be expected rather than treated as an error.

## Files and rerunning

- `qoc_qot.csv`: the deliverable, 5,568 rows (player_id, player_name, season, season_start, scope, toi_sec, opp_toi_sec, mate_toi_sec, qoc_toi_share, qoc_xgf, qot_toi_share, qot_xgf).
- `wowy_splits.csv`: the byproduct, 15,906 rows.
- Scripts, all in this folder: `qoc_pull.py` (resumable shiftcharts pull, seasons in 2024, 2025, 2023 order; resume state is the files on disk), `qoc_pull_html.py` (HTML TOI fallback for feed-gap games, one season argument), `qoc_compute.py` (per-season compute plus `--merge`; per-season validation lands in `qoc_validation_<season>.json`, shared-TOI matrices in `qoc_matrices_<season>.npz`), `qoc_wowy.py` (WOWY pass, reads the matrices; per-season validation in `wowy_validation_<season>.json`).
- Raw pulls: `raw_shifts/<season>/` (3,936 game files), `raw_html/2024/` (the 57 recovered games), `raw/mp_goalies_<season>.csv` (goalie id lists, pulled with the BNK-18 MoneyPuck pattern).
- Run compute and WOWY with the build venv python (`~/.build1-venv/bin/python`); the system python has no parquet engine for the HTML fallback file.
