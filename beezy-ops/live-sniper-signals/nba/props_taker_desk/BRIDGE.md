# Same-Day Probability Bridge: BRIDGE.md

Built Nov 30, 2026. Shadow only. No orders, no account calls, nothing
about the frozen model, the shadow, or the desk's decision rule was
modified.

## What this is

The rebounds desk could not trade its own selections because the
validated model's probabilities for a slate only exist the morning
after its games: the desk's provider reads the BettingPros daily
panel file, which lands in GCS at about 13:02Z on D+1. The bridge
computes the same probabilities before tip on game day. It swaps
exactly one input, the panel source, and reuses everything else: the
desk's own provider machinery (`probabilities.build_panel`), the
identical feature construction, the open-consensus features, and the
frozen STACK+E artifact. Two substitutions, both forced by pregame
reality and both disclosed here:

1. **Panel source.** Instead of the daily file, the bridge
   synthesizes the identical raw-panel shape from the live
   BettingPros feed (below), accumulated across the day.
2. **Game identity.** The validated machinery matches BettingPros
   events to ESPN game_ids from boxscores, which cannot exist before
   tip. The bridge pre-seeds its own bridge-local game_matches state
   using the machinery's own matcher
   (`_match_games_by_date_teams`) against the hoopR schedules asset
   instead of boxscores. ESPN game_ids are the same id space in both
   assets. The bridge's crosswalk and injury state live under
   `bridge/`; the desk's and shadow's state files are never written.

## The source, honestly

The best same-day BettingPros access in our stack is the live crawl
banked at `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_live/nba/latest.json`
(Odds-API shape, `source="bettingpros"`). Findings from inspection on
Nov 30, 2026:

- It is a rolling window file (about 40 events, Nov 29 to Dec 6 at
  inspection), republished in place. **There is no intraday archive**:
  only `latest.json` exists under `Odds/bettingpros_live/nba/`, so
  the bridge polls it every 60 seconds and accumulates its own
  snapshot history (`bridge/snapshots/`, `bridge/quote_history.json`).
  At build time the file carried `fetched_at` 2026-11-30T04:17:13Z;
  the bridge banks every republication from 04:36Z onward.
- Quotes carry **no per-quote timestamps** (one top-level
  `newest_quote_update` only). The finest honest clock is each
  snapshot's `fetched_at`, and that is what the bridge records as a
  quote's observation time and last-change time.
- Coverage is **six books**: FanDuel, DraftKings, Fanatics, Hard
  Rock, Novig, ProphetX (all reference books). The daily file's
  panels carry about 21 books. On Nov 27, the feed's books accounted
  for roughly 58% of recorded opening quotes; Caesars, BetRivers,
  theScore Bet, Underdog and PrizePicks opens never appear in the
  feed. So on a large share of player-games the bridge's first-seen
  opening quote will be a different book's quote than the one the
  daily file records as the open, and the open-consensus peer set is
  thinner. That gap is real, it is not fixable from this stack, and
  it is exactly what the admission test below measures.
