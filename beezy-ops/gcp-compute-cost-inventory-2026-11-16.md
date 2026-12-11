# GCP compute cost inventory — 2026-11-16

Read-only inventory of the recurring compute the beezy stack runs on Google Cloud (project `concrete-crow-445205-m4`, us-central1), taken at Luc's direction on Nov 16, 2026. Nothing was changed, disabled, or created. Every dollar figure is an ESTIMATE (basis below); there is no billing export in this project to reconcile against.

## The headline

**The stack's recurring compute run-rate is about $253 a month** (about $248 after the Cloud Run free tier). That is roughly half of the $500-a-month self-funding hurdle, spent before any data feed or other cost. Cloud Run jobs are almost all of it ($217); the rest is small fixed lines: the scheduler definitions themselves ($19), the Cloud SQL database ($9.40), the always-on Discord bot service (about $6.90), and storage (about $0.50).

Top three items:

1. **novig-maker-study: about $68 a month.** One study job is about a quarter of the entire stack run-rate. Its runs take a median of 27 minutes and it fires every 30 minutes around the clock, so it is running almost continuously. (Its study window closes Nov 28, 2026, so this line should fall away on its own.)
2. **ev-alt-ladder-extract: about $12 a month.** Every 15 minutes, around the clock.
3. **prd04-opener-shadow: about $12 a month.** Every 10 minutes, around the clock: 4,320 executions a month, the highest count of any job.

## How these numbers were built (method and confidence)

- Live listings taken Nov 16, 2026: 193 Cloud Scheduler jobs (135 enabled, 58 paused), 164 Cloud Run jobs, 2 Cloud Run services, 1 Cloud SQL instance, 0 Compute Engine VMs in the project.
- Executions per month: simulated from each enabled scheduler's cron expression over the next 30 days (Nov 17 to Dec 16, 2026), in each scheduler's own timezone. Seasonal jobs (for example the college-football banks, Aug to Jan) are counted at their in-season rate.
- Run durations: the median of up to 40 most recent real executions per job, pulled from Cloud Run execution history (113 jobs checked). 65 of the 77 scheduler-driven jobs use their own measured median. The 12 an-daily league jobs that have not fired yet (first fires Nov 17) use the measured median of the two an-daily jobs that have test-run; treat that family as lower confidence, since the two measured leagues differ a lot (NBA 89s, NCAAF 702s).
- Prices: Cloud Run Tier 1 (us-central1) published rates, CPU $0.000024 per vCPU-second and memory $0.0000025 per GiB-second, applied to each job's configured CPU/memory and task count. Cloud Run jobs carry no per-invocation fee. The account-wide Cloud Run free tier (180,000 vCPU-seconds and 360,000 GiB-seconds a month) is worth only about $5 here because total usage (7.84M vCPU-seconds) dwarfs it.
- Actual billing data is NOT reachable: the project has no BigQuery billing export (its only dataset is pitch_data), so there are no line-item actuals to reconcile. If a billing export is ever turned on, these estimates should be checked against it.
- Not counted in the total: the `mlb-betting` Cloud Run service (scale-to-zero, request-driven; its scheduler triggers are nearly all paused; its traffic-driven cost was not measurable from here and is expected to be small), container-image storage in Artifact Registry (minor), network egress (minor), and BigQuery (no measured usage). The VM-side crons that touch GCP (the backfill chainer health check, the daily Argon retrospective) run on the Muse VM, not on GCP; the only GCP spend they cause is the backfill job executions counted in the one-off note below.

## Recurring Cloud Run jobs (scheduler-driven), largest first

