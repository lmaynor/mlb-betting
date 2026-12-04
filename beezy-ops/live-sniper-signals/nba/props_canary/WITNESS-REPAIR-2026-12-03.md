# Canary witness repair — Dec 3, 2026

Companion to WITNESS-DIAGNOSIS-2026-12-03.md. The diagnosis found the
BestBook tape healthy but every row stamped `game: null` (the mapping's
Kalshi side was harvested from the expired poller meta bank, which ends
Dec 2, so the Dec 3 build matched 0 of 65 events), plus a code-dialect
break (mapping stamped Kalshi-canonical WAS while the desk asks in ESPN
style WSH). This note records the repair and its verification. Work item:
the repair rides under OPS-42 (the canary build); no new registry row,
the diagnosis named no separate work item.

## What changed

### 1. Kalshi side of the mapping now comes from the living Kalshi catalog
`bestbook-eval/bestbook_query.py`:

- New harvest `our_codes_from_kalshi()`, following the OPS-29 pregrade
  `load_catalog()` pattern: fresh fetch from the Kalshi API
  (`api.elections.kalshi.com/trade-api/v2`, declared Beezy UA, 0.15s
  pacing, 429 backoff) union-merged over an on-disk cache
  (`bestbook-eval/kalshi_catalog_cache.json`, rewritten atomically
  after each successful fetch). Series scope mirrors what the meta
  bank carried: GAME/SPREAD/TOTAL for NBA, NFL, NHL.
- The events listing spans the whole listed catalog (settled events
  included, ~12,700 events), so every listed event contributes a
  code-only row (its game registers), while market rows are fetched
  only for events dated today−2d to today+14d UTC. Code-only rows are
  recomputed each build; the cache holds market rows only.
- Games are keyed by (league, date, code), not by code alone: a
  pairing recurs across dates and leagues (WASMIA is an NBA game on
  Dec 3, 2026 and was an NFL game in Nov 2025; CLECHI is both an NBA
  and an NFL pairing this month). The first harvest cut keyed by code
  merged those into single blended entries; the per-game keying plus
  a date-selecting join in `build_mapping` (exact Kalshi date tag,
  one day of timezone slack, refuse rather than guess when several
  candidates and none matches) fixed it.
- The expired poller meta tapes are demoted to historical backfill
  only (`games_from_kalshi_meta`): unioned under the API harvest for
  already-banked slates, never load-bearing for a new one.
- Loud degradation, never silent: an API failure prints a WARNING
  naming the newest slate date the degraded harvest can see; an empty
  harvest prints an ERROR; a build that sees a non-empty BestBook
  board and matches zero of it prints an ERROR naming the harvest
  source, game count, and newest slate. The mapping JSON records the
  harvest stats under `kalshi_harvest`.

### 2. Alias dialect normalized at the join; rows stamped in the desk's dialect
- Each matched mapping entry now carries `desk_code` (ESPN form:
  WSHMIA, UTAHPOR) alongside the Kalshi-canonical `our_code`. Desk
  dialect table: GSW→GS, NYK→NY, NOP→NO, SAS→SA, UTA→UTAH, WAS→WSH
  (NBA; WAS→WSH also NFL).
- `bestbook-eval/bestbook_witness.py`: `emit_price` stamps
  `game = desk_code or our_code`. The panel join in the desk is a
  plain equality on the code its probability rows carry.
- Same class of gap found and fixed in NHL while verifying: BestBook
  writes LAK/NJD/SJS where Kalshi writes LA/NJ/SJ. Added to the
  ALIASES table (proven against the catalog and the Dec 3 board:
  those teams' four Dec 3 games matched nothing before, all match
  now). Unverified possible gap, flagged not guessed: Tampa Bay
  (Kalshi TB; BestBook may write TBL) was not on the Dec 3 board, so
  no evidence either way.

### 3. Loud zero-row witness panel in the desk
`live-sniper-signals/nba/props_taker_desk/desk.py`, in `evaluate()`:
when a slate has games in the probability rows and the witness panel
reads `rows_used == 0`, the desk logs one line per slate:

```
WITNESS PANEL EMPTY: source=... rows_used=0 rows_stale_dropped=...
tape_age_s=... slate_games=[...] — every spot this slate will refuse
FIRE_NO_WITNESS
```

