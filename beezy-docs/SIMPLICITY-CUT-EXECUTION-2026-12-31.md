# Simplicity cut execution, Dec 31, 2026: copy trees and cloned repos

## Plain language first

The cut is done. Of the fifteen full copies of the codebase the audit found, twelve are gone: three were deleted outright because their exact state was verified on GitHub first, and nine were compressed into a single attic folder before deletion because their state could not be verified as safely stored anywhere else. All nineteen cloned reference repos the audit named were checked one by one; every one was a clean clone sitting exactly on its origin's default branch, so all nineteen were deleted outright. Nothing live was touched. The live S2 arm is still running from its own tree, still armed, and its journal was written two minutes after the cut finished. The arm's rate broker turned out to live inside one of the copy trees, so that tree was excluded and stays until the broker is moved. The in-flight cold-start lane's working copy was likewise excluded.

Measured with the audit's own method, first-party code went from **6,327,475 lines in 31,581 files (1,101,893 branch points)** to **1,716,850 lines in 8,330 files (305,704 branch points)**: about **3.7x fewer lines and 3.6x fewer branches**. Vendored code (the cloned repos and library copies) fell from 2,378,109 lines to 565,861; what remains is library code inside kept directories, not the clone set. Duplicate Python files beyond the first copy fell from 19,538 to 3,444. On disk, `~/workspace/beezy` went from 93,271 MB to 90,957 MB net; the gross removal was about 2.5 GB, partly offset by 290 MB of attic archives and by live data directories growing during the run. A 2 GB test write succeeded immediately after the deletions, so the freed headroom is real, not just a df number.

Two honest caveats. First, the estate measured larger at execution time than in this morning's audit (6.33M lines vs 5.81M) because the cold-start lane had since copied a full tree into its work area; that copy is excluded below and becomes disposable when the lane closes. Second, the two biggest remaining blocks are the two exclusions: the rate broker's tree (about 512k lines) and the cold-start lane's copy (about 514k lines). The remaining first-party total of 1.72M lines is therefore not the end state; it is the end state of this order.

## Safeguards, as executed, in order

1. **Live exclusion, confirmed before any deletion.** systemd is the supervisor of record. `ops-226-runner`, `ops-223-runner`, and `ttl-watchdog` all have WorkingDirectory `/home/hatch/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation`; that checkout is excluded in full, and its runner processes (started before the cut) were still alive and writing afterward. `kalshi-rate-broker` has WorkingDirectory `/home/hatch/workspace/beezy/s2-read-budget-wt` and a live process runs from there: **s2-read-budget-wt is excluded**, even though the audit counted it among the fifteen copies. The unit file's own comment anticipates this coupling. `ops-232-witness` runs from `/home/hatch/workspace/beezy/bestbook-witness-rs` and its supervisor's BIN is `$PROJ/target/release/bestbook-witness-rs` in that same tree, so the live Rust witness is the original crate; the `bestbook-witness-rs-build1` duplicate (audit cut 10) was not part of this order and was left in place, with the BIN check now on record for when it is.
2. **In-flight lane exclusion.** The OPS-226 cold-start lane is working in `~/workspace/beezy/ops226-coldstart` (a live process had it as its working directory, and it holds a full working copy of the wedge-fix build); excluded. Its branch checkouts `~/workspace/mlb-betting-ops226-wedge` (beezy-ops/ops-226-wedge-fix) and `~/workspace/mlb-betting-ops226-funnel` are outside the cut's scope and untouched. The desktop MOD-68/MOD-50 lane works in `mod-68-nba-pace-efficiency-totals`, `mod-50-nba-blocks-thick`, and `desktop-runner`; none is a copy tree and none was touched. No candidate directory had been modified in the three hours before the cut, and no running process held any candidate other than s2-read-budget-wt.
3. **Schedule references.** A grep of all cron definitions and systemd units for candidate paths found exactly two: the rate broker unit (above) and one cron reference to `beezy/rfq-deploy-prep`, which is therefore also excluded (1 MB, left in place).
4. **Per-tree verification.** Each worktree's branch tip was compared against GitHub through the API before deletion (see manifest). Three matched exactly and were removed with `git worktree remove`. One did not: cardfix's branch is not on GitHub at all, so cardfix was archived, not deleted raw. Every non-git copy was archived, never deleted raw.

## What was deleted outright (state verified first)

