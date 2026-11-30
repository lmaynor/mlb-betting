# DEC-00 Join-audit cleanup build — 2026-11-13

**Outcome: all five audit fixes are built, tested, and in one PR. The DEC-02 game-event false-change rate is now a measured number: 0.0 over 200 matched normals, with postponement/suspension recall 1.0.**

- PR: [#287 "[DEC-00] Join-audit cleanup: normals v2, designation assertion, errata"](https://github.com/lmaynor/mlb-betting/pull/287), branch `feat/dec00-join-audit-cleanup`, base `feat/decisions-availability` (fixes 1-2 touch files that exist only on the DEC-02 branch; retarget when the DEC stack merges). Verified by read-back: open, 23 changed files, remote head e22d9bd, blob SHA of the corrected status fixture matches the local file. **Not merged.**
- Tests: 210 passed across the decisions suites in the pinned venv (prep n1/n2/n3/n5/n6, availability, availability-fixture, client, evals-common, NBA availability, NHL props availability), plus 47 passed re-running the eval-adjacent files after the live eval regenerated results.

## Fix 1 — N2 normals v2

- What changed: `tests/fixtures/decisions/n2_event_gate/items.jsonl` rebuilt by the new `scripts/build_n2_normals_v2.py`. Every normal now carries `game = {away, home, date, context}` with full team display names and the TRUE game date, plus `player`, `prose_published_date`, and a unique `item_id` (N2N-001..N2N-200). 193 of the 200 v1 normals joined uniquely and kept their original blurb/context; 7 that did not join uniquely (5 no candidate, 2 ambiguous) were replaced by backfills drawn from the same NBC corpus under the v1 selection rules, keeping only draws that join uniquely. Join evidence mix: boxscore slate 140, headline weekday 50, banked official injury reports 10; per-item provenance in `normals_v2_build.json`. The v1 normals are preserved verbatim in `normals_v1.jsonl`; the 50 disruptions are byte-identical, so their cached answers stay valid. A new test (`test_n2_normal_shape_v2`) fails the suite if a normal ever loses its pair again. The stale "not evaluable" notes in `ev/decisions_evals/eval_availability.py` now describe the v2 fixture.
- Measured DEC-02 game-event eval, re-run live (real Decisions calls; the harness raises without an API key; all 200 normal answers are new live output with full probability distributions): **250/250 items matched, 0 unmatched. Material-change false rate 0.0 over 200 matched normals (bar <= 0.01, pass). Postponement/suspension recall 1.0 (bar 1.0, pass).** On the v1 fixture the rate was null by construction. The regenerated `eval_results.json` is in the PR; its `all_bars_passed` stays false only because of the pre-existing N6 compound prong (numbers unchanged: pp-only leakage 0/59, shuffle recall 1.0, false-suspension 0.0). Goalie and status sections pass.

## Fix 2 — DEC-02 status designation assertion

- What changed: new `scripts/derive_status_designations.py` re-derives every status fixture designation from the banked official injury reports with the repo's own `select_designation` (last report at or before tip minus 60 minutes; tip from the hoopR boxscore mirror). Run against source data it exits 1 on any disagreement, and the committed derivation record `status_derivation.jsonl` is pinned to the fixture by the new offline test `tests/test_decisions_availability_fixture.py` (fixture == derivation for all 200; every decision report stamped at or before tip minus 60).
- **S154-class corrections: 9.** S154 (Trey Lyles) Questionable -> Available (20:30 report; tip 22:00 ET; cutoff 21:00), plus S001, S009, S020 Questionable -> Out; S050 Questionable -> Doubtful; S109, S125, S143 Questionable -> Available; S137 Probable -> Available. Each was spot-verified against the raw report timeline: the player's status changed at or before tip minus 60 and the fixture had frozen an earlier report. Designation field only; blurbs and labels unchanged. The 9 items' cached answers were invalidated and re-asked live in the eval run; the status section still passes (scratch recall 1.0, false-scratch 0.0).
- Scope note: the goalie half of the audit's fixture-assertion item is not in this PR; the goalie starter flags rest on the audit's own 24/24 sample verification.

## Fix 3 — N1 README errata

- **Reconciled number: 286** (was stated as 326). The itemized exclusions in the fixture README sum to 286 (unmapped 10 = 9 + 1; one-sided 158 + 77; two-sided 41). The missing 40 are itemized in no prep record; the one-run labeling program was not retained, so no categories were invented. The README now states 286 with an errata note under Counts; labels are unaffected.
- Flag: the prep report `~/workspace/beezy/decisions-fixtures-prep-2026-11-13.md` (line 17) still states 326. It lives outside the repo and was not edited; correct it or annotate it when convenient.

## Fix 4 — N3 source-path lint

- N3-S008's `source_doc` is now the clean path `~/AGENTS.md`; the annotation moved to a new `source_note` field. Exactly one line of claims.jsonl changed. New lint test asserts every claim's `source_doc` is parenthesis-free and resolves to a real file (all 100 claims; 13 distinct paths, all `~/AGENTS.md` or `~/workspace/beezy/*.md`).

## Fix 5 — N5 capture unmatched_reason

- `ev/decisions_prep/n5_capture.py`: `build_capture_record` emits `unmatched_reason` on every record (`game_unresolved` when no game_id resolved, `player_absent_from_boxscore` when the game resolved but no boxscore value came back), and the runner returns both counts. Tests cover the field and both runner branches. All 20 sample records are matched and truthfully carry `"unmatched_reason": null`. CAPTURE.md records the audit characterization: all 81 first-pass unmatched were player-absent (did not dress), zero game-join failures.
- Event count defined: an announced correction event is a distinct (player, game_date) pair. Under that definition the fixture holds **24 events** (Fred Warner's two stat items are one event; Batherson + Stützle are two events sharing one NHLPR post). The README notes the old "23" was reproducible under no mechanical definition the audit tried (24 player-games, 22 team-games, 20 URLs, 19 league/date/source groups).

## Notes for the merge

- WORKSTREAMS.md was not edited, per instructions; the registry update for DEC-00 is the orchestrator's step.
- The eval answer caches in the PR (N2 answers 250, status answers 200) are the live outputs from this run, so a post-merge re-run reproduces these numbers from cache.
