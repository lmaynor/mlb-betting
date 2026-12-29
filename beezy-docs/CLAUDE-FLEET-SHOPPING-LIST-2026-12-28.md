# Claude Fleet Shopping List, Dec 28, 2026

Purpose: spend the remaining expiring Claude credit (about 70% of usage left as of Dec 28, 2026, about 6 PM CT) on verified owed work. Each item below is self-contained and paste-ready: copy one item into one Claude Code worker on the Mac, and the worker has everything it needs.

## Standing fleet contract (applies to every item)

- One branch per item, named in the item. All work lands on that branch in lmaynor/mlb-betting. Nothing else is branched, and no other branch is touched.
- The report file named in the item is the deliverable. Code, manifests, and notes are supporting material; the report is what gets read.
- Stop and flag on a contradicted premise. If the item's stated facts turn out wrong (a file is missing, a number does not match, a ruling says something different), the worker stops, writes what it found into the report, and does not improvise a new task.
- Workers never merge, never deploy, never delete, never contact anyone, and never print a secret. No exceptions, no "while I was in there" extras.
- Registry edits, where an item calls for one, touch only the row or rows the item names. Every other row stays byte-identical.
- Verification is part of the item, not a follow-up. An item is not done until its verification step has run and its result is in the report.

## How to run the waves

Items inside one wave are independent and can run in parallel. Waves are ordered by value, not by dependency, except where an item says otherwise. If credit runs short, finish Wave A first, then B, then C, then D.

---

# WAVE A: Rescue and repair

## Item A1: Off-git artifact rescue sweep

**Scope.** Inventory every MOD, OPS, and RES lane whose PREREG.md, BUILD-REPORT.md, decision.tsv, scorecards, or ruling files exist only on the VM or desktop paths named in its registry row, and commit the ones reachable from the Mac checkout to git under their lane directories. Known examples: mod-pra-refinement (PREREG.md, BUILD-REPORT.md, JOINT-SCOPING.md, decision.tsv), the MOD-37 lane files, nfl-qb-anchor, nba-game-lines-ot-mixture (including hillclimb_step_manifest.json and vault_game_ids.json), MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md, MOD-65-PREREG-CORRECTION-2026-12-19.md, RUL-20261207-live-models-consult.md, and MOD37-GENERATOR-SIDE-2026-12-07.md. This discharges the [PENDING GIT COMMIT] tags the Dec 28 rulings recorded. Documents and source only: no tapes, no data files, no journals, no secrets. If a file contains anything that looks like a credential, stop and flag it in the report instead of committing it.

**Git route.** Branch: beezy-ops/sonnet-fleet-a1-artifact-rescue. Lane files land under their lane directories on that branch. Report: beezy-docs/fleet-2026-12-28/A1-ARTIFACT-RESCUE-REPORT.md, a manifest with one row per lane: files found and committed, files still missing, and the path searched for each missing file.

**Verification.** For every committed file, read it back from the branch through the GitHub API and compare the blob hash to the local file. The manifest's committed count must equal the number of verified read-backs.

**Definition of done.** The manifest is on the branch, every reachable lane file is committed and read-back verified, and every still-missing file is listed with the exact paths searched. Nothing merged.

## Item A2: Possessions-bank repair or pre-flight validation

**Scope.** Two parts. Part 1: repair the known possessions-bank labeling defects: 3 OT-opening possessions mislabeled start_period = 4, and 1 dead-ball OT-opening free throw inside the first period-5 start score. If a safe at-source repair is not possible from the Mac checkout, build instead the deterministic pre-flight period-boundary validation the Dec 28 MOD-39 ruling made mandatory before MOD-68 runs or any MOD-65 refit: a check that fails loudly on any period-boundary inconsistency before a reconstruction reads the bank. Part 2: answer, with evidence, whether the trunk-forward-extension report's line "rejects still exactly 4" refers to the same 4 games. Cite the games and the report text either way; if the evidence cannot settle it, say so plainly.

**Git route.** Branch: beezy-ops/sonnet-fleet-a2-bank-repair. Report: beezy-docs/fleet-2026-12-28/A2-BANK-REPAIR-REPORT.md.

