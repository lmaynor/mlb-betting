# Possession Parser Trap Checklist — NBA playbyplayv3 / cdnnba

Purpose: the rules our play-by-play parser must follow so the segmented
possession file can be trusted as the training substrate for the
possession-level Monte Carlo engine (one joint margin/total distribution
pricing moneyline, spread, and total). Every trap below is a way the raw
feeds quietly lie. "Silently" is the operative word: none of these raise
an error; all of them corrupt state the engine prices from.

Provenance and terms:

- Data: shufinskiy/nba_data (Apache-2.0), families `nbastatsv3` (primary)
  and `cdnnba` (reference), 2022-23 through 2025-26, regular season and
  playoffs. Completeness verified: exactly 1,230 regular-season games in
  both the 2022-23 and 2025-26 v3 files.
- Event-taxonomy design reference: the SportsModels.Basketball project
  (no license; design-only borrowing). Everything here is restated in our
  own words and implemented in our own code; nothing is copied.
- Validator: `validate_possessions.py` in this directory implements the
  checks cited as C-/R-numbers below. A trap is not "handled" until its
  check passes on real output.

## Engine state variables at risk

The simulator carries, per possession: **possession** (which team, since
when), **shot clock**, **ft_pending** (an unfinished free-throw trip),
**team fouls / bonus**, **timeouts remaining**, and **starters on court**
(both fives). Each trap names the variables it corrupts. A corruption in
any of them is not a cosmetic data issue; it reprices every path the
Monte Carlo walks from that state.

## Source dialects: v3-derived vs cdnnba-referenced games

Two handling tiers, decided per game by whether a cdnnba twin exists:

- **cdnnba-referenced games** (all four training seasons, regular season
  and playoffs, in the adopted dataset): the CDN feed carries a
  per-action `possession` team field, true per-action UTC timestamps
  (`timeActual`), and credit attribution (assist / steal / block / foul
  drawn / jump-ball winner) as columns on the primary action row rather
  than as auxiliary rows. Our v3-derived segmentation for these games is
  *scored* against the cdnnba `possession` field (validator C-17):
  per-game possession counts and action-level offense agreement are
  reported, and a game that disagrees materially is quarantined from
  training until the divergence is explained.
- **v3-only games** (the 2026-27 year-to-date holdout from our own
  capture, and any game missing a cdnnba twin): segmentation is fully
  derived by the stitcher. Ordering is `(actionNumber, actionId)` only —
  v3 has no per-action UTC timestamp and one must never be fabricated.
  Validation is internal consistency only (checks C-01..C-16, R-01..R-03).
  These games are flagged derivation-only in QC so downstream consumers
  can weight or exclude them.

Note the dialect traps run both ways: cdnnba action types are lowercase
(`2pt`, `3pt`, `rebound`, `jumpball`) with shot style in `subType`, and
its `actionNumber` series is the CDN's own — the join to v3 is on
`(gameId, actionNumber)` and is a correspondence, not an identity.
Auxiliary credit rows (Trap 1) are a v3-only disease; cdnnba never has
them, which is precisely what makes it a clean reference.

Two cdnnba semantics measured on the 2025-26 file, both load-bearing
for anyone using it as the reference:

