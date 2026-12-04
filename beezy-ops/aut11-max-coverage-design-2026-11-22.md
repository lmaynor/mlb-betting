# AUT-11 — Mapping-table diagnosis and max-coverage design (Nov 22, 2026)

Diagnose + design only. No code, config, or job was changed. All numbers below are
from the operation's own banked records or from Kalshi's public catalog pulled
today (Nov 22, 2026) with the declared research user agent.

## The diagnosis, in plain language

The mapping table does not shrink because anyone deletes entries. It is rebuilt
from scratch roughly once a day, and each rebuild keeps only the Kalshi prop
markets that are open at that moment, for that one game day. Yesterday's table is
thrown away whole. So the table's size is just a photograph of one afternoon:
how many games are on that night's slate, and how many of their prop markets
Kalshi had posted by the time the photograph was taken (mid-afternoon Eastern).
A nine-game Friday photographs at 1,357 entries; a six-game Saturday, taken
before one whole game was posted, photographs at 685. Nothing is broken in the
builder. The design itself guarantees the swings, and it guarantees a second,
quieter failure: a signal is judged exactly once, against whatever photograph
happens to be current, and is never judged again after a better photograph
arrives.

Three measured facts carry the whole diagnosis:

1. **Every build is a single game day, wholesale replaced.** The current banked
   table (built Nov 21, 21:17 UTC) holds 685 entries and every one of them is
   for event date 2026-11-21. The prior builds are not retained anywhere (the
   bucket object is put-overwritten; one generation exists), so a literal diff
   of two builds is impossible — but turnover is total by construction: a new
   build contains none of the previous build's game dates.
2. **The snapshot captures only part of the day it photographs.** Rebuilding the
   same two days from Kalshi's settled (final) catalog with the builder's own
   code gives the full-day truth: Nov 20 had 1,614 NBA entries across 9 games
   and the snapshot held 1,357 (about 84%); Nov 21 had 1,138 entries across
   6 NBA games plus NHL saves and the snapshot held 685 (about 60%). The Nov 21
   snapshot is missing the entire Milwaukee–Philadelphia game in all three NBA
   families (Kalshi lists 185 markets for it) plus late-posted rungs elsewhere.
3. **Signals are processed exactly once.** The paper job's audit is its dedupe:
   a signal recorded as unmapped is never re-processed. Four of Nov 21's
   unmapped signals (Sabonis rebounds 11.5, Gobert rebounds 9.5, Garland threes
   2.5, Shannon rebounds 3.5) were judged at 12:47 UTC on Nov 21 against the
   previous day's table; all four resolve cleanly against the table banked later
   that same day. The timing miss is permanent.

## What an entry is

The table lives at `OwnBettor/mapping/kalshi_props.json` in the bucket
(concrete-crow-445205-m4-mlb-data), built by `ev/ownbettor/propmap.py`
(AUT-11 worktree) inside the existing ownbettor-paper firing whenever the banked
copy is older than 24 hours. The resolver is `PropTableResolver` in the same
module, composed behind the recorded table in the paper job.

An entry's key is `prop|<league>|<stat>|<normalized player>|<line>|<game date>`
and its value is one specific, dated Kalshi market — a single game's listing
that expires at tip-off. Five verbatim samples from the current table:

- `prop|nba|points|ayo dosunmu|14.5|2026-11-21` → ticker
  `KXNBAPTS-26NOV21MEMMIN-MINADOSUNMU13-15`, title "Ayo Dosunmu: 15+ points"
- `prop|nba|rebounds|domantas sabonis|9.5|2026-11-21` → ticker
  `KXNBAREB-26NOV21BOSSAC-SACDSABONIS11-10`, title "Domantas Sabonis: 10+ rebounds"
- `prop|nba|rebounds|donovan clingan|11.5|2026-11-21` → ticker
  `KXNBAREB-26NOV21PORNYK-PORDCLINGAN23-12`, title "Donovan Clingan: 12+ rebounds"
- `prop|nba|threes|darius garland|2.5|2026-11-21` → ticker
  `KXNBA3PT-26NOV21LACDAL-LACDGARLAND10-3`, title "Darius Garland: 3+ threes"