**Verification.** The repair or the validation runs against the bank and the report shows its output: either the 4 defects corrected with before and after records, or the validator flagging exactly the known defects on the unrepaired bank and passing on a repaired sample. The Part 2 answer quotes the trunk-forward-extension text it rests on.

**Definition of done.** One of the two Part 1 outcomes is built and verified (repair, or validator proven against the known defects), and Part 2 is answered with cited evidence or an explicit "cannot be settled from available evidence" with the reason. No downstream lane is run.

## Item A3: MOD-29 rim artifact commit and cross-check

**Scope.** Commit RIM-EXPOSURE-REPORT.md and rim_kill_ledger_row.json to git and cross-check them, including the rim IQR >= 0.16 floor. This has been owed since the Dec 28 MOD-29 ruling, and MOD-29's 0.14 owner-overridden shadow status depends on the cross-check holding. The cross-check: the numbers in the report and the ledger row agree with each other, the IQR floor is stated and tested against the banked values, and any disagreement is reported, not reconciled silently.

**Git route.** Branch: beezy-ops/sonnet-fleet-a3-mod29-rim-commit. Artifacts land under the MOD-29 lane directory. Report: beezy-docs/fleet-2026-12-28/A3-MOD29-RIM-REPORT.md.

**Verification.** Read both artifacts back from the branch and compare blob hashes. Recompute the IQR figure from the ledger data and compare it to the report's stated value.

**Definition of done.** Both artifacts are on the branch and verified, the cross-check result (holds or fails, with numbers) is in the report, and the report states plainly whether the 0.14 shadow status keeps its evidentiary basis. No registry edit and no status change in this item; a failing cross-check is flagged for the parent, not fixed here.

## Item A4: MOD-04 pointer note

**Scope.** Registry edit only, MOD-04 row only. The Dec 28 MOD-30 ruling recorded the MOD-30 supersession on the MOD-30 row; the matching pointer note on the MOD-04 row itself is still owed. Add a dated note to the MOD-04 row stating that the MOD-04 blocked-shots cluster (a) head is superseded by MOD-30 as the sole NHL blocked-shots lane of record, citing the MOD-30 ruling file (beezy-docs/argon-rulings/2026-12-28-mod30-nhl-blocks-v2-NEON-RULING.md). Nothing else on the row changes; no other row is touched.

**Git route.** Branch: beezy-ops/sonnet-fleet-a4-mod04-pointer. The registry file is beezy-docs/WORKSTREAMS.md on the docs branch lineage; the worker commits the one-row edit on its branch. Report: beezy-docs/fleet-2026-12-28/A4-MOD04-POINTER-REPORT.md, containing the full-file diff summary.

**Verification.** Full-file diff of WORKSTREAMS.md against the branch base shows exactly one line changed (the MOD-04 row). check_registry.py passes if runnable in the checkout; if not runnable, the report says so and the one-line diff is the evidence.

**Definition of done.** The MOD-04 row carries the pointer note, the diff proves no other row moved, and the report is on the branch. Nothing merged.

## Item A5: MOD-65 and MOD-68 vault wording update

**Scope.** Registry edit only, MOD-65 and MOD-68 rows only. Replace any "wholly untouched" vault wording on those two rows with the mandatory post-audit wording from the Dec 28 MOD-39 ruling, verbatim: "UNGRADED / PARTIALLY EXPOSED FINAL VAULT (1,314 games, 2025-10-21 to 2026-06-13): zero vault games graded; however, vault-inclusive aggregates leaked into hypothesis selection: the 4.72% OT rate, five T1 full-holdout baseline statistics, and the 269-game archive OT denominator were all computed on a dev-plus-vault frame. All MOD-39 fitted parameters and keep-bar inputs were fit-only or dev-only, so the verdict and fitted parameters do not change; the vault was not graded, but it must not be described as wholly untouched." Where a row's existing sentence structure needs a lead-in, add a dated note carrying the wording instead of rewriting history silently, and keep the original wording visible in a kept-as-detail clause. No other row is touched.

**Git route.** Branch: beezy-ops/sonnet-fleet-a5-vault-wording. Report: beezy-docs/fleet-2026-12-28/A5-VAULT-WORDING-REPORT.md, with the before and after text of each row.

**Verification.** Full-file diff shows only the MOD-65 and MOD-68 rows changed. A grep of the two rows for "wholly untouched" returns nothing outside a kept-as-detail quote.

