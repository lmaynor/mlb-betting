# RFQ flow intel — $10 preview RFQs and repeat-request flagging (Nov 24, 2026)

Source: Luc, Nov 24, 2026 (this chat). Verified the same morning against our own banked demo tape.

## Luc's intel

1. Before a user attempts to place a bet, Kalshi sends an RFQ for **$10.00 every time the user adds a leg to their parlay**. These are construction previews, not necessarily genuine requests. Recommendation: **filter by dollar amount**.
2. Monitor RFQ activity over **rolling 10-minute intervals** to identify user IDs consistently spamming requests; automatically flag and filter those users so we do not waste resources quoting them.
3. Luc's read: the flow is massive.

## Verification against the demo tape (Kalshi/rfq_tape/demo/, Oct 26, 2026)

- The tape already records both fields the filters need: `rfq.target_cost_dollars` and `rfq.creator_id` (hashed). No tape-schema addition is required for these two filters (unlike q_kalshi / per-leg stress fields, still missing per the Nov 24 recorder audit).
- Sample: 2 tape files ≈ 30 seconds of prime-time flow (Sat Oct 25, ~7:20 PM CT): **17 RFQs (~34/min)**, 6 unique creators.
  - **6 of 17 (35%) carry target_cost_dollars exactly "10.0000"**; the visible $10 example has contracts_fp "0.00" — a preview, not a sized request. The other 11 records carry no target_cost_dollars field at all (contract-sized requests, e.g. contracts_fp 64.18) — so the filter keys on the exact $10.00 value when present; a missing field is a different class, not a preview marker.
  - **Repeat-request behavior is plainly visible:** top creator fired 6 requests in the 30s slice, second fired 5 — both re-firing the same combo. At those rates a single creator produces 100+ requests per rolling 10-minute window.
- Caveat: one 30-second slice, directional only. The production recorder's first days will give the real distribution (that measurement is now a Day-1 burn-in item).

## Staged filter spec (draft, pre-Window-1)

1. **$10 preview filter:** an RFQ with target_cost_dollars == 10.00 is tagged `preview_10` on the tape, excluded from quoting and from the Window 1 judgment population (N_eval / coverage denominator), still recorded so flow composition stays measurable. Because this changes the judgment-population definition, it joins the pre-registration amendment drafts for Luc's ratification alongside items 10 / 13 / 16 of RUL-20261123.
2. **Repeat-request flagging:** rolling 10-minute window per creator_id. DRAFT parameters (Luc to set the numbers): flag at ≥60 requests in a window sustained across 2 consecutive windows; flagged creators are recorded but not quoted until their rate clears. Flag state is an intake/quoting policy, not a locked admission parameter.
3. Both filters sit at intake, before the judgment population; neither touches any locked Window 2 parameter value.

## Open items

- Luc: the flag threshold numbers (draft above), and ratification of the $10 exclusion with the other amendment drafts.
- Recorder provisioning (with Luc's production keys): add "measure the $10-preview share and top-creator rates on live flow" to the Day-1 burn-in checks.
