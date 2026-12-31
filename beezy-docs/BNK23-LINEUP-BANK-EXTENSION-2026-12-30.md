# BNK-23 lineup bank extension check — Dec 30, 2026

## Why the bank stops at 2026-12-27

The bank is not fed by a standing capture job on our side. It is produced
by `nhl-goalie-archive/bank_archive.py`, our own stdlib parser, which
reads the local clone of the upstream repo (`nhl-goalie-archive/repo/`,
github.com/jjurgill14/nhl-props, data files only, no repo code executed)
and rewrites the four bank CSVs from whatever the clone currently holds.

The clone was last pulled on Dec 27, 2026: its HEAD is the upstream
commit of Dec 27, 12:24 UTC, and the bank files were last rewritten
Dec 27, 15:06 local. That run extended the original Dec 2 bank (which
ended 2026-12-02) through 2026-12-27. Nothing has pulled the clone or
re-run the parser since. So the Dec 27 end date is a stale local clone,
not a source outage, not a failed upstream capture, and not a lag in
the upstream pipeline.

## The source data exists for Dec 28-29

The upstream repo is live and collecting. A fetch today (Dec 30) brought
in upstream main at Dec 30, 23:06 UTC, and its tree carries:

- `data/lineups/2026-12-28/`, `data/lineups/2026-12-29/`, and
  `data/lineups/2026-12-30/` snapshot folders
- `data/goalies/2026-12-28.csv` through `2026-12-30.csv`

Dec 28 and Dec 29 are complete, finished dates upstream. Dec 30 is
still in progress (the upstream evening loop was still committing at
23:06 UTC). So the data needed to extend the bank through Dec 29
exists and is already fetched onto this machine.

## The extension itself is blocked on an explicit go-ahead

The fetch result failed a platform execution-risk check. Under that
check's terms, the fetched tree cannot be checked out, extracted, or
processed, and no git commands may run inside it, without Luc's
explicit approval. Running the extension means exactly those steps:
check out the fetched main, then run `bank_archive.py` over its data
files and verify the new rows.

Worth stating plainly: the established BNK-23 method is parse-only.
`bank_archive.py` is our own code (stdlib csv/json), it reads data
files only, and no code from the upstream repo is ever executed,
imported, or run; that was the design on Dec 2 and the consent basis
Luc obtained from the repo owner covers the pull. But the check
prohibits checkout and processing outright, with no self-granted
exceptions, so the extension is NOT done and waits on Luc's word.

Once approved, the extension is mechanical: check out the fetched main
in the clone, re-run `bank_archive.py`, and verify (a) `lineup_lines.csv`
gains Dec 28 and Dec 29 dates, (b) the new rows parse against the
existing header, (c) the Dec 29 teams in the banked shadow slate
(11 games) carry real snapshots in `lineup_snapshot_index.csv`. The
bank should be extended through 2026-12-29 (the most recent complete
date); Dec 30 should wait until the upstream day closes.

Until then, the daily shadow job will keep banking NO_SNAPSHOT rows
for every slate from Dec 28 onward, and each such slate's v5 arm equals
its v2 arm by construction.

## Can the banked Dec 29 shadow slate be re-banked?

Short answer: the frozen preregistration does not say, either way.
This is a decision for Luc, not something the lane can settle from its
own documents.

What the documents do say:

- The PREREG (`nhl-sog-v2-refinement-2/PREREG.md`, Forward shadow)
  defines the banked slates as ones where "library, masters, and
  lineup bank all complete." The Dec 29 slate was banked on Dec 30
  while the lineup bank was not complete for it, so its banking sat
  outside the preregistration's own completeness condition.
- The PREREG contains no clause declaring a banked slate final and no
  re-bank procedure. Its only data-gap precedent is the Dec 11, 2026
  fenced-dates addendum, which is records-only and changes no bank.
- Mechanically, `code/shadow_run.py` takes a date argument and writes
  `shadow_bank/<date>.parquet` unconditionally; a re-run for
  2026-12-29 after the bank extension would reproduce the identical
  population and features (same frozen params SHA) with real
  `lineup_state` values and a real v5 role layer. Nothing in the code
  prevents it.
- Counter-precedent: the Dec 3, 2026 slate was banked NO_SNAPSHOT on
  all 263 rows because BNK-23 then ended Dec 2 (recorded on OPS-191),
  and it was left as banked and graded as-is. The Dec 29 case differs
  in one respect that matters: on Dec 3 the source genuinely ended
  Dec 2 at banking time, while for Dec 29 the source data existed and
  the gap was our own stale clone.

Recommendation, for Luc's decision: if the bank extension is approved,
re-bank the Dec 29 slate once, after the extension verifies, and record
it as a records-only PREREG addendum in the Dec 11 style (what was
re-banked, why, and that no construction, parameter, or population
changed). Nothing was re-banked by this lane.

## Records

- Registry: step note added to the BNK-23 row in WORKSTREAMS.md.
- No model, parameter, shadow job, or bank file was changed by this
  check. The only mutation to the estate is the git fetch itself
  (new objects under the clone's .git; working tree untouched, still
  at the Dec 27 commit).

## Completion addendum — Dec 30, 2026 (extension executed; re-bank pending on memory)

Luc approved both steps on Dec 30, 2026, 5:35 PM CT: "Approve both:
extend the bank and re-bank Dec 29." Execution under that approval:

