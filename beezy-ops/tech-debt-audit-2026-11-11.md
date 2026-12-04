# Technical Debt Audit — lmaynor/mlb-betting

Date: Nov 11, 2026. Reference tree: main @ `3429be50` (~/workspace/mlb-betting-fix). All numbers below were measured in this audit unless marked as cited. Read-only audit: nothing was edited, deleted, or pushed.

## Verdict

**Overall grade: MODERATE, leaning HIGH on the process axis only.**

The codebase itself is healthier than the "AI-generated fragile codebase" pattern that prompted the question: the test suite passes clean, TODO markers are nearly absent, dead code detectable by import analysis is tiny, and the ugliest traps are already documented in comments inside the files that carry them. The debt that has actually accumulated is concentrated in three places: (1) **finished systems that were never switched on or never retired** (the RFQ stack, the Novig shadow system, an Argon-decommissioned NFL engine that is still the serving default), (2) **a deploy layer of 49 hand-written shell scripts with a systemic full-env-replace hazard**, and (3) **process sprawl**: 20 worktrees, 19 local branches, 5 stale remote branches for one PR, and CI that runs the tests but does not gate merges.

Direct answer: yes, there is real debt, roughly **13,000 to 17,000 LOC of built-but-not-live-or-decommissioned code** plus a deploy/process layer that costs attention on every change. No, it is not rotting underneath the live product: the live paths (daily projections, the site) sit on a suite that went 3,687 passed / 0 failed today.

## Top 5 debts, ranked by risk x exposure

### 1. Deploy-layer fragility: full env replaces + dual image names (LIVE FRAGILITY)
- 40 of 49 deploy shell scripts use `gcloud run jobs --set-env-vars` (a full environment replace); only 6 use the merge-safe `--update-env-vars`. A full replace silently drops any env var the script does not know about. This is not hypothetical: it is the mechanism of the Nov 9 NHL_TRAINED_PROPS incident, and PR #211 exists solely to patch one script against it. The other ~39 scripts carry the same latent defect.
- Two production image names (`mlb-betting` service image vs `mlb-betting-feeds` jobs image) with `cloudbuild.yaml` defaulting to the service name: every feeds build requires a manual `_IMAGE` override, and at least one job (`novig-shadow-nfl`) is pinned to a non-`:latest` tag (`:novig-shadow`), so it silently runs stale code unless someone rebuilds its tag by hand.
- Retire cost: convert the job setup scripts to `--update-env-vars` (or a shared env-merge helper) and make the feeds image the explicit default per script. Estimated 1 to 2 days of careful script work plus one verification deploy per job family. No code changes.

### 2. Decommissioned-but-serving NFL legacy engine (LIVE FRAGILITY / DEAD WEIGHT hybrid)
- `ev/daily_projections.py` defaults the NFL board engine to `empirical_ewm_v2` (the legacy EWM engine in `nfl/props/`, 2,795 LOC). The hierarchical engine serves only when `NFL_ENGINE=hierarchical` is set in the environment, which the production job does set, so live boards are hierarchical today. But the code default is the engine Argon ordered decommissioned (Nov 10 packs: legacy engine retires; the Nov 10 vs-market audit killed all four hierarchical stats as well), the NHL board engine of the same `empirical_ewm_v2` family is likewise under a shutdown order while remaining in the serving path, and any fresh job created without the env var silently serves the dead engine.
- Retire cost: flip the default to hierarchical (or fail closed when the env var is absent), then delete `nfl/props/` engine code once Luc ratifies Argon's removal decisions. Estimated 0.5 day for the default flip + tests; the deletion itself is small but gated on Luc's ratification, not effort.

### 3. Built-but-never-live systems (DEAD WEIGHT, highest LOC)
- **RFQ system: 4,873 LOC** (pricer, props, replay, `mlb/execution/kalshi/`, daemon, recorder setup script). The production recorder job and scheduler do not exist in GCP, the production Kalshi secrets do not exist, and `RFQClient` hard-refuses non-demo environments. Scaffolding values sit in its config (bankroll default $1,000; caps derived as percentages of an unmeasured bankroll). This is deliberate optionality under Luc's profitability gate, not an accident, but it is 4.9k LOC that every repo-wide change must not break (its tests are part of the suite).
- **Novig shadow system: 2,893 LOC** (`ev/novig/` 2,238 + `ev/props_exec.py` + setup script). Shadow/paper only, on an image tag that does not track `:latest` (see debt 1).
- **NCAAB banking: 668 LOC** whose own setup script states "Nothing reads these files yet: this is banking only."
- **Small fry:** `soccer/props.py` PHASE2 stub (59 LOC, raises by design), `nba/data/nbadb_inactives.py` (93 LOC, Argon ordered deleted Nov 10; still present, still referenced by one test and a docstring), soccer BTTS rows built on an unverified `{prefix}BTTS-` ticker template in `ev/kalshi_game_legs.py`, and GAME_SD fallback constants in the same file labeled UNVALIDATED in the #213 branch (league-typical standard deviations used when no model payload exists).
- Retire cost: deletion is minutes per item once decided. The cost is the decision, not the work. Keeping the RFQ stack has a real carrying cost (test-suite share, review surface); that is Luc's gate call, already framed as such.

