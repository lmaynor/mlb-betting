# Polymarket US — owner steps (OPS-69)

Everything on this page is **yours to do**; the agent does none of
it. Do the steps in order. Nothing here has been done yet: the
account is unfunded and the Secret Manager key entries are empty.

**Have in hand before you start:** the Polymarket US app signed in
on your phone; a funding source you can use in the app; this page.
One warning from the venue's documentation: sign in at the developer
portal with the **same method** you used in the app (Apple, Google,
or email) — switching sign-in methods can break your API key access.

1. **Confirm identity verification in the app.** Trading and API
   access are both gated on completed KYC. If verification is not
   already approved, finish it in the app first (government photo
   ID, SSN, proof of address); approval is typically minutes to
   hours.
2. **Fund the account in the app.** Amount per step 5 — read that
   first, then fund once.
3. **Create the API key pair.** In a browser, go to
   `polymarket.us/developer`, sign in (same method as the app), and
   create an API key. You will get a **Key ID** and a **Secret
   Key**. The Secret Key is shown **exactly once** — if you lose it,
   revoke the key in the same portal and create a new one. (If an
   old key from the earlier setup attempt still exists, revoke it
   as part of this step; one live key pair is the clean state.)
4. **Deliver the keys through the secure flow only.** Put the Key
   ID into the Secret Manager entry **`polymarket-us-key-id`** and
   the Secret Key into **`polymarket-us-private-key`** (both entries
   already exist, currently empty). Use the secure capture page /
   vault flow for this.

   > **Keys never travel in chat, email, or files.** Not in a
   > message to Iggy, not in a Gmail draft (that Dec 2-era idea is
   > superseded), not in a note or a screenshot. If a key ever does
   > travel one of those ways by accident, treat it as compromised:
   > revoke it at the developer portal and repeat steps 3-4.

5. **Decide the capital split.** How much of the prediction-market
   bankroll lives at Polymarket US, next to the Kalshi canary
   ($302.47) and the ProphetX prep. **Recommendation: fund one-off
   size only — $100 to $250.** Reason, plainly: no Polymarket US
   lane is admitted today (the catalog carries no player props and
   our game-line models have no proven edge there — see
   WHAT-WOULD-TRADE.md), so money beyond manual one-off size has no
   consumer. Revisit the split only when an admission event listed
   in WHAT-WOULD-TRADE.md actually happens.
6. **Say "keys are in"** (no values, just the words). The agent
   side then runs the authenticated read smoke — positions and
   balances through the signed path — and confirms the account
   reconciles flat and quiet. That is the first authenticated call
   ever made with the real keys, and it is read-only.
7. **Wait for the post-Dec 14 re-verification before any first
   order.** The platform has a regime break on Dec 14, 2026 (the
   Nex migration; US applicability unconfirmed — see API-RECON.md).
   After Dec 14 the agent re-runs the smoke call, re-reads the fee
   page, and checks the US changelog; only then is the manual
   one-off path (SUBMIT-PACKAGE.md) considered live.

Disarm / unwind at any time: revoke the key at the developer portal
(the agent's paths all go dark without it), and withdraw funds in
the app.
