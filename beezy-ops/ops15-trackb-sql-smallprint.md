# OPS-15 Track B — Cloud SQL, Artifact Registry, Secret Manager, BigQuery, Egress

Read-only investigation, 2026-11-16. Project `concrete-crow-445205-m4`, region us-central1.
Nothing was changed, updated, or deleted. No secret values were read or printed — secret
names and env var names only. Billing figures for SQL/Secret Manager are the ones supplied
with the task (October / Nov 1–16 console figures); there is no billing export in this project.

---

## 1. Cloud SQL

**Numbers**

- Instance: `mlb-betting-db`, connection name `concrete-crow-445205-m4:us-central1:mlb-betting-db`
- Postgres 15, tier **db-f1-micro** (shared-core, the cheapest Cloud SQL tier), zonal (us-central1-a), Enterprise edition, activation policy ALWAYS
- Storage: **10 GB PD SSD**, auto-resize on, no limit cap. Actual disk used (Cloud Monitoring, daily mean): **~107 MB — 1.02% of the disk** — growing ~0.7 MB/day (99.6 MB → 106.7 MB over the last 10 days), so it is being written to continuously
- Databases on it: `postgres` (system) and **`mlb_betting`**. Users: `postgres`, `mlb`
- Backups: **disabled** (`backupConfiguration.enabled: false`, 7 retained configured but not running). Deletion protection: off. Last operation of any kind was Google maintenance on 2026-11-11; no user-initiated operations since instance creation on 2026-05-12
- Activity (last 7 days, Cloud Monitoring): ~2 persistent Postgres backends on the main database series, ~7–11% mean CPU, transaction-count series running at hundreds of thousands of transactions/day on the busiest database series. This is a live, worked database, not an idle one
- Bill (supplied): ~$9.51 in October, ~$4.71 for Nov 1–16

**What actually uses it**

- The live backend service does. Cloud Run service **`mlb-betting`** (the API behind beezy.fyi; the Vercel frontend itself never touches SQL directly, per `CONTEXT.md` in the repo) carries the annotation `run.googleapis.com/cloudsql-instances = …:mlb-betting-db` and the env var name `MLB_DB_URL` (value from Secret Manager secret `mlb-db-url`)
- **30 of 164 Cloud Run jobs** carry the same Cloud SQL binding; **29 of them also carry `MLB_DB_URL`**. The binding list includes `props-alerts-nba`, `props-alerts-nhl`, `props-model-picks`, `ev-nfl-props-sweep`, `mlb-fast-alert`, `mlb-free-plays`, `mlb-kalshi-alert`, `mlb-tweet-picks`, `mlb-tweet-recap`, plus the calibrate/retrain/build-edge-enrichment family. (The 30th, one of the tweet jobs, has the socket binding without the env var in its current template.)
- Repo evidence is extensive: `main.py` reads `MLB_DB_URL` and runs SQLAlchemy/`pg8000` queries against the `bets` table; `BetTracker` writes to Postgres; the repo's own incident notes (`docs/solutions/runtime-errors/ev-alert-jobs-missing-db-wiring.md`, Sept 2026 handoffs) document real bet rows being lost when jobs were deployed *without* this wiring, and verified landing once `MLB_DB_URL` + the binding were restored. The `bets` table is the system's bet ledger / public record.

**Verdict: KEEP — load-bearing for the live site and the gated alert pipeline, not legacy.**
It serves the beezy.fyi backend and the EV/props alert jobs that write the bet ledger. At
db-f1-micro + 10 GB it is already on the cheapest possible Cloud SQL configuration; there is
no smaller tier to step down to. Migration homes, for the record, all cost more in risk than
the ≤$9.51/mo they could save:

- *Firestore (free tier)* — catch: the workload is relational SQL (settlement scans, pending-bet index, joins in `main.py`). This is a rewrite of every query path, not a migration.
- *Bucket state (JSON/Parquet in GCS)* — catch: no transactions and no safe concurrent writes; 30 jobs plus a live service write this ledger, so races/corruption replace a $9.51 database.
- *SQLite on a VM* — catch: there is no always-on VM in this stack; adding one costs roughly what the instance costs, is single-writer, and makes backups/HA a hand-rolled problem.

