Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 10:29-10:33 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod34-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift.

---

# Neon Design Review Ruling: MOD-34 (mod-nhl-sog-v2-refinement, MOD-NHL-SOG-v2R, Gate-Failed Build)

Date: December 28, 2026

Registry target: MOD-34 (mod-nhl-sog-v2-refinement / MOD-NHL-SOG-v2R; listed OWED-BOTH in FRAMEWORK-BACKFILL-2026-12-18.md and its Dec 26 addendum; comb landed Dec 27 on beezy-ops/sonnet-comb-mod34 at beezy-docs/research_notes/mod34-comb/REPORT.md, verdict "Pass. Nothing public beats, or even meaningfully informs, what MOD-34 / MOD-35 / v2 already run."; Neon closing design review ruled here)

ID-collision disambiguation: This ruling applies exclusively to the NHL Shots on Goal (MOD-NHL-SOG-v2R) row. Any NBA PRA artifact still carrying "MOD-34" refers to MOD-36 (mod-pra-refinement, renumbered after a same-evening collision) and is out of scope.

Record scope: Ruled solely on the MOD-34 consult pack (Parts 1-5), beezy-docs/research_notes/mod34-comb/REPORT.md, and registry row text for MOD-34, MOD-35, MOD-21, MOD-22, MOD-24, RES-41, RES-48, OPS-71, and OPS-191. Because nhl-sog-v2-refinement/PREREG.md, BUILD-REPORT.md, outputs/gate_grade.json, nhl-sog-borrow-lab/ (RES-41), MOD-35 build/shadow artifacts, and RUL-20261207-live-models-consult.md are not on git, every numerical grade below is carried as REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT.

What this ruling unblocks: Closes the owed OWED-NEON half of MOD-34's framework gate (closing OWED-BOTH once both mod34-comb/REPORT.md and this ruling file are cited on MOD-34), sets the future SOG ECE-guard rule, transfers the open full-window ECE degradation question to MOD-35, locks the family-level multiplicity counting convention governing MOD-35's citation, and sequences the three comb borrows ahead of the Feb 28, 2027 SOG read.

Non-authorization notice: Nothing in this ruling reopens MOD-34's G3 FAIL verdict or authorizes retuning, freezing, or wiring MOD-34. Nothing authorizes any serving change, change to the 0.20-0.25 board-only blend band, change to v2 as model of record, change to frozen MOD-24 (v5) or its adjudicated kill rule, ruling on whether MOD-35 or v5 wins the Feb 28 read, new build, spend, order, external repo contact, or ruling on MOD-36 or other sports.

## Question 1: Skip Note or Formal Closing Ruling?

Ruling: Issue this formal CLOSING NEON RULING (NOT a bare skip note) to close MOD-34 permanently as GATE FAILED (G3 ECE) / CLOSED HISTORICAL RECORD; DO NOT REOPEN; SUPERSEDED BY MOD-35.

1. Why a closing ruling beats a bare skip note here: On MOD-34's execution disposition alone, nothing remains to adjudicate: G3 tripped (0.022450 vs. served v2's 0.019738, delta +0.002712 against the +0.002 guard), the preregistered stop (stop, no retune, no freeze, no forward shadow) executed cleanly, and follow-on work moved to MOD-35. However, closing MOD-34 by bare skip would leave four active cross-lane governance questions unresolved directly ahead of MOD-35's Jan 18 mid-course gate and the Feb 28, 2027 SOG read: (a) how relative ECE guards should be written for future SOG preregistrations (Question 2); (b) where the open full-window ECE degradation question lives after MOD-35's forward shadow bank (Question 3), (c) the cumulative >= 11-arm multiplicity convention on the shared n = 15,515 outside set (Question 4), and (d) triage of the three mod34-comb borrows (Question 5). In addition, because check_framework.py is off-git, filing a canonical Neon ruling in beezy-docs/argon-rulings/ unambiguously satisfies the OWED-NEON gate without risking a skip-note parser miss.

