# MIN ingestion builds — MIN-06 / MIN-07 / MIN-08 (2026-11-13)

Outcome: all three items built, tested on real data, and opened as PRs. Nothing merged. One
historical-data defect found and fixed in passing (reason-column NOT YET SUBMITTED flags were
silently dropped by the old parser, and their text contaminated some banked player reasons).

| Item | PR | Branch | Tests |
|---|---|---|---|
| MIN-06 alias disambiguation | #282 | feat/min-06-alias-disambiguation | 30 passed |
| MIN-07 injury-PDF ingestion | #286 | feat/min-07-injury-pdf-provenance | 67 passed (injury suites) |
| MIN-08 official T-60 capture | #288 | feat/min-08-t60-capture (stacked on MIN-07) | 131 passed (stacked suites) |

All tests run in the pinned ~/workspace/.pra-venv. No simulated or fabricated records anywhere:
every fixture pair and geometry claim below comes from the real corpora or real report PDFs.

## MIN-06 — player alias disambiguation (PR #282)

Built `nba/minutes_restriction/aliases.py`:

- `RosterIndex` built from the local hoopR box scores: one identity per ESPN athlete id, with
  the player's FULL team history (identity is the id, not a name+team pair).
- Fail-closed resolution chain: exact_key → exact_key_team → token_swap → first_name_variant.
  Anything that cannot be resolved uniquely is reported as unknown or ambiguous, never
  guess-merged. `resolve_source_id` uses the curated NBC/RotoWire player maps; ids are
  string-normalized and a map-vs-name disagreement returns an explicit `source_id_conflict`
  (ambiguous) instead of picking a side.
- `audit()` produces the coverage report the corpus work used to do by hand.
- `scripts/build_minutes_alias_crosswalk.py`: offline crosswalk builder. Artifacts from the
  real-data run: `~/workspace/beezy/min06-crosswalk-out/crosswalk.csv` (2,303 rows) and
  `alias_audit.json`.

Real-data audit (Nov 13): roster 1,057 hoopR identities. NBC map 386/386 and RotoWire map
370/370 resolved via source ids. Official reports: 990/1,003 distinct names (987 exact,
2 token_swap: "Hansen Yang" → Yang Hansen, ESPN id 5217746, POR; "Cui Yongxi" → Yongxi Cui,
5159486; 1 first_name_variant: "Alexandre Sarr" → Alex Sarr, 5160992). NBC prose 285/286,
RotoWire prose 258/258. Total: 14 unknown, 0 ambiguous.

The 14 unknowns are genuinely roster-absent and must stay unknown (verified against the
roster index): Alex Toohey, Azuolas Tubelis, Carlton Carrington, DJ Steward, David Jones,
Eli John Ndiaye, Jeenathan Williams, Justin Lewis, Kenyon Martin Jr., Kyle Mangas,
Nikola Djurisic, Thomas Sorber, Tyreke Key, Graham Ike.

Mined facts the tests pin: Trevon Scott is a true same-name collision (ESPN ids 3934620 BKN /
4711005 CLE) but latent — he appears in no report/prose source. ESPN displays "Nic Claxton"
(4278067) where official reports print "Nicolas Claxton"; "A.J. Lawson" (4067017). Official
reports omit suffixes ("Darius Brown" → Darius Brown II, 4397450 CLE). Diacritics occur in
banked prose (Dončić ×61, Jokić ×17, Vučević ×7, Nurkić ×3, Valančiūnas ×1) and the cases
loader's `_norm_name` does not fold them — that mismatch class is what MIN-06 fixes by
delegating to the shared `mlb_core` norm_name. The loader's is_subject flag-OR-name workaround
is untouched.

## MIN-07 — injury-PDF ingestion (PR #286)

State found: the parser/banker/runner already existed (`nba/data/nba_injury_report.py`,
`scripts/bank_nba_designations.py`, dual-gated with --execute + MINUTES_RUN_ENABLED=1), and
the historical archive was already banked in GCS bucket concrete-crow-445205-m4-mlb-data at
`NBA/injuries/official/`: 13,729 report CSVs + 13,723 raw PDFs, 1,059 days, 2021-10-19 to
2026-06-13, hourly stamps 11:00–23:00 ET. What was missing: per-row provenance, the entire
2026-27 season, and a parser that survives the current layout era.