- `prop|nhl|saves|spencer knight|25.5|2026-11-21` → ticker
  `KXNHLSAVE-26NOV21CHICGY-CHISKNIGHT30-26`, title "Spencer Knight: 26+ saves"

(Full values also carry event ticker, teams and team codes, the player's team
code, the price-grid ranges, exchange index, fee multiplier, and Kalshi's
occurrence stamp.) The working hypothesis Iggy brought in is confirmed: an entry
is a per-game listing, not a durable identity. Accumulating listings cannot
compound, because tomorrow's signals carry tomorrow's dates and yesterday's
listings are settled markets.

## Does Kalshi offer these markets at all?

Checked live today against the full series catalog (16,775 series scanned):

- **NHL shots on goal: no.** The only SOG/shots series on Kalshi are soccer
  (World Cup and UCL). `KXNHLSOG` and `KXNHLSHOTS` return 404. This re-verifies
  the Nov 16 full-catalog scan already recorded in the table itself. Every NHL
  SOG signal is unmapped by construction, permanently, until Kalshi creates
  such a series.
- NBA rebounds (KXNBAREB), NBA threes (KXNBA3PT), NBA points (KXNBAPTS): yes,
  all listed, all carried every game on both measured days.
- NHL saves: yes, via KXNHLSAVE ("Goaltender Saves"), but thin by Kalshi's own
  design — on Nov 21, 14 events carried 29 markets total, roughly one rung per
  starting goalie. (A second series, KXNHLSAVES "Pro Hockey Saves", exists but
  carried no per-game events at AUT-11 build time.)

## The measured ceiling (Nov 20 + Nov 21 unmapped signals)

