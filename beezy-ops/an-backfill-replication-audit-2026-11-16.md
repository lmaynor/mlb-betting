# AN backfill replication audit — the NFL/NCAAF damage map

**Run Nov 16, 2026, ~15:35–16:05Z**, after RES-09 found (and the coordinator
verified) that Action Network's scoreboard endpoint ignored the `date`
parameter for NFL. Scope: every league and surface banked under BNK-11,
classified GENUINE / REPLICATED / MIXED by event-set sampling, with the
fictitious volume quantified for the replicated surfaces. Method: for each
league, representative markets per surface (gamelines, a main prop board, a
second main board, a milestone, a scorer market where they exist) sampled at
9–12 slate dates spread across each shard's banked range (earliest,
quartiles, latest); per partition, the distinct `event_id` set and the
Eastern dates of the events' `start_time`s were compared against the labeled
slate date. For the two replicated leagues, all markets were then read at 4
spread dates each and compared at row level. Counts below are bucket
listings as of 16:01Z; the NFL/NCAAF backfill shards were still running at
audit time, so their partition counts keep growing.

## Verdict in one paragraph

The defect is confined to the two weekly football leagues. **NFL and NCAAF
are replicated on every surface, game lines included: there is no historical
NFL or NCAAF panel in the bank at all.** Every other league — NBA, NHL,
NCAAB, MLB, WNBA on all surfaces, and the six soccer leagues plus NCAAW on
game lines — is genuine: sampled partitions' events fall on their labeled
dates and every date carries a distinct event set. The endpoint honors
`date` for those leagues (off-day soccer/NCAAW requests return truly empty
payloads); for `nfl` and `ncaaf` it ignores `date` and returns a week-scoped
board (NFL: the in-progress week's slate; NCAAF: the upcoming week's
slate). The harvester banked whatever came back under the requested date's
label, and no check in the build compared the payload's games against the
requested date.

## Classification table

| League | Surface | Verdict | Evidence (sampled partitions) |
|---|---|---|---|
| NBA | props incl. milestones | GENUINE | 9 dates × 3 markets (assists, pr, rebounds_milestone_12plus), Oct 2024 → Nov 2026: distinct event set per date, all events' ET dates = labeled date |
| NBA | game lines | GENUINE | 9 dates, same result |
| NHL | props incl. milestones + scorers | GENUINE | 9 dates × 4 markets (assists, saves, SOG milestone, anytime_goal_scorer): distinct sets, dates match |
| NHL | game lines | GENUINE | 9 dates, same result |
| NFL | props incl. milestones + scorers | **REPLICATED** | 12 dates × 4 markets + all 87 markets at 4 dates: one event set everywhere (below) |
| NFL | game lines | **REPLICATED** | same single slate under all 149 labeled dates |
| NCAAB | props incl. milestones | GENUINE | 9 dates × 3 markets: distinct sets, dates match |
| NCAAB | game lines | GENUINE | 9 dates, same result |
| NCAAF | props incl. milestones + scorers | **REPLICATED** | 12 dates × 4 markets + all 71 markets at 4 dates: one board everywhere (below) |
| NCAAF | game lines | **REPLICATED** | same 66-event board under all 87 labeled dates |
| MLB | props incl. milestones | GENUINE | 9 dates × 3 markets: distinct sets, dates match |
| MLB | game lines | GENUINE | 9 dates, same result |
| WNBA | props incl. milestones + scorers | GENUINE | 9 dates × 4 markets: distinct sets, dates match |
| WNBA | game lines | GENUINE | 9 dates, same result |
| EPL / MLS / LaLiga / Bundesliga / Serie A / Ligue 1 | game lines (only surface) | GENUINE | 12 dates each: distinct sets, dates match; off-day raws return 0 games (EPL 2026-09-25 verified) |
| NCAAW | game lines (only surface) | GENUINE | 12 dates: distinct sets, dates match; off-day raw returns 0 games (2026-02-23 verified) |

No surface is MIXED: within each league the endpoint's behavior is uniform
across the whole banked range, so no date range of NFL/NCAAF is genuine and
no date range of the other leagues is replicated.

## NFL — damage

- Banked at audit time: **12,780 parquet partitions + 12,780 raw**, 87
  markets × ~149 labeled dates spanning 2024-09-01 → 2026-10-02 (the five
  shards are mid-range and still adding copies). Checkpoint rows summed:
  **4,742,844** — the "~4.74M NFL rows" figure in the BNK-11 memo.
- Every partition contains the same slate: the **Week 11 board** — 14 games
  listed in the raw payloads, 13 events with banked rows, ET game dates
  **2026-11-12, 2026-11-15, 2026-11-16**. One full capture pass over all 87
  markets is **32,362 rows**.