- Only `player_rebounds` is bridged (the frozen model's family).
  Player identity resolves through the existing crosswalk's
  BettingPros names; at build time every priced player resolved
  (0 unresolved).

## Synthesis rules (feed to daily-file shape)

- **Open rows** (one per player-side, `is_open=True`): the opening
  line is the line of the first complete two-sided quote (same book,
  same line, both sides) observed for the player in accumulated
  snapshots. The open over row is the earliest observed over quote at
  that line (its book, odds, snapshot time); same for under. This
  mirrors the daily file's one attributed opening quote per
  player-side.
- **Non-open rows** (one per player, book, side): the latest observed
  quote as of computation time, with `updated` set to the snapshot
  time at which that (line, odds) value first appeared, mirroring
  the daily file's close rows whose `updated` is the book's last
  update.
- **Point-in-time discipline**: synthesis for an event uses only
  observations with `fetched_at` strictly before the event's
  commence time, and a probability row is banked only if its
  computation finished before that game's tip. Every banked row
  carries `source="bridge"`, `computed_utc`, `tip_utc`, and
  `snapshot_watermark_utc` (the newest snapshot the computation
  used). Nothing is backfilled after tip.

## Banking proof (Nov 30 slate, at build time)

First computations ran 2026-11-30T04:42Z and 04:43Z against the
04:17Z snapshot, banking 19 player-games for the two events priced
that early (WAS@CHA, tip 2026-12-01T00:00Z; OKC@BKN, tip
2026-12-01T00:30Z), each row stamped `computed_utc` about 19.3 hours
before its `tip_utc`. The other five Nov 30 games had no prop quotes
in the feed yet at build time; books post them progressively and the
daemon (fleet entry `nba-props-bridge`, supervisor
`run_bridge.sh`, hard stop 2026-12-02T06:00Z) recomputes on every new
snapshot, at most every 10 minutes per slate, through each game's
tip. The admission test consumes, per player-game, the last
computation strictly before that game's tip. Banked rows:
`bridge/banked/bridge_probabilities_<date>.jsonl`.

## Admission standard (stated before any test ran)

Bridge probabilities vs the validated path's probabilities for the
same slate, compared row-for-row (bridge side: last pre-tip
computation per player-game; validated side: the desk provider on
the true daily panel). Strike probabilities for both sides are
computed with the desk's own repricer
(`desk_core.p_over_at_strike`), so the test measures the bridge's
inputs, not two repricers.

- **PASS**: evaluated player-game sets identical AND no open_line
  mismatches on shared rows AND max |Δp_over| ≤ 0.001 over every
  shared player-game × every Kalshi strike the desk banked pregame
  for that player-game AND max |Δp_glm| ≤ 0.001.
- **MARGINAL**: sets identical AND max strike |Δp_over| ≤ 0.005.
- **FAIL**: anything else. Missing and extra rows are always
  enumerated by name.

Runs are scheduled: Nov 30 slate on Dec 1 at 13:25Z (cron
`nba-props-bridge-admission-nov30`), Dec 1 slate on Dec 2 at 13:25Z
(cron `nba-props-bridge-admission-dec01`). Verdicts land in
`bridge/admission_<date>.json` and are appended below.

## Capacity (pregame KXNBAREB depth at the touch)

Method: from the desk's banked books (`props_taker_books.jsonl`),
per market take the last book strictly before the game's tip (ESPN
scoreboard tip times) and read depth at the touch with the desk's
own `book_touch` semantics (depth at the YES ask = dollars resting
at the best NO bid; depth at the NO ask = dollars at the best YES
bid). Canary capacity per market is min($10, touch depth); the slate
figure sums that across markets, so it is the dollars a slate
absorbs at ≤ $10 per market without walking the book.

Early read, Nov 30 slate as of 2026-11-30T04:45Z (only 2 of 7 games
had markets banked yet, 57 markets; these numbers move as the desk
keeps banking and are recomputed in full by the admission runs):

- Max-side touch depth: median $25, p25 $19.
- Depth at YES ask: median $15, p25 $1. Depth at NO ask: median
  $25, p25 $12.
- Canary capacity: **$526** max-side ($379 YES side, $474 NO side)
  across just those 57 markets, no zero-depth markets.

Final per-slate capacity lands in `bridge/capacity_<date>.json`
with each admission run.

## Admission results

(Appended by the scheduled admission runs, Dec 1 and Dec 2.)

## If admitted: remaining steps to a tradeable canary

None of these steps were taken by this build. All are owner-gated.

1. **Owner go.** Luc's explicit direction to trade the desk's
   selections live. The bridge's admission alone authorizes nothing.
2. **Desk wiring.** Point the desk's probability source at the
   bridge's banked rows for same-day slates (today the desk only
   reads its morning-after provider output). A desk code change,
   owner-approved, shadow-verified first.
3. **Prop order path.** The desk is shadow-only: it has no live
   order path for KXNBAREB. The Nov 29 NBA executor covers game
   lines, not props. A prop taker path (place/cancel/status on
   KXNBAREB markets, the desk's caps and halts enforced) must be
   built and dark-tested before any canary.
4. **Arming.** Production keys via the secure flow and deliberate
   production enablement, per the own-account pattern (the AUT
   subscriber gates do not bind Luc's own-account trading).
5. **Canary shape.** Size off the measured capacity (≤ $10 per
   market at the touch, per the capacity read above), the desk's
   existing gates unchanged (net edge ≥ +2.5pp after the exact taker
   fee, quarter Kelly on the blended probability, $50 group / $250
   day paper caps becoming the live caps only at the owner's word).

## Files

- `bridge.py` (accumulator + synthesizer + compute), `run_bridge.sh`
  (flock supervisor), `bridge/` (snapshots, quote history, banked
  rows, panels, log; fleet entry `nba-props-bridge`).
- `admission_test.py` (admission comparison + capacity), outputs in
  `bridge/admission_<date>.json`, `bridge/capacity_<date>.json`.
