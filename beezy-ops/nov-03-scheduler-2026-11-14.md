# NOV-03 merge + scheduler — Nov 14, 2026

Luc approved both follow-ups from the launch report ("Add the scheduler and merge #294"). Both are done and verified end to end. The study now runs unattended on merged code for the Nov 14-28 window.

## 1. PR #294 merged

- PR #294 "[NOV-03] Launch runner: resting paper maker placement + study bank (armed)" merged with a merge commit (no squash), read back via GitHub after the merge: state closed, merged = true.
- **Merge commit: `88d4eb9978c82ecd2468eebb1161170fd3712f5e`** — this is the new main head. Parents: main `682e5315` + PR head `7c4dba78829e`.
- Verification on the resulting main: the merged tree was reconstructed locally (base 682e5315 + branch, clean merge; `ev/novig/maker_study.py` md5 byte-identical to GitHub main's copy, `747d2519...`). Novig suites: **203 passed, 0 failed** (129 across maker/maker-launch/paper-orders/NBA/NHL/shadow-bank/exec/client + 74 across clv-gate/exec-gate/map/setup/shadow-job), py_compile clean on all four maker modules. No failures at all, so no pre-existing-vs-new split to report.

## 2. Job rolled to the merged-main image

- Cloud Build **`dc3692e6-4f34-4cce-a862-3103fd95ef9c`** SUCCESS from the merged tree (cloudbuild.yaml, `_IMAGE=gcr.io/concrete-crow-445205-m4/mlb-betting-feeds`, `_TAG=nov03-main-20261114`); image digest `sha256:5070b955b38337f6760618644fe219fd0f921e68e57986291ec9211fe0581438`. `:latest` untouched.
- Job `novig-maker-study` updated via the merged `deploy/setup_novig_maker.sh` (Admin API path, spec still inherited from the NBA paper executor): generation 2, image `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:nov03-main-20261114`, args unchanged (`-m ev.novig.maker_runner --max-runtime-sec 1500`).
- Image contents verified from the deployed image itself (one-off execution `novig-maker-study-c6p45` with an import probe, exit 0): **`STUDY_ARMED = True`**, `WINDOW = 2026-11-14 2026-11-28`, `ev.novig.maker_runner` and `ev.novig.maker_venue` import cleanly.

## 3. Scheduler created

- **Name:** `novig-maker-study-30m` (Cloud Scheduler, us-central1), state **ENABLED**.
- **Cron:** `0,30 * * * *`, timezone **America/Chicago**.
- **Offset choice:** the boards the runner reads republish on the :25/:55 CT cycle (daily-projections-30m; launch firing 1 found its fresh window right after the ~09:27 CT republication). Firing at :00/:30 puts each run **+5 minutes after each board mark**, inside the runner's freshness gate from the first poll instead of burning its early polls on stale boards.
- **Target:** HTTP POST `https://run.googleapis.com/v2/projects/concrete-crow-445205-m4/locations/us-central1/jobs/novig-maker-study:run`, OAuth token as `scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com`, attempt deadline 180s — the same shape as the existing Novig paper-executor triggers.
- **No end date.** Cloud Scheduler has no auto-stop here; the trigger will keep firing after the study window closes (the runner exits code 2 outside the window, so post-window firings are harmless no-ops, but **the scheduler should be disabled after Nov 28, 2026**).

## 4. IAM change

- The maker job had **no** invoker binding (empty policy) — the exact Nov 12 failure setup. Added, for this job only: `roles/run.invoker` → `serviceAccount:scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com` on `novig-maker-study`. Verified by read-back and by the firings below running as that identity. No other job's or scheduler's IAM was touched.

## 5. End-to-end verification (banked output, the standard)

- Baseline before: 10 objects in `Novig/maker_study/2026-11-14/` (the two branch-image firings).
- Forced firing **through the scheduler** (`gcloud scheduler jobs run`): execution `novig-maker-study-94n9g`, created 2026-11-14T19:47:10Z, **RUN BY scheduler-invoker@** (IAM path proven), completed **1/1 ✔**.
- Its run summary is banked in `Novig/maker_study/2026-11-14/20261114T201407Z-1-0002_6526079f.jsonl.gz`: start 19:48:44Z, end 20:14:07Z, **poll_count 37, bank_errors 0, paper_risk_killed false**, total_posted 0, total_cancelled 0. Zero new posts is the honest read for that Saturday-afternoon window (afternoon NHL already in play, NBA Tier-2 gates at ~T-60m of the 00:00Z games, NFL waits for Sunday); the firing's capture pass re-banked the Adrian Kempe PARTIAL quote state (fill 0.15 @ 0.535, cancel_reason reference_snapshot_stale), so cross-firing capture is working from the merged image.
- The first **natural** scheduled firing also happened on its own: execution `novig-maker-study-r9nwc` at 20:00:29Z (14:00 CT), run by scheduler-invoker, first bank chunk at 20:04:33Z. Bank total after: 13 objects.
- Paper only throughout; zero ParlayAPI credits (the runner reads published GCS snapshots); no other jobs or schedulers touched.

## Remaining

- Disable `novig-maker-study-30m` after **Nov 28, 2026** (window close). Nothing else pending on NOV-03; closes/markouts and settlements populate as scheduled firings run near game times.

Registry: WORKSTREAMS.md NOV rollup + NOV-03 row updated Nov 14, 2026.
