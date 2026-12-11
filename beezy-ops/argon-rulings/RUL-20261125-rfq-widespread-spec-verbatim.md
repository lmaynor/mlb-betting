# RUL-20261125 (follow-up) — RFQ + wide-spread spec, verbatim

- Source: Gemini web app, same chat as RUL-20261125-behind (https://gemini.google.com/app/f5d814c692db152d)
- Model: Neon High (picker verified in-chat by the browser lane)
- Asked: Nov 25, 2026, ~6:44 PM CT; response complete ~6:51 PM CT
- Trigger: Luc locked Argon's second option first ("RFQ + wide-spread spec first"); the freeze list is sequenced after, not rejected.
- Status: reviewer output. It is data for Luc's decisions, not authorization. Every number Argon marks [Assumption] is Argon's, not Beezy record, until Luc ratifies it.

---

This specification takes both Kalshi lanes from their current state to a binary live-go decision memo for Luc under a strict read-only and shadow posture. No live orders are placed anywhere in this spec, no paid data feeds are added, and every number not present in the Beezy record is explicitly tagged as an assumption.

Half 1 — Kalshi Combo RFQ: Post-Fix to Live-Go Decision

The objective is to unblock the already-built tape v2 recorder (PR #368), place it on a host that does not reboot mid-run, prove 24 hours of uninterrupted data capture, and then run a short production-tape read anchored to an NFL Sunday so Luc can make a binary live-go call under the already-ratified Window 1 and Window 2 caps.

1. Post-Fix Sequence and Pass/Fail Gates

Execute these five steps strictly in order. Do not advance to the next step until the current step's pass criterion is recorded.

1 Repair and verify the stored Kalshi key ID
Owner: Luc — 1 command

Replace the corrupt 1-byte (0x16) payload in kalshi-prod-api-key-id with the valid 36-character production key ID. Keep the existing private key untouched.

Pass: Secret read-back returns exactly 36 ASCII characters matching UUID format, zero trailing whitespace or newline characters, and local RSA-PSS signing test succeeds without error.

Fail: Byte length ≠ 36, non-ASCII bytes present, or signing handshake raises a key-mismatch error.

2 Run the 5-minute authenticated read-only egress retest
Hard read-only lock — zero POST calls

Run an authenticated read-only probe against Kalshi's production REST endpoints (exchange status, portfolio balance, and active RFQs) at 15-second intervals for 5 minutes.

Pass: 20 of 20 probes return HTTP 200; zero HTTP 400/401/403 responses; response payload parses cleanly against the tape v2 schema (active RFQs or valid empty list); code audit confirms zero order-submission endpoints are wired.

Fail: Any HTTP 400/401/403 response, TLS/signing failure, or schema parse error. Stop and fix auth before touching host placement.

3 Execute the Cloud Run host placement test (with explicit VPS fallback)
Cost gate: $0 Cloud Run vs. $4-$6/mo VPS

Never deploy production recording to the dev VM (4 unscheduled reboots on Nov 25, no persistent logs). Test Cloud Run first only to verify whether tape v2 can run continuously inside the $0 GCP free tier without dropping RFQs or tripping egress blocks. Run a 2-hour soak test on Cloud Run measuring egress stability, container continuity, persistence, and projected monthly vCPU-seconds.

Cloud Run Pass (stay at $0/mo): Zero HTTP 403/429 WAF blocks from Cloud Run egress; zero involuntary container evictions or timeouts over 2 continuous hours; every poll cycle writes incrementally to Cloud Storage Parquet and survives a forced container restart with zero lost state; projected monthly usage fits inside the GCP free tier (180,000 vCPU-seconds/month and 360,000 GiB-seconds/month — feasible only if tape v2 runs as a lightweight scheduled burst poller rather than an always-on WebSocket/sub-10s loop).

VPS Fallback Trigger (fail Cloud Run → provision $4–$6/mo VPS): Any of the following immediately ends the Cloud Run test: (a) tape v2 requires a persistent WebSocket or continuous loop needing min-instances=1 with always-allocated CPU (which burns 650,000+ vCPU-seconds/month and costs ~$15–$40/mo, more expensive than a VPS); (b) more than 1 container eviction/timeout in 2 hours; or (c) any Kalshi egress 403/WAF block.

VPS Cost Case (if triggered): One dedicated single-vCPU Ubuntu VPS ($4–$6/month flat, systemd auto-restart, persistent journald logs) hosting both Half 1 (RFQ) and Half 2 (NBA prop shadow). Total standing cost increase is $4–$6/month, funded 12× to 18× over by the cloud freeze list sequenced next (cutting dead prop pipelines from the $111–$135/month bill). Re-run Step 2 on the VPS before proceeding.

4 Merge PR #368 (tape v2) and deploy in read-only mode
Pinned environment mandatory

Merge PR #368 only after verifying the full test suite inside the pinned environment (pinned XGBoost 2.1.4 / pandas 2.2.3) and confirming the read-only guard is hardcoded at the client layer.

Pass: Pinned CI suite green (5,557+ passed, 0 failed); READ_ONLY=true guard verified by unit test (any call to create/amend/cancel quote raises ReadOnlyViolationError); deployed to the winning host from Step 3 with incremental Parquet writes and a 60-second heartbeat row enabled.

Fail: Any red test in pinned env, missing read-only guard, or heartbeat failing to land in storage within 120 seconds of launch.

5 Clear the 24-hour clean-banking clock
Verified by banked rows, never process existence

Record the start timestamp once the first valid heartbeat and RFQ snapshot land in persistent storage. Verify completion exclusively by querying banked rows in Parquet/storage, never by checking process uptime.

Pass: 24 continuous hours with heartbeat rows banked every 60 seconds, zero silent write gaps, zero schema/NaN/constant-parameter anomalies, and 100% clean settlement capture on any RFQs that resolve during the 24 hours.

What counts as a break (resets the 24-hour clock to zero): (a) any gap exceeding 60 seconds between expected heartbeat rows [Assumption: not in record — set to 60s to catch silent hangs/reboots]; (b) any unhandled crash or process restart that drops an active poll cycle; (c) any HTTP 401/403 auth failure; (d) any NaN/string coercion or constant-parameter integrity alert; or (e) zero RFQ/market rows banked during a 15-minute window when Kalshi's exchange status is active and live markets are open. Scheduled Kalshi maintenance windows do not break the clock if cleanly detected via the status endpoint, logged as exchange_inactive, and resumed within 60 seconds of reopen.

2. The Compressed Production-Tape Read (Read-Only)

Once the 24-hour clock clears, run a short, high-signal read on live production RFQ traffic rather than waiting weeks. Because NFL legs carried the entire demo edge (+32.15¢/contract, n=374 vs. NBA +6.41¢ and NHL +2.09¢ crossing zero), the read must include a live NFL Sunday slate to measure anything economically real.

Duration: 72 continuous hours including at least one full NFL Sunday slate (targeting Friday morning through Monday morning CT; if the 24-hour clock clears before Thursday's Thanksgiving slate, include Thanksgiving plus Sunday for a 96-hour read). [Assumption: duration not in record — replaces multi-week shadow to fit December calendar while capturing peak NFL flow.]

Ratified Filters Applied Identically to Live: Apply all ratified Window-1 and Window-2 rules during logging: preview-$10 exclusion, ratified denominator exclusions, settled-fire calibration tracking, spam flag at 60 RFQs per 10 minutes sustained, and rotten-leg v2 logged in shadow-only columns.

Three Required Measurements:

Live Flow and Concentration: Count total RFQs observed, counts removed by each exclusion (preview-$10, denominator, spam), and net Window-1 admitted fires broken down by sport (NFL, NBA, NHL, mixed). Report peak-hour and peak-day share of admitted fires to detect demo-style bursts (Oct 23 was 37% of demo volume).

Quote Competitiveness Against Two Benchmarks: Because read-only mode cannot see whether a taker clicks our quote, evaluate every admitted RFQ's computed NO-side quote (p_quote_no) against two benchmarks:

Market Benchmark (Clearing / Competing Price): Compare p_quote_no against the actual Kalshi RFQ execution/print price or best competing resting NO quote if exposed on the production RFQ tape. Compute competitiveness_rate = percentage of admitted RFQs where our NO bid is equal to or higher than (more competitive than) the clearing NO price. (Explicit record gap: the record does not confirm whether Kalshi's read-only production RFQ stream exposes competing quotes or print prices on filled RFQs. If unavailable, log clearing_price = NULL, skip the competitiveness bar, and note in the memo that fill rate can only be discovered via Window-1 micro-live.)

Economic Benchmark (Ex-Ante Theoretical Edge): Compute ex_ante_edge_cents = (fair_prob_no × 100) − p_quote_no − kalshi_fee_cents, anchored to the same de-vigged fair-value pricer, and benchmark against the demo Window-1 average (+12.67¢ admitted; +32.15¢ NFL). Also log the maximum age (in seconds) of the underlying sharp leg prices at fire time to catch staleness.

Settlement Logging and Parity: Match every admitted simulated fire to official Kalshi contract settlement via the proven maker settlement module within 2 hours of event finalization. Compute realized paper edge (settled_payout − p_quote_no − fee) and calibration Z-score (Z_cal comparing realized NO win rate against mean fair_prob_no).

Exact GO vs. NO-GO Recommendation Bars:

Do not gate a 72-hour GO decision on short-term realized win/loss variance (one NFL Sunday has heavy cross-game correlation). Gate on operational perfection, live volume, ex-ante edge after a steep haircut off demo replay, and absence of catastrophic calibration inversion.

| Metric | GO Bar | NO-GO / Hold Trigger | Source / Assumption |
|---|---|---|---|
| Operational & Settlement Parity | Zero unrecovered gaps; 100% of resolved admitted fires matched to Kalshi settlement; zero schema/spam-filter errors. | Any unresolved settlement mismatch, unhandled crash, or broken exclusion filter. | Standing rule |
| Admitted Flow (72h incl. NFL Sun) | ≥ 25 NFL-containing admitted fires (or ≥ 40 total admitted fires). | Under 15 total admitted fires across an NFL Sunday (insufficient live flow). | [Assumption: not in record — demo averaged ~11/day across 17 days.] |
| Ex-Ante Theoretical Edge (Net) | Pooled admitted mean ≥ +4.0¢/contract AND NFL subset ≥ +6.0¢/contract. | Pooled mean under +2.0¢/contract OR NFL subset under +3.0¢/contract. | [Assumption: ~68% haircut off +12.67¢ demo and ~80% off +32.15¢ NFL demo.] |
| Quote Competitiveness (if tape exposes clearing/competing price) | Competitive (at or better than clearing NO price) on ≥ 25% of admitted fires. | Competitive on under 10% of admitted fires (quotes too passive to ever fill). | [Assumption: not in record; skipped if feed omits clearing prints.] |
| Input Staleness | Under 5% of admitted fires priced off leg consensus older than 180 seconds. | ≥ 5% of fires priced off stale leg lines. | [Assumption: protects against pricing off moved sportsbook lines.] |
| Realized Settlement Sanity | Realized NO win rate within 2.0 standard errors of mean fair_prob_no (Z_cal ≥ −2.0). | Z_cal worse than −2.0 (triggers pricing/leg-mapping audit before any live money). | [Assumption: standard statistical defect screen.] |

(Borderline zone — e.g., 15–24 fires or +2.0¢ to +3.9¢ edge — defaults to NO-GO / extend read 72 hours rather than forcing a GO.)

3. Binary Decision Memo to Luc (RFQ)

Deliver a single one-page Markdown memo immediately after the final NFL Monday-night/Sunday-night settlements clear. It must contain six exact blocks:

Header & Binary Call: RECOMMENDATION: GO — AUTHORIZE WINDOW 1 LIVE or RECOMMENDATION: NO-GO — REMAIN READ-ONLY, date/time, active host, and monthly host cost ($0 or $4–$6).

Pass/Fail Scorecard Table: Every bar from the table above showing Target, Observed, and Pass/Fail.

Sport & Concentration Breakdown: Admitted count, mean ex-ante edge, realized settled paper P&L, and Z_cal split by NFL, NBA, and NHL, plus single-hour and single-day volume concentration percentages. Also show rotten-leg v2 shadow impact (how many fires it would have cut and their realized paper P&L).

Explicit Blind Spots: Plain-language statement of what read-only tape did not test — specifically live fill rate under competition and live adverse selection when our quotes actually hit Kalshi's wire.

Ratified Live Risk Envelope: Restate the exact already-ratified Window-1 per-contract size, daily cap, exposure cap, and stop-loss dollar limit so Luc sees the exact maximum downside authorized by a GO.

Sign-Off Block: Explicit confirmation that the recorder remains locked in READ_ONLY=true until Luc replies with written authorization for Window 1 live execution.

Half 2 — Kalshi Wide-Spread NBA Prop Quoting (Shadow First)

The objective is to capture Kalshi's repeatable wide-spread NBA player-prop edge (KXNBAREB +5.74¢, KXNBA3PT +6.12¢, KXNBAPTS +4.74¢ in spread ≥ 5¢ moments) during the liquid pregame window (73.5% two-sided at T−4h) using de-vigged market consensus as the sole fair-value anchor (c = 0 for Beezy's prop models). This lane starts strictly in shadow, reuses the Half 1 Kalshi host and maker settlement module, and requires zero paid feeds.

1. The Quoting Rule

Quote passively at the top of wide, two-sided books when consensus says the book leaves clear margin after fees, and pull immediately when spreads collapse, consensus moves, or tip-off approaches.

Eligible Series: KXNBAREB, KXNBA3PT, and KXNBAPTS only. Hard-exclude KXNBAGAME (structurally unquotable at −0.86¢ median, 1¢ spreads) and all non-NBA series.

Spread Entry Gate: Both sides of the Kalshi book must be populated (best_yes_bid ≥ 1¢ and best_no_bid ≥ 1¢, giving best_yes_ask = 100 − best_no_bid), AND spread = best_yes_ask − best_yes_bid must be between 5¢ and 25¢ inclusive. The 5¢ floor enforces the wide-moment regime from the quoting-targets memo (mandatory for KXNBAPTS, which is −0.29¢ unconditionally); the 25¢ ceiling avoids dead placeholder books with zero taker flow [Assumption: 25¢ upper cap not in record].

Quote Placement Relative to the Book:

Convert consensus fair probability p_fair into cents: FV_yes = 100 × p_fair and FV_no = 100 × (1 − p_fair).

Compute the maximum safe bid per side after Kalshi's maker fee (maker_fee_cents(p)) and a minimum net edge buffer (min_net_edge = 1.5¢ [Assumption: not in record — preserves positive capture after minor pickoff]):

max_yes_bid = floor(FV_yes − maker_fee_cents(FV_yes) − 1.5¢)

max_no_bid = floor(FV_no − maker_fee_cents(FV_no) − 1.5¢)

(Record gap: Kalshi's exact NBA prop maker fee formula is not stated in the consult pack. Implement maker_fee_cents(p) as a configurable schedule matching Kalshi's published live fee table for these series — e.g., ceil(0.0175 * p * (100 - p) / 100) if maker fee applies, or 0¢ if fee-free — and verify against live account fee docs before shadow launch.)

Penny-Improve or Join Top of Book Only:

For YES: target q_yes = min(best_yes_bid + 1¢, max_yes_bid). Never cross the ask (q_yes ≤ best_yes_ask − 1¢). If q_yes is strictly below best_yes_bid, do not quote YES (never sit behind top of book; single-sided quoting on the other side is permitted as long as the Kalshi book itself is two-sided and ≥ 5¢ wide).

For NO: symmetric (q_no = min(best_no_bid + 1¢, max_no_bid), capped at best_no_ask − 1¢, skip if below best_no_bid).

Price Tail Guard: Do not quote prices below 10¢ or above 90¢ [Assumption: not in record — avoids tail-probability calibration noise].

Size (Shadow Standard & Future Micro-Live Reference): 10 contracts per side per active quote [Assumption: not in record — ~$3–$7 risk per fill, sized below typical top-of-book depth].

The T-Window: Quote strictly from T−4h to T−45m before scheduled tip-off [Assumption: stop time not in record — captures the 73.5% two-sided pregame regime while exiting before the T−30m official NBA starting-lineup/injury cliff where presence collapses toward 10.7% and adverse selection spikes]. Keep logging book and consensus snapshots through tip-off for closing markout measurement.

Refresh and Cancel Triggers:

Evaluation Cadence: Every 30 seconds via existing REST/snapshot polling [Assumption: matches zero-paid-feed constraint].

Reprice Trigger: Update simulated quote whenever target q shifts by ≥ 1¢ or another maker steps ahead and max_bid still allows stepping up.

Immediate Cancel Triggers (pull quote on the same cycle):

Kalshi spread narrows under 5¢ or exceeds 25¢, or book turns one-sided.

Fair-value anchor breaches staleness limit or book-dispersion limit.

Player injury status flips from Active/Probable to Questionable/Doubtful/Out (via existing pinned pandas injury guard).

Consensus fair value moves by ≥ 3.0pp inside any 5-minute window (pull immediately and apply a 15-minute cooldown on that player to avoid toxic news flow) [Assumption: not in record].

Clock reaches T−45m.

Inventory and Per-Market Caps (Tracked in Shadow, Hard-Enforced in Any Future Live Window): [All caps below are assumptions not in record, sized conservatively for a ~$1,000 bankroll.]

Per-Contract Net Cap: Max 20 contracts net YES or NO (after 2 fills on one side, stop quoting that side; keep quoting the inventory-reducing side).

Per-Player Risk Cap: Max $25 maximum loss summed across PTS, REB, and 3PT for the same player (prevents correlated blowout or early-foul exposure).

Per-Game Risk Cap: Max $50 maximum loss across all players in one game.

Daily Cap (Shadow Simulation / Future Live Reference): Max $150 open risk concurrently and $50 simulated daily stop-loss (halts quoting for the remainder of the slate if breached).

2. Fair-Value Anchor Construction

Anchor strictly to sharp-weighted two-way sportsbook consensus from Beezy's existing snapshot pipeline. Hardcode prop-model blend weight to c = 0.00 — zero model probabilities enter this pricer.

Constituent Books: Pull all two-way player-prop Over/Under lines already present in Beezy's existing odds snapshot feed (no new paid feeds). (Record gap: the consult pack does not enumerate the exact live book list inside Beezy's current snapshot feed.) Apply this deterministic inclusion rule:

Include every two-way book quoting the exact matching half-point threshold (N+ on Kalshi maps strictly to Over N − 0.5 / Under N − 0.5; e.g., Kalshi "7+ rebounds" maps only to Over/Under 6.5 rebounds). Never interpolate across rungs using a distribution model.

Exclude Kalshi itself, exclude any one-way book, and exclude any book on Beezy's adverse/cursed exclusion list.

Weight low-vig sharp/exchange books (total market hold ≤ 5.5%, such as Pinnacle, Circa, BookMaker, ProphetX where available in the existing feed) at 2× and standard two-way retail books (hold 5.6%–7.5%) at 1× [Assumption: weights not in record]. Exclude any book with hold exceeding 8.0%.

De-Vig Method: Apply Power de-vig (already in Beezy's ev/ pipeline) independently to each qualifying book's two-way prices to obtain each book's fair Over probability p_i. Combine constituent books using the weighted median of p_i (immune to a single stale retail outlier).

Minimum Quorum, Dispersion, and Staleness Limits: [Assumptions: exact existing snapshot cadence not in record.]

Staleness Limit: Discard any book quote whose upstream timestamp is older than max(180 seconds, 2 × feed_poll_interval), hard-capped at 300 seconds (5 minutes).

Minimum Quorum: Require at least 3 fresh qualifying two-way books (at least 1 sharp/low-vig book if present in feed; otherwise 4 fresh two-way books). If quorum fails, do not quote.

Dispersion Guard: Compute book_dispersion_pp = max(p_i) − min(p_i) across fresh books. If dispersion exceeds 4.0pp, suppress quoting (indicates unpropagated lineup/injury news).

3. The Shadow Harness

The shadow harness logs every opportunity and models realistic queue priority and latency so shadow results do not suffer from demo-replay optimism.

Per-Opportunity Schema (Append-Only Parquet):

Every 30-second evaluation cycle writes one row per monitored contract with five field groups:

Contract Metadata: opp_id, ts_utc, game_id, tip_ts_utc, minutes_to_tip, kalshi_ticker, series, player_id, line_threshold.

Kalshi Book State: best_yes_bid, best_yes_ask, yes_bid_size, yes_ask_size, spread_cents, is_two_sided, last_trade_price, cum_volume, interval_trade_volume.

Consensus Anchor State: fv_yes_prob, n_fresh_books, max_book_age_sec, book_dispersion_pp, constituent_books_json.

Quoter Output: action (QUOTE_BOTH, QUOTE_YES, QUOTE_NO, SKIP, CANCEL), reason_code, sim_yes_bid, sim_no_bid, sim_size, yes_queue_mode (IMPROVE_1C/JOIN_TOP), no_queue_mode, ex_ante_net_edge_yes, ex_ante_net_edge_no, sim_inventory_net.

Async Post-Fill / Settlement Columns: fill_conservative_qty, fill_secondary_qty, fill_side, fill_price, fill_ts_utc, fv_t_plus_15m, fv_close_t_minus_5m, kalshi_mid_close, settled_outcome, realized_pnl_cents.

Honest Shadow Fill Simulation (Explicit Queue-Position Rules):

Run two fill models in parallel; only the Primary Conservative model counts toward graduation:

Primary (Conservative — Binding for Graduation):

When Penny-Improving (IMPROVE_1C, queue position = 0): Credit a fill if, while the quote is active, Kalshi prints a trade at or below sim_bid (or best_ask drops to ≤ sim_bid), for quantity min(sim_size, observed_volume_at_or_through_price).

When Joining Top of Book (JOIN_TOP, queue position = back of existing best_bid_size): Credit a fill only if price trades strictly through sim_bid, OR cumulative volume traded at sim_bid while our quote sits unbroken exceeds initial_best_bid_size + sim_size. Never assume front-of-queue on a join.

Asymmetric Latency / Adverse-Selection Haircut: (a) Deny benign fills occurring within 5 seconds of initial quote placement (accounts for order-routing delay); and (b) Force-fill toxic events — if consensus fv jumps against our resting side by ≥ 3.0pp inside a single 30-second poll interval before our cancel loop fires, assume a faster taker picked us off for the full sim_size at our stale sim_bid [Assumption: conservative proxy for 30s REST polling risk without a paid websocket].

Secondary (Diagnostic Upper Bound): Credits IMPROVE_1C on touch and credits JOIN_TOP proportionally (sim_size / (initial_best_bid_size + sim_size) of traded volume at sim_bid) without forced toxic fills. Used solely to measure sensitivity to queue and latency assumptions.

Metrics Reported (Daily + Window Summary):

Closing Markout (Primary Edge Metric): Mean (fv_close_t_minus_5m − fill_price − maker_fee_cents) in cents per contract (signed for position), plus closing markout vs. Kalshi's T−5m mid. Directly comparable to NOV-03's +4.93¢.

Pickoff Drift (Adverse Selection): Mean (fv_t_plus_15m − fv_at_fill) in percentage points (signed for position; negative = picked off). Directly comparable to NOV-03's −0.19pp.

Fill Rate and Throughput: Conservative fills per NBA slate, contracts filled per slate, fills per 100 active quote-hours, split by series (REB/3PT/PTS) and by IMPROVE_1C vs. JOIN_TOP.

Realized Settled Paper P&L & Z_cal: Total settled paper profit, ROI on collateral, and standardized win-rate deviation vs. fv_close_t_minus_5m.

Skip/Block Funnel: Percentage of wide-spread opportunities lost to staleness, missing quorum, dispersion, or exact-line mapping gaps (diagnoses whether the existing free snapshot feed is fast enough).

4. Shadow Graduation Bars and Kill Criteria

Graduate to a binary live-go decision memo for Luc once the shadow harness proves both real closing edge and enough fill volume to avoid the Novig SOG empty-book trap.

Minimum Shadow Window: 7 active NBA slates (roughly 8–10 calendar days) AND at least 60 conservative simulated fills pooled across the three series (or ≥ 25 fills in one series if graduating a single series first). [Assumption: not in record — aligned to fast December readout.]

| Criterion | Graduation Bar (GO Memo to Luc) | Kill / Drop Trigger |
|---|---|---|
| Closing Markout (Net) | Pooled mean ≥ +1.50¢/contract, 90% CI lower bound above 0.0¢ (t≥1.65). | Pooled mean under +0.50¢/contract at 7 slates (kill lane); any single series with ≥ 25 fills and markout ≤ 0.0¢ (drop series). |
| 15-Min Pickoff Drift | Better than −1.50pp (less than 1.5¢ immediate toxic drag). | Worse than −3.00pp after 3 slates and ≥ 25 fills (early kill — REST latency too slow); or worse than −2.50pp on any series at 7 slates (drop series). |
| Fill Volume (Conservative) | ≥ 8 simulated fills per NBA slate (≥ 80 contracts/slate at 10-contract size). | Under 20 total fills across 7 slates (under ~3 fills/slate — empty-book failure like Novig SOG; kill lane). |
| Feed Usability (Skip Rate) | Staleness + missing-quorum skips under 25% of wide-spread opportunities. | Over 60% of wide-spread opportunities blocked by staleness or thin consensus (existing snapshot feed cannot support this lane without a paid feed; kill lane). |
| Settlement & Calibration | 100% settlement match via maker module; Z_cal ≥ −2.0. | Any unresolved settlement mismatch or Z_cal worse than −2.0 (hold and audit line-mapping / de-vig math). |

(All graduation and kill thresholds above are explicit engineering assumptions not present in the record. If all bars pass, output a one-page binary decision memo to Luc identical in structure to Half 1 Section 3, proposing micro-live entry under the capped $150 open-risk / $50 daily stop-loss envelope. Shadow remains read-only until Luc's explicit live-go.)

5. Code Reuse vs. Genuinely New Code

Keep the build tight by reusing the exact authentication, storage, settlement, and de-vig plumbing already proven in the repo. Zero new databases, zero new paid feeds, and $0 incremental hosting (co-located on the Half 1 host).

Reused As-Is (Zero Rewrite):

From Kalshi RFQ Pipe (PR #368): RSA-PSS auth client, secret loader, read-only hard lock, Cloud Run / VPS deployment config, incremental Parquet banking layer, and 60-second heartbeat watchdog.

From Maker Settlement Module: Official Kalshi settlement backfill and outcome matcher (already merged and verified against the NOV-03 manual backfill).

From Existing Beezy Board Pipeline: Power de-vigging function, existing sportsbook prop odds snapshot ingestor, and the pinned-pandas injury-status guard.

Genuinely New Code (4 Focused Modules, ~650–700 LOC Total):

kalshi_nba_ticker_mapper.py (~150 LOC): Deterministic parser mapping KXNBAREB, KXNBA3PT, and KXNBAPTS tickers (N+) to canonical player IDs and exact half-point consensus lines (N − 0.5), backed by 100% exact-match unit tests.

consensus_fv_anchor.py (~120 LOC): Reads existing odds snapshots, enforces freshness/quorum/hold filters, runs existing Power de-vig per book, computes sharp-weighted median and dispersion, and hardcodes c = 0.00.

kalshi_wide_quoter_rules.py (~150 LOC): Pure stateless function implementing the 5¢–25¢ spread gate, T−4h to T−45m window, fee-adjusted penny-improve/join pricing, cancel/cooldown triggers, and per-contract/player/game simulated inventory caps.

kalshi_prop_shadow_harness.py (~250 LOC): 30-second poll loop fetching Kalshi books and trades, calling the quoter, executing the Primary Conservative and Secondary shadow fill simulators (including queue tracking and forced toxic-move fills), banking Parquet rows, and printing the daily/7-slate scorecard.

Assumptions Ledger (Numbers Not Present in Record)

Every threshold below was specified to make the build unambiguous and should be reviewed or overridden by Luc only if desired before launch:

Half 1: Heartbeat gap break = 60s; compressed prod-tape read = 72h incl. 1 NFL Sunday; GO flow floor = ≥ 25 NFL / ≥ 40 total admitted fires (NO-GO < 15); GO ex-ante edge = ≥ +4.0¢ pooled / ≥ +6.0¢ NFL (NO-GO < +2.0¢ / < +3.0¢); GO competitiveness = ≥ 25% if clearing prints exposed (NO-GO < 10%); leg staleness limit = 180s (< 5% stale); calibration sanity = Z_cal ≥ −2.0.

Half 2: Max spread cap = 25¢; price tail guard = 10¢–90¢; minimum net edge buffer = 1.5¢ above Kalshi's published live maker fee schedule (fee schedule itself must be pulled from Kalshi docs); shadow size = 10 contracts/side; T-window stop = T−45m; poll cadence = 30s; sharp-move cancel/cooldown = ≥ 3.0pp in 5 min / 15-min cooldown; simulated inventory caps = 20 contracts/market, $25/player, $50/game, $150/day open, $50/day stop; book weights = 2× sharp (hold ≤ 5.5%) / 1× retail (≤ 7.5%), quorum ≥ 3 fresh books, staleness max(180s, 2× poll) capped at 300s, dispersion ≤ 4.0pp; shadow latency haircut = 5s benign fill denial + forced fill on ≥ 3.0pp adverse move in 30s; graduation = 7 NBA slates + ≥ 60 conservative fills (≥ 8/slate), closing markout ≥ +1.50¢ (t≥1.65), pickoff drift better than −1.50pp, skip rate < 25% (kill > 60% or early pickoff worse than −3.00pp at 3 slates).

Ready to lock the sequenced cloud-cost and lane freeze list next?
