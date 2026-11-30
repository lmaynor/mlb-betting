# ProphetX API check — Nov 16, 2026

Question: Luc said ProphetX "has an API now." Our Nov 15 venue research (~/workspace/beezy/autopilot-venue-facts-novig-prophetx-2026-11-15.md) found an API that existed but was approval-gated, with the Direct Link guide prohibiting server-side custody/order submission on a user's behalf. This check verifies what is true today, from ProphetX's own docs first.

## What changed: Universal API Access shipped (Oct 2026)

Luc is right on the access point. The approval gate from Nov 15 is gone:

- ProphetX changelog, Oct 7, 2026 (page updated Oct 8): "**Self-service API keys are now available to all verified accounts**, not just Market Maker accounts. Generate up to 2 live keys directly from account settings — no manual request needed. New keys start on a conservative rate-limit tier; limits are raised after you've tested in sandbox. A one-time data-retention consent is required the first time you generate a key." https://docs.prophetx.co/changelog/september-23-october-7-2026-api-updates
- "Requesting API Access" page, rewritten Oct 30, 2026: "You don't need to submit a request or wait for approval. With Universal API Access, any KYC-approved ProphetX account can generate Trading API keys directly from account settings." Key generation fails only if KYC is incomplete, the account is suspended/self-excluded, or the key limit is reached. https://docs.prophetx.co/docs/requesting-api-access
- Direct Link FAQ (updated Oct 9, 2026): "Does my user need the 'API Integration' tab enabled? No longer. Any KYC-approved, non-suspended account can generate keys (Universal API Access)." https://docs.prophetx.co/docs/direct-link-sandbox-notes-and-faq
- "Getting API Keys" walkthrough (updated Oct 2, 2026): Menu → API Integration; access key + secret key, secret shown once; key holder must keep records of all activity through the key for at least five years. https://docs.prophetx.co/docs/getting-api-keys

## 1. What the API offers

The full Trading API, unchanged in scope from Nov 15 and now behind self-serve keys:

- Market data: fixtures (tournaments, events, markets, strikes, price ladder) and real-time order book over the Talaria WebSocket.
- Order placement: submit/cancel orders (limit, ALO post-only, fillOrKill), order reads and history, matched detail. Keys are full-power — the FAQ states "Today every key can trade"; there is no read-only key variant yet (roadmap only).
- Account reads: `get_balance`, transactions, trades.
- Still separate and still gated: the Parlay API (RFQ parlay quoting; production access via Entity Onboarding) and the read-only Market Data API (one affiliate key, issued by ProphetX's team on request).
- Rate limits: self-serve keys start on a default tier of ~1 request/second on almost every endpoint including `submit_order`, with the batch endpoints (`submit_multiple_orders`, `cancel_multiple_orders`) disabled; higher tiers (next tier ~10 RPS) after sandbox testing / increased-access approval (Direct Link Environments page, updated Nov 5, 2026). Market Maker accounts keep their larger allowances (up to 20 key pairs vs 2 live keys self-serve).

## 2. Who can get access, and how

- Any KYC-approved, non-suspended ProphetX account holder, self-serve, from account settings. No application, no approval wait. Up to 2 live keys. One-time data-retention consent on first key generation.
- Higher rate tiers and parlay/RFQ production access still require Entity Onboarding / increased-access approval.
- A Direct Link aggregator still needs its own ProphetX API/market-maker account for fixture/order-book ingestion, and certification before going live.

## 3. The on-behalf restriction: STILL STANDS

The Direct Linking guide, as published today (crawled Nov 16, 2026), is unchanged on the core prohibition:

- "The aggregator's backend runs a separate integration, under the aggregator's own ProphetX account, purely to ingest market fixture data and real-time order book updates — **it never holds or uses an individual user's key/secret**."
- "**Your backend must never receive, log, or store an end user's ProphetX email/password.**"
- "**Your backend must never call `auth/login`, `send-verification-code`, or `auth/extend-session` on a user's behalf using stored credentials.**"
- The backend-holds-everything design "will not pass certification"; "existing production access can be suspended until it's remediated." Orders in a Direct Link integration are submitted directly from the client with the user's own key/secret, after a client-side geolocation check.
- Source: https://docs.prophetx.co/docs/order-aggregator-integration-with-the-prophetx-trading-api

What Universal API Access changes in that model is only how the user's key gets created. The guide's own (not yet updated) "Coming soon" box says Universal "will become the preferred way to complete Steps 1–2" — key generation moves to the user's own account settings instead of the aggregator's in-app login modal. It does not move where the key lives or who submits orders. Nothing in ProphetX's current docs permits a third-party server to custody users' Universal keys and submit orders server-side on their behalf.

One nuance: the Getting API Keys page says keys exist "to connect trading bots, scripts, or third-party tools directly to ProphetX." That blesses a user pointing their own key at their own tools/bots on their own account. It is not the same thing as a service holding many users' keys in a server-side vault, which remains the named anti-pattern.

Docs inconsistency, flagged honestly: the Direct Link guide still contains stale text ("Coming soon: Universal API Access…" and "The Trading API is not yet open for public self-serve signup") that the Oct 7 changelog, the Oct 30 Requesting API Access page, and the Oct 9 FAQ all contradict. The newer pages govern the access question; the guide's security/certification sections show no sign of having been relaxed.

## 4. What changed and when

- Before (our Nov 15, 2026 research): Trading API keys required submitting ProphetX's New Access Request form and ProphetX approving the account for API use; Universal API Access was announced as "coming soon."
- Oct 2, 2026: Getting API Keys walkthrough updated. Oct 7, 2026: changelog announces self-service keys for all verified accounts. Oct 9, 2026: FAQ confirms no API Integration enablement needed anymore. Oct 30, 2026: Requesting API Access page rewritten to "no request or approval needed."
- Secondary sources lag: agentbets.ai's ProphetX review (~Sep 2026) and predictefy's ProphetX API walkthrough (late Oct 2026) still describe application/approval-gated access. On this point they are stale relative to ProphetX's own docs; everything above is from docs.prophetx.co.

## Bottom line for the venue order

- The access barrier is gone: any verified user (including Luc, or any beezy user) can mint full Trading API keys today, self-serve. A user running their own automation on their own ProphetX account is now straightforward, and the client-side Direct Link path got easier (no in-app login modal needed to create the key).
- The server-side restriction is unchanged: a beezy executor holding users' ProphetX keys and placing orders for them server-side is still the explicitly prohibited, certification-failing pattern in ProphetX's current docs. Universal API Access does not lift it.
- So this news alone does not reorder the venue plan; it removes the "keys are hard to get" objection, not the "keys must stay on the user's device" rule. Settling whether ProphetX would certify any server-side pattern would still require asking ProphetX directly (marketmaking@prophetexchange.com / hello@prophetexchange.com).