**Definition of done.** Both rows carry the mandatory wording, the diff is limited to those two rows, and the report is on the branch. Nothing merged.

---

# WAVE B: Audits that unblock rulings and promotions

## Item B1: DUCK-02 / OPS-38 missingness audit

**Scope.** Audit the upstream missingness behind the 16.8% priced-frame defect the Dec 28 MOD-15 ruling escalated. The MOD-15 ruling made this audit a prerequisite before MOD-50, any live blocks promotion, any live steals promotion, or MOD-49 deployment. Scope per that ruling: establish which priced-frame rows are missing, from which source, in what pattern (by date, book, market, and line band), and whether the missingness is random or structured. Counted misses, not impressions: every claim in the report carries a numerator and a denominator.

**Git route.** Branch: beezy-ops/sonnet-fleet-b1-duck02-missingness. Report: beezy-docs/fleet-2026-12-28/B1-DUCK02-MISSINGNESS-REPORT.md.

**Verification.** The report's headline counts are reproducible from the banked frames it names: a second pass over the same frames returns the same miss counts per stratum. The report names the exact frames and date ranges used.

**Definition of done.** The report states the missingness pattern with counts per stratum, names the upstream cause if the evidence supports one (or says the cause is not identifiable from the banks), and closes with a per-lane verdict: what this audit clears or still blocks for MOD-50, blocks promotion, steals promotion, and MOD-49. No code changes, no re-grades.

## Item B2: MOD-17 leak-provenance check

**Scope.** Determine whether MOD-17 (mod-ddtd-v1) was graded on the leaked box-score pool that MOD-36 invalidated. MOD-17 was built on MOD-03e draws; the Dec 28 MOD-36 ruling (Q2) flagged it for a leak-provenance check on its own row. The check: trace which pool definition fed MOD-17's grades (box-score appeared pool or pregame pool), from the lane's own artifacts and code, and state what happens to MOD-17's recorded verdicts under each answer. Evidence only; no re-grade in this item.

**Git route.** Branch: beezy-ops/sonnet-fleet-b2-mod17-leak. Report: beezy-docs/fleet-2026-12-28/B2-MOD17-LEAK-REPORT.md.

**Verification.** The report cites the exact files and lines that establish the pool definition (or states that the artifacts cannot establish it, naming what is missing). Any pool claim is backed by a quoted definition, not by inference from results.

**Definition of done.** The report answers one of three ways, with evidence: graded on the leaked pool, graded on a clean pool, or not determinable from available artifacts (with the missing artifacts named). If the answer is "leaked", the report lists which MOD-17 numbers are affected. No registry edit in this item.

## Item B3: MOD-31 serving-table provenance audit

**Scope.** Establish a single NHL assists lane of record. The Dec 28 MOD-31 ruling (Q3) found three candidate weights in play: 0.22 (MOD-31's blend c*), 0.06 (the serving table's board-engine figure), and 0.34 (MOD-02 trained rows), across MOD-31, MOD-04, and MOD-02. The audit: for each serving surface that carries an NHL assists weight, name the lane it actually reads, the weight it carries, and where that value comes from in code or config. The Dec 28 shadow cohort's results may not be credited to MOD-31 until this audit lands; the audit says which lane they belong to if the evidence allows.

**Git route.** Branch: beezy-ops/sonnet-fleet-b3-mod31-provenance. Report: beezy-docs/fleet-2026-12-28/B3-MOD31-PROVENANCE-REPORT.md.

**Verification.** Every weight claim is tied to a file and line in the repo or a named config, quoted in the report. Surfaces that cannot be traced are listed as untraced, not assumed.

**Definition of done.** The report names one lane of record with the evidence, lists every serving surface and the weight it actually carries, and states whether the Dec 28 shadow cohort is creditable to MOD-31. No weight is changed anywhere; wiring decisions stay with the parent and Luc.

## Item B4: MOD-35 ECE function audit and p_v2 provenance

**Scope.** Two parts, both owed by the Dec 28 MOD-35 ruling before the Feb 28, 2027 read. Part 1: verify the forward ECE implementation against beezy-ops/mod48-ece-function-fix, using the locked v5 Section 6.4 definition (10 equal-frequency bins, count-weighted). Show the implementation produces the locked definition's value on a worked example computed both ways. Part 2: document which v2 fit populates p_v2 in the prospective bank: the n = 141,855 fit or the n = 141,963 fit, with the evidence (file, hash, or banked metadata) that settles it.

