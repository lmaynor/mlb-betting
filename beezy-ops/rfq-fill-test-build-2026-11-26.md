# MAK-02 step e: the $21 RFQ fill test is built, proven offline, and ships OFF

Luc directed this build Nov 26, 2026, 11:30 AM CT ("Build the $21 fill test"), with two rulings folded in the same morning: a hard blocker for live games (11:39 AM CT) and rollover of the same capital game to game (11:54 AM CT). The package is complete and verified. Nothing has quoted live; production enablement ships OFF and the enablement moment is Luc's final go on the checklist at the bottom.

## What was built (PR #389, branch feat/mak-02-rfq-fill-test, OPEN, unmerged)

- `mlb/execution/kalshi/client.py`: new `production-quotes` environment, full signed access, refused at construction unless `KALSHI_PROD_QUOTES_ARMED=1` is set. Additive; demo / public-data / production-readonly behavior unchanged.
- `mlb/execution/kalshi/rfq_client.py`: quoting verbs extracted verbatim into a shared mixin; new `RFQProdQuoteClient` on the armed production environment. The demo RFQ client is behavior-identical (its 126 tests pass unchanged).
- `mlb/execution/kalshi/rfq_fill_test.py`: the quoter. Pure 10-step evaluation in fixed order (denominator, admitted disposition, non-sports, taper known, stale-zero, size known, tapered Kelly ceiling, $5.00 per-quote cap, aggregate cap, tip-off gate), an exposure book (open quotes + filled-unsettled), a JSONL decision log banking every evaluation / quote / fill / settlement (local file and/or GCS chunks under a chosen prefix), and flag sources (GCS objects or local files; unreadable flags fail closed as stopped).
- Hard caps, enforced in code: per-quote collateral at most $5.00; aggregate committed at most min(live balance, $21.00). Balance is read at session start, after every fill, and after every settlement. The tapered Kelly ceiling (base 0.25x, Tier B sizing 0.75x) is computed with the repo's own `kelly_fraction`; dollar caps win when tighter, Kelly wins when tighter.
- Kill switch and enable flag: quoting requires BOTH the env var `KALSHI_RFQ_FILL_TEST_ENABLE=1` AND the GCS object `Kalshi/rfq_fill_test/ENABLE`; the object `Kalshi/rfq_fill_test/STOP` halts quoting immediately, and if STOP trips after a quote is accepted, the confirmation is deliberately withheld (the missed-confirmation cost is accepted rather than committing capital after a stop). Boot default is zero quote attempts.
- Rollover: a settlement sweep (live runner, every 60 s) reads Kalshi `/portfolio/settlements`; when a filled quote's market has settled, its collateral is released and the balance is re-read, so the same $21 works the next game's pregame window. Proven by a dedicated test: four $4.90 fills commit $19.60, a fifth fire is refused on the aggregate cap, one settlement releases it, the balance refreshes, and the fifth fire then quotes.
- `scripts/kalshi_rfq_fill_test.py`: `dry-run` (offline tape replay, no network orders possible) and `live` (checks every precondition first and exits 2 naming the missing one; never run in this task).

## ESPN tip-off gate and the live-game blocker

Source pinned by Luc: https://github.com/WalrusQuant/sports-leader-mcp (WalrusQuant/sports-leader-mcp). Its pattern is MCP-shaped, so the underlying ESPN calls were extracted, with no MCP runtime dependency: scoreboard `GET /apis/site/v2/sports/{sport}/{league}/scoreboard?dates=YYYYMMDD` (one date per request), game state from `status.type.state` ("pre" / "in" / "post"), start from `event.date`, teams from `competitions[0].competitors`.

`mlb/execution/kalshi/espn_tipoff.py` polls ET today + tomorrow per league every 60 s into a cached snapshot (the quote path never fetches). Games are indexed by the repo's `game_key` convention, including the UTC-date variant for late games and the WAS/WSH alias. The gate fails closed: snapshot older than 180 s, or any leg's game unresolvable, blocks the quote.

- HARD BLOCKER (Luc, Nov 26, 11:39 AM CT): any leg whose game is IN PLAY blocks the whole combo under its own reason, `BLOCKED_LIVE_GAME`, checked before the unknown-game scan so the class stays countable. Pregame probabilities cannot price live games; this is structural, not a taper input. Final games block under `GATE_STARTED`.
- The 10-minute pre-start buffer is a chosen parameter (`tipoff_buffer_sec = 600`): a game starting within 10 minutes also blocks (`GATE_INSIDE_BUFFER`).
- Host caveat, verified Nov 26: `site.api.espn.com` is Akamai-blocked from this VM's egress IP; `site.web.api.espn.com` serves identical payloads. The live runner takes `--espn-base-url` so placement decides the host (checklist step 5).

## Dry-run proof (segment 2 of today's tape, from the 14:50:52Z run header)

Replayed 11,585 records (644 chunks, 8:50 AM to ~11:41 AM CT) against the day's ESPN slate, worst-case exposure model (every quote commits its collateral for the rest of the replay; balance fixed at $21):

