# LVCLE backfill — Raiders @ Browns, SNF Nov 29, 2026 (final: LV 16 @ CLE 13)

Reconstructed measurement, not live production. The live signal layer
never priced this game from kickoff (01:20Z) until 03:16:30Z: the
measurement poller died ~00:49Z with no watchdog and took both runners'
inputs with it. The repair lane relaunched everything at 03:16:30Z and
the live layer produced real signals from 03:16:50Z to the final
(28 moneyline + 164 spread/total rows, `backfill: false`, in the live
files). **This backfill covers kickoff -> 03:16:30Z only.** The seam
needs care: at relaunch the poller re-printed the game's four earlier
scoring plays stamped 03:16:26.992Z, and the live layer graded those
re-prints at re-print time. This backfill grades the same four plays
at their true ESPN wallclock times. The two layers' EVENT rows for
these plays are the same plays seen two ways; do not sum them as
independent observations.

## How the replay was built

- **Preview: built.** The committed `previews_today` pipeline prices
  LV@CLE at wp_home = 0.4675 (Cleveland a near coin flip) against a
  market that closed CLE -6.5. Same preview the live layer built at
  relaunch; the failure was never the preview, it was the dead feed.
- **Play-by-play: reconstructed from ESPN's post-game summary**
  (gid 401873086, the same source the poller consumes). Every play
  carries an ESPN `wallclock`; the builder (`lvcle_backfill_build.py`)
  re-derived the exact rows the poller would have written (one
  scoreboard row per play, scoring rows from `scoringPlays`,
  turnover candidates by the poller's own hint rule) into
  `lvcle_reconstructed_tape.jsonl`: 109 plays, 01:23:42Z -> 03:14:15Z.
  Rebuilt after the final whistle from the post-game summary: byte
  identical to the in-game build.
- **Verified events in the window: 4, all scoring.** CLE FG Q2 4:50
  (02:22:28Z, 3-0), LV FG Q2 1:08 (02:33:05Z, 3-3), CLE TD Q2 0:04
  (02:45:40Z, 10-3), LV TD Q3 13:21 (03:06:29Z, 10-10). The two
  turnover candidates are kickoff returns whose text contains
  "fumble"; neither is a verified turnover under the runner's rule,
  exactly as the live tape's re-print also showed.
- **Logic: the runners' own, unmodified** (`signal_runner.py`,
  `signal_runner_v2.py` imported read-only), isolated state files,
  output to new files only. Live files were never written.

## Moneyline: zero signals, and that is provable, not a replay failure

The measurement tape's Kalshi moneyline snapshots and books have a
hole 00:49Z -> 03:16Z covering the entire window (the poller died
before kickoff). The sniper dir's own book tapes carry no Kalshi
moneyline rows (the aux tape is spread/total only; the Novig and
ProphetX tapes are other venues and were not substituted). So no
executable moneyline touch exists at any in-game timestamp in the
window. The v1 replay registered all 4 verified events and graded
**0** of them; no VALUE check could ever evaluate. Per the standing
rule, each play is marked **ungradeable (no book coverage)**, not
substituted: CLE FG 02:22:28Z, LV FG 02:33:05Z, CLE TD 02:45:40Z,
LV TD 03:06:29Z. `signals_backfill_LVCLE.jsonl` therefore holds
**0 rows**. The moneyline staleness question for Q1-Q3 of this game
is permanently unanswerable from recorded data.

## Spread/total: 43 reconstructed signals

