#!/usr/bin/env bash
# Deploy job-trunk-materialize (OPS-55). Builds the image (with the
# frozen engine-build code mirrored for the content key's code hash),
# creates/updates the job, scheduler PAUSED (OPS-50 pattern).
set -euo pipefail
PROJECT=concrete-crow-445205-m4
REGION=us-central1
JOB=ops55-trunk-materialize
IMAGE=gcr.io/$PROJECT/$JOB
SA=mlb-betting-sa@$PROJECT.iam.gserviceaccount.com
HERE="$(cd "$(dirname "$0")" && pwd)"
LANE="$(dirname "$HERE")"
BEEZY=/home/hatch/workspace/beezy
GCLOUD=~/google-cloud-sdk/bin/gcloud
CTX=$HERE/build

echo "== assemble build context $CTX"
rm -rf "$CTX"
mkdir -p "$CTX/app/engine-build-code"
cp "$HERE/Dockerfile" "$HERE/requirements.txt" "$CTX/"
cp "$HERE/app/entrypoint.py" "$LANE/cloud_cache.py" "$CTX/app/"
cp -r "$BEEZY/engine-build/code/." "$CTX/app/engine-build-code/"
find "$CTX" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true

echo "== build image $IMAGE"
$GCLOUD builds submit --project $PROJECT --tag $IMAGE "$CTX"

echo "== create/update job $JOB"
if $GCLOUD run jobs describe $JOB --region $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD run jobs update $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 1800 --max-retries 1
else
  $GCLOUD run jobs create $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 1800 --max-retries 1
fi

echo "== scheduler (created PAUSED)"
if ! $GCLOUD scheduler jobs describe $JOB --location $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD scheduler jobs create http $JOB --location $REGION --project $PROJECT \
    --schedule "0 6 * * *" --time-zone "America/Chicago" \
    --uri "https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/$JOB:run" \
    --http-method POST \
    --oauth-service-account-email scheduler-invoker@$PROJECT.iam.gserviceaccount.com \
    --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
  $GCLOUD scheduler jobs pause $JOB --location $REGION --project $PROJECT
fi
echo "deployed: $JOB (scheduler paused)"