Separate non-cost flag: automated backups are disabled on the instance that holds the bet
ledger. That is a data-loss risk worth a decision on its own merits, not a savings item.

---

## 2. Artifact Registry

**Numbers**

Two repositories exist in the whole project:

| Repository | Location | Size | Images (digests) | Tagged | Untagged | Older than 30 d | Untagged **and** older than 30 d |
|---|---|---|---|---|---|---|---|
| `gcr.io` | us (multi-region) | 8,477 MB (~8.28 GiB) | 148 | 27 | 121 | 1 | **0** |
| `cloud-run-source-deploy` | us-central1 | 910 MB (~0.89 GiB) | 5 | 2 | 3 | 1 | **0** |
| **Total** | | **9,387 MB (~9.17 GiB)** | **153** | 29 | 124 | 2 | **0** |

Per-package image counts, `gcr.io`: mlb-betting-feeds 49, mlb-betting 30, mlb-betting-bp-crawl 30, mlb-betting-ev 30, beezy-discord-bot 3, mlb-betting-nhl-trained 2, and four packages with 1 each (daily-proj, gamelines, shotcharts, spike-runsim). `cloud-run-source-deploy`: beezy-discord-bot 4, mlb-betting 1 (a single `latest` from 2026-05-28).

**Cleanup policy — one already exists, on the big repo only**

- `gcr.io`: **yes.** Policy `delete-old-untagged` (DELETE untagged images older than 2,592,000 s = 30 days) plus `keep-recent-versions` (KEEP the 30 most recent versions). The numbers above show it working: 121 untagged images but zero untagged-and-old — anything untagged is recent, and the three main packages sit at exactly the 30-version keep cap.
- `cloud-run-source-deploy`: **no cleanup policy at all.** It is only 910 MB and barely changes (last update 2026-10-22), so the exposure is small, but it is the one repo where accumulation is unbounded.

**Price of accumulation**

9.17 GiB × $0.10/GiB-mo = **~$0.92/mo** for both repos combined (~$0.83 gcr.io, ~$0.09 source-deploy).

**Verdict: essentially solved already — report only, nothing applied.**
The existing policy on `gcr.io` caps the real exposure; total registry storage is under a
dollar a month. The only gap is the missing policy on `cloud-run-source-deploy`, worth at
most ~$0.09/mo today. Not a savings lever.

---

## 3. Secret Manager

**Numbers — 32 secrets, 42 versions total, 41 enabled (names and counts only)**

One version each (28 secrets): beezy-bot-secret, discord-bot-token, discord-oauth-client-secret, discord-ops-webhook-url, discord-webhook-card-mlb, discord-webhook-card-nba, discord-webhook-card-nfl, discord-webhook-card-nhl, discord-webhook-ev-books, discord-webhook-ev-exchanges, discord-webhook-free-plays, discord-webhook-performance, discord-webhook-recap, discord-webhook-summary, discord-webhook-tweets, gemini-api-key, kaggle-key, kaggle-username, kalshi-demo-api-key-id, kalshi-demo-private-key, novig-paper-key-id, novig-paper-private-key, novig-paper-trading-key-id, novig-paper-trading-private-key, site-api-key, typefully-api-key — plus:

| Secret | Total versions | Enabled |
|---|---|---|
| discord-webhook-url | 4 | 4 |
| mlb-db-url | 3 | 2 |
| sgo-api-key | 3 | 3 |
| mlb-gcs-bucket | 2 | 2 |
| parlay-api-key | 2 | 2 |
| site-origin | 2 | 2 |

**The math (published pricing supplied with the task: $0.06/active version/mo + $0.03 per 10,000 access ops)**

