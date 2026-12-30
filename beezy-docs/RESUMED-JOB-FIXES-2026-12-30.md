# Resumed-Job Fixes — Dec 30, 2026

What this was: the selective cron resume (CRON-SELECTIVE-RESUME-2026-12-30.md) flagged three
problems. Luc ordered the fixes made with agy as the code hand (Dec 30, 2026, 11:19 AM CT).
Outcome in one line each:

- Fix 1 (two sick CBB captures): FIXED AND VERIFIED. Both jobs now complete and bank; the shared
  root cause was out-of-memory kills during BestBook tape scans, plus a file-pattern defect that
  hid the current tape rolls from both scripts.
- Fix 2 (starved NHL SOG capture): FIXED AND VERIFIED, and the binding constraint moved during
  the fix. The masters syncs cleared the original constraint; the real remaining blockers were
  the shots master and the derived lab frame, both extended and rebuilt. The Dec 4, 2026 slate
  banked completely.
- Fix 3a (NBA overreaction confirmation capture, window closes Jan 21, 2027): BUILT AND BANKING
  as a separately declared run starting Dec 30, 2026. The original Dec 24 opening was missed and
  Dec 24-29 is unrecoverable; two detector deviations from the governing ruling are declared
  below for reconciliation before scoring.
- Fix 3b (SGPLab W-C1 witness, review Jan 19, 2027): NOT BUILDABLE AS SPECIFIED. The design
  presupposes a production shadow emission run that the estate's pricer daemon refuses by
  construction (shadow mode is demo-exchange only). No capture was invented. The design's own
  off-ramp, the Jan 19 review with the already-built audit, is the remaining step.

No cron changes were made beyond what this task names: the two Fix 1 jobs were run manually for
verification (no body or schedule edits), the two masters syncs were resumed enable-only, and one
new job (nba-overreaction-confirm-nightly) was created for Fix 3a. The three retros and the other
resumed captures were not touched.

## Fix 1: the two sick CBB captures

Shared root cause: out-of-memory kills (exit 137) during BestBook tape scans, plus a shared
file-pattern defect. Both scripts globbed only `*.jsonl.gz` tape rolls; since the Dec 30
rolling-window retention policy, rolls are uncompressed `.jsonl`, so both scripts were blind to
the newest tape even when they survived.

### cbb-underdogs-confirm-daily (daily 06:40 CT)

- Root cause: step 3, `extract_executable_snapshots.py`, accumulated every matched tape row for
  every pending event into in-memory lists. Memory grew linearly with retained tape times quote
  volume, and the step was OOM-killed on Dec 23, 24, 26, and 27 (Dec 25 failed earlier, at step 1,
  on the since-resolved disk quota). Six consecutive failures; last success Dec 21.
- Change (agy): the extractor now streams. A per-event print tracker reproduces the old
  `find_print` semantics exactly (per-file sort by timestamp, persistent per-event state, freeze
  at the first valid pair), a second pass keeps only the best comparator row per event, and
  matched rows spill to disk above 50,000 per file. The tape glob now matches both roll patterns.
  Pre-fix copy kept beside the script as `extract_executable_snapshots.py.bak-20261230-oomfix`.
