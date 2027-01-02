# Settlement capture seeding fix (OPS-59), Jan 1, 2027

Plain summary: the hole the Jan 1 backfill found is closed. The nightly
settlement capture now discovers, on its own, any slate that has bankable
fires but no bank directory, and banks it through the normal resolver on
the next run. A missed night self-heals. The resolver, the grader, and
every guard are untouched, and the current bank is byte-identical to
before the fix: 517 rows, 517 unique bank keys, no duplicates.

## The hole

The nightly capture (cron settlement-capture-nightly, daily 05:00 CT)
seeds yesterday's slate and retries prior slates that already have bank
rows (the Dec 12, 2026 retry fix). A slate whose nightly run was missed
entirely never got a bank directory, so the retry could never see it.
Dec 27 and Dec 29, 2026 sat unseeded until the manual backfill in
SETTLEMENT-BANK-BACKFILL-2027-01-01.md, and INV-08 only noticed two days
later.

## The change

1. New read-only helper: settlement-bank/discover_unseeded_dates.py.
   It imports its source paths from resolve_settlements.py (so the two
   can never drift apart) and scans the resolver's three fire sources
   with the resolver's own predicates: desk rows with
   verification.outcome == "VERIFIED" (deduped by ticker+side, as
   desk_fires), family rows with reason == "FIRE" (as family_fires),
   and NHL shadow-bank files with any fire flag (as nhl_fires). It
   prints, oldest first, every date up to --through that has at least
   one bankable fire but no settlement-bank/<date>/ directory. It
   writes nothing.
2. The capture job gains a step 2 (schedule, title, and the existing
   steps unchanged, verified by reading the saved job back): run the
   helper with --through <yesterday>; for each date printed, run
   resolve_settlements.py --date <that date> --no-refresh (the masters
   were already refreshed in step 1) and grade_settlements.py --date
   <that date>. The report line now also names any self-healed dates.
   An empty list is the normal case.

Nothing else changed: resolve_settlements.py and grade_settlements.py
are md5-identical to before, no guard state was read or written by this
fix, and no new job was created.

## Verification

1. Synthetic missed date (fixtures in /tmp/seedtest, helper run with
   path overrides, --through 2026-12-31): a 2026-12-28 slate with two
   unique VERIFIED desk fires and no bank directory was discovered
   (desk_verified 2, the duplicate row deduped); a 2026-12-23 NHL fire
   date and a 2026-12-26 family FIRE date were also discovered. A date
   with only rejected/unverified desk rows (2026-12-24) was NOT
   discovered; an NHL file with no fire flags (2026-12-22) was NOT
   discovered; a VERIFIED date that already has a bank directory
   (2026-12-27) was excluded; a VERIFIED date after --through
   (2027-01-05) was excluded.
2. Existing behavior unchanged: the resolver and grader are untouched
   (md5 verified against the pre-fix snapshot), and the capture's step 1
   command is preserved verbatim in the saved job. A dry run of the
   normal path (resolve_settlements.py --date 2026-12-31
   --retry-days 7 --no-refresh --dry-run) selected only the anchor date,
   exactly the pre-fix selection: no prior slate in the window still
   holds UNRESOLVED rows, and Dec 31 had no bankable fires.
3. Bank undisturbed: real-source discovery returns an empty list (an
   independent scan agrees: 27 fire dates, 27 bank directories, none
   unseeded). After the discovery run and the dry run above, index.jsonl
   and all 27 per-date settlements.jsonl files are md5-identical to the
   pre-fix snapshot; the index holds 517 rows and 517 unique bank keys
   under the bank's own merge key (bank_key, including the
   seed-population tag). Guard state was never touched; the guards'
   next runs read the same bank they read this morning, which they
   cleared on their own after the backfill.
