# GCP cost audit and trim — 2026-11-16

Done at Luc's direction on Nov 16, 2026 ("Still running way too hot on costs. What's leaking" / "Do a full audit and trim what we can that's excess" / "Recommend free alternatives if necessary"). Registry row: OPS-13.

**What was leaking, in one paragraph.** Nothing is broken and nothing is being stolen. The bill is real work, but three kinds of excess were in it: (1) scrapers firing around the clock against a data feed that died on November 4, banking nothing for twelve days; (2) jobs polling all night on schedules wider than the designs that authorized them, including one shadow that was ruled to poll every ten minutes only inside book-opening windows but was built to poll every ten minutes around the clock; (3) one job configured with six times the memory it measurably uses. Underneath those sits the structural fact: the mid-November build-out (the signal-capture fleet, the intraday pop shadow, the paper bettor, the opener shadow, the first-scorer banking, the daily league banking) roughly tripled the fleet's forward run-rate in two weeks. October's actual bill was $62.07. November's forecast is $125.80, and a full month at the pre-trim steady state would have run higher still. The trims below cut about $33 a month in realized terms. The single largest line, the Novig maker study at roughly $66 a month, was not touched: its test window closes November 28 and it falls away on its own.

## Ground truth and method

- Billing console (read Nov 16, 2026, project concrete-crow-445205-m4): October 2026 = **$62.07** total (Cloud Run $40.24 net, Cloud SQL $9.51, Scheduler $7.53). November 1–16 = **$66.09** (Cloud Run $51.23 net of a $5.22 credit on $56.45 usage, Scheduler $7.47, SQL $4.71, Storage $1.07, Secret Manager $0.93). Google's November full-month forecast: **$125.80**.
- Per-job attribution is computed from **real Cloud Run executions**, November 1–16: every execution's actual duration (start to completion) times its own configured CPU/memory, priced at published Cloud Run Tier 1 rates (CPU $0.000024/vCPU-s, memory $0.0000025/GiB-s). Jobs-only list total for the 16 days: $41.12. The gap to the $56.45 billed usage is the two Cloud Run services (the always-on Discord bot and the site service), a 500-execution listing cap on one job (~$1.35), failed runs with no completion stamp, and per-task minimums. Cross-check on October-era jobs puts the realized bill at roughly **1.18× the jobs list sum**, and that factor is used wherever a realized figure is given.
- Forward run-rates simulate each enabled scheduler's cron over Nov 17 – Dec 16 in its own timezone, times the job's **real median November duration**. This is the same construction as the retracted $253 inventory, except durations are the fleet's current real medians and the totals are anchored to the bill as described above. (The old inventory's per-job math was roughly right as a forward rate; its failure was timing — most of the fleet it priced had been armed for days, not a month.)

## Job 1 — Leak attribution

### November 1–16, real executions (top items, list prices)

| Job | Executions | Median run | List $ (16 days) | Note |
|---|---:|---:|---:|---|
| novig-maker-study | 101 | 1,592s | $4.60 | Started Nov 14 only. At full pace this is ~$66/mo — see forward table |
| daily-projections | 500+ (listing cap) | 174s | $2.42 | The site's board refresh; real work |
| novig-shadow-nfl | 78 | 1,219s | $2.37 | NOV-01 shadow, NFL game windows only |
| bp-live-nba | 381 | 216s | $2.09 | BettingPros live panel; real work |
| **bb-live-cbb** | 308 | 231s | $2.04 | **BestBook feed dead since Nov 4 — banking nothing** |
| **bb-live-nfl** | 374 | 208s | $1.97 | **Same dead feed** |
| **bb-live-nhl** | 362 | 201s | $1.85 | **Same dead feed** |
| **bb-live-nba** | 362 | 198s | $1.82 | **Same dead feed** |
| bp-live-nhl / bp-live-nfl | 381 / 402 | 173s / 165s | $1.78 / $1.67 | Real work |
| nhl-trained-score | 46 | 228s (4 CPU / 4 GiB) | $1.14 | Few runs, big config; fine |
| novig-paper-executor (NFL) | 64 | 240s | $1.06 | AUT-01 capture fleet — see the withheld section |
| ev-alt-ladder-extract | 376 | 106s | $1.03 | Fires every 15 min around the clock |
| nba-injury-bank | 473 | 82s | $0.94 | NBA feed — gated, untouched |
| an-backfill-* (36 jobs) | ~90 | varies | ~$2.20 total | One-off harvest tail, chainer-driven; not recurring |

