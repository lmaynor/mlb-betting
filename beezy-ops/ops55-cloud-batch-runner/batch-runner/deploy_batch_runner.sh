#!/usr/bin/env bash
# Deploy the OPS-55 generic batch runner Cloud Run Job.
# Assembles the build context by mirroring frozen code at the exact
# paths it hardcodes (OPS-41/OPS-50 pattern), builds the image,
# creates/updates the job. No scheduler: the runner is
# manifest-driven and executed on demand (gcloud run jobs execute
# --tasks N with MANIFEST_URI set per execution via overrides in the
# acceptance driver, or the job's default env).
set -euo pipefail
PROJECT=concrete-crow-445205-m4
REGION=us-central1
BUCKET=concrete-crow-445205-m4-mlb-data
JOB=ops55-batch-runner
IMAGE=gcr.io/$PROJECT/$JOB
SA=mlb-betting-sa@$PROJECT.iam.gserviceaccount.com
HERE="$(cd "$(dirname "$0")" && pwd)"
LANE="$(dirname "$HERE")"
BEEZY=/home/hatch/workspace/beezy
WS=/home/hatch/workspace
GCLOUD=~/google-cloud-sdk/bin/gcloud
CTX=$HERE/build

echo "== assemble build context $CTX"
rm -rf "$CTX"
mkdir -p "$CTX/app/beezy" "$CTX/app/mlb-betting-main"
cp "$HERE/Dockerfile" "$HERE/requirements.txt" "$CTX/"
cp "$HERE"/app/*.py "$CTX/app/"
cp "$LANE/cloud_cache.py" "$CTX/app/cloud_cache.py"
cp "$BEEZY/cloud-model-migration/pra-pricing/verify_probs.py" "$CTX/app/"

# panel-fair fold code (acceptance C) + its dependencies
mkdir -p "$CTX/app/beezy/panel-fair" "$CTX/app/beezy/tape-layer" \
         "$CTX/app/beezy/kalshi-staleness" "$CTX/app/beezy/bestbook-eval"
cp "$BEEZY/panel-fair/panel_fair.py" "$BEEZY/panel-fair/tape_panel.py" \
   "$BEEZY/panel-fair/golden_migration4.py" "$CTX/app/beezy/panel-fair/"
cp "$BEEZY/tape-layer/tape_reader.py" "$CTX/app/beezy/tape-layer/"
cp "$BEEZY/kalshi-staleness/screener.py" \
   "$BEEZY/kalshi-staleness/screener_events.json" \
   "$BEEZY/kalshi-staleness/screener_events_supplement.json" \
   "$CTX/app/beezy/kalshi-staleness/"
[ -f "$BEEZY/kalshi-staleness/screener_config.json" ] && \
  cp "$BEEZY/kalshi-staleness/screener_config.json" \
     "$CTX/app/beezy/kalshi-staleness/"
cp "$BEEZY/bestbook-eval/bestbook_query.py" \
   "$BEEZY/bestbook-eval/bestbook_mapping.json" \
   "$CTX/app/beezy/bestbook-eval/"

# MOD-41 grade code (acceptance B): lane harness + the two nfl packages
mkdir -p "$CTX/app/beezy/nfl-qb-anchor/code"
cp "$BEEZY/nfl-qb-anchor/code/grade_qb.py" "$CTX/app/beezy/nfl-qb-anchor/code/"
cp -r "$WS/mlb-betting-main/nfl" "$CTX/app/mlb-betting-main/"
find "$CTX" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true

echo "== build image $IMAGE"
$GCLOUD builds submit --project $PROJECT --tag $IMAGE "$CTX"

echo "== create/update job $JOB"
if $GCLOUD run jobs describe $JOB --region $REGION --project $PROJECT >/dev/null 2>&1; then
  $GCLOUD run jobs update $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 3600 --max-retries 1 \
    --set-secrets GEMINI_API_KEY=gemini-api-key:latest,GEMINI_API_KEY_2=gemini-aistudio-key:latest
else
  $GCLOUD run jobs create $JOB --region $REGION --project $PROJECT \
    --image $IMAGE --service-account $SA \
    --memory 4Gi --cpu 2 --task-timeout 3600 --max-retries 1 \
    --set-secrets GEMINI_API_KEY=gemini-api-key:latest,GEMINI_API_KEY_2=gemini-aistudio-key:latest
fi
echo "deployed: $JOB"
