# Polymarket US API path prep — OPS-69 report

Built Dec 6-7, 2026 at the owner's explicit direction ("Prep Poly
the same way anyway"), on the OPS-68 (ProphetX) prep pattern. PREP
ONLY: no funding, no key generation or handling, no orders, no
outbound contact. The deliverables live in this directory:
API-RECON.md, OWNER-STEPS.md, WHAT-WOULD-TRADE.md,
SUBMIT-PACKAGE.md, and client/ (read-only skeleton, fixtures,
tests).

## The baseline, unsoftened

Our Dec 4 catalog check against the PMUS recorder meta (195,826
markets) found game markets only — moneyline, spreads, totals,
futures — and **no player props**, so neither proven edge (the NHL
SOG landed configuration, the rebounds canary) can trade there
today. OPS-43 verified the same finding three ways and counted
**zero joinable pairs** between the catalog and our own-model
probabilities. Game-line models have never beaten the market
head-on in any sport. This prep therefore builds **optionality and
the manual one-off path, not a canary with a proven family** — there
is no admitted family to canary. The full admission analysis,
including the exact evidence that would change the verdict, is in
WHAT-WOULD-TRADE.md.

## What is ready

- **API reconnaissance (API-RECON.md).** The governing API for US
  accounts is the Polymarket US **Retail API** (QCX LLC, the
  CFTC-regulated venue) — not the global CLOB. Keyless public
  gateway (`gateway.polymarket.us`) for market data; signed
  authenticated API (`api.polymarket.us`) for orders/portfolio.
  Auth is an **Ed25519 keypair** (Key ID + Secret Key from
  polymarket.us/developer; signature over timestamp + method +
  path; three `X-PM-*` headers). Fees from the official schedule:
  API taker Θ = 0.0695 flat (≈ $1.74/100 contracts at p = 0.50);
  the 70% API taker rebate is post-trade and never netted into gate
  math. Rate limits: 25 req/s per source IP on the official limits
  page (20/s per key in the orders docs; stay under 20). **No
  sandbox exists** — the authenticated preview endpoint is the only
  rehearsal.
- **Read-only client skeleton (client/).** Documented Ed25519
  signing for authenticated reads, keyless market/BBO/book reads,
  credentials referenced by Secret Manager entry **name** only, and
  an order stub that raises behind the deliberate-enablement lock
  (ships locked; refuses even unlocked — owner-run only). Tests:
  **10/10 pass**, offline, fixtures + fake transport, including a
  signature-verification test against the documented message format.
- **Live smoke call — PASSED.** A public unauthenticated endpoint
  exists (the gateway), and the skeleton was exercised against it
  on Dec 7, 2026: market list returned; a live market's BBO read
  back MARKET_STATE_OPEN with bid 0.5020 / ask 0.5480; the book
  payload shape was verified against the live response and the
  fixture corrected to match (levels under `marketData`, asks under
  `offers`). One gateway quirk recorded: the default market-list
  order is oldest-first and `active` stays true on closed markets —
  filter on `closed` and page, as the OPS-27 recorder already does.
- **Owner steps (OWNER-STEPS.md)** and the **one-command submit
  package design (SUBMIT-PACKAGE.md, design only)** — the manual
  one-off path, wrapping the already-working owner-run tools
  (`pm.py preview`, `submit_order.py`).

## Waiting on the owner

- **Fund the account in the app** and **generate the key pair** at
  polymarket.us/developer (secret shown once; revoke any stale key
  from the earlier attempt in the same visit).
- **Deliver the keys via the secure flow** into the existing Secret
  Manager entries `polymarket-us-key-id` and
  `polymarket-us-private-key` — both verified to exist tonight and
  both still empty (names listed only; no values were read, and
  none exist to read). Plainly: keys never travel in chat, email,
  or files.
- **The capital-split decision.** Recommendation in OWNER-STEPS.md:
  fund one-off size only ($100-$250). No admitted lane exists to
  consume more.
- After "keys are in": the first authenticated call is a read-only
  smoke (positions/balances) plus the reconcile-flat check — the
  agent side runs it, the owner does not need to do anything else.

## Waiting on Nex (Dec 14, 2026)

- Public reporting attributes the Dec 14 **Nex** engine switch to
  the **global** platform's CLOB and does not confirm Polymarket US
  applicability; our internal record treats Dec 14 as a PMUS regime
  break. Position taken: **unconfirmed either way, re-verify
  regardless.** Every fact in API-RECON.md is pre-Nex.
- The post-Dec 14 re-verification list is short and mechanical:
  re-run the client smoke call, re-read the official fee page,
  check the Polymarket US changelog, and re-run the OPS-43 catalog
  census (props appearing post-Nex is an admission event — see
  WHAT-WOULD-TRADE.md). No first order, manual or otherwise, should
  be treated as live until that pass is done.

## Dependencies and fences

- **Recorder dependency (not changed by this prep):** the OPS-27
  PMUS recorder is the census source for every admission check, and
  OPS-67 found it stalled four times on Dec 6 under a watchdog that
  pages and never restarts; its fleet hard stop is Dec 16, 2026.
  If the recorder dies, the admission checks go blind — flagged
  here as a dependency only, per the fence; no recorder changes
  were made.
- **Existing code stands:** the OPS-27 venue package (recorder,
  crosswalk, dark order path with its own triple lock) and the
  ~/workspace/polymarket-us/ tools are untouched by this prep. The
  skeleton cross-references them rather than replacing them.
- Fences honored: no funding, no key handling, no orders, no
  contact with Polymarket, no secrets in any file (the only
  credential material anywhere in this directory is a throwaway
  test key generated inside the test suite).
