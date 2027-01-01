# Prop trunk top-up (OPS-226 / OPS-40 pipeline) — Jan 1, 2027

## Plain summary

The player-form inputs behind the rebounds/assists/threes prop models (the
ENGINE-01 trunk) stopped at Dec 1, 2026. They now run through Dec 30, 2026:
186 more games and 4,063 more player-game rows are banked, every check the
pipeline owns passes, and the Jan 1 and Jan 2 serving artifacts were rebuilt
on the fresher inputs. Served numbers moved a lot, and the moves check out
against what actually happened in December. One slate is still missing:
Dec 31's nine games exist in no upstream copy yet (details at the end).

Approved by Luc's tap on Jan 1, 2027. Lane: PROP-TRUNK-TOPUP-2027-01-01.

## The cutoff, verified from the data

Before the run, all four trunk tables stopped at 2026-12-01 (team_game max
game_date, priors_v2_snapshots max game_date, priors_v2_final max last_date
all 2026-12-01), and every serving artifact in use carried
states_asof = 2026-12-01. The scoping report's claim was exact.

## Route used (the established one, no substitutes)

The OPS-40 trunk-forward-extension pipeline, rerun per its own TOPUP.md:

1. Sources refreshed first. The WalrusQuant sportsleader files (the truth
   set and fallback source, github.com/WalrusQuant/sportsleader-data
   nightly GitHub Releases) were re-downloaded from the Dec 31, 2026
   nightly rebuild (assets stamped 2026-12-31T10:17Z) and installed over
   the Dec 2 snapshot (old copies kept in trunk-forward-extension/work/
   as .20261202.bak). Overlap check before installing: all 311 previously
   completed games carry identical finals in both snapshots; the only
   differences are 11 Dec 2 games that were unfinished in the old
   snapshot. The box master needed no download: the freshest copy on the
   machine (~/workspace/mod04d-data/player_boxscores_master.csv, the
   eoinamoore-master lineage) already covers master-dated games through
   Dec 27, and the build's picker chose it on its own rule.
2. ESPN scoreboard cache extended to Dec 31
   (fetch_espn_q3.py --end 2026-12-31; 506 games cached, including the
   Dec 31 finals and Q3 splits, ready for the next rerun).
3. build_extension_data.py: 497 completed truth games (Oct 20 - Dec 30),
   496 banked. Finals cross-checked against ESPN 497/497 with zero
   mismatches and against games.parquet 286/286. 379 games bridged to the
   box master (8,202 player rows), 121 games banked from the WalrusQuant
   logs (2,733 rows; the master's known partial slates plus Dec 28-30,
   past the master's edge). Cross-source agreement on all 10,935 rows
   held at the Dec 2 build's levels or better: points 99.95% (was
   99.91%), rebounds 98.75% (98.72%), assists 99.58% (99.58%), minutes
   within one minute 100%. Possessions formula vs counted: MAE 2.01,
   same as December's build. The one quarantine is unchanged: Nov 2,
   2026, Indiana vs Atlanta (22600160), validated in neither source,
   quarantined since the Dec 3 build and still in no table.
4. extend_trunk.py installed the season: player_game_repaired 119,217 ->
   123,280 rows; team_game 11,130 -> 11,502; snapshots and T2 rows
   119,217 -> 123,280; priors_v2_final 937 -> 946 players. Its built-in
   guard passed: every pre-existing row in all three derived tables
   reproduces with maximum difference 0.0, and the refit parameters come
   back digit-for-digit (T1 halflife 25, HCA 2.5093647265417407,
   sigma_global 13.723946620286494).
5. The frozen trunk validator (trunk_contract_check.py, unmodified):
   VALIDATOR: ALL PASS, all 21 checks.

New end state: the trunk covers completed games through **Dec 30, 2026**.

## Integrity checks (run before anything consumed the new trunk)

- Continuity, Dec 1-31: trunk game counts match the ESPN scoreboard
  count on every date, Dec 1 through Dec 30, game for game (Dec 9 and
  Dec 24 are genuinely dark: ESPN lists zero games on both). The only
  two gaps in the whole extension window are the pre-existing Nov 2
  quarantine (1 game) and Dec 31 (9 games, upstream not yet published).
- Duplicates: zero duplicate (game, person) rows in player_game, zero
  duplicate (game, team) rows in team_game, exactly one priors_v2_final
  row per player.
- Player identity: the extension feeds the same id space (archive ids
  plus the persisted synthetic ids in synthetic_person_ids.json; 7
  genuinely new December players took the next synthetic ids, total 66).
  No extension full name maps to more than one person_id. Of 943 players
  with named rows, 935 have exactly one normalized surname across all
  their rows; the 8 exceptions are suffix/diacritic variants of the same
  person (Butler / Butler III, Portis / Portis Jr., Poeltl / Pöltl,
  Boston / Boston Jr., Jemison / Jemison III), the naming classes the
  serving matcher already handles, not cross-person collisions.
