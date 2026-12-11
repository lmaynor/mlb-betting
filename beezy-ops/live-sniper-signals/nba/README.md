# NBA in-play capture — Sun Nov 29, 2026

Read-only raw tape for a future NBA live win-probability fair model.
**Capture only: no orders, no trading.** Built Nov 29, 2026, mirroring the
NFL measurement setup in `~/workspace/beezy/live-odds-measurement/`
(JSONL rows, supervisor + flock guard, hard stop).

Hard stop for both pollers: **2026-11-30T08:00Z**, or 15 minutes after the
last game of the slate goes final, whichever comes first.

## Extension: Nov 30 + Dec 1 slates and a fast moneyline lane (added 2026-11-29 ~22:24Z)

The Stage 0 Gate 0 audit needs >=15 games and >=100 qualified plays, so
capture now extends past tonight. Tonight's pollers above are untouched
and stop on their own at 2026-11-30T08:00Z. Three new lanes, all
flock-supervised the same way, all hard-stopped **2026-12-02T08:00Z**
(or 15 min after the last Dec 1 game is final):

| File | What |
|---|---|
| `espn_poller_v2.py` / `run_espn_v2.sh` | ESPN poller for dates=20261130 + 20261201; appends to `nba_espn_events.jsonl`, same schema. Log `espn_poller_v2.log`, done file `ESPN_V2_DONE` |
| `kalshi_poller_v2.py` / `run_kalshi_v2.sh` | Full-book Kalshi poller for event tags 26NOV30 + 26DEC01 (KXNBAGAME + KXNBASPREAD + totals candidates); appends to `nba_kalshi_books.jsonl` + `nba_kalshi_market_meta.jsonl`, same schemas and targeting rules. Log `kalshi_poller_v2.log`, done file `KALSHI_V2_DONE` |
| `kalshi_fastml_poller.py` / `run_kalshi_fastml.sh` | **Moneyline-only FAST lane** (below). Log `kalshi_fastml_poller.log`, done file `FASTML_DONE` |
| `nba_kalshi_books_fastml.jsonl` | Fast-lane book snapshots, SAME schema as `nba_kalshi_books.jsonl` (`{t, ts, tk, ev, series, ob}`, full book, depth=0) |

**Slate sizes (ESPN scoreboard, verified 2026-11-29 ~22:22Z):**
Nov 30 = **7 games** (WSH@CHA, DEN@DET, OKC@BKN, LAL@HOU, BOS@DAL,
SA@MIL, NO@SAC; tips 2026-12-01T00:00Z-03:00Z). Dec 1 = **8 games**
(IND@CLE, MEM@PHI, ATL@MIA, NY@CHI, TOR@HOU, LAC@PHX, UTAH@GS,
MIN@POR; tips 2026-12-02T00:00Z-04:00Z). With tonight's 10, the tape
covers 25 games for the audit.

**Discovery:** both v2 pollers and the fast lane discover from live
sources on their normal cycles (ESPN scoreboard by date each poll
cycle; Kalshi nested-events discovery every 5 min), so no manual start
is needed per slate. At launch, Kalshi already listed all 15
Nov 30/Dec 1 KXNBAGAME events (30 ML markets tracked by kalshi v2 at
22:25Z), but **zero** KXNBASPREAD / KXNBATOTAL events for those dates;
spread/total capture for Nov 30/Dec 1 begins automatically whenever
Kalshi lists them (the v2 discovery re-checks the totals candidates
every 5 min until one resolves). One alias the Nov 29 code did not
need: **ESPN `WSH` is Kalshi `WAS`** (event `KXNBAGAME-26NOV30WASCHA`);
the v2 and fast pollers carry `WSH->WAS` in their alias maps.

