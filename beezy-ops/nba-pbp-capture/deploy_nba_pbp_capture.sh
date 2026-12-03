#!/usr/bin/env bash
# deploy_nba_pbp_capture.sh -- one-command deploy for the BNK-25 NBA
# play-by-play nightly capture (OPS-41): build the dedicated image, then
# provision the Cloud Run Job + Cloud Scheduler trigger.
#
# Follows deploy/setup_nba_injury_bank.sh (the closest existing banker job):
# same service accounts (mlb-betting-sa runs the job, scheduler-invoker fires
# it and must hold run.invoker ON THE JOB), bucket injected from the
# mlb-gcs-bucket secret as MLB_GCS_BUCKET, idempotent create-or-update.
#
# The job runs `python capture_nightly.py` (no args): banks yesterday's
# Eastern-date completed games into gs://<bucket>/NBA/pbp/espn/2026-27/
# (raw/<YYYYMMDD>/<event_id>.json + rebuilt games.jsonl / plays.jsonl +
# capture_log.jsonl). Idempotent: banked games are skipped on re-run, and the
# entrypoint exits 1 when an expected game fails to bank, so a short night
# shows up as a failed execution.
#
# Cadence: daily 04:30 America/Chicago (the window the retired VM cron used,
# roughly 04:15-05:00 CT); the scheduler time zone is set explicitly so the
# local hour does not drift across DST the way a fixed UTC cron would.
#
# Usage:
#   PROJECT_ID=concrete-crow-445205-m4 ./deploy_nba_pbp_capture.sh
#   SKIP_BUILD=1 PROJECT_ID=concrete-crow-445205-m4 ./deploy_nba_pbp_capture.sh
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID env var}"
REGION="us-central1"
SERVICE_NAME="mlb-betting"
JOB_NAME="nba-pbp-capture"
IMAGE="${IMAGE:-gcr.io/${PROJECT_ID}/nba-pbp-capture}"
SA_EMAIL="${SERVICE_NAME}-sa@${PROJECT_ID}.iam.gserviceaccount.com"
SCHED_SA="scheduler-invoker@${PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULE="${NBA_PBP_SCHEDULE:-30 4 * * *}"
SCHED_TZ="America/Chicago"
JOB_RUN_URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB_NAME}:run"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== NBA play-by-play capture (BNK-25 / OPS-41) deploy ==="
echo "Project : $PROJECT_ID"
echo "Job     : $JOB_NAME"
echo "Image   : $IMAGE"
echo "SA      : $SA_EMAIL"
echo ""

gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" --quiet >/dev/null \
  || { echo "ERROR: $SA_EMAIL not found."; exit 1; }

if [ "${SKIP_BUILD:-0}" != "1" ]; then
  echo "Building image from $SCRIPT_DIR ..."
  gcloud builds submit "$SCRIPT_DIR" --project="$PROJECT_ID" --tag="$IMAGE" --quiet
fi
gcloud container images describe "$IMAGE" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 \
  || { echo "ERROR: $IMAGE not found. Build it first (run without SKIP_BUILD=1)."; exit 1; }

JOB_FLAGS=(
  --image="$IMAGE"
  --region="$REGION"
  --project="$PROJECT_ID"
  --service-account="$SA_EMAIL"
  --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"
  --set-env-vars="PBP_STORE=gcs,PBP_GCS_PREFIX=NBA/pbp/espn/2026-27,GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION}"
  --command="python"
  --args="capture_nightly.py"
  --memory=4Gi
  --cpu=1
  --task-timeout=1800
  --max-retries=1
  --quiet
)

if gcloud run jobs describe "$JOB_NAME" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
  echo "Job exists -- updating..."
  gcloud run jobs update "$JOB_NAME" "${JOB_FLAGS[@]}"
else
  echo "Job not found -- creating..."
  gcloud run jobs create "$JOB_NAME" "${JOB_FLAGS[@]}"
fi

SCHED_FLAGS=(
  --location="$REGION"
  --schedule="$SCHEDULE"
  --time-zone="$SCHED_TZ"
  --uri="$JOB_RUN_URI"
  --http-method=POST
  --oauth-service-account-email="$SCHED_SA"
  --oauth-token-scope="https://www.googleapis.com/auth/cloud-platform"
  --attempt-deadline=320s
  --project="$PROJECT_ID"
)

# scheduler-invoker must hold run.invoker ON THE JOB or every firing is
# PERMISSION_DENIED. Idempotent.
gcloud run jobs add-iam-policy-binding "$JOB_NAME" --region="$REGION" --project="$PROJECT_ID" \
  --member="serviceAccount:${SCHED_SA}" --role="roles/run.invoker" --quiet >/dev/null
if gcloud scheduler jobs describe "$JOB_NAME" --location="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
  echo "Scheduler exists -- updating..."
  gcloud scheduler jobs update http "$JOB_NAME" "${SCHED_FLAGS[@]}"
else
  echo "Scheduler not found -- creating..."
  gcloud scheduler jobs create http "$JOB_NAME" "${SCHED_FLAGS[@]}"
fi

echo ""
echo "Done. Verify with:"
echo "  gcloud run jobs executions list --job=$JOB_NAME --region=$REGION --project=$PROJECT_ID"
echo "  gcloud storage ls gs://concrete-crow-445205-m4-mlb-data/NBA/pbp/espn/2026-27/"
echo "Run once now (a specific date, e.g. last night):"
echo "  gcloud run jobs execute $JOB_NAME --region=$REGION --project=$PROJECT_ID --wait --args=capture_nightly.py,20261202"