| Job | What it is | Cadence | Exec/mo | Config | Median run | Est $/mo |
|---|---|---|---:|---|---:|---:|
| novig-maker-study | NOV-03 Novig maker study (paper quotes) | every 30 min, 24/7 | 1440 | 1 CPU / 2Gi | 1620s | $67.66 |
| ev-alt-ladder-extract | alt-ladder extraction for the ladder screens | every 15 min, 24/7 | 2880 | 1 CPU / 1Gi | 156s | $11.90 |
| prd04-opener-shadow | PRD-04 opener-window shadow | every 10 min, 24/7 | 4320 | 1 CPU / 1Gi | 104s | $11.89 |
| res11-shadow | RES-11 intraday pop shadow logger | every 30 min, 24/7 | 1440 | 1 CPU / 4Gi | 216s | $10.57 |
| novig-paper-executor-nba | Novig paper executor, NBA | every 30 min, 24/7 | 1440 | 1 CPU / 2Gi | 205s | $8.57 |
| first-scorer-nfl | DEC-08 first-scorer banking, NFL | every 15 min, 24/7 | 2880 | 1 CPU / 1Gi | 98s | $7.49 |
| first-scorer-nba | DEC-08 first-scorer banking, NBA | every 15 min, 24/7 | 2880 | 1 CPU / 1Gi | 94s | $7.14 |
| daily-projections | site projections refresh | every 30 min, 24/7 | 1440 | 1 CPU / 2Gi | 156s | $6.51 |
| novig-shadow-nfl | NOV-01 Novig shadow, NFL | NFL game windows (Fri/Sat/Sun schedulers) | 164 | 1 CPU / 1Gi | 1351s | $5.87 |
| ncaaf-bank-bp | NCAAF odds banking (BettingPros) | every 20 min, Aug-Jan season only | 2160 | 1 CPU / 0Gi | 103s | $5.60 |
| ncaaf-bank-kalshi | NCAAF odds banking (Kalshi) | every 20 min, Aug-Jan season only | 2160 | 1 CPU / 0Gi | 98s | $5.37 |
| prop-clv-close-nhl | NHL prop closing-line capture | every 5 min in evening/overnight windows | 2640 | 1 CPU / 1Gi | 58s | $4.09 |
| bp-live-nba | BettingPros live capture, NBA | about hourly, 24/7 | 720 | 1 CPU / 0Gi | 225s | $4.09 |
| prop-clv-close-nba | NBA prop closing-line capture | every 5 min in evening/overnight windows | 2640 | 1 CPU / 1Gi | 57s | $4.00 |
| ownbettor-paper | AUT-10 own-account bettor, paper operation | every 30 min, 24/7 | 1440 | 1 CPU / 2Gi | 95s | $3.98 |

The other 62 scheduler-driven jobs together add about $52.31 a month. The full per-item list is in the appendix. Two worth naming from the tail: the 14 an-daily league banking jobs together cost only about $4.40 a month (30 executions each), and the two Dec 1-gated shadows are nearly free at this stage (autopilot-shadow $0.08, closing-panel $0.08).

## Other recurring lines (not Cloud Run jobs)

| Item | What it is | Basis | Est $/mo |
|---|---|---|---:|
| Cloud Scheduler definitions | 193 scheduler jobs on the account (135 enabled, 58 paused) | $0.10 per job per month after 3 free; paused jobs still count | $19.00 |
| Cloud SQL: mlb-betting-db | Postgres 15, db-f1-micro, 10 GB SSD, zonal, backups off | $0.0105/hr instance + $0.17/GB storage | $9.37 |
| beezy-discord-bot service | Cloud Run service held at 1 always-on instance (min scale 1, CPU throttling off), 1 CPU / 512Mi | idle-instance rates 24/7; active request time extra, unmeasured | $6.88 |
| Cloud Storage: main data bucket | concrete-crow-445205-m4-mlb-data, 25.3 GB (measured Nov 16) | $0.020/GB-month standard regional; request charges small, unmeasured | $0.51 |

**Total recurring run-rate: about $253/month gross, about $248/month after the Cloud Run free tier.**

## One-off spend in flight (not part of the run-rate)

- The Action Network backfill harvest (36 an-backfill-* jobs, driven by the VM-side chainer) is a one-time historical build, still finishing its tail. Measured on the executions pulled for this inventory (capped at 40 per job, so a lower bound): at least 77 executions and about $3.60 of compute. Even several times that, it is a small one-off, not a recurring line.
- The paused schedulers (58) run nothing and cost no compute; their only cost is inside the $19 scheduler line above.

## Waste observations (observations only; nothing changed)

