# Trunk forward extension: build report (OPS-40)

## Bottom line

The trunk now covers the 2026-27 NBA season through the Dec 1, 2026
slate, and the Dec 7-12 rebounds shadow race is unblocked. The race
row-builder, which resolved zero current-season tickers before this
build, now emits 157 of the 161 Dec 1 tickers, and the full race
wrapper banked the Dec 1 slate as a real scored day: 17,775 of 17,904
desk rows priced (99.28% hydration, was 0%), with 1,173 to 1,455 fires
banked per arm. Every pre-existing trunk row reproduces exactly
(maximum difference 0 across all three derived tables), and the frozen
trunk validator passes all of its checks on the extended tables.

## Rows banked, by table

Coverage: Oct 20 to Dec 1, 2026, regular season. 310 of the 311
completed games are banked; one game is quarantined (below).

| Table | Rows added | New total |
| --- | --- | --- |
| DUCK-02 player_game_repaired | 6,872 player-games | 119,217 |
| ENGINE-01 team_game | 620 team-games (310 games) | 11,130 |
| priors v2 snapshots | 6,872 | 119,217 |
| priors v2 final | 60 new players | 937 players |
| T1 game priors | 620 | 11,130 |
| T2 minutes mixture | 6,872 | 119,217 |

Player-game rows by source: 4,896 rows over 224 games from the box
master (the DUCK-02 pipeline's own source), 1,976 rows over 86 games
from the RES-36 WalrusQuant logs as a fallback (below).

## How the season was banked

The truth set is the 311 completed games in the WalrusQuant 2026-27
game file. Finals were cross-checked two independent ways with zero
mismatches: against games.parquet (286 games matched) and against a
fresh ESPN scoreboard pull for all 43 dates (311 games matched, and
the pull also supplied the Q3 linescores and period counts the trunk
needs). Games that also exist in games.parquet keep their official
NBA game ids; the other 25 carry documented synthetic ids from
926,000,001 up, used only inside the trunk.

The box master was bridged with the DUCK-02 rule (teams, date plus or
minus one day, team points sums exactly equal to the finals, unique
both ways), which validated 227 games. The master's current-season
feed turned out to carry partial records for the rest: in every copy
on this machine, 84 games have points sums short of the finals (whole
slates are affected, for example Nov 16-18). Those 84 games, plus 3
games whose master rows failed the minutes completeness gate, were
banked from the WalrusQuant logs instead, still points-validated,
against the independent ESPN scoreboard finals. WalrusQuant minutes
are whole minutes, so the completeness gate band for those games is
7.0 minutes instead of 1.0; the points gate stayed exact. One game
validated in neither source and is quarantined whole: Nov 2, 2026,
Indiana vs Atlanta (game 22600160), recorded in
work/quarantine_ext.parquet with both gate failures as its reasons.
It is in no table, and the ENGINE-01 quarantine manifest is untouched
(still exactly the 25 RUL-20261202 games).

Person ids were bridged by harvesting the master's own player UUIDs
against the archive (866 players uniquely, from 5,255 of 5,255
archive games bridged), then by full name against the impact priors
table. 59 players are genuinely new to the league (the 2026 rookie
class: Dybantsa, Boozer, Wilson, Acuff, Peat, Ament, and their
classmates) and carry synthetic ids from 9,000,001 up, persisted in
synthetic_person_ids.json so reruns reuse them. When the events
archive extends to 2026-27, those players get re-keyed to their real
NBA ids in one deliberate pass. One collision was caught and fixed
during the build: Baba Miller was initially merged into Brandon
Miller's state by a surname-plus-initial match. That rule now also
requires the candidate's last archive team to match, and the bridge
reads the pristine archive from this lane's backup so an installed
extension can never feed back into itself. A uniqueness assert on
(game, person) now guards every run.

## Validation results

- Score validation: finals mismatches 0 of 286 (games.parquet) and
  0 of 311 (ESPN scoreboard).
- WalrusQuant cross-check on all 6,872 banked rows: points agree
  99.91%, rebounds 98.72%, assists 99.58%, minutes within one minute
  100%.
- Team possessions from the box formula vs counted possessions on the
  570 team-games where both exist: mean absolute error 2.01.
- Replay fidelity: the extension re-derives the trunk by running
  patched copies of the original ENGINE-01 stage scripts (fitting
  logic byte-identical; only output paths and grading tails differ).
  All 112,345 old snapshot rows, 10,510 old T1 rows, and 112,345 old
  T2 rows reproduce with maximum difference 0. The fitted parameters
  reproduce the frozen metrics files exactly (T1: halflife 25, HCA
  2.5093647265417407, sigma_global 13.723946620286494, sigma_tot
  11.783426087274; T2 deltas, band sds, and the foul model match
  t2_metrics.json digit for digit).
- Frozen validator (trunk_contract_check.py, unmodified):
  VALIDATOR: ALL PASS, all 21 checks, including receipt hashes,
  minutes conservation, the priors harness join at 119,217 rows, T1
  rejects still exactly 4, T2 rejects 0, and extension games carrying
  no quarantine flags and no rejects.
- Receipts: appending player rows changed that one file, so its
  sha256 was re-recorded in engine-build/receipts.json; the other
  three DUCK-02 receipts were verified unchanged, and the original
  receipts file is preserved in this lane's backup. The Dec 3 frozen
  validator re-run will see a consistent set.

## Proof on the Dec 1, 2026 slate

Row-builder (proof_dec1_2026.py, same 161 tickers as the race prep
dry run): 157 EMITTED, 4 NO_PLAYER_IN_GAME (players not in that game's
box score), 0 NO_GAME. The dry run emitted 0.

Race wrapper, run exactly as a race day:
`race_day.py --date 2026-12-01 --outcomes-from-logs <sportsleader logs>`
banked under rebounds-shadow-arms/race_bank/2026-12-01/ as a real day
(mechanics_dry_run: false). Rows in 17,904; rows priced 17,775
(99.28% hydration); unpriced NO_REB_ROW fell from 17,904 to 129.
Fires banked: Challenger_B1 1,173, Challenger_B2 1,455,
Sensitivity_B3 1,444. The grade step skipped because the desk's
closing snapshots do not exist yet (next section), so the day banked
score-only with outcomes resolved from the logs.

## Closing snapshots (item 4, report only)

As of the final recheck on Dec 2, 2026 at about 7:29 PM CT,
closing_snapshots.jsonl still does not exist anywhere under
live-sniper-signals/nba, including the desk's configured output path
in props_taker_desk. The closing tracker's state file exists but
still reads {"games": {}} (13 bytes, unchanged since it was written).
Dec 2 games tipped from about 6:00 PM CT, so the tracker has emitted
nothing in its first evening so far. The desk was not touched.

## Known limits of the extension rows

- On-floor play-by-play columns (poss_on_floor and its siblings) are
  empty for extension rows: they cannot be derived from box scores,
  and no trunk consumer reads them.
- fta_nontech equals fta (neither source carries a technical-foul
  split; no trunk consumer reads it).
- Extension rows store the player's full name; the archive stores
  surname form for most rows. The row-builder matches on surname and
  tie-breaks on the full name, so this is safe.
- WalrusQuant-fallback games carry whole-minute playing time, so
  their minutes states are one rounding step coarser than
  master-sourced games.

## Files

- fetch_espn_q3.py: ESPN scoreboard pull (Q3 linescores, periods,
  finals), cached and rerunnable.
- build_extension_data.py: bridges and validates the season, writes
  work/pg_ext.parquet, work/tg_ext.parquet, work/quarantine_ext.parquet,
  work/bridge_report.json, synthetic_person_ids.json.
- extend_trunk.py: backs up the originals (backup/), appends the
  season to player_game and team_game, re-records the one changed
  receipt, replays the three ENGINE-01 stages into a staged directory,
  asserts old rows reproduce exactly, installs all four derived
  tables together.
- proof_dec1_2026.py: the row-builder proof above.
- TOPUP.md: rerun steps and cadence (each race eve Dec 6-11, then
  weekly).
- work/: bridge report, extension frames, staged tables, stage
  copies, extend summary, exploration and diagnostic scripts.

Registry: OPS-40 trunk-forward-extension.
