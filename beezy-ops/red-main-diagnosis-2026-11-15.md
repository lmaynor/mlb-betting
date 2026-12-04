# Red main diagnosis — Nov 15, 2026

**Verdict: main is red because of exactly one deterministic test failure, introduced by PR #284 (OPS-01, merged Nov 13, 2026). It pre-dates PRs #296, #297, #298, and #299. Nothing in #298 or #299 broke the build.**

## What CI "Build" actually runs

`.github/workflows/build.yml` (identical at b044e99 and at merged main 5d2dd847; it is the only workflow file). Python only, no Jest, no Next build:

1. `pip install -e .` and `pip install pytest==9.1.1` (Python 3.11 on the runner)
2. Syntax check: `python3 -m compileall -q mlb_core/ mlb/ nba/ main.py`
3. Test: `pytest tests/ -v` (the repo-root Python suite)

## Local reproduction on merged main (5d2dd847)

Worktree `~/workspace/mlb-betting-maincheck` at 5d2dd847, run Nov 15, 2026:

- compileall: **passed**
- Full suite: **1 failed, 4,669 passed** (377s)

The one failure:

```
tests/test_bestbook_derivatives.py::test_write_latest_archives_before_the_latest_pointer_and_hides_raw_from_props_file
tests/test_bestbook_derivatives.py:197: AssertionError
  assert order[0].endswith("derivatives_1300.json") and order[-1] == "Odds/bestbook_live/nba/latest.json"
  actual last write: 'Odds/bestbook_live/nba/history/2026-11-02/latest-180000.json'
```

## Cause

The test asserts that `ev/bestbook_events.py` `write_latest()` finishes with the `latest.json` pointer write (archives first, pointer last). PR #284's commit b066cef ("[OPS-01] BestBook token persistence…, publish history") added a `_write_history()` call at the end of `write_latest()` that banks a dated copy at `Odds/bestbook_live/{sport}/history/{day}/latest-{stamp}.json` after the pointer write. #284 updated `tests/test_bestbook_events.py` but not this derivatives test's ordering assertion, so the assertion has failed on every main since.

## Bisect evidence (single test, same command, four commits)

| Commit | Meaning | Result |
|---|---|---|
| c8d1c7bb | main immediately before #284 merged (the #291 merge) | **passed** |
| 9c6710b | PR #284 merge | **failed** |
| 682e5315 | Nov 13 final-batch main | failed |
| 4b5baaad | PR #297 merge (parent line of #298/#299) | failed |
| 5d2dd847 | current merged main (full suite) | failed (only failure in 4,670 tests) |

This is consistent with the identical failure signature reported on the #296, #297, #298, and #299 merge commits: all four sit on top of the Nov 13 main that already carried this failure.

## The tolerated Jest flake is not involved

The computeMiddles timing flake lives in beezy-vip's Jest suite (`tests/odds-screen.test.ts`). The GitHub "Build" workflow does not run Jest at all, so the flake explains none of the red main. No other test failed locally.

## Environment caveats

- Local runs used the org's pinned `~/workspace/.pra-venv` (Python 3.12.3, pytest 9.2.0) instead of CI's Python 3.11 / pytest 9.1.1: a fresh `pip install -e .` could not be completed locally because the egress proxy repeatedly failed on the ~200 MB+ `nvidia_nccl_cu12` wheel pulled in by the project's torch dependency. The failure is a plain write-ordering assertion, reproduced identically at five commits, so the version deltas do not plausibly affect the result.
- Diagnosis only; nothing was fixed. The fix is a one-line decision for whoever takes it: update the test's expected last write to the history key, or move `_write_history()` before the pointer write if pointer-last is a real invariant.

## Correction (Nov 15, 2026, later): the local reproduction missed 8 CI-only failures

The diagnosis above concluded the write-order test was the suite's only failure. That was true of the local run and false of CI. A GitHub Actions log Luc pasted (run on the #301 branch, Python 3.11 / pytest 9.1.1) finished **8 failed / 4,660 passed / 2 skipped**: the three BestBook tests (including the derivatives ordering test this record is about) all PASS in CI, so #301 does its job — but eight pre-existing failures that are invisible locally kept the run red:

- **7 × missing system tool.** `tests/test_nba_injury_provenance.py::test_real_fixture_still_parses_to_the_pinned_columns` and 6 tests in `tests/test_official_report_capture.py` need `pdftotext` (poppler-utils) to parse the official NBA injury-report PDFs. This VM has poppler installed; the workflow never installs it, so on the runner the parser raises `PdfToolMissing` (provenance test) or the capture banks nothing and downstream assertions fail (capture tests).
- **1 × VM-local path.** `tests/test_decisions_prep_n3.py::test_source_docs_are_clean_resolvable_paths` existence-checked every fixture claim's `source_doc`. All 100 claims cite beezy workspace records (`~/workspace/beezy/*.md`, one `~/AGENTS.md`) that live outside the repo by design; `expanduser()` resolves them on this VM and nowhere else.

Why the local reproduction missed them: the local environment is a superset of the runner's (poppler present, the cited workspace docs present), and the earlier diagnosis compared local results across commits rather than local against CI. A local green run cannot prove CI green when tests depend on machine state outside the repo.

Fix (OPS-09): the workflow installs poppler-utils before pytest; the N3 lint now enforces existence only for repo-relative paths and treats workspace-absolute citations as external references (shape-linted only). A sweep for siblings found no other unguarded cases: `pdftotext` is the only external binary the code shells out to, the rotowire evidence test already skips when its VM-local frame is absent, and the claim-packaging tests use VM paths as data, never resolving them. The poppler fix is only proven by the first real CI run after the OPS-09 PR merges.