Every REJ_UNMAPPED signal from the two audit days (36 + 101 = 137) was joined
to its AUT-01 ledger row and classified against Kalshi's full-day settled
catalog for its game day, using the builder's own code to rebuild the day and
the production resolver to test matches. Classes: NOT_OFFERED (Kalshi lists no
such market for that player/stat/game), NAME_MISS (market existed, name/alias
did not match), LINE_MISS (player/stat listed in that game, but not at the
signal's line), SHOULD_HAVE_MATCHED (market existed and a correct resolver
with that day's full catalog would have matched it).

| Class | Nov 20 (of 36) | Nov 21 (of 101) | Two days (of 137) |
|---|---|---|---|
| NOT_OFFERED | 14 | 75 | 89 (65%) |
| LINE_MISS | 20 | 17 | 37 (27%) |
| SHOULD_HAVE_MATCHED | 2 | 9 | 11 (8%) |
| NAME_MISS | 0 | 0 | 0 |

What the classes are made of:

- **NOT_OFFERED is mostly one family.** 87 of the 89 are NHL shots on goal
  (12 on Nov 20, all 75 of Nov 21's NHL SOG), a market Kalshi does not list.
  The other 2 are Khris Middleton threes (Nov 20): Kalshi listed no Middleton
  threes market that day at any line.
- **LINE_MISS is a ladder-parity wall.** Kalshi's prop ladders step by two:
  a player is listed at lines 1.5/3.5/5.5/7.5 or at 3.5/5.5/7.5/9.5, one parity
  only. Book signals at the other parity (a 4.5 or 6.5 or 10.5 line against an
  odd-parity ladder) have no corresponding market. All 37 are NBA rebounds.
  This matches AUT-11's own Nov 16 historical proof, which found the same wall
  (93 of 174 rebounds signals on lines the two-step ladder never carried).
  Under the strict mapping doctrine this class is not an engineering defect:
  the neighboring rung is a different proposition, and mapping to it would be
  betting a different line than the signal priced.
- **SHOULD_HAVE_MATCHED is the only class the table itself causes**, and it
  splits in two: 4 signals judged once under the previous day's table and never
  retried (named above), and 7 whose markets existed in the full-day catalog
  but were absent from the snapshot the bettor held — the whole
  Milwaukee–Philadelphia game (Burries, Jaquez, Ament, Jakucionis) plus
  individual late-posted rungs (Tatum rebounds 7.5, Queen rebounds 5.5,
  Goodwin threes 1.5).
- **NAME_MISS is zero on both days.** Player identity resolution (the stream's
  accent-folded, suffix-stripped normalization plus the exact team check)
  worked every single time the market was in the catalog. The identity layer
  is not where coverage is lost.

**The ceiling, stated plainly:** of 137 unmapped signals, 126 (92%) were
impossible on Kalshi that day — no market, or no market at that line — and at
most 11 (8%) were winnable by better table timing and a retry. Against all
signals (92 + 116 = 208), a perfect mapping layer would have moved the
unmapped count from 137 to 126. Mapping coverage is a real but small lever;
the binding constraints are Kalshi's catalog (no SOG series, two-step ladders)
and, for the signals that do map, the separate no-book wall (56 of Nov 20's 92
signals mapped and still found no resting book).

Confidence limits, honestly stated: the settled catalog proves a market existed
by settlement; it does not record when the market posted. Some of the 7
snapshot-gap SHOULD_HAVE_MATCHED cases could in principle have posted after
the bettor processed the signal, not merely after the table build. The 4
no-retry cases do not have this ambiguity (they resolve against the banked
table itself). NHL saves events for Nov 20 did not surface in the events pull;
no saves signals were unmapped on either day, so this does not affect the
classification.

## The design for maximal coverage

Maximal coverage does not mean a bigger pile of listings. It means: every
signal is judged against the complete catalog for its own game day, more than
once if the first judgment happened before the catalog was complete, and every
failure is recorded with the reason class so the ceiling stays measured. Three
layers:

**1. An append-only knowledge layer (this is where "append-only" belongs).**
What compounds is knowledge, not listings:
- the family/series registry with existence evidence and scan dates (SOG:
  not listed, scanned Nov 16 and re-verified Nov 22; saves: KXNHLSAVE live,
  KXNHLSAVES empty);
- verified player identity records — every (normalized name ↔ Kalshi display
  name ↔ team) pair ever confirmed by a mapped market — which persist across
  days even though markets do not, and make each new day's matching start from
  proven identities;
- the standing conventions, each with its evidence: name normalization rules
  and their exceptions, team-name agreement (including the Los Angeles C/L
  truncation and the one recorded LA alias), the occurrence = commence + 3h
  stamp, and the per-family ladder structure (two-step, per-player parity).
This layer only ever grows, and a bad day can never shrink it.

**2. Live resolution against the signal's own game day (listings stay a
cache).** The builder already pulls the day's catalog from Kalshi's own
metadata with strict verification; the changes are about when and how often a
signal meets it:
- Refresh keyed to coverage, not the wall clock: rebuild when the banked
  table's game dates do not cover the game days of the signals about to be
  processed (today's 24-hour staleness clock drifts later every day —
  builds landed 19:42, 19:48, 19:48, 20:18, 20:47, 21:17 UTC across Nov
  16–21 — and can leave a whole evening slate judged against yesterday's
  photograph).
- A missing-game check before the signal pass: if a signal's matchup is absent
  from the table's events, refresh (or pull just that event) before judging it.
  This one check would have caught the entire Milwaukee–Philadelphia gap.
- A bounded retry for unmapped signals: when a new table banks, signals
  recorded unmapped whose game day the new table covers get re-resolved.
  Retries stop at the game's settlement. Order placement stays deduped by
  signal, so a retry can only convert an unmapped skip into the normal
  pipeline, never double-place. This kills the permanent-timing-miss class
  (4 proven cases in two days, and it is the class most likely to grow as
  slates get busier).

**3. Classification at failure time, banked with the table.** Each unmapped
outcome records its class (family-not-listed / game-not-in-table /
player-not-listed / line-not-on-ladder / stale-table) computed against the
catalog snapshot actually used, and each refresh banks that snapshot's per-family
event list alongside the table. The ceiling then stays measured every day
instead of needing a settled-catalog reconstruction like this one.

**Ticker construction: verified regular, but search — never construct blind.**
Kalshi prop tickers are fully regular:
`{SERIES}-{YY}{MON}{DD}{AWAY}{HOME}-{TEAM}{PLAYERCODE}{JERSEY}-{N}`, and the
repo already parses them deterministically (`ev/kalshi_props.py`) and generates
candidate player codes (first initial + surname letters, with accent-dropped
and generational-suffix variants). But the code embeds only the first initial
plus surname and needs the jersey number, and codes collide within a game (two
players sharing an initial and surname stem). The repo's own rule — a code
resolves only when it is the unique match in the game — is the right one.
Candidate construction is therefore a search accelerator (generate candidates,
check existence in the day's catalog), never a substitute for the catalog.

## What it would take to build

Small-to-medium; no new jobs, schedulers, or standing cost — the refresh keeps
riding inside the existing ownbettor-paper firing.

- `ev/ownbettor/propmap.py`: game-day-keyed refresh trigger; missing-game
  check; banking the catalog snapshot summary with the table; the knowledge
  layer as a separate small banked object (identities + registry), loaded
  alongside the table and merged, never overwritten by a day build.
- `ev/ownbettor/paper_job.py`: the unmapped-retry pass after a refresh;
  unmapped class recorded into the run summary and audit rows.
- `ev/ownbettor/runner.py` / `audit.py`: carry the failure class on the
  intent_failed row (today it records only REJ_UNMAPPED).
- Tests alongside the existing propmap suite (the AUT-11 build shipped 20;
  expect a similar count for retry + classification + knowledge-merge).
- Rough size: a few hundred lines plus tests — comparable to the wiring half of
  the original AUT-11 build, well under the original build's total.

## Risks and open questions

- **LINE_MISS is a doctrine question, not a bug.** 37 of 137 unmapped signals
  (27%) died on ladder parity. Any bridging (betting the adjacent rung) changes
  the proposition and the price the signal was gated on. If Luc ever wants that
  class in play, it needs its own ruling and its own pricing treatment; this
  design deliberately leaves it unmapped and measured.
- **NHL SOG is an upstream scope question.** AUT-01 keeps emitting a family
  Kalshi cannot take (75 of 116 signals on Nov 21; 257 of 257 unmapped
  lifetime through Nov 21). Whether the stream keeps the family for other
  venues is AUT-01's call; for AUT-11 it is a permanent NOT_OFFERED and should
  be reported as its own line so it stops masquerading as a matching failure.
- **Posting-time evidence does not exist yet.** Until refreshes bank their
  catalog snapshots, "posted after the build" versus "posted after processing"
  cannot be separated for the snapshot-gap class. The design's banking change
  closes this from the day it ships.
- **Saves coverage is thin by Kalshi's design** (about two markets per game).
  Nothing in this design changes that; saves signals will mostly classify as
  player-not-listed or line-not-on-ladder on any given night.
- **The no-book wall is untouched by all of this.** Even at the measured
  ceiling, mapped signals still need a resting book to fill against; on Nov 20
  that wall, not mapping, stopped the majority of the day's signals.

## What stays unchanged

Paper only. AUT-09's four live locks untouched. AUT-01, PRD-04, and RES-11
untouched. The strict fail-closed doctrine stands: no fuzzy matching, no
guessed tickers, no neighboring-line substitutions. The table remains a derived
artifact built only from Kalshi's own verified market metadata.

## Where this lands against the two proposals on the table

- Argon's append-only master, as stated, would fix almost nothing measurable:
  it addresses shrinkage, but shrinkage itself never directly lost a signal —
  the losses came from single-day snapshots judged once (timing) and from
  Kalshi's catalog (existence and ladder parity). Append-only is adopted in
  this design, but aimed at the layer where accumulation is real: identity and
  registry knowledge.
- Iggy's working hypothesis (entries are expiring per-game listings; durable
  layer is identity knowledge plus live resolution) is confirmed in its first
  half and corrected in its emphasis: identity turned out to be the one thing
  that never failed (NAME_MISS = 0), so the design's weight sits on judgment
  timing (coverage-keyed refresh, missing-game check, retry) and on keeping
  the ceiling measured, with the knowledge layer as the append-only asset.