- Verification: synthetic old-vs-new outputs identical, including forced-spill mode; real-tape
  comparison identical (the new code scanned 2 tape files to the old code's 1). Stress test with
  1M matched rows for one event: old peak RSS 1,846 MB, new peak RSS 152 MB, identical output.
  Manual run `4975900e` (Dec 30, 11:32 CT) SUCCEEDED, the first success after the six failures:
  projections banked 328 to 426, snapshot prints 162 to 203, confirmation frame rebuilt (203
  games, 64 pocket rows; counts only, per the preregistration).

### cbb-bestbook-closes-daily (daily 06:10 CT)

- Root cause: `extract_bestbook_closes.py` loaded the entire 471 MB permanent closes bank into
  parsed objects just to check whether a date was already banked. Reproduced Dec 30: a no-op
  skip run peaked at 2,761 MB RSS. Its last pre-pause run (Dec 27) was OOM-killed. Same
  `.gz`-only glob defect in its tape scan.
- Change (agy): the bank check now streams the bank collecting only the `event_date` set; the
  `--force` rewrite goes through a temp file plus atomic replace; both roll patterns are globbed.
  Pre-fix copy kept as `extract_bestbook_closes.py.bak-20261230-oomfix`.
- Verification: peak RSS 2,761 MB down to 53.6 MB. A Dec 30 dry run over live tape found 46
  events, 20,449 close rows, and 2,628 opener rows across the roll plus the active file. Manual
  run `51369f07` (Dec 30, 11:26 CT) SUCCEEDED. It extracts Dec 29 by design, and Dec 29 tape was
  already purged, so banking 0 rows was the expected outcome; banking correctness on live data
  is proven by the dry run.
- Unrecoverable, stated plainly: the Dec 27-29, 2026 closes are gone. The extractor banks only
  yesterday per run and the tape for those days was purged under the rolling-window policy. No
  backfill was attempted.
- Structural caveat: the retained normalized tape is now a rolling window of roughly 40 minutes
  (active file plus newest roll). A daily extractor that reads "yesterday" is mismatched to that
  window. Both jobs now complete without OOM, but forward accrual depends on each run landing
  while its data is still inside the window. The underdogs pipeline banked 41 fresh prints
  because its step 2 banks projections minutes before step 3 scans. Whether the closes bank
  accrues on schedule should be checked at the next retro; if it does not, the fix is a
  within-window capture cadence, which is a design decision, not a repair.

## Fix 2: unstarve the NHL SOG capture

- Action: `nhl-masters-sync-daily` and `nba-masters-sync-daily` resumed enable-only (no body or
  schedule edits). NHL sync run `92249ef3` (Dec 30, 11:37 CT) succeeded: all three mirrors' dated
  masters now end 2026-12-29, matching the GCS refresh record. NBA sync run `4749d97f` (11:42 CT)
  succeeded: box master through 2026-12-30, injury bank staged for Dec 30 and Dec 31.
- The constraint moved, reported explicitly: the first SOG verification run (`6ada8b28`, 11:45 CT)
  banked nothing, but not for the original reason. Masters (were ending 2026-11-14) and the
  BettingPros library (live loads return rows well past the stale manifest date; Dec 29 alone
  returns 6,281 rows) were both clear. The binding constraint was the shots master,
  `~/workspace/beezy/res07-work/data/nhlroot/NHL/shots/shots_2026.csv`, ending 2026-12-03 (max
  game_id 2026020459), and the derived lab frame
  (`~/workspace/beezy/nhl-sog-borrow-lab/data/frame.parquet`) ending 2026-12-03 with it.
  `shadow_run.py` reads the shots file directly and merges the lab frame, so Dec 4+ slates would
  have been feature-incomplete.
- Change (agy): the GCS shots files are refreshed daily by the Cloud Run job but
  `sync_nhl_masters.sh` never mirrored the `shots/` folder. The script now mirrors shots_2023
  through shots_2026 into the two mirrors that carry a shots directory (res07-work and
  sog-book-channel; p8 has none and none was created), with a row-count non-regression guard and
  `--check` reporting. Backup kept as `sync_nhl_masters.sh.bak-20261230-shots`. Result:
  res07-work shots_2026 went from 58,832 rows (max game 2026020459) to 78,873 rows (max game
  2026020636); sog-book-channel from 64,962 rows (2026020513) to the same 78,873 / 2026020636;
  both byte-match GCS. The lab frame was then rebuilt with the lab's own `frame.py` (backups
  kept): its sanity gate passed (max |dmu| 1.71e-06 against a 1e-5 bound; calibration reproduced),
  giving 164,570 frame rows through 2026-12-29.
