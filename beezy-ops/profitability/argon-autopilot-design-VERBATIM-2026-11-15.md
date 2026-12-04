Provenance: Argon (Gemini web UI, "Beezy fyi" notebook, Hydrogen High), new chat submitted Nov 15, 2026 ~16:02 CT in response to packet ~/workspace/beezy/argon-packets/autopilot-design-2026-11-15.md. Ruling ID: RUL-20261115-autopilot-design. Chat: https://gemini.google.com/app/6d11e7c8ae618062 ("Beezy.fyi Autopilot Feature Specifications"). Everything below the line is Argon's response, verbatim (citation chips naming the attached file omitted in the browser reproduction).

---

1. Venue Scope and Order

Ship Kalshi first (v1.0), Novig second (v1.1), defer Polymarket US (v2.0) and ProphetX (v2.1), and permanently exclude Polymarket Global (polymarket.com).

| Venue | Target Phase | Key & Custody Model | Ruling & Gate Condition |
|---|---|---|---|
| Kalshi (kalshi.com) | v1.0 (Launch) | API Key ID + Ed25519 (or RSA-PSS) private key; read + write::trade scopes; no withdrawal endpoint in Trade API v2. | Primary v1 venue. Subaccount-restricted keys and sandbox (demo.kalshi.co) exist out of the box. |
| Novig (novig.com) | v1.1 (Fast-follow) | Split hierarchy: user retains management key; user generates Ed25519 keypair for a funded subaccount and supplies only the subaccount trading key (Novig-Key-Id + Novig-Signature). | Include in v1.1, gated on NOV-01/NOV-03 clearing fill bars. Requires user companion mobile app geolocation window (451 error when expired). |
| Polymarket US (polymarket.us) | v2.0 | CFTC-regulated DCM; Ed25519 Key ID + secret key issued via polymarket.us/developer after KYC. | Defer to v2.0. Safe key model (no raw crypto wallet custody), but add only after Kalshi/Novig prove net CLV. |
| ProphetX (prophetx.co) | v2.1 | Closed partner API requiring application approval, 2FA, session token pooling (/auth/login), and Direct Link certification. | Defer to v2.1. Partner certification and 5-year record-keeping obligations block pre-launch velocity. |
| Polymarket Global (polymarket.com) | Excluded | L1 EIP-712 wallet signature + L2 HMAC credentials; signer key controls Polygon USDC funds directly. | Hard exclude. Holding a key that controls funds is unacceptable for a pre-launch sole proprietor, and Polymarket Global ToS prohibits US persons and anyone acting on their behalf. |

Verification required before build: Confirm against a standard retail Kalshi account whether subaccount-restricted keys (read + write::trade) are available on retail tiers or restricted to institutional/direct members, and verify in NOV-01 that our Ed25519 signing helper matches Novig v3 subaccount trading key canonical headers (NOVIG-V3\n{ts}\n{method}\n{path}\n{query}\n{body_sha256}).

2. Key Custody Architecture

Mandate a strictly isolated GCP KMS envelope-encryption vault (beezy-vault) completely separated from the main web application and database:

Storage & Encryption Mechanism: Store user credentials in a dedicated GCP project (beezy-vault-prod) using GCP Cloud KMS (CMEK) + Secret Manager. Generate a unique 256-bit Data Encryption Key (DEK) per user credential (AES-256-GCM), wrap the DEK with a KMS Customer-Managed Key (projects/beezy-vault-prod/locations/us-central1/keyRings/autopilot-ring/cryptoKeys/venue-kek) configured for 90-day automatic key rotation, and store only the wrapped ciphertext and metadata (key_last4, venue, scopes, expires_at, status) in a dedicated Cloud SQL instance (vault-db).

Decryption Boundary: Only one Cloud Run service (beezy-executor, running under dedicated service account sa-autopilot-signer) holds roles/cloudkms.cryptoKeyDecrypter and roles/secretmanager.secretAccessor. The Next.js frontend (beezy-vip), public_api.py, discord-bot, and paper-study jobs have zero IAM access to beezy-vault-prod. Keys are decrypted into a mutable bytearray inside memory only for the < 50 ms signing call and zeroed immediately in a finally block.

Key Scoping & Onboarding Validation:
- Kalshi: On key submission, call GET /trade-api/v2/api_keys (or test order dry-run / scope inspection) and reject any key carrying broader write or transfer permissions beyond read and write::trade.
- Novig: Refuse management keys unconditionally (reject at validation if key can hit /v3/account/subaccounts). Accept only a subaccount-scoped trading key configured with an explicit expiresAt TTL of 30 days.