The BestBook finding is verified from the bank itself: `Odds/bestbook_live/{nba,nhl,nfl,cbb}/latest.json` are all frozen at **2026-11-04T23:22Z** with `events_priced: 0`. The feed died when BestBook moved token issuance behind a browser check (OPS-01; restore is blocked on Luc's cookie seed). The four jobs kept firing hourly anyway — 1,406 executions in 16 days producing no banked update.

### Forward run-rate, pre-trim (what a full month of the current fleet costs, list prices)

Scheduler-driven jobs: **$213.29/mo**, plus scheduler definitions $19.00 (190 billable of 193), Cloud SQL ~$9.40, the Discord bot service ~$6.90, storage ~$0.50. Largest forward lines:

| Job | Exec/mo | Forward $/mo | Leak class |
|---|---:|---:|---|
| novig-maker-study | 1,440 | $66.46 | Near-continuous loop (27-min runs on a 30-min cadence) — **withheld, closes Nov 28** |
| bb-live family (4 jobs) | 2,908 | $16.14 | **Dead feed, still firing** |
| novig-paper-executor-nba | 1,440 | $8.43 | AUT-01 capture — withheld to Dec 1 |
| ev-alt-ladder-extract | 2,880 | $8.11 | 24/7 firing, incl. dead overnight hours |
| daily-projections | 1,440 | $7.25 | Real work (site boards) |
| first-scorer-nba + nfl | 5,760 | $11.31 | 24/7 firing; no game in either league tips 00:00–07:00 CT |
| res11-shadow | 1,440 | $10.38 | **4 GiB config vs 0.675 GiB measured peak** |
| prd04-opener-shadow | 4,320 | $10.77 | **24/7 10-min polling vs the ruled window schedule** |
| prop-clv-close-nba + nhl | 5,280 | $8.05 | Evening close capture; NBA half gated to Dec 15 |
| ncaaf-bank-bp + kalshi | 4,320 | $9.43 | In-season banking; not excess |

Scheduler sprawl: 193 definitions before the trim. The odds-bank family alone uses 34 definitions to express a handful of fixed daily times. Paused definitions were 58, all billing $0.10/mo each after the 3 free.

## Job 2 — Trims applied (all live, all reversible, before/after verified)

**T1. Paused the six bb-live schedulers — saves ≈ $16.14/mo list (≈ $19 realized).**
`bb-live-nba-hourly`, `bb-live-nhl-hourly`, `bb-live-cbb-hourly`, `bb-live-nfl-sun-am`, `bb-live-nfl-sun-rest`, `bb-live-nfl-weekly`: ENABLED → PAUSED (verified by describe after). The jobs themselves are untouched. Resuming them is part of the OPS-01 feed restore, which already plans to update these jobs once Luc's cookie seed lands; nothing needs them running while the feed banks zero priced events.

**T2. Restored prd04-opener-shadow to its ruled schedule — saves ≈ $4.95/mo list.**
Before: one scheduler, `*/10 * * * *` America/Chicago, 4,320 exec/mo. The ruled design (PRD-04 R2/R3) is an hourly :40 baseline with 10-minute polls only inside the opener windows. After: the original scheduler (name kept: `prd04-opener-shadow-10m`) now runs `40 * * * *`, plus six burst schedulers at exact 10-minute density inside the windows — overnight `*/10 22,23,0,1` (window 22:30–01:30 CT), morning `*/10 9-12` plus the `0 13` close poll (window 09:00–13:00 CT), NFL Wednesday `*/10 13-15` plus `0 16` (window 12:00–16:00, first hour covered by the morning burst), NFL Sunday `*/10 7,8` (window 07:30–10:00, last hour covered by the morning burst). In-window density is unchanged — every 10 minutes, same as today. Total 2,333 exec/mo. A handful of edge polls land just outside the window edges (22:00–22:20, 01:30–01:50, Sun 07:00–07:20); the job gates cohorts by its own clock, so those runs behave as baseline polls. Verified end to end: a forced run through a new burst scheduler completed successfully (102s, the job's normal runtime). Cost of the six new definitions: $0.60/mo, already netted in the run-rate below.

**T3. res11-shadow memory 4 GiB → 1.5 GiB — saves ≈ $1.91/mo list.**
Measured first: Cloud Monitoring p99 memory usage across all of today's executions peaks at **0.675 GiB (725 MB)** — under 1 GiB with margin, so the conservative 1.5 GiB step was taken (2.2× headroom). (The round figure that circulated earlier, "under 250 MB," does not match the measurement; 1 GiB would have left only 1.4× headroom and was not used.) The job's full config diff before/after is exactly one line — memory `4Gi → 1.5Gi`; image (`res11-shadow-20261116`), args (`-m ev.res11_shadow`), env including `RES11_SHADOW_ARMED=1`, secrets, and timeouts are byte-identical, and the scheduler (every 30 min) is untouched. Verified by output: the first run under the new config (forced through the existing scheduler) succeeded in 182s, in line with its pre-change durations (207–225s). The Dec 13 evidence stream is uninterrupted.

**T4. First-scorer banking hours — saves ≈ $3.30/mo list.**
`first-scorer-nba` and `first-scorer-nfl` schedulers: `*/15 * * * *` Etc/UTC → `*/15 0-5,13-23 * * *` Etc/UTC, i.e. firing 07:00–24:00 CT. All days kept, full 15-minute density kept across every hour in which either league plays. No NBA or NFL game tips between 00:00 and 07:00 CT; those 28 firings a day banked a frozen board. Executions 2,880 → 2,040 per job per month.

**T5. Alt-ladder extract overnight — saves ≈ $2.36/mo list.**
`ev-alt-ladder-extract-q15`: `*/15 * * * *` → `*/15 0,8-23 * * *` America/Chicago. The 01:00–07:45 CT firings are dropped; the 00:xx hour is kept for late West-coast ladders, and full density resumes at 08:00 CT, ahead of every pre-game window the early-December ladder retest needs.

**T6. Deleted one scheduler — saves $0.10/mo.**
`mlb-kalshi-rfq-recorder-demo-once`: a one-time demo dated Oct 26, 2026 whose own description reads "ONE-TIME demo RFQ recorder run… DELETE a[fter]". Deleted after the archive below was banked; verified gone.

**Archive before any deletion:** all 58 paused definitions were dumped in full to `deploy/paused_schedulers_archive_2026-11-16.json` in the repo and to `gs://concrete-crow-445205-m4-mlb-data/OPS/cost-audit-2026-11-16/paused_schedulers_archive.json`. Any deleted or changed definition can be recreated from that file verbatim.

**Total applied: ≈ $28.67/mo at list prices, ≈ $33/mo realized, ongoing.** Scheduler definitions net +$0.50/mo (six created, one deleted) is already counted against this in the run-rate below.

### Withheld — named, not touched

- **novig-maker-study (~$66.46/mo list, the largest line in the stack).** NOV-03's window closes Nov 28; changing its cadence or runtime mid-window would distort the measurement it exists to make. It falls away on its own in 12 days; the Nov 28/29 disable obligation already exists.
- **The AUT-01 capture set** — `novig-paper-executor-nba` ($8.43), `novig-paper-executor-nhl` ($4.28), `novig-paper-executor` ($2.87), `autopilot-shadow` (~$0.08), `closing-panel` (~$0.08). Scored Dec 1; schedulers carry a Nov 29 review/disable date. **This includes a correction to a claim that reached Luc earlier today: the plain `novig-paper-executor` is not an unmonitored third variant.** The design record (aut-01-captures-setup-2026-11-15.md) names it as the NFL executor whose three game-window schedulers (`-sweep-weekly`, `-sun-am`, `-sun-rest`) were the template for the NBA/NHL pair; it ran 64 executions in November, all passing into the same shared shadow ledger the Dec 1 scoring reads (182 banked chunks on Nov 15, 94 on Nov 16). Removing it would have cut NFL rows out of the capture mid-window. It stays.
- **res11-shadow cadence** (Dec 13 judgment) — only memory changed; see T3.
- **NBA accumulator and prop feeds** — `nba-injury-bank`, `odds-bank-nba-props`, `prop-clv-close-nba`, `bp-live-nba`, `nba-official-capture` — until the Dec 15 gate.
- **PRD-04 in-window polling density** — preserved exactly (Nov 24 / Dec 16 reads); only off-window behavior changed.
- **novig-shadow-nfl ($5.33/mo)** — NOV-01 is dead, but its holdout reads Nov 24. Revisit after that date.
- **The 57 remaining paused schedulers ($5.70/mo)** — these are the MLB offseason park, and the park is deliberate: `deploy/pause_mlb_offseason.sh` and `deploy/resume_mlb_season.sh` are the fleet's own scripts for exactly this set, and MLB re-admission is dated Feb 1, 2027. They are archived in full (above), so deleting them is recoverable in minutes — but it is a "delete the spring fleet and rebuild it from the archive" decision, not waste removal. **Luc's call.** (The one deletion made, T6, was a past-dated demo whose own label asked for deletion.)
- **nhl-early-market-log ($3.31/mo)** — fires every 30 min around the clock; its overnight points may be the study's subject (early-market movement), and it has a Jan 15 checkpoint. Flagged here as the next candidate for an overnight trim at that checkpoint, not touched now.

## Job 3 — Free and cheaper alternatives

1. **Odds-bank scheduler consolidation — saves ~$2.80/mo; recommendation, needs Luc's call.** The 34 odds-bank definitions exist because each daily time got its own scheduler, but cron can list hours in one expression: the props pattern (10 fires/day) collapses to 2 definitions and the game-lines pattern (6/day) to 2, with **provably identical fire times** (the simulator used for this audit can diff the fire sets before anyone touches anything). Not applied in this pass: one member of the family, `odds-bank-nba-props`, sits inside the Dec 15 NBA exclusion's blast radius, and splitting the family to save $2 while leaving its biggest member behind is worse than one clean decision after Dec 15.
2. **Fleet-wide scheduler fan-out — not recommended at current scale.** One dispatcher scheduler running target jobs would trade a $0.10/mo flat definition for a ~$0.0015 dispatcher execution per fire. It pays only for low-frequency jobs and nets roughly $3/mo across the whole fleet, against a new single point of failure for every evidence window we run. The math may flip if definitions ever number in the high hundreds.
3. **Move small daily jobs onto infrastructure already paid for — needs Luc's call.** The always-on Discord bot service (~$6.90/mo of idle rent) and this VM's health-check cron pattern (which already keeps the backfill chainer and the daily retrospective alive at $0 marginal GCP cost) could absorb the small daily/weekly jobs (refresh-data, tweet, settle/report class, ~$2–4/mo of job + definition cost). Not applied: VM durability depends on health-check crons by design, and several of those jobs sit next to gated pipelines. The saving is real but small; the failure mode changes shape.
4. **The Discord bot itself — no free alternative exists.** A Discord bot needs a persistent gateway connection; scale-to-zero breaks it. The min-instance rent is the cost of the bot existing. It could move onto this VM (which is already always-on) — that is a real option worth ~$6.90/mo, but it re-platforms a live user-facing service; **Luc's call**, not an infra trim.
5. **Kalshi's public API — already the free route, already in use.** The Kalshi bankers and the AUT-11 mapping ride it at $0. No paid consumer duplicates it.
6. **ParlayAPI ($20/mo, already paid) vs the bp-live scrapers (~$10.20/mo list of compute).** Whether the existing subscription's panel covers the same books and markets the BettingPros scrapers bank is a coverage question, not an infra swap — if it does, the scrapers are paying compute to duplicate a paid feed; if it doesn't, they're the only source. Flagged for a coverage check; changing collection on a guess would alter what the screens and studies read. **Luc's call** after that check.
7. **Cloud SQL ($9.40/mo) and Secret Manager (~$1/mo) — no honest free alternative.** The database is already the smallest tier and is the product's data layer. Secret Manager cost scales with how often jobs start; the trims above shave it incidentally.

## Post-trim run-rate (built from the bill, method above)

| Line | Pre-trim | Post-trim |
|---|---:|---:|
| Scheduler-driven jobs (list) | $213.29/mo | $184.62/mo |
| — of which maker study (ends Nov 28) | $66.46 | $66.46 |
| Jobs after Nov 28 (list) | $146.83 | **$118.16** |
| Scheduler definitions | $19.00 (193) | $19.50 (198) |
| Cloud SQL / storage / secrets / registry | ~$11.80 | ~$11.80 |
| Services (bot + site) | ~$7 | ~$7 |

Realized view: November will land near Google's $125.80 forecast plus the back-half effect of the Nov 16 fleet (the forecast base barely contains it), minus roughly half a month of trim savings. **December, if nothing else changes, runs ≈ $170–180 all-in realized** — that is the honest cost of the fleet as currently armed, and it is the number the dated gates then cut into: the AUT-01 set (~$15.7/mo list) resolves at the Dec 1 scoring, the PRD-04 shadow (~$5.8) at the Nov 24 read, RES-11 (~$8.5) at the Dec 13 judgment, and the NBA feeds at Dec 15. If those land as scheduled, January's steady state is ≈ $135–145 realized, before any decision on the MLB park ($5.70), the bot re-platform (~$6.90), or the odds-bank consolidation ($2.80).

## Verification log

- bb-live schedulers: describe after pause — all six PAUSED.
- Demo scheduler: describe after delete — NOT_FOUND.
- PRD-04: all seven schedulers ENABLED with the schedules above; forced run via `prd04-opener-shadow-burst-morning-close` → execution `prd04-opener-shadow-nr5sz`, succeeded, 102s.
- res11-shadow: config diff = memory line only; forced run via `res11-shadow-30m` → execution `res11-shadow-tw8t7`, succeeded, 182s, under the 1.5 GiB config.
- first-scorer / alt-ladder schedulers: describe after update — new crons in place, ENABLED.
- Scheduler census after: 198 total, 135 enabled, 63 paused.
- Nothing in the exclusion set was modified: maker study, AUT-01 capture set, res11 cadence, PRD-04 in-window density, NBA feeds — all verified untouched by comparing the before/after scheduler dumps outside the named targets.


---

## Addendum (Nov 16, 2026, later): the 57-scheduler MLB park deletion — DONE

Luc decided to delete the park and relaunch in March, then fixed the date: **March 1, 2027**.

Process note: the first deletion lane halted before acting because its inspection of this audit's archive file (deploy/paused_schedulers_archive_2026-11-16.json) was flagged by a prompt-injection check. Nothing was deleted on the basis of that file. The parent completed the work through an independent path:

- The flagged archive was confirmed **untracked in git** (never committed, never pushed). It contains scheduler API-key headers; its repo working-tree copy has been removed. The bucket copy remains under OPS/cost-audit-2026-11-16/ but is superseded as a restore source by the fresh dump below.
- The deletion set was derived **entirely from live state**: schedulers in PAUSED state named mlb-* or parlay-accum-mlb-* = exactly 57. The only other paused jobs (6 bb-live-*) were left untouched.
- Fresh full definitions were dumped from the live system to `gs://concrete-crow-445205-m4-mlb-data/OPS/cost-audit-2026-11-16/mlb_schedulers_fresh_2026-11-16.json` (50,942 bytes, sha256 43603de139c7d93a; local copy at ~/workspace/beezy/). All 57 are httpTarget jobs.
- Finding: **none of the 57 carries the [offseason-paused:] description marker** the repo's pause/resume scripts rely on, so deploy/resume_mlb_season.sh would have resumed nothing. deploy/relaunch_mlb_schedulers.py (recreate-from-definitions, idempotent, --only / --dry-run / --resume) supersedes the marker flow for this set.
- Round trip proven before the mass deletion: mlb-reset-and-run-once was deleted, recreated by the script, and verified field-for-field against the archive (schedule, timeZone, attemptDeadline, retryConfig, target URI/method/body/headers all matched; landed PAUSED).
- Mass deletion: **57 deleted, 0 failures.** Final scheduler state: **141 total (135 ENABLED, 6 PAUSED — the bb-live set)**. The Cloud Run jobs the schedulers pointed at remain in place, idle at $0.
- Relaunch: cron `mlb-scheduler-relaunch-mar1` fires Mon Mar 1, 2027, 09:00 CT, runs the script with --resume (fleet returns ENABLED, its in-season state), verifies the count, and reports to Luc's side chat.