- Verification: SOG run `bf6bcff1` (Dec 30, 11:57 CT) banked the 2026-12-04 slate completely:
  `shadow_bank/2026-12-04.parquet` plus summary, 92 rows, 4 games, no nulls in p_v2 / p_v5 /
  p_ref, zero mix-missing rows, feature agreement exact (max abs diff 0.0 on all nine features),
  frozen Variant B params hash unchanged. The next unbanked slate is 2026-12-05; the daily job
  (17:05 CT) accrues from here.

## Fix 3a: NBA overreaction confirmation capture (BUILT, banking)

Governing design: the Astra ruling of Dec 21, 2026
(`~/workspace/beezy/astra-rulings/NBA-OVERREACTION-ASTRA-2026-12-21.md`), written after the
underlying study passed its pre-stated bar on Dec 21 (Net_120 +2.28c, game-clustered 95% CI
[+0.82, +3.74], 269 tradeable events). The ruling specifies the full confirmation: 1-second
receipt-time grid, event gates, Kalshi-only routing at 25 contracts of $1 face, $100 displayed
cash minimums, 1s base / 2s stress shadow fills with 250 ms post-arrival confirmation, exact
series fees, scored once, advancement bars that earn SHADOW PASS only.

What was built (agy), package `~/workspace/beezy/nba-overreaction-confirm/`:

- `freeze_manifest.json`: the declared window (2026-12-30T00:00:00Z to 2027-01-21T00:00:00Z
  exclusive), every ruling parameter, the venue registry, and the KXNBAGAME fee freeze. The fee
  was confirmed from the live Kalshi series API on Dec 30 (fee_type quadratic_with_maker_fees,
  multiplier 1.0, formula per `mlb/execution/kalshi/fees.py`): status SERIES_CONFIRMED_LIVE_API.
- `capture_state.py`: the Dec 21-23 trial capture adapted minimally (original untouched), Fox at
  2s, ESPN reconciliation at 30s, same ledger schema.
- `panel_tailer.py`: banks BestBook moneyline panel quotes for the night's games from the live
  tape, following roll rotation.
- `kalshi_book.py`: read-only 1s polling of the night's KXNBAGAME moneyline orderbooks (both
  sides, sizes), unmapped games logged, never dropped; 429 is a hard stop for the minute.
- `detect_events.py`: the frozen offline detector and fill simulator (grid, gates, both
  latencies, horizons +60 / +120 / close, exact fees, unproved exits at zero proceeds).
- `supervisor.sh` + `run_nightly.sh`: flock single-instance supervisor, 60s heartbeat, dead
  children restarted within about 10s, hard stop at the window end.
- 13 offline tests, all passing (detector fire / state-explained / presence-gap / size cases,
  tailer rotation, book schema, manifest hashes).
- New cron `nba-overreaction-confirm-nightly` (daily 16:30 CT) launches the capture through the
  window; its body states the gate, the end date, and the self-disable instruction for the first
  run on or after Jan 21, 2027.

First run verified banking: launched manually Dec 30, 18:17Z for tonight's 6-game slate;
supervisor runs to 2026-12-31T06:45:00Z with all three children alive on heartbeat, state ledger,
Kalshi book, and panel quotes all growing, zero unmapped games.

Deviations, stated plainly:

1. Start date. The window opened Dec 24, 2026; no capture was running, and Dec 24-29 signals are
   unrecoverable under the ruling's own evidence rules (absent depth and presence evidence cannot
   be reconstructed). This build is therefore a separately declared run, Dec 30 to Jan 21, which
   the ruling's framework treats as a new declared run, not the frozen one. The advancement bars
   are unchanged.
2. State model artifact. The ruling's referenced `bundle.pkl` exists neither on this VM nor in
   GCS. The detector loads the verified frozen final outer fold (fold 2) from
   `~/workspace/beezy/mod58-replacement-fit-output/results.json` (sha256
   0767e3be9f3cb55842374783f39820134972078744e85eab45aeacc3859fecd7), the same artifact and fold
   the Dec 21 study itself used. Nothing was retrained.
