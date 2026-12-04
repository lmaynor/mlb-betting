# Kaggle Downloads to GCS — 2026-11-11

Directed by Luc, Nov 11, 2026 ("Can you download to GCP"). Source selection:
the Kaggle sweep (~/workspace/beezy/kaggle-sweep-2026-11-11.md, Part 2).
Scope executed: D1, D2, D3, D6 only. The rest of the read-only shelf
(D4/D5/D7–D13) was NOT downloaded in this run.

Destination bucket: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/<owner>_<slug>/`
(one zip per dataset, uploaded exactly as downloaded from Kaggle).
All six objects verified in place with `gcloud storage ls -l -r` after
upload; remote byte sizes match the downloaded zips byte-for-byte.
Total landed: 6 objects, 562,832,336 bytes (536.76 MiB).

---

## Credential check — WORKED (with one finding)

Secrets used: `kaggle-username` and `kaggle-key` in GCP Secret Manager
(project concrete-crow-445205-m4). No secret value is recorded here or was
printed/logged during the run.

- The `kaggle-key` secret holds a current-generation Kaggle API token
  (KGAT format). It authenticates cleanly as a Bearer token via the
  `KAGGLE_API_TOKEN` environment variable with Kaggle CLI 2.2.5
  (verification call: `kaggle datasets list --mine` → success,
  "No datasets found" — the account owns no datasets).
- The legacy kaggle.json route (username + key, HTTP Basic) FAILED with a
  codec error before any request was sent: the `kaggle-username` secret
  value is wrapped in curly/smart quotes (U+201C … U+201D), which the
  CLI's latin-1 auth-header encoder rejects. The token route bypasses the
  username entirely, so downloads proceeded; but if anything ever needs
  the legacy pair, the username secret should be re-saved without the
  smart quotes.
- Handling: the token was pulled from Secret Manager into a process-scoped
  environment variable per command, never written to a kept file. A
  temporary ~/.kaggle/kaggle.json (mode 0600) built during diagnosis was
  shredded (`shred -u`) at the end of the run; local scratch downloads
  were deleted after verified upload. The GCS copies are the artifacts of
  record.

Tooling note: `gsutil cp` stalled through this VM's egress proxy — after
~10 minutes across two invocations no object had landed and a plain
`gsutil ls` also hung; the sessions were killed. `gcloud storage cp`
completed every upload (smalls in seconds; the 516 MiB D1 zip in ~3.8
minutes). Use `gcloud storage cp`, not gsutil, from this VM.

---

## D1 — STEAL — archangel0x01, Football Odds Movements 2018–2026

- Ref: `archangel0x01/football-odds-movements-2018-2026`
  ("Football Odds Movements 2018-2026, 4 Bookmakers")
- License: MIT (as stated on the dataset page / listing API; confirmed by
  the Kaggle CLI at download)
- Zip size: 541,564,314 bytes — matches Kaggle's listing `totalBytes`
  exactly. Note: the sweep's "2.98 GB" figure is the UNCOMPRESSED content
  size (2,977,867,941 bytes across the 10 files); the zip itself is
  541,564,314 bytes.
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/archangel0x01_football-odds-movements-2018-2026/football-odds-movements-2018-2026.zip`
- Verified remote size: 541,564,314 bytes (2026-11-11T08:37:37Z)
- Contents (10 files):
  - match_closing.csv (41,097,148) / match_closing.parquet (7,906,900)
  - matches.csv (10,250,984) / matches.parquet (1,563,842)
  - odds_1x2.csv (732,795,094) / odds_1x2.parquet (108,683,244)
  - odds_ah.csv (1,166,448,994) / odds_ah.parquet (112,229,665)
  - odds_ou.csv (723,767,714) / odds_ou.parquet (73,124,356)

## D2 — STEAL — archangel0x01, UFC Fight Results and Betting Props 2018–2026

- Ref: `archangel0x01/ufc-fight-results-and-betting-props`
  ("UFC Fight Results and Betting Props 2018-2026")
