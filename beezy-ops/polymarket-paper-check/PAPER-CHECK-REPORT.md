# OPS-43 — Polymarket US taker paper check: would we have made money?

Built Dec 2, 2026 (owner order Dec 2, ~23:25 CT). Paper only: no orders, no
account actions. Code: `run_check.py` in this folder; machine output:
`results.json`; inputs copied under `data/`.

## Headline

The check cannot be run, and the reason is structural, not a near miss.
Polymarket US, over the whole recorded window, listed no NBA player props
at all. Our own models, over the same window, produced probabilities only
for NBA player props. The two sets never touch: not one bet was ever
constructible, so there is no profit or loss to report. The P&L is not
zero, it is undefined. Anyone claiming paper evidence of profit on
Polymarket today still has nothing behind the claim, and now we know
exactly why and what would have to change.

## Inventory (verified on disk and in the bucket, Dec 2, 2026)

### 1. The Polymarket US tape

- Location: `gs://concrete-crow-445205-m4-mlb-data/quoter-tapes/polymarket-us/`,
  written by the recorder on the kalshi-quoter-1 box (watchdog added Dec 1).
  Two files: `polymarket_us_books.jsonl` (672 MB of best-bid/offer snapshots)
  and `polymarket_us_market_meta.jsonl` (195,826 rows, copied to `data/`).
- Window: Dec 1, 2026 04:15 UTC to Dec 3, 2026 04:25 UTC at copy time, and
  still recording.
- Books fields: timestamp, slug, event id, league, market type, scheduled
  tip, teams, bid/ask, shares and depth at the touch, last trade, open
  interest, market state, strike. A clean taker-grade price source.
- Market coverage, from the meta file. Market kinds are exactly two:
  futures (123,050 meta rows) and game (72,776). Player-prop meta rows:
  zero, in every league. NBA coverage is 27 distinct games (starts
  Dec 1 to Dec 6) in three markets only: moneyline
  (`basketball_team_full_game_winner`, 909 meta rows), spreads
  (`basketball_team_full_game_spread`, 5,181), totals
  (`basketball_team_full_game_total`, 3,231), plus NBA futures. The tape
  also carries CBB (269 games), NHL (41 games), and NFL (2 games), all
  game lines and futures only.

### 2. ParlayAPI banked odds (does not close the gap)

- Location: `gs://concrete-crow-445205-m4-mlb-data/OddsAccum/basketball_nba/`,
  written by the repo's ParlayAPI accumulator (raw payloads under `raw/{date}/`,
  flattened best-book rows beside them), several snapshots daily including
  Dec 1 and Dec 2, 2026.
- It carries exactly the player props the PMUS tape lacks: player points,
  rebounds, assists, threes, alternate lines, and PRA combos.
- But its bookmaker set, verified from the raw Dec 1 and Dec 2 payloads
  (copied to `data/`), is 16 sportsbooks and DFS apps: bet365, betmgm,
  betrivers, caesars, draftkings, fanatics, fanduel, hardrock, parx,
  sleeper, underdog, bovada, fliff, novig, prophetx, thescore_bet.
  Polymarket is not among them. ParlayAPI has the props but not the venue;
  the PMUS tape has the venue but not the props. Neither bridges the other.

### 3. Our own probabilities (the only eligible probability source)

Per doctrine, probabilities come from our models only; the market is the
price and the witness, never the probability source.

- NBA rebounds, MOD-REB-v2: canary live-model rows for the Dec 1 slate
  (79 player-game rows, prob_source=live_model) and the Dec 2 slate (157);
  bridge validated rows for Dec 1 (118 player-games); desk validated rows
  for Nov 27 (153) and Nov 28 (75), which predate the tape.
- NBA points, assists, threes, MOD-AST/3PM-v2: tweet-drafter causal rows
  for the Dec 2 slate (816 rows, features through Nov 28).
- Total player-prop probability rows inventoried: 1,398. Every one is a
  player prop. 
- NBA game lines: no own-model probability rows exist for the window. The
  only game-line probability machinery on disk (the OPS-25/26 game-line
  canaries) prices off the BestBook market panel, which is the market
  itself and is excluded as a probability source by doctrine. The NBA
  game-line paper shadow does not open until Dec 5 to 9.
- CBB game lines: model rows exist but are historical grading frames
  ending Apr 6, 2026 (MOD-27, family killed Dec 2). No forward rows.
- NHL game lines: MOD-NHL-GL-v1 was killed in the fleet backtest
  (OPS-39); no forward Dec 1 to 2 rows exist.

### 4. Outcomes and fees (recorded for the frame; neither binds)

- Outcomes would settle from trunk player_game rows (banked through
  Dec 1). Moot: there are no fires to settle.
- PMUS taker fee, from our own venue docs (`~/workspace/polymarket-us/venue/BUILD-REPORT.md`,
  read Nov 30 from docs.polymarket.us/fees): fee = 0.0695 x contracts x
  p x (1-p) for API traders, flat, no volume minimum. Any future run of
  this check nets this fee; it is never silently zero.

## The frame (as specified, ready to run the day a join exists)

Join model probabilities to Polymarket prices on the same game and
market, at the last recorded touch before scheduled tip. Blend the model
probability with the market price heavily to the market (the family's
standing blend where one exists). Fire when the recorded ask pays more
than the blend, net of the fee above. Flat $10 per fire as the headline
size. Settle every fire against outcomes and report fires, hit rate,
gross and net P&L, ROI, and the per-family split.

## The numbers

| Side of the join | What exists | Count |
|---|---|---|
| Our player-prop probabilities | rebounds, points, assists, threes rows | 1,398 rows |
| Polymarket player-prop prices | none listed in the window | 0 |
| Polymarket game-line prices | 27 NBA games, ML/spread/total, plus CBB/NHL/NFL | 339 distinct games |
| Our game-line probabilities (own model) | none | 0 rows |
| Joinable pairs | | 0 |
| Fires | | 0 |
| Gross P&L / net P&L / ROI | | not applicable |

## What would unblock a real check

Either side moving makes this check runnable within a day:

1. Polymarket US listing NBA player props (or the recorder's catalog
   gaining them). The probability side already exists and is banked daily.
2. Our own NBA game-line model producing probability rows. The Dec 5 to 9
   game-line paper shadow is the scheduled source; the moment it emits
   rows, this same frame runs against the 27 NBA games already on tape
   and every game the recorder banks from here.

Until one of those happens, the honest status of Polymarket US as a
taker venue for our stack is: priced, recorded, and untestable, because
the venue and our models do not yet share a single market.
