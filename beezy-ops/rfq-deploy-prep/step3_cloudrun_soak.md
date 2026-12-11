# Step 3 — Cloud Run host placement test package (2-hour soak)

Spec: `~/workspace/beezy/argon-rulings/RUL-20261125-rfq-widespread-spec-verbatim.md`, Half 1, Step 3.
Status: STAGED, NOT EXECUTED. The soak needs valid Kalshi auth, so it runs only after
Step 1 (Luc re-stores the key ID) and Step 2 (`step2_auth_retest.py` PASS) are recorded.

Design choices in this package:
- The soak runs on a SEPARATE job (`mlb-kalshi-rfq-recorder-soak`) writing to a soak tape
  prefix, so the production job, its paused scheduler, and the production tape prefix are
  never touched by the test. The soak job is deleted when the test ends.
- Runtime is bounded to 2 hours by the daemon's own `--max-runtime-sec 7200`.

## 0. Prerequisite: rebuild the image with the finalize fix

PR #368's branch now carries the Dockerfile fix (GitHub commit 774b674). Build AFTER the
branch state that will be merged is final (if Step 4's merge happens first, build from main
instead; the commands are identical, only the checkout differs):

```bash
cd ~/workspace/mlb-betting-rfq368   # or the post-merge main checkout
~/google-cloud-sdk/bin/gcloud builds submit --config=cloudbuild.yaml \
  --substitutions=_IMAGE=gcr.io/concrete-crow-445205-m4/mlb-betting,_TAG=rfq-recorder-v2-20261125fix \
  --project=concrete-crow-445205-m4 .
```

Pure-local alternative (no registry push; verifies the build only):
`docker build -t mlb-betting:rfq-recorder-v2-fix .`

## 1. Create the soak job (mirrors deploy/setup_kalshi_rfq_recorder.sh flags)

```bash
export PROJECT_ID=concrete-crow-445205-m4 REGION=us-central1
export IMAGE=gcr.io/concrete-crow-445205-m4/mlb-betting:rfq-recorder-v2-20261125fix
export SA_EMAIL=mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com
GIT_SHA=$(git rev-parse HEAD)

~/google-cloud-sdk/bin/gcloud run jobs create mlb-kalshi-rfq-recorder-soak \
  --image="$IMAGE" --region="$REGION" --service-account="$SA_EMAIL" \
  --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest,PARLAY_API_KEY=<redacted>" \
  --set-env-vars="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION},KALSHI_RFQ_ENV=production-readonly,KALSHI_RFQ_MODE=record,KALSHI_RFQ_TAPE_PREFIX=Kalshi/rfq_tape/soak,KALSHI_RFQ_MAX_UNPRICED_LEGS=16,KALSHI_RFQ_ALLOW_SAME_GAME=1,KALSHI_RFQ_GAME_SPORTS=nfl:nba:nhl,KALSHI_RFQ_GAME_MARKETS=h2h:spreads:totals,KALSHI_RFQ_PROP_SPORTS=nfl:nba:nhl,KALSHI_RFQ_GAME_BUDGET=120,KALSHI_RFQ_GIT_SHA=${GIT_SHA}" \
  --command="python" \
  --args="scripts/kalshi_rfq_daemon.py,--mode,record,--env,production-readonly,--max-runtime-sec,7200" \
  --memory=512Mi --cpu=1 --task-timeout=7500 --max-retries=0 --parallelism=1 --tasks=1 \
  --project="$PROJECT_ID"
```

## 2. Run the soak and watch it (2 hours)

```bash
~/google-cloud-sdk/bin/gcloud run jobs execute mlb-kalshi-rfq-recorder-soak \
  --region="$REGION" --project="$PROJECT_ID"          # do NOT pass --wait; watch async

# Egress stability: any of these in the logs is a data point against Cloud Run.
~/google-cloud-sdk/bin/gcloud logging read \
  'resource.labels.job_name="mlb-kalshi-rfq-recorder-soak" AND (textPayload=~"HTTP 40[0139]" OR textPayload=~"HTTP 429" OR textPayload=~"never connected" OR textPayload=~"finalize.*failed")' \
  --project="$PROJECT_ID" --freshness=2h --limit=100

# Continuity: heartbeat lines should keep cadence for the full run.
~/google-cloud-sdk/bin/gcloud logging read \
  'resource.labels.job_name="mlb-kalshi-rfq-recorder-soak" AND textPayload=~"heartbeat"' \
  --project="$PROJECT_ID" --freshness=2h --limit=200

# Persistence: tape chunks landing incrementally under the soak prefix.
~/google-cloud-sdk/bin/gcloud storage ls -l "gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/soak/**"
```

