# D6 Dead-code census (Dec 28, 2026)

Item D6 of the Dec 28 fleet list. Census only: nothing was deleted, edited, disabled or deployed. Branch beezy-ops/sonnet-fleet-d6-dead-code-census, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (fetch succeeded). The only repo analysed is lmaynor/mlb-betting as checked out here.

## Read this first

**Scope note (premise gap).** The item says "the repos it names at the top" but names none, and the beezy-ops material lives inside this repo (beezy-ops/ directory, 109 Python lanes) while the registry also refers to a separate beezy-ops repo and VM/desktop checkouts that are not on this Mac. So this census covers exactly one repo, lmaynor/mlb-betting, including its beezy-ops/ tree. Other repos, the VM and the desktop were not looked at.

**What was done.** I built an import graph of every Python module in the product packages (mlb, mlb_core, nba, nfl, nhl, soccer, contest, ev, scripts, main.py, tweet_drafter.py: 740 files, 215,077 lines), walked it from every entry point that git can show (the Docker CMD, the deploy scripts, the GitHub Actions workflows, setup.py), and sorted whatever was not reached by how strong the evidence of deadness is. I also ran the same kind of search over the Next.js app (beezy-vip), the contest app, the Discord bot, the deploy scripts, the beezy-ops/ research lanes and the test suite. I used read-only `gcloud storage ls` to look for recent output files as a "last observed run" signal.

**What it means in plain words.**

- Of 215,077 lines of product Python, 97,741 lines (313 files, 45%) cannot be reached from any entry point visible in git. That is the size of the pool Luc asked about; it is not the size of what is safe to delete.
- Only **2,552 lines in 13 files are provably unreachable** (DEAD-1: nothing anywhere refers to them, checked by name across the whole repo). Another **82,223 lines** are unreachable from every entry point but still named by a test, a doc, a lane script or another dead file (DEAD-2, DEAD-3). Those are strong candidates but not proof, because scripts in this repo are mostly run by hand or by cron on the VM/desktop, where git cannot see.
- **12,966 lines in 40 files look dead from git but are NOT safe to call dead** (UNSETTLED): they are documented Cloud Run jobs or off-GCP runners, and for several I found output files written today or yesterday. Example: nhl/game/early_market.py has no deploy script, but its output under NHL/early_market/ was written 2026-12-28 17:41Z.
- **Deploy-script reachability overstates liveness.** 47,433 of the 117,336 "live" lines are live only because a deploy script names them; whether those Cloud Run jobs still exist was not checked (see "Not checked").
- The biggest single pool is not in the product packages at all: beezy-ops/ holds 116,509 lines of Python in 109 research lanes that no image, scheduler or test references from git. They are archival evidence, so they are UNSETTLED rather than dead.

**Decision needed from Luc.** (1) Authorise the one cheap settling step: run the two read-only commands in "Run sheet" on the VM/desktop and on GCP, so the 40 UNSETTLED and the DEAD-2/3 rows can be matched against real jobs and crons. (2) Decide whether DEAD-1 (about 2,552 lines) may go as a first, low-risk deletion PR. (3) Decide the policy for beezy-ops/ lanes (keep as archive, move to a separate repo, or delete); that policy, not this census, determines whether "half the codebase" is reachable.

## Headline numbers

| Measure | Files | Lines |
|---|---|---|
| Product Python modules analysed | 740 | 215,077 |
| Reached from an entry point (live) | 427 | 117,336 |
|   of which reached from main.py/tweet_drafter.py only | 234 | 69,903 |
|   of which live only via a deploy-script command | 193 | 47,433 |
| Not reached | 313 | 97,741 |
|   DEAD-1 provably unreachable | 13 | 2,552 |
|   DEAD-2 unreachable, named only by tests/docs/lane code/comments | 133 | 34,336 |
|   DEAD-3 reachable only from other dead candidates | 127 | 47,887 |
|   UNSETTLED-A documented job or runner | 20 | 5,793 |
|   UNSETTLED-B imported by an UNSETTLED-A module | 20 | 7,173 |
| Test files whose every product import is a DEAD-1/2/3 module (would die with them) | 41 | 13,371 |
| beezy-ops/ research-lane Python (not reachable from git entry points) | 513 | 116,509 |
| Top-level mod04, mod04c, mod04d packages (not in Docker image) | 28 | 9,999 |
| beezy-vip + contest-app source files unreachable from any route (see Non-Python) | 10 | 584 |

**Total provably-dead lines (the definition-of-done figure): see the Totals section at the end.** In short: 2,552 Python lines (DEAD-1) plus 529 lines of non-Python files (deploy.sh tail, 6 unreferenced beezy-vip components, lib/og.ts, one contest-app component).

## How reachability was judged

### Entry-point inventory used (all from git)

- Dockerfile: CMD gunicorn main:app; COPY of 8 package trees (soccer, mlb, mlb_core, nfl, nhl, contest, nba, ev), main.py, tweet_drafter.py, setup.py, and 8 named scripts (backfill_ev_history, kalshi_rfq_daemon, rfq_tape_finalize, bank_nba_designations, bank_first_scorer, derive_first_scorer_outcomes, bank_action_network, run_res11_stage1). beezy-ops/, tests/, mod04*, and the rest of scripts/ are not in the image.
- deploy/*.sh: 74 files (64 setup_*.sh). 96 modules are named on a non-comment line (job commands such as `--args=-m,ev.prd04_openers`); 83 more appear only in comment lines (they document a job command).
- .github/workflows/an-daily.yml (runs scripts/bank_action_network.py) and build.yml (pytest, compileall). deploy/gha/an-daily.yml is an identical staging copy (diff -q clean).
- ev/dispatcher/table.json: 42 absorbed scheduler entries, a snapshot of live Cloud Scheduler state read on Nov 16, 2026 (34 distinct job names; the file lists job names only, no module mapping).
- beezy-vip/vercel.json: one cron (/api/cron/stripe-reconcile). discord-bot/Dockerfile: node src/index.js.
- Runner manifests: main.py build-all-features builder map, contest/api.py price passes, mlb/analysis/walkforward.py WF_SYS map. All three load modules by string; the graph includes string constants, so they are covered.
- NOT available from git: the real list of Cloud Run jobs and Cloud Scheduler definitions today, VM/desktop crontabs and launchd/systemd units, and any job whose code is inline in its job spec (the N5 capture job runs `python -c exec(env CAPTURE_CODE)` per beezy-ops/min08-provisioning-2026-11-13.md).

### Searches run (named, so each can be re-run)

- S1 AST import graph over all tracked .py files (module-level and function-level imports, relative imports resolved). Tool: a throwaway script in the session scratchpad, not committed.
- S2 string-constant graph: every non-docstring string constant matching a package dotted name or a `pkg/path.py` path becomes an edge. Docstrings and comments are deliberately excluded (an earlier version that counted them wrongly marked 55 modules, 19,062 lines, as live because a comment named them).
- S3 text search of Dockerfile, cloudbuild.yaml, setup.py, deploy/**, .github/** for dotted names and paths; non-comment lines are roots, comment lines are recorded as documentation only.
- S4 test references: tests/**/*.py imports and dotted names. S5 lane references: imports in beezy-ops/, mod04*, beezy-docs/ Python.
- S6 `git grep -lIE` over all non-.py tracked text for each unreached module, three patterns: dotted name, file path, and command form (`-m mod`, `-m,mod`, `python mod`, `python path`).
- S7 for every DEAD-1 row: `git grep -n -w -I -e <file stem>` over the whole repo excluding the file itself (results are in the DEAD-1 Notes). This search is what moved scripts/submit_indexnow.py (read by beezy-vip/tests/aeo.test.ts) and scripts/cleanup_discord.py (RUNBOOKS.md:362) out of DEAD-1.
- S8 dynamic-import check: `git grep -nE "importlib|__import__|runpy|import_module|pkgutil"` outside tests and beezy-ops, plus f-string module-name patterns. Hits are main.py (builders map), contest/api.py, mlb/analysis/walkforward.py, all string-keyed and covered by S2; no f-string module construction found.
- S9 GCS read-only: `gcloud storage ls -l` of 38 output prefixes extracted from string constants of unreached modules (newest object date per prefix). Only used as corroboration, because many prefixes are shared with live writers.
- S10 TypeScript graph for beezy-vip (448 files) and contest-app (89 files): imports with @/ alias, Next.js entry files (page, layout, route, middleware, sitemap, icons) as roots, jest tests separate; every unreachable file then checked by `git grep -F` on its stem.

### What the classes mean and what would prove a row live

- **DEAD-1 provably unreachable.** No import, string, test, deploy line, workflow, doc command or doc mention anywhere in the repo names it (S1-S7). Proof of life would be a non-git caller: a Cloud Run job spec or scheduler running it by path, a VM/desktop cron/launchd entry, or shell history. Confidence HIGH unless it was touched since Nov 28 (then MED, probably work in progress).
- **DEAD-2 unreachable, named elsewhere.** Not reached from any entry point, but named by a test, a doc, a lane script, or a comment/docstring. Proof of life: same non-git caller as above, or a doc that describes the script as still run, or a recent output file. Confidence MED; LOW if touched since Nov 28 or imported by lane code.
- **DEAD-3 reachable only from dead candidates.** Every importer is itself a DEAD-1/2/3 module. It dies when its importers die. Proof of life: a live importer outside git, or evidence an importer is live. Confidence MED; LOW if recent.
- **UNSETTLED-A / -B.** Looks unreached from git but is documented as a Cloud Run job, a CLI in CONTEXT.md/RUNBOOKS.md, named in a deploy-script comment, or has output newer than Dec 20. B rows are imported by an A row. Proof of life: any recent execution (`gcloud run jobs executions list`, scheduler last-run time, or a dated output file). Not classified dead, never guessed.
- "Last touch" is the newest commit on the lineage that changed the file (short sha, date). It is not a run date. "Inbound" lists what names the module: tests, lane-code (beezy-ops/ or other non-package Python), dead-importers, comment/docstring mentions, and docs by folder (ctx = CONTEXT/RUNBOOKS, deploy, hist = docs/ and handoffs/, ops-docs = beezy-docs/ and beezy-ops/ docs, other).

## Cluster summary (unreached product Python, by area)

| Area | Files | DEAD-1 | DEAD-2 | DEAD-3 | UNSETTLED | Total lines |
|---|---|---|---|---|---|---|
| scripts/ | 107 | 2480 | 21971 | 1659 | 916 | 27026 |
| nba.props | 16 | 0 | 473 | 3270 | 1751 | 5494 |
| nhl.props | 18 | 0 | 1369 | 3180 | 153 | 4702 |
| nba.minutes_restriction | 13 | 0 | 0 | 4507 | 0 | 4507 |
| mlb.execution.prophetx | 10 | 0 | 0 | 4200 | 0 | 4200 |
| ev.decisions_prep | 11 | 0 | 0 | 3095 | 837 | 3932 |
| ev.decisions_evals | 9 | 0 | 2640 | 212 | 0 | 2852 |
| nfl.mod04e | 7 | 0 | 400 | 2192 | 0 | 2592 |
| mlb_core.odds.canonical | 10 | 0 | 0 | 2468 | 0 | 2468 |
| nfl.sim | 8 | 0 | 234 | 0 | 2100 | 2334 |
| nba.data | 5 | 0 | 93 | 1641 | 329 | 2063 |
| nfl.props | 4 | 0 | 211 | 361 | 1140 | 1712 |
| nhl.game | 3 | 0 | 292 | 0 | 1390 | 1682 |
| mlb.analysis | 7 | 0 | 1237 | 256 | 0 | 1493 |
| mlb.execution.kalshi | 3 | 0 | 0 | 977 | 494 | 1471 |
| nba.sim | 5 | 0 | 601 | 286 | 527 | 1414 |
| ev.betmgm_under_shadow | 1 | 0 | 0 | 1329 | 0 | 1329 |
| ev.combo_taker_window2 | 1 | 0 | 0 | 1089 | 0 | 1089 |
| ev.betmgm_under_grading | 1 | 0 | 1051 | 0 | 0 | 1051 |
| nfl.models | 3 | 0 | 166 | 382 | 481 | 1029 |
| ev.sgp_proxy_builder | 1 | 0 | 0 | 1009 | 0 | 1009 |
| mlb_core.odds.props_residual | 1 | 0 | 0 | 947 | 0 | 947 |
| ev.kalshi_resting | 1 | 0 | 0 | 940 | 0 | 940 |
| nhl.data | 2 | 0 | 531 | 399 | 0 | 930 |
| nfl.features | 1 | 0 | 0 | 0 | 914 | 914 |
| ev.decisions_availability | 1 | 0 | 0 | 854 | 0 | 854 |
| ev.sgp_book_pricer | 1 | 0 | 0 | 819 | 0 | 819 |
| ev.hurdleledger | 7 | 0 | 120 | 625 | 0 | 745 |

Notable clusters: scripts/ is 107 of the 313 files (one-off research and probe tooling; only 8 of 115 scripts are in the image). mlb/execution/prophetx (4,200 lines) is a ProphetX paper-trading harness whose GCS prefixes ProphetX/ and ProphetX/live_quotes/ are EMPTY, but two dry-run scripts were touched Dec 18, so it may be active work. mlb_core/odds/canonical (2,468 lines) is a canonical-odds ingest whose CanonicalOdds/ prefix is EMPTY. nfl/mod04e (2,592 lines) has empty NFL/mod04e/{inactives,shadow,weather} prefixes. nba/minutes_restriction (4,507 lines) and ev/decisions_* (about 10,400 lines, 3 of those files are UNSETTLED-A job roots) are the MOD/decision-framework evaluation harnesses; tests exist for most of them.

## DEAD-1: provably unreachable (13 files, 2,552 lines)