Once-only per slate, persisted in desk state (`panel_zero_warned`,
bounded to the newest 14 slates), following the closing-snapshot
once-only pattern. A silent healthy-looking zero cannot recur.

Boundaries kept: no model probability, blend weight, wall, cap, or
witness-doctrine change; `p_open` untouched (separate owner decision);
no fleet process restarted by this repair.

## Verification (Dec 3, 2026, all in scratch contexts)

- Harvest standalone: source `kalshi_api+cache`, 4,551 games,
  newest slate 26DEC14, 3,102 API market rows over 12,701 listed
  events. All three Dec 3 NBA pairings select the correct games:
  WASMIA → KXNBAGAME-26DEC03WASMIA, CLECHI → KXNBAGAME-26DEC03CLECHI,
  UTAPOR → KXNBAGAME-26DEC03UTAPOR (64 tickers each).
- Scratch mapping build (real `build_mapping()`, paths redirected):
  37 of 69 BestBook board events matched. All 3 NBA events dated
  2026-12-03 matched with desk codes WSHMIA / CLECHI / UTAHPOR.
  Matched by league: NBA 7/7, NFL 15/15, NHL 16/16. The 32 unmatched
  are all CBB (Kalshi lists no CBB game series; the old design never
  matched CBB either).
- Regression: every pairing the Nov 30 snapshot matched (14) and the
  Dec 2 snapshot matched (11) still selects, with the identical
  Kalshi event. PASS.
- Writer stamp test: the real `emit_price`, fed a real WAS-MIA
  player_rebounds line (Bam Adebayo 13.5) with the scratch mapping,
  emits `game: "WSHMIA"`, `ev: "KXNBAGAME-26DEC03WASMIA"`. PASS.
- Panel read test: today's real WAS-MIA tape rows (102,338 rows for
  the event, all stamped `game: null` on the live tape) re-stamped
  to WSHMIA in a temp tape: the desk's `load_bestbook_panel` returns
  rows_used 1,183 and panel entries for all 13 priced players;
  `witness_at_strike` witnesses 46 of the 50 player-strikes on
  today's live probability rows (the other 4 strikes sit outside the
  lines books quote, so there is nothing to reprice from).
  Contrasts: the live tape as it stands, asked for WSHMIA, returns
  0 rows (the bug, reproduced); a tape stamped with the canonical
  WASMIA, asked for WSHMIA, also returns 0 (the desk-dialect stamp
  is load-bearing, not cosmetic).
- Live mapping refreshed through the designed path
  (`bbq build-mapping`, 4m11s): `bestbook_mapping.json` built
  2026-12-03T17:16:52Z with `kalshi_harvest` recorded; Dec 3 NBA 3/3
  matched with desk codes; NHL Dec 3 12/12.

## What still needs a restart (parent's call; none done here)

The running witness process holds the OLD `bestbook_query` /
`bestbook_witness` modules in memory.

- It reloads the mapping FILE at most hourly, so the fresh mapping
  starts stamping Kalshi-canonical codes within about an hour:
  non-alias games (CLE-CHI) start flowing to the panel, but alias
  games stay broken (the old `emit_price` ignores `desk_code`, so
  WAS-MIA still stamps WASMIA and UTA-POR still stamps UTAPOR while
  the desk asks WSHMIA / UTAHPOR).
- A WITNESS RESTART is required for the desk-dialect stamp. Until
  then, if the witness self-rebuilds the mapping with its old code
  (its rebuild fires when the mapping file ages past 20h), the build
  regresses to the dead meta harvest for future slates.
- The desk's loud zero-row line takes effect only on a DESK RESTART.
  The desk is armed and live; both restarts are the parent's call.

## Caveats

- The tape is change-only: rows already emitted with `game: null`
  are not re-stamped when the mapping recovers. After the witness
  restart, the witness restores gradually, line by line, as prices
  change; quiet books' lines stay null until they move or a resync
  flushes them.
- The in-process mapping build now takes minutes, not seconds
  (full live build 4m11s, of which the Kalshi harvest is about 2
  minutes). The witness's refresh path runs it inside the witness
  loop, so a rebuild stalls emission for its duration. Flagged, not
  redesigned: the 20h rebuild cadence makes this rare, but the first
  post-restart rebuild will pause the tape for several minutes.