Rotation & Revocation UX:
- 1-Click Revocation: Clicking Revoke Key in /dashboard/autopilot sets status = 'REVOKED' in vault-db (checked synchronously before every order), cancels any open resting orders, destroys the Secret Manager version, and notifies the user.
- Zero-Downtime Rotation: Send automated alerts at Day 25 (Novig 30-day TTL) and Day 80 (Kalshi 90-day hygiene window), validate the new key with a read-only call (GET /trade-api/v2/portfolio/balance or POST /v3/echo) before atomically swapping the active secret pointer and destroying the old version.
- Breach Response Protocol: Any anomalous firing pattern (> 10 orders/min per user, > 100 orders/min fleet-wide, or any non-sports market ticker) triggers an automated Cloud Monitoring alert + Cloud Function that immediately sets AUTOPILOT_ARMED = false, revokes roles/cloudkms.cryptoKeyDecrypter on sa-autopilot-signer, and dispatches email/Discord alerts to all connected users within 15 minutes.

Hard Prohibitions (CI-enforced): Keys must submit directly from the client browser over TLS 1.3 to https://vault.beezy.fyi (Cache-Control: no-store) — never routed through Vercel/Next.js API routes, never stored in Clerk metadata, never co-located in the main beezy Postgres database, and never written to Cloud Logging (strip headers and regex-redact -----BEGIN.*KEY----- in all log formatters).

3. The Rules

Adopt a Hybrid Bounded Rule Architecture: house-fixed signal and edge gates paired with user-configurable risk parameters (bankroll, Kelly multiplier, daily/drawdown stops). Users cannot write custom EV thresholds or override model gates (preventing adverse-selection blowups).

Signal Source: Drive Autopilot exclusively from a dedicated AUTOPILOT_ELIGIBLE signal stream — neither the morning Daily Card alone nor the unfiltered scanner board. Eligible sources are restricted to validated, live-approved systems only:
- NHL Shots on Goal (NHL_SOG, our demonstrated +5.1% soft-layer blend ROI / Pinnacle log-loss beat) and NHL Goalie Saves (NHL_SAVES).
- NBA Threes (NBA_THREES) and Rebounds (NBA_REB) (excluding display-only points and banned assists).
- Exchange +EV Dislocations (EV_EXCHANGE) where top-of-book ask on Kalshi/Novig beats a >= 4-book sharp consensus (Pinnacle/Circa/ProphetX/sharp composite) with cross-book dispersion disp <= 0.04.
- Excluded until holdouts clear: NFL hierarchical props (gated pending Nov 24 holdout), MLB offseason, and all display-only/shadow systems.

