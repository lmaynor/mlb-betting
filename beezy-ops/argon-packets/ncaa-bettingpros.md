## Gemini prompt (copy-ready)

You are Gemini Argon, the final technical decider for the beezy.fyi stack. You have no GitHub access; everything you need is in this packet: a factual header, the complete PR body, the complete diff, and the operating facts. Judge from this record alone.

Context you are charged with knowing: the Kalshi RFQ system is a complete pricing and recording engine that has never quoted on any exchange (production quoting is refused in code; the production recorder was never provisioned). The Nov 3, 2026 leg-coverage study replayed 169,186 real settled combos (1,248,194 legs) and found only 4.0% of combos fully priced; NCAA legs were 19.4% of all legs and priced 0%. The Nov 10, 2026 coverage measurement (fresh demand pull Nov 1-10: NCAA = 130,099 legs, 22.0% of all legs, in 28.1% of combos) established that reachable NCAA demand is men's NCAAF + NCAAB moneyline/spread/total only (~110k legs over ~800 distinct events/week), that zero NCAA player-prop legs exist in the flow, and that ~30k women's basketball ML legs are carried by no source. Luc decided Nov 10, 2026: "Wire NCAA via BettingPros (free)". BettingPros already banks NCAAB game lines hourly in the fair book's exact quote shape; NCAAF was banked nowhere; ParlayAPI's NCAA data measured good but was rejected as the wrong purchase. Luc's gate for any RFQ production setup is demonstrated profitability confidence; this PR is coverage plumbing toward measurable evidence, not a quoting change, and the PR body carries that fair warning itself.

Review the PR: feat(rfq): NCAA game-leg coverage via banked BettingPros (NCAAF banker + fair-book wiring). PR #213: https://github.com/lmaynor/mlb-betting/pull/213. Branch feat/rfq-ncaa-bettingpros, remote head 483c0e37c36340d0587d1dd24f4ec95eed59abae (connector-created commit; all 16 changed files verified byte-identical to the local commit 71546bf19456dbdc4e74aa24cd48bb57b5589443 by git blob SHA), base main 3429be50875dfaf12a0d4128647bba802196b7ff.

Audit, at minimum:
1. Fail-closed mapping integrity: the BettingPros -> Kalshi crosswalk joins ONLY where the two sources' school names agree after normalization (plus documented aliases); unmapped teams are dropped and counted, never guessed; the NCAA team_code_fn resolves verbatim Kalshi school names only; the women's series prefix (KXNCAAWB*) is a different prefix from the men's (KXNCAAMB) and NCAAWB is deliberately absent from _COVERED_LEAGUES. Judge whether any path in this diff can price a leg off a guessed or mis-joined team.
2. Parse-set design: Kalshi concatenates team codes with no separator and split_teams requires exactly one split. The adapters parse ticker blobs against the census minus a minimum drop set (NCAAF {ME, ND}; NCAAB {AMER, CSB, EVAN, ILL, MASS, SF}; minimality verified by exhaustive subset search over involved codes; measured live cost 4 of 258 NCAAF and 7 of 185 NCAAB open GAME events fail closed). Dropped schools keep census, name, and crosswalk entries. Judge whether failing these blobs closed (REJ_AMBIGUOUS) rather than dropping the schools or guessing is the right treatment, and whether the slate_rows valid_codes change (banked path and replay builder pass the full census because those codes arrive pre-translated through the name-verified crosswalk, while the parse_event round-trip still runs against the parse set) reopens any guessing path.
3. Replay honesty: the verification used fresh local crawls via the shipped bankers, single-snapshot stores stamped with each file's own fetch time (the banker keeps latest-only; no historical NCAA snapshots exist anywhere), and a live OPEN combo corpus created after the snapshot stamps. Headline: NCAA legs priced 0% -> 63.0% (39,878/63,256); fully priced combos 161/18,379 (0.88%), with an explicit caveat that the Nov 3 baseline (4.0% fully priced, settled corpus, all sports' snapshots) is not directly comparable. Judge whether the method is point-in-time honest, whether anything is fabricated or back-stamped, and whether the headline claim and caveat are the right ones.
4. GAME_SD: ncaaf {margin 15.5, total 13.5}, ncaab {margin 11.0, total 13.5}, commented in code as UNVALIDATED league-typical starting points, NOT fitted. Judge whether shipping labeled-unvalidated interpolation SDs inside a fail-closed pricer is acceptable at this stage, or whether NCAA game legs should stay unpriced until fitted values exist.
5. Scope discipline: the task forbade any gate or pricer parameter change. Verify from the diff: the only pricer change is the _COVERED_LEAGUES literal plus its comment; the staleness gate stays 1500s; the cadence change is banker deploy-script only (NCAAB hourly -> every 20 min, new NCAAF script at */20). Also judge the interaction the diff creates between BETTINGPROS_MAX_AGE_MIN = 180.0 (reader-side file-age bound in the banked path) and the 1500s staleness gate applied at pricing time.
6. Overlap: PR #212 (open, branch fix/rfq-matching-fixes) also edits ev/kalshi_rfq_pricer.py; its _KNOWN_UNPRICED_SERIES hunk sits immediately after _COVERED_LEAGUES, which this branch edits. The PR flags a likely textual merge conflict whichever merges second. Judge whether flagging (rather than pre-reconciling against an unmerged branch) is the correct handling.
7. Tests: 431 passed across the targeted RFQ/banker/map/soccer suite set (all offline); new suites pin mapped/unmapped fail-closed behaviour, stale-quote rejection, women's series unpriced, the exact parse-drop sets as minimal and fail-closed, and AKR/UNCG census completion. Full tests/ run: branch 49 failed / 3,643 passed / 9 errors vs clean-main baseline rerun 49 failed / 3,621 passed / 9 errors (identical failure and error counts, environment-class missing-module failures; +22 passed are the new NCAA tests). Judge whether the baseline reconciliation is sufficient evidence of no regressions.

Return exactly this format:

feat(rfq): NCAA game-leg coverage via banked BettingPros (NCAAF banker + fair-book wiring)
VERDICT: APPROVE / FIX FIRST / REJECT
MERGE PRECONDITIONS:
REQUIRED FIXES:
OPTIONAL NOTES:
EVIDENCE BASIS: (cite the diff lines, PR body sections, and operating facts you relied on)

You are the decider, not a summarizer. If the evidence supports a different treatment than the PR takes, say so and specify it.

# Argon Review Packet: NCAA game-leg coverage via banked BettingPros (complete record)

Prepared Nov 10, 2026. This packet is self-contained: prompt first, then the factual header, the PR body verbatim, the full diff, and the operating facts. Nothing is summarized on Argon's behalf.

## Factual header

