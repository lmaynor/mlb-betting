# S2 balance-lane defect fixes — Dec 29, 2026 (OPS-226)

**Outcome in plain words:** the three defects the balance-reconciliation lane
found this afternoon are fixed, tested, and proven against the live venue
read-only. The fixes are committed on a side branch, deliberately NOT on the
live branch and NOT deployed to the runner, because landing them in the live
worktree would let the repaired recovery reconcile the outstanding
send_uncertain row and clear the sends latch before Luc's shard transfer
lands. Activation is one step, recorded below and on the OPS-226 registry
row. The latch is exactly as found: `sends_paused=send_uncertain` set, the
row still `send_uncertain`, zero absent-proof rounds recorded, and the
runner down on the D4 build at its own pre-arm recovery gate (13 intent
quotes + 1 send_uncertain, $136.52 unresolved exposure), untouched by this
lane.

Code: commit `387280a` on branch `beezy-ops/ops-226-balance-fixes` (parent
42fe125, the D4 timestamp-integrity build). Files: `s2_engine.py`,
`s2_config.py`, new `tests/test_s2_balance_fixes.py`. No frozen file edited
(journal.py, engine.py, kalshi_transport.py, s1_*.py, mlb/** untouched);
the OPS-223 frozen manifest verifies (`manifest.verify()` True and
tests/test_manifest.py green).

## Defect 1 — definitive venue rejections classified as ambiguous sends

**Classification rule as built** (helper `_final_venue_rejection` in
s2_engine.py): a send exception is a FINAL rejection iff it is a
`KalshiAPIError` with `400 <= status < 500` AND its body parses as a JSON
object containing an `"error"` key. On a final rejection the engine:
journals the quote `unsent` with note `venue_rejected_final:{status}:{body}`
(truncated to 400 chars), emits journal event `s2_send_rejected_final` with
the FULL venue body verbatim plus the extracted `venue_error_code`, releases
the ledger reservation, returns the decision as abstain with the new reason
**`S2_SEND_REJECTED_FINAL`**, and does NOT set `sends_paused`. Everything
else keeps the old behavior exactly: timeouts, connection failures,
unparseable success responses, 5xx, and 4xx with a non-JSON body (e.g. a
CDN HTML block page, which never proves the venue refused the quote) stay
`send_uncertain` and latch. A structured 429 classifies final under this
rule: the venue rejects before processing, and the transport still records
`last_429`, so the runner-level 429 hard stop is unaffected (judgment call,
stated in the code comment).

## Defect 2 — the latch recovery path could never succeed

**Root cause:** `S2Engine._venue_quote_lookup` scans
`GET /communications/quotes?status=...` with no ownership filter. Kalshi
rejects every unfiltered call with HTTP 403
`Either_creator_user_id_or_rfq_creator_user_id_must_be_filled.` (reproduced
live with the runner's own identity for all four statuses), so every lookup
returned "query failed", the two-round absent-proof never accrued, and the
latch could never self-clear. Same defect class as the OPS-225
kill-recovery defect.

**The working form, proven against the live venue read-only before the fix
was written:** the Kalshi Get Quotes docs require an ownership filter;
`user_filter=self` selects the authenticated user's own quotes and needs no
ID value. (The deprecated ID params are named `quote_creator_user_id` /
`rfq_creator_user_id`; plain `creator_user_id` is silently ignored by the
venue, which is why passing IDs around never helped.) Raw-client proof:
all six statuses (open, accepted, confirmed, executed, cancelled, expired)
return HTTP 200 with `user_filter=self`, and the RFQ-scoped form for the
outstanding RFQ returns 200 with zero rows.

**Fix as built:** `S2TransportGuard.get_quotes` now resolves a
request-capable client (the wrapped transport's `request`, else its
`.client.request`, mirroring `get_quote`'s fallback chain) and pages
`GET /communications/quotes` with `{status, user_filter: "self",
limit: 500}`, following cursors to exhaustion (cap 20 pages; a scan that
cannot complete raises, so `_venue_quote_lookup` keeps its contract that
`(True, None)` means a COMPLETE scan found nothing — fail-closed). Clients
without a request surface (unit-test fakes) keep the legacy
`get_quotes(status)` behavior unchanged. `_venue_quote_lookup` and all its
callers are untouched. Post-build proof through the production code itself
(real transport + guard, in-memory journal, GETs only):
`guard.get_quotes` returns real lists for open/executed/cancelled/expired,
and `_venue_quote_lookup` for the outstanding row's shape (rfq
24187c3c-0f51-4419-9c98-95aa52da0ae4, no venue id) returns **(True, None)**:
the venue's own answer is that no quote exists — the Dec 29 send was
rejected-not-placed. Nothing was reconciled or cleared.

## Defect 3 — no shard visibility, no pre-send shard check

**As built:**
- `S2TransportGuard.get_portfolio_balance()`: GET `/portfolio/balance`
  through the same request-surface chain; returns the parsed dict or None.
- Config (s2_config.py, existing style incl. validation and both key
  lists): `quoting_exchange_index: int = 1` (KXMVECROSSCATEGORY's shard,
  verified Dec 29) and `shard_balance_refresh_s: float = 300.0`.
- `S2Engine.refresh_shard_balance()`: fail-soft (never raises); refreshes
  at engine startup, on `tick()`, and at send time, throttled to the
  configured interval; parses `balance_breakdown` for the quoting index
  and journals event `s2_shard_balance` (exchange_index, shard_cash,
  balance_dollars, portfolio_value_dollars, raw breakdown). Live read at
  proof time: shard 0 $405.4699, **quoting shard 1 $0.0000**, shards 2/3
  $0.0000, portfolio value $94.7583.
- Pre-send check in `process_rfq`, after the freshness guard passes and
  before the transport call: if the cached quoting-shard cash is known and
  `cash + 1e-9 < reserve` (the check_and_reserve worst case; the Dec 29
  venue reserve was $9.9938, matching the journal's reserved_exposure), the
  quote is journaled `unsent` with note
  `shard_balance_insufficient:shard_cash=...:reserve=...:exchange_index=1`,
  the reservation is released, event `s2_shard_balance_abstain` is
  journaled, and the decision returns abstain with the new reason
  **`S2_ABSTAIN_SHARD_BALANCE`** — nothing is transmitted. An unknown
  balance (surface never read successfully) never abstains: unknown is not
  a known shortfall, and after Defect 1 a surprise venue rejection is
  final-classified and cannot wedge the arm. The cached shard cash also
  rides on the `s2_send_freshness_ok` event payload
  (`quoting_shard_cash`). Scope note: the check compares the single quote's
  reserve, per the fix brief's minimal scope; cumulative resting exposure
  stays bounded by the ledger's $200 concurrent cap.

## Traced cases (all proven)

- (a) Simulated structured 400 (`insufficient_balance` body): decision
  `S2_SEND_REJECTED_FINAL`, quote `unsent` with the venue error in the
  note, `sends_paused` unset, reservation released, and a second RFQ sends
  successfully afterward (quoting continues). ✓ test
- (b) Simulated transport timeout: `send_uncertain` + latch set. Also
  covered: 503 and non-JSON 403 stay uncertain. ✓ tests
- (c) Recovery lookup against the live venue read-only: creator-scoped
  form proven (above), both raw and through the built guard/engine code;
  the outstanding row returns a real venue answer (absent). ✓ live proof
- (d) Pre-send check with quoting-shard cash below the reserve: abstains
  `S2_ABSTAIN_SHARD_BALANCE`, transmits nothing, quote unsent, reservation
  released, `s2_shard_balance` journaled. Funded-shard and
  unknown-balance variants send normally. ✓ tests
- (e) Full suite: **523 passed** (510 post-D4 + 12 new in
  tests/test_s2_balance_fixes.py + 1 config), run by the lane lead after
  agy. ✓
- (f) OPS-223 frozen manifest verifies. ✓

## Coordination with the D4 lane

This lane sequenced after the D4 timestamp-integrity deploy (commit
42fe125, runner restarted 20:04:22Z) exactly as instructed: the D4 changes
were read first, nothing of theirs was reverted or overwritten (the diff is
purely additive: +210 lines across s2_engine.py and s2_config.py, plus the
new test file), and the send-classification edit sits in the post-D4 send
path, downstream of D4's freshness fields.

## Activation (the later step, after Luc's shard transfer lands)

1. Merge or switch `beezy-ops/ops-226-balance-fixes` into the live
   worktree (it is a clean fast-forward on top of 42fe125).
2. Restart ops-226-runner. Startup recovery now runs the repaired lookup:
   the outstanding row accrues its two absent rounds over >= 120 s across
   the pre-arm and periodic sweeps, resolves to `unsent`
   (rejected-not-placed, as proven above), and `_maybe_resume_sends`
   clears the pause.
3. Until shard 1 is funded, every quote decision abstains
   `S2_ABSTAIN_SHARD_BALANCE`; once funded, quoting resumes inside the
   unchanged caps.

## Contradictions and notes

- The runner executes this worktree's code on every start and its service
  guard starts it autonomously; that is why the fix could not be left on
  the live branch without effectively performing the release in this lane.
  The branch split is the mechanism that keeps the parent's "latch exactly
  as it is" constraint true.
- The TTL watchdog (ttl_watchdog.py) has its own unfiltered `get_quotes`
  fallback (line ~444), but it prefers per-owned-quote polling, which
  works; it was out of this lane's scope and is untouched.
- Statuses scanned by the recovery sweep remain (open, executed,
  cancelled, expired); the venue spec also lists accepted/confirmed. Not
  widened in this fix, per minimal scope.
