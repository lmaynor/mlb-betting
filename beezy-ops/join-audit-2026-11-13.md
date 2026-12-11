# Join audit: DEC fixtures/builds and the MIN corpus (Nov 13, 2026)

Luc's question: are the data joins behind the new DEC work sound, and is anything falsely failing because of linkage rather than model behavior? Method: deterministic audit only, no Decisions/model calls. Every rate below was recomputed from the source records (repo code as it exists in the prep/build worktrees, the GCS datasets the prep names, the banked raw payloads, the NHL masters, the official NBA injury reports, hoopR boxscores, and the stage-2 NBC corpus), not taken from the prep or build reports.

## Overall answer

**No eval failure from Nov 13 is caused by a join error.** Every join that could be re-run reproduced its published result exactly, in two cases to full record-level identity (N5 capture: 5,353 of 5,353 records; MIN cohort invariance: max outcome difference 3.553e-15 across all 227 pairs). Of the five flagged eval outcomes:

| Eval outcome | Attributable to data linkage? | Actual cause |
|---|---|---|
| DEC-03 clean false-block 44% (bar ≤5%) | **No** | Model strictness on the support question plus evidence packaging: sampled claims' cited evidence exists and matches its pointers in every case checked. The settling evidence for summary claims spans artifacts beyond the cited doc; that is the packaging question already queued for Argon, not a join defect. |
| DEC-05 gate: 0 accepted, quarantine reduction 0% | **Partly, but evidence-availability, not joins** | 285 of 660 labels (43.2%) are milestone-scope, grounded in multi-snapshot sidedness that the route's single-payload input definitionally cannot contain (verified in the route code). The other 375 also failed on scope-confidence calibration even though their scope evidence is in the input; that part is model-side. The fixture's own joins reproduce from raw payloads (below). |
| DEC-06 recall 0.88 vs 0.90 bar | **No** | The capture join reproduces exactly (see surface 4); the three misses sit at noul 0.73–0.79, just under the 0.80 prong. Threshold and announcement composition, not linkage. |
| DEC-02 line-change pp_only leakage 3/59 | **No** | Labels verified against shift charts exactly (surface 5). The leaks are the trio-noul prong firing on trios overlapping the changed PP unit: gate design, as the build report said. |
| DEC-02 N2 false-change rate = null | **Yes: fixture composition** | The one genuine data-side gap. All 200 normals lack a team pair (their `game` object is only `{date, context}`), so the deterministic matcher excludes 200 of 200 and the rate is unmeasurable. The null is the honest report; a printed 0.0 would have been vacuous. Nothing was falsely failed: the matcher matched 50 of 50 disruptions and recall was measured on them. |

Smaller defects found, none of which change an eval verdict: the N1 README's exclusion headline (326) does not match its own itemized breakdown (286); one DEC-02 status item (S154) carries a designation one report version stale; one N3 claim (N3-S008) has an annotation embedded in its source path; the N5 fixture's "23 distinct announced events" is not reproducible under any natural counting definition.

## Surface 1 — DEC-00 N1 ladder-identity fixture (660 labels): SOUND WITH GAPS

Structure verified against the prep report and fixture README: 660 labels; classes unmapped_key 75 / onesided_ladder_rung 285 / twosided_offmain_rung 300; scopes main 75 / alternate 300 / milestone 285; grounding cross_book_consensus 195 / same-book anchor + cross-book 465; 70 events, 14 books, 8 ET days. Internal consistency: 0 violations (label rung equals raw point on all 660; scope-by-class mapping exact; no off-main or milestone label sits at the cross-book main point).

Spot-check: 24 labels (8 per class, seeded sample) re-derived from the raw ParlayAPI payloads in GCS (`source_object` per label):

- The labeled quote exists verbatim in its source payload on **24 of 24** (book, market key, player, point, price, and posted sides all match).
- The leave-own-book-out modal main point reproduces on **22 of 24** under an independent point-presence mode. The two exceptions are consistent with the labels' own documented grounding evidence rather than errors: Ja'Kobi Lane (Bovada, milestone) documents a modal from exactly 3 two-sided books, and exactly 3 are present; the mode ties under point-presence counting because books post ladders. Caleb Williams (Fliff, unmapped) documents a modal from 1 two-sided book with 4-book point corroboration for anytime_td, which the payload confirms; my reconstruction imposed a stricter ≥2-book threshold than the labeling rule.
- Unmapped-key corroboration (unique stat with ≥2 other books at the same point, no rival stat at ≥2) holds on all 8 sampled unmapped labels.

