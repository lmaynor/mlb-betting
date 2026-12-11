# Gambly Best-Price Routing — Integration

Built Nov 30, 2026 (Nov 29 night CT). Neon ruling
RUL-20261129-bestbook-panel-maker-sequencing, Rank 1: wire the
BestBook best-price routing into Luc's recreational bet flow.
Expected Month-1 impact per the ruling: +$50 to +$200/mo of
line-shop value on Luc's existing rec handle, counted toward the
mission hurdle as logged recreational P&L improvement. The log
below is the evidence that counting stands on.

## Where the seam was: there isn't one

Stated plainly: **no code seam exists where a recreational bet or
slip is composed or priced for Luc.** Evidence from a full search
of `~/workspace/mlb-betting-combined` and `~/workspace/beezy`:

- The string "gambly" appears in **zero** front-end or
  bet-composing code. In the combined repo it appears only in the
  discord-bot and alert/ledger code (bet *reporting*), and in beezy
  only in planning memos, rulings, and this lane's own docs. The
  May 2026 SGP briefs that discuss a Gambly import live in old
  worktrees (`dec-*-wt/docs/`) and were never built into a surface.
- The site's execution surface, beezy-vip `/edge`, is a prop-pick
  research page. Its "slip" is a localStorage tracker of bets Luc
  has **already taken elsewhere** ("N bets tracked", stakes he keys
  in himself, `app/edge/edge-client.tsx`). Nothing is priced for
  placement there, no book is linked, and its picks are player
  props, which the game-line route path does not cover.
- The site's `odds-board` API is a proxy to an external
  BETTING_API_URL service for the subscriber research board — not
  Luc's bet composition.

Conclusion: Luc composes recreational bets by hand, outside our
code. Per the lane brief's own branch for exactly this case, the
integration is a **fast bet-time lookup placed where he already
works** — the agent tooling folder next to `bbq` — plus the
routing log. Nothing in the site was changed.

## What was built (2 new files, nothing else modified)

### `bestbook-eval/gambly_bet.py` (new)
The bet-time lookup. One call prices one specific bet (game,
market, side) two ways and logs both:

- **Best price**: fee-adjusted best per side across the BestBook
  panel, using the verified read path's own primitives
  (`bestbook_query.BoardState` + `best_per_side` — the same state
  and ranking `gambly_route.py`/`bbq` serve). Fee-adjusted decimal
  = decimal × (1 − fee) on fee-carrying exchange prices.
- **Default-book price**: the same side of the same line at Luc's
  default book (`--book`, or `$GAMBLY_DEFAULT_BOOK`). Never
  assumed silently: with neither set, the lookup still serves the
  best price and logs the row with `default_*` null.
- **Fallback**: when BestBook cannot serve (stream dark >1800s,
  game off the board), the comparison is built from the ParlayAPI
  bank and the row's `source` names it. One honesty fix lives
  here: `gambly_route.parlay_routes` collapses each outcome to the
  freshest batch's last book rather than a true cross-book best,
  so this file computes the fallback best properly (latest row per
  book, then max decimal) from the same bank. `gambly_route.py`
  itself was **not** modified (the cutover lane owns its verified
  outputs); the collapse is flagged here for a future fix.
