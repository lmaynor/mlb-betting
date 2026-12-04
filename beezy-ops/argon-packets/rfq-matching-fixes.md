## Gemini prompt (copy-ready)

You are Gemini Argon, the final technical decider for the beezy.fyi stack. You have no GitHub access; everything you need is in this packet: a factual header, the complete PR body, the complete diff, and the operating facts. Judge from this record alone.

Context you are charged with knowing: the Kalshi RFQ system is a complete pricing and recording engine that has never quoted on any exchange (production quoting is refused in code; the production recorder was never provisioned). The Nov 3, 2026 leg-coverage study replayed 169,186 real settled combos (1,248,194 legs) and classified why 85.3% of legs had no fair value. The Nov 10, 2026 RFQ audit confirmed the follow-up trade matcher keys on the wrong ticker for combos, so combo markout has never been measurable. Luc's gate for any RFQ production setup is demonstrated profitability confidence; this PR is measurement plumbing toward that evidence, not a quoting change.

Review the PR: fix(rfq): combo follow-up trade matching, prop-index miss label, known-unpriced soccer series. PR number is pending (branch pushed; PR creation is awaiting a connector approval card as of packet preparation). Branch fix/rfq-matching-fixes, remote head 84fc74ea1f68b3d8583410c62b729a7f3d5e3ef1 (connector-created commit; content verified identical to the local commit 3f018e0585d4db2d218bf96cafb3112d4e046350), base main 3429be50875dfaf12a0d4128647bba802196b7ff.

Audit, at minimum:
1. Follow-up matching: the fix resolves a combo's traded ticker from the exchange (paging the RFQ's mve_collection_ticker series, exact leg-set match) instead of transforming the RFQ ticker string. Judge whether exact leg-set matching (market tickers as a set, event tickers where both sides carry them) is the right identity test, whether the bounded paging (10 x 200) and fail-open-to-old-behaviour degradation are acceptable for an evidence-only recorder path, and whether de-duplication by trade id is sound.
2. Scope discipline: the task forbade pricer parameter changes, risk-cap changes, and coverage expansion. Judge whether anything in this diff changes which legs price, what price is quoted, or any gate. In particular, item 2 changes InMemoryFairBook._resolve_prop_why to parse tickers unconditionally; judge whether that can change any pricing outcome (the claim is diagnostics only: the resolved leg is None in exactly the cases whose label changed).
3. Item 3 judgment call: the soccer KXUCL1H / KXUCLBTTS shapes were NOT priced. The evidence in this packet is that the series exist (Kalshi /series listing, probe 2026-11-10) but no open-market ticker sample exists for them and no first-half consensus source exists. Judge whether classifying them known_series_unpriced (explicit table, still unpriced) is the correct fail-closed treatment, or whether the evidence supports parsing and pricing some subset (for example full-game BTTS) now.
4. Tests: 5 new tests in tests/test_kalshi_rfq.py (118 passed in that suite; 289 passed across the RFQ, replay, banked, soccer, and adjacent suites; 118 more in kalshi-adjacent suites). Judge whether the demo-tape reproduction test (trades exist only under the traded ticker; a different-legs decoy market is present in the series) actually proves the fix, and whether the classification tests pin the intended labels without overfitting.

Return exactly this format:

fix(rfq): combo follow-up trade matching, prop-index miss label, known-unpriced soccer series
VERDICT: APPROVE / FIX FIRST / REJECT
MERGE PRECONDITIONS:
REQUIRED FIXES:
OPTIONAL NOTES:
EVIDENCE BASIS: (cite the diff lines, PR body sections, and operating facts you relied on)

You are the decider, not a summarizer. If the evidence supports a different treatment than the PR takes, say so and specify it.

# Argon Review Packet: RFQ matching fixes (complete record)

Prepared Nov 10, 2026. This packet is self-contained: prompt first, then the factual header, the PR body verbatim, the full diff, and the operating facts. Nothing is summarized on Argon's behalf.

## Factual header