Also confirm the finalize warning is GONE: the first soak execution finalizes the previous
day at startup; `textPayload=~"finalize"` must show the success line
(`tape finalize for <day>: {...}`), never `ModuleNotFoundError`.

## 3. Forced-restart drill (at ~60 minutes in)

```bash
EXEC=$(~/google-cloud-sdk/bin/gcloud run jobs executions list \
  --job=mlb-kalshi-rfq-recorder-soak --region="$REGION" --project="$PROJECT_ID" \
  --limit=1 --format='value(name)')
~/google-cloud-sdk/bin/gcloud run jobs executions cancel "$EXEC" \
  --region="$REGION" --project="$PROJECT_ID"
# Immediately start a fresh execution and time the tape gap:
~/google-cloud-sdk/bin/gcloud run jobs execute mlb-kalshi-rfq-recorder-soak \
  --region="$REGION" --project="$PROJECT_ID"
```

Record: (a) last chunk timestamp before the cancel, (b) first chunk timestamp of the new
execution, (c) the new run's header record landed (`kind: "run"`, tape_schema 2). Banked
chunks from the killed execution must be intact and readable. The gap between (a) and (b)
is the restart cost; RFQs broadcast inside it are missed by construction — that is the
number the decision checklist weighs, not a defect by itself.

## 4. vCPU-second accounting (the free-tier math, done honestly)

Cloud Run free tier per the spec: 180,000 vCPU-seconds/month and 360,000 GiB-seconds/month.

Measure from the soak: allocated vCPU (1) × execution wall-seconds, and allocated memory
(0.5 GiB) × wall-seconds. Project to a continuous month (2,592,000 s):

| Shape | vCPU-s / month | vs 180,000 free | GiB-s / month | vs 360,000 free |
|---|---|---|---|---|
| As configured (1 vCPU / 512 Mi continuous) | 2,592,000 | 14.4× over | 1,296,000 | 3.6× over |
| Burst poller (spec's only Cloud Run pass shape) | must measure ≤ 180,000 | — | ≤ 360,000 | — |

So the expected reading is already known: the recorder AS CONFIGURED cannot fit the free
tier, and a Cloud Run PASS requires choosing the burst-poller redesign, which is a design
change above this package's pay grade (it changes what the tape captures). The soak still
earns its keep on the other three measurements (egress, continuity, persistence); the
accounting line is where trigger (a) below will most likely fire.

## 5. Decision checklist — spec criteria, verbatim

**Cloud Run Pass (stay at $0/mo)** — ALL must hold:
- "Zero HTTP 403/429 WAF blocks from Cloud Run egress"
- "zero involuntary container evictions or timeouts over 2 continuous hours"
- "every poll cycle writes incrementally to Cloud Storage Parquet and survives a forced container restart with zero lost state"
- "projected monthly usage fits inside the GCP free tier (180,000 vCPU-seconds/month and 360,000 GiB-seconds/month — feasible only if tape v2 runs as a lightweight scheduled burst poller rather than an always-on WebSocket/sub-10s loop)"

**VPS Fallback Trigger (fail Cloud Run → provision $4–$6/mo VPS)** — ANY one ends the test:
- "(a) tape v2 requires a persistent WebSocket or continuous loop needing min-instances=1 with always-allocated CPU (which burns 650,000+ vCPU-seconds/month and costs ~$15–$40/mo, more expensive than a VPS)"
- "(b) more than 1 container eviction/timeout in 2 hours"
- "(c) any Kalshi egress 403/WAF block"

If the trigger fires: follow `vps_fallback_runbook.md` in this folder, then re-run Step 2
on the VPS before anything records (spec, Step 3 cost case).

## 6. Cleanup after the verdict (either way)

```bash
~/google-cloud-sdk/bin/gcloud run jobs delete mlb-kalshi-rfq-recorder-soak \
  --region="$REGION" --project="$PROJECT_ID" --quiet
# Soak tape stays in GCS under Kalshi/rfq_tape/soak/ as evidence; delete separately only on Luc's word.
```