| Module | File | Lines | Last touch | Inbound evidence | Conf | Notes |
|---|---|---|---|---|---|---|
| scripts.prophetx_freshness_dryrun | scripts/prophetx_freshness_dryrun.py | 729 | 68628cab 2026-12-18 | none | MED | TOUCHED SINCE NOV 28: possibly active work |
| scripts.bettingpros_scraper | scripts/bettingpros_scraper.py | 646 | 60a3f196 2026-06-28 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| scripts.mod04d_walkforward_sanity | scripts/mod04d_walkforward_sanity.py | 242 | 077d98ed 2026-11-25 | none | HIGH |  |
| scripts.prophetx_panel_dryrun | scripts/prophetx_panel_dryrun.py | 231 | 68628cab 2026-12-18 | none | MED | TOUCHED SINCE NOV 28: possibly active work |
| scripts.debug_ops | scripts/debug_ops.py | 191 | 64322250 2026-10-14 | none | HIGH | CONTEXT.md:379 lists it in the repo tree only; no run command |
| scripts.bp_library_gap_backfill | scripts/bp_library_gap_backfill.py | 130 | 729c2e16 2026-11-19 | none | HIGH |  |
| scripts.parlay_probe | scripts/parlay_probe.py | 122 | a70f2210 2026-10-04 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| scripts.kalshi_hist_probe | scripts/kalshi_hist_probe.py | 89 | a089402d 2026-07-23 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| scripts.parlay_catalog_probe | scripts/parlay_catalog_probe.py | 46 | a70f2210 2026-10-04 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| scripts.parlay_props_capture | scripts/parlay_props_capture.py | 43 | 9ba96fbc 2026-10-13 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| mlb.training.retrain_f5_meta | mlb/training/retrain_f5_meta.py | 36 | 6b656599 2026-06-24 | none | HIGH | deprecated stub (mlb/training/retrain_f5_v5.py docstring says so); prose-only mentions CONTEXT.md:277 and deploy/RETRAIN_HR_META_NOTES.md; no caller |
| mlb.training.retrain_hr_meta | mlb/training/retrain_hr_meta.py | 36 | 6b656599 2026-06-24 | none | HIGH | deprecated stub (mlb/training/retrain_hr_v6.py docstring says so); prose-only mentions CONTEXT.md:282 and deploy/RETRAIN_HR_META_NOTES.md; no caller |
| scripts.kalshi_ua_probe | scripts/kalshi_ua_probe.py | 11 | 352c2e19 2026-10-04 | none | HIGH | also in the Nov 11 tech-debt audit unreferenced-scripts list |

## DEAD-2: unreachable from entry points, named by tests/docs/lane code/comments (133 files, 34,336 lines)

