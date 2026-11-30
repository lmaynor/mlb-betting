# Final merge batch — Nov 13, 2026 (late evening)

Authorized by Luc 20:49 CT Nov 13, 2026 ("Do everything and let's do the merge").
Scope: the DEC replacements, NOV-02/03, the three MIN ingestion PRs, IA-03, IA-04,
OPS-01 code, and the DEC-08 Dockerfile fix, in the prescribed order.
Starting main: `60d2f93b1f39faad9a3fde60031a32a82fb5e28d`.
**Final main: `682e53155d0d561de15b580084eaa18f1f52817e`. Open PRs remaining: none.**

## Result: 12 of 12 merged; 3 superseded originals closed

Every merge was re-read immediately before merging with `expectedHeadSha` pinned
to the live head. All merges were executed by this run; no parallel merges by Luc
were observed during the batch (each post-merge main head matched this run's own
merge commit chain).

| Order | PR | Item | Result | Merge commit |
|---|---|---|---|---|
| 1 | #290 | DEC-02 replacement | MERGED | `241473f49502a5f3163e3bcd4101872c980ad4cf` |
| 1b | #274 | DEC-02 original | CLOSED as superseded (comment records #290 + merge commit) | — |
| 2 | #293 | DEC-00 join-audit cleanup replacement | MERGED (base retargeted from `feat/decisions-availability-repl` to main after #290 landed; head unchanged, diff stayed 23 files) | `c6d2adcb32ca4fb6273acccc1acb74fe6fd2e7bc` |
| 2b | #287 | join-audit cleanup original | CLOSED as superseded | — |
| 3 | #292 | DEC-03 replacement | MERGED | `5963b921722931b5d7803d3044764bdb0cd3a11b` |
| 3b | #278 | DEC-03 original | CLOSED as superseded | — |
| 4 | #281 | NOV-02 NBA taker wiring | MERGED | `f7f9679643b9511dc39c686ef62f4b3b5cc51135` |
| 5 | #285 | NOV-03 maker falsification module | MERGED (base retargeted from `feat/novig-nba-taker-wiring` to main after #281 landed; diff shrank to its own 3 files). **Study stays disarmed: `STUDY_ARMED = False`; this merge does not launch it. Launch remains Luc's call.** | `7be2b672ae00620de215c06cb9e0920725de1a45` |
| 6 | #282 | MIN-06 alias disambiguation | MERGED | `54cd0bc6c72e766c67f113db0032c8f78d6bab01` |
| 7 | #286 | MIN-07 injury-PDF ingestion | MERGED | `f9db56a11af11c53d52a38941f3694971d42befb` |
| 8 | #288 | MIN-08 official T-60 capture | MERGED (base was already main; branch carries MIN-07 content identical to what #286 landed, merge clean) | `22fc0f1edf006e1cd209a09545ab27c3fde051dc` |
| 9 | #283 | IA-03 per-page design pass | MERGED — note: live head `6917f9fd6267` and 30 changed files differ from the build record (7916ff3f, 14 files); the file list was inspected before merging and is exactly the IA-03 presentation scope (beezy-vip app pages + matching test updates, symmetric copy/casing edits, no logic/backend files) | `a60b352a8443c0d782b1a91c1cb6598ef8b80d81` |
| 10 | #291 | IA-04 card logo league+abbrev mapping | MERGED (head `2128617c9e` as recorded) | `c8d1c7bb55da874677a722307f84655914c3b595` |
| 11 | #284 | OPS-01 BestBook token/monitor/history code | MERGED (code only; **feed restore still blocked on Luc's browser-issued `bb` cookie seed**, unchanged) | `9c6710b09f3c6c175f7c62477cbe9edf2c86cfe9` |
| 12 | #289 | DEC-08 Dockerfile fix (+2 COPY lines) | MERGED | `682e53155d0d561de15b580084eaa18f1f52817e` |