**Fast moneyline lane design:** the full poller cycles ML + spread +
total targets, giving a median ~56s per-market snapshot cadence, which
blurs the audit's 3.0s staleness spec. The fast lane polls ONLY
KXNBAGAME books of games in their live window (in progress, or tipping
within 10 min) across all three slates (26NOV29 remaining games
included). Request starts are paced 0.3s apart through a shared pacer
with a 3-thread pool overlapping response latency: a full cycle is
~0.3s x number of live tickers (8 tickers -> 2.4s at launch; 26 live
tickers -> ~8s), target <=10s. Rows are written on book change plus a
**10s heartbeat** per ticker. On HTTP 429 the lane pauses 60s and
doubles its pace (0.3 -> 0.6 -> 1.2s cap) until 10 clean minutes pass.
Observed at launch: one 429 at 22:26:11Z under the combined load of
all lanes (backoff worked as designed; pace 0.6s), then steady
banking; per-ticker write gaps over a 4-min window: median 10.0s
(heartbeat-bound), p90 10.1s, max 20.0s.

**Reboot recovery:** cron job `nba-capture-watchdog` (every 10 min)
relaunches all six supervisors if the VM reboots; the flock guards
make each relaunch a no-op while an instance is alive. The watchdog
removes itself after 2026-12-02T08:00Z.

## Player-prop book capture (added 2026-11-29 ~22:42Z)

Stage 0 prop tape for the Dec 15 prop Go/Kill gate (Neon ruling
RUL-20261129-nba-live-props-design section (b)): are Kalshi's NBA
player-prop books open, tight, and deep while games are live?

| File | What |
|---|---|
| `kalshi_props_poller.py` / `run_kalshi_props.sh` | Prop-book poller + flock supervisor (running). Log `kalshi_props_poller.log`, done file `KALSHI_PROPS_DONE` |
| `nba_kalshi_prop_books.jsonl` | Prop book snapshots: `{t, ts, tk, ev, series, game, team, player, floor_strike, ob}` — same `ob` payload as the game-line books (full book, depth=0) |
| `nba_kalshi_prop_meta.jsonl` | One row per discovered prop market: `{t, ts, tk, ev, series, game, team, player, floor_strike, cap_strike, title, status}` |

- **Scope:** the Nov 30 + Dec 1 slates (tags 26NOV30 + 26DEC01),
  families **KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA** (the
  singles study's prop series; KXNBABLK / KXNBASTL excluded per the
  ruling's live-v1 scope; the *PROT protected twins are not captured).
  Prop events are per game per family (e.g.
  `KXNBAPTS-26NOV30WASCHA`) with one market per player x strike.
- **Ticker selection rule:** for each game in its live window (ESPN
  state `in`), per team take the **top 4 starters** — starters from
  the ESPN summary boxscore (refreshed until posted), ranked starters
  first, then by number of families listed, then by highest points
  strike — and capture **one ticker per player x family: the strike
  whose yes mid is closest to 0.50** at discovery time. Selection is
  recomputed every discovery cycle (5 min), so the tracked strike
  migrates with the market. Ceiling: 8 players x 5 families = **40
  tickers per game**.
- **Cadence:** request starts paced 0.25s through a shared pacer with
  a 4-thread pool; rows written on book change plus a 15s heartbeat
  per ticker. One game live -> ~10s full cycle; 2-3 games live ->
  ~20-30s. On HTTP 429 the lane pauses 60s and doubles its pace
  (cap 1.2s) until 10 clean minutes pass — same discipline as the
  fast moneyline lane.
- **Hard stop:** 2026-12-02T08:00Z (or 15 min after the last Dec 1
  game is final), same as the other v2 lanes. The watchdog's relaunch
  list includes `run_kalshi_props.sh`.
- **Status at launch (2026-11-29 22:42Z):** running, discovery clean
  (no errors, no 429s), **0 prop markets found for the two slates** —
  Kalshi had not listed Nov 30 / Dec 1 prop events yet (tonight's
  26NOV29 props exist in all five families, verified during setup).
  Based on the singles study's pregame capture window, props are
  expected to list hours before tip; the first book rows are expected
  when the first Nov 30 game (WSH@CHA) tips at 2026-12-01T00:00Z,
  since capture runs tipoff -> final.

## Status at setup (2026-11-29 ~21:47Z)

- **ESPN poller: RUNNING and verified** (see "Verification" below).
- **Kalshi poller: BUILT BUT NOT LAUNCHED.** During setup discovery, a
  burst of parallel probe requests to the Kalshi public API drew HTTP 429
  (`too_many_requests`) responses; per standing policy a 429 is a hard
  stop for that provider for the attempt, so no further Kalshi requests
  were made and the poller was not started. The code and supervisor are
  ready; to start capture, run one command:

  ```bash
  cd ~/workspace/beezy/live-sniper-signals/nba && setsid nohup bash run_kalshi.sh > /dev/null 2>&1 < /dev/null &
  ```

  Context: this VM's egress IP is shared with other Kalshi lanes (the
  NFL measurement poller polls Kalshi continuously without issue at a
  ~10-15s cadence). The 429s came from the setup burst, not from steady
  polling. `kalshi_poller.py` is deliberately gentle (requests paced
  ~0.3s apart, ~18s book cycle, 60s backoff on any 429).

