# SKIP RECOMMENDATION (no Neon consult pack): MOD-01, phase 1, serve the real models

SKIP CASE. This file is a one-page skip recommendation, not a question pack. Worker recommends; Iggy and Luc decide. No one has been contacted, and nothing here is a ruling.

Date: Dec 27, 2026
Registry: MOD-01 (row title: "phase 1 -- serve the real models (trained artifacts loadable in production; NHL trained serving proven on the live board incl. saves parity with the paper track; EWM demoted to an explicitly labeled per-row fallback)"). Related IDs only as the row names them: PR #369, MOD-04 (the row's neighbours in beezy-ops/model-operationalization-log-2026-11-24.md call it Phase 4 under MOD-01).

## READ FIRST

1. Contradiction, flagged at the top. The registry row (beezy-docs/WORKSTREAMS.md, base 60c00dce) still ends with "OPEN ITEM: lined-saves live parity re-sample on the Nov 25 morning slate" and "Phase 1 status: shipped with that one verification outstanding"; the rollup row (line 42) says "MOD-01 still reads building (Nov 24)". The program log on git records that the re-sample was run Nov 25, 2026 (~12:01-12:20 CT) and came back 14 of 14 agreeing (log section "MOD-01 lined-saves live parity re-sample", and beezy-ops/mod01-lined-saves-parity-2026-11-25.json). The row was never updated and does not cite either file. The row text is stale against the evidence; the open item is closed on the evidence, with the caveat in section 2 (5 rows unmatched).
2. On git: the row, the program log, the parity JSON, the regression test (tests/test_daily_projections_saves_parity.py, 2 tests), the comb skip note (branch beezy-ops/sonnet-comb-mod01, beezy-docs/research_notes/mod01-comb/REPORT.md + INVENTORY.md). Not on git: the GCS board/paper-track files the parity run read (EVSweep/nhl_props/projections_latest.json, archive/2026-11-25.json, NHL/paper_track/snapshots/2026-11-25.jsonl), the deploy artifacts (image digest, execution logs), and any saved Neon ruling file for MOD-01. The row cites no ruling file, and no MOD-01 ruling file was found on git.
3. Quotes below replace the row's typographic dashes with ASCII "--" and "-"; wording and numbers are otherwise verbatim.

## 1. Why no design ruling is needed

MOD-01 is an operationalization row, not a model row. Its deliverables are serving plumbing (trained NHL bundles load and serve), truthful per-row engine labels, and a parity fix. There is no forecasting metric, no variant count, no holdout or vault, and no design fork left to adjudicate. Each design choice it contains was a bug fix with a binary check:
- Labels: per-row engine stamps (nhl_trained_v1 / hierarchical_v1 / hier_v1; empirical_ewm_v2 explicit fallback only), checked by live-board row counts.
- Saves parity: the board had been replacing the trained saves probability with the D1 saves-hardening transform (row text: "+0.06-0.07 vs the paper track on every matched row"); trained saves rows now serve the raw trained price and the hardened price is stamped saves_p_hardened as a record only. Checked by regression test and live parity re-sample.
- Scoping: NBA and NFL XGBoost have "NO banked record", so no serving swap. That is a consequence of the row's own criterion, not an open design call; a banked-record study for them would be a new row's work.

The row's nearest thing to a bar is its title criterion and status text (no numeric bar exists). Quoted: "NHL trained serving proven on the live board incl. saves parity with the paper track" and "DEPLOYED Nov 24, 2026: feeds image built from ee51f49 (digest sha256:aa144b21...), daily-projections job on tag mod01-20261124, execution succeeded, live board verified (NHL payload hierarchical_v1+nhl_trained_v1; 1,156 trained + 530 hierarchical rows, zero EWM-mislabeled; NBA all hier_v1)". Status quoted: "Phase 1 status: shipped with that one verification outstanding."

## 2. Evidence (all labeled live / test as recorded; numbers as the log and JSON state them, not re-run by me)

