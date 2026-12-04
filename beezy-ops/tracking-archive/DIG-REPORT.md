# DIG-01 — Research/Quant Data Recovery, Tracking Archive Pull, and First Feature Test

Built Dec 1, 2026 (evening, CT) at the owner's direction ("Dig it back up and test in the models. We're looking for advanced quant").
Method note: every inventory line below was verified on disk or in the bucket during this lane, not taken from memory. Where a prior inventory (Nov 27) and tonight's check disagree, tonight's check is what is reported.

---

## PART 3 FIRST (the verdict the owner asked for)

**Question:** does nearest-defender distance at the shot, computed from the Game Pulse tracking archive, improve shot make-probability prediction over the zone-only prior our spatial layer (T4) uses today?

**Answer: No measurable improvement. The tracking features do NOT earn a place in the spatial layer on this evidence.**

- Sample: 93 games from the archive (of a 97-game every-7th sample; 4 sampled games had no usable stats/tracking pair in the archive), Jan 25 – Jun 3, 2026, regular season + playoffs.
- Shots: 16,703 field-goal attempts taken from the archive's own play-by-play feed (deduplicated by action id). 13,756 (82.4%) matched to a tracking frame within ±2.0 s of game clock in the same period with the shooter and at least 4 opponents located — that match rate is the join quality.
- Split: out-of-time by game date — train 61 games (through Mar 25, 2026), test 32 games.
- Zone-only baseline (make% by shot zone: rim / short mid / long mid / three, smoothed; fit on train): test log loss **0.6690**, calibration slope **0.959**, Brier 0.2380 (n = 4,873 matched test shots; on all 5,663 test shots: 0.6682 / 0.967).
- Zone + defender distance (logistic regression, zone + distance + distance² + distance×three): test log loss **0.6680**, calibration slope **0.890**, Brier 0.2375.
- The log-loss gain is 0.0009 with a paired standard error of 0.0009 — a one-sigma effect, indistinguishable from zero — and the calibration slope moved AWAY from 1.0 (0.96 → 0.89).
- Why so weak, honestly: the distance signal points the right way (make% rises from ~0.41 inside 2 ft to ~0.51 at 4–6 ft) but is noisy and non-monotone beyond 6 ft, where an implausibly large share of shots land. The feed is 5 Hz and entertainment-grade; play-by-play clocks are whole seconds; we match the event clock, not the true release instant. At this fidelity the geometry is real but too blurred to price shots better than zone alone.
- The feed's own shot-companion features (pressure score, feed expected FG%) were NOT found in any sampled game's raw companion feed (the companion programs present are lineups, on-court, and player-stats streams). If they exist, they are in a minority of games; the full-archive scan is listed under "untested" below.
- What this does not kill: the archive remains the only source we hold that can answer geometry questions at all (catch spacing, help positioning, rebound positioning). It is banked and mirrored (Part 2). A future test with release-instant detection (ball-trajectory peak instead of event clock) would be a different, sharper instrument; tonight's test does not support building it ahead of the scheduled model work.

---

## PART 1 — THE DIG: what the owner provided, where it lives, what consumes it

### Local stores

| Dataset | Where | Provenance / coverage | Join keys | Consumed today? |
|---|---|---|---|---|
| **shufinskiy/nba_data bundle (full)** | `~/workspace/beezy/live-sniper-signals/nba/data/raw/shufinskiy/` (~2.44 GB, downloaded Nov 29, 2026) | Adopted in the Nov 27 data eval at the owner's direction. All 7 datasets, RS + playoffs: nbastatsv3 1996–2025, nbastats v2 1996–2024, cdnnba 2020–2025, datanba 2016–2024, pbpstats 2000–2024, **shotdetail 1996–2025**, **matchups 2017–2025** | NBA stats `GAME_ID` / `PLAYER_ID` (personId) — native to our archive | **Partially.** nbastatsv3 was built into the events/possessions archive (below). **shotdetail and matchups were downloaded and never consumed by any model build** — the only file referencing matchups in the tree is the downloader script itself. cdnnba/datanba/pbpstats/nbastats unused beyond the build's crosschecks. |
| **NBA live-port training archive** | `~/workspace/beezy/live-sniper-signals/nba/data/` | Built Nov 29, 2026 from the bundle above + hoopR crosscheck. 5,255 core games (2022-23 → 2025-26) + 286-game 2026-27 holdout; 2,594,446 events; 1,045,567 possessions; games.parquet totals 5,541 games | game_id (NBA), person_id | **Yes — the backbone.** Source of DUCK-01's tables and the Dec 2–4 engine build. |
| Player impact priors | same dir, `player_impact_priors.parquet` (5,734 rows) | Built Nov 29 from the archive | person_id | Yes — wp_model.py and the executor's WP adapter read it. |
| Pre-tip fundamentals | same dir, `pretip_fundamentals.parquet` (10,510 rows) | Built Nov 29 | game_id | Yes — wp_model.py / equivalence checks. |
| Box-score master (official minutes + assists) | `~/workspace/beezy/nba05-work/player_boxscores_master.csv` (320,839 player-games) | Program-built master; the file DUCK-02 was pointed at tonight | game_id, player_id | Yes — Stage-1 patch residuals; DUCK-02's primary exposure source as of tonight. |
| Uploads (`~/workspace/user/files`, `media_library`, `~/workspace/browser_downloads`) | — | Personal documents and photos only; browser_downloads empty | — | **No research datasets were ever handed over as file uploads.** Everything quant arrived as sources the owner named (repos, archives, sweeps) and the program fetched. |
| `~/workspace/beezy/argon-evidence/` | — | **Does not exist.** Nothing is banked there. | — | — |
| Research notes (sports) | `~/workspace/research_notes/` | Dec 1 PBP latency shootouts (reports + measured data), Nov 17 SportsLeader export test (downloads/ours dirs) | — | Analysis artifacts; the Fox/CBS latency data already fed the feed decision. |

