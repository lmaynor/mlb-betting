# Packet for Argon: four DEC gate-design questions (Nov 13, 2026)

Registry context: DEC epic (Decisions-API jobs), built Nov 13, 2026 under RUL-20261113-decisions-expansion and RUL-20261111-decisions-uses. All routes are shadow or alert-only; nothing is provisioned; live enablement switches are off. Full build and eval record: decisions-builds-2026-11-13.md (attached). Four gate outcomes need design rulings, not local tweaks. Luc approved this consult; merges are not in scope.

## Q1 — DEC-03 claims auditor (PR #278): thresholds vs evidence packaging

Gate as ruled: block at supported < 0.90, P(contradicted) > 0.05, or P(wrong_scope) + P(stale) >= 0.25. Deterministic literal-number checks run first; verdicts only, never auto-repairs.
Live eval on the 100-claim fixture: contradicted recall 100% (bar 100%) PASS; planted-flaw recall 100% (bar >= 90%) PASS; clean false-block 44% (bar <= 5%) FAIL.
Batch size is a first-order variable: false-block measured 92% at bulk chunking (~12 claims per call), 54% at ~2 per call, 44% at 1 claim per call, which is the route's designed operating point and the configuration evaluated. The residual is the model's strictness on the "fully supports exactly as stated" question for summary claims whose settling evidence spans several artifacts beyond the cited report. Failure direction is safe (an internal gate over-blocks), but the kill criterion is not met.
Question: (a) revisit the supported/contradicted bars for this internal route, (b) fund evidence-chain packaging (the route pulls the artifacts the claim's pointer names, so the model judges the full chain), or (c) both in sequence? State what re-eval result would clear the gate.

## Q2 — DEC-06 settlement sentinel (PR #275): the 0.80 prong vs composition

Gate as ruled: quarantine at P(correction) >= 0.80 or P(no_correction) < 0.25; 48h auto-reinstate; shadow-only; never recomputes graded outcomes.
Live eval (25 documented corrections + 12 controls): correction recall 0.88 (22/25) vs the 0.90 bar, missed by one item (MLB 1.0, NBA 1.0, NHL 0.89, NFL 0.78); control false-quarantine 0.0. The three misses sit just under the 0.80 prong (noul 0.73 to 0.79). Announcement composition is a measured lever: fuller official-correction framing moved recall 0.76 to 0.88 on the same items.
Question: (a) accept 0.88 as shadow calibration data and leave the prong, (b) standardize the fuller announcement framing as the canonical input and re-eval against the same bar, or (c) revisit the 0.80 prong itself? If the prong moves, state the false-quarantine evidence required to justify it.

## Q3 — DEC-02 line-change pack (PR #274): the trio-intact prong refinement

Forced shadow in every mode. Live eval: promotion/shuffle recall 1.0; false-suspension 0.0% (bar <= 5%); pp_only leakage 3/59 (bar 0, missed by 3). All three leaks come through the trio-intact noul prong on trios overlapping the changed power-play unit; the class prong reads pp_only correctly (0.83 to 0.99). Per-trio contexts already cut leakage 14 to 3 and false suspensions 44% to 0% versus a combined context.
Candidate refinement on the table: exempt trios whose members are exactly the changed PP unit's forwards from the noul prong (they are definitionally intact when only the PP unit changed).
Question: adopt the exemption as specified, rule a different refinement, or accept 3/59 in forced shadow under a revised leakage bar? State the bar the refined gate must meet on a re-eval.

## Q4 — DEC-05 ladder identity adjudicator (PR #277): temporal evidence

Deterministic rung parse first; Decisions only on the ambiguity set; live canonicalization OFF (applied=False always) per the ruling.
Live eval (660 labels): stat identification agrees with the label on 657/660 (99.5%). The acceptance gate does NOT pass: 0 accepted, quarantine reduction 0% vs the 30% bar. Binding constraints are the scope prongs: P(scope_unknown) median ~0.42 to 0.52 vs the <= 0.10 bar; scope confidence ~0.73 median vs the >= 0.95 requirement. The fixture's scope labels rest on temporal evidence (one-sided in all 24 snapshots) that a single static payload cannot contain. False-canonicalization and scope-disagreement rates are vacuous at zero acceptances and are labeled as such. Delivered value today: the quarantine list plus stat diagnostics.
Question: (a) grow the route input with a snapshot-history block and re-run the acceptance gate, (b) narrow the job to stat identification only, which measured production-grade, and retire the scope prongs, or (c) another construction? If (a), state what the snapshot block must contain and what bars the re-run must meet. Canonicalization stays off until a gate passes under your ruling.
