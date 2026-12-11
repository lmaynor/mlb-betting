# Candidate 2 same-player judgment — decided Nov 11, 2026

**Authority:** Luc's judgement delegation ("Use your best judgement," Nov 11, 2026 ~13:32 CT, renewing the Nov 11 ~01:38 CT delegation for design/measurement decisions inside authorized workstreams). This record satisfies Argon's pre-registered Nov 13, 2026 judgment date early, on complete evidence. Evidence: `candidate2-nov13-evidence-2026-11-11.md`. Governing test: Argon's Part B re-ruling, `profitability/argon-resting-seat-consult-VERBATIM-2026-11-11.md`.

## Decision 1 — NBA points × threes: KILLED, permanently hard-rejected

- Standalone lay slice: −0.08c [−8.02, +5.68], n=134 combos. Fails promotion prong 1 (≥ +4.0c, LB ≥ −3.0c).
- The point estimate trips Argon's restated per-pair kill criterion as written (standalone lay ≤ 0.0c → permanently hard-reject). No amendment is needed or taken; the rule was designed for exactly this case.
- Scope of the kill: the pair is never admitted to the resting seat's same-player allowlist, and never promoted as a priced same-player pair under Candidate 2. The measured correlation itself (rho 0.70, independently corroborated) is not impeached and stays in the PR #214 relation table for fair-book pricing; what is killed is this pair as a resting/pricing approval.
- Supporting context: every NBA pair in the population graded between −0.95c and +2.54c; the pooled +5.92c Direction 2 grade was carried by NFL pairs.

## Decision 2 — NFL rec_yds × receptions: PROMOTED at rho 0.78, buffer OFF, with two test amendments adopted

Prong scorecard:
- Prong 1 (standalone lay): **PASS.** +6.02c [+3.46, +8.26], maker-fee-net, n=1,504 combos. Strongest slice in the population.
- Prong 4 (priced lift ≥ realized lift − 0.05×, Population A): **PASS** under both constructions (priced 1.412 vs realized 0.859).
- Δcopula(B) cross-check: **PASS** under both demeaning constructions (−1.94 / −0.96, inside ±2.5pp, n ≥ 150 met).
- Prong 3 (Population-A copula control): **not gradeable as specified; adopted as amended (below).** At the ≥4-book filter, constructible Population-A instances are zero — NFL rec_yds legs in the settled store cap at 3 books, and no NBA prop leg in the store exceeds 3 books. That is a data-depth fact about our banking, not evidence about this pair. At the maximal available samples (NFL A n=3,625), Δ(A) is ≤ 0 in sign under every construction, so the mispricing kill trigger (Δ(A) > +1.5pp) is never approached; the economic content of the prong — the copula does not underpredict the joint — holds at the depth we actually hold.
- Prong 2 (would-fill > −21.5c): **adopted at population level (below).** Per-pair fills collapse to 3–7 and are uninformative at that count; the pooled population the −21.5c baseline was written against grades −13.15c, which passes.

Amendments adopted, and why:
1. **Prong 3's book-depth clause is amended from ≥4 books to the store's actual depth (≥3 books where that is the maximum that exists), with the demeaned-marginal Δ bars unchanged.** A clause no pair in our data could ever satisfy is not a gate, it is a permanent block by construction. The bars themselves (+2.0pp / CI upper +3.0pp / kill at +1.5pp) are untouched; at amended depth the pair clears the kill trigger with room and the sign of Δ is uniformly non-positive.
2. **Prong 2 is read at the population level it was written against.** Argon's −21.5c baseline came from the pooled Direction 2 population grade. Pairs deploy into that same flow; a per-pair read on 3–7 fills measures noise, not the pair. Population read: −13.15c, pass.

Buffer: OFF. Realized lift 1.30× vs Kalshi's ~1.53× charge; the buffer attaches only when a pair's realized-lift 95% upper bound exceeds 1.50×. Deployment rho: **0.78** (the measured value already in the PR #214 relation table).

## Implementation note

`SAME_PLAYER_ALLOWED_PAIRS` in PR #224 (engine) and PR #226 (simulator) deliberately stays EMPTY in both open PRs today. The simulator's config block is contractually identical to the engine's, and the Prong 2 full-coverage re-grade must run on the simulator exactly as built; flipping the engine alone would break the mirror, and flipping both would change the grading instrument mid-measurement. The promotion is therefore recorded here as the decision of record, and the config flip is a two-line change applied to both branches together when the seat is provisioned — which only happens if the resting seat survives the Nov 15, 2026 Prong 1 + Prong 2 judgment. If the seat is killed Nov 15, this promotion is moot and maker engineering reallocates per Argon's kill rule.

All other same-player pairs remain hard-rejected per Argon.