## Games (ESPN slate, dates=20261129 — all 10 found on Kalshi too)

| ESPN id | Matchup (code) | Tip (UTC) | State at 21:44Z |
|---|---|---|---|
| 401910054 | MIA @ CLE (MIACLE) | 20:30Z | in, halftime |
| 401910051 | LAL @ MEM (LALMEM) | 21:00Z | in, Q2 |
| 401910052 | BOS @ SA (BOSSA) | 21:00Z | in, Q2 |
| 401910053 | PHX @ UTAH (PHXUTAH) | 22:00Z | pre |
| 401910055 | ORL @ DET (ORLDET) | 23:00Z | pre |
| 401910056 | ATL @ NY (ATLNY) | 23:00Z | pre |
| 401910057 | DEN @ TOR (DENTOR) | 23:00Z | pre |
| 401910058 | NO @ POR (NOPOR) | 23:00Z | pre |
| 401910059 | LAC @ GS (LACGS) | 01:30Z | pre |
| 401910060 | MIN @ SAC (MINSAC) | 02:00Z | pre |

Kalshi event codes use the same away+home pattern with aliases
SA→SAS, NY→NYK, UTAH→UTA, GS→GSW, NO→NOP (e.g. `KXNBAGAME-26NOV29BOSSAS`,
`KXNBAGAME-26NOV29ATLNYK`). All 10 of tonight's events exist in both
KXNBAGAME (moneyline) and KXNBASPREAD.

## Files

| File | What |
|---|---|
| `espn_poller.py` / `run_espn.sh` | ESPN poller + flock supervisor (running) |
| `kalshi_poller.py` / `run_kalshi.sh` | Kalshi poller + flock supervisor (**not launched**, see above) |
| `nba_espn_events.jsonl` | ESPN scoreboard + play-by-play rows |
| `nba_kalshi_books.jsonl` | Kalshi full order-book snapshots (once launched) |
| `nba_kalshi_market_meta.jsonl` | One row per discovered Kalshi market (once launched) |
| `espn_poller.log` / `kalshi_poller.log` | Poller + supervisor logs |
| `ESPN_DONE` / `KALSHI_DONE` | Written by a supervisor when its poller exits cleanly |

## Formats

Every row carries `t` (epoch seconds) and `ts` (ISO-8601 UTC) — the
poller **receive** time, for aligning plays to book snapshots.

### nba_espn_events.jsonl

- `kind: "scoreboard"` — written when a game's state changes:
  `gid, code, state (pre|in|post), detail, period, clock, hs, as`
  (home/away score).