Hard limits observed: ENFORCE_TIERS untouched (Luc's launch call). Nothing forced;
no PR conflicted or failed checks — every PR read clean or unstable (mergeable,
never dirty) at merge time.

## DEC-08 post-merge steps (per dec-08-dockerfile-fix-2026-11-13.md)

1. **Image rebuild DONE:** `deploy/build_all_images.sh` with `SKIP_PROD=1` from a
   clean checkout of new main. Cloud Build `604c1ec0-fbb1-43b4-a7e6-82c0fee48326`
   SUCCESS (49s). Commit `682e531` -> digest
   `sha256:c5361353b89ec7e9bec5a9ffde098bbf833929838e3c3921da54c62b7ea501d6`,
   tagged onto `mlb-betting-feeds:latest`, `mlb-betting-ev:shadow`,
   `mlb-betting-bp-crawl:latest`. Production tag `mlb-betting:latest` untouched;
   the Cloud Run service was not redeployed (script design).
2. **Manual executions (all four jobs, on the new image):**
   - `first-scorer-nba` — execution `first-scorer-nba-f4jkg` SUCCEEDED.
   - `first-scorer-nfl` — execution `first-scorer-nfl-qt84f` SUCCEEDED.
   - `first-scorer-outcomes-nfl` — execution `first-scorer-outcomes-nfl-fl5jw`
     SUCCEEDED.
   - `first-scorer-outcomes-nba` — execution `first-scorer-outcomes-nba-8qkcq`
     SUCCEEDED (completed after ledger first write; ~14 min for the 9-season
     PBP derivation).
3. **Banked output verified:**
   - Price banking: both runs wrote fresh `FirstScorer/<sport>/latest.json`
     (NBA 2026-11-14T05:22:19Z, NFL 05:24:03Z) with the API reached
     (credits_spent 1 each, credits_remaining ~75.2k). **events_targeted 0 /
     games_priced 0 is a timing artifact, not a failure:** the runs executed at
     ~23:20 CT Friday, when no NBA tip or NFL kickoff sits inside the
     T-120/T-30/T-5 snapshot windows (NBA tips were hours past; NFL is Sunday).
     The container-start failure is proven fixed and the banking path is proven
     end-to-end; priced rows land when the */15 schedulers hit real windows.
   - Outcomes NFL: derived parquets banked for all 9 seasons
     (`FirstScorer/outcomes/americanfootball_nfl/first_td_2018..2026.parquet`).
   - Outcomes NBA: all 9 season parquets banked
     (`FirstScorer/outcomes/basketball_nba/first_basket_2019..2027.parquet`).
4. **Schedulers UNPAUSED:** all four DEC-08 schedulers now ENABLED
   (`first-scorer-nba` */15, `first-scorer-nfl` */15,
   `first-scorer-outcomes-nba` daily 14:30 UTC, `first-scorer-outcomes-nfl`
   daily 14:30 UTC). Left enabled per the checklist: all four manual
   executions are green with banked output, proving the image fix.

## Verification on final main `682e5315` (detached worktree mlb-betting-merge-verify)

- **tsc `--noEmit`: clean**, exit 0.
- **Jest full suite:** 82/83 suites; 1,256 passed / 7 skipped / 2 failed. Both
  failures are the tolerated odds-screen computeMiddles timing budgets under
  load; standalone re-run of `tests/odds-screen.test.ts` passes **56/56**.
- **Python, pinned `~/workspace/.pra-venv`:** decisions + minutes (aliases,
  injury provenance/banking, official-report capture) + novig + first-scorer +
  bestbook suites: **612 passed, 0 failed**.
- **Production smoke:** /picks 200, /ev 200, /edge 200, /ev/candidates 200,
  /tools 404, /cheat-sheet 308 -> /picks, /results 200. All match the
  established baseline. (/ladders 404 is by design: Ladders is a mode on /ev,
  not a route.)

## Still open by design after this batch

- OPS-01 feed restore: needs Luc's `bb` cookie seed, then update the four
  bb-live jobs and confirm `events_priced > 0`.
- NOV-03 launch: Luc's decision + the launch runner (not built).
- DEC-03 two-stage build: Luc's go (RUL-20261113-dec-03-contradiction).
- NHL early-market logger clock-start date: Luc declares.
- MIN-08: entrypoint merged scheduler-ready; no Cloud Run job/scheduler created
  (provisioning is a separate lane, per the MIN build record).
- MIN-07 backfill remainder (Oct 30 partial, Oct 31 partial, Nov 1-12 not
  reached) resumes losslessly with the gated command in
  min-ingestion-builds-2026-11-13.md.
