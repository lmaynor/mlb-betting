# OPS-27 — Polymarket US venue extension: build report

Built Nov 30, 2026 on the owner's direction ("Build all three,
execution wrapper too"). Project home: ~/workspace/polymarket-us/,
build root: ~/workspace/polymarket-us/venue/.

Polymarket US (polymarket.us, QCX LLC, CFTC-regulated) is a
SEPARATE venue from offshore Polymarket: different markets,
different slugs, different books. Nothing in this build treats the
two as interchangeable, and no price is ever copied across venues
(or across the two Polymarket venues) as if it were the same
market.

## What was built

### 1. Recorder — venue/recorder/ (LIVE, banking)

Keyless poller over the venue's public gateway
(https://gateway.polymarket.us), declared User-Agent
"Beezy Research (beezy.fyi; research@beezy.fyi)" on all raw HTTP.
Fleet-registered as `polymarket-us-recorder` (flock supervisor via
run_pmus_recorder.sh), hard stop 2026-12-16T08:00:00Z enforced in
the process and in the registry entry.

- Discovery pages the full sports catalog hourly (the gateway caps
  page size at 500; the catalog is 40-60k active sports markets,
  3,440 of them full-game markets in the four target leagues) and
  classifies locally (classify.py, pure and unit-tested).
- Tracked set: NBA/NFL/NHL/CBB full-game moneyline, spreads and
  totals, plus those leagues' futures. Tape:
  polymarket_us_books.jsonl (rows: t/ts/source="polymarket_us"/
  kind/slug/ev/league/market_type/smt/game_start/away/home, BBO
  price+shares+depth+last+OI, book rows carry the full ladder) and
  polymarket_us_market_meta.jsonl for the tracked set.
- Venue structure that shaped the design: every ladder strike is
  its own market (about 33 spread strikes and up to 189 total
  strikes for one NBA game; 754 markets on a single game event
  including props, which are out of scope). Ladder tracking is
  therefore windowed: strikes within +/-5 points of each ladder's
  median strike, BBO every 900s, promoted to 120s when a strike's
  last mid sat near 0.50 inside the tip window. Moneyline gets the
  full treatment: tier A (tip -4h to +12h, covering in-play) BBO
  and full book every 60s; tier B (tip +12h to +72h) BBO 600s.
  Futures BBO 900s. Poll errors above 2% of a cycle stretch all
  cadences (adaptive backoff to 4x).
- First-sighting stagger: a fresh discovery never dumps its whole
  tracked set into one poll burst; first polls spread across each
  market's cadence, and due work is ordered game BBO, game book,
  futures.
- Banking proof (the standard: a new banked row, not process
  existence): at Dec 1 ~03:06Z the tape held 1,000+ rows and was
  growing, BBO across moneyline/spreads/totals/futures plus
  moneyline book rows, zero poll errors, tracked set 4,099 markets.

### 2. Crosswalk — venue/crosswalk/ (BUILT, outputs written)

pmus_kalshi_crosswalk.json + COVERAGE.md. Matching is identity
only and conservative: league equal, both teams equal after an
explicit alias table applied to both venues, and the date equal on
three independent fields (Kalshi event ticker date, PMUS slug
date, ET date of PMUS gameStartTime). More than one candidate on
either side blocks the match and is listed as ambiguous; anything
unmatched is listed with its near misses (same league and date,
exactly one team shared). Prices are never read by the builder.

Coverage, ET dates Nov 30 + Dec 1, 2026:

| League | Kalshi events matched | PMUS events matched |
|---|---|---|
| NBA | 12 of 15 | 12 of 12 |
| NFL | 1 of 1 | 1 of 1 |
| NHL | 12 of 15 | 12 of 12 |
| CBB | 41 of 68 | 41 of 57 |

Zero ambiguous pairs; zero PMUS date-inconsistent events; only 3
Kalshi tickers in the full catalog were unparseable after handling
Kalshi's "at" sub_title variant. Caveats are written into
COVERAGE.md: the 6 unmatched Nov 30 NBA/NHL Kalshi events are a
build-timing artifact (PMUS delists settled markets; a pre-tip
snapshot from the same evening lists them, and Dec 1 NBA coverage
is 8 of 8); CBB is exact-code-only tonight because the venues use
systematically different school codes, so true CBB overlap is
higher than 41 of 68 and the near-miss list is the audit trail for
a future alias pass; PMUS's own data is inconsistent for the
Sharks/Devils (slug sj/nj, sides SJS/NJD) and the alias table
absorbs it. Each match records which PMUS market types exist for
the game (windowed ladder counts) and whether Kalshi lists spread
and total series events for it.

### 3. Execution wrapper — venue/order_path/ (BUILT DARK, LOCKED)

Mirrors the props taker desk's order-path shape (same pattern as
OPS-25/OPS-26), adapted to the official polymarket-us SDK (2.4.1).

- Triple lock, shipped locked: env PMUS_EXEC_LIVE=1 AND env
  KALSHI_PROD_QUOTES_ARMED=1 (the shared venue-arming key) AND
  LIVE.LOCK absent from the package dir. LIVE.LOCK is present.
  While locked, submit raises NotArmedError BEFORE the SDK client
  factory runs — proven by unit tests that count factory calls,
  including one against the shipped on-disk state, and by the CLI:
  `--mode live` in the shipped state prints REFUSED NOT_ARMED,
  exits 2, and writes nothing to the audit log (byte-identical
  before/after, asserted in test).