- Line/side addressing: moneyline sides are team codes (yes =
  away, no = home in the BestBook event id — verified against the
  live board, see below) or yes/no; spread takes a team code and
  an optional line (default: the team's most-quoted line object);
  total takes over/under and an optional line (default:
  most-quoted). All comparisons are within one line object, so
  alt-ladder framings can never corrupt a comparison.
- It places, holds, and submits **no orders, ever**. BestBook
  prices are shown to Luc only, on his private execution surface;
  nothing here feeds any subscriber display (redistribution terms
  unchecked).

### `bestbook-eval/gambly-bet` (new, executable)
Bash wrapper in the `bbq` convention: cds to bestbook-eval and
execs `gambly_bet.py` under `~/.build1-venv/bin/python`. Tape-only,
so unlike `bbq` it needs no API key.

### `~/workspace/beezy/gambly-routing-log.jsonl` (new, append-only)
The hurdle evidence. Every routed lookup appends exactly one row;
the file is opened in append mode only, one JSON object per line.

## Log format

| field | meaning |
|---|---|
| `ts_utc` | lookup time (ISO, UTC) |
| `event` | our game code (DENDET, LVCLE) |
| `bb_event_id` | BestBook event id, or null on fallback |
| `market` | moneyline \| spread \| total |
| `line` | spread/total line value; null for moneyline |
| `side` | human side: team code (ML), "DET -1.5" (spread), "Over 37.5" (total) |
| `side_raw` | panel side (yes/no) or bank outcome label |
| `team` | spread line's team; null otherwise |
| `default_book`, `default_american`, `default_decimal`, `default_fee_adj_decimal` | Luc's book and its price for the same side/line; nulls + `default_missing` if it doesn't quote the line |
| `best_book`, `best_american`, `best_decimal`, `best_fee`, `best_fee_adj_decimal` | best fee-adjusted price across the panel |
| `edge_cents_per_dollar` | (best fee-adj dec − default fee-adj dec) × 100: extra payout in cents per $1 staked if the bet wins |
| `edge_prob_points` | (1/default fee-adj dec − 1/best fee-adj dec) × 100: implied-probability points saved |
| `n_books` | books quoting that side of that line |
| `source` | `bestbook` or `parlayapi_fallback` |
| `fallback_reason` | null on primary; the reason on fallback |

## The off switch

`GAMBLY_ROUTING=off` (also `0`/`false`) disables the lookup
entirely: it prints a one-line disabled notice, exits 0, and
writes **no** log row. Environment-level, no deploy, effective on
the next call. Verified below.

## Verification (all runs Nov 30, 2026, ~05:29Z, live board)

**Primary, moneyline** — tonight's DEN @ DET (tips Dec 1 00:10Z),
DET side, default book dkp:

```
$ ./gambly-bet DENDET --market moneyline --side DET --book dkp
>> DENDET moneyline DET: best novig -106 vs default dkp -127
   -> +15.43c/$ (+4.45 prob pts) [bestbook]
```
Log row: best novig −106 (dec 1.9417) vs dkp −127 (dec 1.7874),
22 books on the side, `source: bestbook`. (The yes=no mapping was
verified against the board first: DENDET no-side median decimal
1.8333 = home favorite DET; the CUTOVER lane's WASCHA read —
yes +140 = away underdog WAS — agrees.)

**Primary, spread (fee adjustment live)** — same game, DET −1.5:

```
>> DENDET spread DET -1.5: best kalshi -100 vs default dkp -122
   -> +14.53c/$ (+4.06 prob pts) [bestbook]
```
Best is Kalshi at decimal 2.0 with fee 0.0175 → fee-adjusted
1.965; the edge is computed off the adjusted figure (the naive
raw-decimal gain would have overstated it at +18.03c/$).

**Fallback (BestBook absence)** — LVCLE (Nov 29 SNF final) is off
BestBook's board, so the route engaged the ParlayAPI bank and the
rows name it:

```
$ ./gambly-bet LVCLE --market total --side over --book hardrock
>> LVCLE total Over 37: best betmgm -110 vs default hardrock -110
   -> +0.00c/$ (+0.00 prob pts) [parlayapi_fallback]
$ ./gambly-bet LVCLE --market total --side over --line 37.5 --book fanduel
>> LVCLE total Over 37.5: best novig +108 vs default fanduel -106
   -> +13.66c/$ (+3.38 prob pts) [parlayapi_fallback]
```
Both rows carry `source: parlayapi_fallback` and
`fallback_reason: "game not on BestBook board"`. The 0.00 row is
the honest read of that frozen pregame bank (every book −110 at
the main point); the 37.5 row shows the fallback producing a real
gain figure when one exists.

**Switch** — `GAMBLY_ROUTING=off ./gambly-bet DENDET ...` printed
the disabled notice, exited 0, and the log stayed at 3 rows; the
spread run then brought it to 4. Log line count after all
verification: **4 rows**, each matching its run's stdout exactly.

## Usage, going forward

```
cd ~/workspace/beezy/bestbook-eval
./gambly-bet <GAME> --market moneyline|spread|total --side <team|over|under> [--line X] [--book CODE]
```
Set `GAMBLY_DEFAULT_BOOK` once to Luc's usual book and `--book`
can be dropped. Monthly line-shop value for the hurdle read is
the sum over the log of `edge_cents_per_dollar` × stake / 100 for
the bets Luc actually takes at the routed price — the log carries
the per-bet edge; the stake lives with the bet itself.

## Constraints honored

No orders placed anywhere. No desk, study, executor, screener, or
site file touched — the only writes are the two new tool files,
this memo, and the four verification rows in the new log.
BestBook prices surface to Luc only. One switch
(`GAMBLY_ROUTING`) turns the whole integration off.
