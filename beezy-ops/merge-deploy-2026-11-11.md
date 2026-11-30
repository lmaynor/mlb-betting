# Merge + Deploy — 2026-11-11 (Luc: "Merge and deploy all")

## Phase 1 — Merges (all six, merge-commit convention, matching #209/#210)

| PR | Title | Merge SHA on main |
|---|---|---|
| #211 | fix(deploy): setup script carries NHL_TRAINED_PROPS | `3b46e43bc03d4d68a1a27e098443b790aa59b48d` |
| #216 | NHL SOG stats-API backfill (PR-C) | `be48526948d91e78ec86a40e4ae29671cd31d131` |
| #215 | Argon D3/D4 officials trims + NFL serving gate | `2a5618f5888d14595c317b22953c1b17a8dce8f2` |
| #212 | fix(rfq): combo follow-up trade matching etc. | `75694794d0a17f51acc16333ba3f8b3dac12ee17` |
| #214 | feat(rfq): SGP correlation taxonomy | `e52092dfb39e95ce9b2447ab5b9e93e8bb41ad16` |
| #213 | feat(rfq): NCAA game-leg coverage via banked BettingPros | `d279acb7a22d822520446410d9b130627be0301e` |

- **ALL SIX MERGED.** Merge order used: #211 → #216 → #215 → #212 → #214 → #213. The feared RFQ-cluster textual conflict never materialized: after #212 merged, #214 read `mergeable_state = clean` and merged directly; #213 (after GitHub finished recomputing, ~1 min) also read `clean` and merged directly. No update_pull_request_branch, no conflict resolution needed anywhere.
- **Main HEAD after the six merges: `d279acb7a22d822520446410d9b130627be0301e`.** (Superseded by the CI fix merge below: current main HEAD is `4effadc9ec4edf38bee32fd998bc243a9704ecde`.)
- Sequencing note: the Phase 3 image was built from `e52092df` (five PRs) before #213's mergeability settled. #213 touches only the RFQ pricer (dormant system) + unprovisioned NCAAF banker deploy scripts, so the deployed image's behavior is identical to final main for everything that runs; #213's code joins the image at the next build. This is stated here rather than hidden.

## CI state (urgent follow-up, investigated before the deploy was relied on)