- Preview is mandatory: submit requires a preview receipt for the
  IDENTICAL order parameters no older than 120s, produced by the
  SDK's preview endpoint through this package. No receipt, stale
  receipt, or parameter mismatch refuses the submit before any
  client is constructed.
- KILL file in the package dir halts everything (checked at submit
  and reconcile).
- Caps refuse, never trim: $5 premium per market (premium =
  contracts x limit price), 3 entries per night, $15 total premium
  per night, -$10 night-loss halt. The night ledger is rebuilt
  from the append-only audit log (audit.jsonl: SUBMIT_ATTEMPT /
  SUBMIT_RESULT / REJECTED / RECONCILE rows), so caps survive
  restarts. Refusals carry named reasons.
- Reconciliation: pre-entry reconcile via the SDK's read endpoints
  (account, positions, open orders) refuses entry on ANY
  unexplained position or open order (the account must be flat and
  quiet); post-submit reconcile runs after every accepted submit.
- Dry mode is real: `--mode dry` validates and prints the exact
  SDK order parameters (WOULD_SUBMIT) using a recording client
  whose create method is a tripwire — dry mode can never submit.
- Keys: read only from the environment (POLYMARKET_KEY_ID /
  POLYMARKET_SECRET_KEY) at client-construction time, in exactly
  one function. Never read from files, never written anywhere.
  NO authenticated call was attempted tonight: no keys were
  provisioned to this build session. Acceptance evidence is the
  locked-state proofs above plus a dummy-key smoke
  (auth_smoke.py): the venue rejected the dummy key with
  AuthenticationError ("API key not found"), which proves the
  signing path and key plumbing end to end without touching the
  real account.
- Environment quirk carried over from pm.py: the stock no_proxy
  contains a bracketed [::1] entry that crashes httpx's URLPattern
  parser; every entry point sanitizes no_proxy in-process before
  constructing any client.

## Fee handling

The venue's real schedule (docs.polymarket.us/fees, read Nov 30):
taker fee = theta x contracts x p x (1 - p), theta = 0.0695 for
API traders (flat, no volume minimum). fees.py computes it in
Decimal from the string forms and rounds UP to the venue's
5-decimal money precision (ceil: the gate never under-charges a
fee). All gate math (caps, any future edge floor) uses this gross
fee.

The venue is currently running a promotion: API taker trades
receive a 70% taker rebate through December 31, 2026. That rebate
is POST-TRADE money returned later; it is recorded in fees.py as
a comment only and is NEVER netted into gate math, exactly as
directed. If the rebate is ever to count, it counts at settlement
accounting, not at decision time. (For scale: at p = 0.50 the
gross fee is about $1.74 per 100 contracts, a hair under Kalshi's
$1.75; the promo-window effective coefficient would be about
0.021, but the promo ends Dec 31, 2026 and gate math must survive
it.)

## Arming procedure (owner step — NOT taken)

Nothing below was done tonight. To arm this wrapper the owner
must, in order:

1. Fund the Polymarket US account in the app (it is unfunded) and
   complete the pending API key rotation (planned at home Dec 1);
   provision POLYMARKET_KEY_ID / POLYMARKET_SECRET_KEY in the run
   environment only.
2. Run `pmus_executor.py --reconcile-only` first and confirm the
   account reconciles flat and quiet.
3. Set PMUS_EXEC_LIVE=1 and KALSHI_PROD_QUOTES_ARMED=1 in the run
   environment.
4. Remove venue/order_path/LIVE.LOCK.
5. Submit only through pmus_executor.py --mode live, which
   enforces preview freshness, caps, KILL, and reconciliation on
   every entry.

Disarm at any time: recreate LIVE.LOCK or drop a KILL file in
venue/order_path/.

## Tests

67 passing, all offline, no keys, no authenticated calls:
- order_path: 53 (lock truth table incl. shipped-state proof and
  CLI refusal with byte-identical audit, caps refuse-not-trim,
  night halt, fee math incl. fee bound inside the limit band,
  order construction and price canonicalization, submit flow
  preview gating, dry-mode tripwire, reconcile halts).
- recorder classify: 7 (game/futures/other classification, totals
  teams from slug, strike parsing and signs, shared ladder event
  keys).
- crosswalk match: 7 (exact match, alias match, date disagreement,
  near-miss accounting, home/away flip flag, ambiguity blocking,
  unknown alias stays unmatched).

## Honest limits

- The account is UNFUNDED and the owner's key rotation is pending
  (Dec 1). No live submission is possible or was attempted; the
  wrapper's live path is proven only up to the venue's auth
  boundary (dummy-key rejection) and by unit tests against a fake
  client implementing the SDK's shapes.
- Catalog overlap is as measured above, tonight, for a two-day
  window, with the delisting and CBB-code caveats stated. The
  crosswalk is a snapshot builder, not a live service; rerun it
  pre-tip for a clean same-day read.
- The recorder's ladder window (+/-5 points around each ladder's
  median strike) is a v1 scope choice: far strikes are not banked.
  NFL totals include team-total markets (tsc-...-tt-...), banked
  as totals with their smt distinguishing them; the crosswalk
  matches on moneyline only.
- The recorder polls a public cache-fronted gateway at an
  aggregate rate shaped by the cadences above with adaptive
  backoff; if the venue tightens keyless limits, the backoff
  stretches cadences rather than erroring out, and the tape will
  show it in row density.
- PMUS BBO shares/depth fields are banked as reported by the
  venue; their semantics (displayed size vs true depth) are
  unproven, the same caution as BestBook size: do not gate depth
  on them until measured.
