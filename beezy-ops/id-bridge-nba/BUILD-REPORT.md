# BNK-26: NBA player ID bridge (ESPN / NBA official / BettingPros)

Built Dec 2, 2026 (final run against the settled trunk-extension snapshot,
pg_ext.parquet written 2026-12-03 01:18:59 UTC). Builder: `build_bridge.py`
in this folder, rerunnable end to end. It reads the ESPN play-by-play bank
and the trunk extension as found at run time and never writes to either.

## What this is

Three id spaces that share no values at all: ESPN athlete ids (the
play-by-play bank, BNK-25), NBA official person_ids (the duck02 archive and
the ENGINE-01 trunk, extended to 2026-27 by the trunk-forward-extension
lane), and BettingPros player_ids (the banked library, BNK-13/17/24 line).
This bridge is the verified crosswalk between them. A row exists only where
recorded same-game evidence supports it. Nothing was fuzzy matched.

## Method

1. Games are bridged first. Each ESPN summary game is matched to a trunk
   game on home abbreviation, away abbreviation, and both final scores,
   with the date allowed to move by at most one day (the trunk convention:
   source dates run a day behind for most games, scores are the validator).
   BettingPros events are attached to the same bridged games on scheduled
   date (plus or minus one day) and home/away abbreviations.
2. Inside one bridged game, a player pair earns evidence when the
   normalized name is unique on both sides of that game. For ESPN against
   NBA the uniqueness scope is team plus name. For pairs involving
   BettingPros the scope is name within the event, because the library's
   `team` column is the player's current team, not his game-date team, and
   is never used for identity.
3. A pair is accepted when it has at least one evidence game and neither
   id ever earns unique evidence for a different partner in any game.
   Anything else lands in `unresolved.csv` with a named reason. There is
   no silent fallback and no league-wide name join anywhere in the build.
4. Name normalization, applied identically to all three sources: fold
   diacritics to ASCII, split hyphens to spaces, strip periods and
   apostrophes, lowercase and collapse whitespace, strip generational
   suffixes (Jr., Sr., II, III, IV, V). Decision-class counts over the
   19,414 name instances processed: whitespace/case 19,414;
   punctuation removed 1,499 (for example "De'Aaron Fox" to "DeAaron
   Fox"); suffix stripped 1,209 ("Ron Harper Jr.", "Ronald Holland II");
   hyphen split 398 ("Karl-Anthony Towns", "Shai Gilgeous-Alexander");
   diacritics folded 178 ("Nikola Jokic", "Luka Doncic", "Alperen Sengun"
   in their accented spellings).

## Coverage (denominators stated, all verified from the output files)

- Games: 311 ESPN games in the bank; 310 bridged to trunk games on exact
  finals (99.7 percent). The one unbridged game is ESPN 401909909,
  Indiana vs Atlanta on Nov 2, 2026 (104 to 108), which has no counterpart
  in the trunk extension's 310-game set. Recorded in `game_bridge.csv`.
- ESPN to NBA: 485 of 505 distinct ESPN players carry an NBA person_id
  (96.0 percent). Of those 485, 426 are official NBA ids and 59 are the
  trunk extension's synthetic ids (9,000,001 and up, its placeholders for
  genuinely new players who have no official id yet), flagged per row in
  the crosswalk column `nba_id_is_synthetic`. Median evidence per accepted
  ESPN to NBA pair: 16 games.
- NBA to ESPN: all 485 distinct NBA players appearing in bridged games are
  matched (100 percent of that denominator).
- ESPN to BettingPros: 333 of 505 (65.9 percent). The gap is mostly
  structural: BettingPros lists props for only 342 distinct players across
  the bridged events, so most deep-bench and two-way players have no
  BettingPros id to find.
- BettingPros to NBA: 333 direct same-game pairs accepted, covering 333
  of the 342 BettingPros players in bridged events (97.4 percent). All
  333 also carry the matching ESPN link, and for every one of the 333 the
  direct NBA to BettingPros evidence and the through-ESPN route name the
  same partner. Three-way consistency holds on the full matched set.
- Independent validation: for accepted ESPN to NBA pairs, the player's
  points in the ESPN box score and in the trunk record agree exactly in
  6,862 of 6,872 evidence player-games (99.85 percent). The 10 disagreements
  are single-game stat-line differences between the two published boxes,
  not identity errors (a wrong identity would disagree at career scale,
  not on 0.15 percent of games).

## Unresolved and ambiguous (335 rows in unresolved.csv, every one with a reason)