### 4. Process debt: branch and worktree sprawl (PROCESS)
- 20 local worktrees (~1.2 GB total, one of them 851 MB with build artifacts), 19 local branches. Of these, 5 are merged-but-not-deleted, 3 are open-PR branches (#212, #213, soccer-dc local-only), and 5 local branches are superseded or stale duplicates with no PR and no path to one: `feat/anon-traffic-id` (v1, superseded by the merged v2 replacement), `feat/nba-skewed-points-marginal` (v1 of v2), `feat/game-line-harness` (85 behind), `fix/security-audit-confirmed` (85 behind; its content shipped via PR #181), `chore/pr185-drop-results-jsons` (81 behind).
- Remote sprawl is worse: 25+ remote branches including **five branches for the single PR #189** (`feat/nba-skewed-points-marginal`, `-v2`, `docs/nba-skewed-points-verification`, and two more under other names), plus an orphaned `fix/main-test-failures` branch from Nov 5.
- Known textual conflict waiting: PR #212 and PR #213 edit adjacent regions of `ev/kalshi_rfq_pricer.py`; whichever merges second needs a rebase (flagged in both packets Nov 10).
- Retire cost: an hour of branch hygiene (delete merged + superseded, prune worktrees). Zero code risk. The cost of NOT doing it is already visible: two of today's audit measurements were initially taken on stale trees (Nov 7 bases) before the reference tree was pinned.

### 5. Test signal exists but does not gate (PROCESS / LIVE FRAGILITY)
- CI (`.github/workflows/build.yml`) runs the full suite on every PR and main push, and it is usually green (49 of the last 50 runs succeeded). But the one failure (PR #211, Nov 10, Test step) was followed by an APPROVE verdict and the PR sits mergeable: nothing in the repo's rulesets requires a green check (public rulesets list is empty; branch protection could not be read without admin auth, so "no required check" is probable, not proven).
- The suite's own signal is environment-sensitive: full-suite totals measured Nov 10 were 3,621 passed / 49 failed / 9 errors (clean main) and 3,643 / 49 / 9 (PR #213 branch), while today's run on main with the fuller local venv went **3,687 passed / 0 failed / 0 errors in 5m27s**. The Nov 10 failures were missing-module artifacts of the sparse sandbox venv (`nfl.game` state-vector tests and NHL market-scoring tests), not defects on main. Local partial-environment runs therefore cry wolf, which trains exactly the habit of ignoring red.
- Retire cost: pin a canonical test environment (the CI workflow already is one: `pip install -e .` + pytest 9.1.1) and make its check required on main. Estimated 0.5 day including a venv spec for local runs.

## Raw counts (the basis)

### Scale and age
| Measure | Value |
|---|---|
| Total code | 1,120 files, 221,900 LOC |
| Backend Python (mlb/nba/nfl/nhl/soccer/ev/mlb_core + root) | 411 files, 110,753 LOC |
| scripts/ | 52 files, 9,928 LOC |
| tests/ (Python) | 217 files, 45,662 LOC |
| beezy-vip TS/TSX | 347 files, 44,320 LOC |
| discord-bot/ | 44 files, 6,685 LOC |
| deploy/ | 49 shell scripts + notes, 4,552 LOC |
| Test-to-code ratio (Python tests vs backend+scripts) | 0.38 |
| Backend Python modules | 358 |
| Git history on main | 268 commits, all since Oct 26, 2026 (history begins with a bulk import; handoffs/ goes back to May 2026) |
| Docs | 223 tracked .md files; docs/ alone 124 files, 13,258 lines; handoffs/ 66 files, 7,180 lines |

### Largest files (complexity concentration)
Top 20 files hold 12.5% of all code LOC. The concentration risk is real but bounded:

| LOC | File |
|---|---|
| 2,528 | ev/daily_projections.py (the board-serving monolith) |
| 2,224 | main.py (Cloud Run service entrypoint) |
| 2,212 | tweet_drafter.py |
| 1,867 | beezy-vip/lib/articles-static.ts (content, low risk) |
| 1,548 | beezy-vip/app/edge/edge-client.tsx |
| 1,476 | beezy-vip/lib/odds-screen.ts |
| 1,446 | mlb_core/data/auxiliary_features.py |

### Test health
| Measure | Value |
|---|---|
| Full suite on main, Nov 11 (this audit, full venv) | **3,687 passed, 0 failed, 0 errors** (5m27s) |
| Full suite on main, Nov 10 (sparse venv, cited) | 3,621 passed, 49 failed, 9 errors (all sampled failures = missing-module environment artifacts) |
| CI build.yml, last 50 runs | 49 success, 1 failure (PR #211, Test step) |
| CI gates merges? | No required status check found (rulesets empty via public API; branch protection unreadable without admin) |
| TODO/FIXME/HACK/XXX in production code | 7 (mlb 3, mlb_core 1, beezy-vip 3); 21 more inside tests |
| UNVALIDATED markers in code | 82 occurrences across ~20 files (honest labeling, concentrated in ev/ and mlb_core/eval) |

### Dead and dormant inventory
| Item | LOC | State |
|---|---|---|
| RFQ system | 4,873 | Built, tested, never provisioned; client refuses prod |
| Novig shadow system | 2,893 | Shadow only; job pinned to stale image tag |
| NFL legacy engine (nfl/props) | 2,795 | Argon-decommissioned; still the code default |
| NCAAB banking | 668 | Output read by nothing (script says so) |
| Unimported dead modules | 1,046 (8 modules) | No importer anywhere in repo |
| nbadb inactives | 93 | Deletion ordered Nov 10, still present |
| Soccer PHASE2 stub | 59 | Raises by design |
| Unreferenced scripts in scripts/ | 12 of 52 (no mention anywhere in deploy/docs/code/tests) | One-off probes and ops one-shots: kalshi_explore, kalshi_hist_probe, kalshi_ua_probe, parlay_probe, parlay_catalog_probe, parlay_props_capture, bettingpros_scraper, bettingpros_hr_backfill, fix_ops_issues.sh, fix_ops_issues_2.sh, pull_ops_logs.sh, submit_indexnow |
| **Subtotal, quantifiable dead/dormant** | **~13,400** | ~12% of backend Python + scripts |

### Config and deploy surface
| Measure | Value |
|---|---|
| Distinct env vars read by backend | 115 (193 read sites) |
| Deploy scripts using full-replace `--set-env-vars` | 40 of 49 |
| Deploy scripts using merge-safe `--update-env-vars` | 6 |
| Production image names to keep straight | 2 (+1 pinned non-latest tag) |
| Hardcoded serving allowlist | `VALIDATED_MLB_SYSTEMS` (9 systems) in ev/daily_card.py; the Nov 10 audits found no settled-bet measurement behind the "validated" label; Argon's quarantine (empty the set) is decided but unratified |

### Docs vs reality (sampled)
- `ev/daily_card.py` still routes MLB plays through a "validated systems" path whose label the Nov 10 surface audit could not tie to a single settled bet row for any of the nine systems. The code comment stack is otherwise unusually honest (the CONFLUENCE_MIN_SCORE change carries its own Nov 4-9 measurement note inline).
- 21 docs under docs/ use "validated" language; docs/analysis holds 45 dated study files that are point-in-time records (acceptable as an archive, but there is no index separating current doctrine from superseded studies; e.g. the Oct 12 market-making study predates the Nov 10 seat reversal).
- Positive counterweight: the worst traps ARE documented where they bite (setup_daily_projections_job.sh carries the --set-env-vars warning in its own header; cloudbuild.yaml explains the layer-cache history; the recorder script labels its demo variant "a plumbing test only").

## What is NOT debt (for balance)
- Test coverage is genuinely strong: 45,662 LOC of tests, 3,687 tests green on main, test files mirror the modules they cover.
- Dead code by import analysis is 1,046 LOC (0.9% of backend): for a codebase built at this speed, that is low.
- TODO debt is negligible (7 markers in production code).
- The known traps are written down in the files themselves, in RUNBOOKS.md, and in memory; the failure mode is not "nobody knows," it is "the safe path is manual."

## Bottom line for Luc
The fragile-codebase failure mode (tests red and ignored, dead code everywhere, traps undocumented) is mostly NOT what happened here. What happened is the opposite failure: a lot of complete, tested systems were built faster than the decisions to switch them on or off. The debt is a decision backlog wearing a codebase costume: ratify Argon's removals and the NFL/NHL legacy engines and the allowlist quarantine execute in days; decide the RFQ stack's fate and 4,873 LOC either goes live behind your gate or leaves; spend one hour on branch hygiene and half a day on the deploy scripts and the two live-fragility items close. Nothing on this list requires a rewrite, and nothing is compounding silently except the deploy scripts' env-replace hazard, which bites only when a setup script is re-run.
