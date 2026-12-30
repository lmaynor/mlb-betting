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