- Repo: lmaynor/mlb-betting (public). PR #213: https://github.com/lmaynor/mlb-betting/pull/213. Title: "feat(rfq): NCAA game-leg coverage via banked BettingPros (NCAAF banker + fair-book wiring)". Branch feat/rfq-ncaa-bettingpros, base main 3429be50875dfaf12a0d4128647bba802196b7ff. 16 files changed, +1336 / -20.
- Push state: the branch IS on GitHub (connector push-files, approval granted). Remote commit 483c0e37c36340d0587d1dd24f4ec95eed59abae. The remote tree was verified file by file against the local worktree at local commit 71546bf19456dbdc4e74aa24cd48bb57b5589443: all 16 changed files byte-identical by git blob SHA, no other files differ from base. (push-files rebuilds each pushed file's full content; it does not transmit files outside the 16 named paths.)
- PR state: CREATED as PR #213 with the body below (submitted verbatim; one later edit replaced the baseline-reconciliation placeholder sentence with the completed baseline numbers, which are also in the operating facts below). Luc merges PRs himself; nothing in this packet authorizes a merge.
- Nothing was provisioned, deployed, or run against any exchange. The deploy scripts in the diff are code only; creating the Cloud Run jobs and schedulers is a later deploy step. Daemon defaults and recorder job config are unchanged. All tests are offline. The replay crawls and corpus pull used public/unsigned reads and local files only; production GCS keys were untouched.
- Overlap: PR #212 (fix/rfq-matching-fixes, open) edits ev/kalshi_rfq_pricer.py immediately after _COVERED_LEAGUES; this branch edits the _COVERED_LEAGUES literal itself. A textual merge conflict is likely whichever merges second; flagged in the PR body, not reconciled. The soccer-dc branch (fix/soccer-kill-standalone-dc-edges, local-only) has zero file overlap with this branch.

## PR body (verbatim)

## Why

Luc's Nov 10, 2026 decision: wire NCAA game-leg coverage into the Kalshi RFQ fair book via BettingPros (free), per the coverage measurement in `~/workspace/beezy/ncaa-coverage-measurement-2026-11-10.md` (demand pull Nov 1-10, 2026: NCAA = 130,099 legs, 22.0% of all combo legs, in 28.1% of combos; reachable demand is men's NCAAF + NCAAB moneyline/spread/total only, ~110k legs over ~800 distinct events/week; zero NCAA player-prop legs exist in the flow; ~30k women's basketball ML legs are carried by no source and stay unpriced by design).

BettingPros already banks NCAAB game lines hourly in exactly the fair book's quote shape (10-16 books, ~100% gate pass where quoted). NCAAF was banked nowhere. This PR adds the NCAAF banker, wires both sports' banked BettingPros quotes into the fair book, and adds the team-code mapping, with fail-closed behaviour everywhere a mapping or quote is missing. **No gate or pricer parameter changes anywhere in this PR** (staleness gate stays 1500s; the banker cadence change below is what makes banked rows usable inside it).

## Headline evidence: leg-coverage replay, before / after

Method (point-in-time honest): fresh local crawls via the shipped bankers (`--out` to local files; production GCS keys untouched). NCAAF BettingPros crawl completed 2026-11-10 18:26:09 UTC (12 games, 521 quotes, 0 failed requests); NCAAB crawl completed 2026-11-10 18:34:33 UTC (128 games, 2,631 quotes). Stores built with the new `store_from_bettingpros_ladders` (single-snapshot stores stamped with each file's own fetch time; `SnapshotStore.book_at` never returns a snapshot stamped after the combo). Corpus: live OPEN all-sports combos created after the snapshot stamps, pulled from Kalshi's public API (25 pages at limit 1000, a capped sample): 18,379 combos, 245,231 legs, 63,256 NCAA legs; 5,362 combos contain at least one NCAA leg. Measure pass = the replay's `MEASURE_CFG` through `KalshiRFQPricer`; per-family detail via `audit_legs`.

| Metric | Before (no NCAA snapshots) | After (BettingPros NCAA wired) |
|---|---|---|
| NCAA legs priced | 0 / 63,256 (0%) | 39,878 / 63,256 (**63.0%**) |
| All legs priced | n/a (NCAA-only store) | 36,092 / 245,231 (14.7%) |
| Fully priced combos | 0 | 161 / 18,379 (0.88%) |

Per-family priced share (HIT_exact + HIT_curve): KXNCAAMBGAME 87.0% (32,392/37,224), KXNCAAFSPREAD 58.6%, KXNCAAFGAME 47.1% (3,427/7,274; misses are `no_game_line` — a 12-game Tuesday NCAAF crawl against a week of flow), KXNCAAMBSPREAD 51.7%, KXNCAAMBTOTAL 45.6%. KXNCAFTOTAL had 0 legs in this corpus (unmeasured, not failed). Women's KXNCAAWBGAME: 0 priced, 8,597 legs all `sport_not_covered`, as designed. Team totals likewise 0 / `sport_not_covered`.

**Comparability caveat:** the Nov 3 baseline (4.0% fully priced) is a SETTLED corpus priced against ALL sports' banked snapshots; this run prices a LIVE OPEN corpus with ONLY the two NCAA snapshots present, so a combo can only be fully priced if every leg is NCAA. The honest headline is the NCAA-leg share (0% -> 63.0%) and the per-family hits; the 0.88% fully-priced figure is a lower bound under single-snapshot, single-source conditions (one Tuesday crawl; NCAAF slate nearly empty midweek), not a regression vs 4.0%.

**Fair warning (carried from the measurement):** coverage is not edge. Luc's profitability gate for any RFQ production setup is untouched by this PR; it enlarges the measurable funnel, it does not demonstrate that quoting makes money.

## What changed

1. **NCAAF BettingPros banker** (`ev/ncaaf_banker.py`, new): sibling of `ev/ncaab_banker.py`. BettingPros /v3 markets {198: ml, 199: total, 200: spread} (probed live from the /v3 catalog 2026-11-10; ids 209/211/212 are 1H duplicates, not used). Kalshi series {KXNCAAFGAME: ml, KXNCAAFSPREAD: spread, KXNCAFTOTAL: total}. Output `Odds/{source}_live/ncaaf/game_lines_latest.json` in the same shape as NCAAB. Deploy script `deploy/setup_ncaaf_banking.sh` follows the NCAAB conventions (project concrete-crow-445205-m4, region us-central1, feeds image, `CONFIRM_IMAGE_HAS_NCAAF_BANKER=1` guard, PAUSE/RESUME): jobs `ncaaf-bank-bp` + `ncaaf-bank-kalshi`, cron `*/20 * * 8-12,1 *` America/Chicago, timeout 900s. **Nothing was provisioned; job creation is a later deploy step.**
2. **NCAAB banker cadence** (`deploy/setup_ncaab_banking.sh`): hourly -> every 20 min Nov-Apr, timeout 600s -> 900s, with a CADENCE header note. Hourly rows are usable only ~25 min/hour against the 1500s staleness gate; 20-min cadence keeps banked rows inside the gate as it stands. The gate itself is unchanged. `ev/ncaab_banker.py` gained only an optional `markets` override on `bp_parse_event` (shared with the NCAAF banker).
3. **Team-code census + crosswalk** (`ev/sports/ncaa_teams.py`, new, generated from live data 2026-11-10): Kalshi code universe with each code's verbatim school name taken from Kalshi's own `yes_sub_title` on open GAME markets; BettingPros code -> Kalshi code crosswalk joined ONLY where the two sources' school names agree after normalization (plus documented aliases); fail closed otherwise. NCAAF: 258 BP codes mapped (sole unmapped `VLB` Virginia-Lynchburg, D2). NCAAB: 299 mapped of 345 BP-named (46 unmapped are genuine mismatches / D2-D3, fail closed). Census completion during review: AKR (Akron) and UNCG (UNC Greensboro) were found on open men's markets the first census missed and added -> NCAAB census 301 codes / 301 names; NCAAF census re-verified complete at 266 codes against a fresh pull.
4. **Adapters** (`ev/sports/ncaaf.py`, `ev/sports/ncaab.py`, new): `SportAdapter` entries registered in `ADAPTERS` (now {nfl, nba, nhl, soccer, ncaaf, ncaab}); NCAAF carries `series_tickers={"total": "KXNCAFTOTAL"}` (one A, verified in Kalshi's /series listing 2026-11-10) via the new `series_tickers` field + `series_prefix()` helper on the base adapter. The women's series prefix `KXNCAAWB*` differs from the men's `KXNCAAMB` on purpose, so women's legs classify `sport_not_covered`.
5. **Pricer registry** (`ev/kalshi_rfq_pricer.py`): `_COVERED_LEAGUES` gains NCAAF->ncaaf, NCAF->ncaaf (the lazy regex group parses `KXNCAFTOTAL-` as `NCAF`), NCAAMB->ncaab. `NCAAWB` is deliberately absent. No other pricer change.
6. **GAME_SD** (`ev/kalshi_game_legs.py`): `"ncaaf": {"margin": 15.5, "total": 13.5}`, `"ncaab": {"margin": 11.0, "total": 13.5}` — commented in code as UNVALIDATED league-typical starting points, NOT fitted values, following the repo's per-sport pattern. The NCAA branch of `team_code_fn` resolves verbatim Kalshi school names only.
7. **Fair-book wiring** (`ev/kalshi_game_banked.py`): `BANKED_SPORTS` gains ncaaf/ncaab; BettingPros feed 3 (`Odds/bettingpros_live/{sport}/game_lines_latest.json`, max age 180 min) read via `read_latest_bettingpros`; `events_from_bettingpros` translates BP codes through the crosswalk (unmapped games dropped and counted, never guessed) and delegates to `events_from_bestbook`. Daemon defaults and recorder job config are NOT changed (deploy step for later).
8. **Replay store builder** (`ev/kalshi_rfq_replay.py`): `store_from_bettingpros_ladders(sport, snaps)` builds a `SnapshotStore` through the live conversion path. The banker keeps latest-only (no history), so in practice this is a single-snapshot store stamped with the file's own fetch time: point-in-time honest for combos created after that stamp, silent (NO_SNAPSHOT) earlier. No historical NCAA snapshots exist anywhere; stamping a crawl at an earlier time would fabricate data, which is why the verification above used a live corpus.

## Parse-set design (ticker blobs fail closed, never guessed)

Kalshi concatenates team codes with NO separator, and `ev/kalshi_map.split_teams` requires EXACTLY ONE split. Measured on the full census, exactly 4 distinct ambiguous blobs exist in NCAAF (HCUND, MEMORE, MEMOSU, WMUND — prefix collisions HC/HCU, ME/MEM, WM/WMU around ND/UND, ORE, OSU) and 10 in NCAAB (HCUCSB, HCUSF, MASSLBSU, MASSLMD, NEVILL, SFAMER, SIUEVAN, UNCAMER, WMUCSB, WMUSF). Every involved code is live-used, so dropping schools from the census was rejected. Instead, adapters parse with `parse_codes`: the census minus a minimum drop set that makes every remaining ordered pair split uniquely (minimality verified by exhaustive subset search over involved codes): NCAAF drops {ME (Maine), ND (Notre Dame)}; NCAAB drops {AMER, CSB, EVAN, ILL, MASS, SF}. Dropped schools KEEP their census entries, verbatim names, and crosswalk entries — only ticker-blob parsing excludes them, so a blob whose only split needs a dropped code fails closed as REJ_AMBIGUOUS, never guessed. Measured live cost (2026-11-10 slate): NCAAF 4 of 258 open GAME events fail closed (BCND, MEALBY, SMUND, UNHME); NCAAB 7 of 185 (AMERDREX, CSBWIU, EVANMTU, ILLTTU, MASSLMASS, MONTSF, SHSUILL).

Related fix the replay exposed: `slate_rows` validated resolved teams against the parse set, silently dropping banked games touching a parse-dropped school even though those codes arrive pre-translated through the name-verified crosswalk, never by blob-splitting. `slate_rows(..., valid_codes=None)` now defaults to `adapter.codes`, and the NCAA banked path plus the replay store builder pass the full census. The `parse_event` round-trip inside `slate_rows` still runs against the parse set. The soccer `slate_rows` path was checked and left untouched. Verified: the banked NCAAB file converts to 3,099 rows / 110 games priced.

## Overlap flag: PR #212

PR #212 (branch `fix/rfq-matching-fixes`, open) also edits `ev/kalshi_rfq_pricer.py`: its `_KNOWN_UNPRICED_SERIES` hunk sits immediately after `_COVERED_LEAGUES`, and this branch edits the `_COVERED_LEAGUES` literal itself with an adjacent comment. A textual merge conflict is likely whichever merges second. Flagged here rather than silently reconciled; no other file overlaps (soccer-dc branch: zero overlap).

## Tests

- Targeted suite set (15 files: RFQ, replay, banked, NCAAB banker + board, NCAA wiring, NCAAF banker, kalshi map/client/exec/sgp, novig gate, offseason, soccer, prop ladder): **431 passed, 0 failed** (all offline).
- New tests: `tests/test_ncaaf_banker.py` (banker shape/markets), `tests/test_kalshi_ncaa_wiring.py` (mapped/unmapped teams fail closed, stale quotes rejected, women's series unpriced, parse-set drop sets pinned as minimal and fail-closed, AKR/UNCG census completion, dropped schools still resolve by name/crosswalk). `tests/test_kalshi_rfq.py`: two expectation lines updated for intended behaviour (`KXNCAAFSPREAD-` now `no_game_line` since NCAAF is covered; new assertion pins `KXNCAAWBGAME-` == `sport_not_covered`).
- Full `tests/` run on this branch: 3,643 passed, 49 failed, 9 errors, 7 skipped (1 deselected: an admin-auth test that fails with ModuleNotFoundError). The failures are environment-class (missing optional modules in this VM's venv). Baseline reconciliation (full suite rerun on clean main 3429be50, same venv, same deselect): main = 49 failed / 3,621 passed / 9 errors / 7 skipped; this branch = 49 failed / 3,643 passed / 9 errors / 7 skipped. Identical failure and error counts; the +22 passed are the new NCAA tests. No new failures attributable to this PR.

## Not in this PR

No merge, no deploy, no cloud job provisioning, no daemon/recorder config change, no gate or pricer parameter change, no ParlayAPI NCAA wiring (measured good data, wrong purchase — Luc chose BettingPros free), no women's or team-total or 1H/period coverage, no player props (none exist in the flow).


## Full diff

```diff
diff --git a/deploy/setup_ncaab_banking.sh b/deploy/setup_ncaab_banking.sh
index 12da720..5dc27f9 100644
--- a/deploy/setup_ncaab_banking.sh
+++ b/deploy/setup_ncaab_banking.sh
@@ -2,11 +2,17 @@
 # setup_ncaab_banking.sh -- provision the NCAAB game-line banking jobs (BettingPros + Kalshi). BestBook's cbb crawl is
 # deploy/setup_bestbook_live.sh (bb-live-cbb).
 #
-#   ncaab-bank-bp       python -m ev.ncaab_banker --source bettingpros   hourly at :35, Nov-Apr
+#   ncaab-bank-bp       python -m ev.ncaab_banker --source bettingpros   every 20 min, Nov-Apr (see CADENCE below)
 #   ncaab-bank-kalshi   python -m ev.ncaab_banker --source kalshi        hourly at :40, Nov-Apr
 #   ncaab-board         python -m ev.ncaab_board                         hourly at :55, Nov-Apr (joins the three banked feeds + BestBook's
 #                                                                        cbb file into EVSweep/ncaab_games/odds_board_latest.json, the Game Lines board)
 #
+# CADENCE (changed 2026-11-10 with the RFQ fair-book wiring): the BettingPros bank now also feeds the Kalshi RFQ fair
+# book (ev.kalshi_game_banked), whose leg staleness gate is 1500 s -- an hourly bank leaves its rows usable only
+# ~25 min of each hour (NCAA coverage measurement, 2026-11-10). The BP row therefore runs every 20 min in season.
+# The Kalshi bank and the board stay hourly: the board's join horizon is 180 min and Kalshi rows never enter a
+# consensus. Re-running this script applies the new cron; nothing else about the jobs changes.
+#
 # Each writes Odds/{source}_live/ncaab/game_lines_latest.json (BestBook's ladder shape; the previous good file is kept when a
 # crawl finds no priced games). Both feeds are free and unauthenticated: no ParlayAPI credits. Sources keep their own team codes
 # (no cross-source D1 code map exists yet). Nothing reads these files yet: this is banking only.
@@ -26,7 +32,7 @@ SCHED_SA="scheduler-invoker@${PROJECT_ID}.iam.gserviceaccount.com"
 
 # job|module args|cron (America/Chicago); the board runs after the :35 / :40 banks and BestBook's :50 crawl
 ROWS=(
-  "ncaab-bank-bp|ev.ncaab_banker,--source,bettingpros|35 * * 11-12,1-4 *"
+  "ncaab-bank-bp|ev.ncaab_banker,--source,bettingpros|*/20 * * 11-12,1-4 *"
   "ncaab-bank-kalshi|ev.ncaab_banker,--source,kalshi|40 * * 11-12,1-4 *"
   "ncaab-board|ev.ncaab_board|55 * * 11-12,1-4 *"
 )
@@ -54,7 +60,7 @@ for row in "${ROWS[@]}"; do
          --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"
          --set-env-vars="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION}"
          --command="python" --args="-m,$MODARGS"
-         --task-timeout="600s" --max-retries=1 --memory="512Mi" --cpu="1")
+         --task-timeout="900s" --max-retries=1 --memory="512Mi" --cpu="1")
   if gcloud run jobs describe "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
     echo "Updating Cloud Run job $JOB..."
     gcloud run jobs update "$JOB" "${FLAGS[@]}" --project="$PROJECT_ID" --quiet
diff --git a/deploy/setup_ncaaf_banking.sh b/deploy/setup_ncaaf_banking.sh
new file mode 100644
index 0000000..29a19ab
--- /dev/null
+++ b/deploy/setup_ncaaf_banking.sh
@@ -0,0 +1,87 @@
+#!/usr/bin/env bash
+# setup_ncaaf_banking.sh -- provision the NCAAF game-line banking jobs (BettingPros + Kalshi). Follows
+# deploy/setup_ncaab_banking.sh row-for-row.
+#
+#   ncaaf-bank-bp       python -m ev.ncaaf_banker --source bettingpros   every 20 min, Aug-Jan
+#   ncaaf-bank-kalshi   python -m ev.ncaaf_banker --source kalshi        every 20 min, Aug-Jan
+#
+# CADENCE (deliberate, differs from the NCAAB hourly rows): the RFQ pricer's leg staleness gate is 1500 s, so an hourly
+# bank leaves NCAA rows usable only ~25 min of each hour (the coverage measurement of 2026-11-10). A 20-minute cadence
+# inside the season keeps every banked row inside the gate. BettingPros' offers crawl is slow by design (paged at 10,
+# ~0.8 s/page): a Saturday-window execution that overruns its slot is bounded by the 900 s task timeout, and the banker
+# keeps the previous good file whenever a crawl finds no priced games, so an overrun degrades to a skipped cycle, never
+# to an empty file. Both feeds are free and unauthenticated: no ParlayAPI credits, no pool impact.
+#
+# Each writes Odds/{source}_live/ncaaf/game_lines_latest.json (BestBook's ladder shape). Sources keep their own team
+# codes; the BettingPros -> Kalshi crosswalk is applied by the consumer (ev.kalshi_game_banked via
+# ev.sports.ncaa_teams), never by the banker.
+#
+# NOT RUN by the PR that introduces it: provisioning is a deploy step for Luc, like setup_ncaab_banking.sh was.
+#
+# Usage:
+#   PROJECT_ID=concrete-crow-445205-m4 CONFIRM_IMAGE_HAS_NCAAF_BANKER=1 bash deploy/setup_ncaaf_banking.sh
+#   PAUSE=1 / RESUME=1 PROJECT_ID=... bash deploy/setup_ncaaf_banking.sh      # pause / resume every ncaaf-bank-* scheduler
+#   Test one run now:  gcloud run jobs execute ncaaf-bank-bp --region=us-central1 --wait
+set -euo pipefail
+
+PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID env var}"
+REGION="us-central1"
+SERVICE_NAME="mlb-betting"
+IMAGE="${IMAGE:-gcr.io/${PROJECT_ID}/mlb-betting-feeds}"
+SA_EMAIL="${SERVICE_NAME}-sa@${PROJECT_ID}.iam.gserviceaccount.com"
+SCHED_SA="scheduler-invoker@${PROJECT_ID}.iam.gserviceaccount.com"
+
+# job|module args|cron (America/Chicago); */20 keeps banked rows inside the pricer's 1500 s staleness gate
+ROWS=(
+  "ncaaf-bank-bp|ev.ncaaf_banker,--source,bettingpros|*/20 * * 8-12,1 *"
+  "ncaaf-bank-kalshi|ev.ncaaf_banker,--source,kalshi|*/20 * * 8-12,1 *"
+)
+
+for MODE in PAUSE RESUME; do
+  if [ "${!MODE:-0}" = "1" ]; then
+    verb=$(echo "$MODE" | tr 'A-Z' 'a-z')
+    for s in $(gcloud scheduler jobs list --location="$REGION" --project="$PROJECT_ID" --format='value(ID.basename())' | grep '^ncaaf-bank-'); do
+      gcloud scheduler jobs "$verb" "$s" --location="$REGION" --project="$PROJECT_ID" --quiet
+    done
+    echo "All ncaaf-bank-* schedulers: $verb done."; exit 0
+  fi
+done
+
+[ "${CONFIRM_IMAGE_HAS_NCAAF_BANKER:-0}" = "1" ] || {
+  echo "REFUSING: set CONFIRM_IMAGE_HAS_NCAAF_BANKER=1 once $IMAGE contains ev/ncaaf_banker.py."
+  echo "(An older image has no ev.ncaaf_banker: every execution would fail.)"; exit 1; }
+
+gcloud iam service-accounts describe "$SA_EMAIL" --quiet >/dev/null || { echo "ERROR: $SA_EMAIL not found."; exit 1; }
+gcloud container images describe "$IMAGE" --quiet >/dev/null 2>&1 || { echo "ERROR: $IMAGE not found."; exit 1; }
+
+for row in "${ROWS[@]}"; do
+  IFS='|' read -r JOB MODARGS CRON <<<"$row"
+  FLAGS=(--image="$IMAGE" --region="$REGION" --service-account="$SA_EMAIL"
+         --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"
+         --set-env-vars="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION}"
+         --command="python" --args="-m,$MODARGS"
+         --task-timeout="900s" --max-retries=1 --memory="512Mi" --cpu="1")
+  if gcloud run jobs describe "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
+    echo "Updating Cloud Run job $JOB..."
+    gcloud run jobs update "$JOB" "${FLAGS[@]}" --project="$PROJECT_ID" --quiet
+  else
+    echo "Creating Cloud Run job $JOB..."
+    gcloud run jobs create "$JOB" "${FLAGS[@]}" --project="$PROJECT_ID" --quiet
+  fi
+  # scheduler-invoker needs run.invoker ON THE JOB (docs/solutions/runtime-errors/scheduler-invoker-needs-run-invoker-per-job.md)
+  gcloud run jobs add-iam-policy-binding "$JOB" --region="$REGION" --project="$PROJECT_ID" \
+    --member="serviceAccount:${SCHED_SA}" --role="roles/run.invoker" --quiet >/dev/null
+
+  URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB}:run"
+  SCHED_FLAGS=(--schedule="$CRON" --time-zone="America/Chicago" --uri="$URI" --http-method="POST"
+               --oauth-service-account-email="$SCHED_SA"
+               --oauth-token-scope="https://www.googleapis.com/auth/cloud-platform"
+               --location="$REGION" --project="$PROJECT_ID"
+               --description="Trigger $JOB (ncaaf banking)")
+  if gcloud scheduler jobs describe "$JOB" --location="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
+    gcloud scheduler jobs update http "$JOB" "${SCHED_FLAGS[@]}" --quiet
+  else
+    gcloud scheduler jobs create http "$JOB" "${SCHED_FLAGS[@]}" --quiet
+  fi
+done
+echo "NCAAF banking jobs and schedulers provisioned (enabled)."
diff --git a/ev/kalshi_game_banked.py b/ev/kalshi_game_banked.py
index 71cf11a..6340788 100644
--- a/ev/kalshi_game_banked.py
+++ b/ev/kalshi_game_banked.py
@@ -3,7 +3,7 @@ ev.kalshi_game_banked -- game-line fair values for the Kalshi RFQ fair book from
 
 ev.kalshi_game_legs.fetch_game_rows pulls a live ParlayAPI slate (1 credit per market per sport per pull, capped at
 --max-daily-game-credits, so the pull cadence stretches to ~1.8 h and every row is older than the pricer's staleness gate most of
-the time). It needs PARLAY_API_KEY, and with no key every game / spread / total leg is unmapped. Two free feeds already hold the same
+the time). It needs PARLAY_API_KEY, and with no key every game / spread / total leg is unmapped. Free feeds already hold the same
 lines:
 
   1. BestBook live ladders   Odds/bestbook_live/{sport}/game_lines_latest.json (ev.bestbook_game_lines; hourly crawl; NFL, NBA, NHL).
@@ -11,8 +11,13 @@ lines:
                              directly instead of being interpolated from one or two lines.
   2. Banked ParlayAPI        OddsAccum/{sport}/raw/{day}/game_lines_{HHMM}.json (nba.game.odds_feed; NBA / NHL only, ~6 runs a day).
                              Used only when BestBook has nothing fresh for the sport.
+  3. BettingPros NCAA        Odds/bettingpros_live/{ncaaf,ncaab}/game_lines_latest.json (ev.ncaaf_banker / ev.ncaab_banker;
+                             $0, the ONLY source for NCAA). The banked games carry BettingPros team codes; they are translated
+                             through the name-joined crosswalk (ev.sports.ncaa_teams) and a game with either team unmapped is
+                             dropped, never guessed. Kalshi's own rows inside that file never enter the consensus (slate_rows
+                             excludes the kalshi book; the bankers already drop consensus / DFS / sharp kinds).
 
-Both are converted to the ParlayAPI slate shape and priced by ev.kalshi_game_legs.slate_rows, so the leave-Kalshi-out consensus, DFS
+All are converted to the ParlayAPI slate shape and priced by ev.kalshi_game_legs.slate_rows, so the leave-Kalshi-out consensus, DFS
 exclusion, Kambi folding, half-point filter, NHL-totals-disabled rule and rung interpolation are the SAME code as the live path.
 
 updated_ts is the feed's own timestamp (BestBook `fetched_at`, the snapshot's `timestamp`), never the read time: the leg gate's
@@ -22,6 +27,7 @@ Nothing here is validated against settled outcomes.
 
 from __future__ import annotations
 
+import json
 import logging
 from datetime import datetime, timezone
 
@@ -32,9 +38,12 @@ from mlb_core.alerts.discord_routes import canonical_book
 
 log = logging.getLogger("ev.kalshi_game_banked")
 
-BANKED_SPORTS = ("nfl", "nba", "nhl")
+BANKED_SPORTS = ("nfl", "nba", "nhl", "ncaaf", "ncaab")
 BESTBOOK_MAX_AGE_MIN = 180.0               # same horizon as ev.game_odds_board: the crawl is hourly, three misses = not live
 PARLAY_BANKED_KEY = {"nba": "basketball_nba", "nhl": "icehockey_nhl"}     # NFL game lines are not banked from ParlayAPI
+BETTINGPROS_SPORTS = ("ncaaf", "ncaab")    # banked by ev.ncaaf_banker / ev.ncaab_banker, BettingPros ladder shape
+BETTINGPROS_KEY = "Odds/bettingpros_live/{sport}/game_lines_latest.json"
+BETTINGPROS_MAX_AGE_MIN = 180.0            # the banker cadence is <= 25 min in game windows; hours-old rows are not a live feed
 
 
 def _price(v):
@@ -108,11 +117,78 @@ def events_from_bestbook(sport: str, games: list, now_dt: datetime) -> tuple[lis
     return events, stats
 
 
+def read_latest_bettingpros(sport: str, now_dt: datetime, max_age_min: float = BETTINGPROS_MAX_AGE_MIN) -> tuple[list | None, dict]:
+    """The BettingPros banker's latest ladder file for one NCAA sport -> (games, meta); games is None (with meta['reason'])
+    when the file is missing, undated, older than max_age_min, or holds no games. Same contract as
+    ev.bestbook_events.read_latest_game_lines."""
+    from mlb_core import storage
+    try:
+        obj = json.loads(storage.read_bytes(BETTINGPROS_KEY.format(sport=sport)))
+    except Exception as exc:  # noqa: BLE001
+        return None, {"reason": f"no BettingPros game-lines file yet ({type(exc).__name__})"}
+    stamp = _dt(obj.get("fetched_at"))
+    if stamp is None:
+        return None, {"reason": "BettingPros game-lines file has no fetched_at"}
+    age = (now_dt - stamp).total_seconds() / 60.0
+    games = obj.get("games") or []
+    meta = {"age_min": round(age, 1), "fetched_at": stamp.isoformat(), "games": len(games),
+            "quotes": (obj.get("counts") or {}).get("quotes")}
+    if age > max_age_min:
+        return None, {**meta, "reason": f"BettingPros game-lines file is {age:.0f} min old (> {max_age_min:.0f})"}
+    if not games:
+        return None, {**meta, "reason": "BettingPros game-lines file has no games"}
+    return games, meta
+
+
+def events_from_bettingpros(sport: str, games: list, now_dt: datetime) -> tuple[list[dict], dict]:
+    """BettingPros-banked NCAA games -> (ParlayAPI-slate-shaped events, stats). The banked games are in the BestBook ladder
+    shape, but their team codes are BettingPros' own: each is translated through the name-joined crosswalk
+    (ev.sports.ncaa_teams.bp_to_kalshi) and the translated game goes through events_from_bestbook unchanged. A game with
+    either team unmapped is dropped and counted (fail closed: an unmapped school is never guessed)."""
+    from ev.sports.ncaa_teams import bp_to_kalshi
+    stats = {"games_in": 0, "unmapped_teams": 0}
+    translated: list[dict] = []
+    for g in games or []:
+        if not isinstance(g, dict):
+            continue
+        stats["games_in"] += 1
+        away = bp_to_kalshi(sport, str(g.get("away_team") or ""))
+        home = bp_to_kalshi(sport, str(g.get("home_team") or ""))
+        if not away or not home or away == home:
+            stats["unmapped_teams"] += 1
+            continue
+        translated.append({**g, "away_team": away, "home_team": home})
+    events, ev_stats = events_from_bestbook(sport, translated, now_dt)
+    return events, {**stats, **ev_stats}
+
+
+def _bettingpros_game_rows(sport: str, now: float, now_dt: datetime) -> tuple[list[dict], dict]:
+    """One NCAA sport's rows from its BettingPros banked file: (rows, stats) with stats['unavailable'] when nothing served."""
+    games, meta = read_latest_bettingpros(sport, now_dt)
+    if not games:
+        return [], {"unavailable": meta.get("reason") or "no BettingPros game lines"}
+    events, ev_stats = events_from_bettingpros(sport, games, now_dt)
+    if not events:
+        return [], {"unavailable": "BettingPros file held no translatable upcoming game", **ev_stats}
+    stamp = _dt(meta.get("fetched_at"))
+    # identity team_code validates against the FULL census (ncaa_teams), not the adapter's parse set: the
+    # codes here come from the name-verified crosswalk, never from splitting a separator-free ticker blob, so
+    # parse-dropped schools (Notre Dame, Illinois, ...) price normally on this path.
+    from ev.sports.ncaa_teams import NCAAF_KALSHI_CODES, NCAAB_KALSHI_CODES
+    census = NCAAF_KALSHI_CODES if sport == "ncaaf" else NCAAB_KALSHI_CODES
+    r, s = slate_rows(events, sport, stamp.timestamp() if stamp else now,
+                      team_code=lambda c, _c=census: c if c in _c else None, valid_codes=census)
+    if not r:
+        return [], {"unavailable": "BettingPros events produced no priceable rows", **ev_stats}
+    return r, dict(s, source="bettingpros", age_min=meta.get("age_min"), **ev_stats)
+
+
 def banked_game_rows(sports, now: float) -> tuple[list[dict], dict]:
     """Feed rows (ev.kalshi_rfq_pricer.leg_from_row shape) for each sport from the free banked feeds -> (rows, stats).
 
-    Per sport: BestBook ladders if fresh, else (NBA / NHL) the banked ParlayAPI snapshot, else nothing (stats[sport]['unavailable']
-    says why, and the caller may fall back to a live pull). A sport that raises is skipped and reported, never fatal."""
+    Per sport: the NCAA sports are served by their BettingPros banked file only; the pro sports take BestBook ladders if
+    fresh, else (NBA / NHL) the banked ParlayAPI snapshot, else nothing (stats[sport]['unavailable'] says why, and the caller
+    may fall back to a live pull). A sport that raises is skipped and reported, never fatal."""
     from ev import bestbook_events
     now_dt = datetime.fromtimestamp(now, timezone.utc)
     rows: list[dict] = []
@@ -122,6 +198,11 @@ def banked_game_rows(sports, now: float) -> tuple[list[dict], dict]:
             stats[sport] = {"unavailable": f"unknown sport {sport!r}"}
             continue
         try:
+            if sport in BETTINGPROS_SPORTS:
+                r, s = _bettingpros_game_rows(sport, now, now_dt)
+                rows += r
+                stats[sport] = s
+                continue
             games, meta = bestbook_events.read_latest_game_lines(sport, now_dt, BESTBOOK_MAX_AGE_MIN)
             reasons = [meta.get("reason") or "no BestBook game lines"]
             if games:
diff --git a/ev/kalshi_game_legs.py b/ev/kalshi_game_legs.py
index 8b51673..dca544c 100644
--- a/ev/kalshi_game_legs.py
+++ b/ev/kalshi_game_legs.py
@@ -12,7 +12,10 @@ Also spreads (KX<LG>SPREAD-<tail>-<CODE><N>) and totals (KX<LG>TOTAL-<tail>-<N>)
 
 Tickers are BUILT from the book event and round-tripped through ev.kalshi_map.parse_event, so the grammar is the strict
 mapper's, and a team name that does not resolve to a code in the league's complete Kalshi code table drops the game (fail
-closed -- a wrong code is a wrong price). Not covered (stay unpriced): NCAAF/NCAAWB/MLS game winners, spreads, totals.
+closed -- a wrong code is a wrong price). NCAAF / NCAAB (men's) game winners, spreads and totals ARE covered as of
+2026-11-10 (ev.sports.ncaaf / ncaab adapters + ev.sports.ncaa_teams census tables; the live-slate name path resolves
+only verbatim Kalshi school names -- the priced route is the BettingPros banked feed in ev.kalshi_game_banked).
+Not covered (stay unpriced): NCAAWB (women's) / MLS game winners, spreads, totals.
 NFL ties settle $0.50 per team on Kalshi; a two-way de-vig ignores them (a ~0.5pp effect, inside the safety pad).
 """
 
@@ -40,7 +43,14 @@ log = logging.getLogger("ev.kalshi_game_legs")
 # books' de-vigged probabilities. UNVALIDATED: the sd values are rough league-typical figures, not fitted to this repo's data; rows are
 # tagged pooled=True, inherit the thinnest anchor's n_books, and carry extra dispersion that grows with the distance from the nearest
 # quoted line, so the leg gate rejects the far ones. Nothing beyond GAME_INTERP_MAX_SD standard deviations from a quoted line is emitted.
-GAME_SD = {"nfl": {"margin": 13.5, "total": 12.0}, "nba": {"margin": 12.0, "total": 18.0}, "nhl": {"margin": 2.3, "total": 2.5}}
+GAME_SD = {"nfl": {"margin": 13.5, "total": 12.0}, "nba": {"margin": 12.0, "total": 18.0}, "nhl": {"margin": 2.3, "total": 2.5},
+           # NCAA (2026-11-10): UNVALIDATED league-typical starting points in the same sense as the rows above -- NOT fitted.
+           # College margins run wider than the pros' (blowout-heavy schedules): FBS margin sd is commonly put near 15-16
+           # points with totals near 13-14; D1 basketball margins near 11 with totals near 13-14. No settled-outcome fit
+           # exists in this repo for either (the banked NCAA files carry lines, not results), so treat exactly like the
+           # pro entries: pooled rows inherit the thinnest anchor's books and grow dispersion with distance, and the far
+           # rungs fail the leg gate by construction. Fit before trusting; see the coverage measurement of 2026-11-10.
+           "ncaaf": {"margin": 15.5, "total": 13.5}, "ncaab": {"margin": 11.0, "total": 13.5}}
 GAME_INTERP_MAX_SD = 1.0
 DISP_PER_SD = 0.02
 P_LO, P_HI = 0.01, 0.99
@@ -58,6 +68,12 @@ def team_code_fn(sport: str):
         base = lambda name: TEAM_NAMES.get(name)                    # noqa: E731
     elif sport == "nhl":
         from nhl.config import team_abbrev as base
+    elif sport in ("ncaaf", "ncaab"):
+        # Only a VERBATIM Kalshi school name resolves (ev.sports.ncaa_teams census). Book feeds that carry mascots or
+        # their own spellings fail closed here; the BettingPros banked path does not come through this function at all
+        # (it translates BettingPros CODES through the crosswalk in ev.kalshi_game_banked).
+        from ev.sports.ncaa_teams import name_to_kalshi
+        return lambda name: name_to_kalshi(sport, name)
     else:
         from nba.teams import team_code as base
     return lambda name: kalshi_code(sport, base(name))
@@ -321,14 +337,21 @@ def _interp_spread_rows(sport: str, spr: dict, home_n: str, game_key: str | None
     return out
 
 
-def slate_rows(slate: list, sport: str, now: float, team_code=None) -> tuple[list[dict], dict]:
+def slate_rows(slate: list, sport: str, now: float, team_code=None, valid_codes=None) -> tuple[list[dict], dict]:
     """ParlayAPI slate events (h2h / spreads / totals) -> ([feed row per Kalshi market], stats). `now` stamps updated_ts.
 
+    `valid_codes` is the set of team codes an event's resolved teams must belong to; it defaults to the adapter's
+    (parse) codes. NCAA callers pass the FULL census instead: their codes arrive pre-translated through the
+    name-verified crosswalk, never by splitting a separator-free ticker blob, so parse-dropped schools price
+    normally there while parse_event below still round-trips the built tickers against the adapter's parse set
+    (a blob that only splits through a dropped code is still refused, never guessed).
+
     KX<LG>GAME   -<tail>-<CODE>    yes == CODE wins
     KX<LG>SPREAD -<tail>-<CODE><N> yes == CODE wins by over N-0.5   (== the book's CODE -(N-0.5), de-vigged against the other side)
     KX<LG>TOTAL  -<tail>-<N>       yes == Over N-0.5                (never emitted when the adapter disables totals: NHL shootout rule)
     """
     adapter = ADAPTERS[sport]
+    valid = adapter.codes if valid_codes is None else valid_codes
     team_code = team_code or team_code_fn(sport)
     rows: list[dict] = []
     stats = {"events": 0, "games_priced": 0, "dropped_unknown_team": 0, "dropped_thin": 0, "spread_rows": 0, "total_rows": 0,
@@ -337,7 +360,7 @@ def slate_rows(slate: list, sport: str, now: float, team_code=None) -> tuple[lis
         stats["events"] += 1
         home_n, away_n = ev.get("home_team"), ev.get("away_team")
         home, away = team_code(home_n), team_code(away_n)
-        if home not in adapter.codes or away not in adapter.codes or home == away or not ev.get("commence_time"):
+        if home not in valid or away not in valid or home == away or not ev.get("commence_time"):
             stats["dropped_unknown_team"] += 1
             continue
         start = datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00")).astimezone(_ET)
@@ -393,7 +416,7 @@ def slate_rows(slate: list, sport: str, now: float, team_code=None) -> tuple[lis
                     r_dict["p_model_yes"] = p_mod
                 rows.append(r_dict)
         for pt, vals in tot.items():
-            add(f"{adapter.series('total')}-{tail}-{int(pt + 0.5)}", "game_total", "total", pt, vals)
+            add(f"{adapter.series_prefix('total')}-{tail}-{int(pt + 0.5)}", "game_total", "total", pt, vals)
             stats["total_rows"] += 1
         for (fav_name, line), vals in spr.items():
             code = home if fav_name == home_n else away
@@ -409,7 +432,7 @@ def slate_rows(slate: list, sport: str, now: float, team_code=None) -> tuple[lis
             rows.append(r_dict)
             stats["spread_rows"] += 1
         for N, x, p, n, disp in _interp_total_rows(sport, tot, game_key=gk):
-            rows.append({"ticker": f"{adapter.series('total')}-{tail}-{N}", "sport": sport, "game_key": gk,
+            rows.append({"ticker": f"{adapter.series_prefix('total')}-{tail}-{N}", "sport": sport, "game_key": gk,
                          "market_class": "game_total", "player_norm": None, "stat": "total", "strike": x, "p_yes": p,
                          "n_books": n, "disp": disp, "pooled": True, "updated_ts": now})
             stats["total_interp"] += 1
diff --git a/ev/kalshi_rfq_pricer.py b/ev/kalshi_rfq_pricer.py
index 0d54d67..5859175 100644
--- a/ev/kalshi_rfq_pricer.py
+++ b/ev/kalshi_rfq_pricer.py
@@ -39,7 +39,11 @@ from mlb.execution.kalshi.fees import taker_fee
 from mlb_core.risk.calibration import market_blend_prob
 
 _GAME_SERIES = re.compile(r"^KX([A-Z0-9]+?)(?:GAME|SPREAD|TOTAL)-")
-_COVERED_LEAGUES = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl"}
+# NCAAF total series is KXNCAFTOTAL (one A, verified in Kalshi's /series listing 2026-11-10): the lazy group parses
+# it as 'NCAF', so 'NCAF' maps to ncaaf too (harmless: no other league's series parses to NCAF). NCAAB men's group is
+# 'NCAAMB'; the women's 'NCAAWB' is deliberately ABSENT (no source carries women's lines) so those legs classify
+# sport_not_covered and stay unpriced.
+_COVERED_LEAGUES = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl", "NCAAF": "ncaaf", "NCAF": "ncaaf", "NCAAMB": "ncaab"}
 
 # ---- reject codes -------------------------------------------------------------------------------------
 REJ_UNMAPPED_TICKER = "REJ_UNMAPPED_TICKER"
diff --git a/ev/kalshi_rfq_replay.py b/ev/kalshi_rfq_replay.py
index 8584756..4036f0a 100644
--- a/ev/kalshi_rfq_replay.py
+++ b/ev/kalshi_rfq_replay.py
@@ -397,6 +397,32 @@ def store_from_game_lines(sport: str, snaps) -> SnapshotStore:
     return SnapshotStore(out, sport=sport)
 
 
+def store_from_bettingpros_ladders(sport: str, snaps) -> SnapshotStore:
+    """[(ts, banked ladder games)] -> SnapshotStore for an NCAA sport from its BettingPros banker file(s), via the SAME
+    conversion the live fair book uses (ev.kalshi_game_banked.events_from_bettingpros -> slate_rows): BettingPros codes are
+    translated through the name-joined crosswalk, unmapped schools drop out, and the commence map is keyed by the Kalshi
+    game key so a started game is never priced. The banker keeps only a `latest` file (no history), so in practice this
+    builds a single-snapshot store stamped with the file's own fetched_at -- point-in-time honest for combos created
+    after that stamp, silent (NO_SNAPSHOT) for anything earlier."""
+    from datetime import datetime, timezone
+    from ev.kalshi_game_banked import events_from_bettingpros
+    from ev.kalshi_game_legs import slate_rows
+    from ev.kalshi_map import game_key as kx_game_key
+    out = []
+    for ts, games in snaps:
+        now_dt = datetime.fromtimestamp(ts, timezone.utc)
+        events, _ = events_from_bettingpros(sport, games, now_dt)
+        from ev.sports.ncaa_teams import NCAAF_KALSHI_CODES, NCAAB_KALSHI_CODES
+        census = NCAAF_KALSHI_CODES if sport == "ncaaf" else NCAAB_KALSHI_CODES
+        rows, _ = slate_rows(events, sport, ts, team_code=lambda c, _c=census: c, valid_codes=census)
+        commence = {}
+        for ev in events:
+            start = datetime.fromisoformat(str(ev["commence_time"]).replace("Z", "+00:00"))
+            commence[kx_game_key(sport, start.date().isoformat(), ev["away_team"], ev["home_team"])] = start.timestamp()
+        out.append((ts, [lf for lf in (leg_from_row(r, ts) for r in rows) if lf is not None], None, commence))
+    return SnapshotStore(out, sport=sport)
+
+
 def fetch_cycle_frames(days, storage=None, workers: int = 12):
     """Read every banked NFL sweep cycle for the given 'YYYY-MM-DD' folders (missing folders are skipped). Needs GCS_BUCKET /
     MLB_GCS_BUCKET set, otherwise mlb_core.storage looks in a local directory and finds nothing."""
diff --git a/ev/ncaab_banker.py b/ev/ncaab_banker.py
index 5cf4450..35385b1 100644
--- a/ev/ncaab_banker.py
+++ b/ev/ncaab_banker.py
@@ -73,16 +73,18 @@ def _f(v) -> float | None:
 # ---------------------------------------------------------------------------------------------------------------- BettingPros
 
 
-def bp_parse_event(event: dict, offers: list) -> list[dict]:
+def bp_parse_event(event: dict, offers: list, markets: dict | None = None) -> list[dict]:
     """One BettingPros event's ML / spread / total offers -> per-book two-way quotes.
 
     Offer selections are one per side (ML / spread: participant = the team code; total: selection 'over' / 'under'); each carries
     books[{id, lines[{cost, line, active, is_off}]}]. A spread selection's `line` is that TEAM's own handicap, so the home line is
-    read from the home team's selection (or the negated away line when only that side is posted)."""
+    read from the home team's selection (or the negated away line when only that side is posted). `markets` overrides the
+    market-id table (the NCAAF sibling passes its own ids; the parse is sport-agnostic)."""
     away, home = event.get("away"), event.get("home")
     out: dict[tuple, dict] = {}
+    markets = BP_MARKETS if markets is None else markets
     for o in offers or []:
-        market = BP_MARKETS.get(o.get("market_id"))
+        market = markets.get(o.get("market_id"))
         if market is None or o.get("player_id") is not None:
             continue
         for sel in o.get("selections") or []:
diff --git a/ev/ncaaf_banker.py b/ev/ncaaf_banker.py
new file mode 100644
index 0000000..7482e8a
--- /dev/null
+++ b/ev/ncaaf_banker.py
@@ -0,0 +1,374 @@
+"""
+ev.ncaaf_banker -- bank college football (NCAAF) full-game ML / spread / total prices from BettingPros and Kalshi.
+
+The NCAAF sibling of ev.ncaab_banker (same module shape, same parsers imported from it): both feeds are free (BettingPros'
+public /v3/offers, Kalshi's public market data: no key, no ParlayAPI credits). Each writes the same ladder file BestBook's
+crawl writes (ev.bestbook_events.GAME_LINES_KEY shape), one per source:
+
+    Odds/bettingpros_live/ncaaf/game_lines_latest.json
+    Odds/kalshi_live/ncaaf/game_lines_latest.json
+    {sport, source, fetched_at, window, games: [{src_key, away_team, home_team, away_name, home_name, commence_time, quotes}],
+     counts}      quote = {"market": "ml"|"spread"|"total", "line": float | None, "book": str, "a": int | None, "b": int | None}
+
+Same conventions as ev.bestbook_game_lines: spread `line` is the HOME team's handicap, a = AWAY / OVER, b = HOME / UNDER.
+
+Series / market facts were read LIVE on 2026-11-10: BettingPros /v3 markets for NCAAF are 198 moneyline / 200 spread /
+199 total points (the catalog also carries 1H / quarter markets; only the full-game three are banked, matching the Kalshi
+full-game series the RFQ fair book prices). Kalshi's full-game series are KXNCAAFGAME / KXNCAAFSPREAD / KXNCAFTOTAL --
+note the total series drops an A. Team identity is each source's OWN code (BettingPros 'MOH', Kalshi 'MOH' for Miami (OH)
+by luck, not by rule): the files are banked raw with `away_name` / `home_name` kept; the cross-source map lives in
+ev.sports.ncaa_teams and is applied by the CONSUMER (ev.kalshi_game_banked), never here. Nothing here is a model input
+and nothing is validated.
+
+Kalshi prices are the price to BUY each side (ask), the placeholder sides (<= 3c / >= 97c) are dropped, and a rung with
+neither side is dropped. BettingPros keeps every sportsbook / exchange line, and drops the 'consensus' pseudo-book and
+DFS / pick'em apps. The parse helpers are shared with ev.ncaab_banker in spirit: bp_parse_event is the same code,
+parameterised on this module's market ids (ev.ncaab_banker.bp_parse_event takes a markets override for exactly this).
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import logging
+import re
+import sys
+import time
+from datetime import datetime, timedelta, timezone
+from zoneinfo import ZoneInfo
+
+import requests
+
+from mlb_core.alerts.discord_routes import canonical_book
+from mlb_core.odds import bettingpros as bp
+from mlb_core.odds import bettingpros_props as bpp
+
+log = logging.getLogger("ev.ncaaf_banker")
+
+SPORT = "ncaaf"
+BP_SPORT = "NCAAF"
+BP_MARKETS = {198: "ml", 199: "total", 200: "spread"}          # /v3/markets?sport=NCAAF, probed 2026-11-10
+OUT_KEY = "Odds/{source}_live/ncaaf/game_lines_latest.json"
+DEFAULT_DAYS = 4                                                # ET calendar days including today (a Tue crawl reaches Saturday)
+KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
+KALSHI_SERIES = {"KXNCAAFGAME": "ml", "KXNCAAFSPREAD": "spread", "KXNCAFTOTAL": "total"}
+KALSHI_MIN_PROB, KALSHI_MAX_PROB = 0.03, 0.97
+_ET = ZoneInfo("America/New_York")
+
+
+def prob_to_american(p: float | None) -> int | None:
+    if p is None or not 0.0 < p < 1.0:
+        return None
+    return int(round(-100.0 * p / (1.0 - p))) if p >= 0.5 else int(round(100.0 * (1.0 - p) / p))
+
+
+def _int(v) -> int | None:
+    try:
+        n = int(float(v))
+    except (TypeError, ValueError):
+        return None
+    return n if abs(n) >= 100 else None
+
+
+def _f(v) -> float | None:
+    try:
+        return float(v)
+    except (TypeError, ValueError):
+        return None
+
+
+# ---------------------------------------------------------------------------------------------------------------- BettingPros
+
+
+def bp_parse_event(event: dict, offers: list, markets: dict | None = None) -> list[dict]:
+    """One BettingPros event's ML / spread / total offers -> per-book two-way quotes.
+
+    Offer selections are one per side (ML / spread: participant = the team code; total: selection 'over' / 'under'); each carries
+    books[{id, lines[{cost, line, active, is_off}]}]. A spread selection's `line` is that TEAM's own handicap, so the home line is
+    read from the home team's selection (or the negated away line when only that side is posted)."""
+    away, home = event.get("away"), event.get("home")
+    out: dict[tuple, dict] = {}
+    markets = BP_MARKETS if markets is None else markets
+    for o in offers or []:
+        market = markets.get(o.get("market_id"))
+        if market is None or o.get("player_id") is not None:
+            continue
+        for sel in o.get("selections") or []:
+            if market == "total":
+                side = {"over": "a", "under": "b"}.get(str(sel.get("selection") or "").lower())
+            else:
+                part = sel.get("participant")
+                side = "a" if part == away else "b" if part == home else None
+            if side is None:
+                continue
+            for b in sel.get("books") or []:
+                bid = b.get("id")
+                if bid is None or bpp.book_kind(bid) in ("consensus", "dfs", "sharp"):
+                    continue
+                book = canonical_book(bpp.BOOK_NAMES.get(bid, f"book_{bid}"))
+                for ln in b.get("lines") or []:
+                    if ln.get("is_off") or ln.get("active") is False:
+                        continue
+                    price, line = _int(ln.get("cost")), _f(ln.get("line"))
+                    if price is None:
+                        continue
+                    if market == "ml":
+                        line = None
+                    elif line is None:
+                        continue
+                    elif market == "spread" and side == "a":
+                        line = -line                                  # away handicap -> the board's HOME handicap
+                    key = (market, line, book)
+                    q = out.setdefault(key, {"market": market, "line": line, "book": book, "a": None, "b": None})
+                    if q[side] is None:
+                        q[side] = price
+    return list(out.values())
+
+
+def bp_names(offers: list) -> dict:
+    """{team code: school name} from the offers' participants ('TENN' -> 'Tennessee'); a code without a city is left out."""
+    out: dict = {}
+    for o in offers or []:
+        for p in o.get("participants") or []:
+            city = ((p.get("team") or {}).get("city") or "").strip()
+            if p.get("id") and city:
+                out[str(p["id"])] = city
+    return out
+
+
+def bp_fetch(now: datetime, days: int = DEFAULT_DAYS, delay: float = 0.8) -> dict:
+    """Crawl today .. today + days - 1 (ET) of BettingPros NCAAF game lines. Network only through bettingpros(_props)."""
+    sess = bpp.make_session(BP_SPORT)
+    d0 = now.astimezone(_ET).date()
+    games: list[dict] = []
+    counts = {"events_seen": 0, "events_started": 0, "events_priced": 0, "quotes": 0, "requests_failed": 0}
+    for i in range(days):
+        ds = (d0 + timedelta(days=i)).isoformat()
+        events = bpp.fetch_events_detail(sess, BP_SPORT, ds)
+        counts["events_seen"] += len(events)
+        live = {}
+        for eid, e in events.items():
+            try:
+                start = datetime.fromisoformat(str(e["scheduled"]).replace("Z", "+00:00").replace(" ", "T"))
+                if start.tzinfo is None:
+                    start = start.replace(tzinfo=timezone.utc)
+            except ValueError:
+                start = None
+            if start is not None and start <= now:
+                counts["events_started"] += 1
+                continue
+            live[eid] = (e, start)
+        offers: list = []
+        for mid in BP_MARKETS:
+            try:
+                offers.extend(bpp.fetch_offers_paged(sess, BP_SPORT, mid, list(live), delay=delay))
+            except Exception as exc:  # noqa: BLE001 - one market failing must not sink the day
+                counts["requests_failed"] += 1
+                log.warning("bettingpros ncaaf market %s failed: %s", mid, exc)
+            time.sleep(1.0)
+        by_event: dict = {}
+        for o in offers:
+            by_event.setdefault(o.get("event_id"), []).append(o)
+        nm = {eid: bp_names(offs) for eid, offs in by_event.items()}
+        for eid, (e, start) in live.items():
+            quotes = bp_parse_event(e, by_event.get(eid, []), BP_MARKETS)
+            if not quotes:
+                continue
+            games.append({"src_key": f"bp{eid}", "away_team": e["away"], "home_team": e["home"],
+                          "away_name": nm.get(eid, {}).get(e["away"]), "home_name": nm.get(eid, {}).get(e["home"]),
+                          "commence_time": start.astimezone(timezone.utc).isoformat() if start else None, "quotes": quotes})
+            counts["events_priced"] += 1
+            counts["quotes"] += len(quotes)
+    return {"source": "bettingpros", "games": games, "counts": counts, "window": {"days": days}}
+
+
+# ---------------------------------------------------------------------------------------------------------------- Kalshi
+
+
+def _kalshi_side_price(m: dict, side: str) -> int | None:
+    """American price to BUY `side` ('yes' / 'no'): the ask. Placeholder sides (<= 3c / >= 97c) are dropped."""
+    p = _f(m.get(f"{side}_ask_dollars"))
+    if p is None or not KALSHI_MIN_PROB <= p <= KALSHI_MAX_PROB:
+        return None
+    return prob_to_american(p)
+
+
+_EVENT_RE = re.compile(r"^(?P<series>KX[A-Z]+)-(?P<date>\d{2}[A-Z]{3}\d{2})(?P<teams>[A-Z0-9]+)$")
+
+
+def kalshi_parse_event(series: str, event_ticker: str, markets: list) -> tuple[dict | None, list[dict]]:
+    """One Kalshi event's markets -> ({away_team, home_team, commence_time}, quotes).
+
+    Event tickers glue the two codes with no separator ('...26NOV07HAMPGW'); the game series' two market suffixes ('-HAMP', '-GW')
+    give the split, in away-then-home order. Spread tickers end '-{TEAM}{n}' ('wins by over {n - .5}'); totals' yes = Over."""
+    kind = KALSHI_SERIES.get(series)
+    mt = _EVENT_RE.match(event_ticker)
+    if kind is None or mt is None:
+        return None, []
+    teams_glued = mt["teams"]
+    codes = [str(m.get("ticker", "")).rsplit("-", 1)[-1] for m in markets] if kind == "ml" else []
+    away = home = None
+    if kind == "ml" and len(set(codes)) == 2:
+        c1, c2 = (c for c in dict.fromkeys(codes))
+        if c1 + c2 == teams_glued:
+            away, home = c1, c2
+        elif c2 + c1 == teams_glued:
+            away, home = c2, c1
+    out: dict[tuple, dict] = {}
+    for m in markets:
+        suffix = str(m.get("ticker", "")).rsplit("-", 1)[-1]
+        yes, no = _kalshi_side_price(m, "yes"), _kalshi_side_price(m, "no")
+        if yes is None and no is None:
+            continue
+        if kind == "ml":
+            out[("ml", None, suffix)] = {"market": "ml", "line": None, "book": "kalshi", "_team": suffix, "yes": yes, "no": no}
+        elif kind == "total":
+            x = _f(m.get("floor_strike"))
+            if x is not None:
+                out[("total", x, "")] = {"market": "total", "line": x, "book": "kalshi", "a": yes, "b": no}
+        else:
+            x = _f(m.get("floor_strike"))
+            team = re.match(r"[A-Z]+", suffix)
+            if x is not None and team:
+                out[("spread", x, team.group(0))] = {"market": "spread", "line": x, "book": "kalshi", "_team": team.group(0),
+                                                     "yes": yes, "no": no}
+    return {"glued": teams_glued, "away_team": away, "home_team": home}, list(out.values())
+
+
+def _kalshi_get(s: requests.Session, params: dict, attempts: int = 5) -> dict:
+    """GET /markets with exponential back-off on 429 / 5xx (Kalshi rate-limits the unauthenticated market-data endpoint)."""
+    for i in range(attempts):
+        r = s.get(f"{KALSHI_BASE}/markets", params=params, timeout=30)
+        if r.status_code == 429 or r.status_code >= 500:
+            time.sleep(min(30.0, 2.0 * 2 ** i))
+            continue
+        r.raise_for_status()
+        return r.json()
+    r.raise_for_status()
+    raise RuntimeError("kalshi markets: retries exhausted")
+
+
+def mt_date(event_ticker: str) -> str | None:
+    """'KXNCAAFGAME-26NOV14OHIOMOH' -> '2026-11-14' (Kalshi lists a game date, not a start time)."""
+    m = _EVENT_RE.match(event_ticker or "")
+    try:
+        return datetime.strptime(m["date"], "%y%b%d").date().isoformat() if m else None
+    except ValueError:
+        return None
+
+
+def kalshi_fetch(now: datetime, days: int = DEFAULT_DAYS, session: requests.Session | None = None) -> dict:
+    """All open NCAAMB game / spread / total markets, grouped by event, for games starting within the window."""
+    s = session or requests.Session()
+    events: dict[str, dict] = {}
+    for series in KALSHI_SERIES:
+        cursor = ""
+        while True:
+            d = _kalshi_get(s, {"series_ticker": series, "status": "open", "limit": 1000, "cursor": cursor})
+            for m in d.get("markets") or []:
+                events.setdefault(m.get("event_ticker"), {"series": series, "markets": []})["markets"].append(m)
+            cursor = d.get("cursor") or ""
+            time.sleep(1.0)                                  # polite pacing: Kalshi 429s a tight loop over three series
+            if not cursor:
+                break
+    # Kalshi's game series carries the matchup; spread / total events share its event suffix, so teams come from the ML event.
+    ml_split: dict[str, tuple] = {}
+    parsed: dict[str, tuple] = {}
+    for et, ev in events.items():
+        meta, quotes = kalshi_parse_event(ev["series"], et, ev["markets"])
+        parsed[et] = (ev, meta, quotes)
+        if ev["series"] == "KXNCAAFGAME" and meta and meta["away_team"]:
+            ml_split[et.split("-", 1)[1]] = (meta["away_team"], meta["home_team"])
+    games: dict[str, dict] = {}
+    for et, (ev, meta, quotes) in parsed.items():
+        if not meta or not quotes:
+            continue
+        suffix = et.split("-", 1)[1]
+        split = ml_split.get(suffix)
+        if split is None:
+            continue
+        away, home = split
+        g = games.setdefault(suffix, {"src_key": f"kx{suffix}", "away_team": away, "home_team": home, "away_name": None,
+                                      "home_name": None, "commence_time": None, "date": mt_date(et), "quotes": []})
+        for q in quotes:
+            team = q.pop("_team", None)
+            if q["market"] == "ml":
+                # one row per team: fold the two 'X wins' markets into one two-way quote (a = away wins, b = home wins)
+                side = "a" if team == away else "b" if team == home else None
+                if side is None:
+                    continue
+                prev = next((x for x in g["quotes"] if x["market"] == "ml"), None)
+                if prev is None:
+                    prev = {"market": "ml", "line": None, "book": "kalshi", "a": None, "b": None}
+                    g["quotes"].append(prev)
+                prev[side] = q.pop("yes")
+            elif q["market"] == "spread":
+                x = q["line"]
+                if team == home:
+                    q.update(line=-x, a=q.pop("no"), b=q.pop("yes"))
+                elif team == away:
+                    q.update(line=x, a=q.pop("yes"), b=q.pop("no"))
+                else:
+                    continue
+                g["quotes"].append(q)
+            else:
+                g["quotes"].append(q)
+    last = (now.astimezone(_ET).date() + timedelta(days=days - 1)).isoformat()      # Kalshi lists a week ahead: keep the window
+    out = [g for g in games.values() if g["quotes"] and (g["date"] or "") <= last]
+    return {"source": "kalshi", "games": out, "window": {"days": days},
+            "counts": {"events_seen": len(events), "events_priced": len(out), "quotes": sum(len(g["quotes"]) for g in out)}}
+
+
+# ---------------------------------------------------------------------------------------------------------------- storage / CLI
+
+FETCHERS = {"bettingpros": bp_fetch, "kalshi": kalshi_fetch}
+
+
+def write_latest(result: dict, key: str | None = None) -> str:
+    from mlb_core import storage
+
+    key = key or OUT_KEY.format(source=result["source"])
+    storage.write_bytes(json.dumps({
+        "sport": SPORT, "source": result["source"], "fetched_at": datetime.now(timezone.utc).isoformat(),
+        "window": result.get("window"), "games": result["games"], "counts": result["counts"],
+    }, default=str).encode(), key)
+    return key
+
+
+def run(source: str, days: int = DEFAULT_DAYS, out: str | None = None) -> dict:
+    now = datetime.now(timezone.utc)
+    t0 = time.monotonic()
+    result = FETCHERS[source](now, days)
+    result["seconds"] = round(time.monotonic() - t0, 1)
+    n = len(result["games"])
+    log.info("NCAAF_BANK %s", json.dumps({"source": source, "games": n, **result["counts"], "seconds": result["seconds"]}))
+    if n == 0:                                        # an empty crawl keeps the previous good file
+        log.warning("not publishing %s: no priced games", source)
+        result["publish"] = False
+        return result
+    if out:
+        with open(out, "w") as fh:
+            json.dump(result, fh, default=str)
+    else:
+        log.info("wrote %s", write_latest(result))
+    result["publish"] = True
+    return result
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description="Bank NCAAF game-line prices from BettingPros or Kalshi.")
+    ap.add_argument("--source", choices=sorted(FETCHERS), required=True)
+    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
+    ap.add_argument("--out", default=None, help="write the result to this local file instead of the bucket")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
+    try:
+        result = run(a.source, a.days, a.out)
+    except Exception:  # noqa: BLE001
+        log.exception("ncaaf bank failed for %s", a.source)
+        return 1
+    return 0 if result["publish"] else 1
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/ev/sports/__init__.py b/ev/sports/__init__.py
index a47fca1..56fff2a 100644
--- a/ev/sports/__init__.py
+++ b/ev/sports/__init__.py
@@ -1,10 +1,12 @@
 from ev.sports.base import SportAdapter
 from ev.sports.nba import NBA
+from ev.sports.ncaab import NCAAB
+from ev.sports.ncaaf import NCAAF
 from ev.sports.nfl import NFL
 from ev.sports.nhl import NHL
 from ev.sports.soccer import SOCCER
 
-ADAPTERS = {"nfl": NFL, "nba": NBA, "nhl": NHL, "soccer": SOCCER}
+ADAPTERS = {"nfl": NFL, "nba": NBA, "nhl": NHL, "soccer": SOCCER, "ncaaf": NCAAF, "ncaab": NCAAB}
 
 
 def get_adapter(sport: str) -> SportAdapter:
diff --git a/ev/sports/base.py b/ev/sports/base.py
index fb1db17..e603def 100644
--- a/ev/sports/base.py
+++ b/ev/sports/base.py
@@ -21,6 +21,17 @@ class SportAdapter:
     tie_policy: str = "none"        # 'half' => a tie resolves to $0.50 per team (NFL); 'none' => no ties
     # kinds the mapper must refuse, kind -> reason (a rules difference vs the sportsbook proposition)
     disabled: dict = field(default_factory=dict)
+    # kind -> the league's real series ticker, ONLY where it breaks the kalshi_prefix + kind rule (NCAAF total:
+    # KXNCAFTOTAL). Read through series_prefix(); series() stays the concatenation for every other use.
+    series_tickers: dict = field(default_factory=dict)
 
     def series(self, kind: str) -> str:
         return self.kalshi_prefix + {"ml": "GAME", "spread": "SPREAD", "total": "TOTAL"}[kind]
+
+    def series_prefix(self, kind: str) -> str:
+        """The bare series TICKER for a kind, where it differs from kalshi_prefix + kind. Kalshi's NCAAF total series
+        is KXNCAFTOTAL (one A), not the KXNCAFTOTAL the concatenation would build; adapters whose series tickers do
+        not follow the prefix rule carry the real ones in `series_tickers` and everything that PRINTS or MATCHES a
+        series ticker must go through here. Default: the concatenation (every pro league)."""
+        tickers = getattr(self, "series_tickers", None) or {}
+        return tickers.get(kind, self.series(kind))
diff --git a/ev/sports/ncaa_teams.py b/ev/sports/ncaa_teams.py
new file mode 100644
index 0000000..44cef01
--- /dev/null
+++ b/ev/sports/ncaa_teams.py
@@ -0,0 +1,390 @@
+r"""NCAA team identity for the Kalshi RFQ fair book: Kalshi code tables and the BettingPros crosswalk.
+
+BUILT FROM LIVE DATA on 2026-11-10 (scripts/probe in the PR packet): the Kalshi code universe and each code's school name are
+Kalshi's own `yes_sub_title` text on open KXNCAAF*/KXNCAAMB* GAME markets; the BettingPros side is the code + participant city
+BettingPros' /v3 offers carry. A BP code maps to a Kalshi code ONLY where the two sources' school names agree after
+normalisation (plus documented aliases), or where both sources list the same game on the same date with the other team
+already mapped. Pairs that satisfy neither rule are NOT in these tables: a game touching one fails closed (never priced)
+rather than being guessed. Subtitle census counts: NCAAF 266 codes, NCAAB 301 codes (299 in the first census plus AKR and
+UNCG, found on open markets by the completion census the same day; both carry verbatim Kalshi names below and AKR is
+already a crosswalk target, UNCG is not yet a BP-mapped code). BettingPros codes left unmapped
+(FBS/D1 opponents with no Kalshi market that week, D2/D3 schools): NCAAF 1 of 259 named, NCAAB 46 of 345 named.
+Refresh: re-run the census + join on a slate week; a code Kalshi adds later fails closed until the table is rebuilt.
+
+SPLIT SAFETY (added 2026-11-10 after the live-event audit): Kalshi concatenates the two team codes into one
+event-ticker blob with NO separator, and the strict mapper resolves a blob only when exactly one split into two
+census codes exists. The full census is NOT pairwise split-unique: measured on these tables there are exactly 5
+ambiguous blobs per sport, each with exactly two splits (NCAAF, 4 distinct blobs: HCUND, MEMORE, MEMOSU, WMUND,
+from the prefix collisions HC/HCU, ME/MEM, WM/WMU around ND/UND, ORE, OSU; NCAAB, 10 distinct blobs: HCUCSB,
+HCUSF, MASSLBSU, MASSLMD, NEVILL, SFAMER, SIUEVAN, UNCAMER, WMUCSB, WMUSF). Every code involved is live-used,
+so no code can be dropped from the census without losing a real school (Notre Dame and North Carolina among
+them). The adapters therefore parse with `parse_codes`: the census MINUS the PARSE_DROPPED_CODES below, the
+minimum drop set that makes every remaining ordered pair split uniquely (proof: the parametrized uniqueness
+test runs over parse_codes). Each dropped code keeps its census entry, its verbatim name (so the fair book's
+name route still resolves the school), and its crosswalk entries; only ticker-blob parsing excludes it, so a
+blob whose only split needs a dropped code fails closed as ambiguous instead of being guessed. Measured cost on
+the 2026-11-10 live slate: NCAAF drops {ME, ND} and 4 of 258 open GAME events fail closed (BCND, MEALBY, SMUND,
+UNHME); NCAAB drops {AMER, CSB, EVAN, ILL, MASS, SF} and 7 of 185 fail closed. Every other live event blob
+across GAME/SPREAD/TOTAL resolved to exactly one split under the full census (NCAAF 258/258 after completion,
+NCAAB 185/185), which is the empirical basis for trusting unique splits at all.
+"""
+
+from __future__ import annotations
+
+
+
+# ---- NCAAF: Kalshi codes observed on open KXNCAAFGAME markets (2026-11-10) ----
+NCAAF_KALSHI_CODES = frozenset("""
+AAMU AC AFA AKR ALA ALBY ALCN ALST APP ARIZ
+ARK ARMY ARPB ARST ASU AUB BALL BAY BC BGSU
+BRWN BRY BSU BUCK BUFF BUT BYU CAL CAMP CARK
+CCAR CCSU CHAR CHAT CHS CHSO CIN CIT CLEM CLMB
+CMU COLG COLO CONN COOK COR CP CSU DART DAV
+DAY DEL DRKE DSU DUKE DUQ ECU EIU EKY ELON
+EMU ETAM ETSU EWU FAMU FAU FIU FLA FOR FRES
+FSU FUR GASO GAST GRAM GT GTWN HAMP HARV HAW
+HC HCU HOU HOW IDHO IDST ILL ILST IND INST
+IOWA ISU IW JKST JMU JVST KENN KENT KSU KU
+LAF LAM LEH LIB LINW LIU LOU LSU LT MASS
+MCNS MD ME MEM MER MHU MIA MICH MINN MISS
+MIZZ MOH MONM MONT MORE MORG MOSU MRMK MRSH MRST
+MSST MSU MTST MTU MURR MVSU NAU NAVY NCAT NCCU
+NCST ND NDSU NEB NEV NHC NICH NIU NMSU NORF
+NW NWST ODU OHIO OKLA OKST ORE ORST OSU PEAY
+PENN PITT PRE PRIN PRST PSU PUR PV RICE RICH
+RMU RUTG SAC SAM SCAR SCST SDAK SDST SDSU SELA
+SEMO SFA SHSU SHU SIU SJSU SMU SOU STAN STET
+STNH STON SUU SYR TARL TCU TEM TENN TEX TLSA
+TNST TNTC TOL TOWS TROY TTU TULN TXAM TXSO TXST
+UAB UCD UCF UCLA UGA UK ULL ULM UNA UNC
+UNCO UND UNH UNI UNLV UNM UNT URI USA USC
+USD USF USM UST USU UTAH UTEP UTM UTRGV UTSA
+UTU UVA UWFL UWGA VALP VAN VILL VMI VT WAG
+WAKE WASH WCU WEB WEBB WIS WIU WKU WM WMU
+WOF WSU WVU WYO YALE YSU
+""".split())
+
+# Kalshi code -> school name, verbatim from Kalshi yes_sub_title (identity evidence; also the name lookup for
+# feeds that name teams, e.g. a ParlayAPI slate: a name that is not here verbatim does not resolve).
+NCAAF_KALSHI_NAMES = {
+    "AAMU": "Alabama A&M",  "AC": "Abilene Christian",  "AFA": "Air Force",  "AKR": "Akron",
+    "ALA": "Alabama",  "ALBY": "University at Albany",  "ALCN": "Alcorn St.",  "ALST": "Alabama St.",
+    "APP": "Appalachian St.",  "ARIZ": "Arizona",  "ARK": "Arkansas",  "ARMY": "Army",
+    "ARPB": "Arkansas-Pine Bluff",  "ARST": "Arkansas St.",  "ASU": "Arizona St.",  "AUB": "Auburn",
+    "BALL": "Ball St.",  "BAY": "Baylor",  "BC": "Boston College",  "BGSU": "Bowling Green",
+    "BRWN": "Brown",  "BRY": "Bryant",  "BSU": "Boise St.",  "BUCK": "Bucknell",
+    "BUFF": "Buffalo",  "BUT": "Butler",  "BYU": "BYU",  "CAL": "California",
+    "CAMP": "Campbell",  "CARK": "Central Arkansas",  "CCAR": "Coastal Carolina",  "CCSU": "Central Connecticut St.",
+    "CHAR": "Charlotte",  "CHAT": "Chattanooga",  "CHS": "Chicago St.",  "CHSO": "Charleston Southern",
+    "CIN": "Cincinnati",  "CIT": "The Citadel",  "CLEM": "Clemson",  "CLMB": "Columbia",
+    "CMU": "Central Michigan",  "COLG": "Colgate",  "COLO": "Colorado",  "CONN": "UConn",
+    "COOK": "Bethune-Cookman",  "COR": "Cornell",  "CP": "Cal Poly",  "CSU": "Colorado St.",
+    "DART": "Dartmouth",  "DAV": "Davidson",  "DAY": "Dayton",  "DEL": "Delaware",
+    "DRKE": "Drake",  "DSU": "Delaware St.",  "DUKE": "Duke",  "DUQ": "Duquesne",
+    "ECU": "East Carolina",  "EIU": "Eastern Illinois",  "EKY": "Eastern Kentucky",  "ELON": "Elon",
+    "EMU": "Eastern Michigan",  "ETAM": "East Texas A&M",  "ETSU": "East Tennessee St.",  "EWU": "Eastern Washington",
+    "FAMU": "Florida A&M",  "FAU": "Florida Atlantic",  "FIU": "Florida International",  "FLA": "Florida",
+    "FOR": "Fordham",  "FRES": "Fresno St.",  "FSU": "Florida St.",  "FUR": "Furman",
+    "GASO": "Georgia Southern",  "GAST": "Georgia St.",  "GRAM": "Grambling St.",  "GT": "Georgia Tech",
+    "GTWN": "Georgetown",  "HAMP": "Hampton",  "HARV": "Harvard",  "HAW": "Hawai'i",
+    "HC": "Holy Cross",  "HCU": "Houston Christian",  "HOU": "Houston",  "HOW": "Howard",
+    "IDHO": "Idaho",  "IDST": "Idaho St.",  "ILL": "Illinois",  "ILST": "Illinois St.",
+    "IND": "Indiana",  "INST": "Indiana St.",  "IOWA": "Iowa",  "ISU": "Iowa St.",
+    "IW": "Incarnate Word",  "JKST": "Jackson St.",  "JMU": "James Madison",  "JVST": "Jacksonville St.",
+    "KENN": "Kennesaw St.",  "KENT": "Kent St.",  "KSU": "Kansas St.",  "KU": "Kansas",
+    "LAF": "Lafayette",  "LAM": "Lamar",  "LEH": "Lehigh",  "LIB": "Liberty",
+    "LINW": "Lindenwood",  "LIU": "LIU",  "LOU": "Louisville",  "LSU": "LSU",
+    "LT": "Louisiana Tech",  "MASS": "UMass",  "MCNS": "McNeese",  "MD": "Maryland",
+    "ME": "Maine",  "MEM": "Memphis",  "MER": "Mercer",  "MHU": "Mercyhurst",
+    "MIA": "Miami (FL)",  "MICH": "Michigan",  "MINN": "Minnesota",  "MISS": "Ole Miss",
+    "MIZZ": "Missouri",  "MOH": "Miami (OH)",  "MONM": "Monmouth",  "MONT": "Montana",
+    "MORE": "Morehead St.",  "MORG": "Morgan St.",  "MOSU": "Missouri St.",  "MRMK": "Merrimack",
+    "MRSH": "Marshall",  "MRST": "Marist",  "MSST": "Mississippi St.",  "MSU": "Michigan St.",
+    "MTST": "Montana St.",  "MTU": "Middle Tennessee",  "MURR": "Murray St.",  "MVSU": "Mississippi Valley St.",
+    "NAU": "Northern Arizona",  "NAVY": "Navy",  "NCAT": "North Carolina A&T",  "NCCU": "North Carolina Central",
+    "NCST": "NC St.",  "ND": "Notre Dame",  "NDSU": "North Dakota St.",  "NEB": "Nebraska",
+    "NEV": "Nevada",  "NHC": "New Haven",  "NICH": "Nicholls St.",  "NIU": "Northern Illinois",
+    "NMSU": "New Mexico St.",  "NORF": "Norfolk St.",  "NW": "Northwestern",  "NWST": "Northwestern St.",
+    "ODU": "Old Dominion",  "OHIO": "Ohio",  "OKLA": "Oklahoma",  "OKST": "Oklahoma St.",
+    "ORE": "Oregon",  "ORST": "Oregon St.",  "OSU": "Ohio St.",  "PEAY": "Austin Peay",
+    "PENN": "Penn",  "PITT": "Pittsburgh",  "PRE": "Presbyterian",  "PRIN": "Princeton",
+    "PRST": "Portland St.",  "PSU": "Penn St.",  "PUR": "Purdue",  "PV": "Prairie View A&M",
+    "RICE": "Rice",  "RICH": "Richmond",  "RMU": "Robert Morris",  "RUTG": "Rutgers",
+    "SAC": "Sacramento St.",  "SAM": "Samford",  "SCAR": "South Carolina",  "SCST": "South Carolina St.",
+    "SDAK": "South Dakota",  "SDST": "South Dakota St.",  "SDSU": "San Diego St.",  "SELA": "Southeastern Louisiana",
+    "SEMO": "Southeast Missouri St.",  "SFA": "Stephen F. Austin",  "SHSU": "Sam Houston",  "SHU": "Sacred Heart",
+    "SIU": "Southern Illinois",  "SJSU": "San Jose St.",  "SMU": "SMU",  "SOU": "Southern University",
+    "STAN": "Stanford",  "STET": "Stetson",  "STNH": "Stonehill",  "STON": "Stony Brook",
+    "SUU": "Southern Utah",  "SYR": "Syracuse",  "TARL": "Tarleton St.",  "TCU": "TCU",
+    "TEM": "Temple",  "TENN": "Tennessee",  "TEX": "Texas",  "TLSA": "Tulsa",
+    "TNST": "Tennessee St.",  "TNTC": "Tennessee Tech",  "TOL": "Toledo",  "TOWS": "Towson",
+    "TROY": "Troy",  "TTU": "Texas Tech",  "TULN": "Tulane",  "TXAM": "Texas A&M",
+    "TXSO": "Texas Southern",  "TXST": "Texas St.",  "UAB": "UAB",  "UCD": "UC Davis",
+    "UCF": "UCF",  "UCLA": "UCLA",  "UGA": "Georgia",  "UK": "Kentucky",
+    "ULL": "Louisiana",  "ULM": "Louisiana-Monroe",  "UNA": "North Alabama",  "UNC": "North Carolina",
+    "UNCO": "Northern Colorado",  "UND": "North Dakota",  "UNH": "New Hampshire",  "UNI": "Northern Iowa",
+    "UNLV": "UNLV",  "UNM": "New Mexico",  "UNT": "North Texas",  "URI": "Rhode Island",
+    "USA": "South Alabama",  "USC": "USC",  "USD": "San Diego",  "USF": "South Florida",
+    "USM": "Southern Miss",  "UST": "St. Thomas",  "USU": "Utah St.",  "UTAH": "Utah",
+    "UTEP": "UTEP",  "UTM": "Tennessee-Martin",  "UTRGV": "UT Rio Grande Valley",  "UTSA": "UTSA",
+    "UTU": "Utah Tech",  "UVA": "Virginia",  "UWFL": "West Florida",  "UWGA": "West Georgia",
+    "VALP": "Valparaiso",  "VAN": "Vanderbilt",  "VILL": "Villanova",  "VMI": "VMI",
+    "VT": "Virginia Tech",  "WAG": "Wagner",  "WAKE": "Wake Forest",  "WASH": "Washington",
+    "WCU": "Western Carolina",  "WEB": "Weber St.",  "WEBB": "Gardner-Webb",  "WIS": "Wisconsin",
+    "WIU": "Western Illinois",  "WKU": "Western Kentucky",  "WM": "William & Mary",  "WMU": "Western Michigan",
+    "WOF": "Wofford",  "WSU": "Washington St.",  "WVU": "West Virginia",  "WYO": "Wyoming",
+    "YALE": "Yale",  "YSU": "Youngstown St.",
+}
+
+# BettingPros team code -> Kalshi code (name-joined; see module docstring for the join rule).
+NCAAF_BP_TO_KALSHI = {
+    "AAM": "AAMU",  "ACU": "AC",  "AF": "AFA",  "AKR": "AKR",  "ALAST": "ALST",  "ALB": "ALBY",
+    "ALCST": "ALCN",  "APB": "ARPB",  "APP": "APP",  "APY": "PEAY",  "ARI": "ARIZ",  "ARK": "ARK",
+    "ARKS": "ARST",  "ASU": "ASU",  "AUB": "AUB",  "BALL": "BALL",  "BAMA": "ALA",  "BAY": "BAY",
+    "BC": "BC",  "BCU": "COOK",  "BGN": "BGSU",  "BOISE": "BSU",  "BRN": "BRWN",  "BRY": "BRY",
+    "BUC": "BUCK",  "BUF": "BUFF",  "BUT": "BUT",  "BYU": "BYU",  "CAL": "CAL",  "CAM": "CAMP",
+    "CC": "CCAR",  "CCH": "CHSO",  "CCSU": "CCSU",  "CGT": "COLG",  "CHA": "CHAR",  "CHS": "CHS",
+    "CHT": "CHAT",  "CIN": "CIN",  "CIT": "CIT",  "CLE": "CLEM",  "CMB": "CLMB",  "CMC": "CMU",
+    "COL": "COLO",  "COR": "COR",  "CSU": "CSU",  "CSUS": "SAC",  "DAV": "DAV",  "DAY": "DAY",
+    "DEL": "DEL",  "DLS": "DSU",  "DRA": "DRKE",  "DRT": "DART",  "DUK": "DUKE",  "DUQ": "DUQ",
+    "ECU": "ECU",  "EIL": "EIU",  "EKY": "EKY",  "ELO": "ELON",  "ETSU": "ETSU",  "EW": "EWU",
+    "FAMU": "FAMU",  "FAU": "FAU",  "FIU": "FIU",  "FLA": "FLA",  "FOR": "FOR",  "FRE": "FRES",
+    "FSU": "FSU",  "FUR": "FUR",  "GRA": "GRAM",  "GSO": "GASO",  "GST": "GAST",  "GT": "GT",
+    "GTOWN": "GTWN",  "GWB": "WEBB",  "HAMP": "HAMP",  "HAR": "HARV",  "HAW": "HAW",  "HB": "HCU",
+    "HC": "HC",  "HOU": "HOU",  "HOW": "HOW",  "IDA": "IDHO",  "IDS": "IDST",  "ILL": "ILL",
+    "ILS": "ILST",  "INDS": "INST",  "IOW": "IOWA",  "ISU": "ISU",  "IU": "IND",  "IW": "IW",
+    "JM": "JMU",  "JST": "JKST",  "JVS": "JVST",  "KAN": "KU",  "KEN": "UK",  "KENN": "KENN",
+    "KNT": "KENT",  "KST": "KSU",  "LAF": "LAF",  "LAM": "LAM",  "LEI": "LEH",  "LIB": "LIB",
+    "LINU": "LINW",  "LIUCWP": "LIU",  "LOU": "LOU",  "LSU": "LSU",  "LT": "LT",  "MAR": "MD",
+    "MC": "MRMK",  "MCN": "MCNS",  "MEM": "MEM",  "MER": "MER",  "MFL": "MIA",  "MGN": "MORG",
+    "MHU": "MHU",  "MICH": "MICH",  "MIN": "MINN",  "MIS": "MISS",  "MIZ": "MIZZ",  "MIZST": "MOSU",
+    "MNM": "MONM",  "MOH": "MOH",  "MONT": "MONT",  "MOR": "MORE",  "MOS": "MTST",  "MSH": "MRSH",
+    "MSST": "MSST",  "MST": "MRST",  "MSU": "MSU",  "MTS": "MTU",  "MUR": "MURR",  "MVS": "MVSU",
+    "NAT": "NCAT",  "NAZ": "NAU",  "NC": "UNC",  "NCC": "NCCU",  "NCST": "NCST",  "ND": "ND",
+    "NDS": "NDSU",  "NEB": "NEB",  "NEV": "NEV",  "NFS": "NORF",  "NH": "UNH",  "NIC": "NICH",
+    "NIL": "NIU",  "NM": "UNM",  "NMS": "NMSU",  "NOCO": "UNCO",  "NTX": "UNT",  "NW": "NW",
+    "NWS": "NWST",  "OHI": "OHIO",  "OKL": "OKLA",  "OKS": "OKST",  "ORE": "ORE",  "ORS": "ORST",
+    "OSU": "OSU",  "PEN": "PENN",  "PIT": "PITT",  "PRES": "PRE",  "PRI": "PRIN",  "PRST": "PRST",
+    "PSU": "PSU",  "PUR": "PUR",  "RCH": "RICH",  "RICE": "RICE",  "RIL": "URI",  "RM": "RMU",
+    "RUT": "RUTG",  "SAB": "USA",  "SAM": "SAM",  "SAU": "SFA",  "SBK": "STON",  "SC": "SCAR",
+    "SCH": "SHU",  "SCS": "SCST",  "SD": "SDAK",  "SDS": "SDST",  "SDSU": "SDSU",  "SEL": "SELA",
+    "SEM": "SEMO",  "SHS": "SHSU",  "SIL": "SIU",  "SJS": "SJSU",  "SMU": "SMU",  "STA": "STAN",
+    "STHL": "STNH",  "STU": "STET",  "SU": "SOU",  "SUT": "SUU",  "SYR": "SYR",  "TAMC": "ETAM",
+    "TCU": "TCU",  "TEM": "TEM",  "TEN": "TENN",  "TEP": "UTEP",  "TEX": "TEX",  "TNM": "UTM",
+    "TNST": "TNST",  "TNT": "TNTC",  "TOL": "TOL",  "TRY": "TROY",  "TSA": "TLSA",  "TSO": "TXSO",
+    "TSU": "TARL",  "TT": "TTU",  "TUL": "TULN",  "TWN": "TOWS",  "TXAM": "TXAM",  "TXST": "TXST",
+    "UAB": "UAB",  "UCA": "CARK",  "UCD": "UCD",  "UCF": "UCF",  "UCLA": "UCLA",  "UCONN": "CONN",
+    "UGA": "UGA",  "ULL": "ULL",  "ULM": "ULM",  "UMAINE": "ME",  "UMASS": "MASS",  "UNA": "UNA",
+    "UNH": "NHC",  "UNI": "UNI",  "UNLV": "UNLV",  "USC": "USC",  "USF": "USF",  "USM": "USM",
+    "UST": "UST",  "UTH": "UTAH",  "UTRGV": "UTRGV",  "UTS": "USU",  "UTSA": "UTSA",  "UTU": "UTU",
+    "UVA": "UVA",  "UWF": "UWFL",  "UWGA": "UWGA",  "VAL": "VALP",  "VAN": "VAN",  "VIL": "VILL",
+    "VMI": "VMI",  "VT": "VT",  "WAG": "WAG",  "WAS": "WASH",  "WBS": "WEB",  "WC": "WCU",
+    "WF": "WAKE",  "WIL": "WIU",  "WIS": "WIS",  "WKY": "WKU",  "WM": "WM",  "WMC": "WMU",
+    "WOF": "WOF",  "WST": "WSU",  "WVU": "WVU",  "WYO": "WYO",  "YAL": "YALE",  "YSU": "YSU",
+}
+# (the duplicate module docstring that used to sit here was a build artifact; the real one is at the top of the file.)
+
+
+# ---- NCAAB: Kalshi codes observed on open KXNCAAMBGAME markets (2026-11-10) ----
+NCAAB_KALSHI_CODES = frozenset("""
+AAMU AC AFA ALA ALBY ALCN AMCC AMER APP ARIZ
+ARK ARMY ARPB ARST ASU AUB BALL BAY BC BEL
+BGSU BRAD BRWN BRY BSU BUCK BUT BYU CAL CAMP
+CAN CARK CBU CCSU CHAR CHAT CHS CHSO CLEM CLEV
+CLMB CMU COFC COLG COLO CONN COOK COPP COR CP
+CREI CSB CSU DART DAV DAY DEL DEP DET DREX
+DRKE DSU DUKE DUQ ECU EKY ELON ETAM ETSU EVAN
+FAIR FAMU FAU FDU FGCU FIU FLA FOR FRES FSU
+FUR GASO GAST GB GC GMU GT GTWN GW HALL
+HARV HC HCU HOF HOU HOW HP IDHO ILL ILST
+IND INST IONA IOWA ISU IUIN IW JKST JMU JOES
+JVST KENN KENT KSU KU LAS LBSU LCHI LEH LIB
+LINW LIP LIU LMD LMU MARQ MASS MASSL MD ME
+MEM MER MHU MIA MICH MILW MINN MISS MONM MONT
+MORG MRMK MRST MSM MSST MSU MTST MTU MURR MVSU
+NAU NAVY NCAT NCCU NCST ND NDSU NE NEB NEOM
+NEV NHC NIAG NICH NJIT NKU NMSU NORF NW OAK
+ODU OHIO OKLA OKST ORE ORST ORU OSU PAC PENN
+PEPP PFW PITT PORT PRE PRIN PROV PRST PSU PUR
+PV QUC QUIN RICH RMU RUTG SAM SBON SCAR SCST
+SCU SDAK SDST SDSU SEA SELA SEMO SF SFA SHSU
+SHU SIE SIU SIUE SJSU SJU SLU SMC SMU SOU
+SPC STAN STET STON SUU TARL TCU TEM TENN TLSA
+TNST TNTC TOL TOWS TROY TTU TULN TXAM TXSO TXST
+UALR UCD UCF UCLA UCRV UCSB UCSD UGA UIC UK
+ULM UMBC UMES UMKC UNA UNC UNCA UNCG UNCW UNI UNLV
+UNM UNT URI USA USC USD USF USI USM USU AKR
+UTAH UTEP UTM UTRGV UTSA UTU UVA UWFL UWGA VALP
+VAN VCU VILL VMI VT WAKE WEB WIN WIS WIU
+WM WMU WRST WSU WVU WYO XAV YALE YSU
+""".split())
+
+# Kalshi code -> school name, verbatim from Kalshi yes_sub_title (identity evidence; also the name lookup for
+# feeds that name teams, e.g. a ParlayAPI slate: a name that is not here verbatim does not resolve).
+NCAAB_KALSHI_NAMES = {
+    "AAMU": "Alabama A&M",  "AC": "Abilene Christian",  "AFA": "Air Force",  "ALA": "Alabama",
+    "ALBY": "University at Albany",  "ALCN": "Alcorn St.",  "AMCC": "Texas A&M-Corpus Christi",  "AMER": "American",
+    "APP": "Appalachian St.",  "ARIZ": "Arizona",  "ARK": "Arkansas",  "ARMY": "Army",
+    "ARPB": "Arkansas-Pine Bluff",  "ARST": "Arkansas St.",  "ASU": "Arizona St.",  "AUB": "Auburn",
+    "BALL": "Ball St.",  "BAY": "Baylor",  "BC": "Boston College",  "BEL": "Belmont",
+    "BGSU": "Bowling Green",  "BRAD": "Bradley",  "BRWN": "Brown",  "BRY": "Bryant",
+    "BSU": "Boise St.",  "BUCK": "Bucknell",  "BUT": "Butler",  "BYU": "BYU",
+    "CAL": "California",  "CAMP": "Campbell",  "CAN": "Canisius",  "CARK": "Central Arkansas",
+    "CBU": "California Baptist",  "CCSU": "Central Connecticut St.",  "CHAR": "Charlotte",  "CHAT": "Chattanooga",
+    "CHS": "Chicago St.",  "CHSO": "Charleston Southern",  "CLEM": "Clemson",  "CLEV": "Cleveland St.",
+    "CLMB": "Columbia",  "CMU": "Central Michigan",  "COFC": "Charleston",  "COLG": "Colgate",
+    "COLO": "Colorado",  "CONN": "UConn",  "COOK": "Bethune-Cookman",  "COPP": "Coppin St.",
+    "COR": "Cornell",  "CP": "Cal Poly",  "CREI": "Creighton",  "CSB": "Cal State Bakersfield",
+    "CSU": "Colorado St.",  "DART": "Dartmouth",  "DAV": "Davidson",  "DAY": "Dayton",
+    "DEL": "Delaware",  "DEP": "DePaul",  "DET": "Detroit Mercy",  "DREX": "Drexel",
+    "DRKE": "Drake",  "DSU": "Delaware St.",  "DUKE": "Duke",  "DUQ": "Duquesne",
+    "ECU": "East Carolina",  "EKY": "Eastern Kentucky",  "ELON": "Elon",  "ETAM": "East Texas A&M",
+    "ETSU": "East Tennessee St.",  "EVAN": "Evansville",  "FAIR": "Fairfield",  "FAMU": "Florida A&M",
+    "FAU": "Florida Atlantic",  "FDU": "FDU",  "FGCU": "Florida Gulf Coast",  "FIU": "Florida International",
+    "FLA": "Florida",  "FOR": "Fordham",  "FRES": "Fresno St.",  "FSU": "Florida St.",
+    "FUR": "Furman",  "GASO": "Georgia Southern",  "GAST": "Georgia St.",  "GB": "Green Bay",
+    "GC": "Grand Canyon",  "GMU": "George Mason",  "GT": "Georgia Tech",  "GTWN": "Georgetown",
+    "GW": "George Washington",  "HALL": "Seton Hall",  "HARV": "Harvard",  "HC": "Holy Cross",
+    "HCU": "Houston Christian",  "HOF": "Hofstra",  "HOU": "Houston",  "HOW": "Howard",
+    "HP": "High Point",  "IDHO": "Idaho",  "ILL": "Illinois",  "ILST": "Illinois St.",
+    "IND": "Indiana",  "INST": "Indiana St.",  "IONA": "Iona",  "IOWA": "Iowa",
+    "ISU": "Iowa St.",  "IUIN": "IU Indy",  "IW": "Incarnate Word",  "JKST": "Jackson St.",
+    "JMU": "James Madison",  "JOES": "Saint Joseph's",  "JVST": "Jacksonville St.",  "KENN": "Kennesaw St.",
+    "KENT": "Kent St.",  "KSU": "Kansas St.",  "KU": "Kansas",  "LAS": "La Salle",
+    "LBSU": "Long Beach St.",  "LCHI": "Loyola Chicago",  "LEH": "Lehigh",  "LIB": "Liberty",
+    "LINW": "Lindenwood",  "LIP": "Lipscomb",  "LIU": "LIU",  "LMD": "Loyola Maryland",
+    "LMU": "Loyola Marymount",  "MARQ": "Marquette",  "MASS": "UMass",  "MASSL": "UMass Lowell",
+    "MD": "Maryland",  "ME": "Maine",  "MEM": "Memphis",  "MER": "Mercer",
+    "MHU": "Mercyhurst",  "MIA": "Miami (FL)",  "MICH": "Michigan",  "MILW": "Milwaukee",
+    "MINN": "Minnesota",  "MISS": "Ole Miss",  "MONM": "Monmouth",  "MONT": "Montana",
+    "MORG": "Morgan St.",  "MRMK": "Merrimack",  "MRST": "Marist",  "MSM": "Mount St. Mary's",
+    "MSST": "Mississippi St.",  "MSU": "Michigan St.",  "MTST": "Montana St.",  "MTU": "Middle Tennessee",
+    "MURR": "Murray St.",  "MVSU": "Mississippi Valley St.",  "NAU": "Northern Arizona",  "NAVY": "Navy",
+    "NCAT": "North Carolina A&T",  "NCCU": "North Carolina Central",  "NCST": "NC St.",  "ND": "Notre Dame",
+    "NDSU": "North Dakota St.",  "NE": "Northeastern",  "NEB": "Nebraska",  "NEOM": "Omaha",
+    "NEV": "Nevada",  "NHC": "New Haven",  "NIAG": "Niagara",  "NICH": "Nicholls St.",
+    "NJIT": "NJIT",  "NKU": "Northern Kentucky",  "NMSU": "New Mexico St.",  "NORF": "Norfolk St.",
+    "NW": "Northwestern",  "OAK": "Oakland",  "ODU": "Old Dominion",  "OHIO": "Ohio",
+    "OKLA": "Oklahoma",  "OKST": "Oklahoma St.",  "ORE": "Oregon",  "ORST": "Oregon St.",
+    "ORU": "Oral Roberts",  "OSU": "Ohio St.",  "PAC": "Pacific",  "PENN": "Penn",
+    "PEPP": "Pepperdine",  "PFW": "Purdue Fort Wayne",  "PITT": "Pittsburgh",  "PORT": "Portland",
+    "PRE": "Presbyterian",  "PRIN": "Princeton",  "PROV": "Providence",  "PRST": "Portland St.",
+    "PSU": "Penn St.",  "PUR": "Purdue",  "PV": "Prairie View A&M",  "QUC": "Queens University",
+    "QUIN": "Quinnipiac",  "RICH": "Richmond",  "RMU": "Robert Morris",  "RUTG": "Rutgers",
+    "SAM": "Samford",  "SBON": "St. Bonaventure",  "SCAR": "South Carolina",  "SCST": "South Carolina St.",
+    "SCU": "Santa Clara",  "SDAK": "South Dakota",  "SDST": "South Dakota St.",  "SDSU": "San Diego St.",
+    "SEA": "Seattle",  "SELA": "Southeastern Louisiana",  "SEMO": "Southeast Missouri St.",  "SF": "San Francisco",
+    "SFA": "Stephen F. Austin",  "SHSU": "Sam Houston",  "SHU": "Sacred Heart",  "SIE": "Siena",
+    "SIU": "Southern Illinois",  "SIUE": "SIU Edwardsville",  "SJSU": "San Jose St.",  "SJU": "St. John's",
+    "SLU": "Saint Louis",  "SMC": "Saint Mary's",  "SMU": "SMU",  "SOU": "Southern University",
+    "SPC": "Saint Peter's",  "STAN": "Stanford",  "STET": "Stetson",  "STON": "Stony Brook",
+    "SUU": "Southern Utah",  "TARL": "Tarleton St.",  "TCU": "TCU",  "TEM": "Temple",
+    "TENN": "Tennessee",  "TLSA": "Tulsa",  "TNST": "Tennessee St.",  "TNTC": "Tennessee Tech",
+    "TOL": "Toledo",  "TOWS": "Towson",  "TROY": "Troy",  "TTU": "Texas Tech",
+    "TULN": "Tulane",  "TXAM": "Texas A&M",  "TXSO": "Texas Southern",  "TXST": "Texas St.",
+    "UALR": "Little Rock",  "UCD": "UC Davis",  "UCF": "UCF",  "UCLA": "UCLA",
+    "UCRV": "UC Riverside",  "UCSB": "UC Santa Barbara",  "UCSD": "UC San Diego",  "UGA": "Georgia",
+    "UIC": "UIC",  "UK": "Kentucky",  "ULM": "Louisiana-Monroe",  "UMBC": "UMBC",
+    "UMES": "Maryland-Eastern Shore",  "UMKC": "Kansas City",  "UNA": "North Alabama",  "UNC": "North Carolina",
+    "UNCA": "UNC Asheville",  "UNCG": "UNC Greensboro",  "AKR": "Akron",  "UNCW": "UNC Wilmington",  "UNI": "Northern Iowa",  "UNLV": "UNLV",
+    "UNM": "New Mexico",  "UNT": "North Texas",  "URI": "Rhode Island",  "USA": "South Alabama",
+    "USC": "USC",  "USD": "San Diego",  "USF": "South Florida",  "USI": "Southern Indiana",
+    "USM": "Southern Miss",  "USU": "Utah St.",  "UTAH": "Utah",  "UTEP": "UTEP",
+    "UTM": "Tennessee-Martin",  "UTRGV": "UT Rio Grande Valley",  "UTSA": "UTSA",  "UTU": "Utah Tech",
+    "UVA": "Virginia",  "UWFL": "West Florida",  "UWGA": "West Georgia",  "VALP": "Valparaiso",
+    "VAN": "Vanderbilt",  "VCU": "VCU",  "VILL": "Villanova",  "VMI": "VMI",
+    "VT": "Virginia Tech",  "WAKE": "Wake Forest",  "WEB": "Weber St.",  "WIN": "Winthrop",
+    "WIS": "Wisconsin",  "WIU": "Western Illinois",  "WM": "William & Mary",  "WMU": "Western Michigan",
+    "WRST": "Wright St.",  "WSU": "Washington St.",  "WVU": "West Virginia",  "WYO": "Wyoming",
+    "XAV": "Xavier",  "YALE": "Yale",  "YSU": "Youngstown St.",
+}
+
+# BettingPros team code -> Kalshi code (name-joined; see module docstring for the join rule).
+NCAAB_BP_TO_KALSHI = {
+    "AAMU": "AAMU",  "AC": "AC",  "AFA": "AFA",  "ALA": "ALA",  "ALBY": "ALBY",  "ALCN": "ALCN",
+    "AMCC": "AMCC",  "AMER": "AMER",  "APP": "APP",  "ARIZ": "ARIZ",  "ARK": "ARK",  "ARMY": "ARMY",
+    "ARPB": "ARPB",  "ARST": "ARST",  "ASU": "ASU",  "AUB": "AUB",  "BALL": "BALL",  "BAY": "BAY",
+    "BC": "BC",  "BEL": "BEL",  "BGSU": "BGSU",  "BRAD": "BRAD",  "BRWN": "BRWN",  "BRY": "BRY",
+    "BSU": "BSU",  "BUCK": "BUCK",  "BUT": "BUT",  "BYU": "BYU",  "CAL": "CAL",  "CAMP": "CAMP",
+    "CAN": "CAN",  "CARK": "CARK",  "CBU": "CBU",  "CCSU": "CCSU",  "CHAR": "CHAR",  "CHAT": "CHAT",
+    "CHS": "CHS",  "CHSO": "CHSO",  "CLEM": "CLEM",  "CLEV": "CLEV",  "CLMB": "CLMB",  "CMU": "CMU",
+    "COFC": "COFC",  "COLG": "COLG",  "COLO": "COLO",  "CONN": "CONN",  "COOK": "COOK",  "COPP": "COPP",
+    "COR": "COR",  "CP": "CP",  "CREI": "CREI",  "CSB": "CSB",  "CSU": "CSU",  "DART": "DART",
+    "DAV": "DAV",  "DAY": "DAY",  "DEL": "DEL",  "DEP": "DEP",  "DESU": "DSU",  "DET": "DET",
+    "DREX": "DREX",  "DRKE": "DRKE",  "DUKE": "DUKE",  "DUQ": "DUQ",  "ECU": "ECU",  "EKY": "EKY",
+    "ELON": "ELON",  "ETAM": "ETAM",  "ETSU": "ETSU",  "EVAN": "EVAN",  "FAIR": "FAIR",  "FAMU": "FAMU",
+    "FAU": "FAU",  "FDU": "FDU",  "FGCU": "FGCU",  "FIU": "FIU",  "FLA": "FLA",  "FOR": "FOR",
+    "FRES": "FRES",  "FSU": "FSU",  "FUR": "FUR",  "GASO": "GASO",  "GAST": "GAST",  "GB": "GB",
+    "GC": "GC",  "GMU": "GMU",  "GT": "GT",  "GTWN": "GTWN",  "GW": "GW",  "HALL": "HALL",
+    "HARV": "HARV",  "HC": "HC",  "HCU": "HCU",  "HOF": "HOF",  "HOU": "HOU",  "HOW": "HOW",
+    "HP": "HP",  "IDHO": "IDHO",  "ILL": "ILL",  "ILST": "ILST",  "IND": "IND",  "INST": "INST",
+    "IONA": "IONA",  "IOWA": "IOWA",  "ISU": "ISU",  "IUIN": "IUIN",  "IW": "IW",  "JKST": "JKST",
+    "JMU": "JMU",  "JOES": "JOES",  "JVST": "JVST",  "KENN": "KENN",  "KENT": "KENT",  "KSU": "KSU",
+    "KU": "KU",  "L-IL": "LCHI",  "L-MD": "LMD",  "LAS": "LAS",  "LBSU": "LBSU",  "LEH": "LEH",
+    "LIB": "LIB",  "LINW": "LINW",  "LIP": "LIP",  "LIU": "LIU",  "LMU": "LMU",  "MARQ": "MARQ",
+    "MASS": "MASS",  "MASSL": "MASSL",  "MD": "MD",  "ME": "ME",  "MEM": "MEM",  "MER": "MER",
+    "MHU": "MHU",  "MIA": "MIA",  "MICH": "MICH",  "MILW": "MILW",  "MINN": "MINN",  "MISS": "MISS",
+    "MONM": "MONM",  "MONT": "MONT",  "MORG": "MORG",  "MRMK": "MRMK",  "MRST": "MRST",  "MSM": "MSM",
+    "MSST": "MSST",  "MSU": "MSU",  "MTST": "MTST",  "MTU": "MTU",  "MURR": "MURR",  "MVSU": "MVSU",
+    "NAU": "NAU",  "NAVY": "NAVY",  "NCAT": "NCAT",  "NCCU": "NCCU",  "NCST": "NCST",  "ND": "ND",
+    "NDSU": "NDSU",  "NE": "NE",  "NEB": "NEB",  "NEOM": "NEOM",  "NEV": "NEV",  "NHC": "NHC",
+    "NIAG": "NIAG",  "NICH": "NICH",  "NJIT": "NJIT",  "NKU": "NKU",  "NMSU": "NMSU",  "NORF": "NORF",
+    "NW": "NW",  "OAK": "OAK",  "ODU": "ODU",  "OHIO": "OHIO",  "OKLA": "OKLA",  "OKST": "OKST",
+    "ORE": "ORE",  "ORST": "ORST",  "ORU": "ORU",  "OSU": "OSU",  "PAC": "PAC",  "PENN": "PENN",
+    "PEPP": "PEPP",  "PFW": "PFW",  "PITT": "PITT",  "PORT": "PORT",  "PRE": "PRE",  "PRIN": "PRIN",
+    "PROV": "PROV",  "PRST": "PRST",  "PSU": "PSU",  "PUR": "PUR",  "PV": "PV",  "QUC": "QUC",
+    "QUIN": "QUIN",  "RICH": "RICH",  "RMU": "RMU",  "RUTG": "RUTG",  "SAM": "SAM",  "SBON": "SBON",
+    "SCAR": "SCAR",  "SCST": "SCST",  "SCU": "SCU",  "SDAK": "SDAK",  "SDST": "SDST",  "SDSU": "SDSU",
+    "SEA": "SEA",  "SELA": "SELA",  "SEMO": "SEMO",  "SF": "SF",  "SFA": "SFA",  "SHSU": "SHSU",
+    "SHU": "SHU",  "SIE": "SIE",  "SIU": "SIU",  "SIUE": "SIUE",  "SJSU": "SJSU",  "SJU": "SJU",
+    "SLU": "SLU",  "SMC": "SMC",  "SMU": "SMU",  "SOU": "SOU",  "SPC": "SPC",  "STAN": "STAN",
+    "STET": "STET",  "STON": "STON",  "SUU": "SUU",  "TARL": "TARL",  "TCU": "TCU",  "TEM": "TEM",
+    "TENN": "TENN",  "TLSA": "TLSA",  "TNST": "TNST",  "TNTC": "TNTC",  "TOL": "TOL",  "TOWS": "TOWS",
+    "TROY": "TROY",  "TTU": "TTU",  "TULN": "TULN",  "TXAM": "TXAM",  "TXSO": "TXSO",  "TXST": "TXST",
+    "UALR": "UALR",  "UCD": "UCD",  "UCF": "UCF",  "UCLA": "UCLA",  "UCRV": "UCRV",  "UCSB": "UCSB",
+    "UCSD": "UCSD",  "UGA": "UGA",  "UIC": "UIC",  "UK": "UK",  "ULM": "ULM",  "UMBC": "UMBC",
+    "UMES": "UMES",  "UMKC": "UMKC",  "UNA": "UNA",  "UNC": "UNC",  "UNCA": "UNCA",  "UNCW": "UNCW",
+    "UNI": "UNI",  "UNLV": "UNLV",  "UNM": "UNM",  "UNT": "UNT",  "URI": "URI",  "USA": "USA",
+    "USC": "USC",  "USD": "USD",  "USF": "USF",  "USI": "USI",  "USM": "USM",  "USU": "USU",
+    "UTAH": "UTAH",  "UTEP": "UTEP",  "UTM": "UTM",  "UTRGV": "UTRGV",  "UTSA": "UTSA",  "UTU": "UTU",
+    "UVA": "UVA",  "UWFL": "UWFL",  "UWGA": "UWGA",  "VALP": "VALP",  "VAN": "VAN",  "VCU": "VCU",
+    "VILL": "VILL",  "VMI": "VMI",  "VT": "VT",  "WAKE": "WAKE",  "WEB": "WEB",  "WIN": "WIN",
+    "WIS": "WIS",  "WIU": "WIU",  "WM": "WM",  "WMU": "WMU",  "WRST": "WRST",  "WSU": "WSU",
+    "WVU": "WVU",  "WYO": "WYO",  "XAV": "XAV",  "YALE": "YALE",  "YSU": "YSU",
+}
+
+
+def kalshi_name(sport: str, code: str) -> str | None:
+    """Kalshi code -> the school name Kalshi itself prints for it, or None (code outside the census)."""
+    return (NCAAF_KALSHI_NAMES if sport == "ncaaf" else NCAAB_KALSHI_NAMES).get(str(code or "").upper())
+
+
+def bp_to_kalshi(sport: str, bp_code: str) -> str | None:
+    """BettingPros team code -> Kalshi code, or None: the game is not priced (fail closed, never a guess)."""
+    table = NCAAF_BP_TO_KALSHI if sport == "ncaaf" else NCAAB_BP_TO_KALSHI
+    return table.get(str(bp_code or "").strip().upper())
+
+
+def name_to_kalshi(sport: str, name: str) -> str | None:
+    """A verbatim Kalshi school name -> its code (live-feed name resolution); any other spelling returns None."""
+    names = NCAAF_KALSHI_NAMES if sport == "ncaaf" else NCAAB_KALSHI_NAMES
+    inv = _NAME_INV.setdefault(sport, {v: k for k, v in names.items()})
+    return inv.get(str(name or "").strip())
+
+
+_NAME_INV: dict = {}
+
+# ---- parse sets: the census minus the minimum drop set that restores unique blob splits (see docstring) ----
+# Dropped codes stay in the census, the name tables and the crosswalks above; they are excluded ONLY from
+# event-ticker blob parsing, so a game whose ticker needs one fails closed (REJ_AMBIGUOUS) rather than being
+# split by a guess. Minimum-drop proof and live cost are measured in the PR packet (2026-11-10).
+NCAAF_PARSE_DROPPED_CODES = frozenset({"ME", "ND"})                       # Maine, Notre Dame
+NCAAB_PARSE_DROPPED_CODES = frozenset({"AMER", "CSB", "EVAN", "ILL", "MASS", "SF"})
+#                                                    American, Cal State Bakersfield, Evansville, Illinois, UMass, San Francisco
+NCAAF_PARSE_CODES = NCAAF_KALSHI_CODES - NCAAF_PARSE_DROPPED_CODES
+NCAAB_PARSE_CODES = NCAAB_KALSHI_CODES - NCAAB_PARSE_DROPPED_CODES
+
+
+def parse_codes(sport: str) -> frozenset:
+    """The code set event-ticker blobs for this sport are split against (census minus parse-dropped codes)."""
+    return NCAAF_PARSE_CODES if sport == "ncaaf" else NCAAB_PARSE_CODES
diff --git a/ev/sports/ncaab.py b/ev/sports/ncaab.py
new file mode 100644
index 0000000..44af578
--- /dev/null
+++ b/ev/sports/ncaab.py
@@ -0,0 +1,17 @@
+"""NCAAB (men's) adapter. Kalshi prefix KXNCAAMB (series KXNCAAMBGAME / KXNCAAMBSPREAD / KXNCAAMBTOTAL, verified in
+Kalshi's /series listing 2026-11-10). The women's series is KXNCAAWB* -- a DIFFERENT prefix on purpose: nothing in
+the stack carries women's college basketball lines, so those legs classify sport_not_covered and stay unpriced.
+Codes are the 2026-11-10 census of open KXNCAAMBGAME markets (ev.sports.ncaa_teams); a code outside the census is
+not priced (fail closed). PARSING uses the census minus the parse-dropped codes (AMER, CSB, EVAN, ILL, MASS, SF --
+see ev.sports.ncaa_teams): Kalshi's separator-free code concatenation is not split-unique over the full census,
+so blobs needing a dropped code fail closed as ambiguous instead of being guessed; the banked-code fair-book path
+validates codes against the full census, not this parse set. Rules text was NOT re-read for this league: the strict market mapper (ev.kalshi_map)
+asserts the league_phrase against live rules before mapping any market, so an unverified phrase fails closed there
+rather than guessing; the RFQ fair-book path (ticker build + parse_event round-trip) does not consult rules text."""
+from ev.sports.base import SportAdapter
+from ev.sports.ncaa_teams import NCAAB_PARSE_CODES as CODES
+
+NCAAB = SportAdapter(
+    sport="ncaab", kalshi_prefix="KXNCAAMB", league_phrase="College Basketball", unit="points",
+    codes=CODES,
+)
diff --git a/ev/sports/ncaaf.py b/ev/sports/ncaaf.py
new file mode 100644
index 0000000..cc8d3a4
--- /dev/null
+++ b/ev/sports/ncaaf.py
@@ -0,0 +1,19 @@
+"""NCAAF adapter. Kalshi prefix KXNCAAF (series KXNCAAFGAME / KXNCAAFSPREAD / KXNCAFTOTAL, verified in Kalshi's
+/series listing 2026-11-10; note KXNCAFTOTAL drops an A). Codes are the 2026-11-10 census of open KXNCAAFGAME
+markets (ev.sports.ncaa_teams): every code Kalshi itself printed a yes_sub_title for. A code outside the census is
+not priced (fail closed). PARSING uses the census minus the parse-dropped codes (ME Maine, ND Notre Dame -- see
+ev.sports.ncaa_teams): Kalshi's separator-free code concatenation is not split-unique over the full census, so
+blobs needing a dropped code fail closed as ambiguous instead of being guessed; the banked-code fair-book path
+validates codes against the full census, not this parse set. Rules text was NOT re-read for this league: the strict market mapper (ev.kalshi_map)
+asserts the league_phrase against live rules before mapping any market, so an unverified phrase fails closed there
+rather than guessing; the RFQ fair-book path (ticker build + parse_event round-trip) does not consult rules text.
+Tie policy stays the base 'none' (college games cannot end tied under overtime rules), so map_market's $0.50
+tie assertion is never armed for this league."""
+from ev.sports.base import SportAdapter
+from ev.sports.ncaa_teams import NCAAF_PARSE_CODES as CODES
+
+NCAAF = SportAdapter(
+    sport="ncaaf", kalshi_prefix="KXNCAAF", league_phrase="College Football", unit="points",
+    codes=CODES,
+    series_tickers={"total": "KXNCAFTOTAL"},          # verified in the /series listing 2026-11-10 (one A)
+)
diff --git a/tests/test_kalshi_ncaa_wiring.py b/tests/test_kalshi_ncaa_wiring.py
new file mode 100644
index 0000000..6e469bd
--- /dev/null
+++ b/tests/test_kalshi_ncaa_wiring.py
@@ -0,0 +1,205 @@
+"""NCAA fair-book wiring: BettingPros-banked NCAAF / NCAAB game lines -> RFQ fair values (ev.kalshi_game_banked),
+the Kalshi code census + BettingPros crosswalk (ev.sports.ncaa_teams), and the adapters. Offline; the banked-file
+reader is patched at the storage seam. Team tables were built from live sources 2026-11-10 (see ev.sports.ncaa_teams).
+"""
+from __future__ import annotations
+
+from datetime import datetime, timedelta, timezone
+
+import pytest
+
+from ev import kalshi_game_banked as kb
+from ev.kalshi_game_legs import GAME_SD, slate_rows, team_code_fn
+from ev.kalshi_rfq_pricer import InMemoryFairBook
+from ev.sports import ADAPTERS
+
+NOW = 1_800_000_000.0
+NOW_DT = datetime.fromtimestamp(NOW, timezone.utc)
+FETCHED = NOW - 600.0                                  # a banker file fetched 10 minutes ago
+
+
+def _iso(dt):
+    return dt.isoformat()
+
+
+def _quotes(ml=((150, -170), (145, -165), (155, -175)), spread=(-3.5, -110, -110), total=(47.5, -110, -110),
+            books=("fanduel", "draftkings", "betmgm")):
+    """Ladder quotes for one game in the bankers' shape: a = AWAY / OVER, b = HOME / UNDER, spread line = HOME handicap."""
+    out = []
+    for i, book in enumerate(books):
+        a, b = ml[i % len(ml)]
+        out.append({"market": "ml", "line": None, "book": book, "a": a, "b": b})
+        out.append({"market": "spread", "line": spread[0], "book": book, "a": spread[1], "b": spread[2]})
+        out.append({"market": "total", "line": total[0], "book": book, "a": total[1], "b": total[2]})
+    return out
+
+
+def _bp_game(away="OHI", home="MOH", start=None, quotes=None, src="bp1"):
+    start = start or NOW_DT + timedelta(hours=3)
+    return {"src_key": src, "away_team": away, "home_team": home, "away_name": None, "home_name": None,
+            "commence_time": _iso(start), "quotes": _quotes() if quotes is None else quotes}
+
+
+@pytest.fixture
+def bp_files(monkeypatch):
+    """Patch the storage read behind read_latest_bettingpros; each test sets .files = {sport: obj | None}."""
+    from mlb_core import storage
+
+    class F:
+        files: dict = {}
+
+    def read(key):
+        sport = key.split("/")[-2]
+        obj = F.files.get(sport)
+        if obj is None:
+            raise FileNotFoundError(key)
+        import json
+        return json.dumps(obj).encode()
+
+    monkeypatch.setattr(storage, "read_bytes", read)
+    return F
+
+
+def _file(games, fetched=FETCHED):
+    return {"sport": "ncaaf", "source": "bettingpros", "fetched_at": _iso(datetime.fromtimestamp(fetched, timezone.utc)),
+            "games": games, "counts": {"quotes": sum(len(g["quotes"]) for g in games)}}
+
+
+# ------------------------------------------------------------------------------------------------- adapters / tables
+def test_adapters_carry_the_real_series_tickers():
+    f, b = ADAPTERS["ncaaf"], ADAPTERS["ncaab"]
+    assert (f.series_prefix("ml"), f.series_prefix("spread"), f.series_prefix("total")) == \
+        ("KXNCAAFGAME", "KXNCAAFSPREAD", "KXNCAFTOTAL")                       # the total drops an A (live /series listing)
+    assert (b.series_prefix("ml"), b.series_prefix("spread"), b.series_prefix("total")) == \
+        ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL")
+    assert "OHIO" in f.codes and "DUKE" in b.codes and len(f.codes) >= 250 and len(b.codes) >= 290
+
+
+def test_crosswalk_is_name_joined_and_fails_closed():
+    from ev.sports.ncaa_teams import bp_to_kalshi, name_to_kalshi
+    assert bp_to_kalshi("ncaaf", "OHI") == "OHIO" and bp_to_kalshi("ncaaf", "MOH") == "MOH"     # Ohio / Miami (OH)
+    assert bp_to_kalshi("ncaab", "MRSH") is None          # Marshall: no Kalshi market that week -> unmapped, not guessed
+    assert bp_to_kalshi("ncaaf", "VLB") is None           # Virginia-Lynchburg (D3): never in the census
+    assert bp_to_kalshi("ncaab", "DUKE") == "DUKE"
+    assert name_to_kalshi("ncaab", "Duke") == "DUKE"      # verbatim Kalshi spelling resolves
+    assert name_to_kalshi("ncaab", "Duke Blue Devils") is None   # a mascot spelling does not (fail closed)
+    assert team_code_fn("ncaaf")("Ohio") == "OHIO" and team_code_fn("ncaaf")("Ohio Bobcats") is None
+
+
+def test_parse_set_drops_are_minimal_and_fail_closed():
+    """The full census is not blob-split-unique (Kalshi concatenates codes with no separator), so the adapters
+    parse against the census minus a minimum drop set. Dropped schools stay in the census, the name tables and
+    the crosswalks (the banked-code path still prices them); only ticker-blob parsing fails closed on them."""
+    from ev.kalshi_map import MapFail, parse_event, split_teams
+    from ev.sports.ncaa_teams import (NCAAB_KALSHI_CODES, NCAAB_PARSE_DROPPED_CODES, NCAAF_KALSHI_CODES,
+                                      NCAAF_PARSE_DROPPED_CODES, bp_to_kalshi, name_to_kalshi)
+    assert NCAAF_PARSE_DROPPED_CODES == frozenset({"ME", "ND"})
+    assert NCAAB_PARSE_DROPPED_CODES == frozenset({"AMER", "CSB", "EVAN", "ILL", "MASS", "SF"})
+    for sport, census, drops in (("ncaaf", NCAAF_KALSHI_CODES, NCAAF_PARSE_DROPPED_CODES),
+                                 ("ncaab", NCAAB_KALSHI_CODES, NCAAB_PARSE_DROPPED_CODES)):
+        assert drops < census and ADAPTERS[sport].codes == census - drops
+    # census completion: AKR / UNCG were found on open markets by the 2026-11-10 completion census
+    assert "AKR" in NCAAB_KALSHI_CODES and name_to_kalshi("ncaab", "Akron") == "AKR"
+    assert "UNCG" in NCAAB_KALSHI_CODES and name_to_kalshi("ncaab", "UNC Greensboro") == "UNCG"
+    assert parse_event(ADAPTERS["ncaab"], "KXNCAAMBGAME-26NOV14TULNAKR") == ("2026-11-14", "TULN", "AKR")
+    assert parse_event(ADAPTERS["ncaab"], "KXNCAAMBGAME-26NOV14UNCGCOR") == ("2026-11-14", "UNCG", "COR")
+    # a blob whose only split needs a dropped code is ambiguous, never guessed into the longer code
+    r = parse_event(ADAPTERS["ncaaf"], "KXNCAAFGAME-26NOV14BCND")
+    assert isinstance(r, MapFail) and split_teams("HCUND", NCAAF_KALSHI_CODES) is None
+    # dropped schools still resolve by name and by crosswalk (banked path identity)
+    assert name_to_kalshi("ncaaf", "Notre Dame") == "ND" and bp_to_kalshi("ncaaf", "ND") == "ND"
+    assert name_to_kalshi("ncaab", "Illinois") == "ILL" and bp_to_kalshi("ncaab", "ILL") == "ILL"
+
+
+def test_game_sd_has_unvalidated_ncaa_entries():
+    assert GAME_SD["ncaaf"]["margin"] > GAME_SD["nfl"]["margin"]        # college margins run wider than the pros'
+    assert GAME_SD["ncaab"] == {"margin": 11.0, "total": 13.5}
+
+
+def test_why_unmapped_distinguishes_ncaa_from_womens_and_team_totals():
+    book = InMemoryFairBook()
+    assert book.why_unmapped("KXNCAAFGAME-26NOV14OHIOMOH-OHIO") == "no_game_line"     # covered league, no line banked
+    assert book.why_unmapped("KXNCAFTOTAL-26NOV14OHIOMOH-48") == "no_game_line"
+    assert book.why_unmapped("KXNCAAMBGAME-26NOV10DUKEUNC-DUKE") == "no_game_line"
+    assert book.why_unmapped("KXNCAAWBGAME-26NOV10DUKEUNC-DUKE") == "sport_not_covered"   # women's: never priced
+    assert book.why_unmapped("KXNCAAFTEAMTOTAL-26NOV14OHIOMOH-24") == "sport_not_covered"
+
+
+# ------------------------------------------------------------------------------------------------- conversion
+def test_events_from_bettingpros_translates_codes_and_drops_unmapped():
+    # NCAAF: BP's OHI / MOH join to Kalshi's OHIO / MOH by school name; VLB (Virginia-Lynchburg, D3) has no Kalshi
+    # market and no census entry, so its whole game drops instead of guessing.
+    games = [_bp_game(), _bp_game(away="VLB", home="OHI", src="bp2")]
+    events, stats = kb.events_from_bettingpros("ncaaf", games, NOW_DT)
+    assert stats["unmapped_teams"] == 1 and len(events) == 1
+    ev = events[0]
+    assert (ev["away_team"], ev["home_team"]) == ("OHIO", "MOH")
+
+
+def test_ncaaf_game_prices_ml_spread_total_with_real_tickers(bp_files):
+    bp_files.files = {"ncaaf": _file([_bp_game()])}
+    rows, stats = kb.banked_game_rows(["ncaaf"], NOW)
+    tickers = {r["ticker"] for r in rows}
+    assert stats["ncaaf"]["source"] == "bettingpros" and stats["ncaaf"]["games_priced"] == 1
+    assert "KXNCAAFGAME-27JAN16OHIOMOH-MOH" in tickers or any(t.startswith("KXNCAAFGAME-") and t.endswith("-MOH") for t in tickers)
+    assert any(t.startswith("KXNCAFTOTAL-") for t in tickers)                       # one-A total series on the rows
+    assert any(t.startswith("KXNCAAFSPREAD-") and t.endswith("-MOH4") and not r.get("pooled")
+               for t, r in ((r["ticker"], r) for r in rows))
+    ml = next(r for r in rows if r["market_class"] == "game_ml" and r["ticker"].endswith("-MOH"))
+    assert ml["n_books"] == 3 and 0.55 < ml["p_yes"] < 0.65
+    assert all(r["updated_ts"] == pytest.approx(FETCHED) for r in rows)             # the file's stamp, not the read time
+
+
+def test_unmapped_school_drops_the_whole_game(bp_files):
+    bp_files.files = {"ncaaf": _file([_bp_game(), _bp_game(away="VLB", home="OHI", src="bp2")])}
+    rows, stats = kb.banked_game_rows(["ncaaf"], NOW)
+    assert stats["ncaaf"]["games_in"] == 2 and stats["ncaaf"]["unmapped_teams"] == 1
+    assert {r["game_key"].split(":")[2] for r in rows} == {"OHIO@MOH"}
+
+
+def test_kalshi_and_dfs_rows_inside_the_bp_file_never_enter_the_consensus(bp_files):
+    quotes = _quotes() + [{"market": "ml", "line": None, "book": "kalshi", "a": 500, "b": -700},
+                          {"market": "ml", "line": None, "book": "prizepicks", "a": 900, "b": -900}]
+    bp_files.files = {"ncaaf": _file([_bp_game(quotes=quotes)])}
+    rows, _ = kb.banked_game_rows(["ncaaf"], NOW)
+    ml = next(r for r in rows if r["market_class"] == "game_ml")
+    assert ml["n_books"] == 3                                                       # only the three real books
+
+
+def test_stale_bettingpros_file_is_unavailable_and_rows_age_out(bp_files):
+    bp_files.files = {"ncaaf": _file([_bp_game()], fetched=NOW - 4 * 3600.0)}
+    rows, stats = kb.banked_game_rows(["ncaaf"], NOW)
+    assert rows == [] and "min old" in stats["ncaaf"]["unavailable"]
+    bp_files.files = {"ncaaf": _file([_bp_game()], fetched=NOW - 1200.0)}           # 20 min old: served...
+    rows, _ = kb.banked_game_rows(["ncaaf"], NOW)
+    book = InMemoryFairBook(clock=lambda: NOW)
+    book.load_rows(rows, NOW)
+    from ev.kalshi_rfq_pricer import REJ_STALE_CONSENSUS, KalshiRFQPricer
+    pricer = KalshiRFQPricer(book)
+    t = next(r["ticker"] for r in rows if r["market_class"] == "game_ml")
+    assert pricer.leg_gate(book.get(t, NOW), NOW) is None                            # ...inside the 1500 s gate
+    assert pricer.leg_gate(book.get(t, NOW + 400.0), NOW + 400.0) == REJ_STALE_CONSENSUS
+
+
+def test_started_ncaa_game_is_dropped(bp_files):
+    bp_files.files = {"ncaab": _file([_bp_game(away="DUKE", home="UNC", start=NOW_DT - timedelta(minutes=5))])}
+    rows, stats = kb.banked_game_rows(["ncaab"], NOW)
+    assert rows == [] and stats["ncaab"]["started"] == 1
+
+
+def test_ncaab_mapped_game_prices_with_mb_series(bp_files):
+    bp_files.files = {"ncaab": _file([_bp_game(away="DUKE", home="UNC", quotes=_quotes(total=(145.5, -110, -110)))])}
+    rows, stats = kb.banked_game_rows(["ncaab"], NOW)
+    assert stats["ncaab"]["source"] == "bettingpros"
+    assert any(t.startswith("KXNCAAMBGAME-") and t.endswith("-UNC") for t in (r["ticker"] for r in rows))
+    assert any(t.startswith("KXNCAAMBTOTAL-") for t in (r["ticker"] for r in rows))
+
+
+def test_slate_rows_round_trip_for_ncaa_via_verbatim_names():
+    ev = [{"home_team": "Miami (OH)", "away_team": "Ohio", "commence_time": _iso(NOW_DT + timedelta(hours=5)),
+           "bookmakers": [{"key": "fanduel", "markets": [
+               {"key": "h2h", "outcomes": [{"name": "Miami (OH)", "price": -170}, {"name": "Ohio", "price": 150}]}]},
+              {"key": "draftkings", "markets": [
+               {"key": "h2h", "outcomes": [{"name": "Miami (OH)", "price": -165}, {"name": "Ohio", "price": 145}]}]}]}]
+    rows, stats = slate_rows(ev, "ncaaf", NOW)
+    assert stats["games_priced"] == 1 and any(r["ticker"].endswith("-MOH") for r in rows)
diff --git a/tests/test_kalshi_rfq.py b/tests/test_kalshi_rfq.py
index ac172ac..5eec265 100644
--- a/tests/test_kalshi_rfq.py
+++ b/tests/test_kalshi_rfq.py
@@ -1190,7 +1190,8 @@ def test_unmapped_reasons_for_game_tickers():
     b.load_rows(rows, NOW)
     assert b.why_unmapped("KXNFLSPREAD-26OCT25BUFKC-KC30") == "no_rung"             # we price that game, not that rung
     assert b.why_unmapped("KXNFLGAME-26NOV01PHIWAS-WAS") == "no_game_line"           # covered league, game not on our slate
-    assert b.why_unmapped("KXNCAAFSPREAD-26OCT31NWORE-ORE10") == "sport_not_covered"
+    assert b.why_unmapped("KXNCAAFSPREAD-26OCT31NWORE-ORE10") == "no_game_line"        # NCAAF covered since 2026-11-10 (BettingPros banker); game not on our slate
+    assert b.why_unmapped("KXNCAAWBGAME-26OCT31LSUNC-NC") == "sport_not_covered"       # women's basketball: no source carries it, stays unpriced
     assert b.why_unmapped("KXEPLGAME-26OCT31AVLFUL-FUL") == "sport_not_covered"
     assert b.why_unmapped("KXBTC15M-26OCT251945-45") == "unknown_series"
     assert b.why_unmapped("KXNFLGAME-26OCT25BUFKC-KC") is None                       # priced
diff --git a/tests/test_ncaaf_banker.py b/tests/test_ncaaf_banker.py
new file mode 100644
index 0000000..3004abe
--- /dev/null
+++ b/tests/test_ncaaf_banker.py
@@ -0,0 +1,68 @@
+"""NCAAF banker parsers (ev.ncaaf_banker): BettingPros offers and Kalshi markets -> BestBook-shaped ladder quotes.
+Market ids (198/199/200) and Kalshi series (KXNCAAFGAME / KXNCAAFSPREAD / KXNCAFTOTAL) probed live 2026-11-10."""
+from __future__ import annotations
+
+from ev import ncaab_banker as bb
+from ev import ncaaf_banker as fb
+
+EVENT = {"away": "OHI", "home": "MOH"}          # Ohio at Miami (OH)
+
+
+def _sel(**kw):
+    return {"participant": None, "selection": "", "active": True, **kw}
+
+
+def _book(bid, cost, line, **kw):
+    return {"id": bid, "lines": [{"cost": cost, "line": line, "active": True, "is_off": False, **kw}]}
+
+
+def test_bp_markets_are_the_ncaaf_catalog_ids():
+    assert fb.BP_MARKETS == {198: "ml", 199: "total", 200: "spread"}
+    assert fb.SPORT == "ncaaf" and fb.OUT_KEY.endswith("ncaaf/game_lines_latest.json")
+
+
+def test_bp_parse_event_conventions_ncaaf_ids():
+    offers = [
+        {"market_id": 198, "player_id": None, "selections": [
+            _sel(participant="OHI", books=[_book(10, 150, 1), _book(0, 140, 1)]),          # consensus (id 0) dropped
+            _sel(participant="MOH", books=[_book(10, -170, 1)])]},
+        {"market_id": 200, "player_id": None, "selections": [
+            _sel(participant="OHI", books=[_book(10, -110, 3.5)]),                          # away +3.5 == home -3.5
+            _sel(participant="MOH", books=[_book(10, -110, -3.5)])]},
+        {"market_id": 199, "player_id": None, "selections": [
+            _sel(selection="over", books=[_book(10, -110, 47.5)]), _sel(selection="under", books=[_book(10, -110, 47.5)])]},
+        {"market_id": 224, "player_id": None, "selections": [                               # an NCAAB id: not an NCAAF market
+            _sel(participant="OHI", books=[_book(10, 500, 1)])]},
+        {"market_id": 435, "player_id": 7, "selections": [_sel(selection="over", books=[_book(10, -110, 200.5)])]},   # a prop: ignored
+    ]
+    qs = {(q["market"], q["line"]): q for q in fb.bp_parse_event(EVENT, offers)}
+    assert qs[("ml", None)] == {"market": "ml", "line": None, "book": "fanduel", "a": 150, "b": -170}
+    assert (qs[("spread", -3.5)]["a"], qs[("spread", -3.5)]["b"]) == (-110, -110)          # HOME handicap, a = away
+    assert (qs[("total", 47.5)]["a"], qs[("total", 47.5)]["b"]) == (-110, -110)            # a = Over
+    assert len(qs) == 3
+
+
+def test_ncaab_parser_is_unchanged_by_the_markets_parameter():
+    offers = [{"market_id": 224, "player_id": None, "selections": [
+        _sel(participant="UNF", books=[_book(10, 530, 1)]), _sel(participant="CBU", books=[_book(10, -780, 1)])]}]
+    ev = {"away": "UNF", "home": "CBU"}
+    assert bb.bp_parse_event(ev, offers) == bb.bp_parse_event(ev, offers, bb.BP_MARKETS)
+    assert fb.bp_parse_event(ev, offers) == []                       # NCAAF ids do not see an NCAAB market
+
+
+def test_kalshi_series_table_uses_the_one_a_total():
+    assert fb.KALSHI_SERIES == {"KXNCAAFGAME": "ml", "KXNCAAFSPREAD": "spread", "KXNCAFTOTAL": "total"}
+
+
+def _m(ticker, yes_ask, no_ask, strike=None):
+    return {"ticker": ticker, "event_ticker": "e", "yes_ask_dollars": yes_ask, "no_ask_dollars": no_ask, "floor_strike": strike}
+
+
+def test_kalshi_event_parsing_ncaaf():
+    meta, ml = fb.kalshi_parse_event("KXNCAAFGAME", "KXNCAAFGAME-26NOV14OHIOMOH", [
+        _m("KXNCAAFGAME-26NOV14OHIOMOH-OHIO", "0.40", "0.62"), _m("KXNCAAFGAME-26NOV14OHIOMOH-MOH", "0.62", "0.40")])
+    assert (meta["away_team"], meta["home_team"]) == ("OHIO", "MOH") and len(ml) == 2
+    _, tot = fb.kalshi_parse_event("KXNCAFTOTAL", "KXNCAFTOTAL-26NOV14OHIOMOH", [
+        _m("KXNCAFTOTAL-26NOV14OHIOMOH-48", "0.50", "0.52", 47.5)])
+    assert tot and tot[0]["market"] == "total" and tot[0]["line"] == 47.5
+    assert fb.mt_date("KXNCAAFGAME-26NOV14OHIOMOH") == "2026-11-14"
```

## Operating facts

- Decision and measurement: Luc, Nov 10, 2026, 11:00 CT: "Wire NCAA via BettingPros (free)", after choosing "Measure both sources first, then decide". Measurement report: ~/workspace/beezy/ncaa-coverage-measurement-2026-11-10.md. Demand (fresh pull Nov 1-10, 2026, repo's own puller; 74,239 combos, 592,257 legs; all 36 four-hour windows hit the page cap, so a sample of 288,000 scanned markets): NCAA = 130,099 legs (22.0% of all legs), in 28.1% of combos. The biggest single family is women's basketball moneyline (KXNCAAWBGAME, ~30k of the NCAA legs); neither source carries women's lines. Zero NCAA player-prop legs exist in the flow. Reachable demand (men's ML/spread/total): 109,908 legs (84.5% of NCAA legs) across ~800 distinct events/week. In 23.8% of ALL combos, main-market NCAA legs are the only coverage blocker.
- Sources measured: ParlayAPI live probe Nov 10, 2026 (18 credits): gate pass NCAAF ML 78.1% / spread 83.5% / total 96.2%; NCAAB ML 88.5% / spread 94.8% / total 94.9% — good data, rejected as the anchor (wrong purchase; Luc chose the free source). BettingPros: already banks NCAAB game lines hourly (/v3 markets 224 ML / 225 total / 226 spread) into Odds/bettingpros_live/ncaab/game_lines_latest.json in the fair book's quote shape; game-day depth 10-16 books, ~100% gate pass where quoted. NCAAF banked nowhere before this PR. BettingPros NCAAF /v3 market ids probed live from the catalog 2026-11-10: {198: ml, 199: total, 200: spread}; ids 209/211/212 are 1H duplicates and are not used.
- Series facts (Kalshi /series listing, probed 2026-11-10): the NCAAF total series ticker is KXNCAFTOTAL (one A); the lazy regex group in _GAME_SERIES therefore parses KXNCAFTOTAL- tickers as league group 'NCAF'. Men's basketball prefix is KXNCAAMB; women's is KXNCAAWB* (a different prefix, deliberately uncovered). The women's code census (311 codes) heavily overlaps the men's code space, which is a further reason the prefix separation matters.
- Census (generated from live data 2026-11-10, shipped in ev/sports/ncaa_teams.py): Kalshi code universe with each code's verbatim school name from Kalshi's own yes_sub_title on open GAME markets. NCAAF: 266 codes, re-verified complete against a fresh pull (zero diffs). NCAAB: 301 codes / 301 names after adding AKR (Akron) and UNCG (UNC Greensboro), found on open men's markets (live blobs TULNAKR and UNCGCOR) that the first census missed; both blobs now parse. Crosswalk (BettingPros code -> Kalshi code) joined only where the two sources' school names agree after normalization, plus documented aliases: NCAAF 258 BP codes mapped (sole unmapped VLB, Virginia-Lynchburg, D2); NCAAB 299 mapped of 345 BP-named (46 unmapped are genuine mismatches / D2-D3). Unmapped games are dropped and counted in the banked conversion, never guessed.
- Ambiguity measurement: with the full census, exactly 4 distinct ambiguous ticker blobs exist in NCAAF (HCUND, MEMORE, MEMOSU, WMUND; 8 ordered pairs) and 10 in NCAAB (HCUCSB, HCUSF, MASSLBSU, MASSLMD, NEVILL, SFAMER, SIUEVAN, UNCAMER, WMUCSB, WMUSF; 20 ordered pairs), from prefix collisions (HC/HCU, ME/MEM, WM/WMU around ND/UND, ORE, OSU, etc.). Every involved code is live-used (verified against live open GAME/SPREAD/TOTAL event blobs). The shipped parse drop sets (NCAAF {ME, ND}; NCAAB {AMER, CSB, EVAN, ILL, MASS, SF}) are minimum sets making every remaining ordered pair split uniquely, verified by exhaustive subset search over involved codes. Measured live cost on the 2026-11-10 slate: NCAAF 4 of 258 open GAME events fail closed (BCND, MEALBY, SMUND, UNHME); NCAAB 7 of 185 (AMERDREX, CSBWIU, EVANMTU, ILLTTU, MASSLMASS, MONTSF, SHSUILL). Every other live event blob resolved to exactly one split under the full census.
- Replay (script and results were run 2026-11-10 evening; scratch outputs lived in /tmp and are not durable — the numbers here and in the PR body are the record; the crawls can be regenerated by re-running the shipped bankers with --out): NCAAF BettingPros crawl completed 2026-11-10 18:26:09 UTC, 12 games, 521 quotes, 0 failed requests. NCAAB crawl completed 2026-11-10 18:34:33 UTC, 128 games (3 on Nov 10, 65 Nov 11, 41 Nov 12, 19 Nov 13), 2,631 quotes. An earlier production banked NCAAB file (fetched 16:37:29Z) was tried first and discarded: at ~2h old only its 3 same-day games fell inside any honest window. Stores built via the shipped store_from_bettingpros_ladders: NCAAF 684 leg tickers, NCAAB 3,088. Corpus: live OPEN all-sports combos created after the snapshot stamps (Kalshi public API, unsigned, mve_filter=only, 25 pages at limit 1000, a capped sample): 18,379 combos, 245,231 legs, 63,256 NCAA legs; 5,362 combos contain at least one NCAA leg. Before (empty store): 0 NCAA legs priced, 0 fully priced combos, by construction (no NCAA snapshot exists in the before world; matches the Nov 3 corpus's 0% NCAA pricing). After: NCAA legs priced 39,878/63,256 = 63.0%; all legs 36,092/245,231 = 14.7%; fully priced combos 161/18,379 = 0.88%. Per-family (HIT_exact + HIT_curve): KXNCAAMBGAME 87.0% (32,392/37,224), KXNCAAFSPREAD 58.6%, KXNCAAFGAME 47.1% (3,427/7,274; misses are no_game_line), KXNCAAMBSPREAD 51.7%, KXNCAAMBTOTAL 45.6%; KXNCAFTOTAL had 0 legs in this corpus (unmeasured, not failed). Women's KXNCAAWBGAME: 0 priced, 8,597 legs all sport_not_covered. Team totals likewise 0 / sport_not_covered. Identical audit results at the replay's 2400s max age and at a 6h window (single-snapshot store). Banked NCAAB file conversion check: 3,099 rows / 110 games priced.
- Tests (runner: the repo venv python -m pytest; repo pytest.ini sets testpaths = tests): targeted 15-file suite set 431 passed, 0 failed. Full tests/ on this branch: 3,643 passed, 49 failed, 9 errors, 7 skipped, 1 deselected (an admin-auth test that fails with ModuleNotFoundError). Full tests/ rerun on clean main 3429be50 (same venv, same deselect): 3,621 passed, 49 failed, 9 errors, 7 skipped, 1 deselected. Identical failure/error counts; failures are environment-class (missing optional modules in this VM's venv); +22 passed on the branch are the new NCAA tests.
- Scope facts: no gate or pricer parameter changed (staleness gate remains 1500s; edge ladder, ROI floor, dispersion, book minimums untouched). GAME_SD additions are interpolation constants, labeled UNVALIDATED in code. BETTINGPROS_MAX_AGE_MIN = 180.0 bounds the banked reader; quote staleness at pricing time is still enforced by the existing gate. Daemon defaults and recorder job config unchanged. The NCAAB deploy script's cadence change (hourly -> */20 Nov-Apr, timeout 600s -> 900s) and the new NCAAF deploy script (jobs ncaaf-bank-bp + ncaaf-bank-kalshi, cron */20 * * 8-12,1 * America/Chicago, timeout 900s, CONFIRM_IMAGE_HAS_NCAAF_BANKER=1 guard, PAUSE/RESUME) are code only; nothing was provisioned.
- Fair warning, repeated from the measurement and the PR body: coverage is not edge. The Nov 3 would-fill estimate (-21.5c/contract, CI [-31.4c, +4.5c]) is untouched by this PR, and Luc's profitability gate for production RFQ setup remains closed until a production shadow tape demonstrates otherwise.
