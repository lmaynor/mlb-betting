# Early-slate backfill: spreads, totals, and the full moneyline view
### Sunday Nov 29, 2026, early slate (12:00 PM CT kickoffs) — paper only, no orders

Combined view of all six early games from the recorded measurement tape:
the focus game BAL@HOU plus ATL@MIN, NO@CIN, NYG@IND, NYJ@MIA, TEN@JAC.
Moneyline signals for the five non-focus games were backfilled with the
same v1 logic and rules as the BAL@HOU worked test (written to
`signals.jsonl`, `backfill=true`); spread/total signals were produced
by the new v2 layer (`signal_runner_v2.py`, written to
`spread_total_signals.jsonl`, `backfill=true`) using the committed
model's margin and total distributions. BAL@HOU is the focus game and
is marked as such below.

## Signal counts by game, class, and market type (buys + sells)

| Game | ML EVENT | ML VALUE | Spread EVENT | Spread VALUE | Total EVENT | Total VALUE |
|---|---|---|---|---|---|---|
| BAL@HOU (focus) | 2 | 8 | 34 | 80 | 2 | 48 |
| ATL@MIN | 0 | 12 | 46 | 98 | 30 | 198 |
| NO@CIN | 0 | 12 | 40 | 166 | 10 | 58 |
| NYG@IND | 8 | 40 | 92 | 164 | 28 | 156 |
| NYJ@MIA | 0 | 4 | 24 | 48 | 50 | 80 |
| TEN@JAC | 0 | 4 | 2 | 54 | 20 | 112 |
| **Total** | **10** | **80** | **238** | **610** | **140** | **652** |

Counts are per market. A game has 2 moneyline tickers but roughly 44
spread/total tickers, and the near-the-money strikes on a ladder are
one economic view expressed across many contracts: when an event hits,
the whole ladder fires together. Read the spread/total counts as
"market-level fires," not independent bets. 105 of the 820 spread/
total buys fired in the first minute of the first quarter, which is
the kickoff signature of the model's pregame preview disagreeing with
the market price, not of in-game staleness.

## Closed paper P&L (cents per contract, summed over closed positions)

| Layer | EVENT closed | EVENT P&L | VALUE closed | VALUE P&L | All closed | All P&L |
|---|---|---|---|---|---|---|
| Moneyline | 4 | +36 | 40 | −57 | 44 | −21 |
| Spread | 119 | −187 | 305 | +358 | 424 | +171 |
| Total | 70 | −108 | 326 | −633 | 396 | −741 |
| **Combined** | | | | | **864** | **−591** |

Per game (all layers, summed): BAL@HOU +154 (moneyline +112 of it,
counting both mirror tickers; +56 counting the view once), TEN@JAC
+305, NO@CIN +572, NYG@IND −278, NYJ@MIA −565, ATL@MIN −779. The
per-game split tracks the preview, not the market's speed: the games
where the model's pregame preview sat far from the market (TEN@JAC,
ATL@MIN) produced the biggest wins and the biggest losses alike.

## The five biggest gaps (spread/total buys)

1. **+50.6c, NYG@IND spread, VALUE** — 2:35 PM CT, Q4 10:06, NYG 20 @
   IND 30. Bought IND to win by 4+ at 31c against a model fair of 82c.
   Indianapolis then collapsed and lost 34–30; the size of this gap is
   a model-vs-game disagreement, not a stale quote.
2. **+39.8c, ATL@MIN total, EVENT** — 12:04 PM CT, on the opening
   kickoff: Myles Price's 99-yard return touchdown. Bought over 54.5
   at 28c, fair 68c, graded at the book 2.7s after our feed printed
   the score. The totals ladder had not moved.
3. **+39.6c, TEN@JAC spread, VALUE** — 12:04 PM CT, Q1 14:55, 0–0.
   Bought Tennessee to win by 2+ at 11c against a 51c fair: the
   preview had Tennessee near a coin flip in a game the market priced
   as a Jacksonville rout. Tennessee won 37–20.
4. **+38.1c, ATL@MIN total, EVENT** — same kickoff-return touchdown,
   the over 57.5 rung of the same ladder at 21c, fair 59c.
5. **+38.1c, TEN@JAC spread, VALUE** — 12:16 PM CT, Q1 8:23, TEN 6 @
   JAC 0. Bought Tennessee to win by 10+ at 6c, fair 44c, still the
   same standing preview disagreement working its way up the ladder.

For scale, the biggest moneyline gap of the slate was also a kickoff
preview disagreement: Tennessee's moneyline at 13c against a 58c fair
(+44.9c) at Q1 15:00.

