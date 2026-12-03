# DATA + METHODS SCAN — Dec 1, 2026 (owner-directed sweep)

Scope: GitHub keyword searches (15+ terms via the GitHub connector) plus a free-data hunt against the program's named gaps. Same standard as METHODS-01/02: code-level where it matters, license checked on everything, honest negatives kept. Repos already covered in METHODS-01, METHODS-02, or tonight's triage are not re-reported; where a search surfaced one (anaborne/nfl-pricing-model, justinj8/sharpline, dannylenney, HoopsOracle, asianscore, Sandyyy123) it is noted as already covered and skipped.

Headline results, plainly: one genuinely strong methodology artifact (a leak-audited odds-math repo), one strong NHL xG implementation whose tricks our hockey build should steal, one calibration-diagnostics toolkit, and one precise, verified answer on the NFL injury-timestamp gap: **timestamped injury history exists for 2009–2024 and stops at the 2025 season file** (details in Part B, item 1 — verified by direct download, not by reading docs).

---

## PART A — GitHub keyword sweep

### Ranked table

| # | Repo | Method / data | Evidence (baseline named) | License | Slot |
|---|---|---|---|---|---|
| A1 | guillemustafa-ux/sports-betting-quant-proof | Hand-checked de-vig suite (multiplicative, Shin, power) + a timestamp leak guard for backtests + planted-leak quantification | Honest negative on a synthetic league with known truth: model Brier 0.6268 vs closing market 0.6148; closing-price leak and random-K-fold leak each measured, not asserted. 84 tests, results regenerate byte-identical | MIT | Dec 12 fleet audit (de-vig comparison on our panel tape); leak-guard pattern into engine/pregrade feature builders in the Dec 2–4 window |
| A2 | rbtgorman/hockey_hacks | NHL xG (LightGBM) done to our standard: season-blocked splits, season recency weighting (half-life 1 season), monotonic-distance constraint, era-drift handling | Out-of-time on untouched 2026-27: AUC 0.7823, log loss 0.2296 on 23,378 shots, goals/predicted 0.998; 502,509 unblocked shots, 5,877 games 2022-23 → Nov 2026 | MIT | NHL-XG-01's grading standard tonight; the three tricks fold into the Dec 3 SOG build and Dec 5–6 goals wiring |
| A3 | rameezali-ds/nba-shot-prediction-diagnostics | Calibration diagnostics toolkit: Brier decomposition (reliability / resolution / uncertainty), ECE/MCE, covariate-shift tests, recalibration bake-off (Platt, isotonic, temperature, Beta) with unit tests | Framework repo; the four model archetypes are illustrative, not market-graded. Value is the decomposition machinery, not a result | No license (methods described conceptually; do not copy code) | Grading views from the Dec 6 saves read and the Dec 12 audit, beside M13's fragile-win share |
| A4 | TransferSportal/TransferSportal | Anytime-TD board: prior-season anchor shrinkage for early-season player rates + a paired-z adoption gate for model variants | Locked weekly boards with a graded record (top-k hit rates vs a 19.3% base rate — ranking quality, NOT graded against market prices; odds fields are null). Both tested variants honestly rejected by its own gate (paired z −1.42, −0.64 vs the ≥1.0 bar) | No license (conceptual only) | The anchor-shrinkage variant is a test inside the Dec 7–8 refits (priors v2 comparison); the TD board itself stays parked with the closed NFL props path |
| A5 | conorwalsh99/ml-for-sports-betting | Peer-reviewed experiment (Machine Learning with Applications, 2024): model selection by calibration vs by accuracy for NBA betting | Published, reproducible pipeline (archived repo, MIT). Evidence for M7's premise from outside our own walls; no numbers relayed here beyond the design | MIT | Citation at the Dec 6 saves read (M7's first application); no code slot |
| A6 | aykan2004/quantbet | Live paper-trading post-mortem: a self-reinforcing retraining loop named as a failure cause (nightly fine-tune on its own ledger) | Documented failure: v1 ran 11 weeks live-paper, 164 bets, −18.3% ROI, with bootstrap CIs and calibration tests in the post-mortem | MIT | Governance note for any nightly-refit design in the maker lanes; no build slot |
| A7 | ncoprod/closing-line-lab | Paper football research with frozen-model discipline: test season evaluated once, CLV reported as not-estimable when n=0 | Honest null: held-out blend log loss 1.007961 vs closing benchmark 1.006958; 2 historical paper bets; "no demonstrated edge" in its own TLDR | No license stated in README (conceptual only) | None. Doctrine confirmation only; its evaluate-once discipline already matches M13 |

