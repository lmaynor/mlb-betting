# BestBook consumer cutover (OPS-21, demand side) — Nov 30, 2026

Owner direction (Nov 29, 2026): "We have the full API access, so we
should be using that primarily. I thought we were making the change."

The supply side was already integrated and verified (INTEGRATION.md):
permanent recorder (NBA/NFL/NHL), normalized tapes in our shape,
witness process, `bbq` query layer, mapping. This pass inventoried
every live consumer of price/book data, classified it, switched the
witness/benchmark/routing class to BestBook primary with an automatic
fallback, and verified each switched consumer with a real read.

**Headline: the demand side was closer than feared, but the prop
desk's "BestBook witness" was BestBook in name only.** Three wiring
defects, all fixed below, meant it had never served a single live
decision:

1. **Side vocabulary mismatch.** The normalized tape speaks `yes`/`no`
   (yes = over for player props); `load_bestbook_panel` paired sides
   under `over`/`under` keys, so no row ever paired and the live panel
   was silently always empty.
2. **Adopted weights were inert.** The tape speaks venue codes (`dkp`,
   `fan`, `px`, `novigp`); `blend_weights.json` (owner-adopted,
   version `adopted-2026-11-29`) speaks names (`DraftKings`, `FanDuel`,
   `ProphetX`, `Novig`). Every lookup missed and fell through to the
   uniform default.
3. **The exchange filter contradicted the adopted blend.** The
   provisional-era code excluded exchanges from the panel — the very
   books the adopted weights weight most (Kalshi 0.354, Novig 0.354) —
   and the exclusion leaked anyway: ProphetX (`px`) and Novig props
   (`novigp`) were not in the exclusion list, so they entered
   unweighted while Kalshi/Novig proper were barred.

No live decision had ever consumed the witness (no
`shadow_decisions.jsonl` exists; probabilities land the morning after
each slate), so the rewiring contaminates no measurement in progress.

## Inventory

Classes: (a) EXECUTION TRUTH — Kalshi's own book for fills/depth on
Kalshi orders, never switched. (b) WITNESS / BENCHMARK / ROUTING —
switched to BestBook primary. (c) MODEL INPUT — doctrine violation if
found (none found). (d) FROZEN STUDY — untouched, listed only.

