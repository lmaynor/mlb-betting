# Kalshi rate broker as the estate's shared account control — Dec 30, 2026

**Outcome, plainly: Astra's step 2 is executed. The rate broker is a supervised
standing service, S2 is configured to route through it at the re-arm, every
other active Kalshi consumer on this account is inventoried and either
broker-routed or explicitly bounded with numbers, and nothing had to be
paused. The live ten-minute contention case passed the protected bar: zero
Tier 0 429s, zero balance 429s, and every one of the 329 venue requests
broker-attributed. Two 429s did occur, both on unprotected public orderbook
reads by the Tier 1/2 simulators against a single ticker; the mechanism is
identified below and is a venue per-endpoint limit the broker's
account-bucket model does not price. The S2 runner was not started or armed.**

Authority: Astra ruling of Dec 30, 2026
(`astra-rulings/2026-12-30-rfq-launch-ASTRA-RULING.md`, step 2), under Luc's
"get RFQ ready" order. Broker code: Build 2
(`mlb/execution/kalshi/rate_broker.py` on `beezy-ops/ops-226-read-budget-build2`,
report `S2-READ-BUDGET-BUILD-2026-12-30.md`).

## The service

- Unit: `kalshi-rate-broker.service` (systemd, enabled, `Restart=on-failure`),
  installed at `/etc/systemd/system/`; canonical copy, guard, limits, logs and
  this lane's harness live in the state dir `~/workspace/beezy/kalshi-rate-broker/`.
- `service_guard.py` in the state dir follows the estate pattern (OPS-223 /
  OPS-226 guards): it reinstalls the unit from the canonical copy if /etc is
  wiped or drifts, daemon-reloads, enables, and starts the service; silent
  exit 0 when everything is in place. It installed the unit and started the
  service on its first run, and re-ran silent after. (Hooking this guard into
  the Ops health checks guard-cron set is the one parent follow-up; the unit
  itself is enabled, so ordinary reboots are covered, and VM-replacement
  recovery uses the same guard script the other services rely on.)
- Socket: `/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock`.
- Limits: the measured Basic payload from Build 2's live read
  (`limits.json`: read bucket 600 / refill 200/s, write 100 / 100, tier
  `basic`, no grants), `s2_live=True`. The broker snapshot confirms
  `used_defaults=False` and the real bucket shapes.
- The broker makes no venue calls and holds no credentials; it is a local
  token-bucket accounting daemon. Consumers acquire before a Kalshi REST
  call and report the outcome (status + rate-limit headers).
- Proofs run today: `status` snapshot healthy; a Tier 1 acquire + real venue
  read + report round-trip attributed to the test consumer; `systemctl
  restart` recovery verified (service active, buckets re-initialized from the
  measured limits, guard silent afterward).

## S2 configuration (step: ready for the re-arm)

`ops-226-runner.service` now carries
`Environment=KALSHI_RATE_BROKER_SOCKET=/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock`
in both the canonical copy (S2 state dir) and `/etc/systemd/system/`
(daemon-reloaded; the two copies verified identical). The Build 2 code reads
exactly this variable (`s2_read_budget.py`: consumer `ops226_s2`, Tier 0).
**The service remains inactive.** Configuration only: nothing was started
or armed by this lane.

## Inventory of active Kalshi consumers (grounded in code, units, processes, cron state)

