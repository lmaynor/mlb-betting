# Decisions-API prep: fixtures, schemas, pre-filters, input capture

Date: Nov 13, 2026. Scope: the non-API prep Argon ordered in the Decisions-API expansion ruling (sequencing 3(b) and 3(c)). No route implementations were built; Builds #1–#4 and the adopted routes' live code still wait for Luc's go. No Cloud Run jobs or schedulers were provisioned. Everything below was verified by running the tests, not taken from builder reports: the combined suite is 119 tests, all passing, offline (the repo conftest blocks network).

All five PRs are open and UNMERGED, based on main @ ada59aa8. Each PR carries the shared package file `ev/decisions_prep/__init__.py` with identical content, so they merge in any order without conflict on that file.

| PR | Workstream | Branch |
|----|-----------|--------|
| #258 | N1 ladder market-identity | feat/decisions-prep-n1 |
| #262 | N2 game-disruption event gate | feat/decisions-prep-n2 |
| #259 | N3 claim auditor | feat/decisions-prep-n3 |
| #264 | N5 correction sentinel + capture | feat/decisions-prep-n5 |
| #266 | N6 morning-skate line verifier + capture | feat/decisions-prep-n6 |

## F1 + F7-N1 — Ladder market-identity fixture and pre-filter (PR #258)

- Target: ≥500 hand-labeled ambiguous ladder labels. Delivered: **660 labels. Target met, no padding.** Ungroundable candidates were excluded and counted (326), not forced in. [Errata, Nov 13, 2026: reconciliation in the join-audit cleanup found 286 itemized exclusions; the remaining 40 were never itemized in any prep record. See join-audit-cleanup-2026-11-13.md.]
- Source: the banked ladder sink (ParlayAPI payloads, Oct 4 – Nov 12, 2026), census of 737 payloads across 70 events, 8 ET days, 14 books.
- Label derivation: labels come from deterministic ground truth, never from the extractor's own resolution of the same entry. Unmapped-key stats require a unique stat quoted by ≥2 other books at the same player and point; ladder scope follows the leave-own-book-out modal main point from ≥2 other two-sided books. Classes: unmapped_key 75, onesided_ladder_rung 285, twosided_offmain_rung 300. Grounding: cross-book consensus 195, same-book main anchor + cross-book consensus 465.
- Findings that shaped the fixture: only two unmapped keys exist in the whole banked window (pinnacle `player_touchdown_passes`, fliff `player_passing_interceptions`) and zero `*_alternate` keys are banked; all ladders ride inside plain main keys. No milestone text ("50+ …") exists anywhere in the corpus; milestone semantics are structural (one-sided `Yes`-named rungs with no Under in any snapshot). The README states this instead of pretending the textual class exists.
- Code: `ev/decisions_prep/n1_ladder_identity.py` — strict rung/side parser, deterministic rung resolver, ambiguity pre-filter (coherence check: 660/660 fixture entries are selected by it), Decisions question pack in the merged client's envelope style, and the adjudicate gate: accept iff deterministic rung matches exactly, the choice stat matches the parser candidate, and noul ≥ 0.95 with P(unknown) ≤ 0.10; missing probabilities fail closed. 51 tests.

## F2 + F7-N2 — Game-disruption fixture and event gate (PR #262)

- Target: ≥50 disruption items + 200 normal blurbs. Delivered: **50 disruption items, every one source-backed (43 retrieved / 7 seeded), plus 200 `no_change` normals.** Classes: postponed 34, suspended 6, venue_change 4, format_change 4, completed_early 2. Leagues: MLB 29, NBA 11, NHL 5, NFL 5.
- Normals were drawn programmatically from the banked NBC/RotoWire corpus (NBA-only, ≤3 per player, disruption vocabulary filtered out).
- Shortfalls, stated in the README: completed_early has only 2 examples; no NBA or NHL suspensions were found; 2 venue_change items are relocation context rather than a game-day venue swap.
- Code: `ev/decisions_prep/n2_event_gate.py` — deterministic matcher, question pack, gate per the ruling: witness/off iff noul ≥ 0.75 OR P(no_change) < 0.30 with a concrete class named. 20 tests.

## F3 + F7-N3 — Research-claim fixture and auditor (PR #259)