Gap 1 (documentation): the exclusion accounting does not reconcile. The README's itemized exclusions are 10 (unmapped: no unique stat or no main point) + 158 (one-sided rung two-sided in some snapshot) + 77 (one-sided at the main point) + 41 (two-sided with no cross-book reference) = **286**, while the README's summary line and the prep report both state **326**. The missing 40 are not itemized anywhere. The labels themselves are unaffected; the count claim is not reproducible as published.

Gap 2 is the DEC-05 scope question, quantified under surface 8.

## Surface 2 — DEC-00 N2 game-disruption fixture: SOUND WITH GAPS

Disruptions: 50 items (postponed 34, suspended 6, venue_change 4, format_change 4, completed_early 2), matching the prep report; provenance recorded per item (43 retrieved / 7 seeded); every disruption carries a structured team pair and a source URL. Source spot-check (fetched): Marlins @ Mets, 2023-09-28, suspended by rain (TSN) — label suspended ✓; Blue Jays @ Red Sox, 2024-06-26, suspended by rain and resumed Aug 26 (SABR) — suspended ✓; Lions @ Falcons, 2025-08-08, game halted and never finished after the Norris injury (team site) — completed_early ✓; Marlins @ Dodgers and Rays @ Angels, 2023-08-20, Sunday games moved to Saturday doubleheaders for Hurricane Hilary (Sportsnet) — format_change ✓.

