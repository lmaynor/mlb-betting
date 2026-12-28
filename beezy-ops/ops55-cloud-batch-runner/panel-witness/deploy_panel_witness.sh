#!/usr/bin/env bash
# Deploy job-panel-witness-materialize (OPS-55). Builds the image,
# creates/updates the job with TAPE_PREFIX pointing at the staged
# golden-window tape rotations, and creates the scheduler PAUSED
# (OPS-50 caution pattern; the materialization is a refresh job and
# is executed on demand for the acceptance run).
set -euo pipefail
PROJECT=concrete-crow-445205-m4
REGION=us-central1
BUCKET=concrete-crow-445205-m4-mlb-data
JOB=ops55-panel-witness-materialize
IMAGE=gcr.io/$PROJECT/$JOB
SA=mlb-betting-sa@$PROJECT.iam.gserviceaccount.com
HERE="$(cd "$(dirname "$0")" && pwd)"
LANE="$(dirname "$HERE")"
BEEZY=/home/hatch/workspace/beezy
GCLOUD=~/google-cloud-sdk/bin/gcloud
CTX=$HERE/build

echo "== assemble build context $CTX"
rm -rf "$CTX"
mkdir -p "$CTX/app/beezy/tape-layer"
cp "$HERE/Dockerfile" "$HERE/requirements.txt" "$CTX/"
cp "$HERE/app/entrypoint.py" "$LANE/cloud_cache.py" "$CTX/app/"
cp "$BEEZY/tape-layer/tape_reader.py" "$CTX/app/beezy/tape-layer/"

echo "== build image $IMAGE"
$GCLOUD builds submit --project $PROJECT --tag $IMAGE "$CTX"

echo "== create/update job $JOB"
TAPE_PREFIX=gs://$BUCKET/Models/ops55/inputs/tape_golden/
if $GCLOUD run jobs describe $JOB --region $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD run jobs update $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 3600 --max-retries 1 \
    --set-env-vars TAPE_PREFIX=$TAPE_PREFIX
else
  $GCLOUD run jobs create $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 3600 --max-retries 1 \
    --set-env-vars TAPE_PREFIX=$TAPE_PREFIX
fi

echo "== scheduler (created PAUSED)"
if ! $GCLOUD scheduler jobs describe $JOB --location $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD scheduler jobs create http $JOB --location $REGION --project $PROJECT \
    --schedule "30 6 * * *" --time-zone "America/Chicago" \
    --uri "https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/$JOB:run" \
    --http-method POST \
    --oauth-service-account-email scheduler-invoker@$PROJECT.iam.gserviceaccount.com \
    --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
  $GCLOUD scheduler jobs pause $JOB --location $REGION --project $PROJECT
fi
echo "deployed: $JOB (scheduler paused)"