- Target: 100 claims across the four failure classes plus clean controls. Delivered: **exactly 100 claims drawn from real beezy documents**: clean 50, contradicted 22, unsupported 10, stale 9, wrong_scope 9.
- Seeding is documented per claim: planted flaws carry `seeded_from` and `mutation` fields. Real incidents from our own audit history are seeded, including the Hydrogen/Opus mapping error, the SGP fake linemates, the ia.ts authorship question, and D12's deleted consumer.
- Code: `ev/decisions_prep/n3_claim_auditor.py` — numeric extractor, manifest checker, 4-question noul pack, gate at the ruling's thresholds. 20 tests.
- Known limits: stale and wrong_scope sit at 9 each, so per-class error bars are wide; some stale claims grade as flaws only against post-cleanup evidence.

## F4 + F7-N5 — Correction reconstruction set, sentinel, and capture (PR #264)

- Target: ≥25 documented league stat corrections. Delivered: **25 correction items from 23 distinct announced events** (NHL 9, NFL 9, NBA 4, MLB 3). The 25-over-23 is disclosed, not padded into 25 fake events. `prose_announced` is true for all 25 because unannounced corrections leave no retrievable source; that recall risk is stated in the README.
- Code: `ev/decisions_prep/n5_correction_sentinel.py` — matcher fails closed on ambiguity; question pack (noul correction_occurred, noul no_correction, choice correction_kind); gate quarantines iff P(correction) ≥ 0.80 OR P(no_correction) < 0.25; missing probabilities quarantine as an abstention; the 48-hour reinstate rule is a pure function.
- F6 capture first pass (code: `n5_capture.py`): over the NHL paper-track settled ledger, Nov 2–12: **5,353 records, 5,272 boxscore-matched, 81 unmatched, 31 corrections detected** (25 saves, 3 assists, 3 points). Worked example: Nov 2 CGY@SJS, an assist and point moved from Sherwood to Misa. Dataset: `gs://concrete-crow-445205-m4-mlb-data/DecisionsPrep/n5_capture/capture_2026-11-13.jsonl`; a 20-record sample (8 corrections) is committed in the fixture. Cadence and format are documented in the fixture's CAPTURE.md so it can be scheduled later.
- Limits: the prose leg is empty for NHL (no banked source exists); the production tracker DB is Cloud SQL and unreachable from here, and the local mirrors are dev stubs, so the tracker adapter is implemented and tested but yielded 0 on the first pass.

## F5 + F6-N6 + F7-N6 — Morning-skate fixture, line verifier, and capture (PR #266)

- Target: ≥100 NHL morning-skate items including explicit pp_only_change items and ≥25 5v5 line shuffles. Delivered: **241 items: line_shuffle 43 (target met), promotion_demotion 130, pp_only_change 59, no_change 9.**
- Honest shortfall on sourcing: **0 retrieved / 241 seeded.** No banked NHL morning-skate prose exists, and RotoWire's NHL lineups page serves only today and tomorrow (historical dates redirect), so real blurbs could not be grounded. Items were instead seeded strictly from verified deterministic diffs (prior banked team-game realized state vs current-game realized state), and every label was verified against realized shift charts at ≥120 seconds of exact shared 5v5 time, the single-game analogue of the lines.py thresholds. Sanity anchor: the capture reproduces Edmonton F1 as McDavid + Draisaitl + Podkolzin.
- Code: `ev/decisions_prep/n6_line_verifier.py` — question pack; gate suspends iff P(shuffle) ≥ 0.80 OR P(promotion_demotion) ≥ 0.80 OR trio noul < 0.80. pp_only_change NEVER suspends; that invariant is tested. 17 tests.
- F6 capture (`n6_capture.py`): **282 records (141 banked games × 2 teams, Mar 28, 2024 – Nov 12, 2026)** at `gs://concrete-crow-445205-m4-mlb-data/DecisionsPrep/n6_capture/capture_2026-11-13.jsonl`. Decision context is the prior banked realized state plus the strictly-pre-game dated lines artifact (present on 22 records), so there is no hindsight leakage.

## What this unblocks, and what still waits

- The fixture gates Argon set for N1 (500 labels), N2, N3, N5, and N6 can now be run the moment Luc authorizes the route builds. N1's 500-label gate has its fixture; N6 stays shadow-only until the SGP lines artifact lands, per the ruling.
- Still Luc's call: Builds #1–#4 and the adopted routes' live code, and scheduling the two capture jobs (code and first-pass datasets exist; cadence documented).