- Live board verification, Nov 25, 2026 04:52Z compute (live): NHL payload engine hierarchical_v1+nhl_trained_v1; 1,686 rows = 1,156 nhl_trained_v1 + 530 hierarchical_v1, zero empirical_ewm_v2. NBA: all 1,086 rows hier_v1. NFL payload unchanged. 51 trained saves rows carried the new stamps, 0 parity violations, but all 51 were unlined (books had not posted saves lines), so that pass proved labeling only. Source: program log, Phase 1 step log.
- Lined-saves parity re-sample, Nov 25, 2026 ~12:01-12:20 CT (live board vs paper track): 19 lined trained saves rows on the board; 14 matched player+line pairs; 14 of 14 agree (served p_over_model equals saves_p_model_raw exactly; equals paper-track p_model at the board's 4-decimal precision, max abs diff 0.00005); 0 disagreements. saves_p_hardened differed from the served price on all 14, as intended. Source: beezy-ops/mod01-lined-saves-parity-2026-11-25.json.
- Caveat inside that result: 5 lined rows had no paper-track counterpart in that day's snapshot file and are unverified: Bussi (20.5, 0.5603), Hellebuyck (23.5, 0.4488), Wolf (24.5, 0.5014), Ullmark (23.5, 0.4853), Kochetkov (20.5, 0.5627). Unmatched, not disagreeing. The sample is one slate day, n = 14.
- Pre-fix defect (live, board archives Nov 23/24 vs paper track): 0 of 12 matched pairs within 0.0011; served p_over_model about +0.06 to +0.074 high; proj_mean matched the paper-track mu exactly. Source: program log step log.
- Tests (dev): pytest 26 passed on the branch (labels 6, parity 2, hardening 18); adjacent sweep 178 passed, failure set byte-identical to pristine main. PR #369 merged as ee51f49bb8ac31a4ac9f62fcac042d8112bb85a8. Current base still carries the raw-serve path (ev/daily_projections.py stamps saves_p_hardened "for the record and is NOT served").
- Comb (REPORT.md): "SKIP NOTE. No public model family can inform this row; pass on everything seen." 8 repo searches and 1 code search; no model or code borrow. Two process ideas, neither reopening the row: (1) decision-level skew severity (share of lined saves rows whose over/under side or Official tier would flip at the serving threshold; settling test is a join of served to paper-track probability on Nov 25-onward lined rows; closes if flip share is zero); (2) confirm NHL frame builders order by game date, not game_id (one-query check, then close).

## 3. What closing the gate by explicit skip would mean

The gate (beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md): (a) comb or skip note, (b) Neon ruling file, (c) build/grade report, (d) registry row. State of each for MOD-01:
- (a) Satisfied by the comb branch's SKIP NOTE, if the registry row cites it (it does not yet; the row needs a citation).
- (c) Satisfied by the Phase 1 section of the program log plus the parity JSON, if the row cites them (the row cites only the log and three memos, not the JSON).
- (d) Row exists but its status text is stale (section READ FIRST, item 1).
- (b) The one gap. Skipping means the row is recorded as closed with no Neon ruling file, by the explicit reason above: nothing in the row is a design question, so a consult would have no question to put. Note the backfill document defines an explicit skip for the comb half and for dormant lanes; it does not spell out a skip for the Neon half, so extending it to (b) is a decision for Iggy and Luc, not something this note can grant.
- Not closed by a skip, and not a Neon matter: the 5 unmatched saves rows and the optional decision-level flip-share check. Both are data tasks that can run without a ruling.

## 4. Recommendation

Recommend closing MOD-01's Neon gate by explicit skip, on the grounds in section 1, plus a registry-row update (by whoever owns WORKSTREAMS.md, not this worker) that records the Nov 25 parity result and cites the comb skip note and the parity JSON. If Iggy or Luc would rather have the row consulted anyway, the only candidate question that exists is whether 14 matched pairs on one slate (with 5 unmatched) is enough to call "parity proven"; I would put that as a question about the evidence, not a design fork. I am not asking it, because the answer sits inside the framework owners' own bar.

## 5. What is NOT being asked / what I did not check

- Not asked: anything about NBA or NFL XGBoost serving, the saves-hardening design itself (D1), the MOD-04 clusters, or the NHL promotion read. They have their own rows.
- Did not check: whether any served-saves behavior changed after Nov 25 (I read the current code path only by grep); whether any later live slate re-confirmed parity; the GCS source files (not reachable from git); whether a Neon ruling for MOD-01 exists on the desktop in ~/workspace/beezy/argon-rulings/ (none found on git); the 5 unmatched rows' status after Nov 25; the comb's note that the repo's own files surfaced in public code search, which I only relay for Luc.
- Landed-grade table: not applicable (no graded model bar on this row). Nothing is blank because of a missing number; the row has no grade numbers to enter.
