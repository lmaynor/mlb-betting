# Verification — RUL-20261118 RFQ taker clarifications (Nov 18, 2026)

Checked against: today's audit memo (~/workspace/beezy/rfq-taker-testing-2026-11-18.md), the packet (~/workspace/beezy/argon-packets/rfq-taker-clarifications-2026-11-18.md), and repo facts established in the audit. Verbatim: RUL-20261118-rfq-taker-clarifications-verbatim.md (same folder). Chat: "Kalshi RFQ Taker Engine Audit", https://gemini.google.com/app/d5bb384f024b67ad, delivery verified in the notebook's Past chats list. Note: the chat ran on Hydrogen (no Argon mode was offered in the selector).

## Consistent with our records
- Fee math throughout (0.07 · P(1 − P); maker_fee_mult 0.5, taker_fee_mult 1.0) matches PricerConfig as audited. His worked fee examples (0.0063 at Ask_NO 0.90; 0.0173 vs 0.0087 at 0.55) recompute correctly from that formula.
- All packet-sourced citations (n=5 grading, demo tape counts, contracts_fp = 0, missing KXNBA1Q / KXNCAAFGAME) are accurate, and he explicitly withdrew earlier claims that treated a larger settled sample as existing.
- Q1's protocol parameters (14/21-day window, N_eval ≥ 1,500, N_fire ≥ 250, pass ≥ +2.0c with clustered lower CI > 0, early kill at ≤ −4.0c on N_fire ≥ 100) are all labeled [Argon estimate] with bases stated. They are design choices, honestly labeled, not measurements.
- Channel 2 mechanics (rfq_created WebSocket, quote submission, 3-second last-look on acceptance) match the audited maker daemon's design. Endpoint URL strings were not re-verified character-by-character this turn.

## Unverified — do not rely on these numbers
Despite his opening commitment to label every non-packet number, several specific figures appear WITHOUT the [Unverified — not in packet] label and are not in the packet:
- Q3 provenance: "169,186 combos / 76,246 quote-pass pool" (Nov 11 replay). Our banked pull is 210,499 combos (208,272 traded) per the audit. 169,186 may be a filtered subset of that corpus, but no record checked supports the exact counts. UNVERIFIED.
- "−21.5c/contract across the pooled n = 450 would-fill set" (RFQ-fill-conditioned grading). A figure of this kind could exist in the maker replay's QUOTE pass, but the value and n are UNVERIFIED.
- Q2: "−40.58c/contract unguarded" immediate-creation adverse selection. UNVERIFIED.
- Q2: "+0.01c at responder bids in our prior tape analysis." UNVERIFIED.
- Q3: the original figure's 95% CI "[−2.4c, +17.7c]" and the claim it predates "PR #212 matching fixes." UNVERIFIED (PR #212's existence is plausible; the fixes and CI are not in any record checked).
- Q2 platform mechanics: that a created combo ticker persists as a tradeable book carrying resting YES bids (Bid_YES) deep enough to IOC against. Our records show followup trades on created combos and last traded prices on settled combos — not resting book depth. UNVERIFIED as stated, and Channel 1 of his design depends on it; it needs a direct platform check before the live loop is built around it.

## Tensions and decisions for Luc
1. Q1's pre-accrual coverage gate (do not start the judgment clock until KXNBA1Q / KXNCAAFGAME are wired in or excluded and coverage ≥ 25%) was written against the packet, before Luc's conservative-defaults doctrine of the same afternoon (cross-venue reference, then a measured conservative default with the leg flagged; non-sports stays gated). Under the doctrine, assumed-leg combos become evaluable as a flagged class and the gate's premise changes. Recommendation: the doctrine governs; amend the protocol so assumed-leg fires grade as their own class with their own floors rather than blocking the clock.
2. His floors (N_eval ≥ 1,500, N_fire ≥ 250, G ≥ 10) may already be reachable on the banked settled pull — the full-bank grading run in flight (Nov 18) will say. Applying his tape protocol to banked data (last-trade-price proxy caveat) for a first judgment is Luc's call.
3. The +12.5c outcome is the clean one: the quantity is now defined tightly enough to test (SGP combos, lay-at-market, gross, vs settlement, with confirm/refute/unmeasurable criteria), AND he withdrew it as a planning number, replacing the planning baseline with the Q1 pass bar (+2.0c net, +2.25% collateral ROI). Adopt the withdrawal; treat the defined quantity as a test target for the first tape grading, with its provenance counts flagged unverified above.

No code, bars, or configs were changed from these answers.
