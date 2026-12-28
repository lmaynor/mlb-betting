# Polymarket US API reconnaissance — OPS-69

Read from public documentation and our own verified build record on
Dec 6-7, 2026. Everything here is **pre-Nex** (see the Dec 14 caveat at
the end) and gets a re-verification pass after Dec 14, 2026.

## Which API governs US accounts

The **Polymarket US Retail API**. Polymarket US is the CFTC-regulated
US venue operated by QCX LLC (designated contract market) and
QC Clearing LLC (derivatives clearing organization) — a separate
exchange from global Polymarket, with its own accounts, markets,
documentation, and API. Nothing from the global stack carries over:
no wallet, no CLOB credentials, no Polygon settlement; accounts hold
US dollars at the exchange and markets are addressed by **slug**, not
token IDs. (In-house record: OPS-27 — "a separate venue from offshore
Polymarket; different markets, different slugs, never
interchangeable.") A separate institutional Exchange Gateway (REST /
gRPC / FIX, Private Key JWT auth) exists for firms; it is out of
scope for this retail account.

Two hosts:

| Surface | Host | Auth |
| --- | --- | --- |
| Public market data | `https://gateway.polymarket.us` | none (keyless) |
| Trading / portfolio / account / WebSocket | `https://api.polymarket.us` | Ed25519 signed |

## Authentication — Ed25519 keypair

- Keys are created at `polymarket.us/developer` after in-app identity
  verification (KYC gates both trading and API access). You receive a
  **Key ID** and a **Secret Key**; the secret is shown **exactly
  once**. The portal sign-in method must match the app sign-in method
  — the documentation warns that switching sign-in methods can break
  API key access. A compromised key is revoked from the same portal.
- Every authenticated request carries three headers:
  `X-PM-Access-Key` (the Key ID), `X-PM-Timestamp` (current time in
  milliseconds), and `X-PM-Signature` — a base64 Ed25519 signature
  over the string `timestamp + method + path` (the request body is
  not signed). The base64-decoded secret's first 32 bytes are the
  Ed25519 seed. Timestamps must be within 30 seconds of server time;
  clock drift is the first suspect when signatures fail. The same
  headers authenticate the WebSocket handshakes.
- In-house proof: OPS-27's `auth_smoke.py` sent a dummy key through
  this exact path and the venue rejected it with
  `AuthenticationError` ("API key not found") — the signing scheme and
  key plumbing are proven end to end without touching the real
  account.
- Official SDKs: `polymarket-us` on PyPI (Python 3.10+, sync + async)
  and npm (Node 18+); they sign requests for you. Our working tools
  (`~/workspace/polymarket-us/pm.py`, `submit_order.py`) already use
  the Python SDK.

## Endpoints (Retail API)

Public (gateway, keyless): markets list / retrieve by ID or slug,
order book, best bid/offer, settlement price, price history; events,
series, sports (leagues, teams, schedules); full-text search.
Verified live from this workspace on Dec 7, 2026 — see PREP-REPORT.md
for the smoke-call results.

Authenticated (`api.polymarket.us`): orders — create, **preview**,
modify, cancel, close position, batches of up to 20; portfolio —
positions, activity (incl. resolutions), balances, buying power;
combos and RFQs (generally available since Oct 1, 2026). Order types:
limit and market. Time-in-force: day, good-till-cancel, good-till-date,
immediate-or-cancel, fill-or-kill. Prices are YES prices, 0.01-0.99,
on each market's own tick size, with a per-market minimum quantity.

WebSocket: `wss://api.polymarket.us/v1/ws/markets` (book / lite
prices / trades) and `wss://api.polymarket.us/v1/ws/private` (own
orders, positions, balances).

Venue hours: near-around-the-clock, with a recurring maintenance
window **Thursdays 06:00-08:00 ET**.

## Rate limits