- Repo: lmaynor/mlb-betting (public). PR title: "fix(rfq): combo follow-up trade matching, prop-index miss label, known-unpriced soccer series". Branch fix/rfq-matching-fixes, base main 3429be50875dfaf12a0d4128647bba802196b7ff. Files changed: ev/kalshi_rfq_pricer.py, mlb/execution/kalshi/rfq_maker.py, tests/test_kalshi_rfq.py (+199 / -13).
- Push state: the branch IS on GitHub. The connector's first push-files attempt failed with a GitHub 500 on branch-ref creation; the retry succeeded and created remote commit 84fc74ea1f68b3d8583410c62b729a7f3d5e3ef1. The remote tree was verified file by file against the local worktree at local commit 3f018e0585d4db2d218bf96cafb3112d4e046350: all three changed files byte-identical, no other files differ from base. (push-files rebuilds each pushed file's full content; it does not transmit files outside the three named paths.)
- PR creation state: NOT yet created. The first create_pull_request call was interrupted by a service restart (verified via list_pull_requests: no PR for this branch existed afterward); the second attempt's approval card timed out (approval_expired, action not performed). The PR body below is final and ready to submit unchanged once Luc approves the card. Luc merges PRs himself; nothing in this packet authorizes a merge.
- Nothing in this PR has run against any exchange. All tests are offline (injected clients/clocks), the same as the existing RFQ suites.
- The soccer-dc branch (fix/soccer-kill-standalone-dc-edges, local commit 64f6535, unmerged, not pushed as of Nov 10, 2026) touches soccer/game/run_daily.py, ev/kalshi_game_legs.py, soccer/data/reep_register.py, and tests/test_soccer_vertical.py. This PR touches none of those files. The placeholder soccer BTTS ticker ({prefix}BTTS-) is unchanged on both branches.
- Design constraint honored throughout: the traded combo ticker is NEVER derived from the RFQ ticker by string transformation. The only ticker-shape evidence in the repo is the demo tape pair (KXMVECROSSCATEGORY0-... on RFQs vs KXMVECROSSCATEGORY-... on trades); the Oct 25 design doc records the two shapes as "different" with no mapping rule, and Kalshi series namespaces are assigned, not computed.

## PR body (verbatim)

## Why

Three findings from the Nov 3 leg-coverage study (docs/analysis/kalshi_rfq_leg_coverage_2026-11-03.md) and the Nov 10 RFQ audit, all in the matching/diagnostics layer. No pricer parameter, risk cap, or coverage behaviour changes: legs that were unpriced stay unpriced.

## 1. Combo follow-up trades never matched (markout was unmeasurable)

`RFQRecorder._followup` / `fetch_trades_after` pulled the public trade tape keyed on the RFQ's `market_ticker`. On the demo tape (2026-10-26) RFQs carried `KXMVECROSSCATEGORY0-...` while the trades printed under `KXMVECROSSCATEGORY-...`, so the follow-up attached zero trades to every combo.

The traded ticker is not derivable from the RFQ ticker by string surgery (Kalshi assigns series namespaces; the design doc called the shapes "different" without a mapping rule), so the fix resolves it from the exchange instead of guessing:

- `RFQRecorder._combo_trade_tickers` pages the RFQ's collection series (`mve_collection_ticker`, unsigned GET /markets, bounded at 10 pages x 200) and keeps markets whose `mve_selected_legs` match the RFQ's legs exactly (leg market tickers as a set; event tickers must also match wherever both sides carry them).
- `fetch_trades_after` now accepts `extra_tickers`, queries the RFQ ticker plus the resolved traded tickers, and de-duplicates by trade id. The tape record still keys on the RFQ's own ticker.
- Resolution failure (or a non-combo RFQ) degrades to the previous own-ticker-only behaviour, never to silence.

## 2. Prop-index mislabel (coverage study caveat a)

~7.5k `KXNFLRECYDS` / `KXNFLREC` legs were booked `MISS_unknown_series` when the real cause was the sport's prop index being absent at lookup time: `InMemoryFairBook._resolve_prop_why` only consulted the parser when some index was attached, and `why_unmapped` swallowed the `no_sport_index` case, so the miss fell through to the game-series check.

- `_resolve_prop_why` now parses unconditionally; a registered prop series whose sport has no attached index classifies as `no_sport_index`.
- `why_unmapped` returns it instead of swallowing it. The replay's `audit_legs` already special-cases this exact situation as NO_SNAPSHOT, so the labels now agree.
- Diagnostic only: the leg is unmapped either way; pricing behaviour is unchanged.

## 3. Soccer first-half / BTTS shapes: known, still unpriced

