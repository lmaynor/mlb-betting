# B6: Gate-proofing sweep, the 8 unproven gates (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-b6-gate-proofing (based on origin/beezy-ops/reference-docs-2026-12-27, sha 30553be0).
Live code read and run: origin/beezy-ops/ops-223-mak02-nearfair-participation-live at tip 7dad7311a22d846d5f411794576eaf4de8f24a76, directory beezy-ops/mak02-participation/. No live file was touched (a clean `git status` on the live checkout was confirmed after all runs).
Gate map used: beezy-docs/gate-audit-map/README.md on origin/beezy-ops/sonnet-gate-audit-map (rows 29, 31, 32, 34, 36, 40, 43, 44).
Tests added (new files only): beezy-docs/fleet-2026-12-28/b6-gate-tests/ (conftest.py, _witness_harness.py, and one test_g*.py per gate group).

## 0. Contradictions with the item's premise (read first)

1. Row 44 premise is out of date. The gate map (read at tip 2156057) says the control has "no stop anywhere in its code". The live branch has two newer commits (34a71d40 "Jan 17 quote stop enforced at the control's send boundary (gate-map row 44)", and 7dad7311 "manifest re-freeze for the Jan 17 quote-stop guard", both 2026-12-28 04:08Z, described in their messages as Luc-authorized amendments). runner.py now has a QuotesStopTransportGuard wired around the Engine's transport, plus tests/test_control_quotes_stop.py. I tested row 44 as the code now stands. The map's row-44 finding "absent in code" is therefore SUPERSEDED, not wrong at the time it was written.
2. Row 29 prop numbers. The map quotes a Nov 16 propmap bank of 1,281 entries (points 393, rebounds 427, threes 458). The only copy reachable (GCS OwnBettor/mapping/kalshi_props.json, built 2026-11-21T21:17:47Z, one object, generation 1795295882864237) holds 685 entries: NBA points 213, rebounds 223, threes 226 (662 NBA) plus 23 NHL saves. The 1,281 figure cannot be reproduced from anything I can reach; the file at that path was rebuilt. I did not need the 1,281 figure for the verdict (my own run is on the 662 plus a larger independent set), but the map's number is UNVERIFIED.
3. Row 29 "proven for total". consensus_tape.py does not decode full-game TOTAL tickers at all (`_ticker_key_candidates_inner` returns None for KXNBATOTAL and KXNBAGAME; the module says the witness keys them). The total strike convention is grounded in the witness mapping (exact floor equality), not in the reader. Test shown in section "Gate 29".
4. Test-count baseline. The live package's own suite at tip 7dad7311 ran 413 passed in 102.57 s on this Mac before any of my files existed (the map's source audit quoted 403 at an earlier tip; the suite has grown).

## 1. Plain-language result

Eight gates were assigned. Each was run through the real code, with the real values where any exist. One real journaled basket (rfq b6ccddb2, Dec 26) and real venue records (Kalshi market titles and the propmap table) were available; everything else is a synthetic replay and is labelled as such. Nothing here is a live observation.

| Gate | What it is | Verdict | One-line reason |
|---|---|---|---|
| 29 | Kalshi strike decoding (suffix N means book line N-0.5; spreads -(N-0.5)) | PARTLY PROVEN, PARTLY UNPROVEN | Decoder equals the venue's strike for points, rebounds, threes, and game spread (n shown below, 0 violations). 14 other families have NO venue record anywhere reachable: UNPROVEN. Full-game total is not decoded by this reader. |
| 31 | `source_ts` semantics | PROVEN: it is witness receive time, not quote age | A quote whose book stamp is about 6 hours old passes the control's 2 s gate and S2's 600 s gate after a witness resync. How often that happens live is UNPROVEN (needs VM tape). |
| 32 | S2 leg build uses a current ESPN snapshot | FAILS | A 7,200 s old snapshot (480 failed polls) still produces a quote. No age check exists. |
| 43 | Control uses a current ESPN snapshot | FAILS | Same result on the control path. |
| 34 | `timing_known` metadata reflects all legs | FAILS (metadata only) | One leg missing its start still records timing_known = true, minutes_out = 60.0. The decision itself fails closed. |
| 36 | Control band gate | PROVEN on replay (real basket values); live path UNPROVEN | Real basket b6ccddb2 reaches the band and prices 0.73 primary; 4,999-value grid has 0 mismatches against an independent reference. |
| 40 | Control dollar caps | PROVEN on replay for every cap; live bind UNPROVEN | Each cap was driven until it bound, with by-hand dollar arithmetic. $1 per quote cannot bind for this candidate. |
| 44 | Jan 17 2027 quote stop | PROVEN for the venue send; NOT a service stop | Guard blocks every send at and after 2027-01-17T23:59:00Z. Service keeps running, and the final read is not clamped. |

Decisions this needs from Luc or the parent (not made here): see section 10.

