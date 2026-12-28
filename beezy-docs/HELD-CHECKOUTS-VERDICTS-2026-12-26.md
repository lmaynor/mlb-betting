# Held checkouts: live projects or dead leftovers?

Judgment pass, Dec 26, 2026, at Luc's direction ("You be the judge. Are they live projects?"). The 16 branches the worktree-retirement lane held: 10 with dirty working trees, 6 with local-only commits carrying different content. Nothing on disk was changed by this pass.

## The plain answer

**None of the 16 is a live project. 13 are dead leftovers, 3 are dormant but real, 0 are live.**

Almost everything held is a pre-merge original of work that has since landed in `main` by another route, or work whose governing decision went the other way after the checkout was abandoned. In several cases the proof is exact: the uncommitted file in the checkout is byte-identical to the file now in `main`. The three dormant items are real, unfinished work on items that were paused rather than closed: the BetMGM unders shadow (built, never deployed, its PR still open), the MOD-04 cluster (d) feature-bank follow-on, and the soccer vertical's phase-1 build. Each of those gets an archive recommendation, not a delete-outright one.

One future-dated thread touches this list: the NHL early-market logger checkpoint on Jan 15. It runs on the logger that already landed in `main`, not on the held checkout, so it does not make that checkout live.

Counts: **LIVE 0. DORMANT-BUT-REAL 3** (feat/res17-betmgm-under-shadow, fix/mod04d-slate-features, feat/soccer-vertical-phase1). **DEAD 13.**

## The 10 dirty working trees