GitHub emailed four "Run failed: Build - main" notifications during the merge phase — for merge commits `3b46e43` (#211), `be48526` (#216), `2a5618f` (#215), `7569479` (#212). Diagnosis by local reproduction (the connector exposes no Actions-log tool):

- Full suite on final main `d279acb7` (tdvenv-soccer, same class as CI): **6 failed / 3,718 passed / 3 errors**.
- The same failing/erroring tests re-run on pre-merge main `3429be50` in the identical environment: **8 of 9 reproduce identically** — the known environment baseline (missing `google` module etc.): `test_admin_auth` malformed-bearer, `test_novig_shadow_bank` GCS roundtrip, 3× `test_parlay_budget`, 3× `test_monitor_ops` errors.
- **Exactly ONE new failure**, caused by #211 (the first merge — which is why all four emailed runs are red; each contains #211):
  `tests/test_props_signal_gates.py::test_projections_job_script_never_switches_the_trained_nhl_board_on_by_default` asserts the OLD default-off contract (`NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-}"`). #211 deliberately changed the script to default `:-1` with `NHL_TRAINED_PROPS=0` as the documented revert; #215 updated neighboring stale assertions but missed this one. Verified: the test PASSES at pre-#211 main and FAILS at final main on exactly that assertion.
- Disposition: test-only stale assertion, fixed in **PR #217** (https://github.com/lmaynor/mlb-betting/pull/217, test-only, `tests/test_props_signal_gates.py`, +10/−4): renamed the test to `test_projections_job_script_defaults_trained_nhl_board_on_deliberately` and asserted the new deliberate contract (`${NHL_TRAINED_PROPS:-1}` default, ENV_VARS always carries it, documented revert `NHL_TRAINED_PROPS=0`). `test_deploy_scripts_iam.py` already matched the #211 contract, no change needed. Verification: old test reproduced failing on main `d279acb7`; with the fix, `test_props_signal_gates.py` + `test_deploy_scripts_iam.py` + `test_kalshi_rfq.py` = **224 passed**. **PR #217 MERGED** under Luc's "merge and deploy all" umbrella (test-only, per the steer) — merge SHA `4effadc9ec4edf38bee32fd998bc243a9704ecde`, which is the current main HEAD. NO production-logic issue. The RFQ cluster caused no CI failures. Remaining CI red after #217 is the pre-existing environment baseline only.
- Honest sequencing disclosure: this CI follow-up reached me AFTER the Cloud Build and the 27-job roll had already executed (the original instruction said deploy; the CI instruction arrived mid-flight). The deploy proceeded on a main whose only new red test is a stale assertion about a script default — the deployed behavior itself (env read-back + board checks below) is verified correct, and the fix PR closes the CI gap. Stated plainly rather than re-sequenced after the fact.

## Phase 2 — SOG full backfill (from #216, new main e52092df) — COMPLETE

All three seasons complete and verified in production (`NHL/sog_backfill/{season}/{date}.jsonl`, bucket `concrete-crow-445205-m4-mlb-data`). No failures, no retries. Auth via in-memory `gcloud auth print-access-token` (never written/persisted), per the PR #216 sample pattern. Exactly 4 API requests/date on the `limit=-1` path (3,280 total incl. a 4-request smoke test on 2025-01-06).

| Season | Files | Nonempty / empty | Total rows | Identity failures |
|---|---|---|---|---|
| 2023-24 | 274 | 232 / 42 | 50,389 | 0 |
| 2024-25 | 273 | 224 / 49 | 50,320 (incl. 144 smoke rows) | 0 |
| 2025-26 | 273 | 211 / 62 | 50,182 | 0 |

- Verification was a full streaming read-back of every file: `shots + attempts_missed + attempts_blocked == attempts_total` and `toi_ev_sec + toi_pp_sec + toi_sh_sec == toi_total_sec` hold on all **150,891 rows**; zero null key fields; read-back counts match run logs exactly.
- Sample prefix `NHL/sog_backfill_sample/` untouched (still exactly the 7 PR-sample files); everything new went to the production prefix only.
- Framing correction: 2025-26 did NOT behave as an in-progress season — the API returned a complete season through 2026-06-14 (playoffs); its 62 empty files are ordinary off-days, same pattern as the other seasons.

## Phase 3 — Deploy

- Cloud Build: `1ea27050-82b0-4247-82d7-a3c5384edc42` — SUCCESS. Submitted from a fresh worktree of new main with `--substitutions=_IMAGE=gcr.io/concrete-crow-445205-m4/mlb-betting-feeds` (yaml default `mlb-betting` avoided, per the standing trap).
- Image: `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:latest` → digest `sha256:baa92cebb9472fe2bdad4ebe98156ffce04a20f480b42951e778a1df35555e57` (previous :latest was sha256:c635e7f2…, the Nov 10 build).
- Image-content verification (source-level, from the exact tree the build consumed): `ev/model_picks.py` — `PROPS_SIGNAL_ALLOWLIST` NBA = {threes, rebounds} (assists out), `NHL_TRAINED_SIGNAL = frozenset({"saves"})`; `ev/daily_projections.py` — NFL serving gate present (`is_hierarchical_nfl_row`, `live_served_rows`, `hier_rows_gated` at board assembly + read path); `ev/daily_card.py` — `CONFLUENCE_MIN_SCORE = 40` unchanged.
- Job roll: 27/27 SUCCESS (details below). `novig-shadow-nfl` excluded, pinned `:novig-shadow`. No `--set-env-vars` anywhere; `deploy/setup_daily_projections_job.sh` NOT run.
- #213 note: even when merged, the NCAAF banker deploy scripts stay UNPROVISIONED (separate step, Luc's call). Not provisioned here.

### Job roll result — 27/27 SUCCESS (image-only)
- Method proven on bb-live-cbb first: before/after full-spec diff showed ONLY the image change + system metadata; env identical. `gcloud run jobs update --image <digest>` only; no env flags anywhere.
- All 27 jobs (bb-live-cbb/nba/nfl/nhl, bp-live-nba/nfl/nhl, daily-projections, nba-espn-players, nba-hoopr-refresh, nba-injury-bank, ncaab-bank-bp, ncaab-bank-kalshi, ncaab-board, nhl-backfill, nhl-refresh-data, odds-bank-epl/nba/nhl/ucl game-lines, odds-bank-nba/nhl props, props-alerts-nba/nhl, props-grade-nba/nhl, props-model-picks) read back with image = `sha256:baa92ceb…`. `novig-shadow-nfl` untouched (still `:novig-shadow`, generation 1).

### daily-projections env read-back (after roll) — UNCHANGED, all as required
`NHL_TRAINED_PROPS=1` ✓, `NFL_ENGINE=hierarchical` ✓, `NFL_HIER_LAYERS=none` ✓, `NFL_HIER_WEATHER=0` ✓ (plus GCP_PROJECT/GCP_REGION and MLB_GCS_BUCKET via secret ref). With #215 merged, the NFL serving gate holds regardless of NFL_ENGINE — by design; env left as-is.

### First post-deploy execution + board checks
- Execution `daily-projections-88l6h`, triggered manually post-roll: **succeeded** (succeededCount=1, completed 15:07:04Z).
- Boards written by that execution (GCS `EVSweep/{sport}_props/projections_latest.json`, ts 2026-11-11T15:05:32Z NFL / 15:06:07Z NBA):
  - **NFL: 653 rows, ALL engine `empirical_ewm_v2` — zero hierarchical-engine rows served.** Circumstantial check on `hier_rows_gated`: the stat lives in the execution logs/board summary, not the served payload, so the count itself was not directly readable from GCS; the observable contract (no hier rows on the board) holds. Stats present are legacy-engine stats only.
  - **NBA: 1,318 rows, board live.**
  - **NHL: 1,076 board rows incl. 71 saves rows; trained file `trained_latest.json` carries 2,892 trained rows (saves 96) produced by the separate `nhl-trained-score` job** (not daily-projections; its post-roll refresh runs on its own schedule). Trained saves are present in the pipeline as required.
  - No row on any board carries an official flag in the served payloads at this snapshot (officials are computed downstream by props-model-picks / model_picks from these boards).