## 2. How to rerun any section

```
git worktree add --detach /tmp/b6live origin/beezy-ops/ops-223-mak02-nearfair-participation-live   # expect 7dad7311
mkdir -p /tmp/b6data && gcloud storage cp gs://concrete-crow-445205-m4-mlb-data/OwnBettor/mapping/kalshi_props.json /tmp/b6data/
gcloud storage cp -r gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/ /tmp/b6data/        # creates /tmp/b6data/probe
export B6_LIVE_DIR=/tmp/b6live B6_DATA_DIR=/tmp/b6data
python -m pytest beezy-docs/fleet-2026-12-28/b6-gate-tests -p no:cacheprovider -q -s -rsxX
```
Python used: the repo's venv, Python 3.14.7. The two GCS reads are read-only copies of existing objects; nothing was written to GCS and neither file is committed to git. Without B6_DATA_DIR the real-data tests skip visibly and the inline real-record samples still run. Full run on this Mac:

```
..sssss.sssss.s..sss..........x.x....x....................... [ 83%]
..............                                                           [100%]
=========================== short test summary info ============================
XFAIL test_g32_g43_espn_snapshot_age.py::test_g32_s2_abstains_on_stale_espn_snapshot - GATE 32 FAILS: S2 leg build has no ESPN snapshot age check; a 7200 s old snapshot still produces a quote
XFAIL test_g32_g43_espn_snapshot_age.py::test_g43_control_abstains_on_stale_espn_snapshot - GATE 43 FAILS: control has no ESPN snapshot age check; a 7200 s old snapshot still produces a quote
XFAIL test_g34_timing_known.py::test_g34_timing_known_false_when_any_leg_start_missing - GATE 34 FAILS: s2_runner.py:506 timing_known = bool(starts) is True when only one of two legs has a start; claim is 'reflects all legs'
69 passed, 14 skipped, 3 xfailed in 17.81s
```
(14 skipped = the 14 families with no venue record; 3 xfailed = gates 32, 43, 34 shown failing. A second full run gave the identical line `69 passed, 14 skipped, 3 xfailed`.)
The three xfail tests assert the gate's named claim and are marked `xfail(strict=True)`, so they will turn into hard failures the day the gate is fixed. Raw failure lines with `--runxfail`:

```
test_g32_g43_espn_snapshot_age.py: E   AssertionError: S2 decided QUOTE/QUOTE on a 7200s old snapshot
test_g32_g43_espn_snapshot_age.py:142: AssertionError: control decided QUOTE
test_g34_timing_known.py:67: assert True is False
3 failed, 83 deselected
```

## 3. Gate 29: strike decoding (test_g29_strike_decoding.py)

What the gate claims: Kalshi ticker suffix N means the venue strike is N-0.5, so the reader prices tape line N-0.5 (props, team totals, period totals) and -(N-0.5) for the ticker team's spread. The reader never asks the venue for props; it only computes the guess and looks for a tape row there.

Real evidence used, and what each is:
- Kalshi probe market records, GCS Kalshi/probe/ (63 files, dt=2026-11-22 to 2026-11-24, 39,060,958 bytes). Each record carries the venue's `market_title`, which prints the strike (for example "Daniel Gafford: 10+ points", "Oklahoma City wins by over 11.5 points", "Full Game: Over 202.5 points scored"). 4,202 unique tickers.
- OwnBettor propmap table (kalshi_props.json). Its `line` is `float(floor_strike)` taken from the venue market (ev/ownbettor/propmap.py line 251) and the builder rejects any market whose floor_strike is not N-0.5 (lines 190-195). So this is floor_strike evidence, not a title.
- Inline sample of 10 real probe tickers is committed in the test file so it means something without GCS.

