# RUL-20261116-gcp-cost-optimization — Argon cost optimization consult, VERBATIM

Consult run Nov 16, 2026, 14:04–14:08 CT via the "Beezy fyi" Gemini notebook (new chat).
Packet: the GCP cost inventory (run-rate ~$253/mo gross, ~$248 net of free tier; estimates
from live listings + measured execution medians, billing export unreachable) with the
gated-window constraints (AUT-01 Nov 16–30 scored Dec 1; RES-11 judged Dec 13; NOV-03
closes Nov 28; PRD-04 reads Nov 24 / Dec 16), per Luc's directive: "have Argon optimize
anything costing a lot." Saved verbatim before any summary, per standing rule.
PARENT NOTE (not Argon's text): his T+12d steady-state figure of ~$80–85/mo does NOT
reconcile with his own itemized savings (~$35/mo immediate + ~$68/mo natural expiry of the
maker study lands at ~$150/mo); the gap is unitemized. Treat ~$150 as the supported figure.

---

ARGON COST OPTIMIZATION CONSULT
Reference: Luc's Directive ("preserve compute costs... optimize anything costing a lot")
Target Hurdle: RUL-20261116-mission-refined ($500/month combined net profit sustained 2 consecutive months within 90 days)
Baseline GCP Run-Rate: $253/mo gross ($248/mo net of Cloud Run free tier)

(a) High-Cost Item Optimization Matrix

novig-maker-study | ~$68/mo (runs 27 min every 30 min, 24/7) | HOLD UNCHANGED UNTIL NOV 28. Do not alter mid-window. On Nov 28 at 23:59 UTC, terminate the job. | $0/mo pre-Nov 28; $68/mo post-Nov 28 | High risk if changed now: any mid-window cadence or runtime cut changes resting quote duration and distorts the pre-registered pickoff/markout bars.

prd04-opener-shadow | ~$12/mo (every 10 min, 24/7; 4,320 runs/mo) | Enforce the ruled window schedule: poll every 10 min only during pre-registered opener windows — 22:30–01:30 CT (NBA overnight), 09:00–13:00 CT (NBA/NHL morning), Wed 12:00–16:00 CT & Sun 07:30–10:00 CT (NFL). Drop off-window polling to hourly. | ~$8.20/mo (~68% execution reduction) | Zero risk per Argon: 24/7 10-minute polling was an implementation defect; books post zero openers at 03:30 CT; restricting to true drop windows preserves 100% of the opener cohort.

res11-shadow | ~$10.60/mo (every 30 min, 4 GB RAM) | Right-size container memory from 4 GB to 1 GB (or 1.5 GB). CPU remains 1 vCPU. | ~$6.50/mo (~61% job cost cut) | Zero risk per Argon: intraday price comparisons take <250 MB; memory allocation has no effect on math, detection latency, or sighting timestamps. (Parent note: the <250 MB usage figure is Argon's assertion — verify actual peak usage before applying.)

ev-alt-ladder-extract | ~$12/mo (every 15 min, 24/7) | Pause overnight hours (01:00–07:30 CT) and relax off-peak daytime to 30-min cadence. Maintain 15-min polling only inside T-180m pre-game windows. | ~$6.80/mo (~57% execution reduction) | Negligible risk: FD and Hard Rock alt-ladders do not move overnight; the early-December +200 retest needs accurate pre-game comparisons, not 04:00 CT dormant quotes.

Cloud Scheduler Definitions | $19.00/mo (193 schedulers; 58 paused) | Delete the 58 paused schedulers (dump definitions to deploy/paused_schedulers_archive.json first). Consolidate redundant crons. | ~$5.80/mo ($5.50/mo from paused jobs alone) | Zero risk per Argon: paused schedulers execute zero tasks but still bill $0.10/job/month after the first 3 free.

Duplicate Scrapers (bb-live-* vs bp-live-*) | bundled in hourly scrapers (~$6–$8/mo) | Pause/delete bb-live-* schedulers for leagues where BettingPros or Action Network already bank identical odds panels. | ~$3.50/mo | Zero risk per Argon: redundant polling creates duplicate writes without expanding the book anchor set.

Overnight & Off-Game Jobs | part of baseline feed jobs (~$8–$10/mo) | Blackout odds-bank between 00:30 and 05:00 CT. Gate NFL/NBA first-scorer banking to game days only (starting 4 hours before tip/kickoff). | ~$4.20/mo | Zero risk per Argon: frozen boards at 03:00 CT produce 0 new lines.

(b) Immediate Kills vs. Natural Window Expirations

Kill outright now: 58 paused schedulers ($5.50/mo); the 3rd Novig paper-executor variant (only the NHL and NBA 30-minute executors are authorized for the AUT-01 capture; the third is an unmonitored artifact — delete scheduler and job, ~$2.50/mo); bb-live-* redundant scrapers (~$3.50/mo); overnight 00:30–05:00 CT odds banking (update cron strings, ~$2.20/mo).

Falls away naturally (do not double-count): novig-maker-study (~$68/mo) terminates Nov 28, 2026 at its pre-registered window close (dies if it hits its kill bar; if it passes, it moves to micro-live with event-driven execution, eliminating the continuous loop). AUT-01 Phase 0 capture ($0.08/mo per shadow) closes Nov 30, scored Dec 1. PRD-04 day-8 shadow: first read Nov 24; if all bars pass, the parallel shadow collapses into the live daily card.

(c) Target Monthly Run-Rate and Highest-Yield Change

Glide path per Argon: current $253/mo gross ($248 net). T+24h with immediate actions: ~$218/mo (~$35/mo waste eliminated, maker study preserved). T+12d steady state post-Nov 28: ~$80–$85/mo per Argon (PARENT NOTE: unsupported by his own itemization — supported figure ~$150/mo; see header note). At ~$82/mo compute would drop from 50.6% to 16.4% of the $500 hurdle.

Single change worth the most per unit of risk: restricting prd04-opener-shadow to the ruled opener windows (~$8.20/mo, risk "strictly 0.00" — repairs a job firing 4,320 times/month around the clock when it was designed as a 10-minute burst inside specific posting windows). Second-best: right-sizing res11-shadow 4 GB → 1 GB (~$6.50/mo).

(d) Flagged Traps

Do NOT throttle novig-maker-study before Nov 28 (distorts the pickoff/markout statistics promised for the Nov 28 gate; let it spend its remaining ~$27 and close cleanly). Do NOT lengthen the AUT-01 paper executors' 30-minute cadence before Dec 1 (volume and consensus-age requirements for the Phase 0 pass). Do NOT change res11-shadow cadence before Dec 13 (breaks the first-sighting protocol behind the Dec 13 judgment; memory right-sizing is the safe part). Do NOT widen polling inside PRD-04 opener windows before Nov 24 / Dec 16 (opener eligibility depends on market age and payload freshness; wider in-window polling misses drops). Do NOT starve NBA accumulator feeds before Dec 15 (the NBA gate evaluations are already sample-starved).

Argon's closing offer: he can draft a single script (deploy/prune_gcp_waste.sh) to delete the 58 paused schedulers and downsize res11-shadow's memory in one command to lock in the first ~$12/mo.
