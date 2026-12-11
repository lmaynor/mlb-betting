# Own-account bettor — daily methods & findings record (AUT-10)

One dated file per day (`YYYY-MM-DD.md`, ET day, matching the bettor's audit
days). Each day's file records, in plain language plus the numbers:

- signals seen, and what the gates did with them (passed / rejected, with reasons)
- the stakes the Kelly sizing computed
- paper fills and settlements
- the virtual bankroll curve (starts at $1,000)
- operational incidents, if any
- the day's Argon retrospective summary (verbatim saved separately, see below)

**Methods changes are dated entries in this record, never silent edits.** Any
change to the Kelly fraction, the bankroll, the caps, or the gates gets a dated
entry in the day file where it takes effect, with the reason. The standing
methods as first configured are in `2026-11-16.md`.

Where the underlying records live:

- The bettor's own audit (the proof trail): `gs://concrete-crow-445205-m4-mlb-data/OwnBettor/audit/`
  (per-day JSONL + state.json), restored and re-banked by every firing.
- Per-firing run summaries: `gs://concrete-crow-445205-m4-mlb-data/OwnBettor/runs/`
- The operation: Cloud Run job `ownbettor-paper`, scheduler `ownbettor-paper-30m`
  (:17/:47 America/Chicago), code `ev/ownbettor/paper_job.py` (PR #327).
- Argon retrospectives, verbatim: `~/workspace/beezy/argon-rulings/RUL-YYYYMMDD-aut09-retro-verbatim.md`,
  produced daily by the cron `aut-09-daily-retrospective` (~07:00 CT). The retro
  reviews methods and findings and may PROPOSE adjustments; it never changes
  config itself. Changes are Luc's call, and land here as dated entries.

Paper only. The bettor's four real-money locks stay exactly as AUT-09 built
them; this operation arms, unlocks, and weakens none of them.