Traced run (decoder under test is the live `_ticker_key_candidates_inner`; comparison is to the venue's printed strike):

```
..........
PROBE CENSUS (series: tickers checked, violations):
  KXNBA3PT: n=1039 violations=0
  KXNBAPTS: n=993 violations=0
  KXNBAREB: n=1046 violations=0
  KXNBASPREAD: n=564 violations=0
  KXNBATOTAL: n=526 violations=0
  total unique tickers read: 4202
.
PROPMAP TABLE (built_at 2026-11-21T21:17:47Z): series: n, violations
  KXNBA3PT: n=226 violations=0
  KXNBAPTS: n=213 violations=0
  KXNBAREB: n=223 violations=0
..sssss.sssss.s..sss....
=========================== short test summary info ============================
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBA1HSPREAD anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBA1HTOTAL anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBA1QSPREAD anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBA1QTOTAL anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBA2D anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBAAST anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBABLK anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBAPA anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBAPR anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBAPRA anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBARA anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBASTL anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBASTOCK anywhere reachable (git, Mac, GCS)
SKIPPED [1] test_g29_strike_decoding.py:195: UNPROVEN: no venue record for KXNBATEAMTOTAL anywhere reachable (git, Mac, GCS)
21 passed, 14 skipped in 14.39s
```

Verdict by family:
- Points (KXNBAPTS), rebounds (KXNBAREB), threes (KXNBA3PT): PROVEN. Decoded line equals the venue strike on 993, 1,046 and 1,039 distinct tickers by title, and equals floor_strike-derived `line` on 213, 223 and 226 propmap entries. Zero violations. This upgrades the map's "second-hand" status for these three to first-hand (rerunnable). Not tested: that the player name-code resolves to the right player (a different gate), or that a tape row exists at that line.
- Game spread (KXNBASPREAD): the strike MAGNITUDE is PROVEN (564 tickers, decoded -(N-0.5) equals minus the title's number, 0 violations). The SIGN and team polarity on the real tape is UNPROVEN: no real tape is reachable, only a fixture-based claim in the map.
- Full-game total (KXNBATOTAL): the reader does not decode it (see section 0, item 3). The venue titles agree with suffix N meaning N-0.5 on 526 tickers, and the REAL reference witness resolves a total only when the venue floor equals the line exactly (test_full_game_total_convention_lives_in_witness_exact_floor_match: line 222.5 resolves to KXNBATOTAL-26DEC26DETCHI-223, lines 223.5 and 223.0 do not). The floor_strike 222.5 for that ticker is quoted from beezy-docs/RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md, not re-fetched.
- UNPROVEN (14 skipped tests, no venue record in git, on this Mac, or in GCS Kalshi/probe or OwnBettor/mapping): assists (AST), points+rebounds+assists (PRA), PR, PA, RA, steals (STL), blocks (BLK), STOCK, double/triple-double (2D/3D), team total, 1H and 1Q totals, 1H and 1Q spreads. The test for each SKIPs with the exact reason, so "unproven" is visible, never assumed fine.
- Contradiction inside the repo, unresolved: ev/kalshi_props.py (comment at line 145, "probed against the public API on 2026-10-26") states that series KXNBAPR, KXNBAPA and KXNBARA do not exist on Kalshi, yet consensus_tape.py's decode table lists PR, PA and RA. If that Oct 26 probe is right those three families are dead code; I could not verify either claim.
- Comment at consensus_tape.py lines 45-50 ("venue-verified, not assumed ... 13,838 entries"): the catalog cache it cites is not reachable, so that count is UNVERIFIED. The statement is true for the five families I could check and unsupported for the rest.
- Power check: `test_check_has_power_wrong_convention_is_flagged` shows an N+0.5 convention would fail the same comparison on every sample, so zero violations is informative.

What a second worker needs to close the other 14 families (run sheet): for each missing series, read open or recent market metadata (title and floor_strike) from the VM's nba_kalshi_prop_meta.jsonl and nba_kalshi_market_meta.jsonl (named in live-sniper-signals/nba/README.md), or a read-only public Kalshi market-metadata pull; save as probe-style records (`ticker`, `market_title`) under B6_DATA_DIR/probe and rerun; the per-family test flips from SKIP to PASS or FAIL by itself.

## 4. Gate 31: what `source_ts` means (test_g31_source_ts_semantics.py)

Claim in the code (consensus_tape.py docstring): source_ts is "the actual source timestamp". Name of the gates that consume it: staleness of the book quote (control 2.0 s, S2 600 s per book, 3.0 s last look).

Traced chain, real code at every link: (1) the REAL reference witness (beezy-docs/witness-src/reference/bestbook_witness.py, driven in-process through `process`, `flush_all`, `emit_price`, only its file-opening constructor bypassed) emits tape rows from a synthetic BestBook stream; (2) the REAL TapeConsensus reads those rows; (3) the REAL candidate.decide (control) and the REAL S2 per-book 600 s test judge the result. Rust source (witness.rs and model.rs) was read, not compiled (no cargo on this Mac): witness.rs writes `t` and `ingest_ts` from `rec_t` and `quote_ts` from `book_ts` else `since`, matching the Python reference.

Inputs: T0 = 1798300000.0; three books dk, fd, mgm; line total 222.5 on ticker KXNBATOTAL-26DEC26DETCHI-223; every price's `since` = T0 minus 3 h; first print at recv_t = T0; witness resync at T0 + 10800; same prices re-emitted at T0 + 10801. The check runs at now = T0 + 10802. The scenario ASSUMES BestBook re-sends the same `since` after a resync; if BestBook instead refreshes `since` at resync, quote_ts would also jump and nothing would diverge. That assumption is the one thing synthetic data cannot settle.

```
TRACE witness rows (t, quote_ts/1000, removed):
  t=1798300000.0 quote_ts_s=1798289200.0 src=since removed=False book=dk side=yes
  t=1798310800.0 quote_ts_s=1798289200.0 src=since removed=True book=dk side=yes
  t=1798310801.0 quote_ts_s=1798289200.0 src=since removed=False book=dk side=yes
.
TRACE control: source_ts=1798310801.0 now=1798310802.0 gate_age=1.0s book_age(since)=21602s decision=QUOTE/QUOTE
TRACE S2: per-book gate ages (s) = [1.0] vs bound 600; book_age(since)=21602s
.
TRACE quiet: gate_age=1500s (control bound 2s, S2 bound 600s): both would abstain STALE
.
ALL mentions of quote_ts/book_ts/ingest_ts in live package (non-test): 0
..
5 passed in 0.26s
```

What this proves:
- The gates measure the age of the last tape row for a price (witness receive time `t`, which is also copied into `ingest_ts`), not the age of the quote. A quote the books last moved about 6 hours earlier (since = 1798289200 vs check time 1798310802, 21,602 s) is judged 1.0 s old and passes the control's 2.0 s freshness rule (decision QUOTE) and every S2 book's 600 s rule.
- The opposite direction also holds: a quote printed once and left standing for 1,500 s reads 1,500 s old and would abstain under both bounds. The gate is permissive after a reprint and restrictive for a quiet-but-live quote.
- Zero reads of quote_ts, book_ts or ingest_ts exist in any non-test file of the live package (the test lists every mention: 0).
- The docstring wording "the actual source timestamp" is accurate only if "source" means the tape, not the book. This is a naming mismatch, found by the test `test_comment_claims_source_ts_is_the_actual_source_timestamp` (it passes by asserting the text is still there).
- UNPROVEN, needs the VM: how often reprint bursts occur, whether BestBook preserves `since` across a resync, and how many real S2 or control decisions leaned on a reprinted timestamp. Run sheet: take the Dec 26 23:37-23:39Z burst segment from ~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl (burst `t` range 1798328245 to 1798328359 per the map), compute t minus quote_ts/1000 per book and quote_ts_src, and replay S2's 600 s test with quote_ts. Not possible from this Mac.

## 5. Gates 32 and 43: ESPN snapshot age (test_g32_g43_espn_snapshot_age.py)

Claim: legs are built from a CURRENT ESPN snapshot (S2 leg build, gate 32; the frozen control, gate 43).

Traced case: the REAL EspnGameStatePoller serves a real-format scoreboard (CHI@MIA and POR@BOS, both pre, tip 3,600 s after NOW) with one good poll at NOW - 7200, then 480 failed polls (fetcher raises, 15 s apart, 2 hours). The poller keeps serving the last good snapshot (fetched_at = 1798292800, age 7,200 s). The REAL S2Runner and the REAL ParticipationRunner (control) then decide a two-leg basket priced off `poller.snapshot`.

```
TRACE poller: fetched_at=1798292800 age_at_NOW=7200s TipoffGate(180s) -> GATE_SNAPSHOT_STALE
.x
TRACE S2: snapshot age 7200s -> decision QUOTE/QUOTE, transport.sent=['r-stale']
.x
TRACE control: snapshot age 7200s -> decision QUOTE/QUOTE, sent=[('rfq-stale-1', '0.0000', '0.7500')]
.
ALL hits for fetched_at/age_sec/TipoffGate/snapshot_max_age in package (non-test): []
..
=========================== short test summary info ============================
XFAIL test_g32_g43_espn_snapshot_age.py::test_g32_s2_abstains_on_stale_espn_snapshot - GATE 32 FAILS: S2 leg build has no ESPN snapshot age check; a 7200 s old snapshot still produces a quote
XFAIL test_g32_g43_espn_snapshot_age.py::test_g43_control_abstains_on_stale_espn_snapshot - GATE 43 FAILS: control has no ESPN snapshot age check; a 7200 s old snapshot still produces a quote
5 passed, 2 xfailed in 1.23s
```

- S2: QUOTE, one send reached the fake transport. Control: QUOTE, one send of 0.75. Both on a snapshot 7,200 s old.
- The fail-closed TipoffGate class (180 s limit) in the same file refuses that exact snapshot (GATE_SNAPSHOT_STALE), so the protection exists but neither runner calls it. A word-boundary search of every non-test file in the package finds no read of fetched_at, .age_sec(, TipoffGate or snapshot_max_age (hits: []).
- The journal records no fetch time: no decision or event row contains the snapshot's fetch time, so a past decision cannot be audited for snapshot age.
- Gate-named claim tests fail: `test_g32_s2_abstains_on_stale_espn_snapshot` (AssertionError: S2 decided QUOTE/QUOTE on a 7200s old snapshot) and `test_g43_control_abstains_on_stale_espn_snapshot` (AssertionError: control decided QUOTE). They are xfail(strict).
- What I did NOT show: harm. The mitigation the map names (the 10-minute minimum is judged against the snapshot's own start time, and a game cannot tip earlier than scheduled) still holds unless ESPN's schedule changed after the last good fetch. I did not test a rescheduled game because the real start would have to come from outside the snapshot. So the verdict is "no age gate" (shown), not "a bad quote was placed" (not shown).
- The other readers the map lists (last look, schedule map, CLV close sweep) read the same cached snapshot; the code search above covers them (no age read anywhere). They were not each driven.

## 6. Gate 34: `timing_known` metadata (test_g34_timing_known.py)

Claim: timing_known in the S2 decision record reflects all legs. Code: s2_runner.py line 506, `timing_known = bool(starts)` over only the legs that have a start. The authoritative check s2_decide._extract_timing returns False when any leg start is missing.

Traced case: the real S2Runner on a two-leg basket (NOP@BKN leg with no ESPN game, POR@BOS leg with a start TIP = NOW + 3600), journal event read back from the sqlite file.

```
TRACE one leg missing: decision=ABSTAIN/S2_LEG_BUILD_FAILED s2_decision_meta={'shape': None, 'target_cost_dollars': 10.0, 'target_cost_excludes_fees': None, 'minutes_out': 60.0, 'timing_known': True}
TRACE _extract_timing(same legs) -> (None, False, None, [])  (authoritative: timing NOT known)
.x
TRACE all legs missing: s2_decision_meta={'shape': None, 'target_cost_dollars': 10.0, 'target_cost_excludes_fees': None, 'minutes_out': None, 'timing_known': False}
.
=========================== short test summary info ============================
XFAIL test_g34_timing_known.py::test_g34_timing_known_false_when_any_leg_start_missing - GATE 34 FAILS: s2_runner.py:506 timing_known = bool(starts) is True when only one of two legs has a start; claim is 'reflects all legs'
2 passed, 1 xfailed in 0.72s
```

- The decision is correct and fail-closed (ABSTAIN / S2_LEG_BUILD_FAILED, no send). The recorded metadata is wrong: `timing_known: True` and `minutes_out: 60.0` for a basket whose timing is NOT known. `_extract_timing` on the same legs returns (None, False, None, []).
- FAILS the gate's named claim (xfail test; raw: `assert True is False` at test_g34_timing_known.py line 67 with --runxfail). Impact: metadata only. Searching the live package (non-test) finds the field written in s2_decide.py, s2_engine.py and s2_runner.py and read nowhere in code; s2_decide.py line 15 says downstream reads rely on it, so any hand-written query that counts "known timing" abstains over-counts. Not sized (needs the VM journal).
- The same expression at s2_engine.py line 581 was not separately driven; per the map it is only reached after leg build passed, where it is correct.

## 7. Gate 36: control band (test_g36_band.py)

Claim: the NO quote price (nearest cent, exact half-cent rounds down) is primary at 61c to 90c (60.3c floor rounds inward to the 61c tick, 0.90 exactly is primary), secondary above 0.90 up to 0.97, else ABSTAIN_OUT_OF_BAND.

Traced real case. Real journaled basket: rfq b6ccddb2, decided 2026-12-26T23:35:03Z (clock 1798328103). Its three NBA legs, probabilities and start times are committed in the live repo's own test file tests/test_s2_excludes_fees_bound.py (NAMED_LEGS); I imported them and ran them through the control's decide(). Two counterfactuals, stated: contracts set to 1.0 (the real request was a target-cost RFQ for S2) and each leg's source_ts set to 1 s before the decision clock (the real ages were 319 to 392 s; with them the basket dies on staleness, which is also shown). Hand computation matches the journal's fair to the digit.

```
TRACE real basket rfq b6ccddb2, decision clock 1798328103 (2026-12-26T23:35:03Z)
  leg KXNBAGAME-26DEC26MEMLAC-MEM side=yes p_yes=0.7697040726633461 start=1798342200 minutes_out=234.95
  leg KXNBAGAME-26DEC26PHXDAL-DAL side=yes p_yes=0.5721234984612330 start=1798333200 minutes_out=84.95
  leg KXNBAGAME-26DEC26TORORL-ORL side=yes p_yes=0.6187208083118863 start=1798329600 minutes_out=24.95
  hand fair_no = 1 - prod = 0.7275365244183973 (journal said 0.7275365)
  decide(): action=QUOTE reason=QUOTE band=primary fair_no=0.7275365244183973 quote_price=0.73 tick_delta=0.0025 arm=live
.
TRACE same basket, real ages: ABSTAIN/ABSTAIN_STALE_INPUT band=None fair_no=None (band gate never reached, as journaled)
.
GRID fair 0.5001..0.9999 step 0.0001: n=4999 reference bands {'primary': 3000, 'secondary': 700, 'out': 1299}; mismatches=0
.
EDGES (fair -> band, price, reason):
  0.6040 -> None, 0.60, ABSTAIN_OUT_OF_BAND
  0.6050 -> None, 0.60, ABSTAIN_OUT_OF_BAND
  0.6051 -> primary, 0.61, QUOTE
  0.6060 -> primary, 0.61, QUOTE
  0.9049 -> primary, 0.90, QUOTE
  0.9050 -> primary, 0.90, QUOTE
  0.9051 -> secondary, 0.91, QUOTE
  0.9749 -> secondary, 0.97, QUOTE
  0.9750 -> secondary, 0.97, RECORDED_CONTROL_ARM
  0.9751 -> None, 0.98, ABSTAIN_OUT_OF_BAND
.
FUNNEL vs candidate.band_for_price over 99 ticks: disagreements=0
..
TRACE runner (DAL,ORL): decisions row = ('QUOTE', 'QUOTE', 'primary', 0.6460152865778417, 0.65); sent=[('rfq-b36a-0', '0.0000', '0.6500')]
TRACE runner (MEM,DAL): decisions row = ('ABSTAIN', 'ABSTAIN_OUT_OF_BAND', None, 0.5596342131679873, 0.56); sent=[]
.
7 passed in 0.98s
```

- Real-input result: fair_no 0.7275365244183973 (journal: 0.7275365), price 0.73, band primary. Real ages: ABSTAIN_STALE_INPUT with band None, as journaled (the band gate was never reached live).
- Full-grid proof: 4,999 fair values (0.5001 to 0.9999 step 0.0001) through decide(), compared to an independent integer-cent reference written from the spec text: 0 mismatches (3,000 primary, 700 secondary, 1,299 out).
- Edge behaviour is exact and matches the docstring: fair 0.604 and 0.605 price at 0.60 and are OUT; 0.6051 is the first primary; 0.905 prices 0.90 (primary); 0.9051 is secondary; 0.975 prices 0.97 (secondary); 0.9751 is out.
- Name versus behaviour: the label says 60.3c, but the effective floor on the fair is just above 0.605 (a fair of 0.604, above 60.3c, abstains). This is documented in the code and pinned by the existing test_band_edges, so it is design, not a defect, but the label overstates the floor by about 0.2c.
- The funnel's separate reimplementation (funnel.band_hypothetical) agrees with candidate.band_for_price on all 99 ticks (0 disagreements).
- Runner path: tape to ParticipationRunner to Engine to decide to journal row, using two real legs of b6ccddb2 at a time. (DAL 0.572123..., ORL 0.618720...): journal row QUOTE, primary, fair 0.6460152865778417, price 0.65, one send of 0.6500. (MEM, DAL): ABSTAIN_OUT_OF_BAND, price 0.56, no send.
- Verdict: PROVEN on replay for the classifier, on real basket values, and through the runner. It does NOT prove the live path (no live decision has reached the band; that needs one real in-window one-contract RFQ). Whether replay counts as closing the row is Luc's call, as the map already said.

## 8. Gate 40: control dollar caps (test_g40_caps.py)

Claim: caps ($1 per quote, $20 concurrent with a $2 start lock, $10 shared per game, player and component, $60 campaign envelope, secondary $4 concurrent and $10 sub-envelope) are enforced atomically before a quote reserves exposure. Method: the real frozen Engine.process_rfq, RiskGate and candidate.decide on a temp journal, frozen configs (verified equal to manifest.json and manifest.verify() true), unarmed, baskets of distinct games, each cap driven until it binds, dollar arithmetic checked by hand. This is a replay of the cap code through the real decision path, not a live observation.

```
RISK CONFIG (frozen, equals manifest.json): {'max_loss_per_quote': 1.0, 'max_concurrent_exposure': 20.0, 'start_lock_concurrent': 2.0, 'shared_component_cap': 10.0, 'campaign_envelope': 60.0, 'secondary_sub_envelope': 10.0, 'secondary_max_concurrent': 4.0}
.
$1 PER QUOTE: max over band ticks 61c..97c of price+fee_max = 0.9721 at 97c
.
$2 LOCK: three 65c quotes reserved, E=1.9980 (3 x (0.65+0.0160)); cap=2.00
$2 LOCK: 4th quote -> ABSTAIN/REJ_CONCURRENT_CAP (would be E=2.6640 > 2.00)
$2 LOCK: executed -> cap 2.00 ; settled(not reconciled) -> cap 2.00
$2 LOCK: settled AND reconciled -> cap 20.00
.
$20 CONCURRENT: 30 quotes reserved E=19.9800; 31st (would be 20.6460) -> ABSTAIN/REJ_CONCURRENT_CAP
.
SHARED GAME: 10 primary quotes @90c, per-quote max loss 0.9063, game exposure 9.0630 (cap 10.00)
SHARED GAME: secondary 97c quote on same component -> ABSTAIN/REJ_SHARED_GAME_CAP (9.0630 + 0.9721 = 10.0351 > 10.00)
.
SHARED COMPONENT: 10 primary quotes in one component, component exposure 9.0630, games {'30@B30': 6.3441, '31@B31': 6.3441, '32@B32': 6.3441}
SHARED COMPONENT: secondary 97c quote -> ABSTAIN/REJ_SHARED_COMPONENT_CAP
.
SHARED PLAYER: secondary 97c quote with 'pl x' -> ABSTAIN/REJ_SHARED_PLAYER_CAP
.
ENVELOPE: L=59.30 (79 settled losses) + new max loss 0.666 = 59.966 -> QUOTE/QUOTE
.
ENVELOPE: L=59.40 (79 settled losses) + new max loss 0.666 = 60.066 -> ABSTAIN/REJ_CAMPAIGN_ENVELOPE
.
SECONDARY $4: 24 primary 61c quotes reserved; secondary 97c results: [('QUOTE', 'QUOTE'), ('QUOTE', 'QUOTE'), ('QUOTE', 'QUOTE'), ('QUOTE', 'QUOTE'), ('ABSTAIN', 'REJ_SECONDARY_CONCURRENT')]
.
SECONDARY SUB-ENVELOPE (RiskGate.check): L_s=9.00 + new 0.9721 = 9.9721 -> QUOTE QUOTE
.
SECONDARY SUB-ENVELOPE (RiskGate.check): L_s=9.10 + new 0.9721 = 10.0721 -> ABSTAIN REJ_SECONDARY_ENVELOPE
.
ATOMICITY (reserved quotes, E, QUOTE returns) over 20 trials: [(3, 1.998, 3)]
.
13 passed in 1.46s
```

What each cap showed:
- $1 per quote: the largest price + fee_max in the 61c to 97c band is 0.9721 at 97c, so this cap CANNOT bind for this candidate (confirming the map). The gate's own check() accepts exactly 1.0000 and refuses 1.0001.
- $2 start lock: three 65c quotes reserve 3 x (0.65 + 0.0160) = 1.9980; the fourth (would be 2.6640) is ABSTAIN / REJ_CONCURRENT_CAP and logged as quote_gate_rejected. Executed: still $2. Settled but not reconciled: still $2. Settled and reconciled: $20, and the same basket is then admitted.
- $20 concurrent: 30 quotes reserve 19.9800; the 31st (20.6460) is REJ_CONCURRENT_CAP.
- $10 shared: ten primary quotes at 90c in one component total 9.0630 (under $10), so primary-only flow cannot reach the shared cap (the candidate's own 10-per-component rule fires first: ABSTAIN_COMPONENT_EXEC_CAP). Adding a 97c secondary quote (9.0630 + 0.9721 = 10.0351) binds REJ_SHARED_GAME_CAP. With a three-game component and rotating pairs, the component reaches 9.0630 while each game sits at 6.3441, and the secondary quote binds REJ_SHARED_COMPONENT_CAP alone. A shared player cap binds as REJ_SHARED_PLAYER_CAP (the player test places one player name on a leg of every basket, a mechanism replay, not realistic data). This confirms the map's derived claim that the $10 and $20 caps are reachable only in a mixed-band scenario, now by execution.
- $60 envelope: 79 settled losses totalling 59.30 plus a new 0.666 is 59.966 and is admitted; 59.40 plus 0.666 is 60.066 and is REJ_CAMPAIGN_ENVELOPE. The boundary is exact.
- Secondary $4: four 97c secondary quotes reserve 3.8884; the fifth is REJ_SECONDARY_CONCURRENT (24 primary 61c quotes across two dates are reserved first so the 20% secondary-share rule does not bind). Secondary $10 sub-envelope, at RiskGate.check() level (the engine's share rule would bind first at that many secondary responses): 9.00 + 0.9721 admitted, 9.10 + 0.9721 is REJ_SECONDARY_ENVELOPE.
- Atomicity: 8 threads racing 8 admissible 65c baskets for the three slots of headroom, 20 trials: exactly 3 reserved, E = 1.998 every trial.
- audit_caps() returned no violations at the end of the cap-binding scenarios that call it.
- Verdict: PROVEN on replay for every named cap (including the gaps the map listed: engine-level REJ_ reasons, the three check()-level shared caps, the secondary envelope). Live bind UNPROVEN, as before (0 quotes, $0 exposure).

## 9. Gate 44: Jan 17, 2027 quote stop (test_g44_quote_stop.py)

Gate as it now stands (tip 7dad7311, see section 0 item 1): QuotesStopTransportGuard in runner.py wraps the transport handed to the Engine; send_quote re-reads the clock and raises ControlQuotesStopped at or after 1800230340 (2027-01-17T23:59:00Z); the Engine treats the exception as SEND_UNCERTAIN and pauses sends; cancels and confirms still pass through.

```
STOP: 1800230340 = 2027-01-17T23:59:00+00:00
........
FULL PATH (probe, decision, reason, quote_state, sends_reaching_raw_transport, sends_paused):
   ('T-600s', 'QUOTE', 'QUOTE', 'acked', 1, None)
   ('T-1s', 'QUOTE', 'QUOTE', 'acked', 1, None)
   ('T+0', 'QUOTE', 'QUOTE', 'send_uncertain', 0, 'send_uncertain')
   ('T+1s', 'QUOTE', 'QUOTE', 'send_uncertain', 0, 'send_uncertain')
   ('T+1d', 'QUOTE', 'QUOTE', 'send_uncertain', 0, 'send_uncertain')
.
CALL SITES of .send_quote( in control-side files: {'engine.py': [193], 'runner.py': [938]}
.
VENUE POST /communications/quotes sites (control side): [('kalshi_transport.py', 83), ('kalshi_transport.py', 85)]
.
ParticipationRunner uses of self.transport: ['self.transport = transport', 'if self.transport is not None and self.transport.last_429 is not None:', 'exc = self.transport.last_429']
..
POST-STOP: decision QUOTE/QUOTE journaled; raw sends=0; quote state=send_uncertain; sends_paused=send_uncertain
..
FINAL READ over a journal with 1 pre-stop and 1 post-stop sent quote: quotes_sent=2; as_of=1800489540 (stop+3d)
.
16 passed in 0.87s
```

- Boundary: 1 day before, 1 s before and 1 microsecond before send; at, 1 microsecond after, 1 s after and 30 days after are blocked (parametrized test, all pass). The constant equals the preregistered instant.
- Full path, one fresh journal per probe time through the real Engine and guard to a raw fake transport: sends reaching the raw transport are 1 at T-600 s, 1 at T-1 s, and 0 at T+0, T+1 s and T+1 day. At and after the stop the decision still forms (QUOTE), the quote is journaled SEND_UNCERTAIN (reserved, fail closed) and sends pause.
- Static: only engine.py (line 193) and the guard's own delegation (runner.py line 938) call .send_quote in the control-side files; the venue POST to /communications/quotes exists only in kalshi_transport.py; main() constructs the Engine with transport=QuotesStopTransportGuard(transport) (AST check), and ParticipationRunner uses its raw-transport handle only to read last_429. So no code path from the control to a venue quote creation bypasses the guard. The static checks are structural, not a run of main().
- The live repo's own tests/test_control_quotes_stop.py (3 tests) passed in the 413-test baseline and also include the unguarded control case.
- Residual behaviours that are NOT stops (found, not fixed): (a) the runner process keeps deciding and reserving exposure after the stop (test shows QUOTE decision journaled, quote SEND_UNCERTAIN, 0 raw sends); service_guard.py contains no stop awareness, so a stopped service is still restarted by the 5-minute guard cron; the stop is a send stop, not a service stop. (b) final_read.build_final_read is not clamped to the stop: a journal with one pre-stop and one post-stop sent quote reports quotes_sent = 2 with no flag, and as_of defaults to now. Both match the map's earlier observations.
- Out of scope but noted from the map: S2's stop is in code in three places and has no test driving the clock past it; I did not test it.

## 10. Failures and findings flagged for the parent (no production code was changed)

1. Gates 32 and 43 FAIL as named: neither runner has an ESPN snapshot age check; the available TipoffGate (180 s) refuses the traced snapshot but is not called. Any fix touches the frozen control (amendment) and S2.
2. Gate 34 FAILS (metadata only): s2_runner.py line 506. One-line fix described by the map; not applied.
3. Gate 31: the staleness gates measure tape-row age, not quote age. Permissive after a reprint, restrictive for quiet quotes. Whether to switch to quote_ts is Luc's call (and BestBook v2 plans to stop stamp-only refreshes, per the map). The consensus_tape.py docstring wording is misleading.
4. Gate 29: 14 families have no venue evidence; also the PR/PA/RA contradiction (section 3). The consensus_tape.py 13,838 comment is unverified.
5. Gate 44: the stop is a send stop only; service_guard and final_read are not stop-aware.
6. Gates 36 and 40: nothing failed. Whether replay on real values counts as closing "unproven live" is Luc's call.

## 11. What was not done and what is owed

- No VM data was available (no tape, journals, runner logs). Every live-path claim stays UNPROVEN: reprint frequency (31), poll-failure census (32, 43), timing_known mislabel count (34), first live band or cap bind (36, 40).
- The Python reference witness was run; the Rust witness was read but not built (no cargo). The map's soak parity claim is taken from the map.
- 14 families in gate 29 need venue records (run sheet in section 3).
- Nothing was merged, deployed, deleted or contacted. Two read-only GCS copies were made (names above) and are not committed.

## 12. Verification of this report

- Every number in sections 3 to 9 comes from the verbatim outputs above or from the quoted file lines; the test files are on this branch and rerun to the same result (two full runs identical).
- Files committed: this report and beezy-docs/fleet-2026-12-28/b6-gate-tests/*.py only. No data, no databases, no secrets.