The normals gap, confirmed and quantified by running the real gate path (`build_day_slates` + `n2_items_for_batch` from DEC-02's code, not a reimplementation):

- **200 of 200 normals are unmatchable.** Every normal's `game` object contains exactly `{date, context}` (the context is prose like "against the Jazz"); **0 of 200** carry an away/home team pair, so `_teams_and_date` returns None for all of them.
- The gate prep includes exactly the 50 disruptions and excludes all 200 normals with disposition `event_unconfirmed`.
- The eval's null is the honest report: the eval code returns `None` for the false-material-change rate when the matched-normal count is 0, with the reason written into its notes. Reporting 0.0 would have asserted a measured zero over items that were never judged.

The matcher itself is sound: it matched 50 of 50 disruptions. The gap is fixture composition (normals drawn from the NBC/RotoWire player-prose corpus, which has no game linkage), not a matcher or join bug.

## Surface 3 — DEC-00 N3 claim fixture (100 claims): SOUND

Category counts are exact: clean 50, contradicted 22, unsupported 10, stale 9, wrong_scope 9. Provenance structure is clean: the 50 non-clean claims are exactly the 50 carrying `seeded_from` + `mutation` fields; the 50 clean claims carry neither.

Spot-check: 24 claims (8 clean, 6 contradicted, 4 unsupported, 3 stale, 3 wrong_scope):

- Every sampled claim's `source_doc` resolves to a real beezy document and every claim carries an evidence pointer.
- Clean claims: every number in the claim text appears in the cited source document, 8 of 8 claims.
- Seeded claims: every sampled mutation is as described in its `mutation` field. Across all 50 seeded claims, 16 have a numeric mutation detectable as a number absent from the source doc; the other 34 are scope, time, or provenance mutations (including the stale class, which by construction seeds an unmutated true fact as if current), each documented per claim.

One cosmetic defect: N3-S008's `source_doc` is the literal string `~/AGENTS.md (ESPN lineup pull wrong-week trap lesson, 2026-10-18)`. The annotation is embedded in the path, so the literal path does not resolve; the target file exists and does contain the seeded evidence (the 15.99 projection line from the Oct 18 wrong-week incident). Linkage sound in substance, malformed as a path.

## Surface 4 — DEC-00/DEC-06 N5 capture and correction fixture: SOUND

Capture recomputed end to end: the repo's `n5_capture` run over the GCS settled ledger (NHL paper track, Nov 2–12, 2026, 11 day files) against the current games/skater/goalie masters reproduces the published GCS capture **exactly**:

- 5,353 settled records; **5,272 boxscore-matched (98.49%)**; 81 unmatched; **31 corrections detected: 25 saves, 3 assists, 3 points.** All figures identical to the prep report.
- Record-level agreement with the published capture file: **5,353 of 5,353** records agree on identity (game_key, player_id, stat), boxscore value, and correction flag.
- The prep's worked example reproduces: Nov 2 CGY @ SJS, Sherwood assists and points 1 → 0, Misa 0 → 1.

Unmatched residue, characterized (the prep reported the count without characterizing it): **all 81 have a resolved game_id; there are zero game-join failures.** All 81 are players with no boxscore row for that game in the masters, i.e. did-not-dress players whose props were settled pre-game (example: Nick Suzuki accounts for 3 of the 81, for 2026-11-03 WPG @ MTL; Montreal's 18 skaters in the master for that game do not include him). By stat: goals 51, points 15, assists 15. The capture treats these as unmatched rather than zero-filling them, which is the conservative direction: no false corrections and no false confirmations can come out of this residue.

Fixture: 25 items, all `prose_announced = true`, all with source URLs, all with value_before ≠ value_after; leagues NHL 9, NFL 9, NBA 4, MLB 3, as reported. Count-definition note: the prep's "23 distinct announced events" is not reproducible; the items form 24 distinct player-games (Fred Warner carries two stat items from one Elias announcement), 22 distinct team-games, 20 distinct source URLs, 19 distinct (league, date, source) groups. Each item is individually documented; the aggregate event count is soft under every definition tried.

## Surface 5 — DEC-00/DEC-02 N6 morning-skate fixture and capture: SOUND

- Provenance is honestly recorded: `seeded = true` on **241 of 241** items, with `seeded_from` text on each; no item claims retrieval. The prep's "0 retrieved / 241 seeded" is accurate (minor: there is no explicit `retrieved: false` field; provenance rides on the seeded flag and its text).
- Label counts match the prep report: line_shuffle 43, promotion_demotion 130, pp_only_change 59, no_change 9.
- Capture join: all 241 items join to the published capture (282 records, 141 games × 2 teams) on (game_id, team); the items' realized trio sets equal the capture's on **241 of 241**; the items' expected trios equal the prior game's capture realized trios on **241 of 241**, so the seeded-diff chain (prior realized state → current realized state) is exact, with no hindsight leakage in the linkage.
- The ≥120s exact-shared test: every realized trio in every item carries exact trio seconds ≥ 120 (minimum observed 121).
- Independent re-derivation: the repo capture machinery was re-run from the raw GCS shift charts for 4 games (8 team-games, including both Edmonton games below); trio sets **and** exact trio seconds reproduce the published capture on **8 of 8**.
- Sanity anchor reproduced: the realized F1 trio "Connor McDavid + Leon Draisaitl + Vasily Podkolzin" appears in the 2026-11-01 and 2026-11-03 Edmonton items.

One characterization: 4 items labeled no_change carry `rank_order_changed: true` in their detail (the trio sets are identical; their order differs) and `pp_comparable: false`. The label is set-based and the detail field discloses the order change, so this is not an error, but "no_change" should be read as "same trio sets", not "identical lines in identical order".

## Surface 6 — DEC-02 goalie and status fixtures: SOUND WITH ONE STALE FIELD

Goalie (100 items: confirmed_starter 50, unconfirmed 30, late_scratch 20): sample of 24 re-derived from `NHL/goalie_boxscores_master.csv`. On **24 of 24**, the master's starter flag for the item's team-game matches the item's `realized_starter`, and the label is consistent (confirmed and unconfirmed items are the flagged starter; late_scratch items are the non-starter). The join from fixture (date, team, goalie name) to the master is exact.

Status (200 items: scratched_out 100, played 100):

- Join presence: all 200 players appear in the official injury reports for their game date.
- Sample of 24, re-derived against the reports and hoopR boxscores: realized outcomes match on **24 of 24** (played items carry the exact hoopR minutes; scratched items have no boxscore row for a team-game that is present in the boxscores, so the absence is meaningful, as the fixture README claims).
- Decision-time designations reproduce under the repo's own rule (`select_designation` in `nba/minutes_restriction/cases.py`: last report at or before tip − 60 min, tip from hoopR) on **23 of 24**.

The one disagreement: **S154 (Trey Lyles, 2025-03-13, SAC @ GSW)**. The fixture records `designation_at_decision = Questionable`, which is the 19:30 ET report. Tip was 22:00 ET, so the rule's cutoff is 21:00 and the last eligible report is the 20:30 report, which reads **Available**. The item's graded label (played, 22 minutes) is correct, so DEC-02's status eval result is unaffected; the designation context field is one report version stale. Linkage (player, game, report series) is correct; this is a field-derivation slip in one sampled item, and it cannot be ruled out for unsampled items with the same late-upgrade pattern.

DEC-02's known eval behavior (all 100 played items landing in status_uncertain) is the model hedging on resolved prose. Nothing in the fixture's data produces it.

## Surface 7 — MIN corpus and the MIN-02 grade invariance: SOUND (exact)

- Completeness independently reproduced with the repo loader (`prose_loader.load_corpus`) over the merged stage-2 corpus: **386 resolved players, 386 banked, 0 missing, complete = True.** This is the merged ledger's player map against the parsed corpus, the same check the graded run gated on.
- Frame lock: the SHA-256 of `case_frame.parquet` recomputed and equals the locked value in the grade artifact (`86506b8a…ec53`); 5,365 rows.
- Invariance spot-check, run on **all 227 cohort pairs** rather than a sample (cohort rule taken from `graded_run.cohort_mask`, applied independently to the frame and to `predictions_export.csv`): case_id sets identical (227 = 227); **max outcome abs diff 3.553e-15**, equal to the artifact's recorded 3.552713678800501e-15; games_missed mismatches 0; designation mismatches 0. The amended Q4.2 assertion holds exactly as the grade artifact records it.
- Context, outside the graded population: in the wider 2,214-row test population, 6 designation differences and 3 export-only rows exist between the export and the rebuilt frame. Those are the known mirror-vs-rebuilt frame differences that motivated the amendment; they sit outside the cohort and outside the assertion's scope, and do not touch the grade.

## Surface 8 — DEC-05 scope labels: evidence-availability mismatch confirmed, not a join error

The characterization in the build report is correct, and it is now quantified:

- **285 of 660 labels (43.2%)** carry scope = milestone. Per their grounding text, that scope is grounded in the quote being one-sided in **all** sampled snapshots of the event (snapshot counts per label: 1 snapshot for 158 labels, 2 for 81, 19–32 for 46). Sidedness history is the decisive evidence for this class.
- The route's input, verified in `ev/decisions_ladder_adjudicator.py`, is built from a single payload per event (the latest snapshot's entries) plus a deterministic cross-book structure block computed from that same payload (books posting, points union, whether any book posts two-sided). It contains no snapshot history: nothing in the input can distinguish "one-sided in every snapshot" (milestone) from "one-sided in this snapshot" (an alt rung whose other side is absent here).
- Acceptance was 0 of 660 in **every** class, including the 375 labels whose scope evidence (modal main point, two-sided structure) is present in the input. For those, the binding constraint is the model's scope-confidence calibration (P(scope_unknown) median ~0.42–0.52 against the ≤0.10 bar), which is model behavior. The evidence-availability mismatch is specific to the 285 milestone labels, and for 158 of them the temporal evidence is itself thin (a single sampled snapshot), which cuts both ways: their labels rest on the weakest form of the very evidence the route cannot see.

Net: DEC-05's fixture joins are sound (surface 1); its gate failure decomposes into a genuine input-definition gap for 43.2% of labels and model scope calibration for the rest. Canonicalization staying off is the correct state under both.

## Fixes that would close each gap (stated as next builds; none executed)

1. **N2 normals v2 (closes the only unmeasurable eval cell).** Rebuild the 200 normals from game-linked prose: every normal carries a structured away/home team pair and date, drawn from the banked NBC corpus joined to the day's slate by player, team, and date, with the disruption-vocabulary filter kept. Keep the current fixture as v1 with its null documented. Acceptance: the DEC-02 N2 eval reports a numeric false-material-change rate over ≥150 matched normals.
2. **DEC-05 snapshot-history block (Argon packet question 4, now quantified).** Have the ladder banking layer emit, per quote, a sidedness-history summary (snapshots sampled, snapshots one-sided, first/last seen), and extend the adjudicator's input with it; re-run the fixture gate. Alternative: re-scope the gate to stat-only adjudication (stat agreement measured 99.5%) with scope permanently quarantined. Either needs Argon's ruling because it changes the route's input contract.
3. **N1 README errata.** Correct the exclusion accounting: either itemize the missing 40 exclusions or restate the total as the itemized 286, in the fixture README and the prep report. The labeling program was run once and is not in the repo; committing it (or its counts log) would make the next audit able to recount rather than reconcile prose.
4. **N3 pointer lint.** Strip the parenthetical from N3-S008's `source_doc` into a note field, and add a fixture test asserting every claim's `source_doc` resolves to an existing file.
5. **N5 capture residue field.** Emit an `unmatched_reason` on capture records (player_absent_from_boxscore vs game_unresolved), so the 81-row residue is self-describing in the next run; and restate the fixture README's event count with its definition (24 distinct player-games; 19 distinct league/date/source groups).
6. **DEC-02 status fixture regeneration check.** Re-derive every status item's `designation_at_decision` with the repo's `select_designation` (tip − 60) as a build-time assertion; S154 corrects to Available. Same assertion for the goalie fixture's starter flags against the master (already exact on the sample).

## Method and limits

Deterministic checks only; no Decisions or model calls were made. Samples: N1 24 of 660 (8 per class, seeded), N3 24 of 100 (stratified), goalie 24 of 100, status 24 of 200, N2 sources 4 fetched of 50 (all 50 checked structurally), N6 shift-chart re-derivation 8 of 282 team-games with the remaining 241 verified against the published capture, N5 capture and MIN invariance recomputed in full. Masters were read as they stand today (Nov 13); the N5 recomputation agreeing with the published capture on all 5,353 records shows no master drift affected that window. The N1 labeling program itself is not in the repo, so its exclusion total and its per-book main-point extraction could be reconciled only against its published README accounting and the labels' per-entry grounding text, both of which are itemized above where they disagreed.