| Consumer | Class | Old primary | New primary | Fallback | Verified how |
|---|---|---|---|---|---|
| Prop taker desk witness (`live-sniper-signals/nba/props_taker_desk/witness.py`, live path) | (b) | BestBook tape in name; panel silently empty (defects 1–3) | BestBook normalized tape, adopted weights actually applied | BP panel open (`bp_open_witness`), automatic per player-strike on absence/staleness; source named on every decision row + cycle counts | Live reads below; dark/absent simulations below; desk restarted via its flock supervisor, cycling clean |
| Prop taker desk Kalshi book polling (`desk.py poll_books`, Kalshi public orderbooks) | (a) | Kalshi venue | unchanged | n/a | Code read; it is the take venue's own touch/depth |
| Prop taker desk replay (`replay.py`) | (b) replay era | BP panel open | unchanged (era-correct: no BestBook tape exists for replayed slates) | n/a | Code read |
| NBA executor, shadow witness (`executor/witness.py` + `engine.py`) | (b) | BestBook normalized tape | confirmed already BestBook; governs a shadow decision only when fresher than our own Kalshi tape | Own Kalshi tape governs otherwise; raw-stream witness if the normalized tape is absent | Direct read through its own `NormalizedWitness` class below; fresh replay run (32 witness views emitted) |
| NBA executor, live mode | (a) | Kalshi venue | unchanged, byte-identical (no executor file touched) | n/a | Code read: witness attaches only in the shadow branch of `nba_executor.py`; live branch builds the venue backend only |
| Kalshi staleness screener (`kalshi-staleness/screener.py`) | (b) | BestBook raw bank via `bestbook_query.BoardState` | confirmed already BestBook-driven (deliberate: the raw bank, not the change-only normalized tape, so quiet pregame lines have a panel) | Depth from our own Kalshi tapes only (a); no BestBook `size` anywhere | Live state below: board of 21,746 lines rebuilt from the bank; Nov 30 summary generated 04:56Z |
| Gambly best-price routing | (b) | unbuilt (named consumer) | **Built**: `bestbook-eval/gambly_route.py` over `bbq`/`best_per_side`, fee-adjusted best per side | ParlayAPI banked odds (`live-sniper-signals/parlay_odds.jsonl`), automatic on dark feed / game off board; source named per route | Both paths executed below |
| Maker lanes' reference prices (MAK-01 Novig ladder; MAK-04 ProphetX) | (b) reads, gated | Repo consensus snapshots (ladder, from the NOV-03 stack) | **Not rewired** (quoting untouched per instructions; reference reads gated to the Dec 4 / Dec 6 reads) | n/a | Read path confirmed to exist and serve: `bbq best` executed live below; `gambly_route.py` is the same path in routing form |
| MAK-01 wide-spread shadow harness (PR #387, unmerged) | (b) | Consensus anchor over the repo's ParlayAPI snapshot ingestor | Not switched: PR unmerged, harness not running, its reads are gated with the maker lane | n/a | PR body + code read |
| NBA paper desk (`nba_paper_desk.py`) | (a)-side measurement | Own Kalshi tapes (fastml + main) + ESPN events | unchanged; desk completed at its Nov 30 05:40Z hard stop | n/a | Code read; its book side IS Kalshi execution truth by design |
| Stage 0 audit (`stage0_audit.py`) | (a)-side measurement | Own Kalshi tape + ESPN | unchanged | n/a | Code read; staleness is measured against the venue's own tape by design |
| NFL signal lane (`signal_runner.py`, aux books poller) | (b) | ParlayAPI preview + venue aux books | Not switched: lane closed Nov 29 on the Gate A fail; runners hard-stop Nov 30 08:00Z | n/a | Code read + fleet registry |
| Bayesratings witness feed (`witness-feed/run_witness.py`) | (d)-adjacent observational study | Kalshi game mids via the read-only production client, timestamp-matched under RUL-20261127c | unchanged: its evidence definition is venue-direct mids; zero gate weight | n/a | Code read |
| Rebounds shadow (STACK+E) | (d) | BP panel (its pre-registered construction) | untouched | n/a | Listed only |
| Kalshi / Novig singles forward captures | (d) | Venue-direct captures | untouched (BestBook banks alongside, never into them) | n/a | Fleet registry |
| NHL saves bank (OPS-20, modeling repo) | (d) | BP panel + own Kalshi banking | untouched | n/a | Listed only |
| Daily card / research engine (modeling repo `ev.daily_projections`) | research surface | BettingPros historical bank | unchanged: it consumes history, which BestBook does not have; not a live price consumer | n/a | Listed only |
| Supply (not consumers) | — | BestBook recorder + witness; Kalshi pollers (v1/v2/fastml/props); ESPN pollers; ParlayAPI capture; ProphetX/Novig aux books; homefeed ingest (play-by-play, not prices) | unchanged | — | Fleet registry |

No class (c) violations found: no model anywhere in the live tree
reads odds as an input. The two blends that consume witness prices
(prop desk sizing blend, research-engine blend) are the doctrine's
sanctioned benchmark/blend use, with the model probability computed
from fundamentals first.

## What changed, file by file

### `live-sniper-signals/nba/props_taker_desk/witness.py`
- Side translation added in the panel builder: tape `yes`→`over`,
  `no`→`under` (defect 1).
- Exchange exclusion removed; all books on the tape enter the panel
  (defect 3). Rationale recorded in the function docstring: the
  owner-adopted weights give the exchanges the largest weights and
  the study's cross-family rule is to include them when they quote.
- `BOOK_WEIGHT_NAMES` map added (tape code → adopted-table name) and
  applied in `witness_at_strike` (defect 2). A book with no entry in
  a family's adopted table carries zero weight in the weighted mean
  (the adopted blend renormalizes over its own books) but still
  counts in the median and the summary's book list; families whose
  table carries a `default` (the equal-weight families) keep the
  equal blend. If no quoting book carries weight, the mean falls
  back to the median.
- Staleness policy: rows older than `ROW_MAX_AGE_S` (4h; the tape is
  change-only, so quiet pregame books are legitimately old) are
  dropped and counted; if the tape file itself has not been appended
  for `FEED_DARK_S` (1800s) the feed is declared dark.
  `load_bestbook_panel` now returns `(panel, meta)` with meta naming
  `bestbook` / `bestbook_absent` / `bestbook_dark`, rows used, rows
  dropped as stale, and tape age.
- Every live witness summary now carries `"source": "bestbook"` and
  a `weighted_books` list naming which adopted books actually
  carried weight.
- `blend_weights.json` was NOT touched (weights are the owner's).

### `live-sniper-signals/nba/props_taker_desk/desk.py`
- `evaluate()` consumes the `(panel, meta)` pair, logs
  `witness_panel_<source>` in the cycle counts, and — per
  player-strike — falls back automatically to `bp_open_witness`
  (the desk's previous source) whenever BestBook serves nothing
  fresh, stamping the decision row's witness summary
  `"source": "bp_panel_open_fallback"` and counting
  `witness_bestbook` / `witness_bp_fallback` / `witness_none` in the
  cycle log. ParlayAPI cannot be this desk's fallback: its bank
  carries game lines only, no NBA player props.
- Restarted through its own flock supervisor (`run_props_taker_desk.sh`)
  after the edits; the new child is cycling with zero cycle errors.
  First production witness cycles occur when the Nov 30 probabilities
  land (BP file ~13:02Z Nov 30 / bridge bank); the path is verified
  offline below against tonight's real tape.

### `bestbook-eval/gambly_route.py` (new)
- `route(ref, markets)`: resolves our game code through the mapping,
  serves fee-adjusted best price per side per game line from
  BoardState + `best_per_side`, source `bestbook` on every route.
  Falls back automatically to the ParlayAPI bank (best american price
  per outcome, `fee_adj_decimal: null` — ParlayAPI carries no fee
  field) with `fallback_reason` named, when the stream bank is dark,
  the game is off BestBook's board, or no lines are in state.
- Read-only; BestBook `size` passes through for display only.

Nothing else was modified. Executor files: zero changes. Screener:
zero changes (confirmation only). Frozen studies, the rebounds
shadow, and all quoting code: untouched.

## Verification (real reads, Nov 30 ~04:55–05:05Z)

**Prop desk witness — primary (BestBook), adopted weights live:**
```
PANEL META: {'source': 'bestbook', 'rows_used': 987, 'rows_stale_dropped': 0, 'tape_age_s': 2.0}  players: 19
READ WASCHA alexander sarr strike=9.5 p_mkt=0.382164
  {"source": "bestbook", "n_books": 10, "p_mkt_over": 0.382164,
   "p_mkt_over_median": 0.127996, "p_mkt_over_min": 0.117528, "p_mkt_over_max": 0.662264,
   "books": ["bwy","dk","dkp","fan","hr","novig","novigp","onyx","polymarket","px"],
   "weighted_books": ["DraftKings","FanDuel","Hard Rock","Novig","ProphetX"]}
```
The weighted mean (0.382) sitting far from the median (0.128) is the
adopted Downs blend doing what it was adopted to do: Novig's 0.354
dominates. Before the fix this read returned no panel at all.

**Prop desk witness — dark/absent feed simulation (fallback engages):**
```
DARK META:   {'source': 'bestbook_dark',   'rows_used': 0, 'tape_age_s': 2400.0}  panel empty: True
ABSENT META: {'source': 'bestbook_absent', 'rows_used': 0, 'tape_age_s': None}    panel empty: True
FALLBACK player: Khris Middleton p: 0.4666  summary: {'source': 'bp_panel_open', ...}
```
(In `desk.py` the same fallback row is stamped
`bp_panel_open_fallback`.)

**Executor shadow witness — real BestBook-served read through its own
`NormalizedWitness`:**
```
GSW at 05:39:30Z: (0.64, t_recv=1796009967.97, book_ts=1796009967.24)
LAC at 05:39:30Z: (0.37, t_recv=1796009967.97, book_ts=1796009967.24)
```
Received 0.7s after the exchange stamp. A fresh
`replay.py --with-witness` run emitted all 32 witness views; views
were unavailable only where the signal predates the normalized bank
(03:39Z start) or Kalshi's own moneyline rows on the panel (first at
05:39Z for LACGSW) — the Nov 30 full-slate shadow is the first clean
witness measurement, as the executor lane already reported.

**Screener — live, BestBook-driven:** log at 04:41Z,
`live start: 21746 board lines`; `summary_2026-11-30.json` generated
04:56Z (NBA live: 2,629 episodes, leader classes exchange_led 1,620 /
other_book 880 / fanduel 75). Depth read from our Kalshi tapes only.

**Gambly routing — primary:**
```
$ gambly_route.py WASCHA --market moneyline
{"game": "WASCHA", "source": "bestbook", "routes": [{"market": "moneyline",
  "best": {"yes": {"book": "bol",   "american": 140,  "decimal": 2.4,    "n_books": 23},
           "no":  {"book": "novig", "american": -141, "decimal": 1.7094, "n_books": 24}}}]}
```
**Gambly routing — fallback (finished game, off BestBook's board):**
```
$ gambly_route.py LVCLE --market total
{"game": "LVCLE", "source": "parlayapi_fallback", "fallback_reason": "game not on BestBook board",
 "routes": [{"market": "totals", "point": 36.5, "best": {
   "Over":  {"book": "hardrock", "american": -115, "decimal": 1.8696, "fee_adj_decimal": null},
   "Under": {"book": "hardrock", "american": -115, "decimal": 1.8696, "fee_adj_decimal": null}}}]}
```
**Maker-lane read path (`bbq best` on the same WASCHA moneyline):**
returned the identical best per side (bol +140 / novig −141 over
23–24 books) — the path the Dec 4 / Dec 6 reference reads will use
is live today.

## What remains unswitched, and why

- **Maker-lane quoting inputs** (MAK-01 ladder consensus, MAK-04):
  deliberately not rewired — quoting is gated to the Dec 4 / Dec 6
  reads. The BestBook read path for those reads exists and is
  verified above.
- **PR #387 wide-spread harness**: unmerged and not running; its
  ParlayAPI-based consensus anchor is part of its reviewed spec.
  Revisit if it merges.
- **NFL signal lane**: closed on the Gate A fail; switching a closed
  lane's witness would rewrite the evidence basis of a closed
  measurement.
- **Bayesratings witness feed**: venue-direct mids are its evidence
  definition under its ruling; observational only.
- **Frozen studies and the rebounds shadow**: by definition.

## Flags for the parent

1. **ParlayAPI capture hard-stops Nov 30 05:40Z** (fleet registry).
   After that, every ParlayAPI fallback above serves from the bank
   only — fine for routing history, not for a live fallback. Extending
   the capture is an owner/ops call (the owner is paying for it as
   filler).
2. **Exchange-inclusive panel changes the desk's blend anchor.**
   Including Kalshi's own repriced fair in the market anchor damps
   measured edge vs Kalshi (it feeds sizing, not the fire gate,
   which is model-prob vs ask). This follows the owner's adopted
   weights and the study's cross-family rule; if the parent wants
   the provisional-era sportsbooks-only anchor back, it is a
   one-line filter in `load_bestbook_panel` — but then the adopted
   exchange weights cannot take effect, which is the contradiction
   that produced defect 3.
3. **Executor replay reads only the live tape file**, not the rolled
   `.jsonl.gz` segments, so replays understate witness coverage for
   any window spanning a roll. Live shadow operation tails the file
   as it grows and is unaffected.
4. First production proof of the desk's source split
   (`witness_bestbook` vs `witness_bp_fallback` counts in the cycle
   log) lands with the Nov 30 probabilities (~13:02Z Nov 30).