- **One job is a quarter of the bill.** novig-maker-study runs a median 27 minutes on a 30-minute cadence, around the clock ($68/mo). No other job comes close. It does have a scheduled end (window closes Nov 28).
- **Around-the-clock firing regardless of games.** prd04-opener-shadow fires every 10 minutes 24/7 (4,320/mo); first-scorer-nfl and first-scorer-nba every 15 minutes 24/7 (2,880/mo each), including days and hours with no games in their sport. ev-alt-ladder-extract is also every 15 minutes 24/7.
- **Duplicate coverage running in parallel.** Two live-scraper families (bb-live-* and bp-live-*) both run about hourly for the same leagues (NBA, NHL, NFL), and there are three Novig paper-executor variants running at once (the combined one plus separate NBA and NHL ones).
- **res11-shadow is configured with 4 GB of memory**, the largest memory of any of the every-30-minutes jobs; its per-run cost is about 2.7x ownbettor-paper's on the same cadence ($10.57 vs $3.98 a month).
- **58 paused scheduler definitions still bill** as part of the $19/mo scheduler line (about $5.50/mo of it is paused jobs).
- **The Discord bot pays rent around the clock**: a minimum of one always-on instance with CPU throttling off costs about $6.90/mo even if it handles no messages.
- **Overnight banking runs**: several odds-bank schedulers fire in the small hours (00:30, 01:30, 03:30, 05:00 CT) when no games are live in their leagues.
- By contrast, the daily banking layer is cheap: all 14 an-daily league jobs together are about $4.40/mo, and storage for the entire data bank (25 GB) is about $0.51/mo. The money is in intraday frequency, not in the daily harvest or the archive.

## Appendix: every scheduler-driven job