| Module | File | Lines | Last touch | Inbound evidence | Conf | Notes |
|---|---|---|---|---|---|---|
| ev.betmgm_under_grading | ev/betmgm_under_grading.py | 1051 | 1d30fb9f 2026-11-19 | tests:1(betmgm_under_grading); docs:ops-docs=5 | MED | GCS newest object: RES17/=EMPTY |
| scripts.discovery_screen | scripts/discovery_screen.py | 922 | d5af0ac5 2026-11-16 | lane-code:5(run_bp_er_screen); docstring/comment-mention-in:2; docs:ops-docs=15 | LOW | GCS newest object: NFL/nflverse/player_stats/=2026-12-28; NFL/nflverse/schedules/=2026-12-28 |
| scripts.mod02_refit_grade | scripts/mod02_refit_grade.py | 884 | 6d717ba7 2026-11-24 | docstring/comment-mention-in:1; docs:ops-docs=1 | MED |  |
| scripts.mod04e_walkforward | scripts/mod04e_walkforward.py | 761 | b9b57e8a 2026-11-25 | tests:2(mod04e_walkforward); docs:hist=1/ops-docs=1 | MED |  |
| scripts.p4_consensus_outlier_replay | scripts/p4_consensus_outlier_replay.py | 709 | 42afd978 2026-11-16 | docs:ops-docs=1 | MED |  |
| scripts.prophetx_paper_clock | scripts/prophetx_paper_clock.py | 692 | 2d52e45b 2026-12-20 | tests:1(prophetx_paper_clock); docstring/comment-mention-in:1; docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| scripts.kalshi_demo_paper_taker | scripts/kalshi_demo_paper_taker.py | 655 | c50dae7d 2026-11-19 | docs:ops-docs=2 | MED | GCS newest object: EVSweep/nfl_props/=2026-12-29 |
| scripts.prophetx_paper_harness | scripts/prophetx_paper_harness.py | 637 | 68628cab 2026-12-18 | docstring/comment-mention-in:1; docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| scripts.bettingpros_hr_backfill | scripts/bettingpros_hr_backfill.py | 620 | ce33438b 2026-06-28 | docs:hist=1 | MED | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| mlb_core.alerts.ladder_alerts | mlb_core/alerts/ladder_alerts.py | 606 | 5dbf9004 2026-11-19 | tests:1(ladder_alerts); docs:ops-docs=2 | MED |  |
| nba.sim.evaluate | nba/sim/evaluate.py | 601 | a55ffd59 2026-11-05 | tests:1(nba_joint_sim); docstring/comment-mention-in:1; docs:hist=1/ops-docs=3 | MED |  |
| scripts.mod03_points_minutes_study | scripts/mod03_points_minutes_study.py | 600 | 17402fed 2026-11-25 | docs:ops-docs=1 | MED |  |
| ev.decisions_evals.eval_availability | ev/decisions_evals/eval_availability.py | 568 | 0bc1e5f3 2026-11-13 | tests:1(decisions_availability); docs:ops-docs=2/other=1 | MED |  |
| ev.decisions_evals.eval_claims | ev/decisions_evals/eval_claims.py | 549 | a7a629f8 2026-11-14 | tests:1(decisions_eval_claims_cache); docs:ops-docs=2 | MED |  |
| nhl.data.score_state | nhl/data/score_state.py | 531 | 352b11a2 2026-11-11 | tests:1(nhl_score_state); docs:ops-docs=2 | MED |  |
| nhl.props.saves_pull_audit | nhl/props/saves_pull_audit.py | 520 | 075af616 2026-11-11 | tests:1(nhl_saves_pull_audit); docs:ops-docs=1 | MED |  |
| scripts.kalshi_rfq_fill_test | scripts/kalshi_rfq_fill_test.py | 509 | 4d9599cf 2026-11-26 | tests:1(rfq_fill_test); docs:ops-docs=12 | MED | GCS newest object: EVSweep/nfl_props/=2026-12-29 |
| ev.decisions_evals.eval_ladder | ev/decisions_evals/eval_ladder.py | 472 | 1dbab38f 2026-11-13 | tests:2(decisions_ladder_adjudicator) | MED |  |
| scripts.mod03_combo_joint_grade | scripts/mod03_combo_joint_grade.py | 470 | bc3ac8a1 2026-11-25 | docs:ops-docs=1 | MED |  |
| scripts.build_n2_normals_v2 | scripts/build_n2_normals_v2.py | 449 | 0bc1e5f3 2026-11-13 | docs:ops-docs=1/other=1 | MED |  |
| scripts.setup_discord | scripts/setup_discord.py | 444 | 6b656599 2026-06-24 | docs:hist=1 | MED |  |
| scripts.nba_bettingpros_price_test | scripts/nba_bettingpros_price_test.py | 442 | 81b17a7e 2026-10-24 | docs:hist=2 | MED |  |
| scripts.bettingpros_hr_api | scripts/bettingpros_hr_api.py | 431 | 0b60af99 2026-06-28 | docs:ops-docs=1 | MED |  |
| scripts.prophetx_live_quotes | scripts/prophetx_live_quotes.py | 423 | 42621989 2026-12-11 | tests:1(prophetx_live_quotes); docstring/comment-mention-in:1; docs:ops-docs=3 | LOW | GCS newest object: ProphetX/live_quotes/=EMPTY; TOUCHED SINCE NOV 28: possibly active work |
| scripts.mod04b_shadow_bank | scripts/mod04b_shadow_bank.py | 414 | 1af88578 2026-11-25 | tests:1(mod04b_shadow_bank); docs:ops-docs=3 | MED |  |
| scripts.distribution_pop_screen | scripts/distribution_pop_screen.py | 409 | fba21a3f 2026-11-16 | lane-code:3(ddtd_reprice); docs:ops-docs=2 | LOW |  |
| mlb.training.backtest_innings_windows | mlb/training/backtest_innings_windows.py | 401 | 64771587 2026-08-17 | docs:hist=1 | MED |  |
| scripts.minutes_arm_t_run | scripts/minutes_arm_t_run.py | 391 | 56d65416 2026-11-13 | tests:1(minutes_graded); docstring/comment-mention-in:1; docs:ops-docs=5 | MED |  |
| scripts.discovery_screen_res12 | scripts/discovery_screen_res12.py | 384 | 30135e30 2026-11-18 | tests:1(sgp_and_waterfall); docs:ops-docs=4 | MED |  |
| mlb.analysis.sgp_proxy_scanner | mlb/analysis/sgp_proxy_scanner.py | 371 | 84443453 2026-10-21 | tests:1(sgp_proxy_scanner) | MED |  |
| ev.decisions_evals.eval_corrections | ev/decisions_evals/eval_corrections.py | 356 | 0d791736 2026-11-13 | tests:1(decisions_correction_sentinel) | MED |  |
| scripts.mod04g_fit_sigma | scripts/mod04g_fit_sigma.py | 349 | fdf69ffd 2026-11-25 | docs:ops-docs=1 | MED |  |
| scripts.canonical_translate | scripts/canonical_translate.py | 320 | 543b2997 2026-11-19 | docs:ops-docs=1 | MED | GCS newest object: Futures/kalshi/=EMPTY |
| scripts.contest_halftime_capture | scripts/contest_halftime_capture.py | 311 | 415eba30 2026-11-16 | tests:1(conhalftime_capture); docs:ctx=1/hist=2/other=1 | MED |  |
| nba.props.official_availability | nba/props/official_availability.py | 308 | 476d74a4 2026-10-16 | tests:1(nba_official_availability); docstring/comment-mention-in:1; docs:ctx=1/hist=3/ops-docs=1 | MED | GCS newest object: NBA/injuries/official/=2026-11-14 |
| scripts.lambda_crossing_eval | scripts/lambda_crossing_eval.py | 307 | 2dbe5193 2026-11-18 | docs:ops-docs=6 | MED |  |
| scripts.contest_sportsbook_research | scripts/contest_sportsbook_research.py | 299 | 5ca2c90d 2026-11-17 | docs:hist=3/other=1 | MED |  |
| scripts.sgp_empirical_rho | scripts/sgp_empirical_rho.py | 299 | 3b810753 2026-10-21 | docstring/comment-mention-in:1; docs:hist=2 | MED |  |
| scripts.mm_longshot | scripts/mm_longshot.py | 293 | 5db320a2 2026-10-13 | tests:1(mm_longshot); docs:ctx=1/hist=1/ops-docs=1 | MED |  |
| nhl.game.evaluate | nhl/game/evaluate.py | 292 | 331fdfbf 2026-11-01 | tests:2(game_models_real_shapes); docs:ops-docs=5 | MED |  |
| scripts.kalshi_rfq_v2_validation | scripts/kalshi_rfq_v2_validation.py | 286 | c28c6619 2026-11-24 | docs:ops-docs=1 | MED |  |
| nfl.game.weather_totals | nfl/game/weather_totals.py | 284 | f0246bec 2026-11-11 | tests:1(nfl_weather_totals); docs:ops-docs=1 | MED |  |
| mlb_core.risk.residual | mlb_core/risk/residual.py | 272 | bdf7a288 2026-11-11 | tests:1(residual_d2) | MED |  |
| ev.decisions_evals.eval_compliance | ev/decisions_evals/eval_compliance.py | 270 | 3db0c59e 2026-11-13 | tests:1(compliance_gate); docs:other=1 | MED |  |
| scripts.harvest_sgp_quotes | scripts/harvest_sgp_quotes.py | 266 | 331fdfbf 2026-11-01 | tests:1(sgp_harvest); docs:ops-docs=1/other=1 | MED |  |
| scripts.kalshi_sgp_rho | scripts/kalshi_sgp_rho.py | 265 | 63a5d48f 2026-11-11 | tests:1(kalshi_sgp_rho); docstring/comment-mention-in:1; docs:hist=1/ops-docs=10 | MED |  |
| scripts.mod04b_saves_backtest | scripts/mod04b_saves_backtest.py | 264 | 1af88578 2026-11-25 | tests:2(mod04b_backtests); docs:ops-docs=1 | MED |  |
| scripts.nfl_banked_lines | scripts/nfl_banked_lines.py | 259 | b4ee92c2 2026-10-14 | docstring/comment-mention-in:1; docs:ctx=1/hist=1/ops-docs=2/other=1 | MED |  |
| nhl.props.score | nhl/props/score.py | 249 | a769458a 2026-10-14 | tests:1(nhl_props_score); docstring/comment-mention-in:1; docs:hist=1 | MED | GCS newest object: EVSweep/=EMPTY |
| ev.decisions_evals.eval_settlement | ev/decisions_evals/eval_settlement.py | 248 | d8db927d 2026-11-13 | tests:1(settlement_auditor); docs:other=1 | MED |  |
| ev.novig.waterfall | ev/novig/waterfall.py | 245 | 5815fe9b 2026-11-18 | tests:1(sgp_and_waterfall); docs:ops-docs=12 | MED |  |
| scripts.mod03_nfl_match_grade | scripts/mod03_nfl_match_grade.py | 243 | 8811aa91 2026-11-25 | docs:ops-docs=1 | MED | GCS newest object: EVSweep/nfl_props/archive/=2026-12-29 |
| scripts.mod04g_shadow_bank | scripts/mod04g_shadow_bank.py | 230 | fdf69ffd 2026-11-25 | docs:ops-docs=1 | MED |  |
| scripts.derive_status_designations | scripts/derive_status_designations.py | 228 | 0bc1e5f3 2026-11-13 | tests:1(decisions_availability_fixture); docs:ops-docs=1/other=1 | MED |  |
| nhl.props.saves_workload | nhl/props/saves_workload.py | 226 | ddb46a0f 2026-11-13 | tests:1(nhl_saves_workload); docs:ops-docs=1 | MED |  |
| scripts.rfq_filter_shadow_proof | scripts/rfq_filter_shadow_proof.py | 225 | 2fd644e8 2026-11-26 | tests:1(rfq_ingest_filter); docs:ops-docs=2 | MED |  |
| mlb.analysis.verify_odds_history | mlb/analysis/verify_odds_history.py | 218 | 8b1de508 2026-06-30 | tests:1(verify_odds_history) | MED |  |
| scripts.pooled_shift_probe | scripts/pooled_shift_probe.py | 216 | 8e5eb384 2026-10-16 | tests:1(pooled_shift_probe_outcome); docs:hist=2 | MED |  |
| nhl.props.eval_toi_splits | nhl/props/eval_toi_splits.py | 213 | 031bc5aa 2026-11-05 | tests:1(nhl_toi_feat); docstring/comment-mention-in:1; docs:ctx=1/hist=1/ops-docs=4 | MED |  |
| nfl.props.residual | nfl/props/residual.py | 211 | 51b3e263 2026-11-11 | tests:1(props_residual); docstring/comment-mention-in:1; docs:ctx=1/hist=2/ops-docs=6 | MED |  |
| scripts.mod04b_sog_backtest | scripts/mod04b_sog_backtest.py | 209 | 1af88578 2026-11-25 | tests:1(mod04b_backtests); docs:ops-docs=1 | MED |  |
| mlb.analysis.model_vs_market | mlb/analysis/model_vs_market.py | 209 | dc0ad0ce 2026-07-01 | docs:hist=1 | MED |  |
| scripts.bettingpros_multisport_probe | scripts/bettingpros_multisport_probe.py | 208 | 3c6e0a2d 2026-10-14 | tests:1(bettingpros_multisport_probe); docs:hist=1 | MED |  |
| scripts.kalshi_resting_daemon | scripts/kalshi_resting_daemon.py | 206 | 5768310d 2026-11-11 | tests:1(kalshi_resting); docs:ops-docs=2 | MED | GCS newest object: EVSweep/nfl_props/=2026-12-29 |
| scripts.kalshi_explore | scripts/kalshi_explore.py | 203 | 5af8e7bf 2026-07-23 | docs:ops-docs=1 | MED | also in the Nov 11 tech-debt audit unreferenced-scripts list |
| nfl.mod04e.weather_bank | nfl/mod04e/weather_bank.py | 201 | ff4335b8 2026-11-25 | tests:1(mod04e_weather_bank); docs:ops-docs=1 | MED | GCS newest object: NFL/mod04e/weather/=EMPTY |
| nfl.mod04e.shadow | nfl/mod04e/shadow.py | 199 | ff4335b8 2026-11-25 | tests:1(mod04e_shadow); docs:hist=1/ops-docs=2 | MED | GCS newest object: NFL/mod04e/shadow/=EMPTY |
| nba.odds.parlay_historical | nba/odds/parlay_historical.py | 197 | 331fdfbf 2026-11-01 | tests:2(parlay_budget); lane-code:1(config); docstring/comment-mention-in:2; docs:ctx=1/hist=3/ops-docs=1 | LOW |  |
| scripts.kalshi_rfq_taker_replay | scripts/kalshi_rfq_taker_replay.py | 193 | f6030df4 2026-11-24 | lane-code:1(gating); docs:ops-docs=8 | LOW |  |
| ev.tail_taker_layer | ev/tail_taker_layer.py | 190 | fb94efeb 2026-11-18 | tests:1(tail_and_combo_taker); docs:ops-docs=10 | MED |  |
| scripts.mod04d_bank_shadow | scripts/mod04d_bank_shadow.py | 187 | 0d77cfd2 2026-11-25 | tests:1(mod04d_shadow); docs:ops-docs=1 | MED |  |
| scripts.grade_first_scorer | scripts/grade_first_scorer.py | 185 | cc9656a0 2026-11-16 | docs:ops-docs=1 | MED | GCS newest object: FirstScorer/grades/=2026-12-07; NBA/hoopr/player_boxscores/=2026-12-28 |
| scripts.prophetx_crosswalk | scripts/prophetx_crosswalk.py | 184 | 68628cab 2026-12-18 | docstring/comment-mention-in:1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nfl.sim.script_state | nfl/sim/script_state.py | 181 | c347a26d 2026-11-04 | tests:1(nfl_sim); docs:hist=1/ops-docs=3 | MED |  |
| mlb.analysis.bakeoff_report | mlb/analysis/bakeoff_report.py | 181 | b9d53a63 2026-08-17 | docs:hist=2 | MED |  |
| ev.decisions_evals.eval_weather | ev/decisions_evals/eval_weather.py | 177 | a500d823 2026-11-13 | tests:1(decisions_weather); docs:other=1 | MED |  |
| scripts.nfl_model_vs_market | scripts/nfl_model_vs_market.py | 170 | e9e6f074 2026-10-14 | tests:1(nfl_model_vs_market); docs:ctx=1/hist=1/ops-docs=1/other=1 | MED |  |
| mlb.analysis.alt_line_scan | mlb/analysis/alt_line_scan.py | 169 | 2bdcda4e 2026-07-04 | tests:1(book_vig_survival) | MED |  |
| scripts.kalshi_resting_replay | scripts/kalshi_resting_replay.py | 168 | 453b2f42 2026-11-11 | docs:ops-docs=3 | MED |  |
| scripts.nhl_engine_vs_market | scripts/nhl_engine_vs_market.py | 168 | fafea3a2 2026-11-01 | docs:ctx=1/hist=1 | MED |  |
| scripts.minutes_arm_t_backtest | scripts/minutes_arm_t_backtest.py | 167 | 746949a7 2026-11-11 | docs:ops-docs=3 | MED |  |
| nfl.models.ablation | nfl/models/ablation.py | 166 | dfcbd16f 2026-10-16 | docs:ctx=1/hist=2/other=1 | MED |  |
| scripts.props_forward_audit | scripts/props_forward_audit.py | 165 | 686ab3ec 2026-11-02 | docs:ctx=1/hist=2 | MED | GCS newest object: EVSweep/=EMPTY |
| nba.props.residual | nba/props/residual.py | 165 | 6e38fd73 2026-11-04 | tests:1(props_residual); docs:ctx=1/hist=2/ops-docs=4 | MED |  |
| scripts.probe_action_network_league | scripts/probe_action_network_league.py | 161 | 5fb138e0 2026-11-16 | docstring/comment-mention-in:1; docs:ops-docs=2 | MED |  |
| nhl.props.eval_serving | nhl/props/eval_serving.py | 161 | 12798aaa 2026-11-01 | docs:ops-docs=2 | MED |  |
| scripts.futures_sleeve_shadow | scripts/futures_sleeve_shadow.py | 158 | cae52c39 2026-11-19 | tests:1(futures_board_feed); docs:ops-docs=3 | MED | GCS newest object: Futures/sleeve_shadow/=EMPTY |
| scripts.contest_history_pull | scripts/contest_history_pull.py | 157 | 5ca2c90d 2026-11-17 | docstring/comment-mention-in:1; docs:hist=2/other=1 | MED |  |
| scripts.build_ncaab_logo_map | scripts/build_ncaab_logo_map.py | 155 | 2128617c 2026-11-13 | docs:ops-docs=1/other=1 | MED |  |
| scripts.maker_settlement_scorecard | scripts/maker_settlement_scorecard.py | 149 | 0fa173c5 2026-11-24 | tests:1(maker_settlement); docs:ops-docs=2 | MED |  |
| scripts.bettingpros_api | scripts/bettingpros_api.py | 145 | 30fa9020 2026-06-29 | docstring/comment-mention-in:1; docs:hist=2/ops-docs=1 | MED |  |
| ev.news_sniper | ev/news_sniper.py | 145 | 30135e30 2026-11-18 | tests:1(sgp_and_waterfall); docs:ops-docs=6 | MED |  |
| scripts.build_minutes_alias_crosswalk | scripts/build_minutes_alias_crosswalk.py | 144 | 65eec9c1 2026-11-13 | docstring/comment-mention-in:1; docs:ops-docs=1 | MED |  |
| scripts.nhl_sog_market_eval | scripts/nhl_sog_market_eval.py | 141 | 267ef64c 2026-10-16 | docs:hist=2 | MED |  |
| scripts.minutes_arm_s_b1_backtest | scripts/minutes_arm_s_b1_backtest.py | 136 | 115c1cff 2026-11-11 | docs:ops-docs=3 | MED |  |
| scripts.kalshi_rfq_replay | scripts/kalshi_rfq_replay.py | 127 | c7a78fdc 2026-11-02 | docstring/comment-mention-in:1; docs:hist=2/ops-docs=6 | MED |  |
| scripts.engine_accuracy | scripts/engine_accuracy.py | 126 | a36637e8 2026-10-16 | docs:ctx=1/hist=2/other=2 | MED |  |
| contest.lifeline | contest/lifeline.py | 126 | 37f50d30 2026-11-17 | tests:1(conblackjack); docstring/comment-mention-in:2; docs:other=7 | MED |  |
| scripts.bank_all_rows | scripts/bank_all_rows.py | 124 | adb9cd37 2026-11-25 | docs:ops-docs=1 | MED |  |
| ev.hurdleledger.runner | ev/hurdleledger/runner.py | 120 | dd009833 2026-11-16 | docs:ops-docs=1 | MED |  |
| scripts.minutes_arm_s_backtest | scripts/minutes_arm_s_backtest.py | 120 | debff606 2026-11-12 | tests:1(minutes_arm_s); docstring/comment-mention-in:2; docs:ops-docs=4 | MED |  |
| scripts.probe_soccer_odds | scripts/probe_soccer_odds.py | 118 | f5d7eedf 2026-11-03 | docstring/comment-mention-in:3; docs:ops-docs=4 | MED |  |
| scripts.mm_analysis | scripts/mm_analysis.py | 113 | 4b2d98b4 2026-10-12 | docstring/comment-mention-in:1; docs:hist=1 | MED |  |
| nhl.xg.evaluate | nhl/xg/evaluate.py | 111 | 8f127e67 2026-10-16 | docstring/comment-mention-in:1; docs:hist=1/ops-docs=1/other=1 | MED |  |
| scripts.rfq_item9_admission_order | scripts/rfq_item9_admission_order.py | 110 | c28c6619 2026-11-24 | docs:ops-docs=1 | MED |  |
| scripts.mod04c_walkforward_sanity | scripts/mod04c_walkforward_sanity.py | 109 | 8c11df17 2026-11-25 | docs:other=1 | MED | GCS newest object: NHL/assist_split/=2026-11-25 |
| nba.odds.snapshot | nba/odds/snapshot.py | 101 | 30392e43 2026-06-14 | docs:ops-docs=1 | MED |  |
| scripts.fit_blend_params | scripts/fit_blend_params.py | 101 | ca394964 2026-11-02 | tests:1(props_signal_gates); docs:hist=1 | MED |  |
| scripts.props_residual_posthoc | scripts/props_residual_posthoc.py | 94 | 87df4746 2026-11-05 | docs:ctx=1/hist=3/ops-docs=4 | MED |  |
| nba.data.nbadb_inactives | nba/data/nbadb_inactives.py | 93 | 476d74a4 2026-10-16 | tests:1(nba_nbadb_inactives); docstring/comment-mention-in:1; docs:ctx=1/hist=1/ops-docs=4 | MED |  |
| scripts.contest_admin | scripts/contest_admin.py | 93 | 3f1f735d 2026-11-17 | docs:ctx=1/hist=2/other=1 | MED |  |
| scripts.cleanup_discord | scripts/cleanup_discord.py | 93 | 6b656599 2026-06-24 | none | MED | RUNBOOKS.md:362 documents `python3 ~/mlb-betting/cleanup_discord.py` (stale root path; file now scripts/cleanup_discord.py) |
| scripts.novig_kalshi_scan | scripts/novig_kalshi_scan.py | 93 | faf736cb 2026-10-13 | docs:ctx=1 | MED |  |
| scripts.mm_tape_fetch | scripts/mm_tape_fetch.py | 92 | 4b2d98b4 2026-10-12 | docs:hist=2 | MED |  |
| scripts.pull_nbcsports_prose | scripts/pull_nbcsports_prose.py | 91 | d94055e1 2026-11-12 | docs:ops-docs=1 | MED |  |
| mlb.analysis.diagnose_bettingpros_ou | mlb/analysis/diagnose_bettingpros_ou.py | 89 | 2c754d6f 2026-07-01 | docs:hist=1 | MED |  |
| scripts.nhl_serving_parity | scripts/nhl_serving_parity.py | 87 | 12798aaa 2026-11-01 | docstring/comment-mention-in:1; docs:hist=1/ops-docs=2 | MED |  |
| scripts.pull_rotowire_prose | scripts/pull_rotowire_prose.py | 86 | 5b4635f7 2026-11-11 | docstring/comment-mention-in:1; docs:ops-docs=4/other=1 | MED |  |
| scripts.mm_sim | scripts/mm_sim.py | 75 | 4b2d98b4 2026-10-12 | tests:1(mm_sim); docs:hist=1 | MED |  |
| scripts.mod04c_build_assist_split | scripts/mod04c_build_assist_split.py | 75 | 8c11df17 2026-11-25 | docs:other=1 | MED | GCS newest object: NHL/assist_split/=2026-11-25 |
| scripts.mm_markout | scripts/mm_markout.py | 74 | 8fb5a4a4 2026-10-12 | docs:hist=1 | MED |  |
| nba.game.leak_check | nba/game/leak_check.py | 73 | 6f5796bc 2026-11-05 | tests:1(nba_gated_eval); docs:hist=1/ops-docs=2 | MED |  |
| scripts.beezy_score_backtest | scripts/beezy_score_backtest.py | 68 | 5cc86e50 2026-10-15 | docs:ctx=1/hist=1/ops-docs=1 | MED |  |
| nfl.game.leak_check | nfl/game/leak_check.py | 66 | bfd92ab7 2026-11-05 | tests:1(nfl_gated_eval); docs:hist=1/ops-docs=2 | MED |  |
| soccer.props | soccer/props.py | 59 | f5d7eedf 2026-11-03 | tests:1(soccer_vertical); docstring/comment-mention-in:2; docs:hist=1/ops-docs=1 | MED |  |
| scripts.backfill_catcher_identity | scripts/backfill_catcher_identity.py | 56 | d0928e3e 2026-08-20 | docs:ctx=1/hist=1 | MED |  |
| scripts.prophetx_paper_grader | scripts/prophetx_paper_grader.py | 54 | 2d52e45b 2026-12-20 | tests:1(prophetx_paper_grader); docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nba.game.gated_eval | nba/game/gated_eval.py | 54 | 6f5796bc 2026-11-05 | tests:1(nba_gated_eval); docs:hist=1/ops-docs=2 | MED |  |
| nfl.sim.derive | nfl/sim/derive.py | 53 | b725940c 2026-11-05 | tests:1(nfl_sim); docs:ctx=1/hist=1/ops-docs=4 | MED |  |
| scripts.migrate_masters_to_parquet | scripts/migrate_masters_to_parquet.py | 50 | 215cb048 2026-07-04 | lane-code:1(storage); docstring/comment-mention-in:1 | LOW |  |
| scripts.submit_indexnow | scripts/submit_indexnow.py | 39 | d022c842 2026-10-23 | docs:other=1 | MED | beezy-vip/tests/aeo.test.ts:148 reads scripts/submit_indexnow.py (JS test); also in the Nov 11 tech-debt audit unreferenced-scripts list |
| scripts.mod04c_bank_passing | scripts/mod04c_bank_passing.py | 38 | 8c11df17 2026-11-25 | docs:other=1 | MED |  |
| mlb.runners.tweet_drafter | mlb/runners/tweet_drafter.py | 17 | a871cfa4 2026-10-28 | tests:1(tweet_drafter); docs:hist=1 | MED |  |

## DEAD-3: reachable only from other dead candidates (127 files, 47,887 lines)