3. Detector signal construction. `detect_events.py` currently builds the signal mid from the
   Kalshi book only, and uses a 300 s remaining-time cutoff. Ruling section 3 constructs p0/p1 as
   the median of the fixed venue set's devigged fairs, and excludes Q4 states at 180 s remaining.
   Both deviations trace to the build brief, not the ruling. All inputs for the ruling's
   construction are banked by this capture (Kalshi book at 1s, BestBook panel moneyline quotes,
   Fox/ESPN state), so the detector must be reconciled to the ruling on banked data before the
   single post-window scoring. The cron body carries this note so it is not lost.
4. First-launch defect, caught and fixed the same hour: the panel tailer's first version read
   the source file from offset 0 and banked every market, producing 1.38 GB in 90 seconds. It
   was killed immediately, the file deleted, and agy fixed both defects (fresh starts seek to
   end-of-file; moneyline / full-period rows only, which are 0.02% of tape volume) with a
   regression test. The relaunched capture banks the whole slate folder at about 0.5 MB per 2.5
   minutes pregame. Disk headroom was never at risk (190 GB free throughout).
5. Governance fork left as found: Neon's Dec 21 response asked for true arena `timeActual`
   recording on fired events; Luc's adopt-both / overreaction-only / keep-Astra choice was never
   answered, and the official NBA play-by-play source is closed in the estate's feed records.
   The build follows the frozen Astra spec, which does not gate the experiment on `timeActual`;
   raw payloads are banked so post-hoc attribution audits remain possible. This is Luc's call to
   settle before scoring, not something this lane decided.

## Fix 3b: SGPLab W-C1 witness (NOT BUILDABLE AS SPECIFIED)

What the design actually calls for: W-C1 is the closure audit for the OPS-134 combo-pricing fix
(MAK-02). The Dec 29, 2026 Neon ruling
(`~/workspace/beezy/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md`) sets the
closure bar on at least 100 unique graded shadow pairs (median overpayment at most 0.5c, mean at
most 0.75c, p90 at most 2.5c, realized joint hit-rate check, vig-convention sensitivity), with
counting rules that require pairs emitted strictly after the PR #478 deploy timestamp, with valid
closing-line witnesses on both legs, across at least 5 slate dates. The audit tool was built and
run on Dec 29 (`w_c1_audit.py`, branch beezy-ops/sgplab-adoption): 0 emissions, disposition
UNVERIFIED_LOW_FLOW, review date Jan 19, 2027.

Why no capture was built: the emissions the audit counts can only come from the MAK-02 pricer
running in its `shadow_candidate_v1` configuration against the production RFQ flow. That run was
never dispatched, and the existing daemon cannot produce it: `scripts/kalshi_rfq_daemon.py` in
the OPS-134 worktree refuses shadow mode on the production-readonly environment ("production
quoting is not implemented"), and shadow mode with demo credentials prices the demo exchange,
whose RFQs are not the production flow the defect was measured on and would not carry the
required closing-line witnesses. Building a production shadow pricer would mean modifying the
safety matrix of a quote-path daemon and inventing a capture the design does not specify. Per
this task's discipline, that was not done.

What remains, per the design itself: the Jan 19, 2027 dated review. The audit is re-runnable
(result file `~/workspace/beezy/sgplab-adoption-build/results/w_c1_result.json`); at n below 40
the ruling closes OPS-134 operationally as UNVERIFIED_LOW_FLOW (not verified-fixed), and W-C1
completion is required before MAK-02 combo quoting could ever exit shadow. No cron job was
created for W-C1; the ruling's cadence is the single dated review, not a recurring capture.

## Registry notes made with this report

- MOD-58: confirmation capture built and banking (declared Dec 30 to Jan 21 run, deviations
  noted).
- OPS-233: production Python closes extractor repaired; Dec 27-29 closes unrecoverable.
- RES-52: underdogs confirmation capture repaired and verified.
- MOD-35: SOG capture unstarved; constraint change (masters to shots plus lab frame) recorded.