2. Minimum non-silent record standard (if a skip note is ever used on another self-stopped lane): For preregistered self-stopped rows, any skip note must record: (1) the exact preregistered stop clause invoked and its execution date; (2) the gate verdict and the numeric tripped guard (here, G3 ECE 0.022450 vs. v2 0.019738, delta +0.002712 vs. +0.002 guard); (3) confirmation that no retune, freeze, or shadow was wired; (4) the successor row that owns follow-on work (here, MOD-35); and (5) a pointer to the comb report and any open questions transferred, so the row cannot be read as silently abandoned. This standard is stated here for future lanes; it does not convert MOD-34 to a skip.

## Question 2: Point-Estimate ECE Guard vs. Interval / Noise-Allowance Rule

Ruling: MOD-34's "stop, no retune" response to the tripped G3 guard (+0.002712 vs. +0.002) STANDS as the correct preregistration discipline and is NOT relaxed. For FUTURE SOG preregistrations, REPLACE the point-estimate-only G3 with a locked-function, game-clustered paired-bootstrap two-zone rule paired with an absolute ECE ceiling.

1. Why "stop, no retune" was the right action on MOD-34: Pre-committed gates lose all protection against p-hacking if a tripped prong is waived whenever adjacent metrics look favorable (G1 blend LB95 passed at w = 0.20 [0.0001154 vs 0.0000559] and w = 0.25 [0.0000925 vs 0.0000012]; G2 LL -0.000296, CI [-0.000606, +0.000018]; G4 slices passed; pooled bias -1.68pp vs -1.78pp). Empirically, G3 was not an obvious false alarm: the lab (RES-41 item 3, fit on 2023-24 only) improved ECE (0.02012 -> 0.01952), whereas the full pre-2025-10-01 training window (n = 94,445) reversed ECE (+0.002712), and MOD-35's 11-slate forward shadow bank later showed an ECE reversal on Variant B as well (0.0291 vs. v2 0.0247). Stopping MOD-34 and forcing an explicit new preregistration (MOD-35) worked as designed.

2. Why future SOG preregistrations should upgrade how G3 is written: Raw binned ECE has upward finite-sample bias, depends on bin count/scheme (flag: verify whether beezy-ops/mod48-ece-function-fix affects SOG ECE computations across MOD-22, MOD-34, and MOD-35), and carries non-trivial game-clustered variance even at n = 15,515. The existing gate created a methodological asymmetry: G2 operated as a noise-tolerant non-inferiority guard (passing MOD-34 at -0.000296 CI [-0.000606, +0.000018] and even passing MOD-35 Variant A at +0.000462 worse than v2, CI [-0.000040, +0.000931]), while G3 enforced a brittle point-estimate +0.002 cutoff with no interval.