- **Its `possession` field is post-action on change-of-possession
  rows.** A defensive-rebound row already shows the *new* team, while
  our stitcher books that row as the last event of the *old*
  possession. Compared naively, action-level agreement is only 82.3%;
  adjusted for that one boundary convention (a terminal event also
  agrees when the reference shows the next possession's offense), it is
  **99.5%**, and per-game possession counts differ by 1.48 on average
  with 1,151 of 1,230 games within ±3. Never score a v3 parse against
  this field without the boundary adjustment.
- **`timeActual` is not monotonic in stream order.** Roughly 16% of
  adjacent pairs (by `orderNumber`) have decreasing timestamps — the
  CDN backfills and edits rows after the fact. Sequence cdnnba by
  `orderNumber`; use `timeActual` as the per-action timestamp, never
  as the sort key.

---

## The traps

### T-01 — Auxiliary block/steal credit rows (empty `actionType`)

- **Raw behavior:** In nbastatsv3 2025-26, 32,622 rows (5.2% of the file)
  have an empty `actionType`. They are not plays. Each is a credit line
  for a block or a steal ("Sengun STEAL (1 STL)") that belongs to the
  shot or turnover row next to it, and it reuses that row's
  `actionNumber`. Assist credits ride inside the made-shot description
  text ("(24 AST)") in this source rather than as separate rows.
- **Silently breaks:** *possession, shot clock.* Counted as events, they
  invent plays inside a possession, inflate event counts, and can be
  mistaken for possession-ending actions.
- **Handling rule:** A row with empty `actionType` is typed from its
  description into an annotation (BLOCK / STEAL / ASSIST), flagged
  `is_annotation`, given zero points, and never allowed to open, close,
  or extend a possession. It attaches to the primary row sharing its
  `(gameId, actionNumber)`.
- **Verify:** C-01 (annotations carry no points; every BLOCK pairs with
  a missed FG and every STEAL with a turnover at the same game/clock;
  annotations are never the terminal event of a possession) and R-01
  (events annotation count equals the raw empty-`actionType` count).

### T-02 — Blank-result team heaves

- **Raw behavior:** End-of-period team heaves arrive as their own action
  type (`actionType = "Heave"`, `subType = "Team Field Goal Attempt"`,
  description just "<TEAM> Heave") with `shotResult` blank, `shotValue`
  0, and `personId` 0. 1,094 of them in 2025-26. The feed genuinely does
  not say whether the shot went in or what it was worth. Under the
  league's 2025-26 heave rule these attempts are charged to the team,
  never to a player. **Season scope:** the separate `Heave` action type
  exists only in the 2025-26 file (verified zero rows in 2022-23,
  2023-24, and 2024-25) — it arrives with the rule change. In earlier
  seasons the same attempts ride inside ordinary field-goal rows and
  need no special handling; do not go hunting for them there.
- **Silently breaks:** *possession.* Two failure modes, both bad:
  manufacturing a missed three (invents an attempt, a rebound chance,
  and a shot-clock reset that never happened) or dropping the row into
  an unclassified bucket (the attempt, and the possession context
  around it, vanishes from the record).
- **Handling rule:** Map to a field-goal attempt event with **team**
  attempt credit, no shooter, and result/value explicitly **unresolved**
  — never a fabricated miss. The possession closes by the period end or
  the next recognized event exactly as it would have anyway. The engine
  treats unresolved team heaves as their own end-of-period attempt
  class, outside player attempt accounting. Detection must key on the
  action type / subtype, not the description text alone: one 2025-26
  row (game 22500119) carries the subtype string itself as its
  description ("Team Field Goal Attempt", no "Heave" anywhere), and a
  description search misses exactly that row (1,093 found of 1,094).
- **Verify:** C-04. **Current status: FAILING.** Our builder currently
  types all 1,093 as `OTHER` (attempt dropped). Fix belongs in the
  builder's action-type map; this checklist is the spec for it.

### T-03 — `actionNumber` is not an identifier

- **Raw behavior:** `actionNumber` repeats within a game — every
  auxiliary row (T-01) shares its primary row's number, and the feed
  occasionally reuses numbers elsewhere. `actionId` is the unique row
  key (verified: zero duplicate `(gameId, actionId)` pairs and zero
  exact duplicate rows in 2025-26).
- **Silently breaks:** *possession* (ordering and joins). Any dedupe,
  join, or sort keyed on `actionNumber` alone drops real rows or
  scrambles same-clock order.
- **Handling rule:** Identity is `(gameId, actionId)`. Sort is the
  stable `(actionNumber, actionId)` pair. `actionNumber` is an ordering
  hint and a cross-feed correspondence key (cdnnba), nothing more.
  Exact duplicate rows contribute no second event; a row whose
  `actionId` conflicts with retained content stays unresolved and is
  reported, never silently merged.
- **Verify:** C-02 (duplicate-number groups are all explainable as one
  primary row plus annotations), C-03 (actionId uniqueness, exact
  duplicates), R-03.

### T-04 — Same-clock substitution batches and non-chronological rows

- **Raw behavior:** Substitutions arrive in batches at a single clock
  (up to 10 rows at one timestamp in 2025-26; 16,972 multi-row batches),
  and around stoppages the v3 row order is not strictly chronological:
  a substitution row carrying its true clock can appear in the stream
  after plays that happened later in game time. Between-period
  substitutions are not reliably recorded at all.
- **Silently breaks:** *starters on court.* Applying subs in raw row
  order puts the wrong five on the floor for real plays; guessing an
  order inside a same-clock batch invents stints that never existed.
- **Handling rule:** Apply each substitution at its clock position, not
  its row position (any unapplied sub from an earlier period, or the
  same period at a strictly greater clock, is applied before the event
  being processed). A same-clock batch is evaluated by **net
  membership**: round trips within the batch create no intermediate
  stint and no invented order. If the incoming player cannot be
  resolved uniquely from the description token, mark the lineup
  unresolved for the affected stretch — never guess.
- **Verify:** C-05 (lineup resolution rate, on-court size distribution,
  unresolved incoming-player share, batch census).

### T-05 — Player-vs-team credit (rebounds, turnovers, attempts)

- **Raw behavior:** Team rebounds arrive with the *team's* id in the
  `personId` field and `teamId` blank (21,900 in 2025-26). Team
  turnovers (shot-clock violations and the like) carry `personId` 0
  (1,759). Team heaves carry `personId` 0 (T-02).
- **Silently breaks:** *possession* attribution and every player-level
  aggregate. Read naively, a team rebound becomes a rebound by a
  nonexistent player wearing a team id, and the offensive/defensive
  classification the shot clock depends on is lost.
- **Handling rule:** Credit is a mandatory, explicit split on every
  attempt, rebound, and turnover: player or team, never implied. A
  `personId` that is actually a team id is normalized to `person_id =
  0`, the team id moved to `team_id`, and the row flagged team-credit.
  Never substitute 0 or a team id as a *player* identity anywhere else.
- **Verify:** C-12 (team-rebound flag agrees exactly with
  `person_id = 0`; offensive/defensive classification is never null),
  C-04 (team heaves carry no player credit).

### T-06 — Player heaves are a modifier, not an event type

- **Raw behavior:** A player-credited buzzer heave is an ordinary field
  goal row (jump shot, long `shotDistance`, seconds on the clock). Only
  the team-credited variant gets its own action type (T-02).
- **Silently breaks:** the engine's end-of-period regime, if heaves are
  either double-counted as a separate class or folded invisibly into
  ordinary shot selection.
- **Handling rule:** Player heaves stay in the field-goal stream as
  normal attempts. Any heave flag for modeling is *derived* downstream
  (distance and clock), never a parser event type, and never strips a
  recorded player's made-shot credit.
- **Verify:** C-04 counts player-credited FG rows only for the T-02
  credit check; no separate heave event type exists in the schema.

### T-07 — Free throws: per-attempt rows, result only in text, cause is mandatory

- **Raw behavior:** Every free throw is its own row. `shotResult` is
  blank on free-throw rows; make/miss exists only in the description
  ("MISS ..." prefix). The `subType` usually carries the numbering
  ("Free Throw 1 of 2"), but technical free throws can be unnumbered
  (1,084 rows in 2025-26 have no `k of n`, and every one of them is a
  technical). The *cause* of the trip — shooting foul, and-one,
  technical, flagrant, clear-path, away-from-play — is spread across
  the subtype and the causal foul's row.
- **Silently breaks:** *ft_pending* and *possession.* Without per-attempt
  numbering the engine cannot know a trip is unfinished; without the
  cause it cannot know whether the ball changes hands, stays, or was
  never live (a technical).
- **Handling rule:** One event per attempt. `ft_made` is parsed from
  the description. `ft_k`/`ft_n` come from the subtype; null numbering
  is permitted **only** for technicals and means "unresolved," never
  zero. Every free throw carries a cause category; unresolved cause is
  an explicit value, not a default to "standard." The causal foul is
  part of the trip's identity — see the adoption note below on storing
  an explicit parent-foul link.
- **Verify:** C-06 (numbering completeness by kind; `ft_k <= ft_n`),
  C-07 (only technicals float unattached to a possession).

### T-08 — Free-throw trip endings decide possession four different ways

- **Raw behavior:** A made final attempt flips possession. A missed
  final attempt is a live rebound — possession continues or flips with
  the rebound, not with the miss. An and-one keeps the trip inside the
  field goal's possession. Flagrant and clear-path trips *retain*
  possession after the throws. Technical free throws never touch
  possession at all, and a technical made by the team that does not
  hold the ball scores a point that belongs to no possession.
- **Silently breaks:** *possession, ft_pending.* Closing the possession
  at the last free throw regardless of outcome is the single easiest
  way to mis-segment a game.
- **Handling rule:** The stitcher closes or retains strictly by cause
  and outcome (made → flip on the throw; missed → pending rebound;
  flagrant/clear-path → retained; and-one → same possession as the
  basket). Technical points scored by the non-possessing team are
  booked as **orphan points** against the game, never forced into the
  open possession's total.
- **Verify:** C-08 (possession points + orphan technicals reconcile to
  the final score for every game and team; event-vs-possession point
  mismatches are all explainable as orphan technicals), C-07.

### T-09 — Blank running scores, and scores that occasionally go backwards

- **Raw behavior:** `scoreHome`/`scoreAway` are blank on 74% of rows
  (460,296 of 621,887 in 2025-26) — every non-scoring row. And the
  running score occasionally *decreases* (261 home and 271 away
  decreases in 2025-26): the feed issues corrections.
- **Silently breaks:** *score margin* — the engine's core state. Reading
  blanks as zeros resets the game to 0-0 mid-stream; ignoring
  corrections leaves phantom points in the margin.
- **Handling rule:** Forward-fill the running score within a game only,
  seeded 0-0, never across games. Derive an event's points from the
  score delta *cross-checked* against the action type and description
  (a "3PT" make whose delta says 2 is a data defect to flag, not to
  average). Corrections are absorbed into the carried score; no
  synthetic adjustment event is ever invented. Measured consequence:
  because corrections move the score without an action, action-derived
  points exceed the official final by exactly the correction amount in
  a small tail of games (22 of 2,460 game-teams in 2025-26, each by
  exactly one point). The validator treats a points-reconciliation
  mismatch as explained when it is within the game's total downward
  correction for that team (C-08); anything larger is a real leak.
- **Verify:** C-09 (no null scores after fill; decreases counted and
  reported as known feed corrections), C-08.

### T-10 — Goaltending and violation rows never score twice

- **Raw behavior:** A defensive goaltend is a made field goal plus a
  violation row that refers to it. Other violations (shot-clock aside,
  which surfaces as a team turnover) ride along with the play they
  belong to.
- **Silently breaks:** *possession* points — one basket counted as two
  scoring events.
- **Handling rule:** Points come from the made shot, once. A violation
  event carries zero points and neither opens nor closes a possession
  by itself.
- **Verify:** C-13 (violation rows with points > 0 must be zero;
  currently zero in 2025-26).

### T-11 — Team-foul counting: which fouls increment the counter

- **Raw behavior:** Foul rows carry fine-grained kinds (shooting,
  personal, take, charge, loose-ball, clear-path, flagrant, technical,
  double, away-from-play, three-second, inbound...). Not all of them
  are team fouls for penalty purposes, and the boundary is a rulebook
  question, not a data question.
- **Silently breaks:** *team fouls / bonus* — a wrong counter puts the
  offense in the bonus early or late, which reprices every late-period
  possession.
- **Handling rule (ours, current):** the builder counts shooting,
  personal, take, offensive, charge, loose-ball, clear-path, flagrant,
  away-from-play, double-personal, and inbound fouls as team fouls;
  technicals and defensive three-seconds do not increment. The period
  counter resets each period; the last-two-minutes rule (bonus on the
  second team foul inside the final 2:00 of the 4th/overtime if the
  team is not already in the penalty) is applied on top.
- **Open discrepancy — flagged, not settled:** the reference design,
  checked against box-score team-foul totals on its pilot games,
  reports that ordinary offensive and double-personal fouls do **not**
  increment its counters. Our builder counts both. One of the two
  conventions disagrees with the official box scores; settle it
  empirically against box-score team-foul totals for a sample of games
  before the engine's bonus logic is trusted. Until then the validator
  enforces only the one-directional implication (C-15): a defense with
  five counted fouls in a period must show the offense in the bonus.
- **Verify:** C-15, plus the box-score settlement test when run.

### T-12 — Double fouls charge two players; neither is "the fouled player"

- **Raw behavior:** Double personal and double technical rows name two
  charged participants. The second name is a second charged player, not
  a drawn foul.
- **Silently breaks:** *team fouls* and player foul state if the second
  participant is booked as the victim (foul drawn) instead of charged.
- **Handling rule:** Both participants are charged entries. A drawn-foul
  credit exists only where the feed states one. Technical and bench
  fouls never count as evidence a player was on the court (see the
  lineup method, step L-5).
- **Verify:** indirect — foul-kind census in the build QC; C-15 bounds.

### T-13 — Jump balls and the possession arrow

- **Raw behavior:** Held balls and period openings after the first are
  decided by the alternating-possession arrow, not by re-jumping.
  Jump-ball rows name the winner, but the arrow's state is nowhere in
  the v3 stream; it must be tracked (opening tip loser takes the first
  arrow, each held ball flips it).
- **Silently breaks:** *possession* at period starts and after held
  balls — exactly the moments a fresh possession's starting state is
  snapshotted.
- **Handling rule:** The stitcher opens a period's first possession for
  the team of the first recognized event and labels it via `started_by`;
  jump-ball rows attach to the open possession and never open or close
  one by themselves. Where a cdnnba twin exists, its `possession` field
  at period starts is the reference truth (C-17). Arrow reconstruction
  from v3 alone is **not assessed** by the current validator and is a
  known gap for v3-only games.
- **Verify:** C-17 where available; `started_by` census in build QC.

### T-14 — Timeout attribution lives in the description text

- **Raw behavior:** Timeout rows carry no team id; the charged team is
  named in the description ("Lakers Timeout: Regular"). Challenges and
  official/mandatory timeouts are subtypes of the same action type.
- **Silently breaks:** *timeouts remaining.* An unattributed timeout
  freezes a team's count at the wrong value for the rest of the game.
- **Handling rule:** Parse the charged team from the description
  nickname against the game's two teams; challenges do not decrement
  the count; a timeout that cannot be attributed is counted and
  reported, never silently dropped. (The builder currently starts each
  team at 7 and decrements non-challenge timeouts; mandatory-timeout
  charging is an approximation and is documented as such.)
- **Verify:** C-14 (unattributed timeout rows; currently zero in
  2025-26), C-15 (counts stay within 0..7).

### T-15 — Clock and order integrity

- **Raw behavior:** Clocks are ISO-8601 durations with hundredths
  (`PT06M40.00S`). Within a period, event clocks should be
  non-increasing in stream order — except substitution rows, which the
  feed positions by action order rather than clock (T-04).
- **Silently breaks:** *shot clock* derivation and possession durations
  (the builder clamps negative durations to zero, which hides ordering
  defects instead of surfacing them).
- **Handling rule:** Parse clocks to float seconds; keep tenths as the
  canonical same-clock grouping key. Report clock-order violations
  excluding substitution rows instead of clamping them away silently.
- **Verify:** C-16 (violation census), C-10 (zero-duration share).

### T-16 — Rebound classification is derived, and must never be null

- **Raw behavior:** v3 rebound rows do not state offensive/defensive.
  The classification is derived: the rebound is offensive iff the
  rebounding team took the most recent miss (field goal or non-technical
  free throw). Rebound subtype text alone does not settle it.
- **Silently breaks:** *shot clock* (an offensive rebound resets to 14;
  a defensive rebound starts a new possession) and *possession* itself.
- **Handling rule:** Derive from the most recent miss in the same game,
  in stream order. A rebound whose classification cannot be derived is
  a build failure, not a null to ship.
- **Verify:** C-12 (null classifications must be zero; currently zero).

### T-17 — Shot location and distance are unverified transforms

- **Raw behavior:** v3 carries legacy coordinates (`xLegacy`/`yLegacy`)
  whose scaling, origin, and orientation are not documented by the
  feed, plus a `shotDistance` field that does not always agree with the
  feet label in the description text.
- **Silently breaks:** nothing in the current engine state (location is
  not a v1 state variable) — listed so nobody builds on it casually.
- **Handling rule:** Do not populate transformed court locations until
  the transform is verified against a known game. Where distance is
  used, prefer the description's explicit feet label when it exactly
  corroborates the numeric field; otherwise treat distance as
  unresolved. The `shotdetail` family (adopted dataset) is the cleaner
  source when shot location becomes a model input.
- **Verify:** out of validator scope by design; noted here as a
  standing prohibition.

### T-18 — Administrative rows with no team (`teamId` 0)

- **Raw behavior:** A small number of rows carry no team at all. The
  observed case (game 22200323, 2022-23): an "Excess Timeout Turnover"
  row with `teamId` 0 — the charged team exists in reality (the team
  that burned the excess timeout) but the feed leaves the field blank.
  Period boundaries and replay rows also carry team 0 legitimately.
- **Silently breaks:** *possession.* Fed to the stitcher as an
  offensive event, the row opens a possession for "team 0" and closes
  it as a turnover: one phantom possession, one phantom possession
  flip, and a possession row the engine cannot price. Exactly one
  occurrence in 2022-23; zero points involved, pure structure damage.
- **Handling rule:** A core event (FG / FT / turnover / rebound) with
  `teamId` 0 must never open a possession. Resolve the charged team
  from context where the rules determine it (an excess-timeout
  turnover charges the team that called the timeout), or mark the
  event unattributed and exclude it from stitching while keeping it
  in the event stream. This trap is ours — the reference taxonomy
  does not document it; we found it via validator C-08/C-18.
- **Verify:** C-18 (possessions or core events with team 0 must be
  zero; currently exactly one in 2022-23, none in 2025-26).

---

## Lineup and stint reconstruction method (checklist)

Goal: the two on-court fives at every event, and therefore the
`starters_on_court` counts and `lineup_resolved` flag on every
possession snapshot. The reference method and our builder's method
differ; both are recorded so the difference is a decision, not a
surprise.

Reference method (design we adopt as the target):

- [ ] **L-1.** Seed period 1 from the box score's five starters per
      team. A bench player's listed position is not starter evidence;
      only the box score's explicit starter designation is.
- [ ] **L-2.** For later periods, establish the opening five by
      replaying substitutions forward from a corroborated anchor. An
      anchor is trustworthy only when period boundaries, five-player
      membership, actor checks, and full-game player-minute totals all
      agree.
- [ ] **L-3.** Corroborate against the alternate feed where it exists:
      cdnnba's per-action data during the game, and the CDN box score's
      final `oncourt` flags against the replayed final five. Those
      flags are a final snapshot only — never read them as a per-event
      lineup.
- [ ] **L-4.** Same-clock batches resolve by net membership (T-04). A
      player who subs out and back in at one clock has no intermediate
      stint.
- [ ] **L-5.** Actor check: every credited actor (shooter, assister,
      blocker, stealer, rebounder, turnover, ordinary personal foul —
      including defensive credits stored on the opponent's event) must
      be in the inferred five. A contradiction invalidates
      lineup-dependent state from that point until a corroborated
      period opening restores it. Technical, bench, and coach actions
      never establish on-court participation.
- [ ] **L-6.** Unknown is a state, not a failure to hide: when the five
      cannot be established, mark the stretch unresolved, keep scoring
      and possession checks running, and exclude lineup-dependent
      features for those possessions rather than padding to five.

Our builder's current method (divergence on record): each period's
starters are *inferred* from first evidence within the period (a player
whose first substitution touch is a sub-out, or who has playing events
before any sub-in, is starter-eligible), state resets at every period
boundary, and substitutions are applied at clock position per T-04.
Consequences measured by C-05 on 2025-26: only ~80% of possessions have
both fives resolved (period 1 itself is ~83%), most unresolved snapshots
show a four-man five (one starter missed), and a small number show six
(an over-inclusive inference). Moving Q1 seeding to box-score starters
(L-1) is the cheapest large fix and is recommended to the build lane.

## Adoption notes (design deltas worth taking)

1. **Parent-foul link on free throws.** The reference schema stores the
   causal foul's event id on every free-throw event. Ours infers trip
   membership inside the stitcher and stores no link. Adding
   `parent_foul_event_id` (or a trip id) to the events schema would
   make `ft_pending` auditable instead of inferred. Recommended for the
   next schema revision.
2. **Box-seeded Q1 starters** (L-1) over first-evidence inference.
3. **Settle the team-foul counter convention** (T-11) against box-score
   team foul totals before trusting bonus state.
4. **Heave mapping fix** (T-02): one line in the builder's action-type
   map plus an unresolved-result convention; the validator already
   fails without it.
5. **Reconstructed state stays a separate layer.** Running score,
   lineups, stints, possession, and foul totals are derived state over
   the canonical event stream — validated against the stream (this
   checklist), never edited into it.
