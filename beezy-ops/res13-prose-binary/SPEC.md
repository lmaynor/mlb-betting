# RES-13 grading harness — build spec

Implements the pre-registration at `~/workspace/beezy/prose-binary-test-prereg-2026-11-18.md`. READ IT FIRST. The bars, population, classifier, and rules in it are fixed; this spec only describes code structure. If anything here conflicts with the pre-registration, the pre-registration wins and you flag the conflict in your report.

## Environment
- Workdir: `~/workspace/beezy/res13-prose-binary/` (all code + artifacts land here).
- Interpreter for everything: `~/workspace/.minutes-venv/bin/python` (pandas, numpy, scipy, google-cloud-storage present).
- Repo checkout to import the Decisions machinery from: `~/workspace/mlb-betting-fixes` (add its root to sys.path). Import `ev.decisions_availability.build_status_input`, `ev.decisions_availability.build_status_questions`, `ev.decisions_client.DecisionsClient`. DO NOT modify any repo file. If an import pulls in something unavailable, copy the minimal needed logic into the harness and note it.
- Data (local copies in `./data/`): `player_boxscores_master.csv`, `games_master.csv`, `players_xwalk.csv`, `rotowire_parsed/{rotowire_id}.jsonl` (258 files).
- GCS (officials only): bucket `concrete-crow-445205-m4-mlb-data`, prefix `NBA/injuries/official/`. Env for the storage client: `GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4`, `GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json`.
- Decisions API key: the RUNNER (not you) exports `GEMINI_API_KEY` into the environment before invoking classify steps. Your code reads it from env via the client; never print it, never write it anywhere. Classification code must run fully offline in tests (stub client).

## Modules to build

### 1. `common.py`
- `norm_name(s)`: lowercase, strip accents (NFKD→ascii), remove `.` and `'`, hyphens→space, drop suffix tokens (jr, sr, ii, iii, iv), collapse whitespace. (Must match: all 258 archive names match box-score names under it — test this.)
- `KEYWORDS`: the exact pre-reg §2 list: questionable, doubtful, probable, will play, will not play, ruled out, out for, sidelined, available, expected to, set to, likely to, game-time, game time, sit, rest, return, cleared, inactive, uncertain, miss.
- `is_availability_relevant(headline, body)`: any keyword substring in lowercased headline+" "+body.
- `minutes_to_float(x)`: box-score minutes arrive as strings like "13:06" or numbers or NaN → float minutes (mm:ss → mm + ss/60); NaN → 0.0 for DNP rows.

### 2. `build_frame.py` → `frame_primary.csv`, `frame_secondary_counts.json`
- Load box scores (columns: game_id, season_type, date, team_abbr, name, player_id, played, starter, minutes, points, field_goals_attempted, free_throws_attempted, assists, …). Regular season only (`season_type` contains "Regular"), dates 2021-10-19..2026-11-11.
- Archive players: distinct `player` names across `data/rotowire_parsed/*.jsonl` (name from the records; rotowire_id from the filename).
- Player-games = box-score rows for archive players (join on norm_name).
- Team game sequence: from games_master (or distinct team-date in box scores) — for "played previous team game": the player's row in his team's immediately preceding regular-season game (by date) has played == True. (First game of the window for a player: no previous game → excluded from primary, noted.)
- Prose windows: per player, load all records (published_date, headline, body, file order index). Availability-relevant items only. Primary window [g−2, g−1]; the classified item = max published_date, ties → highest file-order index.
- `frame_primary.csv` columns: player, rotowire_id, game_id, game_date, team_abbr, opponent_abbr (derive from games_master home/away), matchup string ("AWAY@HOME"), item_date, item_headline, item_body, n_items_window.
- Secondary frame ([g−2, g], all flagged player-games, no new-risk restriction): write ONLY aggregate counts + realized sit rate to `frame_secondary_counts.json` (descriptive per pre-reg; do not classify).
- Also write `frame_stats.json`: counts at each funnel step (archive player-games, flagged, new-risk primary, per-season breakdown).

### 3. `officials.py` → `officials.parquet`
- Stream-list all blobs under `NBA/injuries/official/` matching `report_*.csv` (skip `raw_*.pdf` and `_capture/`), download as text with a thread pool (16 workers), parse CSV, keep rows whose norm_name(player) is an archive player. Columns kept: report_ts_et (parse to tz-aware ET), game_date, player, team, status, reason.
- Cache: if `officials.parquet` exists, load instead of re-downloading (flag `--refresh` to force).
- Write `officials_stats.json`: files read, rows kept, date range, statuses distribution.

### 4. `classify.py` → `answers.jsonl` (cache), resumable
- For each frame row: build the DEC-02 input via `build_status_input({player, team, matchup, game_date, blurb_text: headline + " " + body})` — check the repo function's expected keys and use them exactly; `designation_at_decision` is NOT known at prose time in this design: pass empty string (the pre-reg's classifier sees prose + context only). Questions via `build_status_questions(item)`.
- Call `DecisionsClient().call(input_text, questions)`; extract the choice distribution via `DecisionsClient.probabilities(answer)`; record {frame_key (player|game_id), p_sit = probs["scratched_out"], probs full, abstained: bool, raw_status: ok/abstain/error}.
- Cache keyed by sha256 of the input text in `answers.jsonl` (append; skip already-cached frame keys). Thread pool 12 workers. Progress printed every 200. Errors: retry once after 5s, then record abstained with reason.
- `--phase2` mode: reads `true_positives.json` (written by grade.py) listing (player, game_id) pairs; classifies ALL availability-relevant items in those player-games' [g−2, g−1] windows into `answers_items.jsonl` keyed by sha256(input) with the item date attached.