- **Fictitious: 12,693 of 12,780 partitions (99.3%) and ≈4,710,482 of
  4,742,844 rows (99.3%).** Genuine coverage is exactly one week board,
  captured live Nov 15–16, 2026. No partition is a truthful single-date
  board: even the partitions labeled 2026-11-12/15/16 contain all three
  game dates' events.
- Copies are not byte-identical: the board was live during the harvest, so
  odds/line ticks drifted between capture moments (passing_yards at two
  labels: 222 rows each, odds identical on 218 shared keys, 4 line ticks
  differ each way). The replication is of the slate, not of the tick.
- The tell was in the banked data all along: full ~31.8k-row boards sit
  under Saturdays, Tuesdays, and Wednesdays (2024-09-14, 2024-12-07,
  2025-12-10, 2025-12-24, …) — dates with no NFL games — and per-date yield
  is near-constant, where every genuine league's yield tracks its game
  calendar.

## NCAAF — damage

- Banked at audit time: **3,845 parquet partitions + 5,979 raw**, 71
  markets × 85–87 labeled dates spanning 2025-08-01 → 2026-11-15 (backfill
  shards still running). Checkpoint rows summed: **495,576**.
- Every partition contains the same board: the **upcoming Week 13 slate** —
  70 games listed in the raw payloads, 66 events with gamelines rows, ET
  game dates **2026-11-17 → 2026-11-21**. Props are posted for only a few
  of those games: 3 games in the backfill captures, 5 in the Nov 16 daily
  capture (props coverage grew between captures; both variants are the
  same board).
- One capture pass is 5,566 rows (backfill variant) to ~6,857 rows per
  labeled date (daily variant; 47,999 rows over its 7 dates). Across both
  variants, at most ~12.4k rows are distinct real content.
- **Fictitious: 3,774 of 3,845 partitions (98.2%) and ≥97% of the 495,576
  rows.** Genuine coverage is one upcoming-week board. **No labeled date is
  genuine — not even 2026-11-14/15**: the real Nov 14 (Week 12) slate was
  never captured; the content under those labels is the Nov 17–21 board
  (verified directly on the daily-banked 2026-11-14 gamelines partition:
  66 events, start_times 2026-11-17 → 2026-11-22 UTC, scraped
  2026-11-16T15:12Z).

## Raw vs parquet agreement

The defect is upstream, in the API response — the harvester's raw and
normalized layers agree with each other:

- NFL `passing_yards` raw payloads for labeled dates 2024-09-08 and
  2026-09-13 both list games with ET start dates 2026-11-12/15/16; the
  parquets derived from them carry the same events and start_times. (The
  two raw bodies are not byte-identical — different capture moments of a
  live board — but the slate is the same.)
- NCAAF `gamelines` raw for labeled date 2025-08-24 lists 70 games, ET
  dates 2026-11-17 → 21; the parquet holds the 66 of them that carry book
  markets, same start_times.
- For the genuine leagues the raw layer confirms the mechanism from the
  other side: EPL raw for 2026-09-25 (a raw-only date) contains **0 games**
  — the endpoint returned a truly empty slate for an off-day — and the EPL
  raw for 2026-09-20 contains exactly that date's 4 games, matching its
  parquet. NCAAW raw for 2026-02-23 likewise contains 0 games. The
  raw-only dates in soccer/NCAAW (76 of 108 EPL dates, 91 of 181 NCAAW
  dates) are true empty slates, not lost rows.

## Why the build's checks missed it

- The per-date probe (`_date_is_empty` in `scripts/bank_action_network.py`)
  tests only whether the scoreboard payload contains any games. A
  week-scoped board is never empty, so no NFL/NCAAF date was ever skipped
  and every date proceeded to bank all ~87 prop types.
- The league probe verified that types "return real rows" on probe dates
  and ran date-depth ladders measuring which books appear per date. On a
  replicated board every ladder rung answers with the same live books, so
  "all 5 real books at every ladder date to Sep 2024" (NFL) read as depth;
  nobody compared event identity across rungs.
- Both normalizers stamp the **requested** date onto every row
  unconditionally (`date = date_iso`); the payload's own `start_time` is
  carried per row but never compared against the request. Checkpoint
  totals count rows banked, so volume masqueraded as coverage.
- There is **no date validation anywhere** in the client, normalizers,
  runner, or probe: no `start_time`-vs-requested-date check exists to
  have caught this.

## Forward daily banking (an-daily-*, live since Nov 16)

Mechanically the daily jobs are unaffected: each run requests the 7 ET
dates ending yesterday and banks what returns, skipping partitions already
banked. What the output *means* differs by league class:

