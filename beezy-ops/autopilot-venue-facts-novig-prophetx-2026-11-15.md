# Autopilot venue facts: Novig and ProphetX — Nov 15, 2026

Purpose: the factual layer for the Autopilot design consult (users connect their own venue accounts by API key; beezy's executor places bets for them). Every claim is sourced. Where a fact could not be established from public sources it is marked UNVERIFIED, with what would settle it.

A note on sources: official docs are docs.novig.com and docs.prophetx.co. The predictefy blog posts (blog.predictefy.com) are third-party summaries of those docs and are used only where they quote the official docs; the synpath GitHub docs are a third-party open-source adapter built against both APIs and are flagged as third-party wherever used.

---

## NOVIG

Novig is the trading name of Ludlow Exchange, LLC, a CFTC-designated contract market (DCM); the real-money exchange launched Aug 4, 2026. Source: agentbets.ai review summarizing the launch (https://agentbets.ai/prediction-markets/novig/) and Novig's own federal court filing (storage.courtlistener.com, Case 4:26-cv-01780), which states the CFTC designated Novig as a DCM on June 16, 2026 and that no FCM may intermediate transactions or carry customer accounts.

### 1. Public/developer API

YES — a full public trading API exists, and it is new. The current API is v3, documented at https://docs.novig.com (Overview page: "Trade sports contracts on the Novig exchange through our API"). Production host `https://api.novig.com`; Paper (play-money) host `https://api.paper.novig.com` (predictefy, quoting the docs: https://blog.predictefy.com/novig-api).

What it can do (docs.novig.com/api/api-keys and the endpoint table in https://blog.predictefy.com/novig-api):
- Market data: public routes under `/v3/public` for events, markets, order books and trades need no key, throttled per IP. Any key reads the catalog and market history.
- Order placement: `POST /v3/orders`, `POST /v3/orders/batch` (up to 256 orders, all-or-nothing), requires a `trading` key.
- Order cancel: `DELETE /v3/orders/{id}`, `DELETE /v3/orders` (all, optionally filtered), requires a `trading` key.
- Account/balance reads: `GET /v3/portfolio/fills`, `/positions`, transactions and PnL routes; the management key "reads every wallet: orders, fills, and positions."
- Streaming: one WebSocket (`GET /v3/ws`) carries the order book, trades, and the private orders/positions channels (docs.novig.com/api/streaming/connection).

Important context: as of September 2026 there was NO published Novig trading API — the agentbets.ai review dated to that period states "no official public trading API" and that Novig prices were reachable only read-only via The Odds API. The v3 API and its docs are a recent launch (docs pages updated Nov 12, 2026). Any older research saying "Novig has no API" is stale.

The deprecated predecessor (NBX API, OAuth 2.0 client credentials, keys requested from Novig) is filed under a deprecated section of the docs (predictefy). That is presumably the integration class beezy's NOV-01 paper executor was built against or alongside; the public record cannot confirm which surface NOV-01 uses — what matters for Autopilot is the v3 model below.

### 2. Key model

Users mint their own keys. This is the central fact, and it is well designed for delegation (docs.novig.com/api/api-keys, read in full):

- Two key kinds. A **management key** (scope `management`): created by the user in the web app at Profile → Settings → Novig API. It opens, funds, and labels subaccounts, creates and revokes all other keys, and reads every wallet. It can NEVER place orders ("Orders: No, Money: Yes"). One live per trader.
- A **trading key** (scope `trading`): one per subaccount, created when the subaccount is opened (`POST /v3/account/subaccounts`, signed by the management key). It places and cancels orders and streams the book and fills. It can NEVER move money ("Orders: Yes, Money: No").
- Read-only variants exist: `management::read` and `trading::read` scopes ("A `trading::read` key can read but can't place orders, so it fits a read-only integration" — docs.novig.com/affiliates/odds-screens).
- Keys are asymmetric keypairs (Ed25519, or P-256). The private key is generated in the user's browser, shown once, and Novig stores only the public half: "We receive only the public half of each keypair" / "Novig shows it once and never holds it." Requests are signed with `Novig-Key-Id`, `Novig-Timestamp`, `Novig-Signature` headers (scheme NOVIG-V3).
- Scoping is structural, not a checkbox: where a key is created decides its scope, no key can create a key above itself, and "a leaked read or trading key can't escalate."
- Revocation is instant-ish and user-controlled (Profile → Settings → Novig API, or `DELETE /v3/keys/{id}`); keys can carry an `expiresAt`.
- Withdrawal: a trading key cannot move money at all — that is explicit. Whether the MANAGEMENT key can withdraw funds off-platform is UNVERIFIED: the docs describe it funding and transferring between subaccounts/wallets, and no external-withdrawal route appears in the documented surface. What would settle it: the docs' account/transfers pages read in full, or asking developers@novig.com. For Autopilot this is secondary, because the design below only ever needs a trading key.

So the delegation pattern is clean: the user creates a subaccount, generates a trading keypair, keeps their management key to themselves, and hands beezy ONLY the trading key's private key. Beezy can then trade that one subaccount's balance and nothing else — it cannot touch the user's other subaccounts, cannot move money, and the user can revoke the key at any time from their own Profile page.

### 3. Third-party execution and automation policy

- Automation is the API's stated purpose: the docs are written for programmatic traders, with per-key token-bucket throttles (place: burst 256, refill 8/sec; cancel: burst 256, refill 16/sec; over the limit returns 429 — via predictefy quoting the docs, and the docs' own changelog confirms per-subaccount throttles and tiers).
- Whether Novig's terms/rulebook permit a third party to trade on a user's behalf (as opposed to the user running their own bot with their own key) is UNVERIFIED from public sources. No public page found states either permission or prohibition. Two cautions: (a) Novig's promotion terms (via vegasinsider.com) prohibit claiming promos "through an API or any automated tool" — promo-specific, not a general automation ban; (b) as a non-intermediated DCM whose designation order bars FCM intermediation, Novig may treat "trading another person's account" differently from "the person trading via software." What would settle it: Novig's Rulebook / API terms of use, or a direct question to developers@novig.com (the address the docs give for liquidity-provider onboarding).
- THE PRACTICAL GATE — geolocation (docs.novig.com/api/api-keys, "Location checks"): every signed route runs two checks and returns HTTP 451 on failure. (1) IP check: refuses requests from a restricted state or via VPN/proxy/Tor; a data-center IP is explicitly fine. (2) Companion check: refuses placement if the KEY HOLDER's last device geolocation (from the Novig app) is missing, stale (a placement refuses one older than a few days; the changelog names the failure `GEOLOCATION_EXPIRED` and provides `GET /v3/account/geolocation` to read when a user's keys stop placing), or from a restricted state. Cancels skip both checks. Consequence for Autopilot: beezy's servers can place the orders, but each user must periodically open the Novig app so their device geolocation stays fresh, or their placements start failing with 451 while cancels keep working. This is an operational requirement the product has to design around (detect 451s, prompt the user to open the app), not a blocker.

### 4. Account and access constraints (US users)

- KYC: production requires passing Novig's identity check before API use; Paper skips it and starts every account with $10,000 play money (predictefy, quoting docs; the docs' LP page also runs identity first).
- Restricted states: Arizona, Michigan, Nevada (docs.novig.com/api/api-keys). Note Missouri is litigating against Novig (the court filing above) — state availability is a moving target.
- Age: participants must be at least 21 (Novig Rulebook Chapter 14, as quoted in Novig's own court filing).
- Account shape: one trader account, up to 5 live subaccounts per the predictefy summary (docs' limits table lists higher caps for keys/subaccounts — the docs table read shows "Live subaccounts per trader: 400" in a partially garbled render; the 5-subaccount figure is from predictefy. Treat the exact subaccount cap as UNVERIFIED, low-stakes for design).

### 5. Order mechanics

- Every order names an outcome and is a bid to buy it; a bid on one outcome is liquidity for the other at 1 − price. Prices are probabilities sent as strings. Source: docs via predictefy ("Every resting order on Novig is a bid to buy an outcome").
- Order types: limit ("Make") and market ("Take") in Novig's own vocabulary (sportsindex.io guide, citing Novig Support pages: https://www.sportsindex.io/guides/limit-orders-vs-market-orders). Limit orders rest on the book; market orders execute immediately against resting liquidity.
- Expiry: orders can carry an expiry (`expiresAt` appears on order events, docs.novig.com/api/streaming/private). Pregame limit orders are cancelled when the event goes live (cancel reason `GO_LIVE`), or at the set duration, whichever comes first; live orders last until their duration or the end of the game.
- Minimum size: order quantities are in contracts (1 contract pays $1.00); third-party adapter docs (synpath, https://github.com/synpath-ai/synpath/blob/HEAD/docs/trading.md) state sizes of 0.01 contract. A minimum order size from Novig's own docs is UNVERIFIED — settle from the docs' orders page or OpenAPI document.
- Fees (docs.novig.com/fees, official): a single trading fee on one side. Fee = c × P × (1 − P) × N, charged per fill on the execution price. Makers pay NO fee and may earn a Maker Credit (25% of the taker fee collected, effective Oct 22, 2026). Takers pay only while the event is LIVE on straight contracts, coefficient c = 0.06 (peaks at $1.50 per 100 contracts at even money). Pregame straight trades are free for both sides. RFQ/parlay contracts use c = 0.10 and are charged regardless of liveness. No minimum fee; sub-cent amounts are charged exactly.

### Novig verdict inputs

- User-key autopilot is mechanically possible TODAY on the v3 API, and the key architecture looks purpose-built for safe delegation: the user hands over only a trade-only, single-subaccount, revocable private key that cannot move money.
- Open facts: (1) third-party-on-behalf permission in the Rulebook/API terms (UNVERIFIED); (2) the companion-geolocation freshness requirement makes "set and forget" leaky — placements die a few days after the user last opened the Novig app; (3) whether NOV-01's existing integration is on v3 or the deprecated NBX surface (internal fact, not public record).

---

## PROPHETX

ProphetX (Prophet Exchange) is a US sports prediction-market exchange, CFTC-approved for nationwide operation in 2026, available in all states + DC except Nevada, 18+ (Covers, verified Nov 13, 2026: https://www.covers.com/daily-promos/prophetx-promo-code-nfl-mlb-wnba-8-6-2026).

### 1. Public/developer API

YES, but partner-gated, not self-serve for end users. Three APIs, documented at https://docs.prophetx.co (via the docs and https://blog.predictefy.com/prophetx-api):
- **Trading API** — for algorithmic traders and market makers: markets, prices, orders (submit/cancel), positions, and the account's cash balance, with WebSocket updates. Production base `https://cash.api.prophetx.co/partner`; sandbox `https://api.sandbox.prophetx.dev/partner` with demo funds. FIX 4.4 / 5.0 order entry also exists for market makers, logging on with the same key pair.
- **Parlay API** — for market makers quoting parlays.
- **Market Data API** — read-only, for aggregators/terminals; one affiliate key issued by ProphetX's team (hello@prophetexchange.com), sent as the raw `Authorization` header (docs.prophetx.co/docs/market-data-integration).

Access is by application: submit ProphetX's New Access Request form; once the account is approved for API use, the user creates a token under Menu → API Integration. The docs state plainly: "The Trading API is not yet open for public self-serve signup" (Direct Linking guide, below).

### 2. Key model

- A token is an **access key + secret key** pair. The secret is shown once at creation. `POST /auth/login` exchanges the pair for a short-lived bearer access token (~10–20 minutes; the docs' two pages differ slightly — 20 min in the Integration guide, 10 min in the synpath adapter docs) plus a longer-lived refresh token (~3 days). Requests themselves are unsigned ("ProphetX signs nothing — a key pair buys a bearer token" — synpath).
- Up to 20 key pairs per account; session limits are enforced per access key (docs.prophetx.co/docs/integration).
- Scoping: the Trading API key pair trades the account it belongs to; there is no documented read-only trading-key variant (the read-only surface is the separate Market Data affiliate key, which is ProphetX-issued, not user-minted). No documented subaccount structure or trade-only-vs-money split like Novig's.
- Withdrawal: no withdrawal endpoint appears anywhere in the documented Trading API surface (orders, positions, balance reads). Whether the key pair can initiate withdrawals is UNVERIFIED — nothing found says it can; settling it requires the full Trading API reference or asking ProphetX (marketmaking@prophetexchange.com). Working assumption for design: trade-only in practice, unproven on paper.
- Record-keeping: ProphetX reminds API users they "must keep records of all activity through the key for at least five years" (via predictefy's walkthrough of the official onboarding).

### 3. Third-party execution — the decisive section

ProphetX has a purpose-built partner pattern for exactly our use case, the **Direct Linking Integration** (docs.prophetx.co/docs/order-aggregator-integration-with-the-prophetx-trading-api, read in full), and it explicitly FORBIDS the server-side key-holding design:

- The sanctioned architecture: the user logs in (with 2FA) inside the aggregator's app ON THEIR OWN DEVICE; a trading key/secret is generated and "stored on the user's device only"; orders are submitted **directly from the client** using the user's own key/secret; a geolocation check runs before every order; the aggregator's backend uses ONLY its own market-maker account for fixtures and order-book data and "never holds or uses an individual user's key/secret."
- The prohibited architecture, in the docs' own words: a backend that stores the user's email/password, calls auth/login itself on the user's behalf, holds the user's access_key/secret, or submits orders on the user's behalf "breaks something" on every line — "it violates the security requirement below, it bypasses the 2FA flow... a compromise of your backend is a compromise of every linked user's ProphetX account." Integrations found doing this "will not be certified, and existing production access can be suspended until it's remediated." Certification with ProphetX is required before going live (Step 7).
- Consequence: a beezy server-side executor holding ProphetX user keys (the KalshiEdge-style vault model) is not a gray area at ProphetX — it is the named anti-pattern. The compliant shape is client-side execution: beezy's app/site on the user's device holds the key in the device keychain and submits the order; beezy's servers supply signals and market data but never touch the key or the order.
- One nuance: the guide's flow is user-present (the user clicks and places a $10 order in the walkthrough). Whether a certified Direct Link integration may submit orders UNATTENDED (autopilot-style, no user present at the moment of the order) from the client is UNVERIFIED — the docs neither bless nor ban it explicitly. What would settle it: asking ProphetX during the certification conversation.
- On the horizon: "Universal API Access" — self-service API key generation from account settings — is announced as coming soon in the same guide and "will become the preferred way" to link accounts once it ships. Not yet live per the docs.

### 4. Account and access constraints (US users)

- Available in all states + DC except Nevada; 18+ (Covers, above). CFTC-approved nationwide model in 2026.
- Trading API access requires ProphetX approval of the account for API use (application form), plus the aggregator's own separate market-maker account for any partner integration; sandbox requires registration with 2FA (docs.prophetx.co/docs/integration).
- Geolocation: a `check-ip` geolocation check must pass before every order in the Direct Link flow (Direct Linking guide, Step 5).

### 5. Order mechanics

- Buy-only instruments: there is no side flag and no sell; every outcome is its own tradeable instrument identified by `strike_id`, and you always buy it. To take the other side you buy the opposing outcome's instrument. Prices are American odds. (docs.prophetx.co/docs/integration and market-data-integration.)
- Order types (via the synpath adapter docs built on the official Trading API reference, https://github.com/synpath-ai/synpath/blob/HEAD/docs/trading.md — third-party, flagged): limit orders rest GTC until filled or cancelled; `ALO` (Add-Liquidity-Only / post-only) rests as maker only and is wiped if it would have crossed; market orders go as fill-or-kill-style at the stated worst accepted price (fills what's available, rest cancelled ~2 seconds after the last fill); no all-or-none FOK, no GTD expiry. An order whose event goes live is wiped, as are two orders from one account that would cross each other. `external_id` is the idempotency key (ProphetX's `client_order_id` equivalent); duplicates are refused.
- Minimum size: stake is counted in USD, minimum $1 per order (synpath, third-party). UNVERIFIED from ProphetX's own docs.
- Fees (ProphetX help center, as reported by Covers, Nov 2026): straight trades carry a 2% trading fee on net gains per market; parlay trades 0% on net gains. (ProphetX marketing in late 2025 advertised a cut from 3% to 1% commission; the current help-center figure via Covers is 2% on net gains for straights. Treat 2%-on-net-gains as current, and re-verify against the help center before pricing anything on it.)
- Rate limits: Trading API capped at 50 requests/second per the error reference (via predictefy); live-session limits are per access key.

### ProphetX verdict inputs

- The API exists and users can mint trading key pairs, but the only sanctioned third-party pattern is Direct Link: keys on the user's device, orders from the user's device, certification required, and server-side key custody is an explicitly named, certification-failing anti-pattern.
- Open facts: (1) whether unattended (true autopilot) client-side order submission is permitted under Direct Link certification (UNVERIFIED); (2) whether the trading key pair can withdraw (UNVERIFIED, no documented withdrawal endpoint); (3) Universal API Access timing (announced, not live).

---

## Side-by-side

| | Novig | ProphetX |
|---|---|---|
| Public trading API | Yes, v3, self-serve keys | Yes, application/approval-gated |
| User mints own key | Yes, in Profile settings | Yes, after account approved for API use (Menu → API Integration) |
| Credential | Ed25519/P-256 keypair; Novig holds only the public half | Access key + secret key → bearer token |
| Trade-only key exists | Yes, by design: `trading` scope, Money: No | No documented scoped variant |
| Key can withdraw | Trading key: no (explicit). Management key off-platform withdrawal: UNVERIFIED | UNVERIFIED (no documented withdrawal endpoint) |
| Server-side third-party execution | Mechanically supported; terms permission UNVERIFIED | Explicitly prohibited (Direct Link docs); client-side only, certification required |
| Automation policy | API built for it; per-key throttles | API built for it (MM focus); 50 req/s cap |
| Location enforcement | 451 checks: request IP + user's device geolocation freshness (AZ/MI/NV restricted) | check-ip geolocation before every order (all states + DC excl. NV) |
| Fees (sports) | Maker 0; taker 0 pregame, 0.06·P·(1−P) live only | 2% of net gains per market (straights), 0% parlays |
| Order types | Limit (Make) / market (Take), optional expiry, pregame orders die at go-live | Buy-only limit GTC, ALO post-only, market as fill-or-kill at worst price; no GTD |