### 5. `grade.py` → `results.json`, `true_positives.json`, `grade_summary.md`
Implements pre-reg §§4–6 exactly.
- Join frame + answers (P_sit) + outcomes from box scores (played, minutes, points, FGA, FTA, AST, starter) + officials.
- Sit truth: played != True. Final official status: among officials rows with game_date == g and player match, the row with max report_ts_et ≤ g 23:59 ET. First-Out ts: min report_ts_et with status == "Out" for that game_date+player.
- Climatology: realized sit rate over the classified primary population (excluding abstentions).
- Claim (a): precision, recall at P_sit ≥ 0.50 (plus descriptive operating point at 0.80); log-loss of P_sit (clip P to [1e-6, 1−1e-6]) vs climatology log-loss; paired per-case LL difference (climatology − model, positive = model better); CR1 cluster-robust one-sided t-test clustered by game_date (implement: cluster sums of the paired diff, variance = G/(G−1) · Σ(cluster_sum − mean·n_g)²… use the standard CR1 estimator as in Arm T's grade_t — if `nba/minutes_restriction/grade_t.py` exposes a reusable paired test, import and reuse it; else implement and unit-test against a hand-computed case). Verdict per pre-reg §4 bars (sample floors, precision ≥ rate + 0.15, recall ≥ 0.25, LL gain ≥ 0.010 with p < 0.05; KILL conditions as written).
- Abstention rate > 33.9% → all claims UNMEASURABLE (still report the descriptive numbers, flagged).
- Claim (b): true positives = sit calls with realized sit. Signal date from phase-2 item answers (earliest item date with P_sit ≥ 0.50; fallback = primary item date). Lead_days = date(first-Out ts, ET) − signal date. If a true positive has NO official Out row for the game (sat without ever being listed Out — happens with late scratches/rest), count separately as "no official Out edition" and exclude from lead stats (report the count). PASS/KILL/FAIL per §5. Also list the market-half as UNMEASURABLE unless you find ≥ 20 in-window games with OddsAccum coverage — DO NOT build the OddsAccum join in this pass; report the overlap count only if trivially derivable, else mark "not attempted; see memo". (Coordinator decides separately.)
- Claim (c): confirmed sits = primary-population games' archive players with final official status Out AND realized DNP (note: the sitter need not be in the classified frame — use ALL archive-player confirmed sits in games covered by the window; the early-flagged subset = those whose player-game was a true-positive sit call with lead ≥ 1). Absorbers per sit: teammates (same team, same game) who played, with trailing-8-played-games baseline minutes ≥ 15.0, top 3 by baseline minutes. Baselines: mean over the player's last 8 PLAYED games before g (minutes, points, FGA, FTA, AST). Deltas: realized − baseline for minutes and points; usage proxy per 36: (FGA + 0.44·FTA + AST) / minutes · 36 (guard minutes = 0). Cluster-robust (game-date) 95% CIs for pooled mean deltas on the early-flagged set; same deltas on all confirmed sits (selection check). Verdict per §6 (sample floor ≥ 100 absorber-observations on the early-flagged set; price half reported as UNMEASURABLE-not-attempted in this pass).
- `results.json` must carry every number the memo will cite, with n's.

### 6. Tests (`tests/`)
- norm_name matches all 258 archive names to box-score names.
- Keyword filter: hand cases (a recap with no availability content → False; "expected to sit" → True).
- minutes_to_float: "13:06" → 13.1, 0 → 0.0, NaN → 0.0.
- CR1 paired t: hand-computed small case (construct 3 clusters with known diffs; assert the t statistic to 3 decimals against your hand calculation shown in a comment).
- Frame builder on a tiny synthetic slice (write a fixture: 2 players, 3 games) asserting window selection picks the freshest item and new-risk excludes a continuing absence.
- grade.py verdict logic: synthetic results frames that trip PASS, KILL (negative LL gain), and UNMEASURABLE (abstention) paths.

## Fences
Analysis only. No repo edits, no deploys, no schedulers, no GCS writes (reads only). No key material in any file or log. If the Decisions client cannot be imported from the checkout, say so in your report rather than vendoring silently.

## Report back
Files written, test results (your own run), frame funnel counts, officials stats, and any spec/pre-reg conflict you hit. Do NOT run classify.py against the live API (the coordinator runs it with the key); your tests must pass with a stub.

## Amendment patch (Nov 18, 2026, coordinator-directed; pre-reg Amendment 1)

The masters' `date` is the UTC date of tip: 75.3% of matched in-window games have
ET date = master date − 1 (measured; mapping in data/game_et_dates.csv, built from
the official reports' own game_date/matchup/game_time_et with a 6-team abbreviation
crosswalk GSW→GS, NOP→NO, NYK→NY, PHX→PHO, SAS→SA). Patch the harness:

1. build_frame.py: read data/game_et_dates.csv (game_id → et_date, master_date).
   Frame `game_date` := et_date. Team schedule order and previous-team-game use
   (et_date, master_date, game_id). Prose window = [et_date−2, et_date−1]. Window
   filter on et_date in [2021-10-19, 2026-11-11]. Keep a `master_date` column.
2. grade.py: officials are already keyed by ET game_date, so once the frame
   carries ET dates the joins align — verify, don't restructure. Claim (c): map
   every box row's game to (et_date, master_date, game_id) order key via
   game_et_dates.csv; the confirmed-sit window filter uses et_date in
   [WINDOW_START, WINDOW_END]; baseline history ordering and the "before g" cut
   use the order key (strictly smaller key = before), replacing date-string
   comparisons.
3. Tests: add a fixture test that a game with master_date 2021-10-22 /
   et_date 2021-10-21 gets frame game_date 2021-10-21 and a [10-19, 10-20] window;
   keep all existing tests green.