`KXUCL1H` (~13k legs) and `KXUCLBTTS` (~7k) returned `unknown_series` because only game-winner shapes are parsed. Investigation result: the series exist on Kalshi (verified in the /series listing by scripts/probe_soccer_odds.py, probe of 2026-11-10: KXEPL1H, KXEPL1HBTTS, KXEPLBTTS, KXUCL1H, KXUCL1HBTTS, KXUCLBTTS all present), but no open-market ticker sample was captured for them, so the market-ticker tail grammar is unverified, and the feeds carry no first-half consensus at all (boards are full-game h2h / totals / btts only). Full-game BTTS consensus rows exist but under a placeholder `{prefix}BTTS-` ticker no real leg can match. Pricing these would require guessing a mapping, so per the fail-closed rule they stay unpriced and are now classified `known_series_unpriced` via an explicit series table in `ev/kalshi_rfq_pricer.py`.

Conflict check vs the unmerged soccer-dc branch (fix/soccer-kill-standalone-dc-edges): no file overlap (that branch touches soccer/game/run_daily.py, ev/kalshi_game_legs.py, soccer/data/reep_register.py; this PR touches ev/kalshi_rfq_pricer.py, mlb/execution/kalshi/rfq_maker.py, tests/test_kalshi_rfq.py), and the placeholder BTTS ticker is unchanged on both branches.

## Tests

- tests/test_kalshi_rfq.py: 118 passed (5 new: combo follow-up resolution reproducing the demo-tape ticker mismatch, degradation on resolution failure, trade de-duplication, no_sport_index classification incl. PROT twins, known_series_unpriced classification). The pre-existing recorder test is unchanged and still passes.
- tests/test_kalshi_rfq_replay.py + tests/test_kalshi_game_banked.py + tests/test_soccer_vertical.py: 127 passed.
- Adjacent: tests/test_novig_exec_gate.py + tests/test_offseason.py: 44 passed; tests/test_kalshi_client.py + test_kalshi_exec_core.py + test_kalshi_sgp_rho.py + test_ev_kalshi_map.py + test_prop_ladder.py: 118 passed.

## Full diff