| Module | File | Lines | Last touch | Inbound evidence | Conf | Notes |
|---|---|---|---|---|---|---|
| ev.betmgm_under_shadow | ev/betmgm_under_shadow.py | 1329 | b72642df 2026-11-22 | tests:1(betmgm_under_shadow); dead-importers:1(ev.betmgm_under_grading); docstring/comment-mention-in:1; docs:ops-docs=6 | MED | GCS newest object: ClosingPanel/=EMPTY; EVSweep/=EMPTY; RES17/=EMPTY |
| mlb.execution.prophetx.paper_grader | mlb/execution/prophetx/paper_grader.py | 1107 | 2d52e45b 2026-12-20 | tests:1(prophetx_paper_grader); dead-importers:1(scripts.prophetx_paper_grader); docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| ev.combo_taker_window2 | ev/combo_taker_window2.py | 1089 | c28c6619 2026-11-24 | tests:3(combo_taker_window2); dead-importers:4(ev.kalshi_rfq_taker_replay, scripts.kalshi_rfq_taker_replay); docstring/comment-mention-in:1; docs:ops-docs=7/other=1 | MED |  |
| nfl.mod04e.features | nfl/mod04e/features.py | 1082 | a2777d79 2026-11-25 | tests:1(mod04e_features); dead-importers:3(nfl.mod04e.model, nfl.mod04e.shadow); docs:ops-docs=3 | MED |  |
| mlb.execution.prophetx.quoter | mlb/execution/prophetx/quoter.py | 1069 | 68628cab 2026-12-18 | tests:1(prophetx_paper_grader); dead-importers:5(mlb.execution.prophetx, scripts.prophetx_live_quotes); docs:ops-docs=1 | LOW | GCS newest object: ProphetX/=EMPTY; TOUCHED SINCE NOV 28: possibly active work |
| ev.sgp_proxy_builder | ev/sgp_proxy_builder.py | 1009 | fb94efeb 2026-11-18 | tests:2(sgp_and_waterfall); dead-importers:1(scripts.harvest_sgp_quotes); docs:ctx=1/ops-docs=11/other=1 | MED |  |
| mlb_core.odds.props_residual | mlb_core/odds/props_residual.py | 947 | 87df4746 2026-11-05 | tests:2(nfl_kneel); dead-importers:4(nba.props.residual, nfl.props.kneel); docstring/comment-mention-in:2; docs:ctx=1/hist=1/ops-docs=7 | MED |  |
| nba.data.rotowire_archive | nba/data/rotowire_archive.py | 941 | e3634411 2026-11-11 | tests:1(rotowire_archive); lane-code:9(nbcsports_archive); dead-importers:1(scripts.pull_rotowire_prose); docstring/comment-mention-in:1; docs:ops-docs=6 | MED |  |
| ev.kalshi_resting | ev/kalshi_resting.py | 940 | 5768310d 2026-11-11 | tests:1(kalshi_resting); dead-importers:1(scripts.kalshi_resting_daemon); docs:ops-docs=2 | MED |  |
| nba.minutes_restriction.graded_run | nba/minutes_restriction/graded_run.py | 870 | d861ba2e 2026-11-13 | tests:1(minutes_graded); dead-importers:1(scripts.minutes_arm_t_run); docs:ops-docs=1 | MED |  |
| ev.decisions_availability | ev/decisions_availability.py | 854 | 5d42f9f3 2026-11-13 | tests:1(decisions_availability); lane-code:1(classify); dead-importers:1(ev.decisions_evals.eval_availability); docs:ops-docs=11/other=1 | MED |  |
| ev.sgp_book_pricer | ev/sgp_book_pricer.py | 819 | fb94efeb 2026-11-18 | tests:2(sgp_and_waterfall); dead-importers:4(ev.combo_taker_scanner, ev.combo_taker_window2); docstring/comment-mention-in:1; docs:ctx=1/ops-docs=23/other=2 | MED |  |
| nba.props.copula_combo | nba/props/copula_combo.py | 817 | fdf69ffd 2026-11-25 | tests:1(copula_combo); dead-importers:2(scripts.mod04g_fit_sigma, scripts.mod04g_shadow_bank); docs:ops-docs=1 | MED |  |
| mlb_core.odds.canonical.writers | mlb_core/odds/canonical/writers.py | 761 | 543b2997 2026-11-19 | tests:1(canonical_odds); dead-importers:1(scripts.canonical_translate); docs:ops-docs=1 | MED |  |
| nba.props.rebounds_decomp | nba/props/rebounds_decomp.py | 759 | f4f0afd5 2026-11-25 | tests:3(mod04b_backtests); dead-importers:2(scripts.mod04b_rebounds_backtest, scripts.mod04b_shadow_bank); docs:hist=1/ops-docs=1 | MED |  |
| ev.futures_board_feed | ev/futures_board_feed.py | 739 | cae52c39 2026-11-19 | tests:2(futures_basis_monitor); dead-importers:1(scripts.futures_sleeve_shadow); docs:ops-docs=3 | MED | GCS newest object: Futures/kalshi/=EMPTY |
| nba.minutes_restriction.prose_loader | nba/minutes_restriction/prose_loader.py | 736 | a3e96657 2026-11-12 | tests:2(minutes_arm_t_loader); dead-importers:2(nba.minutes_restriction.graded_run, scripts.minutes_arm_t_run); docs:ops-docs=1 | MED |  |
| mlb.execution.kalshi.rfq_fill_test | mlb/execution/kalshi/rfq_fill_test.py | 709 | 80f2f3c1 2026-11-26 | tests:1(rfq_fill_test); lane-code:1(speed-package-benchmark-2026-11-27); dead-importers:1(scripts.kalshi_rfq_fill_test); docs:ops-docs=6 | MED |  |
| nba.data.nbcsports_archive | nba/data/nbcsports_archive.py | 700 | d94055e1 2026-11-12 | tests:1(nbcsports_archive); lane-code:14(run_pull_nbc_shard3); dead-importers:1(scripts.pull_nbcsports_prose); docs:ops-docs=1 | MED |  |
| ev.decisions_weather | ev/decisions_weather.py | 692 | a500d823 2026-11-13 | tests:1(decisions_weather); dead-importers:1(ev.decisions_evals.eval_weather); docs:ops-docs=4/other=1 | MED |  |
| ev.kalshi_rfq_taker_replay | ev/kalshi_rfq_taker_replay.py | 683 | c28c6619 2026-11-24 | tests:3(kalshi_rfq_taker_replay); lane-code:2(gating); dead-importers:3(scripts.kalshi_demo_paper_taker, scripts.kalshi_rfq_taker_replay); docs:ops-docs=7 | MED |  |
| scripts.nba_engine_vs_market | scripts/nba_engine_vs_market.py | 681 | c2caf018 2026-11-02 | tests:1(nba_engine_vs_market); lane-code:3(fwd_price); dead-importers:1(nba.props.residual); docstring/comment-mention-in:2; docs:ctx=1/hist=4/ops-docs=6 | MED |  |
| nfl.mod04e.model | nfl/mod04e/model.py | 669 | ff4335b8 2026-11-25 | tests:2(mod04e_model); dead-importers:2(nfl.mod04e.shadow, scripts.mod04e_walkforward); docs:hist=1/ops-docs=1 | MED |  |
| mlb_core.alerts.compliance_gate | mlb_core/alerts/compliance_gate.py | 664 | 3db0c59e 2026-11-13 | tests:1(compliance_gate); dead-importers:1(ev.decisions_evals.eval_compliance); docs:ops-docs=5/other=1 | MED |  |
| nfl.data.outcome_matching | nfl/data/outcome_matching.py | 658 | 8811aa91 2026-11-25 | tests:2(mod04e_features); dead-importers:4(nfl.mod04e.labels, nfl.mod04e.shadow); docs:ops-docs=1 | MED |  |
| ev.kalshi_rfq_replay | ev/kalshi_rfq_replay.py | 648 | b3cb0f49 2026-12-13 | tests:3(kalshi_rfq_replay); lane-code:7(calibrate); dead-importers:5(ev.kalshi_rfq_taker_replay, scripts.kalshi_resting_replay); docstring/comment-mention-in:1; docs:hist=2/ops-docs=17 | LOW | GCS newest object: EVSweep/nfl_props/=2026-12-29; EVSweep/nfl_props/raw/=EMPTY; TOUCHED SINCE NOV 28: possibly active work |
| ev.first_scorer_grader | ev/first_scorer_grader.py | 606 | cc9656a0 2026-11-16 | dead-importers:1(scripts.grade_first_scorer); docs:ops-docs=4 | MED | GCS newest object: FirstScorer/=EMPTY; FirstScorer/outcomes/=EMPTY; FirstScorer/outcomes/americanfootball_nfl/=2026-12-28 |
| nba.props.evaluate | nba/props/evaluate.py | 595 | d7d4a33b 2026-10-14 | tests:1(bettingpros_history_hooks); dead-importers:2(nba.props.availability_study, scripts.nba_bettingpros_price_test); docs:ctx=1/hist=4 | MED |  |
| ev.maker_settlement | ev/maker_settlement.py | 578 | 42621989 2026-12-11 | tests:1(maker_settlement); lane-code:3(ladder_bank); dead-importers:1(scripts.maker_settlement_scorecard); docs:ops-docs=5 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| ev.decisions_prep.n1_snapshot_history | ev/decisions_prep/n1_snapshot_history.py | 563 | 1dbab38f 2026-11-13 | tests:1(decisions_n1_history); dead-importers:2(ev.decisions_evals.eval_ladder, ev.decisions_ladder_adjudicator); docs:ops-docs=1 | MED |  |
| ev.decisions_correction_sentinel | ev/decisions_correction_sentinel.py | 556 | 44543aa2 2026-11-13 | tests:1(decisions_correction_sentinel); dead-importers:1(ev.decisions_evals.eval_corrections); docs:ops-docs=5 | MED |  |
| nba.minutes_restriction.blowout | nba/minutes_restriction/blowout.py | 509 | 115c1cff 2026-11-11 | tests:1(minutes_arm_s_b1); dead-importers:2(nba.minutes_restriction, scripts.minutes_arm_s_b1_backtest); docs:ops-docs=2 | MED |  |
| ev.decisions_ladder_adjudicator | ev/decisions_ladder_adjudicator.py | 502 | 1dbab38f 2026-11-13 | tests:2(decisions_ladder_adjudicator); dead-importers:2(ev.decisions_evals.eval_ladder, ev.decisions_prep.n1_snapshot_history); docs:ops-docs=4 | MED |  |
| ev.decisions_claim_auditor | ev/decisions_claim_auditor.py | 501 | a7a629f8 2026-11-14 | tests:2(decisions_claim_auditor); dead-importers:1(ev.decisions_evals.eval_claims); docs:ops-docs=5 | MED |  |
| ev.decisions_prep.n1_ladder_identity | ev/decisions_prep/n1_ladder_identity.py | 498 | a500d823 2026-11-13 | tests:1(decisions_prep_n1); dead-importers:3(ev.decisions_evals.eval_ladder, ev.decisions_ladder_adjudicator); docs:ops-docs=2/other=1 | MED |  |
| nhl.props.mod04_nhl_features | nhl/props/mod04_nhl_features.py | 476 | f4f0afd5 2026-11-25 | tests:2(mod04b_features); dead-importers:1(nhl.props.sog_trained); docs:ops-docs=1 | MED |  |
| nba.minutes_restriction.cases | nba/minutes_restriction/cases.py | 468 | debff606 2026-11-12 | tests:4(minutes_arm_s); dead-importers:8(nba.minutes_restriction, nba.minutes_restriction.graded_run); docs:ops-docs=2 | MED |  |
| ev.settlement_auditor | ev/settlement_auditor.py | 457 | d8db927d 2026-11-13 | tests:1(settlement_auditor); dead-importers:1(ev.decisions_evals.eval_settlement); docs:ops-docs=5/other=1 | MED |  |
| ev.capability_mask | ev/capability_mask.py | 455 | 2dbe5193 2026-11-18 | tests:2(capability_mask); lane-code:3(blend_math); dead-importers:3(ev.kalshi_rfq_taker_replay, ev.tail_taker_layer); docstring/comment-mention-in:2; docs:ops-docs=19 | MED |  |
| ev.decisions_prep.n3_claim_auditor | ev/decisions_prep/n3_claim_auditor.py | 453 | a7a629f8 2026-11-14 | tests:2(decisions_claim_packaging); dead-importers:3(ev.decisions_claim_auditor, ev.decisions_evals.eval_claims); docs:ops-docs=5 | MED |  |
| mlb.execution.prophetx.freshness | mlb/execution/prophetx/freshness.py | 444 | 68628cab 2026-12-18 | tests:2(prophetx_freshness); dead-importers:2(mlb.execution.prophetx.panel_fairs, mlb.execution.prophetx.quoter) | LOW | TOUCHED SINCE NOV 28: possibly active work |
| ev.decisions_client | ev/decisions_client.py | 442 | a500d823 2026-11-13 | tests:9(compliance_gate); lane-code:1(classify); dead-importers:14(ev.decisions_availability, ev.decisions_claim_auditor); docs:ops-docs=4 | MED |  |
| nhl.props.saves_sota | nhl/props/saves_sota.py | 437 | f4f0afd5 2026-11-25 | tests:3(mod04b_backtests); dead-importers:2(scripts.mod04b_saves_backtest, scripts.mod04b_shadow_bank); docs:ops-docs=3 | MED |  |
| nba.props.engine_eval | nba/props/engine_eval.py | 422 | 4e668e2d 2026-11-06 | tests:1(nba_props_followup); lane-code:3(common); dead-importers:2(nba.sim.evaluate, scripts.nba_engine_vs_market); docstring/comment-mention-in:5; docs:ctx=1/hist=6/ops-docs=6 | MED |  |
| ev.decisions_prep.n3_evidence_packaging | ev/decisions_prep/n3_evidence_packaging.py | 417 | 05ae4cef 2026-11-13 | tests:1(decisions_claim_packaging); dead-importers:3(ev.decisions_claim_auditor, ev.decisions_evals.eval_claims); docstring/comment-mention-in:1; docs:ops-docs=4 | MED |  |
| nhl.props.study | nhl/props/study.py | 412 | 267ef64c 2026-10-16 | tests:2(bettingpros_history_hooks); dead-importers:1(scripts.nhl_sog_market_eval); docstring/comment-mention-in:1; docs:ctx=1/hist=4/ops-docs=1 | MED |  |
| nhl.data.sog_backfill | nhl/data/sog_backfill.py | 399 | ae11a9c4 2026-11-11 | tests:2(nhl_saves_workload); dead-importers:1(nhl.props.saves_workload); docs:ops-docs=3 | MED |  |
| nhl.props.sog_trained | nhl/props/sog_trained.py | 390 | f4f0afd5 2026-11-25 | tests:3(mod04b_backtests); dead-importers:2(scripts.mod04b_shadow_bank, scripts.mod04b_sog_backtest); docs:ops-docs=1 | MED |  |
| ev.decisions_prep.n2_event_gate | ev/decisions_prep/n2_event_gate.py | 386 | a500d823 2026-11-13 | tests:1(decisions_prep_n2); dead-importers:1(ev.decisions_availability); docs:ops-docs=3 | MED |  |
| mlb.execution.prophetx.books | mlb/execution/prophetx/books.py | 386 | 42621989 2026-12-11 | dead-importers:9(mlb.execution.prophetx, mlb.execution.prophetx.fairs); docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nfl.models.walkforward | nfl/models/walkforward.py | 382 | dfcbd16f 2026-10-16 | tests:2(bettingpros_history_hooks); dead-importers:1(nfl.models.ablation); docstring/comment-mention-in:2; docs:ctx=1/hist=1/ops-docs=1/other=1 | MED |  |
| mlb_core.odds.canonical.resolve | mlb_core/odds/canonical/resolve.py | 379 | 543b2997 2026-11-19 | tests:1(canonical_odds); dead-importers:2(mlb_core.odds.canonical.writers, scripts.canonical_translate); docs:ops-docs=1 | MED |  |
| nfl.props.kneel | nfl/props/kneel.py | 361 | 51b3e263 2026-11-11 | tests:1(nfl_kneel); dead-importers:1(nfl.props.residual); docs:ops-docs=2 | MED |  |
| mlb_core.eval.gating | mlb_core/eval/gating.py | 357 | 547f9fc9 2026-11-05 | tests:1(gating_core); dead-importers:1(mlb_core.eval.gated_run); docstring/comment-mention-in:4; docs:hist=1/ops-docs=7 | MED |  |
| nba.minutes_restriction.arm_t | nba/minutes_restriction/arm_t.py | 352 | 746949a7 2026-11-11 | tests:2(minutes_arm_t); dead-importers:4(nba.minutes_restriction.grade_t, nba.minutes_restriction.graded_run); docs:ops-docs=1 | MED |  |
| mlb.execution.prophetx.client | mlb/execution/prophetx/client.py | 342 | 0c262090 2026-12-14 | tests:1(prophetx_client); lane-code:1(prophetx_recorder); dead-importers:4(mlb.execution.prophetx, mlb.execution.prophetx.quoter); docs:ops-docs=2 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nba.minutes_restriction.decisions_client | nba/minutes_restriction/decisions_client.py | 335 | a3e96657 2026-11-12 | tests:2(minutes_arm_t); dead-importers:6(nba.minutes_restriction.arm_t, nba.minutes_restriction.grade_t); docstring/comment-mention-in:5; docs:ops-docs=2 | MED |  |
| scripts.mod04b_rebounds_backtest | scripts/mod04b_rebounds_backtest.py | 333 | 1af88578 2026-11-25 | tests:1(mod04b_backtests); dead-importers:1(scripts.mod04b_shadow_bank); docs:ops-docs=1 | MED |  |
| nba.game.evaluate | nba/game/evaluate.py | 317 | 6f5796bc 2026-11-05 | tests:2(nba_game_model); dead-importers:2(nba.game.leak_check, nba.game.market_eval); docs:hist=2/ops-docs=5 | MED |  |
| nhl.props.mod04_shadow | nhl/props/mod04_shadow.py | 314 | f4f0afd5 2026-11-25 | tests:1(mod04b_shadow); dead-importers:1(scripts.mod04b_shadow_bank); docs:ops-docs=1 | MED |  |
| ev.decisions_prep.n6_line_verifier | ev/decisions_prep/n6_line_verifier.py | 301 | 5d42f9f3 2026-11-13 | tests:1(decisions_prep_n6); dead-importers:1(ev.decisions_availability); docs:ops-docs=6 | MED |  |
| mlb.execution.prophetx.panel_fairs | mlb/execution/prophetx/panel_fairs.py | 287 | 68628cab 2026-12-18 | tests:1(prophetx_freshness); dead-importers:4(scripts.prophetx_freshness_dryrun, scripts.prophetx_panel_dryrun) | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nba.minutes_restriction.grade_t | nba/minutes_restriction/grade_t.py | 285 | cb1d380a 2026-11-13 | tests:2(minutes_arm_t); dead-importers:2(nba.minutes_restriction.graded_run, scripts.minutes_arm_t_backtest); docs:ops-docs=3 | MED |  |
| nfl.mod04e.inactives | nfl/mod04e/inactives.py | 280 | ff4335b8 2026-11-25 | tests:2(mod04e_inactives); dead-importers:1(nfl.mod04e.shadow); docs:ops-docs=1 | MED | GCS newest object: NFL/mod04e/inactives/=EMPTY |
| ev.combo_taker_scanner | ev/combo_taker_scanner.py | 279 | 4a65bde5 2026-11-19 | tests:6(aut12_demo_paper_taker); dead-importers:6(ev.combo_taker_window2, ev.kalshi_rfq_taker_replay); docs:ops-docs=15/other=1 | MED |  |
| ev.lambda_crossing | ev/lambda_crossing.py | 278 | 2dbe5193 2026-11-18 | tests:1(lambda_crossing); dead-importers:1(scripts.lambda_crossing_eval); docs:ops-docs=8 | MED |  |
| ev.kalshi_resting_replay | ev/kalshi_resting_replay.py | 276 | 453b2f42 2026-11-11 | tests:1(kalshi_resting_replay); dead-importers:1(scripts.kalshi_resting_replay); docs:ops-docs=2 | MED |  |
| ev.decisions_prep.n3_confirm_slice | ev/decisions_prep/n3_confirm_slice.py | 273 | a7a629f8 2026-11-14 | tests:1(decisions_n3_confirm_slice); dead-importers:2(ev.decisions_claim_auditor, ev.decisions_evals.eval_claims); docs:ops-docs=1 | MED |  |
| soccer.game.backtest | soccer/game/backtest.py | 269 | f5d7eedf 2026-11-03 | tests:1(soccer_vertical); dead-importers:1(soccer.props); docstring/comment-mention-in:1; docs:ops-docs=2/other=1 | MED |  |
| mlb.execution.kalshi.espn_tipoff | mlb/execution/kalshi/espn_tipoff.py | 268 | a4d6430e 2026-11-26 | tests:1(rfq_fill_test); lane-code:1(speed-package-benchmark-2026-11-27); dead-importers:2(mlb.execution.kalshi.rfq_fill_test, scripts.kalshi_rfq_fill_test); docs:ops-docs=1 | MED |  |
| nba.game.market_eval | nba/game/market_eval.py | 256 | 6f5796bc 2026-11-05 | tests:2(game_market_eval); dead-importers:1(nba.game.gated_eval); docstring/comment-mention-in:1; docs:hist=2/ops-docs=7 | MED |  |
| mlb.analysis.hr_softline | mlb/analysis/hr_softline.py | 256 | 823e77a7 2026-09-18 | tests:1(hr_softline); dead-importers:1(mlb.analysis.bakeoff_report); docs:hist=2 | MED |  |
| mlb_core.odds.canonical.registry | mlb_core/odds/canonical/registry.py | 252 | 543b2997 2026-11-19 | tests:1(canonical_odds); dead-importers:4(mlb_core.odds.canonical.ingest, mlb_core.odds.canonical.outcomes); docs:ops-docs=1 | MED |  |
| nba.minutes_restriction.aliases | nba/minutes_restriction/aliases.py | 245 | 65eec9c1 2026-11-13 | tests:1(minutes_aliases); dead-importers:1(scripts.build_minutes_alias_crosswalk); docs:ops-docs=1 | MED |  |
| nba.sim.fit | nba/sim/fit.py | 240 | 7bf7f547 2026-11-05 | tests:1(nba_joint_sim); dead-importers:1(nba.sim.evaluate); docstring/comment-mention-in:2; docs:ctx=1/hist=1/ops-docs=3 | MED |  |
| nhl.props.bp_eval | nhl/props/bp_eval.py | 236 | 8f127e67 2026-10-16 | tests:1(nhl_xg_features); lane-code:1(assemble); dead-importers:5(nhl.props.eval_serving, nhl.props.eval_xg); docs:hist=3/ops-docs=1 | MED |  |
| mlb_core.odds.canonical.ingest | mlb_core/odds/canonical/ingest.py | 222 | 543b2997 2026-11-19 | tests:2(canonical_odds); dead-importers:2(mlb_core.odds.canonical.read, scripts.canonical_translate); docs:ops-docs=1 | MED | GCS newest object: CanonicalOdds/=EMPTY; CanonicalOdds/_ingest_reports/=EMPTY; CanonicalOdds/_quarantine/=EMPTY |
| mlb_core.odds.canonical.validate | mlb_core/odds/canonical/validate.py | 217 | 543b2997 2026-11-19 | dead-importers:1(mlb_core.odds.canonical.writers); docs:ops-docs=1 | MED |  |
| nhl.props.features | nhl/props/features.py | 216 | d7d4a33b 2026-10-14 | tests:4(nhl_props_availability); dead-importers:3(nhl.props.score, nhl.props.study) | MED |  |
| nba.minutes_restriction.arm_t_config | nba/minutes_restriction/arm_t_config.py | 211 | 56d65416 2026-11-13 | tests:2(minutes_arm_t_loader); dead-importers:5(nba.minutes_restriction.decisions_client, nba.minutes_restriction.grade_t); docs:ops-docs=2 | MED |  |
| ev.decisions_prep.n5_correction_sentinel | ev/decisions_prep/n5_correction_sentinel.py | 204 | a500d823 2026-11-13 | tests:2(decisions_correction_sentinel); dead-importers:2(ev.decisions_correction_sentinel, ev.decisions_evals.eval_corrections); docs:ops-docs=2 | MED |  |
| ev.hurdleledger.streams | ev/hurdleledger/streams.py | 204 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:2(ev.hurdleledger.ledger, ev.hurdleledger.runner) | MED |  |
| mlb.execution.prophetx.fees | mlb/execution/prophetx/fees.py | 202 | 68628cab 2026-12-18 | tests:2(prophetx_fees); dead-importers:6(ev.maker_settlement, mlb.execution.prophetx); docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| scripts.nhl_engine_replay | scripts/nhl_engine_replay.py | 199 | eaf5110d 2026-11-01 | dead-importers:1(scripts.nhl_engine_vs_market); docstring/comment-mention-in:1; docs:hist=1 | MED |  |
| mlb.execution.prophetx.crosswalk | mlb/execution/prophetx/crosswalk.py | 195 | 68628cab 2026-12-18 | tests:1(prophetx_crosswalk); dead-importers:1(scripts.prophetx_crosswalk) | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nba.props.forward | nba/props/forward.py | 193 | 924cda33 2026-10-14 | tests:1(nba_props_forward); dead-importers:1(nba.props.evaluate); docstring/comment-mention-in:2; docs:hist=3/ops-docs=2 | MED |  |
| ev.decisions_evals.common | ev/decisions_evals/common.py | 193 | a500d823 2026-11-13 | tests:5(decisions_correction_sentinel); dead-importers:7(ev.decisions_evals.eval_availability, ev.decisions_evals.eval_claims) | MED |  |
| mlb_core.odds.canonical.outcomes | mlb_core/odds/canonical/outcomes.py | 192 | 543b2997 2026-11-19 | tests:1(canonical_outcomes); dead-importers:1(mlb_core.odds.canonical.read); docs:ops-docs=1 | MED |  |
| nfl.game.market_eval | nfl/game/market_eval.py | 190 | bfd92ab7 2026-11-05 | tests:2(game_market_eval); dead-importers:3(nfl.game.gated_eval, nfl.game.leak_check); docs:ctx=1/hist=2/ops-docs=14 | MED |  |
| nhl.props.eval_xg | nhl/props/eval_xg.py | 189 | 8f127e67 2026-10-16 | dead-importers:2(nhl.props.eval_serving, nhl.props.eval_toi_splits); docs:hist=1/other=1 | MED |  |
| nba.props.history_join | nba/props/history_join.py | 188 | 8e5eb384 2026-10-16 | tests:1(bettingpros_history_hooks); dead-importers:2(nba.props.evaluate, scripts.nba_bettingpros_price_test); docstring/comment-mention-in:1; docs:hist=2 | MED |  |
| nba.props.availability_study | nba/props/availability_study.py | 188 | 476d74a4 2026-10-16 | tests:1(nba_availability_study); dead-importers:1(nba.props.official_availability); docs:hist=2 | MED |  |
| nba.minutes_restriction.grade | nba/minutes_restriction/grade.py | 187 | 319a0c6b 2026-11-11 | tests:2(minutes_arm_s); dead-importers:3(nba.minutes_restriction, nba.minutes_restriction.graded_run) | MED |  |
| ev.kalshi_rfq_shadow_pricing | ev/kalshi_rfq_shadow_pricing.py | 184 | 2fd644e8 2026-11-26 | tests:1(rfq_ingest_filter); dead-importers:1(scripts.rfq_filter_shadow_proof); docstring/comment-mention-in:1; docs:ops-docs=3 | MED |  |
| nhl.props.train | nhl/props/train.py | 172 | a769458a 2026-10-14 | tests:2(nhl_props_model); dead-importers:2(nhl.props.score, nhl.props.study); docstring/comment-mention-in:2; docs:hist=1/ops-docs=2 | MED | GCS newest object: NHL/shots/=2026-12-28 |
| nfl.mod04e.labels | nfl/mod04e/labels.py | 160 | ff4335b8 2026-11-25 | tests:1(mod04e_features); dead-importers:1(scripts.mod04e_walkforward) | MED |  |
| scripts.rfq_recompute_roi_claimed | scripts/rfq_recompute_roi_claimed.py | 159 | c28c6619 2026-11-24 | dead-importers:1(scripts.kalshi_rfq_taker_replay); docs:ops-docs=1 | MED |  |
| mlb_core.odds.canonical.schema | mlb_core/odds/canonical/schema.py | 154 | 543b2997 2026-11-19 | tests:2(canonical_odds); dead-importers:4(mlb_core.odds.canonical.ingest, mlb_core.odds.canonical.read); docs:ops-docs=1 | MED |  |
| nhl.props.gamelog | nhl/props/gamelog.py | 148 | d7d4a33b 2026-10-14 | tests:4(nhl_props_availability); dead-importers:3(nhl.props.features, nhl.props.study); docs:hist=1/ops-docs=1 | MED |  |
| mlb_core.odds.canonical.read | mlb_core/odds/canonical/read.py | 147 | 543b2997 2026-11-19 | tests:2(canonical_odds); dead-importers:1(ev.futures_board_feed); docs:ops-docs=1 | MED | GCS newest object: CanonicalOdds/=EMPTY; CanonicalOdds/_ingest_reports/=EMPTY; CanonicalOdds/_quarantine/=EMPTY |
| ev.hurdleledger.rec | ev/hurdleledger/rec.py | 146 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:1(ev.hurdleledger.runner) | MED |  |
| contest.blackjack | contest/blackjack.py | 144 | 37f50d30 2026-11-17 | tests:1(conblackjack); dead-importers:1(contest.lifeline); docs:other=5 | MED |  |
| mlb_core.odds.canonical.normalize | mlb_core/odds/canonical/normalize.py | 140 | 543b2997 2026-11-19 | tests:1(canonical_odds); dead-importers:2(mlb_core.odds.canonical.resolve, mlb_core.odds.canonical.writers); docs:ops-docs=1 | MED |  |
| nba.minutes_restriction.arm_s | nba/minutes_restriction/arm_s.py | 140 | 319a0c6b 2026-11-11 | tests:3(minutes_arm_s); dead-importers:5(nba.minutes_restriction, nba.minutes_restriction.blowout); docs:ops-docs=1 | MED |  |
| nhl.props.mod04_features | nhl/props/mod04_features.py | 133 | f4f0afd5 2026-11-25 | tests:3(mod04b_features); dead-importers:7(nba.props.rebounds_decomp, nhl.props.mod04_nhl_features); docs:hist=1/ops-docs=1 | MED |  |
| nba.odds.theoddsapi | nba/odds/theoddsapi.py | 125 | 30392e43 2026-06-14 | dead-importers:1(nba.odds.snapshot); docs:ops-docs=2 | MED |  |
| scripts.backfill_sb_boxscore | scripts/backfill_sb_boxscore.py | 120 | d0928e3e 2026-08-20 | dead-importers:1(scripts.backfill_catcher_identity); docs:ctx=1/hist=1 | MED |  |
| mlb.execution.prophetx | mlb/execution/prophetx/__init__.py | 115 | 68628cab 2026-12-18 | tests:3(prophetx_freshness); dead-importers:12(ev.maker_settlement, mlb.execution.prophetx.fairs) | LOW | TOUCHED SINCE NOV 28: possibly active work |
| mlb_core.eval.gated_run | mlb_core/eval/gated_run.py | 114 | 547f9fc9 2026-11-05 | tests:3(gating_core); dead-importers:2(nba.game.gated_eval, nfl.game.gated_eval); docs:ops-docs=5 | MED |  |
| ev.decisions_common | ev/decisions_common.py | 112 | a500d823 2026-11-13 | tests:5(compliance_gate); dead-importers:11(ev.decisions_availability, ev.decisions_claim_auditor); docs:ops-docs=2 | MED |  |
| nba.props.joint_combo | nba/props/joint_combo.py | 108 | bc3ac8a1 2026-11-25 | tests:1(joint_combo); dead-importers:1(scripts.mod03_combo_joint_grade); docs:ops-docs=1 | MED |  |
| ev.hurdleledger.ledger | ev/hurdleledger/ledger.py | 106 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:2(ev.hurdleledger.report, ev.hurdleledger.runner) | MED |  |
| nba.minutes_restriction | nba/minutes_restriction/__init__.py | 104 | 115c1cff 2026-11-11 | tests:4(minutes_arm_s); dead-importers:14(nba.minutes_restriction.arm_s, nba.minutes_restriction.arm_t); docs:ops-docs=5 | MED |  |
| scripts.nba_bp_price_extras | scripts/nba_bp_price_extras.py | 96 | 81b17a7e 2026-10-24 | lane-code:1(hist_stage1); dead-importers:2(scripts.nba_bettingpros_price_test, scripts.nba_engine_vs_market); docs:hist=1 | MED |  |
| ev.hurdleledger.report | ev/hurdleledger/report.py | 76 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:1(ev.hurdleledger.runner) | MED |  |
| ev.hurdleledger.config | ev/hurdleledger/config.py | 74 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:2(ev.hurdleledger.ledger, ev.hurdleledger.runner) | MED |  |
| scripts.join_bettingpros_history | scripts/join_bettingpros_history.py | 71 | 8e5eb384 2026-10-16 | dead-importers:3(nba.props.evaluate, nfl.models.walkforward); docstring/comment-mention-in:1; docs:ctx=1/hist=3 | MED |  |
| nba.minutes_restriction.features | nba/minutes_restriction/features.py | 65 | 319a0c6b 2026-11-11 | dead-importers:3(nba.minutes_restriction, nba.minutes_restriction.arm_s) | MED |  |
| nhl.props.toi_feat | nhl/props/toi_feat.py | 57 | 7e5ebfee 2026-11-04 | tests:2(nhl_toi_feat); lane-code:1(backbone_nhl); dead-importers:1(nhl.props.eval_toi_splits); docstring/comment-mention-in:1; docs:ctx=1/hist=2/ops-docs=6 | MED |  |
| nfl.game.gated_eval | nfl/game/gated_eval.py | 54 | bfd92ab7 2026-11-05 | tests:1(nfl_gated_eval); dead-importers:1(nfl.game.weather_totals); docs:hist=1/ops-docs=7 | MED |  |
| mlb_core.eval.garble | mlb_core/eval/garble.py | 54 | 547f9fc9 2026-11-05 | tests:1(gating_core); dead-importers:2(nba.game.leak_check, nfl.game.leak_check); docs:ops-docs=4 | MED |  |
| mlb.execution.prophetx.fairs | mlb/execution/prophetx/fairs.py | 53 | 42621989 2026-12-11 | tests:1(prophetx_paper_grader); dead-importers:2(mlb.execution.prophetx, scripts.prophetx_live_quotes); docs:ops-docs=1 | LOW | TOUCHED SINCE NOV 28: possibly active work |
| nba.sim.adapter | nba/sim/adapter.py | 46 | 7bf7f547 2026-11-05 | dead-importers:1(nba.sim.evaluate); docs:ctx=1/hist=2/ops-docs=5 | MED |  |
| ev.hurdleledger | ev/hurdleledger/__init__.py | 19 | dd009833 2026-11-16 | tests:1(hurdle_ledger); dead-importers:3(ev.hurdleledger.ledger, ev.hurdleledger.report); docs:ops-docs=1 | MED |  |
| ev.decisions_evals | ev/decisions_evals/__init__.py | 19 | a500d823 2026-11-13 | dead-importers:7(ev.decisions_evals.eval_availability, ev.decisions_evals.eval_claims); docs:other=4 | MED |  |
| mlb_core.odds.canonical | mlb_core/odds/canonical/__init__.py | 4 | 543b2997 2026-11-19 | tests:1(canonical_outcomes); dead-importers:8(ev.futures_board_feed, mlb_core.odds.canonical.ingest); docs:ops-docs=1 | MED |  |
| nfl.mod04e | nfl/mod04e/__init__.py | 1 | ff4335b8 2026-11-25 | tests:5(mod04e_features); dead-importers:3(nfl.mod04e.model, nfl.mod04e.shadow); docs:hist=1 | MED |  |

