# Argon packet: RES-06 Snowberg Prelec de-vig v0 review (Nov 14, 2026)

Attachment: snowberg-prelec-spike-2026-11-14.md (the full v0 spike record: method, per-bar verdicts, per-family numbers, diagnostics).

Brief sent to Argon (verbatim in the dispatching browser task):

You are reviewing a built v0, not a proposal. RES-06 implements your Snowberg & Wolfers ADOPT ruling: a one-parameter Prelec de-vig (inverse-then-normalize, alpha fit strictly out-of-sample) as an alternate method in the shared devig module and the leave-one-out consensus calculator, skewed markets only, production defaults untouched. The full spike record is attached. Luc's instruction: review and adjust.

Headline results (fit Oct 4-25, eval Oct 26-Nov 12, 2026):
- Quote-level pooled log-loss: proportional 0.3957, Prelec (alpha 0.92) 0.3915, paired diff -0.0045, p = 7.4e-08. Ladders alone: diff -0.0046, p = 6.7e-08.
- Calibration bar FAILED as measured: overall ECE 0.0417 (bar 0.015), tail-decile ECE 0.0174 (ladders 0.0160). Prelec improves both over proportional but misses both.
- The strict LOO evaluation your gate names is underpowered on the current bank: only 13 eval units (multi-book skewed panels are structurally rare; deep ladder rungs are single-book almost by construction). LOO log-loss p = 0.34. The soft-layer ROI bar is not evaluable at LOO level (2 bets vs 4 bets).
- First-scorer family: not evaluable at all. The DEC-08 bankers have banked zero first-scorer price payloads (status files only, 0 games priced). Outcomes exist; there are no prices to de-vig.
- The existing parameter-free power devig ("log" method) beat fitted Prelec on quote-level log-loss: 0.3858 vs 0.3915.
- The effect is concentrated in Novig ladder quotes (1,267 of 1,380 eval quotes, diff -0.0047); other books' skewed quotes net to roughly zero; pass_tds quotes got slightly worse (+0.0103, n=38).

Rule on each, in your ADOPT / ADJUST / REJECT form, with exact replacement text where you adjust:
1. Evidence standard: is quote-level paired evidence admissible for this adopt decision given the LOO panel cannot power the bars on the current bank, or does promotion wait for LOO sample accrual? If it waits, state what accrual threshold (units or time) reopens it.
2. Calibration: the ECE bar was written for consensus fairs; the spike measured it on single-book quotes. Rule on where the bar binds, and whether the tail near-miss (0.0160-0.0174 vs 0.015, tail n about 133-138) is a fail or within-noise pass under a stated criterion.
3. Candidate form: given power devig beat Prelec on the same eval, do we (a) promote a two-candidate bake-off as the next step, (b) switch the adopted candidate to power devig, or (c) hold Prelec for its theoretical grounding? State the deciding evidence you would require.
4. ROI bar: not evaluable at LOO level. Specify the replacement evidence standard (quote-level simulation, longer accrual, or drop the bar with a stated guardrail) rather than leaving it open.
5. Scope: if anything promotes now, is it ladders-only (where the effect and the data are), with first-scorer and lopsided main-line props deferred until their banks exist? Rule on the exact scope.
6. Novig concentration: the measured effect is essentially a Novig-ladder effect. Does that change what the transform is (a Novig quote correction rather than a general devig improvement), and does it change the promotion scope or the monitoring you would require?

Also flag any defect in the spike method itself (functional form, fit procedure, ECE construction, outcome derivation) that invalidates the numbers above, if you find one. End with a one-paragraph bottom line Luc can act on: promote what, where, under what monitoring, or wait for what.