### Read and found nothing to take (the complete record)

- **zakariae-boui/value-betting-scanner** (MIT, soccer): Pinnacle-anchored price shopping, +4.00% average CLV over 152 captured closers, 224 paper bets. Sound, and it is our existing doctrine (devig the sharp book, grade on CLV) in a market we do not trade. Power de-vig is already in our panel. No slot.
- **HarryShomer/xG-Model** (no license): the classic 2007–2016 NHL xG (LR log loss 0.213 on a shuffled split — a weaker standard than ours). Its rink coordinate-adjustment code is the historical ancestor of M11, already adopted from nhlscrapr. Superseded by A2. No slot.
- **sports-data-hq/nhl-xg-model** (MIT): a one-script distance/angle logistic on PuckAPI data (log loss 0.2440 vs 0.2712 league-rate baseline, one team). A toy next to NHL-XG-01, and its data route runs on paid PuckAPI credits. No slot.
- **fakeronjan/forsberg** (no license): WLS Massey power ratings for international hockey, 1976+. The ratings machinery is the same family nfl-edge already gave us in METHODS-02; international hockey is not a market we price. No slot.
- **meharpalbasi/interception_modelling**, **AhadHashmani/scorecastml**, **shikharuniyal/NBA_pred**: student-scale exercises graded against accuracy or their own baselines, never a market price. No slot.
- **cbratkovics/fantasy-football-ai**: tidy as-of feature engineering and rolling-origin evaluation, for fantasy points. The discipline is already ours (M13, walk-forward everywhere). No slot.
- The remaining search surface (Dixon-Coles soccer repos by the hundred, Kelly-criterion finance repos, generic props repos graded on hit rate against no price) contained nothing that clears the bar of a named baseline. "Brier NHL" returned zero repositories at all — the graded-hockey niche is as empty as tonight's earlier digs suggested.

### Part A notes that matter for running builds

1. **A2's era-drift finding is a data warning for NHL-XG-01 and every NHL build:** the NHL started calling far more shots tip-ins in 2025-26, which moved xG inputs; hockey_hacks handled it with season recency weighting after testing an era flag and finding weighting better. Any NHL model trained flat across 2024-25 → 2025-26 inherits this.
2. **A1's leak guard is a pattern, not a library:** every prediction carries a decision_time and a feature_time, and the audit fails if feature_time ≥ decision_time. Our feature builders (engine window, pregrade) should carry the same two stamps; it is cheap and it is the exact failure class that produced the Nov 30 funnel problems.
3. **A1's de-vig comparison is the honest version of a question our panel answers by fiat:** on its synthetic books the three de-vig methods tie because margin is applied proportionally; on real books that load margin on longshots, Shin and power separate. Our panel mandates POWER today. The Dec 12 audit can run all three against banked tape and keep whichever grades best, per family.

---

## PART B — Free data against the named gaps

### Ranked table