Built (2 commits):

- Per-row provenance: banked rows now carry `source_url`, `source_pdf_sha256`,
  `banked_at_utc` (parse COLUMNS unchanged). The historical bank predates this; its raw PDFs
  sit beside the parses, so historical rows remain re-derivable.
- Publication-grid backfill: runner flags `--grid-hours` (11–23 ET) and `--grid-minutes`
  (0/15/30/45), backfill `stamp_minutes` parameter.
- Fetcher UA fix: ak-static.cms.nba.com stalls non-browser user agents through this VM's
  egress proxy (CONNECT and TLS complete, the HTTP response never arrives; both the declared
  Beezy Research UA and the repo's old UA hang). A generic Chrome UA — the NBC/RotoWire
  puller pattern — is answered in ~2s. Current-era conventions probed live on 2026-11-12:
  the hourly filename (`_05PM`) returns 403; quarter-hour names all return 200; filename
  stamp equals title time (05_30PM ↔ 17:30 title, 75 rows parsed; 01_00PM ↔ 13:00, 34 rows).
- Current-era flag fix (the substantive find): current reports print NOT YET SUBMITTED in
  the REASON column (the 2026-04 layout had it in the player column), and an early report
  can be all flags with zero player rows. The old parser dropped those flags entirely, and
  in mixed reports glued their text onto a neighbouring player's reason — the historical
  bank contains rows reading "Injury/Illness - Low Back; Pain NOT YET SUBMITTED" (verified
  in banked 2025-11-05 CSVs). It also made fully-unsubmitted games and teams invisible:
  the 2026-04-01 5 PM report actually covers 15 games, not 9 (6 next-day games had no
  submitted team), and parses to 127 rows (115 players + 12 flags), not 115. Player status
  counts are unchanged (Out 83 / Questionable 17 / Available 9 / Probable 5 / Doubtful 1).
  `parse_words` now accepts both placements, keeps flag text out of the reason pool, and
  raises only when a report has neither players nor flags. Verified on the real
  2026-10-19 11:00 AM report (fetched live): exactly 6 NOT_SUBMITTED rows for the 6 teams
  of the 10/20 games. Two pre-existing pinned fixture expectations were updated with this
  evidence recorded in the test comments.

Backfill run (2026-27 season, 2026-10-19 → 2026-11-12, full quarter-hour grid, gated runner,
log at `~/workspace/beezy/min07-backfill-2026-11-13.log`): the league publishes the FULL
52-stamp grid on game days — 2026-10-19 banked 52/52 versions and 2026-10-20 banked 52/52
before this report was written, with the run continuing day by day (resumable: banked stamps
skip on rerun; `_missing.json` is written only at a completed run's end). Banked-row counts
for the three complete days: 2026-10-19 = 52 versions / 578 rows (a thin preseason-eve
report day: mostly team flags), 2026-10-20 = 52 / 3,247, 2026-10-21 = 52 / 4,486 — 156
versions and 8,311 rows for the three days. FINAL RUN STATE: the backfill process was
terminated externally (SIGTERM, not by this build) after ~93 minutes. GCS ground truth at
termination: **634 new-season versions banked, 0 failed** — 2026-10-19 through 2026-10-29
complete at 52/52 each (11 days), 2026-10-30 at 32 and 2026-10-31 at 30 (partial; the
run's last flushed counters also show 20 not_published, which fall in this tail), and
2026-11-01 → 2026-11-12 not yet reached. `_missing.json` was never written by this run
(the bank-root copy still dates from the historical banking, updated 2026-11-12, empty),
so nothing is poisoned. The remainder resumes with the exact same gated command — banked
stamps skip on rerun:

  cd ~/workspace/mlb-betting-min-ingest && GCS_BUCKET=concrete-crow-445205-m4-mlb-data GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4 GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json HTTPS_PROXY=http://hatch-egress-proxy:3128 https_proxy=http://hatch-egress-proxy:3128 MINUTES_RUN_ENABLED=1 ~/workspace/.pra-venv/bin/python scripts/bank_nba_designations.py --execute --start 2026-10-19 --end 2026-11-12 --grid-hours --grid-minutes --delay 0.1

Tests: 67 passed across test_nba_injury_provenance (10 tests, incl. synthetic-geometry
replicas of the real Oct 19 all-flag report and a mixed-report leak guard),
test_nba_injury_report, test_nba_designation_banking, test_nba_injury_bank,
test_nba_official_availability.

Ops note for whoever relaunches: the GCS client needs GOOGLE_CLOUD_PROJECT=
concrete-crow-445205-m4 in env or it dies instantly with "project undetermined" (run 1 did);
fetches need the proxy env (HTTPS_PROXY=http://hatch-egress-proxy:3128). Never backfill the
current day: late-published stamps would be poisoned into `_missing.json`; today belongs to
MIN-08 capture.

## MIN-08 — official T-60 capture (PR #288, stacked on #286)

Built `nba/data/official_report_capture.py` + `scripts/capture_official_reports.py`:

- `stamp_grid`: the 52 quarter-hour stamps 11:00–23:45 ET (the grid MIN-07 probed live).
  `due_stamps` selects stamps due at a given ET instant. `capture_day` banks every due,
  published, not-yet-banked version with raw PDF + provenance via MIN-07's `bank_report`,
  and writes a per-day ledger at `NBA/injuries/official/_capture/<date>.json`. Idempotent.
- A 403 is "not yet published", never "missing": capture NEVER writes the backfill's
  `_missing.json`, so it is safe to run on a cadence all day.
- `load_banked_reports` assembles the designation frame from the bank via `mlb_core.storage`;
  `verify_day` re-parses the banked raw PDFs and compares row-for-row — a day's decision-time
  designations are reproducible from banked data alone, or the check says so per version.
- Entrypoint is scheduler-ready (intended cadence: every 15 min on game days), dual-gated
  like the other bankers (--execute + MINUTES_RUN_ENABLED=1). NO Cloud Run job or scheduler
  was created, per scope; provisioning is the separate lane.

Tests: 9 in tests/test_official_report_capture.py, including the end-to-end pin: captured
fixture day → load_banked_reports → cases.select_designation(Joel Embiid, tip 2026-04-01
19:30 ET) returns Out from the 17:00 version. 131 passed across the stacked suites.

Live proof (2026-11-13, ET day, run at 23:46 ET with --verify; log at
`~/workspace/beezy/min08-capture-proof-2026-11-13.log`): all 48 due stamps (11:00–22:45 ET)
were captured — 48 versions, 5,316 banked rows, per-day ledger written with a source URL
and PDF SHA-256 per version. The run's own --verify then re-parsed every banked raw PDF
and compared row-for-row: `{"versions": 48, "equal": true, "n_banked": 5316,
"n_reparsed": 5316, "versions_without_raw": []}`, exit 0. An independent sampled re-check
(stamps 1100 / 1700 / 2245) also matched: ledger SHA-256 equals the banked PDF bytes and
re-parsed frames equal the banked CSVs. The day's remaining stamps (23:00–23:45 ET) were
not yet due at run time; a later capture run or the backfill picks them up — by design the
two lanes do not fight over `_missing.json`.

## Not built / blocked

- SportsDataverse designation adapter (`designation_sources.py`) remains its deliberate
  NotImplementedError stub: the upstream schema is unpinned, and implementing it would mean
  guessing a schema. Unchanged, by design.
- No Cloud Run jobs or schedulers for MIN-08 (explicitly out of scope; provisioning lane).
- Historical-bank hygiene (optional follow-up, not in any PR): rows banked before MIN-07
  have no provenance columns, some carry NOT YET SUBMITTED text glued into reasons, and
  fully-unsubmitted games are absent. All three are repairable by a one-time re-parse from
  the banked raw PDFs (13,723 on hand) if Luc wants it; designations/statuses — what the
  graded frames consumed — are unaffected.