- **Daily leagues, soccer, NCAAW:** output is truthful game-date boards
  from the first scheduled fires (Tue Nov 17) onward, same as the backfill.
- **NFL:** `an-daily-nfl` first fires Nov 17 with window Nov 10–16 — none
  of those labels have partitions yet (the backfill's 2026 shard has only
  reached Oct 2), so the run will bank that morning's board under those 7
  labels. In steady state each run adds ~one new label-date per day
  carrying that day's current board. The content is a genuine capture;
  the label is a capture-window date, not a game date.
- **NCAAF:** the Nov 16 verification run already banked the Nov 9–15
  window. Those 490 partitions hold the **Nov 17–21 board under Nov 9–15
  labels** — including under Nov 14, whose real games are absent. This
  matters exactly as much as label-truth matters: read as "a Nov 16
  capture of the Nov 17–21 board" the data is good; read as Nov 9–15
  coverage it is false. It does not contaminate anything else, because
  every row carries its true `start_time` and `scraped_at`.

**Trustworthy-from boundaries:**

| League | Trustworthy content |
|---|---|
| NBA, NHL, NCAAB, MLB, WNBA | Full banked ranges (props + gamelines), as labeled |
| EPL, MLS, LaLiga, Bundesliga, Serie A, Ligue 1, NCAAW | Full banked ranges (gamelines), as labeled |
| NFL | Captures from Nov 15, 2026 onward, describing games of ET Nov 12, 2026 and later — keyed by `start_time` / `scraped_at`, never by partition date. No trustworthy NFL coverage exists for any game date before 2026-11-12 |
| NCAAF | Captures from Nov 15, 2026 onward, describing games of ET Nov 17, 2026 and later — same keying rule. No trustworthy NCAAF coverage exists for any game date before 2026-11-17; the Nov 14, 2026 slate is simply absent |

**Consumer note:** any analysis that read NFL/NCAAF partitions by labeled
date inherits the defect. RES-09 already keys NFL games by the Eastern
date of `start_time` (the only truthful key in the payload), which is why
its NFL board collapsed to 48 settled rows. NBA-based work (LAD-05,
RES-08's NBA cells, the RES-09 NBA/NHL/MLB cells) is unaffected.

**Open operational point (not acted on here):** the NFL/NCAAF backfill
shards were still running at audit time and are still banking replicated
partitions under new labeled dates. Stopping or re-scoping them is a
separate decision; this audit changed nothing and deleted nothing.

## Fail-closed fix spec (specced, NOT implemented)

Smallest change that makes the banker refuse a mismatched slate:

1. Add one helper to `nba/odds/action_network.py`:
   `payload_matches_date(payload, date_iso) -> bool` — collect the
   America/New_York dates of `games[].start_time` in the payload; return
   True iff at least one game falls on `date_iso`. (Every genuine league
   satisfies the stronger all-games-on-date property on every sampled
   partition, so the at-least-one form is the conservative choice that
   cannot false-positive on a genuine board while still failing every
   replicated one — the Week 11 board contains no game on 2024-09-08.)
2. Call it in `scripts/bank_action_network.py` at two points:
   - in `_date_is_empty`, after the gamelines probe fetch: a non-empty
     payload that fails the check is a **failure, not an empty date and
     not a bankable date** — record status `slate_mismatch` in the date's
     record, bank nothing for the date, and count consecutive mismatches
     toward a hard stop (3, mirroring the 403 wall) that ends the shard
     with the reason in its checkpoint;
   - in `_fetch_partition`, before the parquet write, for every market:
     a payload failing the check produces no parquet and no row counts
     (the raw stays banked — it is the evidence of the mismatch).
3. Apply the same check in the probe's date-depth ladder
   (`scripts/probe_action_network_league.py`), so a league whose board
   does not move with the requested date fails verification instead of
   reading as deep.
4. Tests on the already-captured fixtures: the NFL sample payload must
   fail the check for its labeled date; the NBA/NHL samples must pass.
   ~15 lines of code plus tests.

## Audit artifacts

- Sampling and quantification scripts: `/tmp/stage_a_classify.py`,
  `/tmp/stage_b_quantify.py`, `/tmp/stage_c_raw.py`; results in
  `/tmp/stage_a.json`, `/tmp/stage_b_nfl.json`, `/tmp/stage_b_ncaaf.json`.
- Registry: a correction is appended to the BNK-11 row in
  `~/workspace/beezy/WORKSTREAMS.md`. The BNK-11 build memo's NFL/NCAAF
  coverage figures are superseded by this memo; its other leagues'
  figures stand.
