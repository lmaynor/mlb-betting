# Simplicity audit, Dec 31, 2026: the cut plan and the gate

**Status, Dec 31, 2026 (later):** cuts 1 and 2 were executed on Luc's order the same day. Twelve of the fifteen copy trees are gone (three deleted after GitHub tip verification, nine archived to `~/workspace/beezy/attic-2026-12-31/`), and all nineteen named clones were deleted after clean-clone verification. Two copies survive by safeguard, not by choice: `s2-read-budget-wt` is the live rate broker's systemd home, and the cold-start lane's working copy in `ops226-coldstart` was in flight. First-party code re-measured at 1,716,850 LOC / 305,704 branches (from 6,327,475 / 1,101,893 measured just before the cut). Full record: `SIMPLICITY-CUT-EXECUTION-2026-12-31.md`. Cuts 3-10 remain unexecuted.

## Plain language first

The estate is not one codebase. It is one codebase copied about fifteen times, plus a shelf of other people's repos, plus the real thing.

Measured, first-party code (our code, vendored copies of libraries and cloned repos excluded): **5,812,966 lines in 29,173 files, with 1,017,244 branch points.** Of that, **5,014,009 lines (86%) sit in 15 full-copy trees** of the same monorepo (the `*-wt`, `*-tree`, `cardfix-*`, and `ops*-deploy` directories). Python alone has **17,786 duplicate files** beyond the first copy, 216 MB of repeated code. Delete the copies and keep the one canonical tree in git, and the estate falls to about **800,000 lines** before a single function is rewritten. Then the per-system cuts in this plan take the remaining code down a further 2 to 4x in the systems they touch, to roughly **300,000 to 350,000 lines** estate-wide. Total on paper: **about a 17x reduction in lines and about a 14x reduction in branches**, most of it deletion of copies, none of it touching the live arm before its freeze ends.

The typing picture is as bad as the size picture. Of 230,138 Python functions measured, **167,408 (73%) are missing at least one annotation**. There are 17,210 uses of `Any` and 27,751 `dict[...]` boundary types in first-party code. Ruff under the new gate config counts **1,245,483 violations** across 21,508 first-party Python files, including **8,743 functions over the complexity cap of 10**. TypeScript is the one healthy surface: 11 explicit `any` uses in 33,922 lines of beezy-vip.

The five worst abstractions, by name:

1. **The copy-tree workflow itself.** Fifteen full copies of the monorepo (`s2-reconciled-wt`, `s2-read-budget-wt`, `s2-split-fuzzy-wt`, `ops223-stop-rehearsal-wt`, `cardfix-2026-12-15`, `ops122-deploy`, `ops152/160/163/165/177/179-*-tree`, `resume-fix-wt`, and friends), 24,900 files and 5.01M lines, used as a substitute for branches in git. One file, `ev/daily_projections.py` (168 KB), exists in at least 10 trees. This is the abstraction to kill first: a branch is free, a copy is a fork nobody maintains.
2. **The Protocol zoo in `ev/`** (canonical tree: `ev/sports/base.py`, `ev/kalshi_resting.py`, `ev/novig/`, `ev/props`): seven Protocols named `SportAdapter`, `BookSource`, `RestingVenue`, `ComboDiscovery`, `ReferenceProvider`, `MarginalProvider`, `SecondSource`, each defined once, each with **zero subclasses anywhere** and exactly one venue behind it (Kalshi). Seven indirection layers for one implementation each. Plain functions plus one `Venue` discriminated union replace all seven.
3. **`SGPQuoteProvider`** (`mlb/analysis/sgp_proxy_scanner.py`): an ABC with about two implementations, copied into 13 trees, fronting two divergent builder functions (`build_sgp_proxy_candidates`, complexity 168 in ops183 and 163 in the split-fuzzy tree) that are themselves near-copies. One builder, one function, no base class.
4. **`maker_runner.run`** (`ev/novig/maker_runner.py:441`): a single function with measured complexity **193**, the worst first-party hotspot in the estate. The Novig maker's whole state machine is branch soup inside one function. It becomes a state union plus one exhaustive match, with each arm a small function.
5. **The live-nba-model engine generations** (`beezy/live-nba-model/r2/pkg/`): `engine4.py`, `engine5.py`, `climb_engine4.py`, `climb_engine5.py`, `engine_r2_5.py`, five near-copy simulation engines with `simulate*` functions at complexity 120 to 168 each, all kept because nobody could say which one was real. One engine, one `EngineConfig` union, four deletions.