The aux book tape (`spread_total_books.jsonl`) is intact all game, so
the v2 replay ran in full: touches are top-of-book derived from those
real books (best yes bid / best no bid), depth is graded from the
same real books (`depth_proxy=false`), state and events from the
reconstructed ESPN tape. Coverage: 26 of the 44 discovered tickers
(the aux poller's near-the-money set); 18,717 book rows in the
window; the 4 events produced 56 ticker-level gradings.

| Market | Class | Buys | Sells | Closed P&L (c/contract) |
|---|---|---|---|---|
| Spread | EVENT | 7 | 2 | +1.0 |
| Spread | VALUE | 15 | 10 | -23.0 |
| Total | EVENT | 0 | 0 | - |
| Total | VALUE | 9 | 0 | - (all open at seam) |
| **Total** | | **31** | **12** | **-22.0** |

19 positions were still open at the seam and are left open in this
file; the live layer owns the game from 03:16:30Z, so no settlement
was fabricated for them here.

The EVENT rows are the clean staleness evidence. The tying LV
touchdown (Q3 13:21, printed 03:06:29Z) fired five spread buys at
03:06:38Z, graded on fresh prints 9 seconds after the play: buy NO on
CLE by 4/5/6 at gaps of +19.3c / +17.3c / +19.1c and buy YES on LV by
2/3 at +15.5c / +11.2c. The Cleveland spread ladder had not repriced
the tying score. The first CLE field goal (02:22:28Z) fired two buys
at +13.4c and +8.8c; the middle two events graded with no buy (books
had moved or gaps were under the fee + 1c bar). The VALUE rows are
the other animal, as on the early slate: a kickoff cluster at
01:24:11-43Z (totals over 40/41/42 and CLE spread NO at gaps of
+22c to +25c) is the preview's standing disagreement with the market
(CLE 46.75% vs -6.5), not staleness, and the VALUE closes in the
window lost 23c per contract summed. Grade the classes separately.

## ParlayAPI: pregame live, spreads/totals recovered, moneyline gone

- **Live capture** (`parlay_odds.jsonl`): 3,034 rows, 15 books,
  00:48:43Z -> 01:24:43Z, ending ~5 minutes after kickoff when the
  event left their odds board (verified directly by the repair lane:
  the API returns 0 events for it now).
- **Historical endpoint** (`/v1/historical/sports/.../odds`, docs
  checked): pregame only by design. A date returns per-book opening
  and closing lines; a timestamp returns hourly *pre-game* moneyline
  snapshots. It holds no in-play odds at any cadence, so it cannot
  fill 01:24Z -> final. Not purchased (the live capture already holds
  richer pregame data than its open/close rows).
- **Line-movement endpoint** (`/v1/sports/.../line-movement`, 2
  credits/call): the one working recovery path. Six calls, **12
  credits total** (cap was 30), all logged to `parlay_usage.jsonl`.
  It reads a live table of price-change series per (book, market,
  line); series need >= 2 snapshots, so a book that never moved a
  price is invisible. Merged untruncated pulls (hours=3) with the
  first look (hours=8, truncated) and converted to the live
  capture's schema in `parlay_odds_backfill_LVCLE.jsonl`, every row
  `backfill: true`: **9,476 rows, 01:24:44.983Z -> 04:22:01.213Z**,
  spreads 3,641 + totals 5,835, median within-series cadence ~51-60s
  (the live capture polled 60s). The first recovered snapshot lands
  one second after the live capture's last row; the books side of
  the gap is, for spreads and totals, effectively seamless.
- **Moneyline (h2h): zero series in both lookback windows.** No
  ParlayAPI product recovers in-play moneyline for this event. The
  in-play moneyline book side is **permanently missing**; the
  post-game gap analysis can only be run for spreads and totals.
- **Book coverage in the recovered window: 9 of the live capture's
  15 books** (betmgm, betrivers, bovada, draftkings, fanduel, novig,
  parx, prophetx, plus betrivers_ca totals-only). Bet365, BetOnline,
  Caesars, Fanatics, Fliff, Hard Rock and Polymarket have no
  in-window series (pregame-only series, single-snapshot drops, or
  no in-play feed into that table).
- Spreads side mapping: the series' `over_price` is the home team's
  price at the series line and `under_price` the away team's at the
  negated line, grounded against the live capture's own pregame
  rows at matching books/lines (e.g. DraftKings/BetMGM/Bovada -6.5
  over ~ -105 vs their CLE -6.5 prices). Rows carry team names as
  outcomes on that basis; totals are plain Over/Under.

## Coverage map and join keys for the gap analysis

Join keys: Kalshi side by market ticker + epoch `t`; books side by
(`book`, `market`, `outcome`, `point`) + epoch `t`; the game by
`kalshi_event = KXNFLGAME-26NOV29LVCLE` /
`event_id = e597e091561bcddff13b9fe2929bd3a7` /
`canonical_event_id = 023f0fdd0e80d0f5`; plays by ESPN `play_id`
(gid 401873086) at ESPN `wallclock`.

| Source | Range (UTC) | In the backfill window (01:20Z -> 03:16:30Z) |
|---|---|---|
| Kalshi ML snapshots/books (measurement) | pregame -> 00:48Z, hole, 03:16:26Z -> final | **nothing** |
| Kalshi spread/total books (aux, sniper dir) | 20:07:44Z -> final; gaps 22:44->00:46Z (pregame), 01:25->01:41Z (reboot, scoreless Q1) | 18,717 rows, 26 tickers |
| ESPN events/scoreboard (recorded tape) | pregame, re-print dump 03:16:26.992Z, live after | nothing recorded |
| ESPN PBP (reconstructed, this backfill) | plays 01:23:42Z -> 03:14:15Z | 109 plays, 4 verified events |
| ParlayAPI odds (live capture) | 00:48:43Z -> 01:24:43Z | pregame + first ~4 min |
| ParlayAPI line movement (this backfill) | 01:24:44.983Z -> 04:22:01.213Z | spreads + totals only; **no h2h at any time** |
| Backfill signals, moneyline | window 01:20Z -> 03:16:30Z | 0 rows (all events ungradeable) |
| Backfill signals, spread/total | rows 01:24:11Z -> 03:06:38Z | 43 rows, 19 open at seam |
| Live signals (`backfill: false`) | 03:16:50Z -> final | ML 28 rows, spread/total 164 rows |

## Caveats

1. Spread/total touches are derived top-of-book from the aux books,
   not the snapshot poller's prints; the grading logic, gates and
   bars are the runner's own, and depth is from the real books.
2. Game state advances at play cadence (the poller would have
   printed a running clock every ~15s); between plays the replay's
   clock is the last play's, so fairs carry at most one play of
   clock staleness.
3. No injury-blob rows exist before the seam (the summary's injury
   section is a snapshot, not a series), so the replay's injury
   guard never froze. If a tracked starter was hurt in Q1-Q3, live
   would have frozen and the replay would not have; the recorded
   post-seam blobs showed no tracked-starter status change all game
   (the BALHOU-style check), so the practical risk is low, not zero.
4. The aux tape's 01:25-01:41Z reboot gap sits inside Q1: no scoring
   play falls in it, but VALUE sustain timing spanning the gap is
   approximate.
5. Line-movement series drop books that never moved a price and
   carry no book `last_update` stamps; snapshot times are the
   observation times. Exchange rows (Novig, ProphetX) can show
   both-sides-negative or extreme stale quotes; they are reproduced
   verbatim, not cleaned.

## Files

- `signals_backfill_LVCLE.jsonl` — moneyline backfill, 0 rows.
- `spread_total_signals_backfill_LVCLE.jsonl` — 43 rows, all
  `backfill: true`.
- `parlay_odds_backfill_LVCLE.jsonl` — 9,476 rows, all
  `backfill: true`, `backfill_source: parlayapi_line_movement`.
- `lvcle_reconstructed_tape.jsonl` + `lvcle_espn_summary.json` —
  replay inputs and their source.
- `lvcle_backfill.py`, `lvcle_backfill_v2.py`,
  `lvcle_backfill_build.py` — drivers (isolated states
  `lvcle_backfill_state.json`, `v2_backfill_state_LVCLE.json`).
- Probe spend: 12 ParlayAPI credits, logged in
  `live-odds-measurement/parlay_usage.jsonl`.