## Honest read: is spread/total staleness bigger than moneyline staleness?

**The windows are wider and far more numerous; on this slate they did
not pay better.** By the EVENT class, which is the clean staleness
measure (fire within seconds of a verified score or turnover, graded
at the executable book 2.7s after our feed prints the event):

- Moneyline: 6 EVENT buys across six games, median gap 8.5c, max
  12.7c (the Flowers touchdown in the focus game).
- Spreads: 119 EVENT buys, median gap 10.8c, max 36.2c.
- Totals: 70 EVENT buys, median gap 8.4c, max 39.8c.

Kalshi reprices its alt ladders more slowly and less completely than
its moneylines after scores: whole rungs sat untouched through events
that moved the moneyline, and the biggest single stale print of the
day was on a total (the kickoff-return touchdown). But the EVENT
class still lost paper money on both ladders (−187c spreads, −108c
totals, per contract summed), because positions mostly exited on
convergence (763 of 820 spread/total exits) and the model's own
post-event fairs repeatedly overshot where prices actually settled.
The staleness is real; converting it needs the model's event-state
fairs to be right, and on totals they were the weakest part of the
day (−741c all-in, the only layer negative in both classes).
Six games is one slate: this grades the mechanics and the model's
current calibration, not a final verdict on the ladders.

## Rule change made mid-slate (owner's direction)

At 2:57 PM CT the owner set a new entry rule in the live moneyline
runner: **no new entries in the final 5:00 of regulation**
(`ENTRY_CUTOFF_SEC = 300`), because a position opened that late can
only ride to settlement. The identical guard was applied to the v2
spread/total layer's entry path before it followed any live game,
using the same seconds-remaining source as its fairs; exits are
unaffected. The guard is active inside these backfills as well (it
blocked one moneyline entry in NO@CIN, logged by the v1 code path).

## Method notes and caveats

- **Eligibility.** Only strikes near the game at signal time could
  fire: a spread strike whose home-margin threshold sat within 6
  points of the current live margin or of the model's live projected
  final margin, and a total strike within 6 points of the current
  live total or the projected final total. Deep alt strikes were
  excluded by design.
- **Depth.** Every early-slate spread/total signal carries
  `depth_proxy=true`: no orderbook capture existed for these markets
  in the early window, so depth is the snapshot touch size valued at
  the trade price (median proxy depth at EVENT touches ≈ $800).
  Grading must keep proxy depth separate from real book depth. The
  auxiliary books capture built for this extension went live at
  2:08 PM CT, before the late slate, and the v2 layer is now
  following NE@LAC, WSH@ARI, SEA@SF, and LV@CLE live with real
  top-5 book depth for spreads and totals.
- **Tape gaps.** The tape has two holes: 10:46–11:57 AM CT (pregame
  only; no in-play data lost) and roughly 2:33–2:35 PM CT, when a VM
  reboot stopped all capture for about two minutes in the fourth
  quarter of the early games. Signals cannot fire on tape that does
  not exist; plays inside the reboot window are simply absent.
- **Overtime.** BAL@HOU went to overtime (HOU 26, BAL 23 final). The
  model prices regulation only, so no new fairs or entries were
  produced in overtime; open positions rode to settlement.
- **Event sources.** As in the moneyline layer, fourth-down swings
  and explosive plays have no source on this tape and cannot fire;
  verified events are touchdowns, field goals, safeties, and
  turnovers only.
- **Preview disagreement.** The dominant money in both directions
  came from VALUE positions opened on the pregame preview's standing
  disagreement with the market (Tennessee and Atlanta/Minnesota
  most of all). Those are model-risk trades, not staleness, and they
  are why the per-game P&L swings are so wide. The preview-vs-market
  calibration check across all ten of today's games belongs with
  tonight's Gate A grading.

## Files and processes

- v2 layer: `signal_runner_v2.py`; signals: `spread_total_signals.jsonl`;
  state: `v2_state.json` (all in `~/workspace/beezy/live-sniper-signals/`).
- Moneyline backfill driver for the five games: `ml_backfill_other_games.py`
  (isolated state `ml_backfill_state.json`; the live v1 runner's state
  was never touched).
- Auxiliary books capture: `aux_books_poller.py` under
  `run_aux_books.sh`, writing `spread_total_books.jsonl`
  (86 near-the-money spread/total tickers across the four late games,
  ~15s cadence, top-5 levels). Live since 2:08 PM CT.
- v2 live follow: `run_v2_follow.sh`, running since 3:25 PM CT for
  NE@LAC, WSH@ARI, SEA@SF, LV@CLE, carrying the 20 NE@LAC positions
  the backfill pass opened.