Nothing in this audit rewrites production code. The live OPS-226 arm is under its fixes-only freeze to Jan 17, 2027: its cuts are planned below and sequenced after the freeze, and this lane did not touch its tree.

## How this was measured

- File census: `find` over `~/workspace/beezy/` and `~/workspace/mlb-betting-ops183/` for `.py/.rs/.ts/.tsx/.js`, excluding `node_modules`, `target`, `.git`, `__pycache__`, `.next`. 39,777 files listed; files over 400 KB were counted but not AST-parsed (a handful of generated files).
- Python metrics: stdlib `ast`. LOC = non-blank lines. Branches = `If/For/AsyncFor/While/IfExp` nodes + match cases + extra `BoolOp` operands + comprehension `if`s. Per-function cyclomatic estimate = 1 + in-function branches + except handlers. A function counts as untyped when its return or any argument lacks an annotation.
- Rust: line-regex branch counts (`if`/`for`/`while` + match arms `=>`). TS/JS: line-regex (ternary, `&&`, `||`, `case`). These are stated approximations; the Python numbers, which are 83% of first-party LOC, are exact under the stated method.
- Duplicates: MD5 over every first-party Python file. "Vendored" = paths under `clone/`, `clones/`, `.venv/`, `site-packages/`: 10,601 files and 2,378,109 LOC, counted separately and excluded from first-party totals.
- Working data: `~/workspace/beezy/simplicity-audit-work/` (file list, per-package JSON, ruff counts). Note: this machine restarted mid-audit and wiped `/tmp`; all numbers above were re-measured after the restart.

## Inventory

### Estate totals (first-party, vendored excluded)

| Language | Files | LOC | Branches | Functions | Untyped functions |
|---|---:|---:|---:|---:|---:|
| Python | 21,508 | 4,823,241 | 749,313 | 230,138 | 167,408 (73%) |
| TypeScript/TSX | 7,009 | 875,761 | 159,200 | n/a | 11 explicit `any` (beezy-vip scope) |
| Rust | 64 | 40,137 | 5,730 | n/a | n/a |
| JavaScript | 592 | 73,827 | 103,001 | n/a | n/a |
| **Total** | **29,173** | **5,812,966** | **1,017,244** | | |

Copy trees vs the rest: copy trees hold 24,900 files, 5,014,009 LOC, 855,429 branches, 204,448 functions. Everything else (the canonical monorepo at `~/workspace/mlb-betting-ops183/`, the lane packages under `beezy/`, the Rust crates, the text-audit suite) is 4,273 files, 798,957 LOC, 161,815 branches.

### Biggest packages (LOC)