| Item | Branch / origin | Verified tip |
|---|---|---|
| s2-reconciled-wt (363 MB) | beezy-ops/ops-226-shadow-fix | 0fd016bd, identical on GitHub |
| s2-split-fuzzy-wt (79 MB) | beezy-ops/ops-226-split-fuzzy-policy | 7c2e3483, identical on GitHub |
| ops223-stop-rehearsal-wt (79 MB) | beezy-ops/ops-223-stop-rehearsal | 1522cb18, identical on GitHub |
| wow-dig/clone/repo (79 MB) | github.com/gregoryharper84-ship-it/WOW-Dashboard | 34365460 = origin/main, clean |
| methods2/clones, 9 repos (601 MB) | bigburls50, jar647, bythebarr, JROtto5, anaborne, oddsphereai-sketch, drfobusan-debug, op3x, tmono2130-creator | each clean, HEAD = origin default ref |
| scan-work/clones, 8 repos (81 MB) | TransferSportal, fakeronjan, rbtgorman, conorwalsh99, rameezali-ds, sports-data-hq, guillemustafa-ux, HarryShomer | each clean, HEAD = origin default ref |
| crawl-sports-data-platform/clone (31 MB) | github.com/jacknola/sports-data-platform | 59125bd3 = origin/master, clean |

The branches behind the three deleted worktrees still exist in `~/workspace/mlb-betting-main` and on GitHub; only the working copies are gone.

## What was archived, and why

Archives are single zstd tarballs in `~/workspace/beezy/attic-2026-12-31/` (290 MB total for about 1.38 GB of trees), each recorded in the manifest (`MANIFEST.tsv`, pushed with this report):

- **cardfix-2026-12-15** (650 MB → 160 MB archive): its worktree's branch `beezy-ops/contest-live-card-layout-fixes` (tip 4aa0ceb6) returns 404 on GitHub and the commit itself is unreachable there, so the content exists only here. The branch ref survives in `~/workspace/mlb-betting-sgpcash`; the archive holds the full tree plus the non-git files (verify script, screenshots, logs) that sat beside it.
- **resume-fix-wt** (70 MB → 18 MB): worktree of `beezy/hillclimb-follower/worktree`, branch `ops-232-heartbeat-fix` (tip 077d1556), with one uncommitted entry, an untracked `target/` build directory. Dirty means archived, per the rule.
- **ops122-deploy, ops152-deploy-tree, ops160/163/165/177/179-backend-tree** (about 522 MB → about 129 MB): full monorepo copies that are not git repos at all, so their state cannot be verified against anything. Archived, never deleted raw.
- **23 small `*-deploy` staging dirs** (about 1 MB each): same rule, archived individually.
- **crawl-fantasy-hub** (16 MB → 6 MB): the cloned repo the audit found checked in as a package; on disk it is not a git repo, so a clean-clone state could not be confirmed. Archived.

## What was excluded

- `~/workspace/mlb-betting-mak02-participation` — the live arms' and watchdog's home (systemd WorkingDirectory).
- `~/workspace/beezy/s2-read-budget-wt` — the live Kalshi rate broker's home (systemd WorkingDirectory and a running process's cwd). Deleting it would have killed the broker mid-flight. It stays until the broker is relocated; the unit file will need its WorkingDirectory updated in the same move.
- `~/workspace/beezy/ops226-coldstart` — the in-flight cold-start lane's work area.
- `~/workspace/beezy/rfq-deploy-prep` — referenced by a cron definition.
- `~/workspace/beezy/bestbook-witness-rs` — the live witness (BIN verified). Its `bestbook-witness-rs-build1` duplicate was outside this order (audit cut 10).
- The canonical `~/workspace/mlb-betting-ops183` checkout, `~/workspace/beezy/argon-rulings`, `retro`, and `text-audit` — keepers by the order's own terms.
- `crawl-nst-extracts` and `crawl-rocketgt` were not named in the audit's clone set and are not git clones on disk; left alone as outside this order.

## Proof after the cut

- Re-measured with the audit's inventory script, unchanged: first-party 31,581 files / 6,327,475 LOC / 1,101,893 branches → **8,330 files / 1,716,850 LOC / 305,704 branches**. Vendored 10,601 files / 2,378,109 LOC → 1,548 files / 565,861 LOC. Extra duplicate Python files 19,538 → 3,444 (238 MB → 42 MB of repeated code).
- Headroom: a 2 GB file was written and deleted under `~/workspace/beezy` without error immediately after the cut.
- Live arm: `ops-226-runner`, `ops-223-runner`, `kalshi-rate-broker`, `ops-232-witness`, and `ttl-watchdog` all report active; the S2 runner process never restarted (same pid as before the cut); its journal (`~/workspace/beezy/mak02-participation-s2/journal.sqlite3`, a directory the cut never touched) was written at 19:00:53, two minutes before the check, and its log shows live funnel counters (1,647 RFQs seen in the latest window). Still zero quotes and zero fills, as before: the cut changed the filing system, not the trading.
- The simplicity ratchet checker passes: 0 violations, 0 warnings on its enforced scope.

## Records

- Per-tree manifest: `~/workspace/beezy/attic-2026-12-31/MANIFEST.tsv` (also pushed to the docs branch with this report).
- Execution script and before/after inventories: `~/workspace/beezy/simplicity-audit-work/` (`execute_cut.sh`, `before/`, `after/`).
- The audit file's status line has been updated to point here.