### Cloud bucket — gs://concrete-crow-445205-m4-mlb-data/ (walked in full tonight)

| Dataset | Prefix | Coverage / size | Consumed today? |
|---|---|---|---|
| hoopR/ESPN NBA mirror | `NBA/hoopr/` (448 MB) | Box scores, PBP, schedules, 2019 → 2026-27 in progress; ESPN ids | Yes — outcome labels + the archive build's crosscheck. |
| SportsBlaze NBA masters | `NBA/` root CSVs (games, player/team boxscores, players_xwalk) | 2018-19 → 2025-26 (no 2026-27) | Labels for older lanes; superseded by hoopR for current season. |
| Shot charts (league files) | `NBA/shots/` (11.7 MB) | `league_{2019..2026}.json` stats.nba.com shotchartdetail + per-year parquet | **No** — redundant with local shotdetail (which is fuller); not read by the refit fits. |
| Legacy training set | `NBA/training/full_dataset_clean.parquet` (26.4 MB) | Pre-Nov-29 modeling era | No — superseded by the Nov 29 archive. |
| Injury archives | `NBA/injuries/official/` + `NBA/injuries/espn/` | Official PDF reports back to Oct 2021 (per-version); ESPN snapshots Oct 2026 → | Yes — availability lane (MOD-05); the engine build's T3 is its scheduled consumer in the refit program. |
| Minutes-restriction index | `NBA/minutes_restriction/arm_s_index/` | RotoWire-derived | Partially (ARM-S lane). |
| MOD-04 shadow output | `NBA/mod04_shadow/rebounds_latest.json` | Current | Yes (shadow). |
| News archives | `NBA/news/{nbcsports,rotowire}_archive/` | — | Reference only. |
| NBA raw schedules/players | `NBA/raw/` | schedule_{2019..2025}.json, players.json | Build inputs, historical. |
| **Season tracking aggregates** | `NBA/tracking/` | **NOT FOUND on tonight's re-check** — the Nov 27 inventory listed stats.nba.com season-aggregate tracking CSVs under this prefix; the bucket returns no objects there now. Either removed since Nov 27 or never landed in this bucket. The Game Pulse pull (Part 2) supersedes it for 2025-26 geometry. | — |
| Kaggle six (owner-directed sweep, banked Nov 11, 2026) | `Kaggle/` (563 MB, byte-verified Nov 11) | football odds movements 2018–2026; MLB sportsbook odds + results; UFC results + props; closing odds vs results (14 leagues); line movement (11.7M rows); market calibration dataset | Not by the NBA refit fits. The calibration/closing-odds sets are calibration-research material (see untested list). |
| Turnovers probe | `MOD04/turnovers_probe/` | Probe data for the Dec 3 read | Scheduled consumer (Dec 3). |
| SportsLeader export | `Research/sportsleader_export/` | Manifests + mlb/ banking | MLB-side; not NBA quant. |
| NBA_AI / NBA_Betting repos (owner-sent Dec 1) | GitHub only, nothing downloaded | Public hobby modeling code; no datasets, no tracking data | No — reference only (parent triage, Dec 1). |

**Dig headline:** the owner is right that a lot was provided. The two genuine "advanced quant" items in the pile are (1) the **defensive-matchups data (2017–2025), downloaded Nov 29 and never used by any model**, and (2) the **tracking archive**, which was assessed in November but never pulled until tonight. Shotdetail (every shot since 1996 with coordinates and official zones) is also on disk unused by the current fits — DUCK-01 derived its zones from play-by-play legacy coordinates instead.

---

## PART 2 — TRACKING ARCHIVE PULL