| Package | Files | LOC | Branches | Note |
|---|---:|---:|---:|---|
| beezy/s2-reconciled-wt | 2,402 | 511,678 | 84,323 | copy tree (live arm's re-arm build) |
| beezy/s2-read-budget-wt | 2,401 | 510,613 | 84,250 | copy tree |
| beezy/ops223-stop-rehearsal-wt | 2,361 | 492,357 | 82,087 | copy tree |
| beezy/s2-split-fuzzy-wt | 2,359 | 491,977 | 82,051 | copy tree |
| beezy/cardfix-2026-12-15 | 2,208 | 430,535 | 74,659 | copy tree |
| beezy/ops122-deploy | 2,206 | 430,357 | 74,633 | copy tree |
| beezy/ops179/177/165/163/160-backend-tree | ~2,160 each | ~419-422k each | ~73k each | 5 copy trees |
| beezy/crawl-fantasy-hub | 770 | 124,338 | 27,496 | a cloned repo checked in as a package |
| beezy/cloud-model-migration | 490 | 116,953 | 19,622 | holds yet another monorepo copy inside |
| mlb-betting-ops183/beezy-vip | 347 | 40,295 | 7,410 | canonical TS app |
| mlb-betting-ops183/tests | 226 | 38,742 | 4,378 | canonical tests |
| beezy/live-sniper-signals | 160 | 38,186 | 6,070 | also copied inside every tree |
| mlb-betting-ops183/mlb | 129 | 31,495 | 4,634 | canonical |
| beezy/live-nba-model | 80 | 30,140 | 4,998 | engine generations, below |
| mlb-betting-ops183/ev | 52+ | 14,853 | 3,824 | canonical quoter/maker package |

There are 388 top-level directories under `beezy/` and 274 measured packages. Most lane directories are one-shot work areas whose code was copied forward into the next tree instead of merged.

### Complexity hotspots (top 25 unique first-party functions, vendored clones excluded)

| Complexity | Function | Location |
|---:|---|---|
| 193 | `run` | ev/novig/maker_runner.py:441 (in every copy tree) |
| 168 | `build_sgp_proxy_candidates` | mlb-betting-ops183/ev/sgp_proxy_builder.py:228 |
| 163 | `build_sgp_proxy_candidates` | s2-split-fuzzy-wt/ev/sgp_proxy_builder.py:228 (divergent copy) |
| 160 | `simulate_r2_5` | beezy/live-nba-model/r2/pkg/engine_r2_5.py:146 |
| 148 | `simulate5_audit` | beezy/live-nba-model/r2/pkg/climb_engine5.py:146 |
| 143 | `simulate5` | beezy/live-nba-model/r2/pkg/engine5.py:146 |
| 141 | `main` | scripts/prophetx_freshness_dryrun.py:225 (in copy trees) |
| 129 | `simulate4_rec` | beezy/live-nba-model/r2/pkg/climb_engine4.py:134 |
| 121 | `main` | beezy/nba-overreaction-scratch/study.py:281 |
| 120 | `build_board` | ev/odds_board.py:313 (in copy trees) |
| 120 | `simulate4` | beezy/live-nba-model/r2/pkg/engine4.py:64 |
| 108 | `main` | beezy/fuzzy-odds-analysis/journal_stage.py:35 |
| 104 | `build` | beezy/first-basket-model-build-2026-12-07/features.py:84 |
| 103 | `main` | scripts/prophetx_paper_clock.py:304 (in copy trees) |

The gate cap is 10. Ruff's C901 counts **8,743 functions** over it estate-wide.

### Abstraction census

7,393 distinct class names in the Python estate; 4,829 are defined exactly once and never subclassed (most are fine as data holders; the named layers below are not). Every framework-style abstraction found in first-party code, with its real implementation count:

| Abstraction | Kind | Definitions (canonical / all copies) | Implementations | Verdict |
|---|---|---:|---:|---|
| `SportAdapter` | Protocol | 1 / 14 | 1 sport set, structural only, 0 subclasses | Die: plain functions |
| `BookSource` | Protocol | 1 / 11 | 1 venue (Kalshi), 0 subclasses | Die |
| `RestingVenue` | Protocol | 1 / 11 | 1, 0 subclasses | Die |
| `ComboDiscovery` | Protocol | 1 / 11 | 1, 0 subclasses | Die |
| `ReferenceProvider` | Protocol | 1 / 11 | 1, 0 subclasses | Die |
| `MarginalProvider` | Protocol | 1 / 11 | 1, 0 subclasses | Die |
| `SecondSource` | Protocol | 1 / 11 | 1, 0 subclasses | Die |
| `SGPQuoteProvider` | ABC | 1 / 13 | ~2 per copy | Die: one function |
| Copy-tree "branching" | workflow | 15 trees | n/a | Die: git branches |
| Engine generations (live-nba-model) | duplication | 5 engines | 1 live at a time | Die: 4 of 5 |
| Shadow/desk lane copies (`mak02-participation-s2-shadow*`) | duplication | 6+ dirs | 1 lane | Die: config flag |
| Funnel accounting layers (S2 arm) | layering | intake v1 + v2 + reconciled + funnel-fix variants across trees | 1 live | Post-freeze: one intake, one journal writer, one accounting read |
| Gate framework (text-audit checks) | framework | 8 checkers + common.py | 8 real users | **Keep.** Small, stdlib-only, every checker has real call sites. This is what a justified framework looks like. |
| Config layering | config | per-tree `props_config.py`, `cloudbuild.yaml`, per-lane env files | 1 consumer each | Collapse to one typed config per package (pydantic at the boundary) |

Vendored abstractions in cloned repos (BaseAgent, BaseSkillAdapter with 22 subclasses, the wow-engine Protocol set) are other people's code: not ours to simplify, ours to stop storing. They leave the estate with the clone trees.

## The cut plan

Ranked by risk to live lanes (ascending), then cut size (descending). "Ready" means non-live and executable on Luc's go. OPS-226 items are plan-only until the freeze ends Jan 17, 2027.

| # | Cut | Before | After (projected) | Risk | Status |
|---|---|---:|---:|---|---|
| 1 | Delete vendored clone trees from the code estate (`wow-dig`, `methods2/clones`, `scan-work/clones`, `crawl-*` clone dirs, `crawl-fantasy-hub`): move any still-referenced repo to a single `references/` attic outside the estate or delete outright | 2,378,109 vendored LOC + 124,338 LOC | ~0 in the estate | None: not imported by live code (verify per tree before deleting) | Ready |
| 2 | Delete stale copy trees; keep git as the only source. Keep exactly: the canonical `mlb-betting-ops183` checkout and **the one tree the live arm runs from** (parent to confirm which; `s2-reconciled-wt` is the re-arm build's tree and is NOT deleted until the arm's home is confirmed). Everything else becomes a branch or a tag in `lmaynor/mlb-betting` | 5,014,009 LOC, 855,429 branches, 24,900 files | ~490,000 LOC (one tree's worth, itself then replaced by the canonical checkout) | Low once the live tree is named; the trees are copies, git holds the history | Ready pending Luc naming the live tree |
| 3 | live-nba-model: collapse 5 engine generations into 1 engine + `EngineConfig` union; `simulate*` cx 120-168 becomes a typed state step + exhaustive match | 30,140 LOC, 4,998 branches | ~8,000 LOC, ~1,400 branches | Low: research code, no live consumer | Ready |
| 4 | SGP: one `sgp_proxy_builder` (kill the divergent copy), delete `SGPQuoteProvider` ABC, provider becomes a plain function returning a typed union | ~13 copy-defs + 2 builders, cx 168/163 | 1 builder, cx target <= 40 total across small functions | Low: shadow pricing only | Ready |
| 5 | `ev/` Protocol zoo: delete 7 Protocols, replace with plain functions + one `Venue` union (`Kalshi` today; a second venue earns its variant when it exists, not before) | 7 layers across ev/sports, ev/kalshi_resting, ev/novig, nhl/props | 0 layers; call sites unchanged in shape | Medium: Novig lane is paper-only, but `ev/` also feeds the desk | Ready (paper/desk side) |
| 6 | `maker_runner.run` (cx 193): split into a `MakerState` discriminated union + one exhaustive `match` + small arm functions, `assert_never` on the default | 1 function, cx 193 | ~12 functions, each cx <= 10 | Medium: paper lane, graded by its existing tests | Ready |
| 7 | Shadow/desk copies: `mak02-participation-s2-shadow`, `-expA`, `-expB`, `-fix`, `-fix-run1`, `-rerun` become one package with a `mode` union | 6+ dirs | 1 package | Low | Ready |
| 8 | Canonical monorepo remainder (mlb, nba, nfl, nhl, beezy-vip, tests): per-package passes under the gate: annotate or delete dead functions (73% untyped estate-wide is mostly dead copy weight; in the canonical tree the untyped share is the first thing the ratchet burns down), collapse per-sport near-duplicate modules into one module + sport union where the four sport packages repeat the same shape | ~250,000 LOC canonical | ~120,000-150,000 LOC | Medium: contains contest and desk code; package-by-package, tests first | Sequenced |
| 9 | **OPS-226 arm (POST-FREEZE, plan only):** one intake (kill v1/v2/reconciled/funnel-fix variant layering across trees), one journal writer, funnel accounting as one function over a `Decision` union with one exhaustive match; the Rust front-end keeps one intake of record (already the design). Exact before/after to be measured on the arm's tree at freeze end; the arm's share of one copy tree is the quoter + intake + journal slice of `ev/` and `beezy-ops/` | arm slice of ~490k-LOC tree | target 2-4x on the arm's own modules | **Live: do not touch before Jan 17, 2027** | Planned, frozen |
| 10 | Rust crates: `bestbook-witness-rs-build1` is a second copy of `bestbook-witness-rs` (10,697 vs 10,720 LOC, near-identical): delete one. tape-scanner/tape-readback/rfq-ingress/cbb-closes stay, under the clippy gate | 40,137 LOC, 64 files | ~29,000 LOC | Low: witness is live-adjacent; delete only the duplicate, verify the supervisor's BIN path first (standing rule) | Ready with the BIN check |

Projected totals after cuts 1-8 and 10: first-party LOC 5,812,966 → **~300,000-350,000**; branches 1,017,244 → **~70,000**. The honest shape of that number: ~86% is deleting copies (cuts 1-2), and the remaining code still gets its 2-4x per system (cuts 3-8: 798,957 non-copy LOC → ~300k is 2.7x).

## The gate

Configs, ready to commit, in `~/workspace/beezy/simplicity-gate/`:

- `pyproject.toml`: ruff with a broad select (E, W, F, I, UP, B, A, C4, C90, SIM, RET, PLR0911/0912/0913/0915/2004, ANN, ARG, PTH, ERA, FBT, PERF, RUF, TCH, TRY, EM, G, N, S, BLE) and an **empty ignore list**, mccabe max-complexity 10, pylint budgets (max-branches 12, max-returns 6, max-args 5, max-statements 50); plus **mypy `strict = true`**. Mypy over pyright, one checker only: its strict flag is a single switch, its error codes are stable and greppable so the ratchet can count by code, and it needs no Node toolchain. AI-lint practice as of this audit (ruff as the single linter/formatter, C901 + PLR budget rules as the point of the exercise, RUF100 so unused `noqa` is itself an error, coded `# type: ignore[code]` only, `#[expect]` over `#[allow]` in Rust) is folded into the configs.
- `rust-lints.toml` + `clippy.toml`: clippy `all` + `pedantic` at deny, nursery at warn, and restriction lints one by one (never as a group): `wildcard_enum_match_arm` deny (a wildcard arm hiding a variant is a defect), `wildcard_imports`, `unwrap_used`, `expect_used`, `panic`, `todo`, `unimplemented`, `dbg_macro` deny; complexity budgets in clippy.toml. Suppressions use `#[expect(...)]` with a reason.
- `tsconfig.strict.json` + `eslint.snippet.mjs`: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noFallthroughCasesInSwitch`; typescript-eslint `switch-exhaustiveness-check` at error, `no-explicit-any` at error, TS enums banned in favor of discriminated unions.

### The ratchet

`~/workspace/beezy/text-audit/checks/check_simplicity_ratchet.py` + `simplicity_baseline.json`, in the existing checker style (`run(config) -> result dict`, registered the same way as the other checks). The baseline holds the measured counts below; the checker recomputes the enforced scope with the audit's own AST method plus a ruff run, and **any metric above baseline is a violation; any metric below is a warning telling you to lower the baseline in the same change**. The baseline can only move down. Proof it measures what it names: on its first run the checker **failed on its own addition** (the checker file itself added 1 file, 159 LOC, 42 branches, 34 ruff violations to its scope); the baseline was then struck with the checker included, and the second run passes clean. Enforced scope today: `beezy/text-audit/checks` + `mlb-betting-ops183/ev` (65 files). It grows package by package as cuts land; estate-wide numbers are recorded as reference.

### Baseline (measured Dec 31, 2026, with the gate configs above)

| Metric | Scope | Count |
|---|---|---:|
| Ruff violations, all codes | 21,508 first-party py files | **1,245,483** (200 distinct codes) |
| Ruff: ANN001 missing arg annotation | estate | 168,928 |
| Ruff: ANN201 missing return annotation | estate | 101,139 |
| Ruff: C901 complexity > 10 | estate | 8,743 functions |
| Ruff: PLR0912 / PLR0913 / PLR0915 over-budget | estate | 5,458 / 8,101 / 5,404 |
| Ruff: S101 assert used | estate | 200,113 (mostly tests/scripts; first ratchet target is scoping, not heroics) |
| AST: untyped functions | estate | 167,408 of 230,138 (73%) |
| AST: `Any` mentions / `dict[...]` boundaries | estate | 17,210 / 27,751 |
| mypy strict errors | text-audit/checks (10 files) | **106** (no-untyped-call 59, no-untyped-def 36, var-annotated 11) |
| Clippy pedantic + restriction picks | tape-scanner-rs (1,643 LOC) | **149** warnings (map_unwrap_or 28, format_push_string 27, unwrap_used 7, ...) |
| Rust wildcard arms `_ =>` | 5 first-party crates' src/ | 77 |
| TS explicit `any` | beezy-vip (33,922 LOC) | 11 |
| Enforced-scope AST (ratchet) | checks + ev (65 files, 15,763 LOC) | branches 4,028; untyped 451 of 773; cx>10: 123; ruff 4,480 |

Full ruff counts by code are in the baseline JSON and in `~/workspace/beezy/simplicity-audit-work/ruff_counts.json`.

## What needs Luc

1. **Name the live arm's tree.** Cut 2 deletes every copy tree except the canonical checkout and the one tree OPS-226 runs from. `s2-reconciled-wt` is the re-arm build's tree; the wedge-fix deploy may have moved the arm. No tree is deleted until the arm's home is confirmed, and the Rust witness duplicate (cut 10) needs the supervisor BIN check for the same reason.
2. **Clone trees: delete or attic?** Cut 1 assumes delete-after-verify. If any cloned repo is still a live reference (the comb sources), say which and it goes to the attic instead.
3. Everything else in the plan is inside standing authority for non-live code, sequenced by the ratchet: a package joins the enforced scope only when its cut lands, and the baseline only moves down.
