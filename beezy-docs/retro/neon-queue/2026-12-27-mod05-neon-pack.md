# SKIP RECOMMENDATION (not a consult pack): MOD-05 fundamental engine restart, data foundations (NFL timestamped injury archiver)

Date: Dec 27, 2026. Registry: MOD-05 (row title: "fundamental engine restart -- data foundations (Neon RUL-20261129-nfl-fundamental-engine-review Step 1: timestamped injury archiver)"; framework checker status OWED-BOTH per beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md and its Dec 26 addendum). Written by a Sonnet worker for Iggy and Luc to decide. Recommendation only; no Neon contact, no ruling stated or implied.

Recommendation in one line: close MOD-05's Neon half by explicit skip (nothing is left for a design ruling to decide), and close the comb half by citing the comb that already exists. Iggy and Luc decide.

## READ FIRST: what is on git, and what contradicts what

1. On git (branch beezy-ops/sonnet-registry-refresh, my base): the registry row (beezy-docs/WORKSTREAMS.md line 548), the archiver note (beezy-ops/nfl-injury-archiver-note-2026-11-29.md), the archiver code (beezy-ops/nfl-injury-archiver/capture.py and parse.py), and the Neon ruling itself, saved verbatim (beezy-ops/argon-rulings/RUL-20261129-nfl-fundamental-engine-review-verbatim.md). The comb is on git at origin/beezy-ops/sonnet-comb-mod05 (beezy-docs/research_notes/mod05-comb/REPORT.md, INVENTORY.md; commit 8cee7349782eda68284a6005ca9ff14dd4d0bad6).
2. NOT on git: the seed captures (48 raw payloads + 48 sidecars, 2,967 parsed rows, in GCS under NFL/injuries_forward/ and the desktop/VM mirror), any run logs, the crontab, and any Week 13+ capture. So I cannot verify anything the archiver banked after Nov 29.
3. Contradiction inside the evidence (flagged, not averaged): the row says "RECURRING CRON NOT YET CREATED" (Nov 29 text; the cron lines were left "for the parent to create"). Later git text reads as if it runs: beezy-ops/fleet/FLEET.md (built Nov 30) lists "NFL injury archiver" among "cron jobs, not daemons", and the OPS-67 row (Dec 6) reports "the NFL injury archiver totals <0.2 h/wk". Neither proves the cron was created or that Week 13+ captures exist; the Week 13 verification the note prescribes (note, section "Week 13 verification") has no recorded result on git. The row was not updated after Nov 29. Unproven either way.
4. Comb vs item text: the comb's own registry note says it was OWED and that the row should cite it; the row still does not. The comb also says it could not read the archiver note or the ruling ("not on this branch"). Both ARE on git on my base, so its borrow 3 (does the sidecar carry a content hash?) is answerable: capture.py writes a `sha256` per sidecar (capture.py line 68) beside `captured_at_utc`. This is a read of the code, not a run.

## Why no design ruling is needed