- License: MIT
- Zip size: 5,452,526 bytes
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/archangel0x01_ufc-fight-results-and-betting-props/ufc-fight-results-and-betting-props.zip`
- Verified remote size: 5,452,526 bytes (2026-11-11T08:33:26Z)
- Contents (6 files):
  - data_dictionary.csv (1,853) / data_dictionary.parquet (3,892)
  - fights.csv (650,352) / fights.parquet (92,926)
  - odds.csv (33,828,489) / odds.parquet (1,867,840)

## D3 — archangel0x01, MLB Sportsbook Odds and Results 2018–2026

- Ref: `archangel0x01/mlb-sportsbook-odds-and-results`
  ("MLB Sportsbook Odds and Results 2018-2026")
- License: MIT
- Zip size: 15,541,138 bytes
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/archangel0x01_mlb-sportsbook-odds-and-results/mlb-sportsbook-odds-and-results.zip`
- Verified remote size: 15,541,138 bytes (2026-11-11T08:33:48Z)
- Contents (8 files):
  - bookmaker_odds.csv (35,773,868) / bookmaker_odds.parquet (2,374,953)
  - data_dictionary.csv (6,088) / data_dictionary.parquet (4,631)
  - games.csv (5,060,897) / games.parquet (694,060)
  - line_history.csv (31,137,672) / line_history.parquet (3,599,404)

## D6 — eddieglush closing-odds sets (three separate refs, all downloaded)

### D6a — Closing Odds vs Results: 14 Sports Leagues
- Ref: `eddieglush/closing-odds-vs-results-14-sports-leagues`
- License: CC BY 4.0 (Attribution 4.0 International)
- Zip size: 237,628 bytes
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/eddieglush_closing-odds-vs-results-14-sports-leagues/closing-odds-vs-results-14-sports-leagues.zip`
- Verified remote size: 237,628 bytes (2026-11-11T08:33:10Z)
- Contents (14 CSVs): afl_2026, atp_2024_2026, cricket_2023_2026,
  mlb_2026, nba_2021_2026, ncaab_2024_25, ncaaf_2026, nfl_2026, nhl_2026,
  nrl_2022_2026, soccer_2026, ufc_2023_2026, wnba_2026, wta_2024_2026 —
  each `*_closing_prices_vs_results.csv`

### D6b — Market Calibration Dataset (separate ref, as the sweep described)
- Ref: `eddieglush/market-calibration-dataset`
- License: CC BY 4.0
- Zip size: 34,590 bytes
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/eddieglush_market-calibration-dataset/market-calibration-dataset.zip`
- Verified remote size: 34,590 bytes (2026-11-11T08:33:15Z)
- Contents (1 file): betbetter_market_calibration.csv (1,165,828
  uncompressed)

### D6c — Line Movement aggregates (the third D6 component in the sweep)
- Ref: `eddieglush/line-movement-how-much-betting-lines-move-11-7m`
- License: CC BY 4.0
- Zip size: 2,140 bytes
- GCS: `gs://concrete-crow-445205-m4-mlb-data/Kaggle/eddieglush_line-movement-how-much-betting-lines-move-11-7m/line-movement-how-much-betting-lines-move-11-7m.zip`
- Verified remote size: 2,140 bytes (2026-11-11T08:33:02Z)
- Contents (3 files): betbetter_distance_to_close.csv (1,659),
  betbetter_line_movement_h2h.csv (646),
  betbetter_line_movement_points.csv (1,223)
- Note: at 2,140 bytes zipped / 3,528 bytes total, this ref holds small
  aggregate tables only — not the raw 11.7M snapshots themselves.

---

## Failures / deviations encountered

1. gsutil upload path unusable from this VM (stalls through the egress
   proxy; no error emitted, no objects landed). Resolved by switching to
   `gcloud storage cp`; all uploads then succeeded. No data loss — the
   killed gsutil attempt had written nothing (recursive bucket listing
   after the switch showed no partial or temporary objects under Kaggle/).
2. Legacy kaggle.json Basic-auth failed on the smart-quoted username
   secret (see credential check). Resolved by using the KGAT Bearer-token
   route, which is also Kaggle's current scheme.
3. The sweep's D1 size ("~2.98 GB") is the uncompressed size, not the
   download size; actual zip is 541,564,314 bytes, matching Kaggle's own
   listing metadata exactly. No action needed — recorded here so nobody
   goes looking for a missing 2.4 GB.

Refs were resolved unambiguously via the unauthenticated listing API
(`datasets/list?user=<owner>`) with the declared Beezy Research
User-Agent before any download; no ref was guessed.
