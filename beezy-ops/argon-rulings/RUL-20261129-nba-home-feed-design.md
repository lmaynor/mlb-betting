# RUL-20261129-nba-home-feed-design

Source: Gemini web app chat "NFL In-Play Trading Desk Rules" (https://gemini.google.com/app/78d55e6e4be3451d), Neon High, consulted 2026-11-29 ~4:26-4:29 PM CT at Luc's direction ("Ask neon how we should do it if VPS doesn't work -- run live on our PC?"). Verbatim response below.

---

Verdict: Approve the Chicago home-PC local poller pushing play diffs to us-central1 as the immediate $0 Stage 0 proof, then migrate to a dedicated ~$100 wired home appliance (Raspberry Pi or N100 mini-PC) ONLY after cdn.nba.com clears Gate 0. Reject commercial residential proxies and cloud-pulled VPN exit nodes. Keep ESPN running in the cloud as a zero-cost benchmark and cold witness, never as your sole basis to kill or greenlight NBA.

Adding a ~20 ms Chicago-to-Iowa push hop to cut ~25 to 35 seconds off ESPN's 40-second upstream lag is a ~1,000:1 latency trade with $0 marginal infrastructure spend.

1. Evaluation of Acquisition Alternatives

Option | Added Latency | Cost | Failure / Ban Risk | Ruling
Home PC local poller + push | ~15 to 40 ms | $0 | Medium (Windows sleep/reboot, user workload) | BUILD NOW for Stage 0 proof (48 hours)
Dedicated home appliance (Pi 5 / N100 on Ethernet) | ~15 to 40 ms | ~$80 to $120 one-time | Low (headless Linux, auto-boot, no desktop interference) | PRODUCTION TARGET only after Gate 0 passes
Commercial residential proxies | 250 to 1,500+ ms (high jitter) | $50 to $150/mo (bandwidth burns fast at 1-2s polls) | High (dirty shared IPs, Akamai bot-score blocks, mid-game IP rotation drops) | REJECT (violates cost discipline and adds worst-case jitter)
Tailscale / WireGuard exit node at home (cloud pulls) | ~35 to 80 ms (2x WAN hops per poll) | $0 | Medium-High (same PC sleep risk, plus larger inbound network surface to home LAN) | REJECT (push-only forwarder is faster and strictly safer)
Abandon league feed; tune ESPN only | ~30 to 35 s remaining (tightening 12s poll to 2s saves only ~5s) | $0 | Very low | REJECT AS PRIMARY (keep running in cloud as free witness; never kill NBA based on a 35s feed)

Note on the ESPN stale hit: Finding one 14c stale touch ($3,111 depth, still stale 3s after a ~40s ESPN print) is encouraging because it proves some Kalshi NBA market makers either miss plays or reprice very slowly. It does not prove ESPN is fast enough across a full 15-game slate. If cdn.nba.com arrives 25 seconds earlier, you capture both that slow cohort and the 5-to-35-second stale cohort that ESPN never sees.

2. Architecture Specification

Poller Placement, Cadence, and Anti-Ban Discipline

Host: Chicago home PC (wired Ethernet strongly preferred over Wi-Fi) for Stage 0; headless Linux mini-PC/Pi for production.

Scoreboard discovery (todaysScoreboard): Poll every 45 seconds only to track gameStatus (1 pregame, 2 live, 3 final) and active game_ids.

Play-by-play (playbyplay_{gameId}.json): Poll only games with gameStatus == 2:

Q1 to Q2: every 2.5 seconds per active game (fee-clearing single plays are rare early; save request budget).

Q3 to Q4 (and OT): every 1.25 seconds per active game, tightening to 1.0 second in Q4 with |D| ≤ 15.

Jitter and cap: Apply ±15% uniform jitter per game loop so requests never fire in synchronized bursts. Cap total residential egress at ≤ 6 requests/second across all active games (on 10+ simultaneous games, prioritize Q3/Q4 and liquid Kalshi books).

Akamai-friendly HTTP hygiene (mandatory):

Use persistent HTTP/2 keep-alive sessions with Accept-Encoding: gzip, br and conditional GET headers (If-None-Match / ETag and If-Modified-Since). Akamai returns lightweight 304 Not Modified responses from edge cache between plays, cutting bandwidth by >90% and lowering WAF heat.

Use browser-matched TLS/HTTP2 impersonation (curl_cffi Chrome profile) from Day 1 so Akamai's JA3/JA4 fingerprint check never flags Python requests/httpx.

Backoff: On any HTTP 429 or 403, back off 5s -> 15s -> 45s -> halt that poller and alert cloud. Never hammer a 403.

Transport, Governing Timestamp, and Clock Sync

Transport: Outbound WebSocket (WSS over TLS 1.3) from home to a dedicated ingest process on your us-central1 VM (or persistent HTTP/2 POST with keep-alive if faster to ship for Stage 0).

Diff-only payloads: The home poller parses the JSON locally, tracks max_action_number (plus a hash of the last 5 actions to catch NBA stat revisions), and forwards only new or modified action objects (~500 bytes per play, never the full 250 KB PBP file).

Four logged timestamps per play:

nba_time_actual: UTC string inside NBA JSON (diagnostic only; unreliable for execution).

home_recv_utc: UTC instant HTTP 200 completes on home host.

cloud_ingest_utc: UTC instant the us-central1 ingest server receives and validates the forwarded event.

book_snap_utc: UTC instant of the Kalshi book snapshot on us-central1.

Which timestamp governs: cloud_ingest_utc governs both Stage 0 staleness grading and live execution. Your executor cannot act until the play reaches us-central1. Grading against cloud_ingest_utc puts play arrival and Kalshi order books on the exact same machine clock (zero cross-host clock skew in your edge math) and honestly charges you for the forwarding hop. Use hop_ms = cloud_ingest_utc - home_recv_utc strictly as a health filter: reject/do not trade any play with hop_ms > 500 ms (or < -50 ms, indicating clock drift).

Clock-sync requirements:

Cloud (us-central1): GCP metadata NTP via chrony (typically < 2 ms offset).

Home PC (Windows): Stock Windows W32Time drifts 100 to 500 ms and is inadequate for hop telemetry. Install Meinberg NTP on Windows (or tighten W32Time SpecialPollInterval to 64 seconds against time.cloudflare.com), and use chrony once moved to Linux.

Hard sync bar: abs(clock_offset) <= 25 ms, verified continuously via NTP-style 4-timestamp math on the 5-second WebSocket heartbeat. Warn at > 50 ms; freeze telemetry audit at > 200 ms.

Home-to-Cloud Hop Latency vs. ESPN Delay

Chicago residential to GCP us-central1 (Council Bluffs, IA, ~430 miles):

Fiber: 12 to 20 ms RTT (6 to 10 ms one-way).

Coax cable (Comcast/Xfinity): 18 to 35 ms RTT (9 to 18 ms one-way).

Local JSON diff + serialize + cloud validate: +5 to 15 ms.

Total hop overhead: 15 to 40 ms typical (p99 < 100 ms).

Net latency comparison: cdn.nba.com typically prints 3 to 12 seconds after arena action vs. your measured ~40-second ESPN median. Even accounting for a 1.25s poll cadence and 30 ms hop, you replace a ~40s pipeline with a ~5 to 13s pipeline, recovering ~25 to 35 seconds of lead time for a 0.03-second hop tax.

Reliability Engineering

Preventing PC sleep/reboot (Stage 0 on Windows):

Inside the Python poller, invoke ctypes.windll.kernel32.SetThreadExecutionState(0x80000001) (ES_CONTINUOUS | ES_SYSTEM_REQUIRED) whenever active_games > 0, releasing it when the slate ends. This stops idle sleep without leaving the machine awake 24/7.

Set Windows Update Active Hours to cover 5:00 PM to 1:00 AM CT (pause auto-updates during the 48-hour test).

Run under a restart loop (NSSM or Task Scheduler restart-on-failure every 5s).

Game-window-only scheduling: Fetch daily tipoff schedule at 12:00 PM CT. Enable active polling T-10 minutes before first tip through T+10 minutes after last final. Zero polling overnight or during non-game hours.

Watchdog and heartbeat: Home sends a heartbeat every 5.0 seconds during active windows: {seq, home_utc, active_games, http_200_count, http_304_count, error_streak, p95_cdn_ms}.

Cloud state machine: HEALTHY (heartbeat age <= 10s, error_streak == 0), DEGRADED (10 to 15s or 1-2 transient errors), DARK (> 15s or error_streak >= 3 or any 403/429 ban lock).

Fire an immediate alert to your operational channel on any transition to DARK.

Failover to ESPN when home feed is dark (fail-closed by default):

Open positions: Never impacted. Your existing exit stack (passive take-profit, 25s time stop, -6c adverse stop) runs on Kalshi books and cloud wall clock, so open trades close cleanly even if the home ISP dies mid-play.

New entries: Freeze new NBA entries immediately when NBA_HOME_FEED == DARK. Do not auto-failover to ESPN for live trading unless ESPN independently passes Gate 0 and Stage 2 shadow bars on its own ~40s latency profile. If you later authorize ESPN as a secondary live feed, tag every event with feed_source, deduplicate on (game_id, period, clock_sec, home_score, away_score) so a reconnecting home feed cannot re-fire a play ESPN already traded, and enforce a 30-second entry cooldown after any feed switchover.

Security Boundaries (One-Way Read-Only Sensor)

Treat the home machine as an untrusted sensor sitting outside your trading perimeter.

Strict zero-secret rule on home: Store zero Kalshi API/private keys, zero GCP IAM credentials, zero SSH keys to trading hosts, and zero database write credentials on the home PC. Compromise of the home PC must yield zero access to balances, orders, or execution logic.

Authentication and transport lock:

Authenticate the push connection over Tailscale ACL (allowing ONLY home-poller -> cloud-ingest:8443, no SSH, no reverse routing into home LAN, no subnet router) plus an HMAC-SHA256 signed payload (256-bit ingest-only shared secret, rotated independently of all trading keys, with a ±30s replay window). If skipping Tailscale for Hour-1 MVP, use TLS 1.3 + static IP allowlist (or Cloudflare Tunnel / mTLS client cert) + the HMAC secret.

Cloud-side blast-radius guards: The ingest endpoint accepts only schema-valid NBA play objects (<= 64 KB), rate-limits to 20 msg/sec, rejects impossible state jumps (delta_pts > 4 on a single action or non-monotonic clock/score without revision flag), and relies on your existing downstream caps (max 1 position/game, 4 entries/game, -$12/game and -$40/session kills) plus anchored-gate bounds so even a corrupted sensor cannot blow up the account.

3. Stage 0 / Gate 0 Measurement Consequence

Verdict: The home feed is a Gate 0 requirement (dual-track rerun condition), NOT a post-gate optimization.

Do not let a ~40-second ESPN feed veto the entire NBA port, and do not promote cdn.nba.com without measuring its real-world Akamai cache delay against Kalshi books.

Dual-track Stage 0 protocol: Keep ESPN polling in the cloud alongside the new home cdn.nba.com forwarder so both feeds stamp the exact same ~15 NBA games against the exact same Kalshi order-book tape.

Independent Gate 0 scoring: Grade each feed separately on the identical Gate 0 bar: across ≥ 15 games and ≥ 100 Q3/Q4 plays with ≥ 5.0c fundamental WP jump, at least 15% of plays must leave Kalshi's touch stale by ≥ 4.5c for ≥ 3.0 seconds after cloud_ingest_utc, with ≥ $500 resting depth at the stale touch.

Decision table:

cdn.nba.com passes Gate 0 AND beats ESPN median arrival by ≥ 5.0s: Promote cdn.nba.com as primary feed; proceed immediately to Stage 1 bottom-up possession engine and buy the ~$100 appliance only after Stage 2 paper shadow clears.

cdn.nba.com fails Gate 0, ESPN passes: Halt and audit why (e.g., whether ESPN's apparent pass was driven by 1-2 anomalous games or whether Akamai cached cdn.nba.com badly). Do not ship live until reconciled.

Both fail Gate 0: Clean falsification. Kill Kalshi NBA taker sniping by December 2 without spending 10 days building the possession simulator, and reallocate December engineering to passive maker quoting or NFL Weeks 14 to 18.

4. Minimal Build Order and Kill Criteria

Time-box the route proof to 3 to 4 hours of engineering before tonight's or tomorrow's slate. Do not buy hardware, build a dashboard, or refactor the signal engine until Step 3 clears.

Step 1 (Hour 0 to 1): Local Akamai Endurance Check (no cloud code).

Run one standalone Python script (curl_cffi + ETag + gzip) on the Chicago PC against todaysScoreboard and 2 live games at 1.5s cadence for 30 minutes (~2,400 requests).

Confirm: > 99% HTTP 200/304, zero 403/429, p95 CDN RTT < 400 ms.

Step 2 (Hour 1 to 3): Minimal Diff Forwarder + Cloud Ingest Logger.

Add a ~120-line forwarder pushing new actionNumber JSON diffs over persistent WSS/HTTPS with the HMAC ingest secret to a minimal endpoint on us-central1.

Write (game_id, action_num, period, clock, score_h, score_a, home_recv_utc, cloud_ingest_utc, hop_ms) into the exact same Stage 0 audit store alongside ESPN prints and Kalshi book snaps. Add the 5s heartbeat log and SetThreadExecutionState sleep guard.

Step 3 (Nights 1 to 2, Nov 30 to Dec 1, ~15 live games): Paired Dual-Feed Gate 0 Audit.

Collect matched plays across cdn.nba.com, ESPN, and Kalshi books. Compute: (a) median and p25 lead time of cdn.nba.com over ESPN, (b) hop_ms median and p99, (c) HTTP error/ban rate, and (d) Gate 0 stale-book pass rate at cloud_ingest_utc + 3.0s.

Step 4 (Deferred until Gate 0 + Stage 2 Shadow Pass): Hardware Hardening.

Only after the strategy proves positive net PnL in shadow (>= +1.5c/contract across 5 slates), spend ~$100 on a wired headless mini-PC/Pi running chrony and systemd so the live production feed is permanently decoupled from your main Windows workstation.

Hard Kill Evidence (Any One Kills This Route)

Residential Akamai ban: HTTP 403 or 429 rate > 2.0% across 2 nights at 1.5s ETag-cached polling with browser TLS impersonation (proves residential IP polling is also blocked or throttled).

Negligible speed advantage over ESPN: Median espn_recv_utc - cloud_ingest_utc < 5.0 seconds across ≥ 100 matched plays (Akamai edge caching erases the value of maintaining a residential leg).

Unstable residential link: hop_ms p95 > 500 ms, or unplanned DARK outages exceeding 1 per slate / > 2% of live game minutes on wired Ethernet.

Gate 0 market-speed kill: Even with cdn.nba.com arriving 20+ seconds ahead of ESPN, < 15% of qualified Q3/Q4 plays leave Kalshi's touch stale by ≥ 4.5c for ≥ 3.0s with ≥ $500 depth (proves Kalshi's automated market makers already front-run the public NBA CDN).