**1. Bank extension: DONE and verified.** The clone was checked out at
upstream commit 28465bfa7 ("overnight: 2026-12-30T09:39Z"), the newest
fetched commit whose tree contains no 2026-12-30 lineup or goalie data
(the first Dec 30 data paths appear one minute later, in the 09:40Z
morning commit). Our own parser (`bank_archive.py`, stdlib only, no
upstream code executed) was re-run over that tree. The pre-extension
bank files are preserved at `nhl-goalie-archive/bank.bak-2026-12-30-pre-extension/`.

Verification of the extended bank:
- `lineup_lines.csv`: 104,258 rows (was 100,002); max date 2026-12-29;
  Dec 28 gained 1,330 rows, Dec 29 gained 2,394 rows, Dec 30 gained 0.
- `lineup_snapshot_index.csv`: Dec 29 carries 63 snapshot files across
  exactly 22 teams, matching the 11 games of the Dec 29 shadow slate.
- `goalie_board.csv`: 48,368 rows; max date 2026-12-29; Dec 29 carries
  1,496 rows; Dec 30 carries 0.
- The bank now ends 2026-12-29, the most recent complete upstream date.

**2. Re-bank of the Dec 29 shadow slate: NOT executed — memory
contention.** The shadow job's standing fence (do not run when free
memory is under 1 GB) never cleared. MemAvailable was sampled for
about 21 minutes across three wait windows on Dec 30 (roughly
17:40–18:05 CT) and stayed in the 286–960 MB band the whole time,
never reaching 1 GB. The box is carrying the live S2 runners, the
BestBook witness follower (~1.6 GB RSS), the props desk, the evening
NBA capture, and the S2 speed-build lane at once. Forcing the re-bank
under that contention risks an out-of-memory kill against a live
service or against the re-bank itself mid-write, so it was not run.

State left for the follow-up, which is a single command once
MemAvailable is at or above 1 GB:

- The original Dec 29 bank is untouched on disk
  (`shadow_bank/2026-12-29.parquet`: 250 rows, all NO_SNAPSHOT,
  p_v5 identical to p_v2 on all 250 rows), and its original summary is
  preserved at `shadow_bank/2026-12-29.summary.PRE-REBANK.json`.
- Run: `cd ~/workspace/beezy/nhl-sog-v2-refinement-2 && GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4 ~/workspace/.minutes-venv/bin/python code/shadow_run.py 2026-12-29`
- Then verify: 250 rows, params SHA still
  d10e1e33ea63c754e9449139c96336cb91f69be310a220b65f48020d494877be,
  lineup_state carrying real snapshots, p_v5 differing from p_v2
  where the lineup signal bites, feature agreement still 0.0.
- The records-only PREREG addendum for the re-bank is deliberately
  held until the re-bank actually runs; writing it now would record
  an event that has not happened.

## Completion note — Dec 31, 2026 (re-bank executed and verified)

The staged re-bank left pending above ran on Dec 31, 2026, in the
06:10 CT follow-up run (job bnk23-dec29-slate-rebank).

Memory fence: MemAvailable was sampled six times over about 10 minutes
(06:10–06:20 CT): 206 MB, 659 MB, 396 MB, 1,585 MB, 1,491 MB, 1,130 MB.
The last three samples cleared the shadow job's 1 GB fence, and a final
check immediately before the run read 1,154 MB, so the run proceeded
under the standing rule rather than against it.

Command run, exactly as staged in the completion addendum above:
`cd ~/workspace/beezy/nhl-sog-v2-refinement-2 && GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4 ~/workspace/.minutes-venv/bin/python code/shadow_run.py 2026-12-29`
Exit 0; banked shadow_bank/2026-12-29.parquet.

Verification against the checklist, all passing:
- 250 rows banked, 11 games — the identical population to the original
  bank (library_rows_raw 6,281; priced_rows_pre_join 267;
  priced_rows_joined_box 250).
- Real lineup states present, no NO_SNAPSHOT rows: GRADED 241,
  NEW_TO_LINEUP 6, NOT_IN_SNAPSHOT 3 (was NO_SNAPSHOT 250).
- p_v5 differs from p_v2 on 50 of 250 rows (max absolute difference
  0.1495, mean 0.0041); all 6 NEW_TO_LINEUP rows differ, 44 GRADED rows
  differ, and the 3 NOT_IN_SNAPSHOT rows are unchanged, as expected
  where no lineup signal bites.
- Feature-agreement diagnostics are 0.0 on every feature (mu_raw,
  log_mu, toi_min, att60, onnet_sh, opp_factor, is_home, posD, log_gp).
- Frozen params SHA unchanged:
  d10e1e33ea63c754e9449139c96336cb91f69be310a220b65f48020d494877be.
- The pre-rebank summary at
  shadow_bank/2026-12-29.summary.PRE-REBANK.json is untouched (SHA-256
  89fa998ac2c14e1bb3b4c91265015beb8428ef8235d4f204a849205034de0e43,
  unchanged size and timestamp).

Records: the records-only PREREG addendum for this re-bank is now
written, appended to nhl-sog-v2-refinement-2/PREREG.md in the Dec 11,
2026 fenced-dates style (what changed: lineup_state and the v5 arm
only; why: the slate had banked outside the preregistration's
completeness condition because the local data clone was stale; Luc's
Dec 30, 2026 approval). No parameter, population, or rule changes.
Registry step note added to the BNK-23 row in WORKSTREAMS.md.
