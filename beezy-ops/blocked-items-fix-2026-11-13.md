# Blocked items fix — 2026-11-13

Clears the two flags left by the Nov 13 merge cleanup: the unverified agy-coder wrapper, and the
11 pre-existing Python test failures. Repo: lmaynor/mlb-betting, main @ ada59aa8.

## Item 1 — agy-coder wrapper recreated from spec

The old `~/.local/bin/agy-coder` was never read, diffed, or executed. It was overwritten wholesale
with a fresh implementation of the documented spec (usage `agy-coder <workdir> <model> <prompt>`,
cd into the workdir, `exec agy --dangerously-skip-permissions --model <model> -p <prompt>
--output-format text`, header comment carrying the worktree/diff-review rule and the
never-pass-`--effort` rule).

**Default model change (Luc, Nov 13 ~11:53 CT):** the default is **gemini-3.8-flash-high**, not
claude-sonnet-4-6. The Gemini Flash slot (Hydrogen on High) is the standing beezy coder model;
Claude models run only when explicitly named as the model argument. The header comment states
this, and both the two-argument form and the omitted-third-argument form resolve through one
`DEFAULT_MODEL="gemini-3.8-flash-high"` constant.

Verification (against the new file only):
- `bash -n` syntax check: OK.
- Explicit-model smoke run, `/tmp/agy-smoke`, model gemini-3.8-flash-high, prompt "Reply with the
  single word READY": returned `READY`.
- No-model smoke run (two-argument form, default path): returned `READY`, proving the default
  resolves to gemini-3.8-flash-high and agy answers sanely through the wrapper.
- Final sha256 (post-change): `c5639f63679335942e0b4f7f547c03f8371c3895e67da679e08902e390021d2f`

## Item 2 — The 11 Python test failures: one environment root cause

Reproduced on a clean worktree of main @ ada59aa8 (`~/workspace/mlb-betting-testfix`):
11 failed / 10 passed, exactly the cleanup's counts (6 in tests/test_edge_cockpit.py,
5 in tests/test_nba_inseason_gamelogs.py).

**Root cause (both clusters, single cause): an environment gap, not code, not dates, not
fixtures.** The dev venv `~/workspace/.pra-venv` had drifted from requirements.txt: it carried
**pyarrow 26.0.1** where requirements pins **pyarrow==17.0.0**. pyarrow 26 refuses to import
under the pinned numpy 1.26.4 ("pyarrow requires NumPy 2.0 or newer, found 1.26.4"), so pandas
reported "Missing optional dependency 'pyarrow'" and **every parquet read/write in the process
failed**.

Evidence chain:
- `import pyarrow` in the venv raises that ImportError directly; a one-line `to_parquet`
  reproduces the pandas "Unable to find a usable engine" error.
- With pyarrow 17.0.0 shadowed in via PYTHONPATH (nothing else changed), all 21 tests in the two
  files pass. The tests, the fixtures, and the loaders are correct as written.
- requirements.txt is internally consistent (pandas==2.2.3, numpy==1.26.4, pyarrow==17.0.0) and
  CI installs from the pins, so this failure is local-venv-only.

How one cause produced both clusters' symptoms: the loaders degrade gracefully by design, so a
dead parquet engine looks like missing data rather than an error.
- test_nba_inseason_gamelogs.py: the monkeypatched storage serializes hoopR frames with
  `to_parquet`, which raised inside `read_bytes`; `_hoopr_nba_rows` catches read failures as
  "not mirrored yet" and returns nothing, so the top-up silently vanished (12 rows instead of
  14, last games stuck at the master's 20-point games instead of the new 30-point ones).
- test_edge_cockpit.py: the NFL master key is a .parquet key, so `_load_nfl` got an exception
  instead of data and `recent_form` returned None across the NFL tests; the NBA cockpit test
  failed through the same NBA top-up path.

**Fixes applied, at the correct layers:**
1. **Environment (the actual fix):** `pip install pyarrow==17.0.0` in ~/workspace/.pra-venv,
   restoring the requirements pin (pyarrow 26.0.1 uninstalled; numpy unchanged at 1.26.4).
   After the downgrade, both files pass natively: 21 passed, no shadowing.
2. **Repo (guard against recurrence):** new `tests/test_parquet_engine.py`, a one-test canary
   that round-trips a small DataFrame through parquet. Verified it passes in the repaired venv
   and fails loudly under a simulated broken pyarrow, with pandas' ImportError naming the engine
   problem directly, instead of 11 scattered assertion failures. No production code changed;
   no test assertions were weakened; none of the 11 failing tests needed any edit.

**Second drift found by full-suite verification (same class, also fixed):** with pyarrow
repaired, the full suite ran to completion: 4242 passed, **2 failed**
(`test_book_vig_survival.py::TestQuoteSurvival::test_summarize` and
`test_nba_availability_study.py::test_summarize_and_render_report_gain_versus_v1`). Both fail
with `TypeError: ... got an unexpected keyword argument 'include_groups'`: production code
calls `groupby.apply(..., include_groups=False)`, an API added in pandas 2.2, while the venv
was resolving **pandas 2.1.4** from the system Debian packages instead of the pinned
**pandas==2.2.3**. Same correct-layer fix: `pip install pandas==2.2.3` into the venv (the venv
copy now shadows the system one). The cleanup's targeted 46-file set never included those two
files, which is why this stayed hidden behind the parquet failures.

**Suite verification (final, venv fully on the requirements pins):**
- Target files: 21 passed (was 11 failed / 10 passed).
- The two pandas-drift files plus targets plus canary: 44 passed.
- **Full tests/ suite: 4245 passed, 0 failed** (4244 pre-existing tests + the new canary),
  exit 0, on unmodified main code @ ada59aa8 in worktree ~/workspace/mlb-betting-testfix.

**PR: #257** — https://github.com/lmaynor/mlb-betting/pull/257 (branch
`fix/preexisting-test-failures` from main @ ada59aa8; remote snapshot commit 8e306839).
Contents: only `tests/test_parquet_engine.py` (blob SHA verified identical to the local file,
671cc556). Read-back confirms: open, not draft, base main. The venv repair is environment,
not repo, so it is not in the PR. **Open and unmerged for Luc.**