- `kind: "status"` — game state transition: `gid, code, from, to, detail`.
- `kind: "play"` — one row per new play from the ESPN summary endpoint:
  `gid, code, play_id, seq` (sequenceNumber), `period, clock, type_id,
  type, text, scoring, score_value, shooting, hs, as` (score after the
  play), `team_id, wallclock` (ESPN's own play timestamp).
  Dedupe key downstream: `(gid, play_id)`. On (re)start the poller seeds
  already-seen plays silently except those with a wallclock within the
  last 180s, so a brief restart loses at most ~3 minutes of plays.

### nba_kalshi_books.jsonl

- `t, ts, tk` (market ticker), `ev` (event ticker), `series`,
  `ob` — the raw Kalshi `orderbook_fp` payload: `yes_dollars` and
  `no_dollars`, each a list of `[price, size]` rungs (full book,
  requested with `depth=0`). Rows are written when the book changes,
  plus a heartbeat every 30s while a game is live (120s pregame).

### nba_kalshi_market_meta.jsonl

- `tk, ev, series, floor_strike, cap_strike, subtitle, title, status`
  — one row per market, written once at discovery (re-checked every
  5 min).

## Cadence and scope

- **ESPN:** scoreboard every ~12s while any game is live (~30s idle);
  summary (play-by-play) for every in-progress game on the same cycle.
  User-Agent `beezy-research/0.1` — deliberately no email/`@`
  (ESPN 403s those).
- **Kalshi (once launched):** nested-events discovery every 5 min;
  order books every ~18s for games in their live window (tipped off, or
  tipping within 30 min). Targets: both moneyline markets per game,
  plus near-the-money spread/total markets (central strike by yes mid,
  and strikes within ±6.5 pts for spreads / ±9 pts for totals, max 9
  markets per event-series).

## Gaps and limitations

1. **Kalshi capture not started** (429 hard stop during setup, above).
   Until someone launches `run_kalshi.sh`, there is no book tape; the
   ESPN play tape is banking regardless.
2. **Totals series unresolved.** `KXNBATOTAL` returned **zero open
   events** at setup time (21:45Z) even though moneyline and spread
   events for all 10 games were open. `kalshi_poller.py` tries
   `KXNBATOTAL`, then `KXNBATOTALS`, at discovery and logs a `GAP:` line
   if neither has tonight's events; in that case it captures moneyline +
   spread only. This could not be fully resolved during setup because
   of the 429 stop.
3. **First two games were already in progress** when capture was set up
   (MIA@CLE at halftime, LAL@MEM and BOS@SA in Q2). Their earlier plays
   are seeded as seen, not written; the tape for those games starts at
   ~21:47Z. All other games are captured from before tip-off.
4. **Full-book depth is unverified.** The poller requests `depth=0`
   (Kalshi's full-book setting) but this could not be smoke-tested
   because of the 429 stop; if returned books look truncated at a fixed
   rung count, adjust the `depth` param in `kalshi_poller.py`.
5. ESPN scoreboard uses a single `dates=20261129` slate, which ESPN
   lists as exactly tonight's 10 games (verified at setup).

## League feed (cdn.nba.com liveData) — added 2026-11-29 ~22:01Z

Third capture feed, built so the Stage 0 latency audit can compare the
league's own feed against ESPN and against Kalshi book moves.

| File | What |
|---|---|
| `nba_live_poller.py` / `run_nba_live.sh` | League-feed poller + flock supervisor (running) |
| `nba_league_live_events.jsonl` | League scoreboard + play-by-play rows |
| `nba_live_poller.log` | Poller + supervisor log |
| `NBA_LIVE_DONE` | Written by the supervisor when the poller exits cleanly |

- **Source:** `https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json`
  for game discovery/state, and `.../playbyplay/playbyplay_<gameId>.json`
  per in-progress game. Browser User-Agent (no email/`@`). League game
  IDs are discovered from the scoreboard response each cycle, never
  hardcoded.
- **Cadence:** ~10s while any game is live (~30s idle), same hard stop
  as the other pollers (2026-11-30T08:00Z or 15 min after the last
  final). While the feed is blocked (below), the scoreboard retry backs
  off to 120s and normal cadence resumes automatically on recovery.
- **Format:** every row carries `t` (epoch) and `ts` (ISO-8601 UTC) —
  the poller **receive** time.
  - `kind: "scoreboard"` — on state change: `gid` (league gameId),
    `code` (e.g. `MIACLE`), `state` (league gameStatus: 1 pre, 2 in,
    3 post), `detail` (gameStatusText), `period, clock` (ISO-8601
    duration, e.g. `PT10M23.00S`), `clock_sec` (parsed seconds left in
    the period), `hs, as`.
  - `kind: "status"` — gameStatus transition: `gid, code, from, to, detail`.
  - `kind: "play"` — one row per NEW action: `gid, code, action_number`
    (dedupe key downstream: `(gid, action_number)`), `period, clock,
    clock_sec, action_type, sub_type, descriptor, text` (description),
    `team` (tricode), `team_id, player, person_id, shot_result, hs, as`
    (running scores after the action). On (re)start, actions already in
    the feed are seeded as seen silently — the league feed carries **no
    per-action wallclock**, so first-seen receive time is the latency
    measure and the tape starts at launch, mirroring the ESPN seeding.
  - `kind: "feed_status"` — sparse health transitions only:
    `state: "blocked"|"ok"`, `detail`.
- **Clock precision:** liveData game clocks are ISO durations with
  0.01s resolution; there is no per-action timestamp in the feed, so
  cross-feed latency can only be measured by first-seen receive time
  (ours) and game-clock alignment, not by feed-native timestamps.

### Limitation: the league feed is unreachable from this VM (verified)

As of launch (2026-11-29 ~22:00Z), **cdn.nba.com returns HTTP 403
(Akamai "Access Denied") to every request from this VM's only egress**
(the hatch egress proxy; there is no direct route). Verified with curl
and python-requests, bare and full browser header sets (including
`Referer: https://www.nba.com/`), on both the scoreboard and playbyplay
endpoints. `stats.nba.com` (scoreboardv3 / playbyplayv3) read-times out
through the same egress. This looks like an Akamai block on the proxy's
datacenter egress IP, not a header problem.

Consequences:

- The poller is **running and supervised** (exactly one instance,
  flock-guarded) and wrote its `feed_status: blocked` row at 22:01:45Z,
  but it has captured **zero scoreboard/play rows**, and will keep
  capturing none unless the block lifts or the feed is fetched from a
  different egress (e.g. one of the GCP hosts). It retries every 120s
  and would start banking plays within one cycle of access working.
- **Games the league feed lacks tonight: all 10** (MIA@CLE, LAL@MEM,
  BOS@SA, PHX@UTAH, ORL@DET, ATL@NY, DEN@TOR, NO@POR, LAC@GS, MIN@SAC)
  — not a slate gap, a total egress block.
- Stage 0 implication: tonight's latency audit can compare **ESPN vs
  Kalshi only**. The league-feed leg needs a non-blocked egress before
  it can produce a single comparable row.

Note: the Kalshi poller described above as "not launched" was in fact
launched at ~21:57Z and is capturing (`nba_kalshi_books.jsonl` growing,
heartbeat markets=640 at 21:57Z); only the status text at the top of
this README predates that launch.

## Verification (ESPN, at setup)

- Launched 21:47:09Z under `run_espn.sh`; exactly one `espn_poller.py`
  process (flock-guarded supervisor) at every check.
- Row growth across three checks: **49 rows at ~21:48Z** (15 scoreboard,
  34 play) → **71 rows at 21:51:36Z** (23 scoreboard, 48 play) → **76
  rows at 21:52:39Z** (24 scoreboard, 52 play). Play rows were flowing
  for the two live Q2 games (LALMEM, BOSSA) within the first minute;
  the other 8 games each had their initial scoreboard row.