- MOD-05 is not a model. It has no probability output, so Brier, log loss, calibration, CLV and every holdout bar in the framework do not apply to it. The row states no bar and no holdout. The only rule it states is the as-of rule: "a row is usable at prediction time T only if captured_at_utc <= T".
- The design was already ruled. The ruling (RUL-20261129, Q3, Step 1, and again in the follow-up's Priority 2) is what ordered the archiver: "Start the free timestamped injury archiver ... log raw reports with timestamps first, structure later," with "immutable UTC timestamps". The row records that this was built to that instruction. A second ruling on the same build would have no open design choice to settle.
- The one open design question the build raised was settled by test, not by judgment: which source gives game-day inactives. Row and note record four candidates tested on Nov 29 (ESPN game-summary injury sections: static 5-per-team headline list, row-identical pre and post inactives; ESPN league report: content-identical 16:21 vs 16:34 UTC pulls, 800 rows, 0 status changes; Sleeper player pool: season roster status, rejected; nfl.com landing page: no embedded lists, rejected) and one that works (ESPN core-API game-day roster, `didNotPlay` flags at T-85m, validated by athlete-id join against the paired league report). These are Nov 29 observations on one early slate, label them dev/observational, not graded.
- The comb found nothing to borrow into the archiver itself (comb REPORT.md headline: "SKIP NOTE for model borrowing"; no public source offers point-in-time NFL injury or inactive snapshots). Its four borrows are optional follow-ups for downstream availability models, not for MOD-05.

## What closing the gate by explicit skip would mean

The framework gate (FRAMEWORK-BACKFILL-2026-12-18.md) wants four artifacts: (a) comb or explicit skip note with a reason, (b) Neon ruling file, (c) build/grade report, (d) registry row. For MOD-05 the proposal is:

- (a) comb: cite the existing comb (beezy-docs/research_notes/mod05-comb/REPORT.md + INVENTORY.md), whose own verdict is a skip note for model borrowing. That is a real comb artifact, so no separate skip note is needed for this half.
- (b) Neon ruling: record an explicit skip with reason "no per-lane design review owed; the design was ruled by RUL-20261129 Step 1 and MOD-05 implements it; the row has no model, bar or holdout". This explicit skip is the decision Iggy and Luc would be taking. It would mean no per-lane Neon review of the archiver is ever run, the existing program-level ruling is the only ruling on file, and the row reads OK in the checker only if the checker accepts a skip note or the cited ruling file (check_framework.py is not on git; unproven how it credits either).
- (c) build/grade report: the archiver note (cited in the row). It is a build note with the seed findings, not a grade report; there is nothing to grade.
- (d) registry row: exists. It would need the two cites added (comb REPORT.md, ruling file). I did not edit WORKSTREAMS.md.

What a skip would NOT close or imply: it does not verify the cron is running or that Week 13+ captures exist; it does not settle whether `didNotPlay` (a superset of the ~7 announced inactives per team: 9-12 per team on Nov 29) is the right label for any downstream model; it says nothing about the downstream NFL fundamental engine, whose Stage 1 retest FAILED every family on the frozen bars (beezy-ops/nfl-engine-stage1-retest-2026-11-29.md; historical 2022-2024 dev, not forward). Those belong to other rows and to a liveness check.

## Evidence (all from git; numbers as the sources state them)

- Seed: Week 12, Nov 29, 2026: 48 raw + 48 sidecars; 2,967 parsed rows (league report 800 x2 pulls; summaries 110 x2; core rosters 1,147). League report composition at capture: 800 entries, 32 teams (Active 588, Out 113, Questionable 54, Injured Reserve 42, Doubtful 3). Early-slate didNotPlay counts at T-85m 8 to 12 per team. Only failures: two expected MNF roster 404s. (archiver note.)
- Why the archive exists: nflverse dropped its injury modification timestamps for 2025-2026, so as-of injury coverage for the current era was 0% (archiver note, opening paragraph; ruling Q1). The comb's public-field check reports no other forward timestamped source (README claims, not verified).
- Code properties read (not run): each pull saved raw plus a sidecar with source, url, captured_at_utc, week, slate, ids, http_status, bytes, sha256; parse.py takes captured_at_utc from the sidecar, never the payload clock.

## What is NOT being asked

No ruling is requested. No question for Neon is proposed. I am not asking anyone to turn the archiver off, change its schedule, or change any downstream model.

## What I did not check

- Whether the recurring cron exists or ran; any GCS content; any capture after Nov 29; check_framework.py behavior (not on git).
- I did not run the archiver code or re-fetch any source; the Nov 29 source tests are the note's claims.
- I did not re-read the 26 KB ruling's later sections beyond the Step 1 and Priority 2 passages cited above.
- The comb's search depth caveats (rate-limited, 7 repos read in depth) stand as that report states them.

## If Iggy or Luc prefer a full pack instead

The only candidate questions I can see are not design questions: (1) is the as-of rule `captured_at_utc <= T` with T = prediction stamp sufficient for the downstream NFL families, and (2) is `didNotPlay` at T-85m an acceptable inactive label. Neither is answerable by Neon from the evidence above without the downstream row's design, so I recommend against writing them as a pack.