```diff
diff --git a/ev/kalshi_rfq_pricer.py b/ev/kalshi_rfq_pricer.py
index 0d54d67..35ba785 100644
--- a/ev/kalshi_rfq_pricer.py
+++ b/ev/kalshi_rfq_pricer.py
@@ -41,6 +41,17 @@ from mlb_core.risk.calibration import market_blend_prob
 _GAME_SERIES = re.compile(r"^KX([A-Z0-9]+?)(?:GAME|SPREAD|TOTAL)-")
 _COVERED_LEAGUES = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl"}
 
+# Soccer series that EXIST on Kalshi but are deliberately unpriced (why_unmapped -> 'known_series_unpriced', never
+# 'unknown_series'). The series tickers were verified in Kalshi's own /series listing (scripts/probe_soccer_odds.py,
+# probe of 2026-11-10: KXEPL1H, KXEPL1HBTTS, KXEPLBTTS, KXUCL1H, KXUCL1HBTTS, KXUCLBTTS all present), but no open-market
+# ticker sample was captured for them, so the market-ticker tail grammar (outcome suffixes) is UNVERIFIED -- and for
+# first-half shapes the feeds carry no first-half consensus at all (boards are full-game h2h / totals / btts only).
+# Guessing a mapping here would price legs off the wrong contract, so these stay unpriced until a live probe verifies
+# the grammar; full-game BTTS rows exist in the fair book but under a placeholder {prefix}BTTS- ticker that no real
+# Kalshi leg can match (ev/kalshi_game_legs.soccer_slate_rows).
+_KNOWN_UNPRICED_SERIES = frozenset(
+    f"{prefix}{suffix}" for prefix in ("KXEPL", "KXUCL") for suffix in ("1H", "1HBTTS", "BTTS"))
+
 # ---- reject codes -------------------------------------------------------------------------------------
 REJ_UNMAPPED_TICKER = "REJ_UNMAPPED_TICKER"
 REJ_LOW_BOOKS = "REJ_LOW_BOOKS"
@@ -248,12 +259,15 @@ class InMemoryFairBook:
         if ticker in self._dyn:
             return self._dyn[ticker]
         out: tuple = (None, "not_a_prop_ticker")
-        if self._prop_indices:
-            from ev.kalshi_props import ParsedPropTicker, parse_prop_ticker
-            parsed = parse_prop_ticker(ticker)
-            if not isinstance(parsed, ParsedPropTicker):
-                out = (None, "not_a_prop_ticker")
-            elif parsed.sport not in self._prop_indices:
+        from ev.kalshi_props import ParsedPropTicker, parse_prop_ticker
+        parsed = parse_prop_ticker(ticker)
+        if isinstance(parsed, ParsedPropTicker):
+            if parsed.sport not in self._prop_indices:
+                # A registered prop series whose sport index is not attached RIGHT NOW (the feed was stale or missing
+                # when indices were loaded). The Nov 3 coverage replay booked ~7.5k of these (KXNFLRECYDS / KXNFLREC)
+                # as unknown_series because the miss fell through to the game-series check; the truth is that the
+                # lookup had no index to resolve against, which is a snapshot gap, not an unknown series. Diagnostic
+                # only: pricing is unchanged (the leg is unmapped either way).
                 out = (None, "no_sport_index")
             else:
                 out = self._prop_indices[parsed.sport].resolve_why(parsed)
@@ -262,13 +276,17 @@ class InMemoryFairBook:
 
     def why_unmapped(self, ticker: str) -> str | None:
         """Why a ticker has no fair value, for the tape: player props -> no_game / no_player / ambiguous_player / team_mismatch /
-        no_stat / no_rung; game markets -> no_rung (we price that game, not that rung) / no_game_line (a covered league, but no
-        line for that game: not on the slate yet, started, or a team we cannot map) / sport_not_covered; else unknown_series."""
+        no_stat / no_rung, or no_sport_index (a registered prop series whose sport index is not attached, i.e. a snapshot gap);
+        game markets -> no_rung (we price that game, not that rung) / no_game_line (a covered league, but no line for that game:
+        not on the slate yet, started, or a team we cannot map) / sport_not_covered; known-but-deliberately-unpriced series
+        (soccer first-half / BTTS shapes) -> known_series_unpriced; else unknown_series."""
         if ticker in self._legs:
             return None
         why = self._resolve_prop_why(ticker)[1]
-        if why not in ("not_a_prop_ticker", "no_sport_index"):
+        if why != "not_a_prop_ticker":
             return why
+        if (ticker or "").split("-", 1)[0] in _KNOWN_UNPRICED_SERIES:
+            return "known_series_unpriced"
         m = _GAME_SERIES.match(ticker or "")
         if not m:
             return "unknown_series"
diff --git a/mlb/execution/kalshi/rfq_maker.py b/mlb/execution/kalshi/rfq_maker.py
index 99c2957..2fd4d40 100644
--- a/mlb/execution/kalshi/rfq_maker.py
+++ b/mlb/execution/kalshi/rfq_maker.py
@@ -539,13 +539,36 @@ class RFQTape:
                      "since_ts": since_ts, "trades": trades})
 
 
-def fetch_trades_after(client, market_ticker: str, since_ts: float) -> list[dict]:
-    """Public trade tape for one market since `since_ts` (unsigned GET). Used 15 s after an RFQ is seen."""
+def _trades_for(client, market_ticker: str, since_ts: float) -> list[dict]:
     data = client.request("GET", "/markets/trades", params={"ticker": market_ticker, "min_ts": int(since_ts),
                                                             "limit": 100}, auth=False)
     return data.get("trades", []) or []
 
 
+def fetch_trades_after(client, market_ticker: str, since_ts: float, extra_tickers=()) -> list[dict]:
+    """Public trade tape since `since_ts` (unsigned GET) for `market_ticker` plus any `extra_tickers`, de-duplicated
+    by trade id. Used 15 s after an RFQ is seen.
+
+    Why more than one ticker: the RFQ's `market_ticker` is NOT the ticker combo trades print under. On the demo
+    tape (2026-10-26) RFQs carried `KXMVECROSSCATEGORY0-...` while the trades printed under
+    `KXMVECROSSCATEGORY-...`, so a follow-up keyed on the RFQ ticker alone attached zero trades to every combo and
+    markout was unmeasurable. The traded ticker is not derivable from the RFQ ticker by string surgery (Kalshi
+    assigns series namespaces; the two shapes share no computable mapping), so combo callers resolve the traded
+    ticker(s) from the exchange (RFQRecorder._combo_trade_tickers) and pass them here. Single-market RFQs print
+    under their own ticker and need no extras."""
+    out: list[dict] = []
+    seen: set = set()
+    for tk in dict.fromkeys(t for t in (market_ticker, *extra_tickers) if t):
+        for tr in _trades_for(client, tk, since_ts):
+            tid = tr.get("trade_id") or tr.get("id")
+            if tid is not None:
+                if tid in seen:
+                    continue
+                seen.add(tid)
+            out.append(tr)
+    return out
+
+
 class RFQRecorder:
     """--mode record: price every RFQ against the fair book, write it to the tape, and 15 s later pull the public
     trade tape for that market. Never quotes, never touches the ledger, never needs a risk gate."""
@@ -571,9 +594,45 @@ class RFQRecorder:
             self._schedule(self.FOLLOWUP_SEC, lambda: self._followup(rfq, now))
         return d
 
+    def _combo_trade_tickers(self, rfq) -> list[str]:
+        """The traded market ticker(s) of a combo RFQ's MVE market, resolved from the exchange: page the RFQ's
+        collection series (`mve_collection_ticker`) and keep the markets whose selected legs are exactly this RFQ's
+        legs (market tickers must match as a set; event tickers must also match wherever both sides carry them).
+        [] for single-market RFQs, when the RFQ names no collection, and on any lookup failure -- the caller still
+        queries the RFQ's own ticker, so a failed resolution degrades to the old behaviour, never to silence."""
+        if not rfq.is_combo or not rfq.collection:
+            return []
+        want = {l.ticker for l in rfq.legs}
+        want_ev = {(l.event_ticker, l.ticker) for l in rfq.legs if l.event_ticker}
+        out: list[str] = []
+        cursor = None
+        try:
+            for _ in range(10):                                        # bounded: 10 pages x 200 markets
+                params = {"series_ticker": rfq.collection, "limit": 200}
+                if cursor:
+                    params["cursor"] = cursor
+                data = self.client.request("GET", "/markets", params=params, auth=False)
+                for mk in data.get("markets", []) or []:
+                    legs = mk.get("mve_selected_legs") or []
+                    if not legs or {str(l.get("market_ticker") or "") for l in legs} != want:
+                        continue
+                    ev = {(l.get("event_ticker"), str(l.get("market_ticker") or "")) for l in legs if l.get("event_ticker")}
+                    if want_ev and ev and ev != want_ev:
+                        continue
+                    tk = str(mk.get("ticker") or "")
+                    if tk and tk != rfq.market_ticker:
+                        out.append(tk)
+                cursor = data.get("cursor")
+                if not cursor:
+                    break
+        except Exception:                                              # noqa: BLE001 -- evidence only, never fatal
+            return []
+        return out
+
     def _followup(self, rfq, since_ts: float) -> None:
         try:
-            trades = fetch_trades_after(self.client, rfq.market_ticker, since_ts)
+            trades = fetch_trades_after(self.client, rfq.market_ticker, since_ts,
+                                        extra_tickers=self._combo_trade_tickers(rfq))
         except Exception as e:                                          # noqa: BLE001 -- evidence only, never fatal
             trades = [{"error": repr(e)[:200]}]
         self.tape.record_trades(rfq.rfq_id, rfq.market_ticker, trades, since_ts)
diff --git a/tests/test_kalshi_rfq.py b/tests/test_kalshi_rfq.py
index ac172ac..0bc8efe 100644
--- a/tests/test_kalshi_rfq.py
+++ b/tests/test_kalshi_rfq.py
@@ -15,7 +15,7 @@ from mlb.execution.kalshi.rfq_client import (
     KalshiRFQStream, QuoteInvariantError, RFQClient, backoff_delay, validate_quote_prices, ws_headers,
 )
 from mlb.execution.kalshi.rfq_maker import (
-    RFQConfig, RFQLedger, RFQMaker, RFQRecorder, RFQRiskGate, RFQTape,
+    RFQConfig, RFQLedger, RFQMaker, RFQRecorder, RFQRiskGate, RFQTape, fetch_trades_after,
 )
 
 NOW = 1_800_000_000.0
@@ -633,6 +633,89 @@ def test_recorder_writes_tape_and_schedules_followup(tmp_path):
     assert lines[1]["trades"][0]["count_fp"] == "5.00"
 
 
+# Combo follow-up matching (2026-11-10): the RFQ's market_ticker is KXMVECROSSCATEGORY0-... but combo trades print
+# under KXMVECROSSCATEGORY-... (demo tape 2026-10-26), so the old single-ticker follow-up attached zero trades to
+# every combo. The traded ticker is resolved from the collection series by exact leg-set match.
+RFQ_TICKER = "KXMVECROSSCATEGORY0-26OCT26AAA"
+TRADED_TICKER = "KXMVECROSSCATEGORY-26OCT26AAA"
+
+
+class ComboFollowupClient:
+    """Trades exist ONLY under the traded combo ticker; the collection series lists the real combo market beside a
+    different-legs decoy. Reproduces the demo-tape ticker mismatch."""
+
+    def __init__(self):
+        self.trade_queries = []
+
+    def request(self, method, path, **kw):
+        assert method == "GET" and kw["auth"] is False
+        if path == "/markets":
+            assert kw["params"]["series_ticker"] == "KXMVECROSSCATEGORY"
+            return {"markets": [
+                {"ticker": "KXMVECROSSCATEGORY-26OCT26ZZZ", "mve_selected_legs": [
+                    {"event_ticker": "E9", "market_ticker": "OTHERLEG", "side": "yes"}]},
+                {"ticker": TRADED_TICKER, "mve_selected_legs": [
+                    {"event_ticker": "E", "market_ticker": t, "side": "yes"} for t in ("T1", "T2", "T3")]}],
+                "cursor": ""}
+        assert path == "/markets/trades"
+        tk = kw["params"]["ticker"]
+        self.trade_queries.append(tk)
+        if tk == TRADED_TICKER:
+            return {"trades": [{"trade_id": "tr1", "ticker": TRADED_TICKER, "yes_price_dollars": "0.4500",
+                                "count_fp": "100.00"}]}
+        return {"trades": []}
+
+
+def _demo_combo_msg():
+    msg = combo_rfq(["T1", "T2", "T3"], "r1", 10.0)
+    msg["market_ticker"] = RFQ_TICKER
+    msg["mve_collection_ticker"] = "KXMVECROSSCATEGORY"
+    return msg
+
+
+def test_recorder_followup_resolves_the_traded_combo_ticker(tmp_path):
+    client = ComboFollowupClient()
+    scheduled = []
+    tape = RFQTape(str(tmp_path), clock=lambda: NOW)
+    rec = RFQRecorder(KalshiRFQPricer(book_of(*three_cross_game())), tape, client,
+                      schedule=lambda delay, fn: scheduled.append((delay, fn)), clock=lambda: NOW)
+    assert rec.on_event("rfq_created", _demo_combo_msg(), NOW).quoted
+    scheduled[0][1]()
+    lines = [json.loads(l) for l in open(tape.path())]
+    assert [l["kind"] for l in lines] == ["rfq", "followup"]
+    assert lines[1]["trades"] == [{"trade_id": "tr1", "ticker": TRADED_TICKER,
+                                   "yes_price_dollars": "0.4500", "count_fp": "100.00"}]   # markout can now attach
+    assert lines[1]["market_ticker"] == RFQ_TICKER              # the record still keys on the RFQ's own ticker
+    assert client.trade_queries == [RFQ_TICKER, TRADED_TICKER]  # own ticker first, then the resolved traded ticker
+
+
+def test_recorder_followup_degrades_when_combo_resolution_fails(tmp_path):
+    class DownClient:
+        def request(self, method, path, **kw):
+            if path == "/markets":
+                raise RuntimeError("cdn 403")
+            return {"trades": []}
+
+    scheduled = []
+    tape = RFQTape(str(tmp_path), clock=lambda: NOW)
+    rec = RFQRecorder(KalshiRFQPricer(book_of(*three_cross_game())), tape, DownClient(),
+                      schedule=lambda delay, fn: scheduled.append((delay, fn)), clock=lambda: NOW)
+    rec.on_event("rfq_created", _demo_combo_msg(), NOW)
+    scheduled[0][1]()                                           # must not raise
+    lines = [json.loads(l) for l in open(tape.path())]
+    assert lines[1]["kind"] == "followup" and lines[1]["trades"] == []
+
+
+def test_fetch_trades_after_dedupes_across_tickers():
+    class C:
+        def request(self, method, path, **kw):
+            tr = {"trade_id": "x", "ticker": kw["params"]["ticker"]}
+            return {"trades": [tr, dict(tr)]}
+
+    out = fetch_trades_after(C(), "A", NOW, extra_tickers=["B", "A"])
+    assert len(out) == 1 and out[0]["trade_id"] == "x"
+
+
 # ------------------------------------------------------------------------------------------ hygiene
 @pytest.mark.parametrize("path", ["mlb/execution/kalshi/rfq_client.py", "mlb/execution/kalshi/rfq_maker.py",
                                   "ev/kalshi_rfq_pricer.py", "scripts/kalshi_rfq_daemon.py", "tests/test_kalshi_rfq.py", "ev/kalshi_game_legs.py", "ev/kalshi_rfq_props.py", "ev/kalshi_props.py", "ev/sports/__init__.py"])
@@ -1196,6 +1279,32 @@ def test_unmapped_reasons_for_game_tickers():
     assert b.why_unmapped("KXNFLGAME-26OCT25BUFKC-KC") is None                       # priced
 
 
+def test_prop_series_without_an_attached_index_is_no_sport_index_not_unknown_series():
+    # Nov 3 coverage replay caveat (a): ~7.5k KXNFLRECYDS / KXNFLREC legs were booked MISS_unknown_series when the
+    # real cause was the NFL prop index being absent at lookup time. Diagnostic only: the legs stay unmapped.
+    tk = "KXNFLRECYDS-26OCT25BUFKC-BUFJSMITH12-50"
+    b = InMemoryFairBook(clock=lambda: NOW)                                        # no indices attached at all
+    assert b.get(tk, NOW) is None and b.why_unmapped(tk) == "no_sport_index"
+    assert b.why_unmapped("KXNFLREC-26OCT25BUFKC-BUFJSMITH12-5") == "no_sport_index"   # the PROT twin too
+    assert b.why_unmapped("KXNFLRECYDSPROT-26OCT25BUFKC-BUFJSMITH12-50") == "no_sport_index"
+    from datetime import datetime, timezone
+    other = _prop_book({"nba": [_nba_event("Milwaukee Bucks", "Boston Celtics", "Jayson Tatum",
+                                           "player_points", [24.5])]}, datetime(2026, 10, 26, 12, tzinfo=timezone.utc))
+    assert other.why_unmapped(tk) == "no_sport_index"                              # NBA index attached, NFL absent
+    assert other.why_unmapped("KXNBAPTS-26OCT26BOSMIL-BOSJTATUM0-60") == "no_rung"  # attached index: unchanged
+
+
+def test_known_soccer_shapes_are_known_series_unpriced_not_unknown_series():
+    # KXUCL1H (~13k legs) and KXUCLBTTS (~7k) in the Nov 3 replay: the series exist on Kalshi (verified in the
+    # /series listing, probe 2026-11-10) but their market-ticker grammar is unverified and no first-half consensus
+    # exists, so they stay unpriced -- classified distinctly, never priced by guessing a mapping.
+    b = InMemoryFairBook(clock=lambda: NOW)
+    for tk in ("KXUCL1H-26OCT28XXXYYY-YYY", "KXEPL1H-26OCT31AVLFUL-FUL", "KXUCLBTTS-26OCT28XXXYYY-YES",
+               "KXEPLBTTS-26OCT31AVLFUL-YES", "KXUCL1HBTTS-26OCT28XXXYYY-YES"):
+        assert b.get(tk, NOW) is None and b.why_unmapped(tk) == "known_series_unpriced", tk
+    assert b.why_unmapped("KXEPLGAME-26OCT31AVLFUL-FUL") == "sport_not_covered"    # full-game shapes unchanged
+
+
 # ------------------------------------------------------------------------------------------ quote more (2026-11-01)
 def test_sgp_buffer_is_capped_so_long_same_game_combos_can_be_quoted():
     gk = "nba:2026-10-25:TOR@MIN"
```

