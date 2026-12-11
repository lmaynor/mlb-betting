# Lane 3 amendment — PR #228 anonymity (Nov 11, 2026)

Luc reversed the identification posture for the RotoWire puller only: anonymous, not declared. Amendment pushed to the same branch (`feat/rotowire-prose-puller`), new head `3ff4a2d8fa523e994f1e98a1120605f32929314e`. PR #228 updated in place. Code and tests only — no run triggered, no live fetch of RotoWire (or anything else) made; the only network calls were the GitHub push and a read-back of the pushed file from the GitHub API.

## What changed (3 files)

New User-Agent, verbatim:

```
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36
```

- `nba/data/rotowire_archive.py`
  - `USER_AGENT` constant: the declared "Beezy Research (beezy.fyi; research@beezy.fyi)" string replaced with the generic Chrome desktop UA above. `HEADERS` is unchanged in shape: `{"User-Agent": USER_AGENT}` and nothing else.
  - Docstring "Politeness / identification" section rewritten as "Politeness": requests carry a generic desktop browser User-Agent and no identifying headers (no login, no cookies, no project or contact tokens). The politeness commitments stay: pacing >= 2.5 s by default, no login, no cookies.
  - Docstring provenance line neutralized: the local `~/workspace/beezy/...` check-file path removed; the reference now reads "a verification check (2026-11-11, corrected version)".
- `tests/test_rotowire_archive.py`
  - `test_user_agent_header_on_every_request` now asserts the headers on every request equal exactly `{"User-Agent": <generic Chrome UA>}` — the exact-dict assertion also proves no other (identifying) headers are sent.
- `tests/fixtures/rotowire_player_page.html`
  - Header comment: the local beezy check-file path removed, replaced with "the 2026-11-11 verification check". Comment only; the parsed fragment is untouched.

Sweep after the edits: zero matches for `beezy`, `research@`, `lmaynor`, or `maynor` across all seven lane files (module, CLI script, test, four fixtures). No functional behavior changed: endpoints, pacing, storage paths, case-set logic, and the `--execute` / `ROTOWIRE_PULL_ENABLED` gates are all untouched. The RSS variant uses the same module-level `HEADERS`, so it carries the generic UA too.

## Tests

- Lane suite: `tests/test_rotowire_archive.py` — **21 passed** (including the updated UA test and the unchanged refusal-path tests).
- Adjacent sanity: `tests/test_nba_injury_bank.py` + `tests/test_nba_espn_injuries.py` — 15 passed; `tests/test_nba_injury_report.py` — 28 passed. No failures anywhere.
- Run with `~/workspace/.pra-venv` python (pytest 9.2.0); the suite is fixture/fake-session only and makes no network calls.

## Remote verification

Read back from GitHub at the new branch head: line 85-87 carry the generic Chrome UA, line 45 opens the rewritten "Politeness:" section, and the remote module contains zero occurrences of "beezy".
