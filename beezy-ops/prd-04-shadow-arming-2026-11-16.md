# PRD-04 shadow arming record (Nov 16, 2026)

Luc authorized starting the 7-day shadow ("Do what you recommend for all", Nov 16, 2026 00:25 CT). Armed end to end the same night. Governing spec: prd-04-build-spec-2026-11-15.md (R2+R3 adopted configuration).

## Shadow start and read dates

- **Shadow start: Mon Nov 16, 2026, 00:36 CT** (first banked shadow record 00:36:14 CT, NFL tape).
- **Day-8 CLV read / cutover judgment: Nov 24, 2026** (start + 8 days).
- **Day-30 sustaining read: Dec 16, 2026** (start + 30 days).
- Opener proof runs on its own clock (14 days, >= 150 sightings across >= 14 dates, per spec).

## What was changed (and only this)

1. **Image built from clean main**: Cloud Build f4e29364-01d4-4364-80e2-0594151f6a58, SUCCESS, from a clean worktree at origin/main 7a1ce1b4 (~/workspace/prd04-arm-wt; PRD-04 targeted tests 36/36 in that tree before the build). Image: `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:prd04-shadow-20261116` (digest sha256:0a15fb5835e25c5701792b0cb06d4d25e98df91a0f6221ffa883e9ba3204639b). The `mlb-betting-feeds:latest` tag was NOT moved, so no other feeds job changes what it runs.
   - Why an image build was needed at all: both pipeline jobs were still on a Nov 11-era image (digest baa92ceb, jobs last updated 2026-11-11) that predates every PRD-04 slice. Setting the flag without deploying the merged code would have armed nothing.
2. **daily-projections**: image updated to the new tag, nothing else. All env preserved, including NHL_TRAINED_PROPS=1 and the NFL_* vars. This job's board assembly carries slice 1's unified blend table and slice 2/4's stamps (p_sharp_ref, weighted consensus, c=0 control fields) that the shadow gate prices from; without it the fail-closed sharp check would have failed every row for a missing reference and the week would have been wasted.
3. **props-model-picks**: image updated to the new tag, plus `PRD04_SHADOW=1` added via --update-env-vars (BEEZY_BOT_URL, GCP_PROJECT, GCP_REGION and all secrets untouched). NHL_TRAINED_PROPS was NOT added here (see open item below).
4. **Opener runner provisioned**: `deploy/setup_prd04_opener_shadow.sh` run with IMAGE=<new tag>: job `prd04-opener-shadow` (PRD04_SHADOW=1 in its own env; no DB URL, no webhooks by design) + scheduler `prd04-opener-shadow-10m` ENABLED, `*/10 * * * *` America/Chicago.

No other production changes. The Cloud Run web service was not redeployed (it does not run the officials pipeline).

## Shadow containment (verified in code before arming)

- In `ev/model_picks.py::run()`, the live selection `picks = select(payload, now)` completes BEFORE the shadow block; the block receives the board payload, never the picks. `log_picks` / `post_official` consume only the live picks. Both shadow calls sit in try/except that logs a warning and cannot fail the live pass, and the heartbeat keep-list excludes the prd04 keys, so the heartbeat file is unchanged in shape.
- `ev/prd04_officials.py`: `log_shadow` writes only to `PRD04Shadow/{day}/{sport}.json` (append-merge, first sighting wins) and never raises. `shadow_enabled()` is a pure env read.
- `ev/prd04_openers.py`: writes only to `PRD04Openers/{day}/{sport}.json`; `run_opener_pass` never raises; the runner's main imports no ledger/Discord write path and exits "disabled" unless the flag is on.
- No path was found where PRD04_SHADOW alters live Daily Card outputs.

## Verification (observed, not inferred)

- daily-projections execution `daily-projections-rkmxr` (00:32-00:35 CT): success on the new image.
- props-model-picks execution `props-model-picks-qs2s2` (00:34-00:36 CT): success. First shadow tapes banked at 00:36 CT:
  - PRD04Shadow/2026-11-16/: nba.json 21 records, nhl.json 6, nfl.json 3 (30 total; would-be officials 0 in this first overnight pass).
  - NBA verdict mix shows the gate discriminating, not blanket-failing: sharp_status pass 16 / fail 2 / missing 3; Tier 1 rows 7, Tier 3 rows 14; fail reasons are the adopted ones (tier_3_blocked 14, score_below_floor_40 7, market_ev_out_of_band 5, model_edge_below_min 3, sharp_check_fail 2, n_books<4 2, blend_ev_out_of_band 2, sharp_check_missing 1).
- Opener tapes banked: PRD04Openers/2026-11-16/ nba.json 5 records (CONTROL cohort rows present, per the c=0 control design), nhl.json 3, nfl.json 0 (NFL windows are Wed/Sun; the file exists with state). Dedicated runner execution `prd04-opener-shadow-8tldt` succeeded and re-wrote the NBA tape at 00:37:56 CT inside the NBA wave-1 window (22:30-01:30 CT), proving the runner itself runs flag-on.
- Live pipeline after arming (heartbeat 06:36Z): NFL selected 3, NBA selected 21 / logged 13, NHL selected 6 / logged 6, all status ok. Pre-arming baseline (05:40Z, old code): NBA selected 12 / logged 10, NFL selected 1, officials 0 both runs (overnight). Live selection, logging, and posting behave as before; the count differences are the new day's board, not the flag (the flag cannot reach selection, per the code path above).
- Natural cadence continues underneath: daily-projections :25/:55 CT, props-model-picks hourly :40 UTC, opener runner every 10 min CT.

## Deliberately left undone

- **NHL_TRAINED_PROPS env reconciliation (open cutover item).** Still set on daily-projections only, absent on props-model-picks. The variable is read only by the shadow gate's `tier2_floor()` (via DP.trained_enabled() in the picks process), so it cannot touch the live card either way; but setting it on props-model-picks would drop the shadow Tier 2 floor from 48 to 42 and change the adopted baseline the shadow week is measured against. Slice 3's step-0 record reserves the reconciliation as Luc's ops call at cutover, so it was left exactly as found. The SOG/saves shadow verdicts this week are therefore measured at floor 48.
