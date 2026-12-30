# S2 event watch: coverage formula fixed to the decided basis, Dec 30, 2026

Plain language first. The coverage alert was measuring the wrong
thing. Since the near-instant intake shipped, every RFQ it sheds at
intake is written into the funnel as a row with no coverage value.
The watch divided covered rows by ALL funnel rows, so tens of
thousands of shed rows crushed the reported coverage to about 0.2%
and fired a coverage-collapse alert, while coverage on the RFQs S2
actually decided was about 46%. The watch now divides by decided
rows only, which is the basis the 15% floor was set on, and reports
the shed count and shed share as their own line so the flood stays
visible without corrupting the coverage number. The floor, the
sustain rule, the minimum sample, and the delivery target did not
change. The runner, the funnel writer, pricing, and caps were not
touched.

## The break

- Mechanism (traced in S2-COVERAGE-WITNESS-BREAK-2026-12-30.md):
  shed rows carry decision_reason = STALE_AT_INTAKE and
  consensus_coverage NULL. Verified live: every NULL-coverage row
  in the trailing hour is a shed or evicted row, and every decided
  row carries a coverage value, so "decided" = consensus_coverage
  IS NOT NULL. That definition also stays correct if a future shed
  type writes NULL coverage.
- Live state before the fix: the watch's own state file showed
  coverage_latched = true, coverage_bad_polls = 15, trailing-hour
  share 0.21% (192 of 92,181) on the old formula: the false alert
  had already fired and latched.

## The fix (~/workspace/beezy/s2-event-watch/poll.py only)

- coverage_snapshot now computes the share over decided rows
  (consensus_coverage IS NOT NULL). The returned total IS the
  decided count, so the conclusive-poll minimum sample (100) is
  judged on the same basis.
- Every poll's observations, and the coverage_collapse payload,
  now carry the shed line separately: shed_stale_at_intake (count
  of STALE_AT_INTAKE rows in the window) and shed_share (their
  share of all funnel rows in the window), alongside all_rows.
- Backup of the pre-fix poller kept at
  poll.py.bak-20261230-coverage-formula.
- Test suite updated: one brittle check (a hard-coded 15 quote
  rows from Dec 28; the journal now holds 35) now compares the
  copy against the live journal count, and a new shed-flood
  scenario proves the formula.

## Proof

Test suite (run_tests.py), before vs after:

- Before: 4 failures. Three were the bug itself (coverage never
  armed on live data at 0.22%; the collapse scenario could not arm
  and could not fire). One was the stale hard-coded quote count.
- After: 22 of 22 pass. The new shed-flood scenario inserts 20,000
  synthetic STALE_AT_INTAKE rows with NULL coverage into the copy:
  two polls stay silent, the decided share does not move, the
  bad-poll counter stays 0, and the shed line reports the flood.
  The real-collapse scenario (2,000 decided rows at coverage 0)
  still fires coverage_collapse on the second bad poll.

Live recompute from the funnel store, trailing hour ending
2026-12-30T22:44:54Z:

- All rows: 66,369. Covered: 162.
- Old formula (covered / all rows): 0.24% — below the 15% floor,
  the false collapse.
- Decided rows: 355. New formula (covered / decided): 45.63% —
  above the floor.
- Shed line: 64,913 STALE_AT_INTAKE rows, 97.81% of all rows.

Next scheduled watch run on the new formula (poll at 22:46:20Z,
from the live state file, no hand-edited state):

- Coverage 45.29% (154 of 340 decided), conclusive, silent.
- Shed line in the same observation: 54,128 shed, 97.41% of
  55,569 all rows.
- coverage_bad_polls reset 15 → 0 and coverage_latched cleared
  through the watch's own recovery path on that good poll.

## What did not change

- COVERAGE_FLOOR stays 0.15; COVERAGE_MIN_SAMPLE stays 100 (now
  read on the decided basis, as the floor always was);
  COVERAGE_SUSTAIN_POLLS stays 2; tape thresholds untouched;
  hook definition, poll interval, and delivery target untouched.
- No writes to the journal, the funnel store, the tape, or any
  runner state. The poller remains read-only against both stores.

## Records

- Code: ~/workspace/beezy/s2-event-watch/poll.py (hook script runs
  it by path each poll; no restart needed, and the 22:46:20Z run
  above proves the scheduled path picked it up).
- Registry: OPS-226 step note appended in WORKSTREAMS.md.