- Spot check against an independent record (Basketball-Reference game
  logs, which share no pipeline with the master or WalrusQuant):
  five players, all their Dec 2-30 games, 60 games compared.
  Points: exact in 60 of 60. Assists: exact in 60 of 60. Rebounds: exact
  in 56 of 60; the four misses are each off by exactly one (Giannis
  Antetokounmpo Dec 12 and Dec 14, one each way; Victor Wembanyama
  Dec 13; Julius Randle Dec 16), the single-credit scorer disagreement
  class, netting to zero across the four. Minutes: exact to the second
  in 54 of 60; the other six are WalrusQuant-route rows on or after
  Dec 27 and are whole-minute rounded (never off by more than 0.42
  minutes), the fallback source's documented coarseness. Game sets are
  identical for all five players; the one extra trunk row is the
  Dec 11 NBA Cup Championship (San Antonio at Boston), a real played
  game that Basketball-Reference excludes from regular-season logs by
  its own convention while ESPN and the trunk carry it.

## Serving artifacts rebuilt, and what moved

The generator (prop-model-serving/prop_forward.py) is byte-identical to
the Dec 29 original; the name-matching fix lane had not landed any
generator change as of this run, so the current generator was used
as-is. Rebuilt artifacts (live in mak02-participation-s2/prop_serving/,
picked up by the runner on mtime, no restart made):

- serving_2027-01-01.json: states_asof 2026-12-01 -> 2026-12-30;
  rostered players 175 -> 193; all three families priced for every row;
  injuries_status ok.
- serving_2027-01-02.json: states_asof 2026-12-01 -> 2026-12-30;
  rostered players 286 -> 323; all three families priced; injuries ok.

Material move = expected minutes shifting at least 2.0, or any family's
per-36 rate shifting at least 1.0. On the Jan 1 slate 115 of 171
returning players (67%) moved materially; on Jan 2, 196 of 279 (70%).
Median absolute minutes move is about 1.9 minutes on both slates. That
scale is what a month of missing form should produce, and the movers
check out two ways:

- Their own December: Baba Miller's actual minutes went 7.7 -> 20.4 per
  game in December (served 6.2 -> 15.7); Javonte Green collapsed to 8.3
  minutes a game (served 16.6 -> 9.1); Sion James lost his starting job
  and halved his minutes (served 21.9 -> 12.6); Jalen Pickett's assists
  went 1.7 -> 4.8 a game (his served assist rate rose the most on the
  Jan 1 slate).
- Roster depth returning: three Hawks starters (Jalen Johnson, Dyson
  Daniels, Onyeka Okongwu) each dropped 8-10 served minutes on Jan 2
  despite flat-to-rising actual minutes. The cause is December data,
  not the models: the old artifact rostered only 11 Hawks because four
  teammates' last banked games fell outside the generator's 45-day
  roster lookback under the Dec 1 trunk. The minutes allocator divides
  exactly 240 minutes either way (team sums 240.9 before, 241.0 after),
  so the missing four players' minutes had been spread over the 11 who
  were rostered. With December banked, 15 Hawks are rostered and the
  starters' numbers come back to earth. This is precisely the error
  class the top-up exists to remove.

Full per-player diffs: trunk-forward-extension/work/
artifact_diff_2027-01-01.parquet and artifact_diff_2027-01-02.parquet.
Pre-top-up artifacts kept in trunk-forward-extension/work/
pretopup-artifacts/.

## The nightly cron

prop-serving-nightly-build (first run Jan 1, ~07:50 CT) reads the trunk
tables live through the unchanged generator, so the topped-up trunk
flows into its builds with **no change to its instructions**. Two
things to know:

- Its verification step quotes a plausible player-count range of
  175-286 from the pre-top-up artifacts. The topped-up Jan 2 artifact
  carries 323 players, above that range; a healthy build could draw a
  false failure alert until the range is widened (175-330 covers
  everything seen). The build itself is unaffected.
- The cron builds artifacts; it does not refresh the trunk. Dec 31's
  games enter the trunk only when the WalrusQuant nightly rebuild
  publishes them (expected ~10:17Z Jan 1, judging by the last two
  rebuild stamps) and someone reruns the four TOPUP commands
  (refresh WQ files, fetch_espn_q3.py --end 2026-12-31,
  build_extension_data.py, extend_trunk.py, then the validator). If
  that rerun lands before the cron's Jan 1 run (~13:50Z), the same
  cron run rebuilds the Jan 1 and Jan 2 artifacts on a Dec 31 trunk
  automatically. Until then, artifacts carry states_asof 2026-12-30:
  a two-day lag, not a month.

## What remains

1. Dec 31 slate (9 games): blocked only on the upstream WalrusQuant
   nightly rebuild; the ESPN side is already cached. Rerun steps are
   the four commands above; the pipeline is idempotent and re-asserts
   every older row before installing.
2. The Nov 2, 2026 Indiana-Atlanta game remains quarantined, as it has
   been since Dec 3; it predates this window and no December number
   depends on it.