Gate Changes for Execution (fixing NOV-01's zero-fill record): NOV-01 logged 0/45 NFL fills because Polymarket Global rules ([2.5%, 10%] blended EV + multi-model confluence + batch timing) are calibrated for soft retail sportsbook public markets, not CFTC exchange books.

Carry over: Market-anchored residual model offset (ECE <= 0.015), 10.0% upper EV cap (still blocking > 10% stale-line/injury traps), and n_books >= 4 / disp <= 0.04 consensus anchor.

Change for Autopilot:
- Lower the minimum EV floor to 1.5% net of venue fees (>= 1.50% on zero-fee Novig; >= 2.30% gross on Kalshi to clear its ~0.8% expected-earnings fee).
- Tighten the odds ceiling from +500 to +300 (implied_prob >= 0.25) in v1 to eliminate thin-book tail pickoff.
- Drop multi-system confluence and morning batching: Execute intraday in real time whenever a validated 4+-book dislocation crosses the 1.5% net-EV floor against live top-of-book depth.

Verification required before build: Replay NOV-01's 45 NFL plans and Nov 12–15 NHL order-book snapshots through the 1.5% net-EV / +300 odds threshold to confirm non-zero executable volume (>= 5 signals/day) before writing Phase 0 shadow code.

4. Sizing and User Controls

- Fractional Kelly: Default 0.15x Kelly (down from 0.25x paper Kelly to absorb real-world fill slippage); user-adjustable range 0.05x to 0.25x hard ceiling.
- Per-Bet Cap: Default 2.0% of allocated bankroll (hard dollar cap $100 in v1 beta); user-adjustable up to 3.0% of allocated bankroll ($250 absolute ceiling in v1). Minimum executable order floor: $5.00 (or 5 contracts on Kalshi).
- Per-Day Cap: Default 8.0% cumulative daily staked volume (max 6 bets/day); hard ceiling 15.0% cumulative daily staked volume (max 12 bets/day). Concurrent unsettled exposure hard cap: 15.0% of allocated bankroll.
- Bankroll Definition: effective_bankroll = min(venue_subaccount_available_cash, user_declared_bankroll), queried immediately prior to sizing. On Novig, enforce subaccount isolation directly; on Kalshi, respect the user's explicit dollar allocation and require a hard API-key budget check before placing an order.
- Drawdown Stops (Automatic Circuit Breakers):
  - Daily Loss Stop: Default -4.0% of allocated bankroll (adjustable 2.0% to 6.0% max). Hitting the stop immediately pauses execution until 00:00 UTC the next day.
  - Peak-to-Trough Drawdown Stop: Default -12.0% from account high-water mark (hard ceiling -20.0%). Hitting this stop transitions the user to CIRCUIT_BREAKER_PAUSED, cancels all open resting limit orders, and requires explicit user re-arming in the UI.
- Mandatory Pre-Key UI Controls (the API key submission input stays disabled until configured):
  - Master ARMED / PAUSED toggle + prominent Cancel All Open Orders & Pause kill button.
  - Per-venue enable/disable switches (Kalshi, Novig).
  - Per-system checkboxes (NHL_SOG, NHL_SAVES, NBA_THREES, NBA_REB, EV_EXCHANGE).
  - Numeric risk inputs with hard client + server validation: Allocated Bankroll ($), Kelly Multiplier (0.05x–0.25x), Max Single Bet ($ / %), Daily Loss Stop ($), and Max Drawdown Stop ($).

5. Execution Policy

- Order Types per Venue: Limit orders only — never market orders, and never passive resting market-making.
- Kalshi: Kalshi Trade API v2 removed market orders in February 2026 and accepts limit orders only. Submit marketable Immediate-or-Cancel (IOC) limit orders at min(best_ask, limit_price_ceiling), or Good-Til-Date (GTD) limit orders with a 45-second TTL followed by explicit DELETE /trade-api/v2/portfolio/orders/{order_id} on timeout.
- Novig: Submit marketable limit orders (IOC or 30-second GTD limit) taking displayed resting liquidity at or below limit_price_ceiling. Passive maker quoting remains killed (+6.71 pp pickoff vs. 2.0 pp bar; NOV-03 remains disarmed).
- Price Protection (Slippage Ceiling): Set limit_price_ceiling to the lesser of: signal_trigger_price + 0.010 (1.0 cent / 1.0 pp implied probability max adverse move, ~4–5 cents American around -110), OR the exact break-even price where net_ev_after_fees == 1.50%. If top-of-book ask exceeds limit_price_ceiling, abort immediately (SKIP_PRICE_MOVED).
- Signal Staleness Cutoff: Enforce a 15-second hard TTL between quote_observed_at and order_submitted_at on intraday scanner signals (60 seconds on scheduled model runs after re-fetching the live venue top-of-book quote). Drop expired signals locally (SKIP_STALE_SIGNAL) without calling the venue API.
- Partial Fills, Rejections & Retries:
  - Partial Fills: Accept any partial fill >= $5.00; cancel the remaining unfilled quantity when the 30–45s TTL expires. Enforce a 15-minute per-user, per-market cooldown after any fill or partial fill — never re-fire into a swept book.
  - Idempotency & Retries: Generate deterministic client_order_id = UUIDv5(NAMESPACE, f"{user_id}:{signal_id}") on every order. Perform zero retries on 4xx rejections (400 insufficient balance, 403 invalid scope, 451 Novig companion geolocation window expired -> set venue status to GEO_REAUTH_REQUIRED and notify user). Allow at most 1 retry after 500 ms jitter on transient 429 / 502 / 503 responses only if age < 15s.
- Multi-Venue Routing: 100% single-venue routing to the highest net-of-fee EV venue — never split across venues. Evaluate net_ev = p_fair - ask_including_fees across enabled venues with available top-of-book size >= $5. Route 100% of target Kelly size to the #1 venue; spill over to venue #2 only if venue #1's displayed size < 50% of target size AND venue #2 independently clears >= 1.50% net EV.

6. Rollout and Pass Bars

Execute a 4-phase sequential rollout with pre-registered pass/kill bars (zero parameter tuning mid-window):

| Phase | Scope & Duration | Minimum Volume Bar | Fill Rate Bar | Slippage vs. Signal | Post-Fee CLV Bar | Safety / Ops Bar |
|---|---|---|---|---|---|---|
| Phase 0: Shadow | Live order-book depth check, 0 orders sent (14 days) | >= 150 eligible signals with L1 size >= $25 | >= 50% theoretical fill within 15s / 1.0 pp | <= +0.35 pp simulated mean | >= +1.50% net CLV at close | 0 vault/signer errors |
| Phase 1: House Paper | $1,000 house accounts on demo.kalshi.co + paper.novig.com (14 days) | >= 100 filled paper orders | >= 45% actual fill within 45s TTL | <= +0.40 pp mean (<= +0.80 pp p95) | >= +1.25% net CLV at close | 0 duplicate orders; < 1% API 5xx |
| Phase 2: Capped Alpha | <= 10 allowlisted users, $500 max bankroll, $25 max bet (21 days) | >= 150 real filled orders across cohort | >= 45% actual fill within 45s TTL | <= +0.45 pp mean (<= +0.90 pp p95) | >= +1.20% net CLV at close | 0 circuit-breaker misses; 100% ledger match |
| Phase 3: Capped Beta | <= 100 Pro users (25 -> 50 -> 100), $2,500 max bankroll, $100 max bet | Continuous rolling 30-day audit | >= 40% rolling 30d | <= +0.50 pp rolling 30d | >= +1.00% rolling 30d | Zero security/compliance incidents |

Hard Kill Criteria (any single trigger halts the feature immediately):
- Dead-Liquidity Kill: Fill rate < 20% after >= 100 eligible signals in Phase 0 or Phase 1.
- Negative Net CLV Kill: Mean post-fee CLV < 0.0% after >= 150 fills in Phase 1 or Phase 2 (proves adverse selection consumes our model/consensus edge).
- Slippage Erosion Kill: Mean execution slippage exceeds +0.75 pp (consuming half of the 1.50% minimum net EV floor).
- Control Breach Kill: Any duplicate order, any failure to halt within 5 seconds of hitting a user's daily/drawdown stop, or any key-handling violation.

7. Ledger and Transparency

- Per-User Private Execution Ledger (autopilot_executions table, Clerk user_id scoped): Log every intent, skip, partial fill, and settlement with: execution_id, signal_id, system, league, matchup, market_ticker, selection, gates_snapshot (model_prob, consensus_fair_prob, net_ev_pct, kelly_fraction, bankroll_snapshot), signal_price, limit_price_ceiling, weighted_fill_price, slippage_pp, requested_usd, filled_usd, venue (kalshi | novig), venue_order_id, client_order_id, status (FILLED | PARTIAL | SKIPPED_PRICE | SKIPPED_STALE | REJECTED_GEO | CANCELLED), quote_observed_at, submitted_at, filled_at (end-to-end latency in ms), closing_fair_prob, realized_clv_pct, result (win | loss | push | void), venue_fee_usd, net_pnl_usd, plus 1-click CSV export.
- Public Aggregate Autopilot Ledger (/results?population=autopilot): Publish an anonymized fleet-level record (Evergreen-style, zero user PII or dollar balances) displaying fill rate (%), mean slippage (pp), mean post-fee CLV (%), and volume-weighted aggregate ROI. Individual signal rows appear on the public Autopilot feed only after a 5-minute execution delay (or once filled) to prevent free-riding while keeping every trade auditable.
- Strict Isolation from the Daily Card: Never write Autopilot fills into the Daily Card's bets statistics. Keep autopilot_executions in its own table and expose it as a distinct third population tab on /results (Official Daily Card [1u Flat] | +EV Scanner Alerts [Paper] | Autopilot Fills [Live Aggregate]) so user-specific bankrolls, partial fills, and venue outages never contaminate the Daily Card's public record.

8. Compliance and Trust Boundaries

- Venue Automation & Key-Sharing Terms:
  - Kalshi: Explicitly permits retail automated trading via user-generated API keys under the Kalshi API Terms of Use (Basic / Advanced tiers). Gate to verify: Confirm whether routing orders for > 10 distinct user API keys from a single shared GCP Cloud NAT IP triggers Kalshi's third-party platform approval requirement.
  - Novig: Explicitly documents programmatic subaccount trading via user-generated Ed25519 keys (docs.novig.com/api), provided the user maintains an active geolocation window in the Novig mobile app. Gate to verify: Confirm that a user-generated subaccount trading key is permitted without a commercial partner agreement.
- Geofencing & Jurisdictional Enforcement: Although Kalshi and Novig (Ludlow Exchange LLC) operate as CFTC-regulated Designated Contract Markets (DCMs), both enforce state-level restrictions, and Kalshi excludes certain states from event contract trading. Enforce a two-layer geo gate: (1) apply Vercel edge BLOCKED_STATES middleware to /dashboard/autopilot/** and /api/autopilot/** for any venue-excluded state, and (2) treat the venue's server-side KYC/geo check (451 GEOLOCATION_OUT_OF_BOUNDARY on Novig; Kalshi account status) as authoritative — never proxy or mask user location.
- Product Boundary (Analytics Tool vs. CTA / Custody):
  - No Money Transmission / FCM Custody: Beezy never holds user funds, never possesses withdrawal keys, and never moves money between venues or users. Beezy acts only as a signed-in execution agent using the user's own venue API key, on the user's own subaccount.
  - Commodity Trading Advisor (CTA) Boundary: Under the Commodity Exchange Act (7 U.S.C. § 1a(12)), combining personalized trade signals with automated order execution on CFTC event contracts risks classification as a CTA and mandatory NFA registration. Cap at <= 15 persons non-public exemption during Phase 2 alpha, or non-discretionary rule-based software where the user sets all parameters and Beezy executes only house-fixed rules.
- Four Mandatory Pre-Real-Key Gates (hard blockers before Phase 2):
  - Entity & Liability Shield: Form an Illinois LLC (replacing personal sole-proprietor operation) before accepting any real user API key so personal assets are isolated from execution-bug liability.
  - Written Derivatives / Gaming Counsel Sign-Off: Formal legal clearance on CEA/CTA status for Kalshi and Novig automation, venue ToS compliance for multi-user key execution, and the /legal/terms Autopilot Addendum capping liability at 30 days of subscription fees ($79) and disclaiming venue outages, slippage, and account restrictions.
  - Venue Multi-User IP Clearance: Documented confirmation from Kalshi and Novig that multi-user execution from a shared GCP Cloud NAT IP is permitted, and confirm that no third-party platform or partner certification is required for user-generated keys.
  - Independent Vault & Kill-Switch Audit: External review of beezy-vault-prod KMS IAM bindings, memory zeroization, and < 5s circuit-breaker halt before Phase 2 onboarding.

9. Product Shape and Pricing

- Tier & Pricing Placement:
  - Bundle Shadow Autopilot inside the $39/mo All-Access Pro tier ($299/yr).
  - Price Live Autopilot (real-money venue key execution) as a +$40/mo add-on to All-Access Pro ($79/mo effective total, or $599/yr bundled), capped at $2,500 active bankroll in v1.
  - Rationale: Real-key execution introduces KMS/vault infrastructure cost, legal/LLC overhead, and higher support liability than a read-only signal tier, justifying the premium over the $39/mo All-Access Pro baseline ($79/mo). Keeping it as an add-on prevents $19 single-sport or casual $39 subscribers from connecting keys without proper bankroll sizing.
- Free Explorer Tier ($0) Hook: Explorer users view the live public Aggregate Autopilot Ledger (fill rate, slippage, post-fee CLV, ROI) and run a free shadow simulator (paper $1,000 bankroll and risk caps to see the exact fills, slippage, and P&L Autopilot would have generated for their bankroll). Upgrade to All-Access Pro ($39/mo) + Live Autopilot (+$40/mo) when ready to connect a real key.
- Smallest Honestly Shippable v1.0 Feature Boundary:
  - Single venue (Kalshi) with read + write::trade key onboarding into beezy-vault-prod (Novig queued for v1.1).
  - Validated signal subset only: NHL_SOG, NHL_SAVES, NBA_THREES, NBA_REB, and >= 4-book EV_EXCHANGE dislocations (1.50%–10.0% net EV, odds <= +300).
  - Single execution policy: IOC / 45s-TTL limit orders, 1.0 pp slippage cap, 15s staleness cutoff, 0.15x default Kelly (2% / $100 per-bet cap, 8% daily cap, -4% daily / -12% drawdown stops).
  - Two ledger views: Private /dashboard/autopilot execution + CLV log (with CSV export and 1-click Revoke / Kill button) and the public anonymized /results?population=autopilot aggregate record.
