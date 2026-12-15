#!/usr/bin/env bash
# setup_gap_capture_banking.sh -- provision the ParlayAPI gap-capture Jobs + Schedulers (OPS-106).
#
# Banks the markets BestBook does not carry and ParlayAPI does, forward, in the DEC-08 pattern
# (raw-first, snapshots T-120 / T-30 / T-5, per-shape completeness gates): NBA player_minutes;
# NHL player_hits + player_penalty_minutes; NFL player_last_td,
# player_rush_tds, player_reception_tds. See nba/odds/gap_capture.py and
# scripts/bank_gap_markets.py.
#
# ENABLEMENT: the owner directed Dec 7, 2026 that every wired gap market is enabled (the 100k/mo
# pool is more than enough; no cost gate). The jobs therefore carry GAP_CAPTURE_ENABLED=1 in
# their env. NOT RUN by the PR that added it -- provisioning follows merge, per the house pattern.
# Idempotent (create-or-update jobs + schedulers), following deploy/setup_first_scorer_banking.sh.
#
# IMAGE: Cloud Run JOBs resolve their image tag at EVERY EXECUTION, so use the feeds image,
# never mlb-betting:latest. Rebuild from a clean checkout of origin/main with
# deploy/build_all_images.sh (SKIP_PROD=1) AFTER the PR is merged, then run this script.
#
# CREDIT BUDGETS (one shared 100k/mo pool; no new money, no cap changes):
#   NBA/NHL spend rides the existing per-sport accumulator caps (34.4k/mo each, pacing ~20k):
#   the ledger is shared per sport, so no env is set here, exactly as the DEC-08 NBA job does.
#   The NFL job MUST set ODDS_BANK_BUDGET_AMERICANFOOTBALL_NFL (default 2000 here): that
#   sport's accumulator-ledger default is 0 (manual probes only). The DEC-08 first-scorer NFL
#   job shares the same ledger with its own env view (500): when provisioning this script,
#   re-run deploy/setup_first_scorer_banking.sh with FIRST_SCORER_NFL_BUDGET=2000 so gap spend
#   cannot starve first-TD banking through the smaller per-job view.
#
# CADENCE: every 15 minutes (DEC-08 pattern); the runner buys only events inside a snapshot
# window, so most firings spend slate-discovery credits only. All times UTC in the scheduler;
# windows are computed from each event's commence_time.
#
# Usage:  PROJECT_ID=concrete-crow-445205-m4 ./deploy/setup_gap_capture_banking.sh
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID env var}"
REGION="us-central1"
SERVICE_NAME="mlb-betting"
IMAGE="${IMAGE:-gcr.io/${PROJECT_ID}/mlb-betting-feeds}"
SA_EMAIL="${SERVICE_NAME}-sa@${PROJECT_ID}.iam.gserviceaccount.com"
SCHED_SA="scheduler-invoker@${PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULE="${GAP_CAPTURE_SCHEDULE:-*/15 * * * *}"
NFL_BUDGET="${GAP_CAPTURE_NFL_BUDGET:-2000}"

echo "=== Gap-capture banking setup (OPS-106) ==="
echo "Project : $PROJECT_ID"
echo "Image   : $IMAGE"
echo ""

gcloud iam service-accounts describe "$SA_EMAIL" --quiet >/dev/null \
  || { echo "ERROR: $SA_EMAIL not found."; exit 1; }
gcloud container images describe "$IMAGE" --quiet >/dev/null 2>&1 \
  || { echo "ERROR: $IMAGE not found. Build it from merged main first (deploy/build_all_images.sh)."; exit 1; }

provision_job() {
  local job_name="$1" sport="$2" extra_env="$3"
  local job_flags=(
    --image="$IMAGE"
    --region="$REGION"
    --service-account="$SA_EMAIL"
    --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest,PARLAY_API_KEY=parlay-api-key:latest"
    --set-env-vars="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION},GAP_CAPTURE_ENABLED=1${extra_env}"
    --command="python"
    --args="scripts/bank_gap_markets.py"
    --args="--execute"
    --args="--sport"
    --args="${sport}"
    --memory=1Gi
    --cpu=1
    --task-timeout=900
    --max-retries=1
    --quiet
  )
  if gcloud run jobs describe "$job_name" --region="$REGION" --quiet >/dev/null 2>&1; then
    echo "Job exists -- updating: $job_name"
    gcloud run jobs update "$job_name" "${job_flags[@]}"
  else
    echo "Job not found -- creating: $job_name"
    gcloud run jobs create "$job_name" "${job_flags[@]}"
  fi
  # scheduler-invoker must hold run.invoker ON THE JOB or every firing is PERMISSION_DENIED. Idempotent.
  gcloud run jobs add-iam-policy-binding "$job_name" --region="$REGION" --project="$PROJECT_ID" \
    --member="serviceAccount:${SCHED_SA}" --role="roles/run.invoker" --quiet >/dev/null
  local uri="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${job_name}:run"
  local sched_flags=(
    --location="$REGION"
    --schedule="$SCHEDULE"
    --time-zone="Etc/UTC"
    --uri="$uri"
    --http-method=POST
    --oauth-service-account-email="$SCHED_SA"
    --oauth-token-scope="https://www.googleapis.com/auth/cloud-platform"
    --attempt-deadline=320s
    --project="$PROJECT_ID"
  )
  if gcloud scheduler jobs describe "$job_name" --location="$REGION" --quiet >/dev/null 2>&1; then
    echo "Scheduler exists -- updating: $job_name"
    gcloud scheduler jobs update http "$job_name" "${sched_flags[@]}"
  else
    echo "Scheduler not found -- creating: $job_name"
    gcloud scheduler jobs create http "$job_name" "${sched_flags[@]}"
  fi
}

provision_job "gap-capture-nba" "basketball_nba" ""
provision_job "gap-capture-nhl" "icehockey_nhl" ""
provision_job "gap-capture-nfl" "americanfootball_nfl" ",ODDS_BANK_BUDGET_AMERICANFOOTBALL_NFL=${NFL_BUDGET}"

echo ""
echo "Done. Verify with:"
echo "  gcloud run jobs executions list --job=gap-capture-nba --region=$REGION --project=$PROJECT_ID"
echo "  gsutil ls gs://<bucket>/GapCapture/basketball_nba/   # raw/ + summary_*.json + latest.json"
echo "  gsutil ls gs://<bucket>/GapCapture/icehockey_nhl/"
echo "  gsutil ls gs://<bucket>/GapCapture/americanfootball_nfl/"
echo "Reminder: re-run setup_first_scorer_banking.sh with FIRST_SCORER_NFL_BUDGET=${NFL_BUDGET}"
echo "so the DEC-08 NFL job's view of the shared NFL ledger matches this job's."