- 1,174 admitted fires (Tier A + Tier B). The quoter would have quoted 16 of them within the caps: 8 Tier A, 8 Tier B, collateral $0.14 to $2.88 each, $20.16 committed of the $21 cap. First quote 8:59:59 AM CT, last 10:36:31 AM CT.
- The cap was effectively exhausted at 10:32:11 AM CT (first aggregate-cap refusal, $19.64 committed at that point). The binding constraint all morning was the tapered Kelly ceiling at a $21 balance (608 admitted fires refused on `KELLY_CEILING`), not the $5 per-quote cap (never the binding reason in this window).
- 544 admitted fires could not be sized from tape fields alone (`SIZE_UNKNOWN`): the tape does not always carry both contracts and target cost. This is a replay limitation, not a live-path one; live, the pricer computes collateral directly.
- Zero-quote proofs, all exactly 0 quoted: preview records, over-cap (4+ unpriced legs), stale-zero, non-denominator, tip-off-gated.
- Tip-off gate in the replay: 50 admitted fires were gate-blocked, all `GATE_UNKNOWN_GAME` — fires touching games outside the NFL-only replay snapshot (other sports' legs). Fail-closed working as designed; the live poller covers nfl, nba, nhl by default.
- Live-game blocker count for this window: 0 admitted fires had a leg in play, which is correct — the first kickoff (CHI @ DET, 12:00 PM CT) is after the replay window ends. The blocker's firing is proven by unit tests instead (in-play state yields `BLOCKED_LIVE_GAME` at the gate and at the quoter, with zero quote attempts). Replay derives in-play state as start time to start + 4 h (a named assumption, generous for an NFL game); the live path uses ESPN's own state field, not this window.

## Tests (all run by Iggy in the pinned CI venv, ~/workspace/mod04d-fix/ci-venv)

- New fill-test suite: 14 tests covering the per-quote cap boundary, aggregate cap including a mid-session balance drop, admission exclusions, the taper ceiling, the tip-off gate (started, inside buffer, unknown, stale), the live-game blocker at gate and quoter level, the kill switch, enablement-off boot (zero quote attempts), the production arm gates, ESPN parsing and poller fallback, the decision log, classification parity with the recorder's own tape builder, runner dry-run and live refusal, and settlement rollover.
- Targeted suites (fill test + exec core + exec pipeline + client + ingest filter + RFQ): 285 passed, 0 failed.
- Full repo suite on the final tree: 5,468 passed, 2 skipped, 0 failed (411 s; baseline 5,454 plus the 14 new fill-test tests).

## THE ENABLEMENT CHECKLIST (Luc's final go executes exactly this)

1. Merge PR #389 to main (the live path runs from main, not a branch checkout).
2. Placement: run the quoter on a host that holds the production keys. Do NOT widen the recorder VM's service account; the recorder stays read-only. Fetch the two production secrets (`kalshi-prod-api-key-id`, `kalshi-prod-private-key`) from GCP Secret Manager at enablement time and verify the key ID is exactly 36 characters before use (the Nov 25 one-byte corruption lesson). The runner takes them as env `KALSHI_PROD_KEY_ID` and `KALSHI_PROD_PRIVATE_KEY_PATH` (a PEM file path).
3. Set env on the host: `KALSHI_PROD_QUOTES_ARMED=1`, `KALSHI_RFQ_FILL_TEST_ENABLE=1`, `KALSHI_RFQ_LIVE=1`.
4. Create the enable flag object `Kalshi/rfq_fill_test/ENABLE` in bucket `concrete-crow-445205-m4-mlb-data` (empty object). Confirm no `Kalshi/rfq_fill_test/STOP` object exists.
5. ESPN host: if the quoter runs from this VM's egress, pass `--espn-base-url https://site.web.api.espn.com` (site.api is Akamai-blocked here). After start, confirm the decision log's evaluations are not failing on `GATE_SNAPSHOT_STALE`; a stale snapshot means the poller cannot reach ESPN from that host and nothing will quote (fail-closed by design).
6. Start, from the repo root in the pinned venv:
   `python scripts/kalshi_rfq_fill_test.py live --db data/kalshi_rfq/fill_test_ledger.sqlite --decision-log data/kalshi_rfq/fill_test_decisions.jsonl --decision-log-prefix Kalshi/rfq_fill_test/decisions`
   The command refuses with exit 2, naming the missing precondition, unless every step above holds.
7. Verify posture from the decision log: `SESSION_START` shows enabled true, stopped false, balance at about $21; the first evaluations appear as RFQs arrive.
8. STOP, any of: create the `Kalshi/rfq_fill_test/STOP` object (immediate; confirmations are withheld from that moment), delete the `ENABLE` object, or SIGTERM/SIGINT the process (shutdown cancels open quotes).

Caps reminder at enablement: $5.00 per quote, $21.00 total committed or the live balance if lower, tapered Kelly ceiling on top, live games hard-blocked, 10-minute pre-start buffer, fail-closed on any unknown game state.

## Open items for a Neon consult (not guessed)

1. `taper_weight` missing on a fire currently fails closed (`TAPER_UNKNOWN`). The ratified spec does not resolve a missing taper; conservative default chosen, worth a ruling before any scale-up.
2. Settlement `won` grading for two-sided quotes (held side "both") is logged as unknown by the sweep; the tape's offline settlement join grades them regardless. Whether the live ledger needs the executed side recorded separately is a design question for the grading lane.
3. Whether the fill test should also run during the 72 h tape read (Nov 27 to 30) or stay a Thanksgiving-only test is Luc's call, not a design fork.