3. Binding G3 calibration gate template for all future SOG preregistrations:
- Function lock: Commit the exact ECE function and fixed bin specification (e.g., 10 equal-count decile bins, or 10 equal-width bins on [0,1]) and require the same function across v2, the arm, and any successor. If a function discrepancy is found (flag: beezy-ops/mod48-ece-function-fix), freeze further SOG grading until a single ECE definition is committed and all affected grades are recomputed.
- Paired uncertainty: Compute delta_ECE = ECE(arm) - ECE(v2) with a game-clustered bootstrap 95% CI (B >= 2,000).
- Hard FAIL triggers (any one stops the arm with no retune):
  a. Absolute ECE breaches the family/Tier-2 ceiling (>= 0.022 for Tier-2 certification, or the family's stated 0.030 hard cap for intermediate refits); OR
  b. Paired delta_ECE 95% lower bound > 0 (statistically confirmed ECE degradation past game-clustered noise); OR
  c. Point delta_ECE > +0.003 (hard safeguard against wide-CI degradation).
- Mandatory companion metrics: Every future SOG gate output must report pooled slope (against [0.85, 1.15]) and line-1.5 |bias| (against <= 1.25pp or non-regression vs. v2's -2.57pp), which were omitted from MOD-34's row summary.

## Question 3: The Open Question (Full-Window Decile Evenness Degradation) and Comb Borrow 1 Timing

Ruling: The open question is NOT moot; TRANSFER it explicitly from closed MOD-34 to MOD-35 as an active pre-Feb-28 diagnostic item. Run Comb Borrow 1 (predicted-vs-actual zero-shot rate by training season and by outside-season month, next to ECE) BEFORE the Feb 28, 2027 SOG read, on banked data only.

1. Why the open question transfers directly to MOD-35: Neither MOD-35 variant diagnosed why the full n = 94,445 fit window degraded ECE while the 2023-24-only lab improved it. Variant A (0.5x shot-mix coefficients) worsened ECE further (0.024325, delta +0.004587), ruling out simple coefficient over-amplitude. Variant B masked the degradation on the n = 15,515 outside set via a pooled OOF isotonic map (566,670 pairs, dropping ECE to 0.013804 and bias to -0.38pp). On MOD-35's untouched forward shadow bank (11 slates, 1,732 rows, 88 games; OPS-191), Variant B improved bias (-0.24pp vs. v2 -1.19pp) and LL (0.67386 vs. 0.67406), but reversed on ECE (0.0291 vs. v2 0.0247). While 1,732 rows is a small sample where isotonic step maps naturally have higher finite-sample bin jitter, this reversal directly revives MOD-34's unsolved question: whether multi-season league shot-rate / zero-shot regime drift across n = 94,445 rows is destabilizing decile calibration out-of-sample.

2. Execution rule for Comb Borrow 1 (before Feb 28, 2027): Run on already-held banked data only (zero impact on frozen MOD-35, v2, or v5; 0 arms added to the multiplicity tally). Tabulate predicted vs. actual zero-shot rate, mean SOG, pooled bias, and ECE by training season, by 2025-26 outside-season month, and by decile, for v2, MOD-34's raw arm, and MOD-35 Variant B. Settling interpretation: If MOD-34's decile degradation concentrates in older training seasons or early outside-set months (tracking league shots-per-skater falling 1.69 -> 1.53 and zero-shot rate 22.7% -> 27.1% in chadcaporaso's model card), the level-drift hypothesis is confirmed as the likely mechanism and the fix belongs in the causal season-drift level rescale (RES-48 (a)); if flat across season and month, the drift hypothesis is falsified and the focus shifts to isotonic-map instability and shot-mix feature construction.

## Question 4: Multiplicity Across the MOD-34 -> MOD-35 Chain

Ruling: Enforce a CUMULATIVE FAMILY-LEVEL VARIANT TALLY across all arms ever graded on the shared n = 15,515 2025-26 outside set. MOD-34's failed arm MUST be counted in MOD-35's tally. With at least 11 arms already graded on this identical set, the n = 15,515 2025-26 outside set is PERMANENTLY SPENT FOR CERTIFICATION. MOD-35's "GATE PASSED IN FULL" justifies shadow eligibility ONLY and carries ZERO live-promotion weight until validated on the untouched forward shadow bank.

1. Binding counting convention for the SOG family:
- Rule: Every candidate arm evaluated against the shared 2025-26 outside set (n = 15,515) increments the family cumulative tally M by 1, regardless of registry row ID (MOD-21, MOD-22, RES-41, MOD-34, MOD-35, plus MOD-24 if scored on the same rows) and regardless of whether the arm passed or failed.
- Why MOD-34 counts inside MOD-35's tally: MOD-35 was ordered 16 minutes after MOD-34 (21:31 CT -> 21:47 CT, Dec 3) specifically to cure MOD-34's observed G3 failure on the exact same 15,515 rows under the exact same gate. Dropping failed arms from the denominator is classic post-selection bias.
- Minimum confirmed tally from git rows (M >= 11): MOD-21 (v3, 1) + MOD-22 (v4 ablations A1-A3, 3) + RES-41 (items 1-4 + combined arm D, >= 5) + MOD-34 (1) + MOD-35 (Variants A & B, 2) = >= 12 distinct arms (at least 11 even if one lab item overlapped; exact M unproven until RES-41, MOD-24, MOD-34, and MOD-35 PREREGs are committed to git).

2. Multiplicity check on MOD-35's offline "GATE PASSED IN FULL": On n = 15,515, MOD-35 Variant B reported paired LL diff -0.000705 with 95% CI [-0.001304, -0.000105] (implied SE ~ 0.000306, |z| ~ 2.30). That clears a nominal unadjusted alpha = 0.05 (|z| >= 1.96), but does NOT clear a familywise Bonferroni/Holm adjustment across M >= 11 (alpha <= 0.0045, |z| >= 2.84). Consequence: Do NOT cite MOD-35's "GATE PASSED IN FULL" as standalone statistical proof of live superiority over v2. Cite it strictly as OFFLINE SCREENING PASS ON SPENT 2025-26 OUTSIDE SET (CUMULATIVE M >= 11; NOMINAL |z| ~ 2.30, BELOW FAMILYWISE |z| >= 2.84; SHADOW-ELIGIBILITY ONLY).

3. Fresh holdout status: The untouched post-freeze forward shadow bank (accumulating since Dec 3 toward the Jan 18 mid-course gate and Feb 28 read; 1,732 rows across 11 slates / 88 games in OPS-191) is the ONLY uncontaminated holdout for MOD-35. Promotion weight rests exclusively on that forward bank (plus any pre-registered v2 vs. v5 vs. MOD-35 forward comparison rules), never on re-scoring n = 15,515.

## Question 5: Disposition and Sequencing of the Three Comb Borrows

Ruling: Run Borrow 3 IMMEDIATELY (pre-Jan-18 integrity tripwire), run Borrow 1 BEFORE the Feb 28, 2027 SOG read (diagnostic only, Question 3), and DEFER / DROP Borrow 2's variant arm until after Feb 28, 2027 (read-only definition diff only; NO new graded arm on the spent 2025-26 outside set).

Borrow 3: Same-game leakage tripwire (chrisShort32 idea: unit test that passes on current MOD-34 & MOD-35 frames and fails on an intentionally injected same-game column) — RUN NOW (IMMEDIATE PRIORITY, BEFORE JAN 18 / FEB 28); 0 arms added; touches no frozen model. Rationale: Highest risk-reduction per minute: shot-mix features (slot/rush/rebound/distance) are derived from the same PBP as the target, so a same-game leak in MOD-34 or MOD-35 is mandatory before trusting its forward or outside-set numbers.

Borrow 1: Predicted-vs-actual zero-shot rate by season & outside-season month next to ECE (chadcaporaso idea) — RUN BEFORE FEB 28, 2027 (DIAGNOSTIC ONLY); 0 arms added; touches no frozen model. Rationale: Directly tests the level-drift hypothesis explaining MOD-34's G3 ECE fail and MOD-35's forward shadow ECE reversal (Question 3).

Borrow 2: Shot-sequence definitions cross-check (ejuntan: rebound <= 3s, rush <= 5s & >= 40ft) — DEFER / DROP VARIANT ARM UNTIL AFTER FEB 28, 2027 (optional read-only definition diff only; NO new graded arm). Running a variant arm would add +1 to an already spent n = 15,515 set (M >= 12). Rationale: Cannot modify frozen MOD-35 or v5 ahead of Feb 28, and testing threshold tweaks on the spent 2025-26 set adds pure multiplicity noise. Revisit only if a brand-new post-Feb-28 SOG successor is chartered.

## Question 6: Registry Row Amendments (MOD-34 in beezy-docs/WORKSTREAMS.md)

Ruling: Amend MOD-34 in beezy-docs/WORKSTREAMS.md to cite this ruling file in beezy-docs/argon-rulings/, the comb report, the off-git build/prereg artifacts (explicitly tagged [PENDING GIT COMMIT]), the MOD-36 ID-collision disambiguation, the cumulative multiplicity carry-forward to MOD-35, and the updated three-arm Feb 28 comparison wording.

1. Feb 28 comparison wording: YES, update "Feb 28, 2027 SOG read stays the family decision point (v2 vs v5)" on MOD-34 so it no longer contradicts MOD-35 while preserving historical accuracy: "Feb 28, 2027 SOG read (v2 vs v5 at MOD-34 stop; subsequently expanded to v2 vs v5 vs MOD-35 upon MOD-35 freeze Dec 3, 2026; MOD-34 itself closed, GATE FAILED / DO NOT REOPEN)."

2. Shadow-start mismatch note: Record briefly that MOD-34's PREREG shadow-start assumption was mooted by its G3 stop (and that MOD-35 independently recorded initial data-bank blocking before wiring).

3. Canonical ruling file path for check_framework.py: beezy-docs/argon-rulings/2026-12-28-mod34-nhl-sog-v2-refinement-NEON-RULING.md.

## Off-Git Blanks & Audit Disclosures

Declared off-git artifacts (recorded blank, not estimated): nhl-sog-v2-refinement/PREREG.md, BUILD-REPORT.md, outputs/gate_grade.json; nhl-sog-borrow-lab/ (RES-41); MOD-35's PREREG.md, BUILD-REPORT.md, OUTCOME-GRADE-2026-12-11.md, and raw shadow bank; RUL-20261207-live-models-consult.md; Astra SOG rulings; and check_framework.py.

Missing metrics on MOD-34 arm (not on git): Exact G1, G2, and G4 formal preregistered clauses; MOD-34 arm slope (vs. v2 0.895), line-1.5 bias (vs. v2 -2.57pp), per-slice ECE/biases, ECE bin count, and ECE bootstrap CI.

ECE implementation audit flag: An unread branch beezy-ops/mod48-ece-function-fix exists on git; verify whether any ECE function discrepancy affects MOD-22, MOD-34, MOD-35, or OPS-191 shadow ECE readings when running Borrow 1 before Feb 28, 2027.

### Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod34-nhl-sog-v2-refinement-NEON-RULING.md and update MOD-34 in beezy-docs/WORKSTREAMS.md:

1. Artifact column: nhl-sog-v2-refinement/PREREG.md [PENDING GIT COMMIT]; nhl-sog-v2-refinement/BUILD-REPORT.md [PENDING GIT COMMIT]; nhl-sog-v2-refinement/outputs/gate_grade.json [PENDING GIT COMMIT]; beezy-docs/research_notes/mod34-comb/REPORT.md (branch beezy-ops/sonnet-comb-mod34, Dec 27, 2026, verdict Pass); beezy-docs/argon-rulings/2026-12-28-mod34-nhl-sog-v2-refinement-NEON-RULING.md (this ruling); MOD-36 ID-collision note (NBA PRA lane renumbered from MOD-34, out of scope); cumulative multiplicity carry-forward M >= 11 to MOD-35 (spent 2025-26 outside set).

2. Amended headline status: GATE FAILED Dec 3, 2026 -- NOT FROZEN, NO SHADOW WIRED (Dec 28, 2026 Neon closing ruling: CLOSED HISTORICAL RECORD; DO NOT REOPEN; SUPERSEDED BY MOD-35; G3 ECE 0.022450 vs. v2 0.019738, delta +0.002712 vs. +0.002 guard; G1 PASS, G2 PASS, G4 PASS; preregistered stop executed; open ECE-degradation question transferred to MOD-35; Feb 28, 2027 SOG read v2 vs v5 vs MOD-35; comb borrows sequenced Borrow 3 immediate, Borrow 1 pre-Feb-28, Borrow 2 deferred post-Feb-28).

This closes the OWED-BOTH framework backfill gate for MOD-34.