## Operating facts (verified Nov 10, 2026)

- Demo tape facts (from the tape itself, 5,443 records, Oct 26 00:19 UTC to Oct 27 00:06 UTC, 2026): 2,730 RFQs, 16 QUOTE decisions, 2,636 REJ_COMBO_LEG_UNVALIDATED; 2,713 follow-up records, of which 490 contain exactly one trade and 2,223 are empty; every quoted leg was pure book consensus. The follow-up trades that do exist sit under the traded combo ticker, not the RFQ ticker; the old matcher therefore attached zero usable markout to combo quotes. Demo flow is synthetic (19 bot creators, top creator 53% of RFQs), so the tape proves the ticker mismatch mechanically, not any fill behaviour.
- The Oct 25 design doc (docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md, "Demo tape findings") records the same mismatch and the instruction "Do not compare our no_bid to those prices" for the demo prints. This PR does not change that caution; it fixes the attachment so a future production tape's follow-ups land on the RFQ that priced them.
- The Nov 3 coverage study (docs/analysis/kalshi_rfq_leg_coverage_2026-11-03.md) counted 105,240 MISS_unknown_series legs (8.4% of 1,248,194). Its caveat (a) attributes about 7.5k of them (KXNFLRECYDS / KXNFLREC) to the prop-index mislabel fixed in item 2, and section 5.1 attributes KXUCL1H 13k and KXUCLBTTS 7k to the unparsed shapes handled in item 3. The remaining unknown_series mass (mostly MLB series, e.g. KXMLBHRR) is untouched by this PR and still classifies unknown_series.
- Replay consistency check, run during development: tests/test_kalshi_rfq_replay.py contains test_audit_calls_a_missing_sport_snapshot_no_snapshot_not_unknown_series, which pins audit_legs calling this exact no-index situation NO_SNAPSHOT via its own special case (ev/kalshi_rfq_replay.py line ~531: a parsed prop whose sport is not in book._prop_indices counts NO_SNAPSHOT). It passed before and after this PR (the audit path never fell through to why_unmapped for that case), so item 2 changes the fair book's label to agree with the audit's, and changes no replay outcome.
- Soccer grammar evidence, in full: scripts/probe_soccer_odds.py lists series under the league prefixes from Kalshi's public /series endpoint and samples open markets ONLY for the GAME series. The 2026-11-10 probe output (saved at ~/workspace/beezy/profitability/probe_soccer_odds_2026-11-10.json) shows the six 1H/BTTS series present for EPL and UCL, sample GAME events with -TIE / -<HOME> / -<AWAY> market tickers, and zero ParlayAPI matches that day (FIFA international break; EPL resumes Nov 21, 2026, UCL matchday Nov 24-25, 2026). No 1H or BTTS market ticker appears anywhere in the repo, the probe output, or the design docs. The GAME/TOTAL adapter grammar in ev/sports/soccer.py is itself still flagged "re-verified against live markets before the soccer legs are enabled in the RFQ book."
- Consensus availability for item 3 shapes: the soccer board pipeline (ev/kalshi_game_legs.soccer_slate_rows) builds de-vigged full-game 1X2, totals, and BTTS consensus rows only. There is no first-half market in any feed the repo reads (ParlayAPI soccer slate pulls request h2h, totals, btts). So first-half legs have no consensus anchor even if their ticker grammar were known; full-game BTTS has a consensus row but under the placeholder ticker {prefix}BTTS-{tail}-YES, whose tail convention is the repo's own invention, not Kalshi's.
- Soccer Direction 1 (Argon, Nov 10, 2026) anchored all soccer pricing to de-vigged consensus with blend c = 0.0 and fail-closed behaviour when no consensus exists. Item 3's treatment is the same rule applied to shapes with no verifiable anchor: unpriced, honestly labelled.
- Test execution: all suites ran locally on the branch worktree with the repo's offline test setup; no test touches a live exchange (injected transports and clocks throughout, as with the pre-existing RFQ suites). Baseline for comparison (Nov 10 audit, main 3429be50): test_kalshi_rfq.py 113 passed, test_kalshi_rfq_replay.py 28, test_kalshi_game_banked.py 13. This branch: 118 / 28 / 13 respectively (the replay and banked suites are unchanged in count; the soccer suite's 91 tests are inside the 127 combined figure with replay + banked).
- ASCII hygiene: tests/test_kalshi_rfq.py contains a parametrized ASCII-only test covering mlb/execution/kalshi/rfq_maker.py, ev/kalshi_rfq_pricer.py, and tests/test_kalshi_rfq.py themselves; it passes on this branch, so every line added by this PR is ASCII.
