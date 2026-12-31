# Dec 30, 2026 props desk slate written off — Dec 31, 2026

Plain language first. Luc wrote off the Dec 30 props desk slate
("Write off", main chat, Dec 30, 2026, about 8:23 PM CT). The slate
is contaminated: during the BestBook v2 recorder flip the desk's
witness loader kept reading the retired v1 stream file, so the desk
priced most of the evening with no witness at all. The write-off is
now recorded in the one place that mechanically enforces it, the
feed builder's own withhold marker, and it is proven below. The
INV-06 guard's paging on this slate does NOT stop because of the
write-off — the guard has no write-off input and its state was not
touched — it stops on the guard's own closure rule at the ET date
roll, verified below. Nothing else changed: the executor feed stays
held, the witness fix stays as shipped, no other slate was touched.

## Where the write-off is recorded

`live-sniper-signals/nba/props_taker_desk/order_path/feeds/withhold_2026-12-30.json`,
written 2026-12-31T02:28:44Z in the exact marker format the INV-06
guard itself writes (reason / date / ts, atomically via tmp +
replace), with reason `SLATE_WRITTEN_OFF` and the full cause and
Luc's decision recorded in the marker body. This is the feed
pipeline's own slate-level withhold mechanism, not a new invention:

- The batch builder (`order_path/build_executor_feed.py`) checks
  the marker before reading a single decision row. Proven live
  after the marker was written:
  `python3 build_executor_feed.py --date 2026-12-30` printed
  `FEED WITHHELD for 2026-12-30: SLATE_WRITTEN_OFF` on stderr and
  exited 3. The only Dec 30 file in feeds/ is the marker itself;
  no Dec 30 feed existed before and none was built.
- The stream supervisor (`order_path/stream_supervisor.py`,
  `_withhold_reason` / `rebuild_date`) honors the same marker in
  both feed dirs and halts the date with the marker's reason
  journaled.
- Nothing in the guard, the builder, or the supervisor ever deletes
  a withhold marker. Removing this file is the only way a Dec 30
  feed could ever build, and it must not be removed.

So no Dec 30 fire-class candidate can flow into an executor feed.
This lock is slate-specific and independent of the standing OPS-62
executor-feed hold, which is unchanged.

## The cause, recorded so the day is not misread

The OPS-235 recorder flip stopped the v1 recorder at
2026-12-30T19:36:34Z. The desk witness loader's INV-11 freshness
leg kept stat'ing the retired v1 stream file
(`bestbook_stream.jsonl`, mtime frozen at 19:36:31Z), so from about
19:38Z every load returned an empty panel and FIRE_NO_WITNESS ran
at 100% of fire-class decisions until the witness.py fix shipped
and the desk restarted at 21:51Z. Slate totals from the guard's own
count of `shadow_decisions.jsonl`: 3,473 rows, 2,419 fire-class
candidates, 1,503 FIRE_NO_WITNESS, cumulative share 0.621; only 5
FIRE rows all day. The day's roughly 62% no-witness share is a
witness-outage artifact of the recorder flip, not a model signal
and not a market signal. Full evidence:
S2-COVERAGE-WITNESS-BREAK-2026-12-30.md.

## INV-06 paging: what stops it, verified, nothing forced

The write-off does not silence INV-06, and this lane did not try
to make it: `decision_drift_guard.py` has no write-off or
slate-exclusion input, its only slate closure is the OPS-188 rule,
and `integrity-layer/state/decision_drift_guard_state.json` was
not edited (no faked clean pass; the inv06_fnw_share counter
stands at its true value).

Verified state at 02:25-02:37Z Dec 31 (all guard runs dry-run,
nothing persisted):

- Now: still paging. `decision_drift_guard.py --dry-run --date
  2026-12-30` prints the PAGE line on the cumulative fallback
  (share 0.621, 1503/2419, "no timestamped candidates in the
  trailing 3h"), consecutive trips 13, exit 1. The desk's last
  Dec 30 decision row is stamped 2026-12-31T00:02:49Z, and every
  fire-class row inside the trailing 3h is a reboot-window row
  (107 excluded), so the trailing branch cannot engage and the
  fallback governs.
- Simulated post-roll: the same evaluation with `--now` set to
  2026-12-31T06:00Z is silent, exit 0 — the OPS-188 closure cleans
  the check once the slate's ET date has rolled
  (`_slate_closed`: date < today). A production-style run at the
  same simulated time (no `--date`, exactly how
  ~/hooks/scripts/decision-drift-guard.sh invokes it) is also
  silent, exit 0: after the roll the hook evaluates the Dec 31
  slate, not this one.

So the paging stops on the guard's own rule at the ET date roll,
05:00Z Dec 31 (the last hook polls before then can still page on
the banked cumulative share; that is the guard working as built,
surfacing a failure that already happened, on a slate that can
produce no new evidence). If the desk were to write fresh
timestamped Dec 30 fire-class rows before the roll, the trailing
branch would govern instead: a trailing share at or under 5%
would clean it sooner, and a share above 5% would keep it paging,
correctly, as new evidence rather than the written-off banked
share. Nothing needs to be done, and nothing was forced.

## Grading and decision reliance

- Grading: `grade_settled.py` has no slate-exclusion switch (it
  streams FIRE / FIRE_CAPPED_EXPOSURE rows for every date in the
  decisions bank). The slate's entire FIRE population is 5 rows.
  The withhold marker, this report, and the OPS-62 registry step
  note are the durable record that those rows are written off:
  not to be graded and not to be relied on. Any future grading run
  that includes 2026-12-30 must honor this record explicitly;
  there is no code path that does it automatically, and none was
  invented here.
- Decision reliance: INV-06's trailing-14-slate baseline will
  carry this slate's counts for future slates (FIRE 5; ABORT share
  463/3473 = 0.133). The guard offers no baseline exclusion. The
  effect is small and, for the surge bound, conservative (the
  bound's floor of 25 dominates a 5-FIRE slate); it is recorded
  here so a later reader knows the baseline contains one
  written-off slate.

## Records

- Marker: `live-sniper-signals/nba/props_taker_desk/order_path/feeds/withhold_2026-12-30.json`
- Evidence: `S2-COVERAGE-WITNESS-BREAK-2026-12-30.md`
- Registry: step note on OPS-62 in WORKSTREAMS.md; this report
  pushed to beezy-ops/reference-docs-2026-12-27 under beezy-docs/.
