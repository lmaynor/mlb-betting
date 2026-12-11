# Packet — RFQ taker: admission ordering, cap redesign, rotten-leg flag, claimed-ROI calibration

Consult date: Nov 19, 2026. Reviewer: Argon/Neon (web lane). Please hold until you have the complete packet; it is a single message.

## Labeling discipline (standing, agreed Nov 18)

Label every number in your answer one of three ways: traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". An unlabeled number is treated as unverified on our side. If your answer changes any value, threshold, or default from a prior ruling of yours (Module 5 as specced, or your Q1 protocol in RUL-20261118-rfq-taker-clarifications), tag it inline [REVISION OF ...] with old value, new value, and basis, and add a Supersedes/Revisions block at the top of the ruling.

## 1. The decision this consult informs

The Kalshi combo NO taker (RES-12 Module 5) was graded on the full banked settled-combo pull (memo: rfq-taker-fullbank-grading-2026-11-18.md). The bars sorted profitably, but three machinery defects are now measured: **cap admission is first-come and admitted a worse subset than the fire set; the scanner's claimed ROI magnitudes are uncalibrated; the Blade 1 rotten-leg flag does not discriminate.** This consult designs the NEXT judgment window's admission, cap, flag, and calibration machinery.

## 2. FENCE — read first

Your Q1 judgment protocol (RUL-20261118) is **frozen for the current accrual window**: 14 calendar days across G ≥ 10 game days (hard Day-21 read), floors N_eval ≥ 1,500 and N_fire ≥ 250 (no day > 25% of fires), PASS = mean settled net P&L ≥ +2.0c/contract with game-day-clustered 95% lower CI > 0 AND collateral-weighted net ROI ≥ +2.25% AND realized-vs-predicted NO win-rate calibration ≥ −1.5pp; early KILL at N_fire ≥ 100 / G ≥ 5 with mean ≤ −4.0c; KILL also at mean < +0.5c at N_fire ≥ 250 or a ≤ −2.0c unfiltered-pool baseline with no slice clearing +2.0c; ADJUST branch permits at most two pre-registered parameter changes, re-judged on a fresh 14-day window. **Nothing in this consult moves those frozen bars.** Your answers design Window 2 machinery, to be pre-registered before Window 2 begins. Note also that the banked-pull grading below is NOT the protocol's production tape: the bid is a last-traded-price proxy, the sample is cadence-selected, and the production recorder does not exist yet (provisioning is Luc's separate call). Treat the grading as design evidence, not as a Window 1 verdict.

## 3. Evidence (traced to the full-bank grading memo)

Population: traded Kalshi combos, 2–4 legs, every leg in an NBA/NHL/NFL full-game prop or game-line series; close days Oct 16 – Nov 2, 2026; settled mode; snapshot max age 120 min.

- Funnel: 35,491 evaluable-population fixtures → 30,398 attempted → **2,068 fully evaluated → 533 fires at the Module 5 bars → 188 admitted after Blade 4 caps**.
- Admitted fires graded (pnl = (0 if YES else 1) − ask_no − taker fee at mult 1.0): mean **+0.1267/contract**, aggregate ROI **+23.1%** on collateral (ask + taker fee), NO takes won **127 of 188**. Positive on 12 of 15 close days; top day 21.9% of P&L. The 188 admitted fires rest on 98 distinct game events; the top game touches 29 admitted legs (rows are not independent).
- **All 533 fires graded cap-free: mean +0.2388/contract, aggregate ROI +39.7%.** The caps admitted a *worse* subset than the fire set as a whole. Admission is first-come in time order: early fires eat the caps and later, better fires are refused. Extreme case: **Oct 23 — 195 fires, only 14 admitted.**
- Module 5 bars as specced: fire at ROI_no_taker ≥ +3.0% AND per-contract edge ≥ 0.025. **Blade 4 caps as specced: $75 per player, $150 per game, $15 per combo.**
- **Claimed vs realized:** mean scanner-claimed `roi_no_taker` on admitted fires was **8.44** (i.e., +844% claimed) against **+23.1% realized**. The bars sort; the magnitudes behind them are far too confident — uncalibrated as a sizing or ranking signal.
- **Rotten-leg flag:** **500 of 533 fires carried a Blade 1 rotten-leg flag** (an annotation; it does not block). The flagged set still profited. Per the memo: either the flag is too loose to mean anything, or rotten legs are not what loses money here. As implemented it does not discriminate.
- Fire-reason context on the 2,068 evaluated: ROI_BELOW_0.030 on 1,503; EDGE_BELOW_0.025 on 1,423; GAME_TOO_CLOSE 156; cannibalistic 12.
- Coverage caveat that bounds everything: only 3,980 of 208,272 traded combos (1.9%) are fully priceable at creation; the binding constraint is point-in-time snapshot density inside covered families, not the scanner. Evaluation yield by day swung 0.0%–28.8% with banking cadence.