- Source: the author's own download host, linked from his post: `https://downloads.neilball.org/NBA-2025-26-Available-Tracking.zip` (Content-Length 5,170,096,251 bytes; Accept-Ranges supported; fetched with the declared Beezy Research user agent).
- **FULL PULL: COMPLETE.** Local file `~/workspace/beezy/tracking-archive/NBA-2025-26-Available-Tracking.zip` = **5,170,096,251 bytes** (exactly the origin's Content-Length), SHA-256 `2450b2fafb66698b39a89592c6ac3767c7ba0c3e4581b1a65042041e0f7ea0b0`. Integrity proven by a **full CRC pass over all 6,080 members: 0 failures** (5.25 GB uncompressed). The pull took three attempts (a single stream ran at ~0.24 MB/s and was replaced by a 16-way segmented download; a mid-run service restart killed it once and five short parts were re-fetched and re-verified before assembly — the CRC pass is the proof the assembled file is sound). **Mirrored to `gs://concrete-crow-445205-m4-mlb-data/Tracking/NBA-2025-26-Available-Tracking.zip`** (bucket listing confirms 5,170,096,251 bytes).
- Surgical extraction (done first, so verification and Part 3 did not wait on the full file): the ZIP64 central directory was read from a range-fetched tail (6,080 members). 486 members were range-extracted: all top-level files (catalog.sqlite3, manifest.json, availability.json, SHA256SUMS.json, run_results.json, selection.json, README) plus a 97-game every-7th sample (tracking + raw companion/stats + coverage + metadata per game).
- Verification of the extraction: **485 of 486 members match the author's own published SHA256SUMS exactly; 0 mismatches** (one member is not listed in SHA256SUMS). Every extracted member also decompressed to exactly its directory-listed size (486/486).
- Archive contents (from the catalog + directory): **677 games** under `games/` (2026-01-19 → 2026-06-13 — the 2026 calendar portion of 2025-26 only, matching the post's footnote that the feed was switched on in 2026), **666 with normalized tracking files**; catalog.sqlite3 indexes 1,392 games total including preseason/unavailable entries. Per game: tracking.jsonl.gz (~30k frames at ~5 Hz; spot game 0022500015: 29,996 frames, ball observed in 21,368, game clocks spanning 0–720,000 ms per period as expected), raw positions/companion/stats feeds, coverage + metadata.
- Sample frame read confirms the documented schema: feet, midcourt origin, per-player xyz + on_court, ball xyz, period/game_clock_ms/shot_clock_ms, quality flags.
- Local landing: `~/workspace/beezy/tracking-archive/` (extracted sample under `extracted/`, feature build under `shot_features.parquet`).

---

## PART 3 — see the verdict at the top of this report.

Feature build provenance: shots and outcomes from the archive's own stats feed (`PlayByPlay#show`, deduplicated by action id; made = points scored on the action); zones from the feed's shot coordinates (rim ≤ 4 ft or layup/dunk subtype, short mid, long mid, three); defender distance = 2-D distance from the shooter to the nearest on-court opponent in the nearest tracking frame within ±2.0 s of game clock in the same period. Code: `part3.py` (feature build) and `eval.py` (test) in this directory. The 4 sampled games without features: 0022500644, 0022500732, 0022500806, 0022500652 (no usable stats/tracking pair in the archive).

---

## WHAT REMAINS UNTESTED (and what each item needs)

1. **Defensive matchups (local, 2017–2025, unused).** The strongest untested quant asset. Needs: a points-model harness test inside the MOD-03e points rebuild (Dec 5–8) — primary-defender identity and defender quality as features against the engine's player means, graded on the same holdout as the rebuild itself. No standalone lane needed; it should be a named input in that build's brief.
2. **Shotdetail as the canonical shot source (local, 1996–2025).** No test needed to justify: it carries official zones/distances and would replace DUCK-01's PBP-derived zone geometry in the T4 prior tables. A drop-in engineering swap for the engine build, verified by row counts against the events archive.
3. **Feed shot-companion features (pressure score / expected FG%).** Not present in any of the 97 sampled games' companion feeds. Needs: a full-archive scan of all 677 games' companion files once the full ZIP is local; if a subset carries them, a second test of the Part 3 shape on that subset.
4. **Kaggle market-calibration + closing-odds datasets (banked).** Calibration research for the price layer, not player models. Needs a defined study (e.g., closing-line calibration by league/market against our panel fairs) before any pull into the fits.
5. **Tracking geometry beyond shot defense** (rebound positioning, catch spacing, drive geometry). Tonight's null result at 5 Hz event-clock fidelity argues against investing ahead of the scheduled builds; revisit only with a release-instant/possession-segmentation instrument, as a post-Month-1 research item.
6. **NBA season tracking aggregates** (stats.nba.com): absent from the bucket on re-check; if the owner wants them back, they are a re-mirror job, not a download that exists today.
