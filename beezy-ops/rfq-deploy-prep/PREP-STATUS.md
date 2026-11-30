# RFQ recorder deploy prep — status (Nov 25, 2026, prep lane B)

Everything in Half 1 of the spec that does not need the fixed Kalshi key is staged and
verified. The moment Luc re-stores the key ID, Steps 2–4 execute with zero further prep.

Spec: `~/workspace/beezy/argon-rulings/RUL-20261125-rfq-widespread-spec-verbatim.md` (Half 1).
Background: `~/workspace/beezy/rfq-vm-egress-test-2026-11-25.md`.

## What is staged

| Piece | Where | State |
|---|---|---|
| PR #368 branch audit | this file, section A | DONE — branch matches its recorded state; 148 + 58 recorded tests reconcile exactly and pass in the pinned CI venv |
| Read-only guard verification | this file, section A | DONE — guard exists at the client layer with a proving test; no addition needed |
| Finalize defect fix | PR #368 branch, GitHub commit `774b674` (local `7a00c81`, trees identical) | DONE — Dockerfile COPY + packaging guard test; image rebuild still required (commands in section B) |
| Step 2 retest script | `step2_auth_retest.py` (this folder) | READY — fail-safe proven live: against today's still-corrupt key it refuses (length=1, exit 2, no Kalshi call) |
| Step 3 soak package | `step3_cloudrun_soak.md` (this folder) | READY, not executed (needs valid auth first) |
| VPS fallback runbook | `vps_fallback_runbook.md` (this folder) | READY — no purchase, no signup, no service account created |

## A. PR #368 audit detail

- PR #368 is OPEN and unmerged (correct per spec). GitHub head:
  `feat/rfq-recorder-tape-v2` @ `774b674` (was `5ac2258` before this lane's fix commit).
  The recorded local SHA `7c5ad52` differs because the connector snapshot flow mints its
  own SHAs; content was verified instead: the branch diff vs its base (`70c0818`, the
  PR #367 merge) is exactly the six tape-v2 files, and the PR body itself records the
  same test counts reproduced below.
- Tests, run in the CI-spec pinned venv (`~/workspace/mod04d-fix/ci-venv`,
  pandas 2.2.3 / pytest 9.1.1 / Python 3.12.3):
  - Recorded "148" = `tests/test_kalshi_rfq.py` 126 + `tests/test_rfq_tape_v2.py` 22 → **148 passed**.
  - Recorded "58" = `test_kalshi_rfq_replay.py` 28 + `test_kalshi_rfq_taker_replay.py` 7 +
    `test_kalshi_rfq_taker_window2_wiring.py` 6 + `test_rfq_nfl_unlocks_rul20261123.py` 5 +
    `test_rfq_prelock_rul20261123.py` 12 → **58 passed**.
  - Wider RFQ set also run: + `test_kalshi_client.py` 35 + `test_kalshi_exec_pipeline.py` 54
    → **295 passed, 0 failed** total. New packaging tests: 2 passed (24 with tape v2).
- Read-only hard lock (Spec Step 4 criterion): PRESENT, two layers.
  1. `RFQReadOnlyClient` (mlb/execution/kalshi/rfq_client.py) has no create/confirm/delete
     quote methods at all, and `KalshiClient.request()` raises on any non-GET for the
     production-readonly env BEFORE any network call.
  2. The proving test already exists in `tests/test_kalshi_rfq.py` (the read-only client
     test): asserts the quote methods are absent, asserts POST/PUT/DELETE raise, asserts
     the inherited order helper raises, and asserts only the one GET reached the session.
  Naming note: the repo's exception is `ProductionNotEnabled`; the spec calls it
  `ReadOnlyViolationError`. Same role, same behavior — flagged so nobody hunts for a
  missing class. No code was added for this item.

## B. The finalize fix and the image rebuild it requires

- Root cause: the root Dockerfile COPYs individual files out of `scripts/`; it copied
  `kalshi_rfq_daemon.py` but never `rfq_tape_finalize.py`, which the daemon imports at
  record-mode startup. On a full checkout the import resolves from the repo root, so only
  the image failed (warning-only, because the finalize is fire-and-forget).
- Fix (on the PR branch): one Dockerfile COPY line + `tests/test_rfq_image_packaging.py`,
  which asserts every `scripts.*` import of an in-image file has a matching COPY. The new
  test FAILS on the pre-fix Dockerfile and passes with the fix; the import itself was
  reproduced both ways against a simulated image layout (ModuleNotFoundError without the
  file, clean import with it). finalize_day's other dependencies (mlb_core, google-cloud-
  storage, pyarrow==17.0.0) are all already in the image.
- **The Docker image DOES need a rebuild** before any Cloud Run use (the running job still
  points at the pre-fix image, tag rfq-recorder-v2-20261124). Rebuild + retag (run from
  the checkout whose tree will be deployed; do this at Step 3/4 time, not before):
  ```bash
  cd ~/workspace/mlb-betting-rfq368   # or the post-merge main checkout
  ~/google-cloud-sdk/bin/gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_IMAGE=gcr.io/concrete-crow-445205-m4/mlb-betting,_TAG=rfq-recorder-v2-20261125fix \
    --project=concrete-crow-445205-m4 .
  ```
  Pure-local check build (no registry push): `docker build -t mlb-betting:rfq-recorder-v2-fix .`
  This lane did not rebuild or push any image.

## C. The day the key is fixed — exact ordered sequence

Prerequisite (Luc, Spec Step 1): re-store `kalshi-prod-api-key-id` with the correct
36-char ID (command in `~/workspace/beezy/rfq-vm-egress-test-2026-11-25.md`). Nothing
below starts until that read-back is 36 chars.

1. **Step 2 — authenticated retest** (~5 min):
   ```bash
   ~/workspace/mod04d-fix/ci-venv/bin/python ~/workspace/beezy/rfq-deploy-prep/step2_auth_retest.py
   ```
   Expect `PASS: 20/20 rounds clean`. Exit 2 = key still wrong (refused before any
   Kalshi call); exit 1 = a probe failed (stop, fix auth, do not touch placement).
2. **Step 3 — placement test**: rebuild the image per section B, then follow
   `step3_cloudrun_soak.md` exactly (separate soak job, soak tape prefix, 2-hour run,
   forced-restart drill at ~60 min, accounting table, verbatim decision checklist).
   Expected wrinkle, stated in the package: the as-configured recorder projects
   ~2.59M vCPU-s/month vs the 180,000 free tier, so trigger (a) will likely fire and send
   placement to the VPS — in that case follow `vps_fallback_runbook.md` (OVHcloud VPS-1
   $4.54/mo; Luc approves the purchase and the secret-access route; re-run Step 2 on the
   VPS before anything records).
3. **Step 4 — merge and deploy**: merge PR #368 (it stays open until Step 2 has passed —
   do not merge early), run the full suite in the pinned venv on the merged tree, point
   the winning host at the rebuilt image, deploy in record mode with
   `deploy/setup_kalshi_rfq_recorder.sh` (Cloud Run) or the runbook's systemd unit (VPS),
   and confirm the first heartbeat/tape rows land in storage within 120 s.
4. **Step 5 — 24-hour clean-banking clock** starts at the first banked run header;
   judged by banked rows only, per the spec's break list.

## Waiting on

- Luc: the Step 1 key-ID re-store (blocks everything), then later the VPS purchase +
  secret-access route decision (only if the Step 3 trigger fires).
- Nobody else. No deploys, scheduler changes, secret writes, or purchases were made by
  this lane; PR #368 remains open and unmerged.