**Git route.** Branch: beezy-ops/sonnet-fleet-b4-mod35-ece. Report: beezy-docs/fleet-2026-12-28/B4-MOD35-ECE-REPORT.md.

**Verification.** The worked example: one banked slate scored by the current implementation and by an independent implementation of the locked definition; the two values agree to the precision the report states, or the difference is shown and explained.

**Definition of done.** Part 1 concludes match or mismatch with numbers, and Part 2 names the p_v2 fit with settling evidence (or states the evidence does not exist and what would create it). No code is changed; a mismatch is flagged, not fixed, in this item.

## Item B5: MOD-39 side-finding dev-only recompute

**Scope.** Recompute the T1 totals side finding strictly dev-only, as the Dec 28 MOD-39 ruling (Q4) requires before the finding is cited as binding: T1 total log loss and w_blend on the 1,143 covered dev games only (no vault-inclusive frame), plus the missingness profile of the 172 uncovered dev games (dates and teams). The recorded finding to test: total LL 0.729 versus ln 2 = 0.6931, w_blend = 0.00. Report the dev-only numbers beside the recorded ones, whatever they show.

**Git route.** Branch: beezy-ops/sonnet-fleet-b5-mod39-recompute. Report: beezy-docs/fleet-2026-12-28/B5-MOD39-RECOMPUTE-REPORT.md.

**Verification.** The recompute runs from the banked dev frame the report names, with n stated per number (covered games, covered rows). A rerun returns identical values.

**Definition of done.** The report carries the dev-only LL and w_blend with their n, the 172-game missingness profile, and a plain verdict: the 0.729 finding stands as dev-only, changes, or cannot be reproduced from the banks (with the reason). No registry edit in this item.

## Item B6: Gate-proofing sweep, the 8 unproven gates