| Job | Exec/mo | Config | Median run | Basis | Est $/mo |
|---|---:|---|---:|---|---:|
| novig-maker-study | 1440 | 1 CPU / 2.0Gi | 1620s | measured | $67.66 |
| ev-alt-ladder-extract | 2880 | 1 CPU / 1.0Gi | 156s | measured | $11.90 |
| prd04-opener-shadow | 4320 | 1 CPU / 1.0Gi | 104s | measured | $11.89 |
| res11-shadow | 1440 | 1 CPU / 4.0Gi | 216s | measured | $10.57 |
| novig-paper-executor-nba | 1440 | 1 CPU / 2.0Gi | 205s | measured | $8.57 |
| first-scorer-nfl | 2880 | 1 CPU / 1.0Gi | 98s | measured | $7.49 |
| first-scorer-nba | 2880 | 1 CPU / 1.0Gi | 94s | measured | $7.14 |
| daily-projections | 1440 | 1 CPU / 2.0Gi | 156s | measured | $6.51 |
| novig-shadow-nfl | 164 | 1 CPU / 1.0Gi | 1351s | measured | $5.87 |
| ncaaf-bank-bp | 2160 | 1 CPU / 0.5Gi | 103s | measured | $5.60 |
| ncaaf-bank-kalshi | 2160 | 1 CPU / 0.5Gi | 98s | measured | $5.37 |
| prop-clv-close-nhl | 2640 | 1 CPU / 1.0Gi | 58s | measured | $4.09 |
| bp-live-nba | 720 | 1 CPU / 0.5Gi | 225s | measured | $4.09 |
| prop-clv-close-nba | 2640 | 1 CPU / 1.0Gi | 57s | measured | $4.00 |
| ownbettor-paper | 1440 | 1 CPU / 2.0Gi | 95s | measured | $3.98 |
| bb-live-nba | 720 | 1 CPU / 1.0Gi | 205s | measured | $3.92 |
| novig-paper-executor-nhl | 1440 | 1 CPU / 2.0Gi | 93s | measured | $3.88 |
| bb-live-nhl | 720 | 1 CPU / 1.0Gi | 201s | measured | $3.83 |
| bb-live-nfl | 748 | 1 CPU / 1.0Gi | 190s | measured | $3.76 |
| bb-live-cbb | 720 | 1 CPU / 1.0Gi | 197s | measured | $3.76 |
| nhl-early-market-log | 1440 | 1 CPU / 1.0Gi | 83s | measured | $3.18 |
| bp-live-nhl | 720 | 1 CPU / 0.5Gi | 147s | measured | $2.68 |
| bp-live-nfl | 748 | 1 CPU / 0.5Gi | 130s | measured | $2.46 |
| novig-paper-executor | 412 | 1 CPU / 2.0Gi | 193s | measured | $2.30 |
| nba-official-capture | 1560 | 1 CPU / 1.0Gi | 54s | measured | $2.25 |
| nhl-trained-score | 90 | 4 CPU / 4.0Gi | 228s | measured | $2.17 |
| ncaab-bank-bp | 720 | 1 CPU / 0.5Gi | 82s | measured | $1.49 |
| props-model-picks | 720 | 1 CPU / 1.0Gi | 66s | measured | $1.26 |
| ncaab-board | 720 | 1 CPU / 0.5Gi | 68s | measured | $1.24 |
| ncaab-bank-kalshi | 720 | 1 CPU / 0.5Gi | 63s | measured | $1.14 |
| nba-injury-bank | 900 | 1 CPU / 0.5Gi | 39s | measured | $0.89 |
| nhl-paper-snapshot | 660 | 1 CPU / 1.0Gi | 49s | measured | $0.86 |
| ev-nfl-props-sweep | 412 | 1 CPU / 1.0Gi | 72s | measured | $0.79 |
| odds-bank-nhl-props | 300 | 1 CPU / 1.0Gi | 95s | measured | $0.75 |
| first-scorer-outcomes-nba | 30 | 1 CPU / 2.0Gi | 748s | measured | $0.65 |
| odds-bank-nba-props | 300 | 1 CPU / 1.0Gi | 81s | measured | $0.64 |
| an-daily-ncaaf | 30 | 1 CPU / 1.0Gi | 702s | measured | $0.56 |
| odds-bank-nhl-game-lines | 180 | 1 CPU / 1.0Gi | 84s | measured | $0.40 |
| odds-bank-epl-game-lines | 180 | 1 CPU / 1.0Gi | 82s | measured | $0.39 |
| odds-bank-ucl-game-lines | 180 | 1 CPU / 1.0Gi | 82s | measured | $0.39 |
| odds-bank-nba-game-lines | 180 | 1 CPU / 1.0Gi | 82s | measured | $0.39 |
| an-daily-bundesliga | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-epl | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-laliga | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-ligue1 | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-mlb | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-mls | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-ncaab | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-ncaaw | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-nfl | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-nhl | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-seriea | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| an-daily-wnba | 30 | 1 CPU / 1.0Gi | 395s | an-daily proxy | $0.31 |
| nhl-refresh-data | 30 | 2 CPU / 2.0Gi | 153s | measured | $0.24 |
| nhl-lines-build | 30 | 2 CPU / 2.0Gi | 135s | measured | $0.21 |
| nba-refresh-data | 30 | 2 CPU / 2.0Gi | 105s | measured | $0.17 |
| nfl-refresh-data | 30 | 2 CPU / 4.0Gi | 89s | measured | $0.16 |
| props-alerts-nba | 60 | 1 CPU / 1.0Gi | 92s | measured | $0.15 |
| props-alerts-nhl | 60 | 1 CPU / 1.0Gi | 81s | measured | $0.13 |
| nhl-trained-train | 4 | 4 CPU / 4.0Gi | 269s | measured | $0.11 |
| first-scorer-outcomes-nfl | 30 | 1 CPU / 2.0Gi | 125s | measured | $0.11 |
| nhl-shiftcharts-bank | 30 | 1 CPU / 1.0Gi | 131s | measured | $0.10 |
| decisions-n6-capture | 30 | 1 CPU / 2.0Gi | 109s | measured | $0.09 |
| mlb-tweet-recap | 30 | 1 CPU / 0.5Gi | 118s | measured | $0.09 |
| nhl-early-market-settle | 30 | 1 CPU / 1.0Gi | 112s | measured | $0.09 |
| nba-espn-players | 30 | 1 CPU / 1.0Gi | 109s | measured | $0.09 |
| closing-panel | 30 | 1 CPU / 2.0Gi | 96s | measured | $0.08 |
| mlb-tweet-picks | 30 | 1 CPU / 0.5Gi | 103s | measured | $0.08 |
| autopilot-shadow | 30 | 1 CPU / 4.0Gi | 74s | measured | $0.08 |
| nba-hoopr-refresh | 30 | 1 CPU / 2.0Gi | 86s | measured | $0.07 |
| nhl-paper-settle | 30 | 1 CPU / 1.0Gi | 93s | measured | $0.07 |
| an-daily-nba | 30 | 1 CPU / 1.0Gi | 89s | measured | $0.07 |
| props-grade-nhl | 30 | 1 CPU / 1.0Gi | 81s | measured | $0.06 |
| props-grade-nba | 30 | 1 CPU / 1.0Gi | 80s | measured | $0.06 |
| mlb-tweet-reply-ammo | 30 | 1 CPU / 0.5Gi | 82s | measured | $0.06 |
| decisions-n5-capture | 30 | 1 CPU / 1.0Gi | 77s | measured | $0.06 |
| nhl-early-market-report | 30 | 1 CPU / 1.0Gi | 51s | measured | $0.04 |

Jobs subtotal: $217.02/month gross (7,841,850 vCPU-seconds and 11,526,076 GiB-seconds per month), $211.80 after the shared Cloud Run free tier.

Registry note: no WORKSTREAMS.md row was added for this inventory; no existing OPS row covers GCP compute cost (OPS-05 is the Vercel usage watch), and a read-only inventory does not need a work item of its own.