| # | Consumer | Calls (evidence) | Rate profile | Req/Opt | Owner / lane | Status |
|---|---|---|---|---|---|---|
| 1 | OPS-226 S2 runner (`ops226_s2`) | Signed reads: balance, scoped quotes list (`user_filter=self`), leg market status, settlement/recovery lookups; writes: create/confirm/cancel quote (`s2_read_budget.py`, `s2_engine.py`, Build 2 branch) | Currently DOWN (unit inactive since the Dec 30 429 hard stop). When armed: balance poll 120 s idle / 30 s active, quotes poll 15 s while open, 2.0 s minimum REST spacing, Tier 0 hard reservations (40% read, 60% write, exclusive balance spacing lock 1.1 s) | Required | OPS-226 | **ROUTED** (code + unit env set; starts at the re-arm) |
| 2 | OPS-223 control runner | RFQ websocket primary; REST writes `send_quote` / `confirm_quote` / `delete_quote` event-driven (`kalshi_transport.py`); REST reads confined to boot, recovery and reconcile paths in its engine | Single process, frozen terms ($60 envelope, $1/quote, exactly-1-contract); zero lifetime sends observed | Required | OPS-223 | **BOUNDED** (explicit allocation below; routing is the follow-up when the mak02 tree next opens, Astra's allowed interim) |
| 3 | TTL watchdog (`ttl-watchdog.service`, active) | `get_quote` + DELETE quote, only for quotes owned by the three arms and past TTL + grace (`ttl_watchdog.py`; reads arm journals locally) | 2 s sweep loop; zero venue calls when no stale owned quotes exist (the standing case); at most one get + one delete per stale quote per sweep; its sweep already stops on a 429 | Required (safety) | OPS-223/225/226 | **BOUNDED** (numbers at left; broker routing follows with the mak02 tree, same follow-up as #2) |
| 4 | Props taker desk (`desk.py`, running under `run_props_taker_desk.sh`) | Public `GET /markets/{ticker}/orderbook`, unauthenticated (`desk.py` line 179) | Self-paced `POLL_PACE_S = 0.25` (at most 4 reads/s), `CYCLE_SLEEP_S = 60`, each served ticker read once per cycle | Optional (paper shadow; zero FIRE to date) | Props desk lane | **BOUNDED** (its own pacing constants are the bound; inside Tier 2's 10% read allocation) |
| 5 | MAK-07 CBB maker-fade capture (`mak07_cbb_capture`) | Public `GET /events` (one known series), batch `GET /markets/orderbooks` (25 tickers/call), `GET /markets/trades` (`capture.py`) | `PACE_S = 0.2` (at most 5 calls/s) inside capture windows only; 10 s live cadence; 60 s trades sweep; daily cron launch, preregistered window ends Jan 4, 2027 | Optional (paper screen) | MAK-07 | **ROUTED** (Tier 2 wrap added by agy at the single `get_json` helper; see below) |
| 6 | Rebounds shadow arms (`kalshi_wide`) | Public reads via a `requests` session at fire-mapping time, about one lookup per fire (`modeling/build1/rebounds_shadow.py`) | One daily batch run (cron `rebounds-shadow-arms-daily`); volume bounded by the day's fire count | Optional (paper shadow) | OPS-202 | **BOUNDED** (daily batch, per-fire lookups only) |
| 7 | Ad hoc lanes and one-off reads (incl. taker tests) | Episodic signed/public reads from lane work | Episodic; the Dec 29 taker-test 429s came from this class (a bulk scan) | Optional | Whichever lane | **BOUNDED BY POLICY** (below) |
| 8 | Kalshi RFQ tape recorder (`kalshi-recorder-1`, GCP VM) | RFQ websocket + REST recording on its own VM; verified RUNNING via `gcloud` today | Continuous recorder duty cycle on its own host | Required (tape) | Recorder lane | **OFF-VM** (cannot reach this VM's socket; bounded by its recorder design; the one active consumer whose traffic is not broker-attributed — named residual) |

Explicit allocation for the bounded consumers (against the measured Basic
budget, read 200/s refill / 600 burst, write 100/100): OPS-223 and the TTL
watchdog together hold the Tier 1 share (at most 40% of read_general; the
watchdog's write deletes ride the non-reserved write share and are
lifecycle operations). The desk (#4) and the rebounds batch (#6) sit inside
the Tier 2 share (at most 10% of read_general) by their own pacing, which is
far tighter than the share. MAK-07 (#5) is inside Tier 2 by enforcement, not
just arithmetic. Ad hoc work (#7) is Tier 2 through the broker client from
today: known-address reads only, no discovery scans (KALSHI-INV-006), and an
optional read that cannot be attributed through the client does not run
while S2 is live — that is Astra's pause condition, stated as the standing
rule so no future lane has to be paused retroactively.

**Paused by this lane: none.** Every optional consumer proved boundable or
routable, so Astra's pause trigger (optional + unattributable + unbounded)
never fired.

Dormant, not active (checked, not counted above): OPS-225 S1 (paused, no
unit installed); the standalone `kalshi_poller.py` / `kalshi_poller_v2.py`
(exited Dec 2, 2026); `rfq-ingress-rs` (shadow only, never integrated);
the kalshi-staleness paper desk (cron disabled); the canary `prop_executor`
(manual, Luc-gated); `panel-fair/kalshi_shadow_quoter` (not running); the
wow-dig weather shadow (a model-comb clone, never deployed — there is no
active weather bot on this VM).

Checked and NOT Kalshi consumers: settlement-capture-nightly (local banks),
nhl-sog-refinement shadow (tape/local masters), cbb-underdogs-confirm
(BestBook + sportsdataverse), cbb-bestbook-closes (BestBook), the NHL-14
goalie poller (DailyFaceoff + NHL schedule), the BestBook recorder and
witness (BestBook), the Novig offset ladder (Novig), and the runner service
guards + health checks (no venue calls; verified in their sources).

## MAK-07 routing (the one code change outside the broker's own tree)

Agy (brief: `kalshi-rate-broker/MAK07-BROKER-ROUTING-AGY-BRIEF-2026-12-30.md`)
wrapped `capture.py`'s single HTTP helper with a stdlib-only broker client:
consumer `mak07_cbb_capture`, Tier 2, `read_general`, `bulk_scan=False`;
acquire before every Kalshi GET, report after every response; a denied or
unreachable broker raises `BrokerDenied` into the capture's existing
retry/pacing structure (Tier 2 fails closed); `PACE_S` pacing untouched;
when `KALSHI_RATE_BROKER_SOCKET` is unset the code path is exactly the old
one. `run_capture.sh` now exports the estate socket path. Parent review:
full diff read; `py_compile` passes; fail-closed proven against a
nonexistent socket; inert proven with the variable unset; one real routed
read (`GET /exchange/status`) landed and appears in the broker's counters
under `mak07_cbb_capture`. The capture has no test suite of its own; the
next scheduled launch (Dec 31, 10:30 CT) is its first full run routed.

## Contention case (live, ten minutes, three tiers)

Harness: `kalshi-rate-broker/contention_run.py`; journal
`contention-2026-12-30.jsonl`; verdict `contention-verdict-2026-12-30.json`.
Profiles are the inventory's own: Tier 0 ran S2's real signed read paths
(balance + scoped quotes list through the production read-only client,
which refuses writes by construction) plus write-bucket reservation probes
(acquire-only; no venue writes were made by this lane); Tier 1 ran the
OPS-223 shape (public orderbook reads, balance only from the broker's
shared cache); Tier 2 ran a noisy ad hoc profile (aggressive reads, 3 s
burst windows each minute, and periodic balance / bulk-scan attempts).
Target ticker: `KXNBAGAME-26DEC30NOPDET-NOP`. Duration 600.1 s.

- Venue requests: **329, every one preceded by a granted broker acquire and
  followed by a report** (granted acquires reconcile exactly with venue
  requests per consumer: Tier 1 sim 124, Tier 0 108 venue of 120 granted
  including 12 write probes, Tier 2 sim 97).
- **Tier 0: 108/108 HTTP 200** (27 balance, 81 scoped quotes). Zero Tier 0 429s.
- **Balance reads: 27/27 HTTP 200.** Zero balance 429s. Tier 1 made zero
  direct balance calls (32 cache reads, 14 hits inside the 10 s freshness
  window; a miss simply means no fresh cached balance, never a venue hit).
- Tier 2 discipline: **58/58 must-deny probes denied** (29 balance, 29
  bulk-scan); 207 further Tier 2 acquires denied by its sub-bucket and
  headroom rules while it still landed 97 reads.
- Two venue 429s, both on `GET /markets/{ticker}/orderbook` for the same
  ticker, at +462.5 s (Tier 1 sim) and +587.0 s (Tier 2 sim), each with
  `x-ratelimit-remaining: 7` while account-bucket responses around them
  showed remaining in the hundreds and only 13 venue requests landed in the
  prior 10 s. The broker recorded both through `report()`
  (`429s_by_consumer: {ops223_control_sim: 1, adhoc_lane_sim: 1}`).

**Verdict.** The pass bar as specified for this step — zero Tier 0 and zero
balance 429s under contention with all traffic attributed — **PASSES**, and
so does Astra's protected-operation set (quote lifecycle, recovery,
balances, cancellation: none 429'd; the only Tier 0 traffic was reads and
all returned 200). The stricter zero-429s-anywhere reading does **not**
hold for unprotected single-ticker orderbook polling: Kalshi evidently
applies a per-endpoint(-class) limit to orderbook reads (both 429s at
remaining = 7 against an account bucket showing hundreds free) that the
broker's one-token-per-request account model does not price. Two
consequences, both recorded rather than silently absorbed: (a) orderbook
pollers must keep per-ticker pacing — the real desk already reads each
ticker once per 60 s cycle; the harness hammered one ticker, which is the
pattern that tripped the limit; (b) a future broker revision should add
endpoint-class weights (orderbook costing more than one token) — a wire
protocol change deliberately NOT made today, because it would invalidate
Build 2's verified S2 client wiring on the eve of the re-arm for a limit
that touches no protected operation.

## What remains (named, not hidden)

1. OPS-223 + TTL watchdog broker routing when the mak02 tree next opens
   (bounded allocation above is the sanctioned interim).
2. The recorder VM's traffic is not broker-attributable from this host
   (off-VM by construction); it is known and purpose-bound, and it is the
   one exception to full attribution.
3. Broker endpoint-class weights (orderbook) as a follow-up revision.
4. Guard-cron hookup for `service_guard.py` in the Ops health checks set
   (parent action; unit + guard are in place).