## UNSETTLED-A: documented job, CLI or runner (do not delete on this evidence) (20 files, 5,793 lines)

| Module | File | Lines | Last touch | Inbound evidence | Conf | Notes |
|---|---|---|---|---|---|---|
| nhl.game.early_market | nhl/game/early_market.py | 810 | a84a0a8b 2026-11-11 | tests:1(nhl_early_market); docs:ops-docs=5 | n/a | jobs nhl-early-market-report/settle in table.json; GCS NHL/early_market/picks newest 2026-12-28T17:41Z = RAN TODAY (the only writer is this module); GCS newest object: EVSweep/nhl_games/=2026-12-29; NHL/early_market/picks/=2026-12-28; NHL/early_market/settled/=2026-12-28 |
| nfl.sim.evaluate | nfl/sim/evaluate.py | 702 | 8583dfa2 2026-11-05 | tests:1(nfl_sim); docs:ctx=1/hist=1/ops-docs=3 | n/a | run command documented in CONTEXT.md |
| ev.props_exec | ev/props_exec.py | 544 | 5253dd72 2026-11-05 | tests:2(ev_cons_refresh); dead-importers:2(ev.novig.nba_job, ev.novig.nhl_job); docstring/comment-mention-in:4; docs:ctx=1/deploy=1/hist=2/ops-docs=7 | n/a | named in a comment of deploy/setup_novig_shadow.sh (documents a job command; not an executable reference); run command documented in CONTEXT.md, deploy/setup_novig_shadow.sh; GCS newest object: EVSweep/=EMPTY |
| nba.sim.joint_sim | nba/sim/joint_sim.py | 526 | 7bf7f547 2026-11-05 | tests:2(nba_joint_sim); dead-importers:2(nba.sim.adapter, nba.sim.evaluate); docs:ctx=1/hist=1/ops-docs=6 | n/a | run command documented in CONTEXT.md |
| ev.decisions_prep.n6_capture | ev/decisions_prep/n6_capture.py | 507 | a500d823 2026-11-13 | tests:1(decisions_prep_n6); docs:ops-docs=1/other=2 | n/a | job decisions-n6-capture in table.json; GCS DecisionsPrep/n6_capture newest capture_2026-12-28.jsonl (2026-12-28T13:33Z) = RAN TODAY; GCS newest object: NHL/lines/=2026-12-28; NHL/raw/shiftcharts/=2026-12-28 |
| scripts.mod04c_score_shadow | scripts/mod04c_score_shadow.py | 444 | 8c11df17 2026-11-25 | docs:ops-docs=1/other=1 | n/a | GCS: EVSweep/mod04c/shadow/{nba,nhl}_assists hold 2026-12-27 files written 2026-12-28 (only writer in git is this script; not in the Docker image, so it runs off-GCP) |
| nba.props.score | nba/props/score.py | 436 | 86711fc9 2026-11-01 | tests:4(nba_props_espn_data); docstring/comment-mention-in:2; docs:ctx=1/deploy=1/hist=6 | n/a | named in a comment of deploy/setup_nba_hoopr_refresh.sh (documents a job command; not an executable reference); run command documented in CONTEXT.md, deploy/setup_nba_hoopr_refresh.sh |
| ev.decisions_prep.n5_capture | ev/decisions_prep/n5_capture.py | 317 | 0bc1e5f3 2026-11-13 | tests:1(decisions_prep_n5); docs:ops-docs=2/other=1 | n/a | job decisions-n5-capture in ev/dispatcher/table.json (Nov 16); GCS DecisionsPrep/n5_capture newest capture_2026-12-28.jsonl (2026-12-28T07:46Z) = RAN TODAY |
| scripts.build_sport_assets | scripts/build_sport_assets.py | 261 | a36637e8 2026-10-16 | tests:1(sport_assets); docs:ctx=2/hist=5/other=2 | n/a | run command documented in CONTEXT.md, RUNBOOKS.md |
| ev.futures_sleeve | ev/futures_sleeve.py | 209 | 30135e30 2026-11-18 | tests:3(futures_basis_monitor); dead-importers:1(ev.futures_board_feed); docstring/comment-mention-in:1; docs:deploy=1/ops-docs=9 | n/a | named in a comment of deploy/setup_kalshi_futures.sh (documents a job command; not an executable reference) |
| ev.closing_panel | ev/closing_panel.py | 191 | c015e08f 2026-11-15 | docs:ops-docs=6 | n/a | Cloud Run job closing-panel + scheduler closing-panel-daily per beezy-ops/aut-01-captures-setup-2026-11-15.md; table.json (Nov 16 scheduler snapshot) lists it |
| ev.novig.nba_job | ev/novig/nba_job.py | 188 | d2bcccde 2026-11-13 | docs:ops-docs=3 | n/a | beezy-ops/nov-02-build-2026-11-13.md says no nba job was created as of Nov 13; current state unknown |
| ev.novig.nhl_job | ev/novig/nhl_job.py | 187 | a88fd041 2026-11-12 | docstring/comment-mention-in:1; docs:ops-docs=1 | n/a | job novig-paper-executor-nhl exists per beezy-ops/nov-02-build-2026-11-13.md (Nov 13); current state unknown |
| nba.data.backfill | nba/data/backfill.py | 127 | e6efcdc8 2026-06-14 | docs:hist=1/other=1 | n/a | nba/README.md describes a Cloud Run Job; GCS not probed for it |
| scripts.capture_official_reports | scripts/capture_official_reports.py | 112 | 4412c247 2026-11-13 | tests:1(official_report_capture); docs:ops-docs=2 | n/a | job nba-official-capture + scheduler per beezy-ops/min08-provisioning-2026-11-13.md; GCS NBA/injuries/official newest object is 2026-11-14 (_missing.json) so recent runs are not evidenced there |
| ev.dispatcher.prove | ev/dispatcher/prove.py | 106 | 97c99426 2026-11-16 | docstring/comment-mention-in:1; docs:deploy=1/ops-docs=1 | n/a | named in a comment of deploy/setup_scheduler_dispatcher.sh (documents a job command; not an executable reference) |
| scripts.refresh_mlb_player_map | scripts/refresh_mlb_player_map.py | 99 | 2a0aa105 2026-10-14 | tests:1(refresh_mlb_player_map); docs:ctx=2/other=1 | n/a | run command documented in CONTEXT.md, RUNBOOKS.md |
| nfl.sim | nfl/sim/__init__.py | 13 | c347a26d 2026-11-04 | tests:1(nfl_sim); dead-importers:6(nfl.sim.derive, nfl.sim.engine); docs:ctx=1/hist=1/ops-docs=3 | n/a | run command documented in CONTEXT.md |
| ev.decisions_prep | ev/decisions_prep/__init__.py | 13 | a500d823 2026-11-13 | tests:3(decisions_prep_n2); dead-importers:9(ev.decisions_availability, ev.decisions_claim_auditor); docs:ops-docs=2/other=3 | n/a | job/scheduler described in provisioning-2026-11-13.md |
| nba.sim | nba/sim/__init__.py | 1 | 7bf7f547 2026-11-05 | tests:1(nba_joint_sim); dead-importers:2(nba.sim.adapter, nba.sim.evaluate); docstring/comment-mention-in:1; docs:ctx=1/hist=1/ops-docs=6 | n/a | run command documented in CONTEXT.md |