### feat/nhl-nfl-signal-allowlist (mlb-betting-allowlist) — DEAD
What it is: the Nov 9-10 measurement work behind the officials signal allowlist (NBA-02). Held content: uncommitted edits to `ev/model_picks.py` and two signal-gate tests, 48 insertions on a Nov 9 base. Evidence: NBA-02's record is a measurement report, not this code; NOV-02's merged wiring (PR #281, Nov 13) is what actually carries the allowlist in production code; and on Nov 15 the PRD-04 ruling removed the officials allowlist scope entirely (fully open). The held diff's governing decision was reversed after the checkout stopped. Disposition: retire outright; the measurement report is the durable record.

### feat/bestbook-derivative-archive (mlb-betting-bestbook-arch) — DEAD
What it is: the Nov 11 BestBook derivative archive work (VND-07 plan, workstream B). Held content: edits to `ev/bestbook_events.py` and `ev/bestbook_game_lines.py` plus an untracked derivative test. Evidence: the untracked test and the game-lines file are byte-identical to the versions now in `main`; only `bestbook_events.py` differs, because `main` moved on after this work landed by another route. VND-07 itself sits in the registry as backlog, which is a plan entry, not a pulse for this checkout. Disposition: retire outright.

### fix/stale-trained-props-gate-test (mlb-betting-clv-banker) — DEAD (strongest call in this pass)
What it is: the checkout where the prop CLV banker was built, under a branch name left over from an earlier fix. Held content: an untracked `ev/prop_clv_banker.py`, its deploy script and test, plus small edits to `nba/config.py` and docs. Evidence: `ev/prop_clv_banker.py` in this checkout is byte-identical to the same file in `main` today, and the registry records BNK-01, the CLV banker, as LIVE since Nov 13, 2026, provisioned and verified banking. The held content is the original draft of a thing that has been running live for six weeks. Disposition: retire outright.

### fix/fluid-cpu-burn (mlb-betting-cpu) — DEAD
What it is: the Vercel Fluid CPU reduction work (OPS-16 / OPS-17). Held content: 25 staged files, the board-page loader, middleware and API-route caching changes, and three new test files, all staged and never committed. Evidence: the board-page loader and the board-loader test are byte-identical to `main`, and the registry records OPS-16 merged Nov 16 (PR #331) and OPS-17 merged Nov 16 (PR #333). This checkout is the staged pre-merge state of work that shipped ten days after its base. Disposition: retire outright.

### feat/learn-system-coverage (mlb-betting-learn) — DEAD
What it is: learn-article coverage and IA wiring for the site (IA chapter). Held content: 17 modified files across learn articles, tools pages, and IA code, plus two untracked articles (closing-line-value-clv.md, odds-boost-ev.md). Evidence: both "untracked" articles exist in `main` today (in later, edited form), and the IA-01 stack the wiring belongs to landed Nov 13. The open IA thread in the registry is IA-03, a per-page design pass, which is different work. The held diff is a superseded pre-landing state. Disposition: retire outright.

### feat/res17-betmgm-under-shadow (mlb-betting-mgm-shadow) — DORMANT-BUT-REAL
What it is: RES-17, forward shadow logging and grading for the BetMGM unders candidate, built Nov 19 under a Neon ruling. Held content: four untracked files, the shadow and grading modules and their tests, complete and self-contained. Evidence: the registry still records RES-17 as BUILT with PR #351 OPEN UNMERGED and deployment flagged, NOT executed; nothing in December's reports touches it. A version of the code also sits in `main` (the grading module byte-identical, the shadow module differing), so the landing state is genuinely ambiguous, which is exactly why this is not a clean dead call: an open PR and an unmade deployment decision are a paused project, not a closed one. Disposition: keep the checkout as is until PR #351 is decided; when it is, reconcile the held copy against `main`'s copy once, then retire.

### feat/nhl-early-market-logger (mlb-betting-nhl-early) — DEAD
What it is: the NHL early-market logger build. Held content: an untracked `nhl/game/early_market.py` and test, plus edits to NHL config, Kalman ratings, and market eval. Evidence: `early_market.py` is byte-identical to the file in `main`; the logger landed. The NHL chapter does carry a future-dated early-market logger checkpoint (Jan 15), but that checkpoint evaluates the landed logger in `main`, not this checkout's leftover edits to the ratings and eval files, which `main` has since moved past. Disposition: retire outright.

### fix/setup-nhl-trained-props (mlb-betting-nhlflag) — DEAD
What it is: a deploy-script fix for the NHL trained-props daily projections job. Held content: uncommitted edits to `deploy/setup_daily_projections_job.sh` and its IAM test, 39 insertions. Evidence: the held version of the script is byte-identical to the script in `main` today. The fix landed; there is nothing left in the checkout that `main` does not already have, character for character. Disposition: retire outright.

### feat/sog-stats-api-backfill (mlb-betting-sog-backfill) — DEAD
What it is: the NHL shots-on-goal stats API backfill script. Held content: two untracked files, `nhl/data/sog_backfill.py` and its test. Evidence: `sog_backfill.py` is byte-identical to the file in `main`. The SOG program is very much alive, but it runs on the landed code in `main` (and its current v2/v5 work lives in other lanes); this checkout's only contents already shipped. Disposition: retire outright.

### feat/waitlist-email-capture (mlb-betting-waitlist) — DEAD
What it is: a waitlist email capture feature for the site: form component, API route, runner, and tests, plus landing-page edits. Held content: the full feature, finished-looking, never committed. Evidence: the waitlist form component and API route are byte-identical to the versions in `main`, so the feature did land by another route; and the site has since moved past the waitlist concept entirely, through gated signup (OPS-120) to open signup (OPS-133, Dec 8). Landed and then superseded. Disposition: retire outright.

## The 6 local-only commits with different content

### feat/arm-s-designation-index (mlb-betting-arm-s-index) — DEAD
What it is: an Arm S (NBA minutes) commit from Nov 12, a grouped designation index in build_cases plus a per-case prediction export, clean tree, never pushed. Evidence: the minutes chapter is closed in the registry: MIN-02 was killed on its grade Nov 13, MIN-01 is the serving reference, and its canonical re-grade ran Nov 13 on the rebuilt frame in `main` (which carries the Arm S test suite). A single unmerged machinery commit from the day before the chapter closed, with no pulse since. Disposition: archive the commit as a tag, then retire; the reference model lives in `main`.

### fix/mod04d-slate-features (mlb-betting-mod04d) — DORMANT-BUT-REAL
What it is: the MOD-04 cluster (d) scoring checkout, with follow-on work: untracked `mod04d/feature_bank.py` and `mod04c/oof_store.py`, edits to both shadow scripts, and .bak copies of those scripts dated Dec 7, 2026. Evidence: MOD-04 is an open, gated program in the registry (clusters a through g under the Nov 24 state-of-the-art design), and the Dec 7 backup files are the only December pulse in any of the 16 checkouts, so someone was still working this code three weeks ago. Against that: neither untracked module exists in `main`, `main`'s cluster (d) bank script has diverged from the held copy, and no dated gate or report in December names the feature bank. Real unfinished work on a live program, currently without an owner or a date. Disposition: archive the held content as a patch under MOD-04 (including the two untracked modules), then retire the checkout; if MOD-04's next round wants the feature bank, it starts from the patch with fresh eyes.

### feat/mod-04-cluster-g (mlb-betting-mod04g) — DEAD
What it is: the MOD-04 cluster (g) combos engine itself (latent minutes plus Gaussian copula, shadow banking, gated at c=0.00), as a single clean local commit from Nov 25. Evidence: the remote branch of the same name is in the merged set, so cluster (g)'s content landed; this checkout is the local original of that landing, differing from the remote tip as a commit object, not as a project. The MOD-04 program continues, but on `main`'s code. Disposition: archive the commit as a tag if the original object is wanted, then retire; nothing here is needed by the program.

### feat/novig-nba-taker-wiring (mlb-betting-nov02) — DEAD
What it is: NOV-02, the Novig NBA taker wiring. Held content: none uncommitted; the local HEAD is a Nov 14 merge of `main` into the branch, and its tree differs from the remote tip. Evidence: the registry is explicit: NOV-02 merged Nov 13, 2026, PR #281, merge commit f7f96796, rebounds and threes only, 256 tests passing. The Novig lanes that are live today (NOV-01 executor, NOV-03 maker study) run on the merged code. This checkout is the wiring branch's own working copy, left behind the day after its merge. Disposition: retire outright.

### fix/restore-ops18-assertion (mlb-betting-ops18fix) — DEAD
What it is: a one-purpose fix from Nov 25 restoring an NHL engine-label assertion from PR #371 that the MOD-04 cluster (e) merge had reverted. Evidence: OPS-18 itself shipped Nov 25 (PR #371 merged, registry records it SHIPPED), the cluster stack it interacted with all landed the same week, and there has been no pulse since. A single-assertion restore whose window closed when the stack settled is a leftover, not a project; if the assertion is still absent in `main`, it is a one-line follow-up under OPS-18, not a reason to keep a checkout. Disposition: archive the commit as a patch, then retire.

### feat/soccer-vertical-phase1 (mlb-betting-soccer) — DORMANT-BUT-REAL
What it is: the soccer vertical's phase-1 build (Nov 3-4): pooled ratings with an Elo fallback, board-first market consensus, three-way board safety, daily-projections wiring, and soccer odds banking, at a "pre-merge pass" commit, plus an untracked PR body file. Evidence: the soccer chapter was never closed. SOC-01 (standalone Dixon-Coles) was killed and SOC-04's bake-off produced no promotion, but SOC-02 (the Kalshi dislocation scanner) sits in the registry as backlog with soccer marked UNVALIDATED, and `main` carries only a partial soccer module, not this full phase-1 build. The vertical is parked, not buried, and this checkout is its most complete artifact. Disposition: archive the content as a tag (and keep the PR body with it), then retire the checkout; if soccer ever un-parks, SOC-02 starts from the tag, not from a stale working tree.

## Summary table

| Branch | Verdict | Disposition |
|---|---|---|
| feat/nhl-nfl-signal-allowlist | DEAD | retire outright |
| feat/bestbook-derivative-archive | DEAD | retire outright |
| fix/stale-trained-props-gate-test | DEAD | retire outright |
| fix/fluid-cpu-burn | DEAD | retire outright |
| feat/learn-system-coverage | DEAD | retire outright |
| feat/res17-betmgm-under-shadow | DORMANT-BUT-REAL | keep until PR #351 is decided |
| feat/nhl-early-market-logger | DEAD | retire outright |
| fix/setup-nhl-trained-props | DEAD | retire outright |
| feat/sog-stats-api-backfill | DEAD | retire outright |
| feat/waitlist-email-capture | DEAD | retire outright |
| feat/arm-s-designation-index | DEAD | archive as tag, retire |
| fix/mod04d-slate-features | DORMANT-BUT-REAL | archive as patch under MOD-04, retire |
| feat/mod-04-cluster-g | DEAD | archive as tag, retire |
| feat/novig-nba-taker-wiring | DEAD | retire outright |
| fix/restore-ops18-assertion | DEAD | archive as patch, retire |
| feat/soccer-vertical-phase1 | DORMANT-BUT-REAL | archive as tag, retire |

Method note: every verdict rests on at least one check beyond the branch name and age: the registry row for the governing work item, a successor search in the live `main` tree (eight of the held files are byte-identical to their `main` counterparts), the held diff or commit itself, and a pulse check across December reports and file dates (only the MOD-04 cluster (d) checkout showed any December activity, Dec 7 backup files).

## Execution addendum, Dec 26, 2026 (Luc's approval, 21:52 CT: "Carry out those dispositions")

Every disposition above was carried out the same night. Before any retirement, each checkout was re-verified against this file's description (branch, HEAD, dirty file list, stash) and each remote branch tip was re-verified against the cleanup inventory: all 16 matched exactly, so nothing was held on stale evidence. Working-tree content of every dirty checkout was preserved as a patch in `~/workspace/beezy/held-checkout-archives/` before its checkout was removed. Remote deletions were verified on fresh listings afterward (all 15 branches confirmed gone; one helper quirk noted: the connector helper crashes reading the empty 204 body of a successful DELETE, after the deletion has already happened, so each deletion was confirmed by a follow-up GET).

**Retired outright (10 DEAD).** Checkout removed (worktree remove for worktrees; standalone clones moved to the recoverable trash, 30-day recovery window), remote branch deleted:
- feat/nhl-nfl-signal-allowlist: worktree removed; patch `feat-nhl-nfl-signal-allowlist-working-tree-2026-12-26.patch` (93 lines); branch deleted.
- feat/bestbook-derivative-archive: clone trashed (trash id 20261227-040428-f6dc9ce3e4b04b6688c70fbb38d3b473); patch `feat-bestbook-derivative-archive-working-tree-2026-12-26.patch` (647 lines); branch deleted.
- fix/stale-trained-props-gate-test: clone trashed (20261227-040429-5068069061574d2086dfc31d08cb40ab); patch `fix-stale-trained-props-gate-test-working-tree-2026-12-26.patch` (1,121 lines); branch deleted.
- fix/fluid-cpu-burn: worktree removed; patch `fix-fluid-cpu-burn-working-tree-2026-12-26.patch` (771 lines, all 25 staged files); branch deleted.
- feat/learn-system-coverage: worktree removed; patch `feat-learn-system-coverage-working-tree-2026-12-26.patch` (1,530 lines; the untracked `node_modules` directory was the only content not captured, a build artifact); branch deleted.
- feat/nhl-early-market-logger: clone trashed (20261227-040429-9cc38a204716496da6efc8ec5bdaeaca); patch `feat-nhl-early-market-logger-working-tree-2026-12-26.patch` (1,309 lines); branch deleted.
- fix/setup-nhl-trained-props: worktree removed; patch `fix-setup-nhl-trained-props-working-tree-2026-12-26.patch` (72 lines); branch deleted.
- feat/sog-stats-api-backfill: worktree removed; patch `feat-sog-stats-api-backfill-working-tree-2026-12-26.patch` (629 lines); branch deleted.
- feat/waitlist-email-capture: worktree removed; patch `feat-waitlist-email-capture-working-tree-2026-12-26.patch` (749 lines; `node_modules` excluded as above); branch deleted.
- feat/novig-nba-taker-wiring: clean tree, nothing to preserve; clone trashed (20261227-040429-d9801ca3dd5a43baac6bcfaa3d0db4fc); branch deleted.

**Archived as a remote tag, then retired (3).** Each archive is a commit created on the remote through the Git Data API whose tree was verified byte-identical to the held local commit's tree (tree SHA equality), tagged `archive/<branch>-2026-12-26`:
- feat/arm-s-designation-index: tag `archive/feat-arm-s-designation-index-2026-12-26` at commit fdd991169b09, tree 76bec01adb85 = local HEAD dd2b52c6's tree exactly; clone trashed (20261227-040429-4fee65ea0f1447ae96cacd8420f0aff2); branch deleted.
- feat/mod-04-cluster-g: tag `archive/feat-mod-04-cluster-g-2026-12-26` at commit 2d702667f51b, tree 3d3b0c2e0a80 = local HEAD 7b15da88's tree exactly; worktree removed; branch deleted.
- feat/soccer-vertical-phase1 (DORMANT): tag `archive/feat-soccer-vertical-phase1-2026-12-26` at commit 98441aaeb513; its tree was verified file-by-file against the local HEAD tree plus the untracked `pr-body.md` kept with it (1,430 files, zero mismatches); worktree removed; branch deleted. If soccer un-parks, SOC-02 starts from this tag.

**Archived as a patch, then retired (2).**
- fix/mod04d-slate-features (DORMANT, MOD-04): patch `fix-mod04d-slate-features-held-content-2026-12-26.patch` (1,193 lines) in `~/workspace/beezy/held-checkout-archives/`, covering both modified shadow scripts, the untracked `mod04d/feature_bank.py` and `mod04c/oof_store.py`, and both Dec 7 .bak scripts; worktree removed; branch deleted.
- fix/restore-ops18-assertion: this file's per-branch wording prescribes a patch, so the commit was archived as `fix-restore-ops18-assertion-commit-2026-12-26.patch` (format-patch of local HEAD 5aad6718) in the same archives folder; as a belt-and-braces extra it also received the tag treatment (`archive/fix-restore-ops18-assertion-2026-12-26` at commit c95596f782c2, tree 934ebec17d55 = local tree exactly); worktree removed; branch deleted.

**Kept untouched (1 DORMANT).**
- feat/res17-betmgm-under-shadow: no retirement, no deletion, no file changes. Verified at the end of the run exactly as found: checkout `mlb-betting-mgm-shadow` still at HEAD 539486397b14 with the same four untracked files, and the remote branch still present at 1d30fb9f3615, awaiting the PR #351 decision.

**Remote branch count:** 258 at the close of this run, reconciled exactly: 287 at the last verified count, minus 14 deleted by the parallel 15-identical clearance lane during the same window (its 15th branch was still in place at this count), minus the 15 deleted here. All four archive tags verified live on the remote.