- Version term (floor): 41 active versions × $0.06 = **$2.46/mo**
- Access term (estimate): 141 Cloud Scheduler jobs drive the fleet — 111 are once-daily, ~30 run every 5–30 minutes inside windows — giving roughly **700–1,100 Cloud Run job executions/day (~21k–33k/month)** by cron math. 113 of 164 job templates mount secrets (231 secret env refs in total, ~2.0 per secret-using job; a few mount up to 7), and the 2 services mount ~16 and ~4. At ~2–6 secret accesses per execution that is roughly **60k–180k access ops/month → $0.18–$0.54/mo**
- So on paper the **version term dominates** (~$2.46 vs ~$0.2–0.5 of access), and the predicted total is ~$2.6–3.0/mo
- Honest reconciliation problem: the observed charge is **$0.93 for Nov 1–16** (~$1.74/mo at that run rate), which is *below* the naive version floor alone ($2.46/mo; $1.31 prorated for 16 days). The naive math therefore overstates what is actually billed — proration, a free allowance, or disabled/destroyed-version treatment must be in play — and without a billing export the exact split between the two terms cannot be verified. What can be said: access operations are structurally the smaller term at this fleet size, and neither term is large.

**Verdict: version count is the driver, and it is already lean.**
42 versions across 32 secrets is close to the minimum for this fleet (only ~10 versions are
beyond one-per-secret, and several of those are enabled rotations). Even taking the naive
ceiling, the whole line is ≤~$3/mo. Not a savings lever; do not consolidate live webhook/API
secrets to chase dimes.

---

## 4. BigQuery — dataset `pitch_data`

**Numbers**

- The `bq` CLI itself fails in this environment (SSL certificate verification error through the VM egress proxy), so the dataset was read through the BigQuery REST API instead. Permissions were **not** a blocker — dataset, table, jobs, and INFORMATION_SCHEMA all answered.
- `pitch_data` is the project's **only** dataset. It contains **exactly one table**:
  - `pitch_data22-23` — 9,666 rows, **3,216,806 bytes (~3.07 MiB)**, all of it long-term bytes
  - Created **2024-12-19** and last modified at that same timestamp — it predates this project stack's May 2026 start and has not been touched since it was created
- Repo check: **zero references** to `bigquery`, `pitch_data`, or `google.cloud.bigquery` anywhere in `~/workspace/mlb-betting-main` (code, docs, scripts, YAML)
- Query activity:
  - `INFORMATION_SCHEMA.JOBS_BY_PROJECT` (region-us, last 30 days): **0 jobs**
  - Jobs list API (all users, max 50): exactly **1 job** in the retained history — dated 2026-08-21, a query against a `card_flipper` table (not `pitch_data`), **0 bytes processed, 0 bytes billed**
  - (The INFORMATION_SCHEMA check above was itself a query; it processed 0 bytes and billed 0 bytes.)

**Price**

- Storage: 0.003 GiB × $0.020/GiB-mo = **~$0.00006/mo** (and at the long-term rate it qualifies for, half that)
- Analysis: 0 bytes processed in the last 30 days × $6.25/TiB = **$0.00**

**Verdict: dormant legacy data, costing effectively $0.00/mo.**
Nothing queries it, nothing in the repo references it, and it has not changed since
December 2024. Deleting it would be housekeeping, not savings — it frees three megabytes.
Keep-or-delete is a tidiness call only; there is no cost case either way.

---

## 5. Egress

**What can be priced: nothing, from the data available.**

- There is **no billing export** in this project, and November's console bill ($66.09 across 7 services, per the task brief) shows **no separate egress/network line** — so there is no measured GB figure and no dollar figure to work from.
- What can be said qualitatively: the heavy traffic in this stack is intra-GCP and same-region — Cloud Run ↔ Cloud SQL, GCS, and Artifact Registry in us-central1 / us — which is not billed as internet egress. The genuinely external traffic is small-payload API/webhook calls (Discord webhooks, odds/exchange APIs). Cloud SQL's own network counters show only ~3 MB/day of sent bytes on its busiest series, and that path is internal.
- What cannot be done without new instrumentation: split internet egress by destination, or price image pulls vs API traffic. That would require enabling a billing export (or VPC flow logs) and waiting a billing cycle — a measurement project, not a lookup.

**Verdict: unpriceable from available data, and no line in the November bill suggests it is material.** Revisit only if a billing export gets turned on for other reasons.