- 20 ESPN players have no NBA link: their normalized name earned no unique
  same-game partner. The list is mostly fringe and two-way players whose
  ESPN box-score rows are largely did-not-play listings with no played row
  on the trunk side (Blake Hinson, Arthur Kaluma, Khalifa Diop, Cormac
  Ryan, Vladislav Goldin), plus a few rotation names to recheck on the
  next rerun once more trunk games bank (Kevin Porter Jr., Kam Jones,
  Orlando Robinson, Jalen Wilson, Amari Williams, Kevin McCullar Jr.).
- 152 matched players have no BettingPros link because BettingPros never
  listed them in a bridged event. Expected, not a defect.
- 9 BettingPros players are unmatched: Tobias Harris, Zion Williamson,
  Donte DiVincenzo, Bennedict Mathurin, Jeremiah Fears, Trey Murphy III,
  Dejounte Murray, Herbert Jones, Emanuel Sharpe. Each appears in only
  one or two bridged events, the signature of a player listed for props in
  a game he did not play (injury or scratch), so no box-score evidence
  exists. Correctly left unlinked rather than name-joined.
- Zero conflicting pairs survive in the final snapshot. That was not true
  mid-build: an earlier, superseded trunk snapshot carried person_id
  1629650 under two names (Mikel Brown Jr. and Maliq Brown) and 1641706
  under two names (Brandon Miller and Baba Miller), and the bridge's
  conflict rule caught all four pairings and refused them instead of
  picking one. The settled trunk files no longer contain those rows. This
  is the concrete case for the no-silent-matching rule: a name join would
  have welded two different players onto one id without any signal.

## The old method, measured (name plus date, league-wide)

The historical BettingPros join was re-derived by normalized name and date
alone. Replayed against this bridge on the same window:

- ESPN to NBA: name plus date returns a unique candidate for 6,874 of
  8,181 player-games in bridged games, and every one agrees with the
  bridge. It returns no candidate at all for 1,307 player-games (16.0
  percent), and it can never flag a collision, because it never looks at
  the game.
- BettingPros to NBA: unique and agreeing on 4,112 of 4,337 player-events,
  silent on 225 (5.2 percent, again mostly players who did not play),
  never wrong and never ambiguous in this window.

Fair summary: in this window name plus date was not often wrong; it was
often silent, and it produces no evidence record, no conflict detection,
and no way to tell a welded id from a real one. The same-game method
resolves strictly more (it is what turns the 485 and 333 above into
auditable pairs with game counts) and, as the mid-build snapshot showed,
refuses the cases name plus date would have absorbed without a trace.

## Files

- `crosswalk.parquet` and `crosswalk.csv`: one row per ESPN player (505)
  with espn_id, nba_id, bp_id, display name, the synthetic-id flag,
  evidence type per link, and evidence game counts per pair
  (espn_nba_games, espn_bp_games, nba_bp_games).
- `nba_bp_pairs.csv`: the 333 direct NBA to BettingPros pairs with names
  and evidence counts.
- `unresolved.csv`: 335 rows across the three sources, each with the
  missing link, the reason class, and the detail behind it.
- `game_bridge.csv`: all 311 ESPN games with their trunk game id, finals,
  and bridge status.
- `stats.json`: every number in this report, as produced by the run.
- `build_bridge.py`: the rerunnable builder.

## Reuse: the pattern for other leagues and sources

1. Bridge the games before the players, on the hardest shared facts
   available (final scores beat dates; dates are allowed to slip by the
   source's known bias, never trusted exactly).
2. Earn player evidence only inside a shared game, with the name unique
   on both sides within the tightest scope the source honestly supports
   (team plus name when game-date team is real, name within event when
   it is not).
3. Accept a pair only when no conflicting unique evidence exists anywhere.
   Conflicts are output, not errors to be averaged away.
4. Normalize names once, identically for every source, and log each
   normalization class with counts and examples.
5. Validate accepted pairs on an independent stat the sources share
   (here, points) and report the agreement rate.
6. Replay the cheap legacy join against the bridge and publish where it
   is silent, ambiguous, or wrong, so the bridge's added value is a
   number and not a claim.
7. Flag placeholder id spaces (here, synthetic ids at 9,000,001 and up)
   in the crosswalk itself, so no consumer mistakes them for official ids.

Known limits: the bridge covers the 2026-27 window the play-by-play bank
covers; it extends itself on each rerun as the nightly capture and the
trunk extension bank more games. Historical ESPN ids (pre-2026-27) are
out of scope because no historical ESPN box-score bank exists on this
machine. The 20 unmatched ESPN players and the one unbridged game are the
standing recheck list for the next run.