## UNSETTLED-B: imported only by an UNSETTLED-A module (20 files, 7,173 lines)

| Module | File | Lines | Last touch | Inbound evidence | Conf | Notes |
|---|---|---|---|---|---|---|
| nfl.props.engine_eval | nfl/props/engine_eval.py | 1024 | ca579e5a 2026-11-04 | tests:3(nfl_engine_eval); dead-importers:2(nfl.props.residual, nfl.sim.evaluate); docstring/comment-mention-in:4; docs:ctx=1/hist=8/ops-docs=8/other=4 | n/a |  |
| nfl.features.props_features | nfl/features/props_features.py | 914 | 983d61b9 2026-11-01 | tests:3(nfl_features); dead-importers:4(nfl.models.props, nfl.models.walkforward); docstring/comment-mention-in:3; docs:ctx=1/hist=3/ops-docs=4 | n/a |  |
| nhl.game.market_eval | nhl/game/market_eval.py | 580 | a84a0a8b 2026-11-11 | tests:3(game_market_eval); dead-importers:1(nhl.game.early_market); docs:ctx=1/hist=3/ops-docs=8 | n/a |  |
| nba.props.features | nba/props/features.py | 550 | 476d74a4 2026-10-16 | tests:7(nba_availability_features); dead-importers:6(nba.props.availability_study, nba.props.evaluate); docstring/comment-mention-in:1; docs:hist=7/ops-docs=5 | n/a |  |
| mlb.execution.kalshi.runner | mlb/execution/kalshi/runner.py | 494 | 480223f6 2026-10-04 | tests:1(kalshi_exec_runner); dead-importers:1(ev.props_exec); docs:hist=1 | n/a |  |
| nfl.models.props | nfl/models/props.py | 481 | dfcbd16f 2026-10-16 | tests:2(bettingpros_history_hooks); dead-importers:5(nfl.models.ablation, nfl.models.walkforward); docstring/comment-mention-in:2; docs:ctx=1/ops-docs=9 | n/a |  |
| nfl.sim.engine | nfl/sim/engine.py | 392 | b725940c 2026-11-05 | tests:1(nfl_sim); dead-importers:3(nfl.sim.derive, nfl.sim.evaluate); docs:hist=1/ops-docs=3 | n/a |  |
| nfl.sim.ratings | nfl/sim/ratings.py | 390 | 8583dfa2 2026-11-05 | tests:1(nfl_sim); dead-importers:1(nfl.sim.evaluate); docstring/comment-mention-in:1; docs:hist=1/ops-docs=3 | n/a |  |
| nfl.sim.fit | nfl/sim/fit.py | 380 | b725940c 2026-11-05 | tests:1(nfl_sim); dead-importers:4(nfl.sim.engine, nfl.sim.evaluate); docs:hist=1/ops-docs=3 | n/a |  |
| nba.props.train | nba/props/train.py | 292 | 924cda33 2026-10-14 | tests:2(nba_props_espn_data); lane-code:1(__init__); dead-importers:4(nba.props.availability_study, nba.props.evaluate); docstring/comment-mention-in:1; docs:hist=1/ops-docs=11 | n/a |  |
| mlb_core.odds.bettingpros_loader | mlb_core/odds/bettingpros_loader.py | 258 | 8e5eb384 2026-10-16 | tests:3(bettingpros_history_hooks); lane-code:4(hist_stage1); dead-importers:8(mlb_core.odds.props_residual, nfl.props.engine_eval); docstring/comment-mention-in:5; docs:ctx=1/hist=6/ops-docs=1 | n/a |  |
| mlb_core.eval.market_scoring | mlb_core/eval/market_scoring.py | 250 | a8d0daa7 2026-11-04 | tests:1(market_scoring); dead-importers:5(mlb_core.eval.gating, nba.game.market_eval); docs:ctx=1/hist=3/ops-docs=16 | n/a |  |
| nfl.sim.pbp_prep | nfl/sim/pbp_prep.py | 223 | c347a26d 2026-11-04 | tests:1(nfl_sim); dead-importers:4(nfl.sim.engine, nfl.sim.evaluate); docstring/comment-mention-in:1; docs:hist=1/ops-docs=3 | n/a |  |
| nba.props.espn_data | nba/props/espn_data.py | 205 | b63e03dc 2026-10-16 | tests:3(minutes_arm_s); dead-importers:3(nba.props.availability_study, nba.props.official_availability); docstring/comment-mention-in:3; docs:ctx=1/hist=3/ops-docs=3 | n/a |  |
| nba.data.official_report_capture | nba/data/official_report_capture.py | 202 | 4412c247 2026-11-13 | tests:1(official_report_capture); dead-importers:1(scripts.capture_official_reports); docstring/comment-mention-in:1; docs:ops-docs=2 | n/a |  |
| nba.props.dist | nba/props/dist.py | 175 | 924cda33 2026-10-14 | tests:2(bettingpros_history_hooks); lane-code:1(probabilities); dead-importers:4(nba.props.evaluate, nba.props.history_join); docstring/comment-mention-in:2; docs:hist=1/ops-docs=5 | n/a |  |
| nhl.props.history | nhl/props/history.py | 153 | 8e5eb384 2026-10-16 | tests:2(nhl_props_history); dead-importers:3(nhl.game.market_eval, nhl.props.bp_eval); docstring/comment-mention-in:1; docs:ctx=1/hist=7/ops-docs=3 | n/a |  |
| nfl.props.history_join | nfl/props/history_join.py | 116 | d7d4a33b 2026-10-14 | tests:1(bettingpros_history_hooks); dead-importers:3(nfl.models.walkforward, nfl.props.engine_eval); docstring/comment-mention-in:1 | n/a |  |
| nba.props.identity | nba/props/identity.py | 93 | 924cda33 2026-10-14 | tests:2(nba_props_identity); dead-importers:2(nba.props.espn_data, nba.props.score); docstring/comment-mention-in:2; docs:hist=1/ops-docs=1 | n/a |  |
| mlb_core.eval | mlb_core/eval/__init__.py | 1 | a8d0daa7 2026-11-04 | tests:4(gating_core); dead-importers:10(mlb_core.eval.gated_run, mlb_core.eval.gating); docs:hist=1/ops-docs=9 | n/a |  |