| # | Source | Gap filled | Coverage | Access route | Size | Terms |
|---|---|---|---|---|---|---|
| B1 | nflverse injury reports (`injuries_<season>.csv`) | (1) NFL injuries WITH timestamps — for history | 2009–2024 seasons carry `date_modified` (verified 2015–2024 by direct download tonight: column present, 100% non-null, ~5,200–6,300 rows/season). **2025 and 2026 files drop the column** | GitHub release assets: `https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_<season>.csv`, or nflreadr `load_injuries()` | <1 MB per season; ~12 MB all-in | CC BY 4.0 |
| B2 | NBA official injury report PDFs (static snapshot archive) + `nbainjuries` (PyPI) retrieval package | (4) Deeper NBA injury history for the MOD-05 archiver | Timestamped snapshots (hourly / 15-minute) from the 2021-22 season forward; every report the league has posted in that format | Static files on `ak-static.cms.nba.com/referee/injury/Injury-Report_<YYYY-MM-DD>_<HHMM>.pdf` (host pattern proven by the archive.org copy of the Oct 31, 2025 report); `pip install nbainjuries` wraps retrieval + PDF parsing (needs a JRE) | PDFs are small; a season of snapshots is a few hundred MB at most | League-published reports; the package is open source |
| B3 | NHL shift charts (stats REST) + official HTML TOI reports (fallback) | (2) Shift-level TOI beyond api-web captures | Every game, all seasons the API serves. Documented quirk: the JSON feed returns HTTP 200 with total = 0 for whole blocks of games (505 games, 38% of 2025-26, in nine blocks); the HTML reports cover those games | `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id>`; fallback `https://www.nhl.com/scores/htmlreports/<season>/TH<gamenum>.HTM` and `TV<gamenum>.HTM`. fastRhockey's `nhl_game_shifts()` implements the fallback | ~40 KB JSON per game | Undocumented public NHL APIs; browser headers required |
| B4 | MoneyPuck shot files + game-by-game files | (2) NHL shot data depth (already our xG witness; this is the full form) | Shots: 2,079,359 rows, 2007-08 → 2025-26, 124 attributes per shot, updated nightly in-season. Game-by-game skaters/goalies/lines per season plus one all-teams file | `https://moneypuck.com/moneypuck/playerData/shots/shots_<season>.zip` per season; season summaries at `moneypuck.com/moneypuck/playerData/seasonSummary/<season>/<regular|playoffs>/<skaters|goalies|lines|teams>.csv`; all-teams game-by-game at `moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv` | Per-season shots zip ~19 MB; all-teams game file ~124 MB (proposed pull, over the sample cap) | **Free for non-commercial use** per MoneyPuck's own page. Our use is a betting program; the parent should note the tension. We already treat MoneyPuck xG as witness-only (METHODS-01), which is the conservative posture |
| B5 | NHL closing odds 2025-26 (Hugging Face: minmaxxxer/nhl-closing-odds-2025-26) | (3) NHL closing-line archive | One full season: every 2025-26 game, open and close win probabilities, fair odds, spreads, totals, results; 16–23 bookmakers per game | Hugging Face dataset page, file download | Small (one season, game-grain) | License not stated on the card as crawled — verify on the card before use |
| B6 | Bart Torvik T-Rank direct files | (4) CBB ratings priors for M17 / MOD-CBB-GL-v1 | Ratings CSVs from 2008; game-level results files per season; `super_sked` JSON carries T-Rank projections per game; player advanced stats per season | `https://barttorvik.com/<year>_team_results.csv`, `https://barttorvik.com/<year>_super_sked.json`, `https://barttorvik.com/getadvstats.php?year=<year>&csv=1`; Kaggle mirror "BartTorvik T-Rank 2015-2026" as fallback | KBs per file | Free, no key; the site tolerates small-scale fetching. One hoopR call hit a 403 in Nov 2026 — use the declared UA and modest rates |
| B7 | nbadb officials (Kaggle: wyattowalsh/basketball) + hoopR referee functions | (4) NBA referee assignments and history | Officials per game reconciled back to 1993-94 (per hoopsmatic's build on this data); hoopR's `nba_referee_*` wrappers read current assignments from official.nba.com | Kaggle dataset download (whole warehouse is GB-scale — pull the officials/game tables only, via the repo's parquet partitions); hoopR for the live side | GB-scale whole; officials slice is small | CC BY-SA 4.0 (share-alike — fine for internal features, note it before anything derived is published) |
| B8 | Open-Meteo archive (ERA5) + a one-time stadium table | (5) Weather for NFL totals | Global hourly archive, decades deep; forecast API for game week | `archive-api.open-meteo.com` with stadium lat/lon; no maintained GitHub stadium-coordinates dataset surfaced in search — build the 32-row table once from Wikipedia's stadium list (CC BY-SA) and keep it | Tiny | Open-Meteo free tier is non-commercial; same note as B4. nfl-edge proved this route end-to-end |
| B9 | NHL Edge summary endpoints (api-web) | (6) NHL "tracking" — the only free form | Per-player per-season aggregates: skating speed, shot speed, zone time. Summaries only; there is no free raw NHL tracking, and NHL Edge itself publishes nothing finer | `https://api-web.nhle.com/v1/edge/skater-detail/<playerId>/<season>/<gameType>` (documented in eker3777/nhl-tracking-pipeline's DATA_SOURCES.md) | Small JSONs | Undocumented public API |
| B10 | Spreadspoke NFL file (Kaggle / Hugging Face mirrors) | (3) NFL closing lines — mostly a duplicate | Scores 1966+, closing spread and total from 1979, weather and stadium columns, Elo ratings | Kaggle `tobycrabtree/nfl-scores-and-betting-data` (1.64 MB) or HF `tuxmx/nfl_bets_scores`. The live spreadspoke.com is now a paid product | 1.64 MB | Kaggle copy is the free route; the site itself is paid |
| B11 | Goalie confirmation timestamps | (2) — **gap NOT filled** | No historical archive exists at scale. lineupconfirmed.com's CSV starts Oct 2026 (84 rows); prohockeystats.com has frozen pre-puck starter calls since Nov 2026, site-only, not downloadable | — | — | Actual starters are fully derivable from the PBP/box scores we already hold. Confirmation TIMING can only be captured live, going forward — a capture decision, not a download |
| B12 | hoopR G League loaders (`nbagl_*`) | (4) G League, if ever needed | Stats API league 20: rosters, game logs, box scores | hoopR / sportsdataverse | Small | Free; no current model consumes it. Listed for completeness, no action |

### Part B notes

1. **B1 is the precise shape of the injury-timestamp problem.** The phase10 repo in METHODS-02 failed its own promotion gate because "2025-26 injury rows lack timestamps." Verified tonight at the source: nflverse's published files carry `date_modified` (the NFL feed's last-update stamp for that player's report row) for every season through 2024, and the column disappears in the 2025 file when the schema changed. Two honest limits: the stamp is one per player-week (the final state of that week's report, with when it was last touched), not a full within-week change log; and 2009–2014 files were not individually re-verified tonight (the series begins 2009 per nflverse's docs; 2015–2024 are verified). For 2025 onward, nflverse's own pipeline code still parses a `ModifiedDt` field from the upstream NFL data exchange, so the timestamp still exists at the source — restoring it means polling that feed directly, which is a build decision for the parent, flagged here and not taken.
2. **B2 caveat:** our egress could not reach cdn.nba.com at all on Nov 30. `ak-static.cms.nba.com` is a different host and is untested from this VM; the first step is a reachability check, not a backfill.
3. **B3's quirk is the kind that silently corrupts:** a shift pull that trusts the JSON feed alone would lose 38% of 2025-26 games while returning success. Any shift backfill must implement the HTML fallback and count games covered, or not run.
4. **B5 vs our own tape:** our BestBook and Kalshi tapes cover the current season's lines from capture dates forward; B5 is the only free full-season NHL closer set found. ParlayAPI (already paid, already ours) advertises NHL closing lines back to 2007 in its historical endpoints — whether our current plan includes those endpoints is worth one check before valuing B5 too highly.
5. Nothing better than the SBR archive surfaced for NBA or CBB closing lines. One-season Kaggle odds scrapes exist for the NBA with unvetted provenance; none was verified tonight, and none is recommended.

---

## Closing shortlist — the three pulls to make first

**1. nflverse injuries, all timestamped seasons (2009–2024).** Unlocks honest as-of backtests of the snap-burden injury offset (METHODS-02's #2 take) across 16 seasons, and pins down exactly what the 2025+ direct-feed decision has to restore.
```
for y in $(seq 2009 2024); do curl -sL -A "Beezy Research (beezy.fyi; research@beezy.fyi)" \
  "https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_${y}.csv" \
  -o injuries_${y}.csv; done   # ~12 MB total; join on gsis_id + season + week
```

**2. NHL shifts for the saves-bank games, JSON with the HTML fallback.** Unlocks shift-level TOI validation for the T5 trunk and the Dec 3 saves build, and measures the feed's empty-block rate on our own game set before any full backfill is trusted.
```
# per game id: GET https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id>
# if total == 0, fall back to https://www.nhl.com/scores/htmlreports/<season>/TH<gamenum>.HTM (+ TV)
# or in R: fastRhockey::nhl_game_shifts(game_id)  # fallback already implemented
```

**3. NHL closing odds 2025-26 (B5).** Unlocks full-season closing-line grading for the Dec 6 saves gate and the Dec 15 goals Track A read, on games our own tape did not cover.
```
# https://huggingface.co/datasets/minmaxxxer/nhl-closing-odds-2025-26 — download the data file
# from the Files tab; read the dataset card's license line first (not stated in tonight's crawl)
```

Runner-up, needed by Dec 9 rather than this week: the Torvik season CSVs (B6) for the CBB priors — a few KB each from `barttorvik.com/<year>_team_results.csv`.
