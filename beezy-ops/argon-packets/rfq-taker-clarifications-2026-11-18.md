# RFQ taker engine clarifications — packet for Argon (Nov 18, 2026)

Built by Iggy's coordinator from: today's taker-testing audit (~/workspace/beezy/rfq-taker-testing-2026-11-18.md), Module 5 of RUL-20261117-profitable-market-spec-verbatim.md, and the standing consult checklist (~/workspace/beezy/argon-packets/argon-consult-checklist.md). Deliver in 3 sequential chunks to a NEW chat in the "Beezy fyi" Gemini notebook (id f4ef1121-4f96-41af-b5d3-d388906acc3e). The chunk texts below are exact.

---

## Chunk 1 of 3

Argon, three clarifications on the Kalshi RFQ taker engine (your Module 5), prompted by today's taker-testing audit. This packet comes in 3 parts. Hold all answers until I write "Packet complete," then answer Q1, Q2, Q3 in order.

Labeling, per the discipline you adopted on Nov 18: every number in your answers is packet-sourced (name the source), or "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". Unlabeled numbers will be treated as unverified on our side.

Where we stand, all packet-sourced from today's audit memo (rfq-taker-testing-2026-11-18.md) and the repo:

- The combo taker scanner you specced in Module 5.2 shipped in PR #342 but had no producer: nothing in production calls it, and until today it had never been fed a real quote. A replay harness now exists and has graded its first real combos.
- The only real RFQ tape in existence is demo-exchange recordings from Oct 26–27, 2026: 5,443 records (2,730 RFQs, 2,713 followups), 2,720 combos with 2+ legs, 490 followup trades. Demo RFQs carry contracts_fp = 0, so no per-contract creator price is derivable from that tape. [packet: audit memo, section 2]
- No production tape exists: the read-only production recorder was never provisioned (Cloud Run job and scheduler absent, production secrets missing, bucket prefix Kalshi/rfq_tape/production/ empty). Provisioning it is Luc's pending call, not yet taken.
- First grading, settled production combos from a banked pull (Oct 24–25 close window): of 2,085 combos in the evaluable population (2–4 legs, covered families), 400 attempted, 9 fully evaluated, 5 fired and admitted at your bars, all 5 settled YES so the NO takes lost, mean −0.3517 per contract. n=5, one day, clustered: machinery proof only, no verdict on the bars. [packet: audit memo, harness runs]
- The binding measurement constraint is fair-book point-in-time leg coverage, not the scanner: 391 of the 400 still missed at least one leg. KXNBA1Q (first-quarter) and KXNCAAFGAME legs are not in the fair book at all.
- Fee facts from the code: PricerConfig carries maker_fee_mult 0.5 and taker_fee_mult 1.0 (ev/kalshi_rfq_pricer.py); the scanner computes the Kalshi taker fee as 0.07 · Ask_NO · (1 − Ask_NO) at mult 1.0. [packet: repo]
- Luc's reason for prioritizing this: he has been reading that Kalshi combo/RFQ flow is a strong, opportunity-rich area. That is his market read, not a measurement; it is why he finds our thin evidence base hard to square, and why he wants the judgment protocol settled before the tape starts.

## Chunk 2 of 3

Q1 — Judgment protocol for the taker bars. Your Blade 3 bars (fire iff ROI_no_taker ≥ +0.030 and (1.0 − P_true_yes) − Ask_NO − Fee_taker ≥ 0.025, no hot scratch within 20 minutes, all starts ≥ 15 minutes out) and Blade 4 caps ($75 per player, $150 per game, $15 per combo) were specced with no tape behind them. Once the production recorder banks real flow and the harness grades it, what pre-registered protocol should judge the bars? Specify: (a) the accrual window before first judgment; (b) minimum evaluated combos and minimum fires for a verdict; (c) the pass / adjust / kill criteria, stated as measurable quantities on the graded tape (settled P&L per contract, ROI on collateral, or other — name the statistic); (d) whether the bars are held exactly as specced for the first judgment or re-fit from the tape partway, and if re-fit, by what rule.

Q2 — Live mechanics and side selection. As coded today, our daemon is maker-side: it receives RFQs created by others and decides whether to quote. Your Module 5.2 scanner text scans "active Kalshi MVE combo order books (age_since_creation_sec ≥ 600) or live RFQ book asks." For the live combo NO engine, who initiates? (a) We create RFQs for the combos we want to lay and take the makers' responses (we are the quote taker), (b) we take resting/created combos on the book without an RFQ, or (c) some mix — state which, and what the platform mechanics require for each. Given the fee asymmetry in the pricer (maker_fee_mult 0.5 vs taker_fee_mult 1.0), which side of the RFQ flow should the combo NO strategy prefer, and does the answer change any Module 5 bar or blade (thresholds, the ≥600s resting-age condition, the scratch/start-time conditions)? If a bar changes, mark it [REVISION OF Module 5] with old value, new value, and basis, per your revision convention.

## Chunk 3 of 3

Q3 — The +12.5c figure. Your Module 5 carries two figures: the WHY line gives "+9.0c/contract gross on Kalshi combos >10m post-creation," and section 5.1 says the old same-game block "blocked the +12.5c/contract segment." In your Nov 18 audit answer you gave +12.5c a partial origin (Nov 11 consult: +9.0c on >10m resting prints, +12.5c on SGP lay-at-market); we could not verify that origin in our records. State precisely what quantity +12.5c claims: which population of combos, which side of the trade (maker quote, taker lay, or other), measured against what benchmark (creation price, followup trade price, deconstructed fair, or other), and gross or net of Kalshi fees. Define it tightly enough that the first production tape grading can compute exactly that quantity and report it as confirmed, refuted, or unmeasurable on the tape we actually bank. If the figure cannot be defined that tightly, say so and withdraw it as a planning number.

Answer Q1, Q2, Q3 in order. Packet complete.