## Non-Python and non-module candidates

| Candidate | Lines | Last touch | Evidence (searches) | Class | Conf | Notes |
|---|---|---|---|---|---|---|
| deploy/deploy.sh | 206 (191 after the guard) | 6b4ffdae 2026-08-17 | Lines 1-15: header then `exit 1`; everything after is "historical reference only, unreachable" by the file's own text. Referenced only in CONTEXT.md:388 tree and docs. S7-style grep for `deploy/deploy.sh` finds no caller. | DEAD-1 (the 191 lines after exit 1 are provably unreachable; the 15-line guard is the file) | HIGH | Superseded by deploy/deploy_service.sh. Proof of life: none possible, it refuses to run. |
| deploy/gha/an-daily.yml | 141 | 32dac100 2026-11-18 | `diff -q deploy/gha/an-daily.yml .github/workflows/an-daily.yml` prints nothing (identical). Its README says it is a staging copy because the agent tooling cannot write .github/workflows. | DEAD-2 (duplicate of the installed workflow) | MED | Keep until Luc confirms the workflow is installed and running on GitHub (not checked: needs GitHub Actions run history). |
| scripts/fix_ops_issues.sh, fix_ops_issues_2.sh, pull_ops_logs.sh | 332 (93+141+98) | 6b656599 2026-06-24 | `git grep -w` on each stem: only beezy-ops/tech-debt-audit-2026-11-11.md and handoffs/handoff_2026-06-24_pillarize_mlb.md (history). Not in Docker image, no deploy/workflow reference. | DEAD-2 | MED | Nov 11 audit listed them as unreferenced. Proof of life: a person running them from a laptop, undetectable from git. |
| beezy-vip/components/landing/models-grid.tsx + models-grid-client.tsx + system-sparkline.tsx | 70+121+47=238 | f0f1ee9f 2026-11-02 / 98c4c0f6 2026-11-03 / 4aa8df30 2026-11-02 | S10: models-grid.tsx is imported by no file (only its own name appears in app/globals.css as a class); it is the only importer of models-grid-client, which is the only importer of system-sparkline. `git grep -F models-grid` confirms. | DEAD-1 (models-grid.tsx), DEAD-3 (its two children) | HIGH | Proof of life: a dynamic import by a string the grep cannot see (none found). |
| beezy-vip/components/today/slate-strip.tsx | 77 | 98c4c0f6 2026-11-03 | S10 + `git grep -F slate-strip` over beezy-vip: zero hits outside the file. | DEAD-1 | HIGH |  |
| beezy-vip/components/landing/hero-sparkline.tsx, hero-perf-card.tsx, live-ticker.tsx | 56+46+62=164 | 98c4c0f6 / a9f94a67 2026-11-03 | S10 + `git grep -F` on each stem: hero-sparkline and hero-perf-card zero hits; landing/live-ticker.tsx not imported (app/layout.tsx imports components/layout/live-ticker, a different file with the same stem). | DEAD-1 | HIGH | Same-stem collision: the live-ticker row is DEAD-1 only for the landing/ copy. |
| beezy-vip/lib/og.ts | 17 | d180ef80 2026-05-28 | S10: no import of @/lib/og or ./og in app/, components/, lib/ (next/og hits are the framework package, not this file); jest tests mention the path prefix only for other files. | DEAD-1 | MED | Verify against tests/legal-and-brand.test.tsx and models-and-research.test.tsx, which matched a loose `lib/og` grep. |
| beezy-vip/components/ui/waitlist-form.tsx | 78 | 207d2d98 2026-11-06 | Imported by tests/waitlist-form.test.tsx only. | DEAD-2 (test-only) | MED | Deleting needs the test deleted too. |
| contest-app/components/ui/lock-glyph.tsx | 10 | a7fee3f6 2026-12-08 | S10: no importer; contest-app/lib/contest/tickets.test.ts:343-344 asserts "the now-unused LockGlyph import is removed file-wide". | DEAD-1 | HIGH |  |
| discord-bot/ (21 src files, 13 commands) | about 6,685 incl tests | a479f63c 2026-10-21 | Every src file has at least one importer; index.js is the Docker entry; deploy scripts reference BEEZY_BOT_URL. | LIVE (no candidates) | n/a | deploy-commands.js is a manual CLI (0 importers, by design). |
| beezy-vip other source (319 of 328 non-test files) | n/a | n/a | S10 reachable from Next.js entry files. | LIVE at file level | n/a | Unused exports inside live files, unused public/ assets (194 files) and API routes with no in-repo caller (webhooks/stripe, og cards, sitemap, admin) were NOT analysed; some are called from outside (Stripe, tweet_drafter). |
| data/canonical_registry/*.csv (8 files) + data/market_capability_matrix.csv | about 44 KB total for the registry | n/a | Only reader is mlb_core/odds/canonical/registry.py (DEAD-3 cluster). /data/ is excluded from the Docker image by .gcloudignore. market_capability_matrix.csv is named only in registry docs. | DEAD-3 (registry CSVs); UNSETTLED (matrix) | LOW | Dies with mlb_core/odds/canonical if that cluster goes. |
| notebooks/*.ipynb (4), ipynb_CONTEXT, yrfi_master.csv (269 KB), WINDOW2_BUILD_NOTES.md | n/a | n/a | Notebooks are Colab-era (F5_Pro_v5, HR_Pro_v6, K_Pro_v1, NRFI_Pro_Complete_v17); yrfi_master.csv named by the NRFI notebook and the registry; WINDOW2_BUILD_NOTES.md named by RFQ window-2 docs. No code path. | UNSETTLED (non-code artifacts) | n/a | Not counted in the line totals. |

### Top-level mod04, mod04c, mod04d packages (28 Python files, 9,999 lines; not in the Docker image)

| Package | Lines | Last touch | Evidence | Class | Conf |
|---|---|---|---|---|---|
| mod04/ (11 files) | 5,593 | 3eee22ed 2026-11-25 | Imported only by tests/test_mod04_*.py (4 files). `git grep -E "^\s*(from|import) +mod04"` outside the package finds nothing else. | DEAD-2 (test-only) | MED |
| mod04c/ (9 Python files) | 2,158 | 8c11df17 2026-11-25 | Imported by scripts/mod04c_*.py and tests. scripts/mod04c_score_shadow.py writes EVSweep/mod04c/shadow/{nba,nhl}_assists/2026-12-27.json (GCS objects dated 2026-12-28T01:04Z and 01:23Z). It is not in the Docker image, so something off-GCP ran it. | UNSETTLED (live off-GCP) | n/a |
| mod04d/ (8 files) | 2,249 | 0d77cfd2 2026-11-25 | Imported by scripts/mod04d_bank_shadow.py, mod04d_walkforward_sanity.py and tests. No GCS prefix found for its shadow output. | DEAD-2 (scripts+tests only) | LOW |

## beezy-ops/ research lanes (UNSETTLED archive; 109 lanes with Python, 116,509 lines)

No image, workflow, deploy script, scheduler table or test references any path under beezy-ops/ (`git grep -n "beezy-ops\|beezy_ops" -- "*.py" ":!beezy-ops"` returns only a docstring in beezy-docs/text-audit/checks/check_registry.py). By git entry points all of it is unreachable, but these lanes are the evidence behind registry rows and some run off-GCP (live-sniper-signals, panel-fair, bestbook-eval, sog-book-channel). They are therefore UNSETTLED archive, not dead code; whether to keep them in git is a policy decision. "Registry rows" counts WORKSTREAMS.md rows in beezy-docs/WORKSTREAMS.md whose text contains the lane name as a whole token (a loose match: short names such as cbb can over-count).

| Lane | Py files | Lines | Last touch | Registry rows (first IDs) |
|---|---|---|---|---|
| live-sniper-signals | 88 | 23683 | df4a41fb 2026-12-07 | 18 (MAK-05, OPS-21, OPS-25, OPS-26) |
| tweet-drafter | 12 | 5989 | 76c88311 2026-12-03 | 2 (OPS-37, OPS-43) |
| mod58-replacement | 26 | 4971 | 7cff08f2 2026-12-20 | 1 (MOD-58) |
| sog-book-channel | 4 | 4100 | 1e77814f 2026-12-20 | 7 (OPS-211, OPS-213, OPS-224, RES-47) |
| res13-prose-binary | 11 | 2639 | 2f7aa3a1 2026-12-03 | 1 (RES-13) |
| kalshi-singles-study | 8 | 2430 | 3884bb56 2026-11-30 | 0  |
| panel-fair | 4 | 2346 | 68628cab 2026-12-18 | 9 (MAK-04, OPS-26, OPS-28, OPS-29) |
| bestbook-eval | 7 | 2293 | 2974b3bb 2026-12-08 | 12 (OPS-21, OPS-53, OPS-61, OPS-62) |
| kalshi-staleness | 2 | 2208 | 8dea6919 2026-11-30 | 5 (OPS-22, OPS-47, OPS-57, OPS-64) |
| nbc-pull-pc-bundle | 12 | 2045 | 8dea6919 2026-11-30 | 1 (OPS-65) |
| trunk-forward-extension | 8 | 1840 | 6134ab00 2026-12-03 | 2 (OPS-40, MOD-39) |
| cbb-gl-v2 | 10 | 1696 | 75918b52 2026-12-02 | 1 (MOD-19) |
| pc-fit-package | 6 | 1674 | 801b9724 2026-11-30 | 1 (RES-14) |
| engine-build | 8 | 1631 | 3504a624 2026-12-02 | 2 (MOD-07, MOD-49) |
| props_canary | 7 | 1617 | c3be92df 2026-12-03 | 3 (OPS-42, OPS-58, OPS-64) |
| novig-offset-ladder | 4 | 1613 | 8dea6919 2026-11-30 | 3 (MAK-01, OPS-59, OPS-192) |
| refit-program | 5 | 1612 | d2c2467d 2026-12-02 | 4 (OPS-30, BNK-15, BNK-16, RES-18) |
| tape-layer | 5 | 1574 | 76c88311 2026-12-03 | 8 (OPS-31, OPS-44, OPS-47, OPS-49) |
| nhl-advanced | 8 | 1561 | 898d0937 2026-12-02 | 4 (BNK-18, BNK-19, BNK-21, RES-33) |
| cbb | 8 | 1511 | 3884bb56 2026-11-30 | 6 (MAK-07, OPS-39, OPS-60, RES-52) |
| cbb-gl-v3 | 10 | 1487 | a1d43354 2026-12-03 | 2 (RES-52, MOD-27) |
| mod03e | 5 | 1196 | 3504a624 2026-12-02 | 1 (MOD-03) |
| novig-singles-study | 5 | 1171 | 801b9724 2026-11-30 | 0  |
| gl-wave3 | 2 | 1150 | 2f7aa3a1 2026-12-03 | 5 (OPS-30, MOD-11, MOD-12, MOD-40) |
| nbcsports-evidence | 9 | 1106 | 8dea6919 2026-11-30 | 0  |
| recorder-watchdog | 2 | 1106 | ef75086e 2026-11-30 | 1 (OPS-23) |
| backtest-frame | 4 | 1088 | 2f7aa3a1 2026-12-03 | 6 (OPS-38, OPS-39, BNK-24, MOD-48) |
| cbb-props | 5 | 1088 | 75918b52 2026-12-02 | 1 (BNK-24) |
| nhl-sog-prospective-bank | 2 | 977 | 1e77814f 2026-12-20 | 4 (NHL-09, NHL-14, MOD-24, MOD-35) |
| nba-advanced | 7 | 935 | 898d0937 2026-12-02 | 1 (BNK-20) |
| sgp-joint-study | 5 | 828 | 503c2026 2026-11-30 | 1 (MOD-48) |
| mod-nhl-blk-v2 | 1 | 824 | 536a6940 2026-12-03 | 1 (MOD-30) |
| bnk13-backfill | 4 | 817 | 3884bb56 2026-11-30 | 1 (BNK-13) |
| rotowire-fix-evidence | 14 | 816 | 503c2026 2026-11-30 | 0  |
| nba05-work | 9 | 807 | 8dea6919 2026-11-30 | 1 (NBA-05) |
| mod-per-v1 | 3 | 804 | 75918b52 2026-12-02 | 1 (MOD-13) |
| nhl-saves-mean-v2 | 3 | 790 | d2c2467d 2026-12-02 | 4 (OPS-30, OPS-196, NHL-02, NHL-08) |
| mod-stl-v2 | 1 | 745 | 09882588 2026-12-03 | 2 (MOD-28, MOD-49) |
| tape-join-work | 8 | 724 | 717b4359 2026-11-30 | 1 (MAK-02) |
| fleet | 3 | 719 | 2974b3bb 2026-12-08 | 32 (OPS-13, OPS-15, OPS-28, OPS-37) |
| signal-vs-noise-nhl | 5 | 699 | 898d0937 2026-12-02 | 2 (RES-31, RES-32) |
| prop-witness-weights | 4 | 694 | 801b9724 2026-11-30 | 0  |
| rebounds-shadow-arms | 1 | 694 | 2f7aa3a1 2026-12-03 | 1 (OPS-34) |
| bakeoff-outputs | 4 | 675 | 6400a720 2026-11-30 | 1 (RES-16) |
| mod-nhl-pts-v2 | 1 | 658 | 536a6940 2026-12-03 | 1 (MOD-31) |
| mod-ast-3pm-v2 | 2 | 654 | 3504a624 2026-12-02 | 4 (OPS-193, MOD-09, MOD-10, MOD-52) |
| mod-blk-v1 | 1 | 653 | 75918b52 2026-12-02 | 1 (MOD-15) |
| matchups-retest | 3 | 650 | 898d0937 2026-12-02 | 1 (MOD-20) |
| cbb-advanced | 4 | 638 | 75918b52 2026-12-02 | 1 (BNK-22) |
| marginals-beta-bridge-outputs | 2 | 628 | 8dea6919 2026-11-30 | 1 (RES-15) |
| mod-reb-v2 | 2 | 616 | 3504a624 2026-12-02 | 1 (MOD-08) |
| res07-work | 7 | 616 | 801b9724 2026-11-30 | 2 (OPS-59, RES-31) |
| mod-stl-v1 | 1 | 612 | 75918b52 2026-12-02 | 1 (MOD-14) |
| nhl-sog-v3 | 2 | 608 | 898d0937 2026-12-02 | 1 (MOD-21) |
| cbb-odds-backfill | 1 | 604 | 75918b52 2026-12-02 | 2 (OPS-38, BNK-17) |
| mod-tps-v1 | 4 | 604 | 75918b52 2026-12-02 | 1 (MOD-18) |
| nhl-saves-v11 | 4 | 590 | d2c2467d 2026-12-02 | 4 (OPS-30, OPS-196, NHL-02, NHL-07) |
| cbb-props-model-v3 | 1 | 574 | a1d43354 2026-12-03 | 1 (MOD-26) |
| nbc-merge-work | 2 | 573 | 8dea6919 2026-11-30 | 0  |
| mod-tov-v1 | 1 | 555 | 75918b52 2026-12-02 | 1 (MOD-16) |
| rfq-overnight-data-2026-11-26 | 8 | 555 | 503c2026 2026-11-30 | 0  |
| goalie-diagnostic | 1 | 536 | 898d0937 2026-12-02 | 1 (RES-37) |
| nhl-sog-lineup-diagnostic | 1 | 535 | 898d0937 2026-12-02 | 1 (RES-39) |
| nhl-wave3 | 3 | 521 | 2f7aa3a1 2026-12-03 | 5 (OPS-64, OPS-73, RES-43, NHL-09) |
| res12-run-outputs | 3 | 519 | 801b9724 2026-11-30 | 1 (RES-12) |
| nba-pbp-capture | 3 | 517 | 92624811 2026-12-02 | 1 (OPS-41) |
| thanksgiving-flow-2026-11-26 | 5 | 493 | 94cf021a 2026-11-30 | 0  |
| er-bp-work | 2 | 486 | 3884bb56 2026-11-30 | 1 (RES-15) |
| id-bridge-nba | 1 | 481 | c3be92df 2026-12-03 | 1 (BNK-26) |
| rfq-fullbank-run | 9 | 463 | 503c2026 2026-11-30 | 0  |
| backtest-program | 1 | 459 | 6134ab00 2026-12-03 | 3 (OPS-39, MOD-13, MOD-17) |
| marginals-diagnostic-outputs | 1 | 449 | 8dea6919 2026-11-30 | 1 (RES-15) |
| pricer-correction-work | 4 | 445 | 801b9724 2026-11-30 | 1 (MAK-02) |
| nhl-danger | 2 | 442 | d2c2467d 2026-12-02 | 2 (OPS-30, NHL-06) |
| rocketgt-replication | 2 | 439 | 898d0937 2026-12-02 | 1 (RES-38) |
| mod-ddtd-v1 | 3 | 435 | 75918b52 2026-12-02 | 1 (MOD-17) |
| nhl-sog-v4 | 1 | 411 | 898d0937 2026-12-02 | 1 (MOD-22) |
| shard-diagnosis-2026-12-02 | 1 | 411 | 75918b52 2026-12-02 | 0  |
| nfl-injury-archiver | 2 | 394 | 8dea6919 2026-11-30 | 1 (MOD-05) |
| nba-pbp-2026-27 | 3 | 383 | c3be92df 2026-12-03 | 3 (OPS-41, BNK-25, MOD-58) |
| witness-feed | 2 | 376 | 94cf021a 2026-11-30 | 3 (OPS-20, OPS-100, OPS-140) |
| mod-blk-v2 | 1 | 370 | 09882588 2026-12-03 | 2 (MOD-29, MOD-50) |
| play-call-work | 10 | 364 | 801b9724 2026-11-30 | 1 (MOD-63) |
| signal-vs-noise | 2 | 361 | 898d0937 2026-12-02 | 1 (RES-30) |
| breadth-exam-outputs | 2 | 334 | 3884bb56 2026-11-30 | 1 (RES-15) |
| live-odds-measurement | 1 | 328 | 8dea6919 2026-11-30 | 7 (OPS-21, OPS-49, OPS-64, OPS-65) |
| mod04-turnovers-probe | 1 | 318 | 8dea6919 2026-11-30 | 0  |
| cbb-props-model | 1 | 284 | 75918b52 2026-12-02 | 1 (MOD-23) |
| rfq-24h-verdict | 2 | 284 | 503c2026 2026-11-30 | 0  |
| probability-audit-work | 1 | 264 | 801b9724 2026-11-30 | 0  |
| nhl-goalie-archive | 2 | 261 | 76c88311 2026-12-03 | 1 (BNK-23) |
| rfq-interim-read-data-2026-11-25 | 1 | 259 | 503c2026 2026-11-30 | 0  |
| nfl-wind-study | 1 | 256 | 72f8cf1d 2026-12-08 | 3 (OPS-145, OPS-176, RES-40) |
| nfl-injuries | 1 | 234 | 3504a624 2026-12-02 | 2 (OPS-35, MOD-45) |
| er-revival-work | 2 | 231 | 3884bb56 2026-11-30 | 0  |
| nhl-shifts | 7 | 204 | d2c2467d 2026-12-02 | 2 (OPS-30, NHL-11) |
| tracking-archive | 3 | 202 | 2f7aa3a1 2026-12-03 | 1 (RES-23) |
| bettingpros-library-v1 | 1 | 189 | 3884bb56 2026-11-30 | 1 (OPS-101) |
| sog-work | 1 | 173 | 76c88311 2026-12-03 | 0  |
| rfq-deploy-prep | 1 | 159 | 503c2026 2026-11-30 | 0  |
| polymarket-paper-check | 1 | 145 | c3be92df 2026-12-03 | 1 (OPS-43) |
| aistudio | 1 | 131 | 2ea6ab81 2026-11-30 | 2 (NOV-03, PRD-04) |
| action-network-spike | 2 | 122 | 2ea6ab81 2026-11-30 | 1 (BNK-10) |
| novig-analysis-work | 1 | 101 | 8dea6919 2026-11-30 | 0  |
| arxiv-work | 2 | 100 | 6400a720 2026-11-30 | 0  |
| quoter-host | 1 | 84 | 801b9724 2026-11-30 | 2 (MAK-02, OPS-65) |
| wave3-scratch | 4 | 83 | 94cf021a 2026-11-30 | 0  |
| clean-copy-work | 1 | 59 | 3884bb56 2026-11-30 | 0  |
| an-backfill | 1 | 53 | 2ea6ab81 2026-11-30 | 1 (BNK-11) |

## Cross-check against the Nov 11 tech-debt audit (beezy-ops/tech-debt-audit-2026-11-11.md)

That audit listed 12 "unreferenced scripts" (no mention anywhere). Today: scripts/kalshi_hist_probe, kalshi_ua_probe, parlay_probe, parlay_catalog_probe, parlay_props_capture, bettingpros_scraper are DEAD-1 (agree). kalshi_explore, bettingpros_hr_backfill and submit_indexnow are no longer unreferenced (DEAD-2: later docs or the beezy-vip aeo test name them); the three .sh scripts are DEAD-2 (history docs only). The audit's "unimported dead modules 1,046 lines (8 modules)" and "nbadb inactives 93 lines, deletion ordered Nov 10, still present" are consistent with this census (nba/data/nbadb_inactives.py is still present, 93 lines; it appears in the DEAD-2/3 tables). The audit counted about 13,400 dead/dormant lines; this census finds a much larger unreached pool (97,741) because it counts everything not reached from an entry point, including about 82,000 lines that tests, docs or other dead files still name.

## Not checked, and how to settle it

- The real Cloud Run job and Cloud Scheduler lists, today. Only `gcloud storage ls` was used, per the brief. 193 modules (47,433 lines) are live in this census only because a deploy script names them; some of those jobs may have been retired (unknown which).
- VM and desktop crontabs, launchd/systemd units, and shell history. Most scripts/ and lane code run there, if at all.
- Job code that is inline in a job spec (the N5 capture job uses `python -c exec(os.environ["CAPTURE_CODE"])`): any module it imports is invisible to git.
- Other repos: the separate beezy-ops repo and any VM checkout (not on this Mac), and the unrelated-looking directories under the home folder (card-flipper, feeds-build, league-analytics, market-maker), which were not opened.
- GitHub Actions run history (is an-daily.yml firing, is deploy/gha a dead duplicate?) and Vercel route traffic.
- Unused functions and exports inside live files, unused frontend exports, unused public/ assets, unused npm/pip dependencies, and docs/notebooks volume (docs/, handoffs/, beezy-docs/ are 400+ files and not code).
- The string-constant graph cannot see a module name built at runtime; S8 found none, but a Cloud Run job started with `--args` computed in a shell variable (deploy/setup_ncaab_banking.sh and setup_ncaaf_banking.sh build `-m,$MODARGS` from a table) is only covered by the module names listed in those tables, which S3 reads.
- GCS corroboration (S9) is weak: many prefixes are shared with live writers, and an EMPTY prefix only says nothing was written under that name.

### Run sheet (read-only; for Luc or the parent, not run here)

On GCP: `gcloud run jobs list --region us-central1 --format="table(name,spec.template.spec.template.spec.containers[0].command,spec.template.spec.template.spec.containers[0].args)"`, then `gcloud scheduler jobs list --location us-central1 --format="table(name,state,schedule,lastAttemptTime)"`. Match every `-m <module>` or script path in the output against the first column of the DEAD and UNSETTLED tables; any hit proves live. On the VM/desktop: `crontab -l`, `launchctl list | grep -i beezy`, `systemctl list-timers --all` and `grep -rn "mlb-betting" ~/Library/LaunchAgents`. Anything not matched after that is a deletion candidate for the separate, Luc-authorised program.

## Totals

- Provably dead (DEAD-1, Python): 2,552 lines in 13 files.
- Provably dead (non-Python, DEAD-1): deploy/deploy.sh 191 lines after the exit guard; beezy-vip models-grid.tsx 70, slate-strip.tsx 77, hero-sparkline.tsx 56, hero-perf-card.tsx 46, landing/live-ticker.tsx 62, lib/og.ts 17 (MED), contest-app lock-glyph.tsx 10: 529 lines.
- **Total provably dead: 3,081 lines** (2,552 Python + 529 non-Python).
- Probably dead with tests/docs attached (DEAD-2 + DEAD-3 Python): 82,223 lines, plus 13,371 lines of test files that import only those modules (41 files), plus 711 lines of DEAD-2/3 frontend, shell and staging files (waitlist-form 78 + models-grid-client and system-sparkline 168 + 3 shell scripts 332 + deploy/gha copy 141, listed in the Non-Python table). Not safe to count until the run sheet is done.
- UNSETTLED (documented jobs/runners and lane code): 12,966 Python lines in product packages, 9,999 lines in mod04/04c/04d (mod04c live off-GCP), 116,509 lines in beezy-ops/ lanes.

Files named in this report: every row above is a path in the repo at 30553be0. The analysis tooling lives in the session scratchpad and is not committed; the searches are described in S1-S10 so they can be repeated.