**Scope.** The gate-integrity audit left 8 gates unproven; the map is at beezy-docs/gate-audit-map/README.md. For each of the 8: prove the gate measures what it names, on traced evidence (one real case run through the gate, with inputs, the gate's computation, and the output shown), or report it unprovable with the specific reason (missing trace data, dead code path, definition not recoverable). Standing rule: a gate that cannot be proven with a traced case is reported unproven, never assumed fine.

**Git route.** Branch: beezy-ops/sonnet-fleet-b6-gate-proofing. Report: beezy-docs/fleet-2026-12-28/B6-GATE-PROOFING-REPORT.md, one section per gate.

**Verification.** Each "proven" verdict includes the traced case in enough detail to rerun it: input identifiers, timestamps, and the gate's numeric output. A second worker following the section should reach the same verdict.

**Definition of done.** All 8 gates carry a verdict (proven, or unprovable with reason), each backed by its traced case or its named blocker. No gate code is changed in this item; corrupt findings are flagged for the parent.

## Item B7: PRA serving-weight audit input

**Scope.** Produce the audit note the Dec 28 MOD-36 ruling (Q2) calls for: ev/daily_projections.py still carries pra c = 0.06 in repo code, against the Dec 27 exact-strike ruling addendum holding combo weights at 0 until MOD-03's joint model earns weight back, and MOD-36's ruling that PRA has not earned any non-zero weight. The note states: the repo value and its location, the deployed value if it can be checked from the Mac checkout or the repo's deploy config (or "not checkable from here" with the reason), and exactly what a cleanup to 0.00 would change (files, surfaces, downstream readers). Audit input only.

**Git route.** Branch: beezy-ops/sonnet-fleet-b7-pra-weight-audit. Report: beezy-docs/fleet-2026-12-28/B7-PRA-WEIGHT-AUDIT.md.

**Verification.** The repo value is quoted from the file at a named commit. Every downstream reader listed is found by search, not by memory; the search terms are in the report.

**Definition of done.** The note is complete enough for Luc to authorize or decline the cleanup in one read. No serving change, no code change, no deploy: the cleanup itself is Luc-authorized only and is not part of this item.

---

# WAVE C: Execution packages from rulings already landed

## Item C1: MOD-35 Q5 consolidation package (build and verify only)

**Scope.** Build the package the Dec 28 MOD-35 ruling (Q5) specifies, without executing the operational steps. Deliverables: (1) the sog_refinement2_model.py scorer consolidated into nhl-sog-prospective-bank/, appending p_ref beside p_v2 and both v5 arms, so the Feb 28 read runs from the prospective bank at zero marginal cost; (2) the Feb 28, 2027 promotion bar and the every-priced-prop witness scorecard written into the shadow README or PREREG addendum, using the ruling's exact bar (floor of 3,000 unique paired player-game rows and 30 slate dates strictly post-freeze, the four v5 Section 6.5 guardrails on standalone p_ref, paired blended LL superiority at w = 0.20 with the simultaneous one-sided 95% lower bound above 0, three-way adjudication with no ad hoc v5 plus MOD-35 blend); (3) the append-only PEEK-LOG.md started, with its rules stated at the top (one scheduled interim read between Dec 28 and Feb 28, Jan 18 futility-only); (4) RUL-20261207 committed to git. The cron disable and any scheduler change are NOT in this item: they are Luc and parent steps, flagged in the report as owed, never executed by the worker.

**Git route.** Branch: beezy-ops/sonnet-fleet-c1-mod35-consolidation. Code lands under nhl-sog-prospective-bank/ on that branch. Report: beezy-docs/fleet-2026-12-28/C1-MOD35-CONSOLIDATION-REPORT.md.

**Verification.** The consolidated scorer runs on one banked slate and its p_ref values match the standalone scorer's values on the same slate to the precision the report states. The README or addendum text is checked against the ruling's bar clause by clause in the report.

**Definition of done.** All four deliverables exist on the branch, the scorer equivalence check passes, and the report lists the unexecuted operational steps (cron disable, scheduler state) as owed with their owners named. Nothing merged, no cron touched.

## Item C2: MOD-34/35 diagnostics on banked data

**Scope.** Two read-only diagnostics on banked data, both ruled on Dec 28. (1) The same-game leakage tripwire on MOD-35's frame (from the MOD-34 ruling, carried forward by MOD-35): run immediately, ahead of the Jan 18 gate; report any same-game leakage found, with game identifiers and counts. (2) The zero-shot regime-drift diagnostic on banked data, due before Feb 28: MOD-35 borrow 1 carry-forward (zero-shot rate by season and month), run on banked rows only. Both diagnostics add 0 arms and change no model.

**Git route.** Branch: beezy-ops/sonnet-fleet-c2-mod35-diagnostics. Report: beezy-docs/fleet-2026-12-28/C2-MOD35-DIAGNOSTICS-REPORT.md.

**Verification.** Each diagnostic's inputs are named (frames, date ranges, row counts) and its headline numbers are reproducible from those inputs on a rerun.

**Definition of done.** Both diagnostics are run and reported with numbers: the tripwire verdict (clean, or leakage found with identifiers) and the drift table by season and month. Read-only throughout; any leakage found is flagged, not repaired, in this item.

## Item C3: MOD-36 Phase 0 audits and B2 pre-read verification

**Scope.** Three read-only pieces from the Dec 28 MOD-36 ruling (Q5, Phase 0). (1) Comb borrow 5, the point-in-time clock audit: count feature rows whose source available_at postdates the generator clock; the count must be reported exactly, and the target is zero; plus a bit-identical rebuild check of the bank. (2) Comb borrow 4, the four-column pool-quality table (given, played, sat, played-but-missed) across all banked dev slates, replacing the single Dec 1 slate as the recall evidence. (3) The B2 pre-read verification (ruling Q4): the nba-pra-pricing scheduler state, the PR #401 state, the player-games versus rows unit question, and the true post-Dec-3 forward count. No B2 grade is read in this item; this is the verification lock the ruling requires before any read.

**Git route.** Branch: beezy-ops/sonnet-fleet-c3-mod36-phase0. Report: beezy-docs/fleet-2026-12-28/C3-MOD36-PHASE0-REPORT.md.

**Verification.** The clock audit query is shown in the report and its count is reproducible. The pool table's four columns sum to the banked pool size per slate. Scheduler and PR states are quoted from the systems that own them, with the time of the check.

**Definition of done.** All three pieces are reported with numbers and sources: the available_at violation count, the pool-quality table across dev slates, and the four B2 pre-read facts. The report ends with the Phase 1 readiness verdict the evidence supports. No grade read, no scheduler change, no merge.

## Item C4: First Basket grader mechanical run

**Scope.** Run the pushed skip-and-count fix (branch beezy-ops/dec-09-grader-skip-ungradeable, commit 92c98e8) on the banked Dec 7 to 26 outcomes and report the re-grade, or the exact failure if it does not run. Mechanical only: the grader treats the two ungradeable scorers by skip-and-count; the worker does not change the fix, does not reinterpret the results, and does not grade anything the fix does not cover. If the run fails, the report carries the full error and the step that produced it.

**Git route.** Branch: beezy-ops/sonnet-fleet-c4-first-basket-run, based on the fix branch's commit. Report: beezy-docs/fleet-2026-12-28/C4-FIRST-BASKET-RUN-REPORT.md.

**Verification.** The report states the input bank (date range, row count) and either the re-graded output with the skip count, or the verbatim failure. A rerun of the same command produces the same result.

**Definition of done.** The re-grade numbers (including how many scorers were skipped and counted) or the exact failure are in the report. Note for the reader: the Neon consult on grading treatment is queued separately and is not part of this item; this run does not settle that question.

## Item C5: S2 census final append and NFL RFQ census verdict

**Scope.** Two closings. (1) The S2 census final append, per the spec at beezy-ops/sonnet-s2-census-spec: produce the final census numbers in the spec's format from the banked decision data. (2) The NFL RFQ census verdict section: the interim report exists and its verdict section is pending; write the verdict the banked evidence supports, in the interim report's own structure, and flag any claim in the interim text the final numbers contradict. Read-only on banked data; no runner is started, stopped, or reconfigured.

**Git route.** Branch: beezy-ops/sonnet-fleet-c5-census-closings. Report: beezy-docs/fleet-2026-12-28/C5-CENSUS-CLOSINGS-REPORT.md, carrying both the final census table and the verdict text (the verdict is also appended to the interim report's file if that file is in the repo, named in the report either way).

**Verification.** Census totals reconcile to the banked decision counts the report names (decisions in, quotes, fills), and the verdict section cites the census numbers it rests on.

**Definition of done.** The final append exists in spec format, the verdict section is written and evidence-cited, and any interim claim the final numbers contradict is flagged in the report. Nothing about S2's operation changes.

## Item C6: Branch disposition pass (list only)

**Scope.** After the Dec 26 cleanup, 144 branches were blocked on local checkouts. For each: verify its contents against main (commits ahead, files changed, whether its work is already on main or on the docs branch) and classify it delete-safe or unique-work, with the evidence for the classification. List only. The worker deletes nothing, tags nothing, and force-pushes nothing.

**Git route.** Branch: beezy-ops/sonnet-fleet-c6-branch-dispositions. Report: beezy-docs/fleet-2026-12-28/C6-BRANCH-DISPOSITIONS.md, one row per branch: name, ahead count, unique files if any, classification, evidence.

**Verification.** Spot-check rule written into the report: for every branch classified delete-safe, the report shows the comparison that proves its content is reachable from main or the docs branch (merge-base or patch-id evidence). Unique-work rows name the commits or files that exist nowhere else.

**Definition of done.** All 144 branches are classified with evidence, the counts by classification are stated at the top of the report, and zero branches were modified. Dispositions are recommendations for Luc, not actions.

---

# WAVE D: Big prep for the January reads

## Item D1: MOD-68 desktop grade pack (everything except the grade table)

**Scope.** Assemble everything the MOD-68 consult pack still needs except the grade table itself, so the grade is one run when the desktop is back on Dec 29. The pack lives at beezy-docs/retro/neon-queue/2026-12-27-neon-pack-mod-68-nba-pace-efficiency-totals.md; its READ FIRST forbids submitting until the landed desktop grade fills its table. This item prepares: the exact grade run commands against the banked data, the table shell in the pack's own format, the provenance notes the pack requires, and the Q1 statistic question's evidence in paste-ready form (the second keep condition's candidate statistics, with the numbers each would take on the banked frame, so Neon can rule on which statistic defines it). MOD-68 is NBA pace-efficiency totals versus ENGINE-01 T1; the bar is pooled paired delta MAE confidence interval entirely below zero AND no season's paired delta squared-error interval entirely above zero, n = 3,687. No grade is run in this item; the pack is not submitted.

**Git route.** Branch: beezy-ops/sonnet-fleet-d1-mod68-grade-pack. Report: beezy-docs/fleet-2026-12-28/D1-MOD68-GRADE-PACK-REPORT.md, with the prepared pack additions as attachments in the same folder or appended to the report, named in the report.

**Verification.** A dry read-through: every command in the run sheet names a bank or file that exists (checked, not assumed), and the table shell's cells map one-to-one to outputs the grade run produces. The Q1 evidence sheet states n and the frame for every number it carries.

**Definition of done.** When the desktop lands, the grade is a single execution of the run sheet with no further assembly. The report lists anything that could not be prepared from the Mac checkout and exactly what the desktop run must supply. The pack itself stays unsubmitted and MOD-68 stays held.

## Item D2: NHL-16 pack completion prep

**Scope.** The NHL-16 pack's grade table is blank and needs desktop runs. Prep everything around it: the run commands for each table cell, the table shell in the pack's format, the input inventory (which banks, which date ranges, which n each cell expects), and a run order that surfaces a blocked cell early instead of at the end. Dec 29 becomes execution only. No grade is run in this item.

**Git route.** Branch: beezy-ops/sonnet-fleet-d2-nhl16-prep. Report: beezy-docs/fleet-2026-12-28/D2-NHL16-PREP-REPORT.md, with the run sheet and table shell appended or attached in the same folder.

**Verification.** Every input the run sheet names is located and its coverage (dates, row counts) is recorded from the bank itself, not from the pack's text. Any input that is missing or short is flagged in the report as a Dec 29 blocker.

**Definition of done.** The run sheet and table shell are complete, inputs are inventoried with real coverage numbers, and blockers are named. No pack submission, no grade.

## Item D3: January reads pack

**Scope.** One document mapping every dated read to its bar, its evidence source, and its owner, flagging any read whose evidence is not yet banked. The reads: Jan 1 Novig gate (MAK-01, paper cohort), Jan 18 SOG interim gate and the MOD-35 futility-only look, Jan 20 OPS-223 feasibility read (run with as-of pinned to Jan 17), Jan 20 OPS-225 descriptive read, Jan 20 OPS-226 read (bar: at least $250 per month projected net run-rate on at least 100 fills with the 95% lower bound above zero; not evaluable until fills exist), Jan 21 NBA overreaction confirmation close, Feb 8 NHL-14 decision, Feb 14 hurdle deadline, Feb 15 CBB underdogs counts check and the RES-52 projection-source lock, Feb 28 SOG three-way decision (v2 vs v5 vs MOD-35 under the Dec 28 bars). For each: the exact bar in the governing document's words, where the evidence lives, who runs the read, and the evidence-readiness flag.

**Git route.** Branch: beezy-ops/sonnet-fleet-d3-january-reads. Report: beezy-docs/fleet-2026-12-28/D3-JANUARY-READS-PACK.md (this report is the pack itself).

**Verification.** Each bar is quoted or cited to its governing artifact (registry row, preregistration, or ruling file) with the path. Each evidence source is checked to exist; a source that cannot be located is flagged, not assumed banked.

**Definition of done.** Every dated read has a bar, a source, an owner, and a readiness flag, and the pack opens with the list of reads whose evidence is not yet banked, in date order. No read is executed in this item.

## Item D4: Tape store census (inventory only)

**Scope.** Exact inventory of both tape stores (the BestBook witness store and the live-sniper-signals store): per roll, the file name, size, compression state, and age; totals per store; and a sized list of retention candidates (which rolls a retention rule could retire, and how many bytes each option returns), prepared for Luc's retention decision. Context: the two stores total roughly 111 GB and are the structural driver of the workspace quota incidents. Inventory only: the worker deletes nothing and changes no compression state.

**Git route.** Branch: beezy-ops/sonnet-fleet-d4-tape-census. Report: beezy-docs/fleet-2026-12-28/D4-TAPE-CENSUS-REPORT.md.

**Verification.** The census totals reconcile: the sum of roll sizes in the report equals the store totals the census measured, and the method (listing source, time of census) is stated. Retention candidates are sized from the same listing, not estimated.

**Definition of done.** Both stores are fully inventoried, retention options are sized in bytes with the rule each assumes, and the report makes no change to any file. The retention decision itself is Luc's and is not part of this item.

## Item D5: Contest odds-source audit, round 2 (read-only)

**Scope.** Repeat the Dec 18 all-sources audit method across the current bowl board. The Dec 18 lesson (the FAU game): check the live board against every source before concluding a feed is absent; that day the display was wrong while live odds existed at nearly every source and the matcher was at fault. Method: for each game on the current board, compare the displayed spread, total, and moneyline against each source the contest layers (ESPN/DraftKings base, BestBook best-price overwrites, ParlayAPI seed gaps, Kalshi where listed), and report mismatches with the source values beside the displayed values. Read-only: no deploys, no config changes, no matcher fixes in this item.

**Git route.** Branch: beezy-ops/sonnet-fleet-d5-contest-odds-audit. Report: beezy-docs/fleet-2026-12-28/D5-CONTEST-ODDS-AUDIT-REPORT.md.

**Verification.** Every mismatch entry names the game, the market, the displayed value, the source value, and the time of the check. Games that match across sources are counted, so the report's coverage denominator is explicit.

**Definition of done.** The report covers the full current board, lists every mismatch with both values and sources, and states a per-game verdict (display correct, display stale, source missing, matcher suspect) with the evidence. Fixes are flagged for the parent, not shipped.

## Item D6: Dead-code census (delete half the codebase program)

**Scope.** Map candidate dead code across the beezy repos, in support of Luc's program to delete half the codebase. For each candidate (module, script, service, or scheduled entry point): the reachability evidence (who imports it, what calls it, what cron or service references it, last observed run if logs or banks show one), and a classification: provably unreachable, reachable only from other dead candidates, or reachable and live. Census only: the worker deletes nothing, edits nothing, and disables nothing.

**Git route.** Branch: beezy-ops/sonnet-fleet-d6-dead-code-census. Report: beezy-docs/fleet-2026-12-28/D6-DEAD-CODE-CENSUS.md, one row per candidate with its evidence and classification, sized in lines where countable.

**Verification.** Every "provably unreachable" claim shows the negative search that backs it (the import and reference searches run, named in the report) and the entry-point inventory it was checked against (services, crons, schedulers, runner manifests). A candidate whose reachability cannot be settled is classified "unsettled" with the reason, never guessed.

**Definition of done.** The census covers the repos it names at the top, every candidate carries evidence and a classification, and the report totals the provably-dead lines. Deletions are a separate Luc-authorized program and are not part of this item.

---

# What is NOT on this list, and why

- **The remaining Neon consults (MOD-41, MOD-45a, MOD-45b, MOD-49, MOD-50, MOD-51, MOD-53, MOD-59, MOD-60).** These run in the Gemini web UI through the parent, in the existing "Neon Consult Pack" conversation under Neon High with the Beezy.FYI notebook. Fleet workers cannot operate that route, and a ruling produced any other way does not close the framework gate. The parent continues them in registry order; the Dec 28 Neon limit resets govern the pace.
- **The First Basket grading-treatment consult.** Same reason: it is a Neon question, queued separately for the parent-run route. Item C4 runs the mechanical grader fix only and settles nothing about grading treatment.
- **MOD-68's consult itself.** Held until the desktop grade lands (expected Dec 29). Item D1 prepares everything around the grade; the consult follows on the parent route once the table is filled.
- **Anything touching live money, schedulers, merges, or deploys.** Starting or stopping a runner, resuming a paused cron, changing a scheduler, merging a PR, deploying to production, retiring a service, or moving any quote or order needs Luc's separate go, item by item. Several items above deliberately stop one step short of those actions and flag them as owed instead.
- **The retention rule for the tape stores.** Item D4 sizes the options; the rule is Luc's decision and no fleet item deletes or compresses tape.
- **The PRA c = 0.06 cleanup and the MOD-31 wiring.** Items B7 and B3 produce the audit inputs; the changes themselves are Luc-authorized only.
- **Branch deletions.** Item C6 classifies; Luc decides. Nothing on this list deletes a branch, a file, or a tape roll.
