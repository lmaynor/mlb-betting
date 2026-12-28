#!/usr/bin/env bash
# Deploy the NBA PRA daily pricing Cloud Run Job (second mover of the
# cloud model migration, DESIGN.md section 4). Modeled on OPS-41's
# deploy script and the first mover's deploy_nhl_sog_pricing.sh.
# One command: stage inputs, build image, create/update job, create the
# scheduler PAUSED (enable only after the cloud replays verify
# value-exact against the local generations; see DESIGN.md section 5).
set -euo pipefail
PROJECT=concrete-crow-445205-m4
REGION=us-central1
BUCKET=concrete-crow-445205-m4-mlb-data
JOB=nba-pra-pricing
IMAGE=gcr.io/$PROJECT/$JOB
SA=mlb-betting-sa@$PROJECT.iam.gserviceaccount.com
HERE="$(cd "$(dirname "$0")" && pwd)"
BEEZY=/home/hatch/workspace/beezy
GCLOUD=~/google-cloud-sdk/bin/gcloud
IN=gs://$BUCKET/Models/nba-pra/inputs

echo "== stage inputs to $IN/"
$GCLOUD storage cp $BEEZY/refit-program/duck02/player_game_repaired.parquet $IN/trunk/
$GCLOUD storage cp $BEEZY/engine-build/tables/team_game.parquet $IN/tables/
$GCLOUD storage cp $BEEZY/engine-build/tables/t1_game_priors.parquet $IN/tables/
$GCLOUD storage cp $BEEZY/engine-build/tables/t2_minutes_mixture.parquet $IN/tables/
$GCLOUD storage cp $BEEZY/engine-build/tables/priors_v2_snapshots.parquet $IN/tables/
$GCLOUD storage cp $BEEZY/engine-build/outputs/t1_metrics.json $IN/engine-outputs/
$GCLOUD storage cp $BEEZY/engine-build/outputs/t2_metrics.json $IN/engine-outputs/
$GCLOUD storage cp $BEEZY/mod03e/data/person_map.parquet $IN/
$GCLOUD storage cp $BEEZY/mod-pra-refinement/data/forward_state.json $IN/lane-data/
$GCLOUD storage cp $BEEZY/mod-pra-refinement/data/shares_b.parquet $IN/lane-data/
$GCLOUD storage cp $BEEZY/mod-pra-refinement/outputs/params_lane.json $IN/lane-outputs/
$GCLOUD storage cp -r $BEEZY/live-sniper-signals/nba/props_taker_desk/cache/injuries/NBA/injuries/official $IN/injury-official

echo "== build image $IMAGE"
$GCLOUD builds submit --project $PROJECT --tag $IMAGE $HERE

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

echo "== scheduler (created PAUSED; enable after verified replays)"
if ! $GCLOUD scheduler jobs describe $JOB --location $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD scheduler jobs create http $JOB --location $REGION --project $PROJECT \
    --schedule "0 13 * * *" --time-zone "America/Chicago" \
    --uri "https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/$JOB:run" \
    --http-method POST \
    --oauth-service-account-email scheduler-invoker@$PROJECT.iam.gserviceaccount.com \
    --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
  $GCLOUD scheduler jobs pause $JOB --location $REGION --project $PROJECT
fi
echo "deployed: $JOB (scheduler paused)"