The official rate-limits page, as reported by two independent
secondary sources, sets a general Retail API limit of **25 requests
per second per source IP** — keys behind one IP share it. The orders
documentation separately reports **20 requests per second per API
key**; staying under 20/s satisfies both. Breaches return HTTP 429
(back off at least a second, then exponential backoff). One trap: an
order or cancel-replace not processed within 5 seconds during
high-latency periods is rejected with the message "Global Rate Limit
Exceeded" — the documentation is explicit that this is a transient
latency reject, not a throttle signal; plain cancels are never
rejected this way. The documented way to stay well under the limits
is to cache market metadata and stream over WebSocket instead of
polling. (Our keyless recorder's cadences are far below these limits.)

## Fees (official schedule, docs.polymarket.us/fees — read Dec 7, 2026)

- Standard taker fee = **Θ × contracts × p × (1 − p)**. **API traders
  pay a flat Θ = 0.0695**, no volume minimum. App/web traders are
  tiered by trailing-30-day taker volume from 0.11 down to 0.0695 at
  $250k+. At p = 0.50 the gross taker fee is ≈ **$1.74 per 100
  contracts** (a hair under Kalshi's $1.75 at the same point).
- Maker rebates: zero below $10M qualifying maker volume (Tier 1),
  rising to a −0.0104 coefficient at $200M+ — irrelevant at our size;
  assume no maker rebate.
- Taker rebates are paid daily; the **70% API taker rebate** is part
  of that program. House rule (OPS-27, standing): the rebate is
  post-trade money and is **never netted into gate math**; all edge
  and cap math uses the gross fee. The promotion's terms can change;
  the current fee page is the authority and is re-checked after Dec 14.
- One discrepancy to keep visible: the current official page says fees
  and rebates are rounded to the nearest cent (banker's rounding),
  while our in-house `fees.py` (Nov 30 read) rounds the fee **up** to
  5-decimal precision so a gate never under-charges. The in-house
  convention is the conservative one and stays for gate math; the
  page's rounding governs what the venue actually collects.

## Sandbox

**There is no sandbox, demo, or paper environment for the Retail
API.** Every source agrees, and our own project README states it
plainly: previews are the safe rehearsal — the authenticated
`orders.preview` endpoint validates an order and returns expected
fill and commission without submitting. Anything beyond a preview is
a real order on a real account.

## The Dec 14 (Nex) caveat — read before trusting any of the above

Polymarket's Dec 2, 2026 announcements put the **Nex** matching-engine
switch on **Dec 14, 2026** (trading pause ~01:00-03:00 ET, brief
close-only reopen, reserved follow-up maintenance windows Dec 15, 18,
21, 23, 29). Public reporting describes Nex as the replacement for
the **global** platform's CLOB (polymarket.com / DeFi), states that
that API needs no breaking changes (three CLOB query changes aside),
and — in at least one report — notes the announcement **did not say
whether Polymarket US is affected**. Our internal record treats
Dec 14 as a regime break for PMUS as well. Honest position: **PMUS
applicability is unconfirmed from public sources.** Prudent course,
adopted by this prep: treat every fact above as pre-Nex, and after
Dec 14 re-run the client smoke call, re-read the fee page, and check
the Polymarket US changelog before any first order. (One US-side
change already published: from Dec 3, 2026, race-to / highest-scoring
quarter / winning-margin / exact-score markets list under the ASTATC
product instead of ATC, which affects institutional API instrument
IDs.)

## Documentation walls, stated exactly

- The official fee schedule is publicly readable and was fetched in
  full. The detailed Retail API reference is publicly documented
  through the official SDK package and developer portal; the signing
  scheme, headers, endpoints, and limits above are corroborated by
  the SDK documentation and two independent guides, and the read
  surface was verified live from this workspace.
- There is no public unauthenticated way to exercise the
  *authenticated* API (by construction — it needs a KYC'd key), and
  no sandbox to substitute for one. Authenticated behavior beyond
  the dummy-key rejection proof (OPS-27) stays unverified until the
  owner's keys land and a read-only authenticated smoke (positions /
  balances) is run.

## Sources

- Official fee schedule: https://docs.polymarket.us/fees (fetched
  Dec 7, 2026)
- Official Python SDK: https://pypi.org/project/polymarket-us/
- https://blog.predictefy.com/polymarket-us-api (endpoints, signing,
  limits)
- https://tradoxvps.com/polymarket-us-api/ (Retail API structure,
  maintenance window, sandbox absence)
- https://agentbets.ai/guides/polymarket-us-api-guide/ (KYC and key
  flow)
- Nex scope reporting: https://cryptonews.net/news/defi/33838879/
  and https://polymarketguides.com/news/polymarket-nex-exchange-goes-live-december-14.html
- In-house: ~/workspace/polymarket-us/venue/BUILD-REPORT.md (OPS-27),
  ~/workspace/beezy/polymarket-paper-check/PAPER-CHECK-REPORT.md
  (OPS-43), ~/workspace/polymarket-us/README.md
