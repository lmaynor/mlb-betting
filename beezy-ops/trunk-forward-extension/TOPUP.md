# Trunk forward extension: top-up cadence and rerun steps

The extension is a standing pipeline, not a one-off. Rerun it whenever
the trunk needs to reach a newer slate: each race eve during the
Dec 7-12 rebounds shadow race (Dec 6, 7, 8, 9, 10, 11), then weekly,
and on any day a consumer reports NO_GAME for a current-season ticker.

## Rerun steps (in order)

1. Refresh the box master. The build picks the freshest copy of
   player_boxscores_master.csv among the known paths by (latest 2026
   date, row count) and logs its choice. If no copy covers the target
   slate yet, download a fresh copy of the master first (the pipeline's
   own source) into one of the known paths or a new lane folder and add
   the path to MASTER_CANDIDATES in build_extension_data.py.
2. Extend the ESPN scoreboard cache to the new end date:
   `~/.build1-venv/bin/python fetch_espn_q3.py --end <YYYY-MM-DD>`
   (cached days are reused; only new dates are fetched).
3. Rebuild the extension frames:
   `~/.build1-venv/bin/python build_extension_data.py`
   Read work/bridge_report.json before proceeding: games banked should
   be all completed games minus quarantined ones, the WalrusQuant
   agreement rates should stay at their Dec 2 levels (points 99.9%,
   rebounds 98.7%, assists 99.6%), and any new quarantine entries need
   their reasons read.
4. Re-derive the trunk tables:
   `~/.build1-venv/bin/python extend_trunk.py`
   This is idempotent: it strips the previously installed 2026-27 rows
   and rebuilds them from the fresh frames, asserts every older row
   reproduces exactly, and only then installs. A failed assert means
   stop and investigate; nothing partial is installed.
5. Confirm the frozen validator still passes:
   `cd ~/workspace/beezy/engine-build/code && ~/.build1-venv/bin/python trunk_contract_check.py`
   (expect VALIDATOR: ALL PASS).
6. For a race day, run the wrapper from the rebounds-shadow-arms
   folder with the minutes venv, as in the Dec 2 proof.

## Standing cautions

- build_extension_data.py reads the PRISTINE archive player_game table
  from this lane's backup/ folder once an extension is installed. Do
  not delete backup/: harvesting person bridges from the extended live
  table feeds the extension back into itself.
- Synthetic person ids persist in synthetic_person_ids.json and are
  never reassigned. When the DUCK-02 events archive itself extends to
  2026-27, re-key those players to their real NBA ids in one deliberate
  pass.
- The box master's current-season feed carries partial records for
  some games (points sums short of the finals). Those games fall back
  to the WalrusQuant logs automatically; a game that validates in
  neither source lands in work/quarantine_ext.parquet with its reason
  and stays out of every table.