## 4. Questions

Q1. **Admission ordering.** When a day's fires exceed what the caps admit, in what order should fires be admitted? Rank the candidates and pick one (or a composite): (a) claimed ROI/edge as-is, (b) calibrated edge (per Q5), (c) per-contract edge in cents rather than ROI, (d) correlation-aware diversification (penalize stacking fires on the same game/player before raw edge), (e) time order within edge tiers. State what the ordering optimizes and what it sacrifices, given the Oct 23 evidence (195 fires → 14 admitted, and the refused set outperformed the admitted set).

Q2. **Cap redesign.** Keep, reshape, or replace the $75/player, $150/game, $15/combo structure for Window 2? Consider: per-day collateral pools with per-game sub-caps; caps denominated in contracts vs dollars; a same-game correlation treatment (the top game already touches 29 of 188 admitted legs — is a game cap even the right unit, vs a cap on shared-leg exposure?). Any new dollar figure must carry your estimate label and basis.

Q3. **What was the rotten-leg flag meant to catch?** Reconstruct the failure mode Blade 1's rotten-leg flag exists to prevent (a leg whose fair is unreliable — stale snapshot, thin book, mapping risk — dragging an otherwise-good combo). Then judge: is the concept sound but the implementation too loose (500/533), or is the concept itself wrong for this flow given the flagged set profited?

Q4. **Repair or replace the flag.** Specify a discriminating replacement: what observable, at fire time, separates legs that actually degrade combo outcomes? Give the measurement protocol on banked data (population, statistic, threshold-setting method) that would validate the replacement before it is allowed to block or de-rank fires — and state what flag rate on fires would be evidence it discriminates (500/533 ≈ 94% is the failed baseline).

Q5. **Claimed-ROI calibration.** Design the calibration method that maps the scanner's claimed `roi_no_taker` to a realized-ROI expectation usable for admission ranking (Q1) and sizing: functional form (isotonic, linear shrink toward the pooled realized mean, per-family shrink), the estimation population (graded fires only, or all evaluated combos with counterfactual grades), and update cadence. The one measured anchor: claimed mean 8.44 vs realized +23.1% on admitted fires (n=188); the cap-free fire set realized +39.7% (n=533).

Q6. **Per-family trust floors.** Should calibration be estimated per leg-family (e.g., NBA props, NFL props, game lines) with a minimum n before a family's claimed numbers are trusted for ranking — and below that n, what happens to its fires (pooled calibration, de-ranked, or excluded)? Give the floor and its basis.

Q7. **Interaction with the frozen protocol.** Your Q1 ADJUST branch allows at most two parameter changes into Window 2. If admission ordering (Q1), cap structure (Q2), and calibration (Q5) all change, does that exceed the two-change budget — or is machinery that does not move the Blade 3 bars (ROI ≥ +3.0%, edge ≥ 0.025) outside the budget's scope? State the rule you would apply, so Window 2's pre-registration is unambiguous.
