# Panel-Fair Service + Kalshi Shadow Quoter: Build Report

Built Nov 30, 2026, from Neon ruling RUL-20261129-bestbook-panel-maker-sequencing
(Q1 fair construction, Q2 quoting machinery). PAPER ONLY throughout: no
order-capable client is constructed anywhere in this lane, no credentials are
read, and nothing can be submitted to any venue.

Locations:
- Fair service: `~/workspace/beezy/panel-fair/panel_fair.py` (README.md beside it)
- Shadow quoter: `~/workspace/beezy/panel-fair/kalshi_shadow_quoter/quoter.py`,
  supervisor `run_kalshi_shadow.sh`, replay outputs in `replay_out/`
- Tests: `~/workspace/beezy/panel-fair/tests/` (28 tests, all passing)

## Part 1: The fair service

Implements the ruling's Provisional v1 Maker Fair exactly: power devig on
every two-way market (multiplicative never used), overround drops above 6.5%
pregame / 8.5% in-play, one-sided quotes dropped, per-venue self-exclusion,
weighted median aggregation, validity gates of at least 3 fresh non-self
Tier 1/2 books (age at most 30s pregame / 60s in-play, measured on each
price's own `since` clock) and cross-book dispersion at most 3.0c. API:
`fair(venue, event, market, as_of, phase)` returning prob, valid, reason,
books_used, dispersion_c, as_of, phase, n_fresh_books, plus a streaming
PanelState and a deterministic `replay_fairs()`. Venue logic is parameterized
(self-exclusion code sets per venue), so the future MAK-01 Arm B lane imports
it unmodified.

### Tier mapping (authoritative source: BestBook REST /v1/books, 27 books)

| Tier | Weight | Book codes |
|---|---|---|
| Tier 1 | 2.0 | kalshi (Kalshi), px (ProphetX), polymarket (Polymarket), pin (Pinnacle) |
| Tier 2 | 1.0 | fd (FanDuel), dk (DraftKings) |
| Excluded | 0.0 | mgm (BetMGM), brs (BetRivers), hr (Hard Rock), bally, parx, ub (Unibet), rebet, stake, b105 (Bet105), bov (Bovada), fan (Fanatics), tsb (theScore), bwy (Betway), onyx (Onyx), bol (BetOnline), fliff (Fliff), pb (PointsBet), s888 (888sport), dkp (DK Predictions, a different product from DraftKings sportsbook), novig, novigp |

Notes on the mapping:
- Circa and Bookmaker/CRIS are named Tier 1 in the ruling but do not appear on
  this feed under any code in the 27-book list; they contribute nothing until
  they appear. Caesars and ESPN Bet are named Tier 3 in the task spec and
  likewise do not appear on the feed.
- novig and novigp are exchanges by kind but are NOT in the ruling's named
  Tier 1 set; the standing rule (unlisted books default to EXCLUDED, never
  silently included) puts them in the excluded tier. For a Novig-venue fair,
  self-exclusion would remove Novig anyway. Flagged as an interpretation for
  the Dec 4 read.
- Unknown codes default to EXCLUDED.

### Protocol finding: `lines` entries are poll batches, not full states

Measured Nov 30: on a live moneyline, successive update `lines` entries for
the same line carried book sets oscillating 17, 8, 13 books within seconds,
books flickering in and out. That is a polling-cadence artifact, not books
suspending and un-suspending every second. PanelState therefore MERGES
(upserts) entry prices by (book, side); a price leaves only via
removed_prices, removed, or resync, and staleness rides on each price's own
`since`, which is the age model the ruling's freshness gates assume. The
witness and screener replace wholesale; that approximation holds while
entries are near-complete and loses books late in games and on far-future
lines. Cross-checked over the replay window (both live games, main lines,
298,941 fair evaluations to 04:30Z): merge vs wholesale differed on 2 lines in
125 evaluations (0.04%), every difference a fresh-book count of 1 vs 0 under
the same INVALID verdict. Zero fair decisions changed in this window; the fix
matters on nights where a third book flickers at the validity margin.

### Tests (28/28 passing on the final code)

- panel_fair: 21/21. Includes power-devig correctness; the ruled-band
  divergence demonstrated numerically (raw 0.25/0.80 at 5% overround:
  multiplicative YES 0.2381 vs power YES 0.2176, a 2.05c gap; raw 0.20/0.85:
  2.46c gap; at mid 0.50/0.55 the gap shrinks to 0.18c); tier coverage of
  every API book; self-exclusion proofs; stale/dispersed/too-few-books gate
  behavior; overround and one-sided drops; weighted-median-not-mean; replay
  determinism; and the merge-semantics regression test added with the fix.
- quoter: 7/7. Post offsets per rung, trade-through vs two-touch fills, fill
  grading math, toxic-drift pull below steam thresholds, anti-steam single
  tick plus cooldown, dark-feed pull and re-arm and repost, degradation
  widen then TTL pull.

## Part 2: Kalshi shadow quoter

Scope: NBA game lines (moneyline, spread, total, full period) on Kalshi,
quoting window from 4 hours before tip to 4 hours after start. Ticker
resolution imports the screener's Mapping.resolve_with_note unmodified;
totals resolve only where the half-point strike exists on Kalshi's ladder
(integer and alt lines are unresolvable by construction). Rungs are the
MAK-01 ladder's documented clean offsets (fair minus/plus 1c, 2c, 3c); the
ladder's Novig 0.005-grid pricing helper is not importable to Kalshi's 1c
grid, so the documented offsets are implemented directly. Full Q2 machinery:
toxic-edge hard cancel (buffer net of the Kalshi maker fee, thresholds 0.5c
pregame / 1.0c in-play, fair touch or cross cancels), anti-steam single-tick
and breadth pulls with 5s/10s cooldowns and repost only at dispersion at most
2.5c, reprice hysteresis 1.0c/1.5c with a 2.0s minimum replace interval per
side, dark-feed pulls (5s in-play / 15s pregame silence, re-arm after 10s of
live flow), and per-game degradation widening (+1c/+2c, 30s TTL) then pull.
Fill model (conservative by construction, bias toward understating fills):
one contract per side per posting; a fill requires the real Kalshi touch
from our own tapes to trade strictly through the quote, or to rest at the
quote price for two consecutive snapshots (queue position assumed last).
Every fill is graded: 60-second adverse selection, mark at market close, and
settlement from ESPN finals, P&L per contract net of the maker fee.

### Replay read (banked window Nov 30, 03:39:27Z to 05:10:00Z)

Inputs: 10,659 BestBook bank records; 59,439 Kalshi tape rows. Two games
live in the window (MIN at SAC, LAC at GSW). Two full passes produced
byte-identical log, fills, and summary files (determinism verified on the
final code).

- Markets registered: 1,694; without a resolvable Kalshi ticker: 1,568;
  resolvable: 126.
- Posts: 5,594 (spread 2,857; total 2,737; moneyline 0), all on MIN-SAC.
  Resting quote-seconds: totals 24,463, spreads 20,500, so the average quote
  rested about 8 seconds. In-play fairs at 1c rungs churn hard.
- Reprices: 746. Widens: 104. Dark-feed pull events: 2.
- Pulls by trigger (5,590 total): fair invalid, dispersion too wide 2,415;
  fair invalid, insufficient fresh books 1,324; toxic edge 863; anti-steam
  single tick 467; panel books below 2: 246; anti-steam breadth 172;
  degradation TTL expired 38; fair crossed 34; dark feed 31.
- LAC-GSW registered 316 markets and posted nothing: late in the 4th
  quarter its moneyline never had 3 fresh two-sided Tier 1/2 books (only
  FanDuel and DraftKings two-sided; ProphetX and Polymarket one-sided;
  Pinnacle never quoted that line). A coverage fact about the panel, not a
  quoter failure.
- Simulated fills: 4 (3 spread, 1 total, 0 moneyline).
  - The 3 spread fills are one market move filling all three rungs of the
    MIN minus-17 spread at the same snapshot (04:09:49Z, bids 71/70/69).
    Ladder arms are not independent samples. Adverse selection at 60s was
    +4.5c / +3.5c / +2.5c (the mid fell after each fill: we bought into a
    falling market), marks at close were minus 24c / 23c / 22c, yet MIN
    covered, so settlement P&L was +28.64c / +29.63c / +30.63c per contract
    (total +88.90c).
  - The total fill (ask 37c on the 215.5 total) had favorable 60s adverse
    selection (minus 2.0c), a +36.0c mark at close, and settled +36.59c
    (game went under).
  - Paper P&L for the window: +125.49c across 4 contracts. One game, one
    move, four contracts: this is machinery evidence, not edge evidence.
    The adverse-selection signature on the spread fills is the warning the
    ladder exists to measure.

### Pregame freshness finding (gate NOT loosened)

Measured Nov 30 about 06:20Z, roughly 18 hours before the Nov 30 slate
tips: all 7 moneylines (and every spread and total line) were INVALID with
insufficient fresh books. Tier 1/2 moneyline quote ages: Pinnacle median
491s (max 1,400s), FanDuel median 2,061s (max 9,166s), DraftKings median
2,389s (max 5,075s), against the ruled 30s pregame freshness limit;
ProphetX and Polymarket were not two-sided on those lines. Books refresh
pregame prices on a minutes-to-hours cadence this far out. Whether valid
pregame fairs exist inside the 4-hour quoting window as cadence tightens
is an open question for the Dec 4 read; the live shadow measures exactly
that, slate by slate.

### Live shadow: first behavior

Started Nov 30 06:16Z under the flock supervisor `run_kalshi_shadow.sh`
(deliberately NOT fleet-registered; the script header states PAPER ONLY).
Live-start line at 06:17:39Z: 0 markets registered (correct: registration
is window-gated and the first Nov 30 window opens 20:10Z), 59,439 Kalshi
tape rows preloaded, bank position advancing (4,896 records at start,
5,405 by 06:22Z), `quoter_state.json` persisting on a 10s cadence. It runs
until every tracked event is finished or the +30h bound (Dec 1 12:17Z),
covering the full Nov 30 slate. Outputs: `logs/quoter_<date>.jsonl`,
`logs/fills_<date>.jsonl`, `logs/summary_<date>.json`.

## Gaps between this shadow and a live Kalshi quoter

1. Arming and client: this lane constructs no order-capable client by
   design. A live quoter needs the executor's Kalshi client plumbing, the
   three-key lock pattern, and Luc's explicit go. None requested or given.
2. Empirical weights gate (ruling Q1): the weights here are provisional.
   Live money on MAK-03/MAK-04 requires 7 banked slates plus per-book Brier
   and lead-lag derivation, and the Dec 4 MAK-01 Arm B promotion read.
3. Rate limits: the shadow posted 5,594 quotes and pulled 5,590 in 91
   minutes on effectively one game. A live version at that cadence will
   meet Kalshi order rate limits (and this VM's known intermittent 403s on
   order POSTs); rung count, market count, and hysteresis need re-tuning
   against real limit responses before any live test.
4. Reconciliation: paper quote state is in-memory and deliberately not
   restored across restarts. A live quoter needs resting-order and
   position reconciliation against the venue, fill-to-quote matching, and
   a kill switch, none of which exist here.
5. Fill model bias: simulated fills assume queue-last and require
   trade-through or two consecutive touches. Real fill rates and adverse
   selection will differ (likely more fills, worse selection).
6. Coverage: totals resolve only where the half-point strike exists on
   Kalshi's ladder (145 of 1,620 panel total lines on the Nov 30 board);
   late-game moneylines often lack a third two-sided Tier 1/2 book, so
   moneyline quoting will be dark exactly when games get interesting,
   unless the Dec 4 read revisits the panel definition with data.
7. Pregame validity: under the ruled 30s freshness gate, pregame quoting
   may be mostly dark until books tighten near tip. The shadow's T-minus-4h
   behavior is the evidence base for any gate change; the gate was not
   loosened here.
