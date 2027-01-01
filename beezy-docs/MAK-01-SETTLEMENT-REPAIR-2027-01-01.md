# MAK-01 — Jan 1, 2027 settlement repair (Novig offset ladder, PAPER)

Date: Jan 1, 2027 (America/Chicago). Lane: MAK-01, Novig offset-ladder
paper lane only. PAPER ONLY: this repair touched only the paper bank and
the paper runner. No live money was placed, moved, or authorized; no halt
was cleared; no trading arm was deployed; no one was contacted. Luc
authorized the repair Jan 1, 2027 ("I want results sooner. Proceed.") in
response to the morning gate read
(`~/workspace/beezy/MAK-01-GATE-READ-2027-01-01.md`).

## Bottom line

The repair is done. The box-score masters are current again, the repair
re-settlement banked 196 newly settled fills, and on the restarted clock
215 of 219 fills (98.2%) are now settled in the bank, up from 19 of 219
(8.7%). Four fills still cannot settle, each with a named reason below.
The full-cohort settled paper result is **−$54.27 paper** (1c −$12.22,
2c −$37.26, 3c −$4.78): the morning read's +$11.20 was a 19-fill partial
sum and is superseded. No rung is promoted: the sample bars still fail
(90 / 94 / 31 settled per rung against 160; 13 filled game-days against
14), and the quality bars (NCM, closing markout, pickoff drift, Z_cal)
are still not judgeable at the preregistered standard, because no rung
has 160 usable settled fills and only 68 of 215 settled fills (31.6%)
carry a consensus close. A stale-master alarm is now built into the
settlement sweep so this failure cannot run silently again.

## 1. Why the masters froze at Dec 18

The settlement resolvers read lane-local caches in
`~/workspace/beezy/novig-offset-ladder/data/`. Those caches are refreshed
only by a human running `refresh_boxscores.sh`, which pulls the GCS
masters down. Evidence:

- No scheduled job refreshes them. Every cron definition on the box was
  searched: none references `refresh_boxscores.sh` or the lane's `data/`
  directory. The two masters-sync jobs that do exist feed other lanes:
  `nba-masters-sync-daily` syncs the modeling-build1 cache the tweet
  drafter reads, and `nhl-masters-sync-daily` syncs the SOG lanes'
  mirrors. Neither touches MAK-01's caches. (Their Dec 27–30 pause is
  therefore NOT the cause here; they were cleared as suspects on this
  evidence.)
- The last manual refresh before today was Dec 18, 2026, ~14:0xZ, run as
  part of that day's resolver repair
  (`NOVIG-RESOLVER-FIX-2026-12-18.md`, line 39). After Dec 18, nobody ran
  it for 14 days, so every settlement pass from Dec 18 to Dec 31 ran
  against masters ending Dec 18 — exactly what the banked UNRECONCILED
  reasons say ("master max_date=2026-12-18").
- The upstream GCS masters were not the binding constraint. The modeling
  repo's Cloud Run refresh kept advancing them (NBA `last_refresh.json`:
  status ok for Dec 31 games, written Jan 1, 2027 13:01Z; NHL: ok through
  Dec 31, written Jan 1, 2027 12:31Z). Spot evidence from Dec 26, 2026:
  the GCS NHL master had already reached Dec 22 while this lane still sat
  at Dec 18. The data existed; nothing carried it into the lane.

Compounding mechanism, and the reason a refresh alone would not have
fixed this: the runner's settlement sweep gives each fill exactly two
passes (T+2h and T+24h, `ladder.py` SETTLE_FIRST_PASS_H /
SETTLE_SECOND_PASS_H) and then never re-hears it. Every post-restart fill
burned both passes against the frozen masters within 24 hours of filling.
From then on, only a manual `repair_resettle.py` run can settle them —
the same pattern that forced the Dec 18, 2026 repair.

Refresh performed today: `refresh_boxscores.sh` re-run Jan 1, 2027.
Resulting coverage: NHL skater master max_date 2026-12-31; NBA box-score
coverage through 2026-12-31 (games master max 2027-01-01 including
scheduled games); NFL player-stats coverage through the Dec 27–28, 2026
slates (schedules max 2027-01-10). One upstream gap remains, noted in §2:
the Jan 1 NHL refresh had added only 8 of 13 Dec 30–31 games at 12:31Z.

## 2. Re-settlement of the 200 unreconciled fills

Path: the lane's normal repair path — runner stopped, `repair_resettle.py`
(the same family resolver chain and the same `build_settle_fill` the sweep
uses; no hand-written settlement rows), runner restarted immediately
after. One operational note: the first invocation resolved everything
correctly but failed at the banking step because the shell lacked the
`MLB_GCS_BUCKET` env var the launcher normally sets; nothing was banked
by that run. The re-run with the `run.sh` environment banked cleanly:
chunk `Novig/offset_ladder/2027-01-01/20270101T145910Z-5801-0001_e5e93bfb.jsonl.gz`,
416 rows.

Bank-wide, 208 fills were unreconciled before the repair: 196 settled
(88 SETTLED_WIN, 108 SETTLED_LOSS), 12 remain unreconciled. Of the gate
population's 200 unreconciled fills, **196 now settle and 4 still cannot**:

| Fill | Class | Reason |
|---|---|---|
| NBA threes, Thybulle, Dec 19, 2026 (rung_3c) | Did-not-play | Player did not play; the venue's void / Fair Value Settlement treatment of a DNP is not observable from a box score, and the resolver fails closed by design rather than guessing. |
| NBA rebounds, Patrick Williams, Dec 23, 2026 (rung_1c) | Did-not-play | Same class. |
| NBA points, Grayson Allen, Dec 26, 2026 (rung_2c) | Did-not-play | Same class. |
| NHL SOG, Texier, Dec 31, 2026 (rung_2c) | Master gap | His Dec 31 game is one of the 5 of 13 Dec 30–31 games the upstream NHL refresh had not yet added at Jan 1, 12:31Z. Expected to clear on a later upstream refresh plus a repair pass; not a permanent gap. |

The archived cohort's remaining 8 unreconciled fills are the same classes:
7 NBA did-not-play fills (Nov 29 – Dec 2, 2026) and the known McKenna
Dec 5, 2026 NHL did-not-dress case from the Dec 19, 2026 quarantine lift.
The did-not-play class (10 fills across both populations) is a standing
resolver limit, not a data problem: settling them requires the venue's
DNP outcome, which the paper catalog no longer serves once a market has
settled (see `boxscore_resolvers.py` header). The W-P2 verification
(Dec 29, 2026) priced the FVS economics of DNPs on the archived cohort;
it does not give the resolver a per-fill DNP outcome to bank.

## 3. The gate read on the repaired bank (restarted clock, PAPER)

Population and method as in the morning gate read: post-Dec 18, 2026
fills only (order_id not in `lane3_pre_integrity_cohort.json`), bank
loaded with the lane's loader semantics, last occurrence per order_id
wins. Cross-check: the same loader reproduces the archived cohort exactly
as previously recorded (375 of 383 settled, +$187.47 paper), so the
repaired numbers below are on the same basis as every prior read.

| Rung | Filled | Settled | Unreconciled | Filled game-days | Settled game-days | Settled paper P&L |
|---|---|---|---|---|---|---|
| 1c | 91 | 90 | 1 | 13 | 13 | −$12.22 |
| 2c | 96 | 94 | 2 | 12 | 12 | −$37.26 |
| 3c | 32 | 31 | 1 | 10 | 9 | −$4.78 |
| Control | 0 | 0 | 0 | 0 | 0 | $0.00 |
| Total | 219 | 215 (98.2%) | 4 | 13 | 13 days with any settled fill | **−$54.27** |

By league: NBA 150 filled / 147 settled; NHL 36 / 35; NFL 33 / 33.
Before the repair: 19 settled, 6 days with any settled fill, +$11.20
paper on those 19 only.

Markout coverage: 68 of 215 settled fills (31.6%) carry a consensus close
(1c 23/90, 2c 36/94, 3c 9/31). A repair re-settlement cannot create
closes — `consensus_close` exists only where the runner captured the
T-15m close live — so this ceiling is structural for fills already past.
Net closing markout on the covered subsample, for the record: 1c +1.43c
(95% CI [+1.21, +1.64], n=23); 2c +2.20c ([+1.94, +2.46], n=36);
3c +3.27c ([+2.94, +3.61], n=9). Pickoff drift on the same subsample:
−0.10pp / +0.08pp / −0.06pp. These subsample numbers are positive while
realized paper P&L is negative on every rung; the covered fills are a
self-selected minority (fills the runner was watching at the close), so
the two tracks cannot be reconciled at this sample and neither promotes
a rung.

Which bars can now be judged, and which still cannot:

- **Settlement share: judgeable, level met, timeliness failed.** 215 of
  219 fills (98.2%) are settled in the bank, at the clock's ≥98% level,
  and the unreconciled share (1.8%) is under the 2.0% halt line. But the
  clock's bar is ≥98% settled *within 24h*; these fills settled 1–14 days
  late, via repair. The historical timeliness limb fails. Whether a
  repaired bank counts toward the clock is the question in the queued
  Neon pack (`retro/neon-queue/2027-01-01-mak01-settlement-masters-stale.md`);
  this repair produces the numbers and does not prejudge that ruling.
- **160 settled fills per rung: judgeable, FAIL.** 90 / 94 / 31.
- **≥14 game-days: judgeable, FAIL.** 13 filled game-days in total; the
  ladder filled on 13 of the 14 calendar days Dec 18–31 (no fills Dec 24)
  and the bar needs 14.
- **NCM ≥ +0.50c (lower 95% CI ≥ +0.13c), closing markout ≥ +1.50c,
  pickoff-drift caps, Z_cal > −2.0: still NOT JUDGEABLE.** The
  preregistration judges these at n ≥ 160 usable settled fills per rung
  with closing marks; no rung is near 160, and markout coverage is 31.6%
  on a non-random subsample. Missing input remains banked settlements
  with `consensus_close` at promotion sample size, which only future
  fills with live close capture can supply.
- **Realized paper P&L: now fully computable.** −$54.27 paper on the
  restarted clock. Raw P&L is not itself a preregistered promotion bar
  (the gate judges NCM and drift), but the repaired figure replaces the
  morning's partial +$11.20 as the cohort's paper result.
- **Control benchmark: still NOT COMPUTABLE.** Zero Control fills ever,
  on either population; unchanged by this repair.
- **Fallback floor (Neon): not triggered on fills** (219 fills clears the
  30-fill floor); its drift/markout limbs remain unevaluable at the
  gated sample, as in the morning read.

Overall repaired verdict: **sample and game-day bars FAIL on numbers
that can now be trusted; quality bars still NOT JUDGEABLE; settlement
bank is whole (98.2%) but was not timely.** No rung is promoted. Live
graduation remains a separate, unbuilt step and nothing here is a
live-money recommendation.

## 4. The stale-master alarm

Built, small, and inside the settlement job itself (`runner.py`
`settlement_sweep`, plus one coverage field on each local resolver):

- When a family box-score resolver returns UNRECONCILED for a fill whose
  `game_day` is past that resolver's coverage bound, the sweep now emits
  a named error state: an ERROR log line tagged `SETTLEMENT_MASTER_STALE`
  (league, order, game_day, master coverage end, and the instruction to
  refresh masters and run a repair re-settlement), and increments a
  `master_stale_unreconciled` counter in the poll stats. Poll stats are
  banked in every per-poll run record, so the state is visible to a guard
  or a retro from the bank itself, not only by scraping logs.
- Coverage bounds are honest ones, added where the existing `max_date`
  was not a bound: `NBABoxResolver.coverage_date` is the latest game date
  that actually has box-score rows (games_master `max_date` includes
  scheduled future games); `NFLBoxResolver.coverage_date` is the latest
  gameday with any player-stats row (the schedules `max_date` is the
  full-season schedule). NHL uses `NHLSogResolver.max_date`, which is a
  true coverage bound already.
- Tests: `test_ladder_persistence.py` + `test_depth_bank.py`, 16 passed.
  The paper runner was restarted on the new code Jan 1, 2027, 15:12Z. At
  report time it was still in its startup bank-restore phase — the bank
  loader makes three serial passes over 13,104 bank chunks and restores
  today have run past 20 minutes; the process was verified alive and
  actively downloading, and the alarm is live from its first completed
  poll. (The lane was already cycling through restores before this
  repair; restore duration is a pre-existing lane property, not a repair
  side effect.)

What the alarm does not do: nothing yet refreshes the lane-local masters
on a schedule, and nothing auto-runs the repair re-settlement. The alarm
turns the next freeze into a same-day named error instead of a 14-day
silent hole; the response (run `refresh_boxscores.sh`, then a repair
pass if fills burned their two passes) is still manual. Scheduling the
lane-local refresh is a standing-infrastructure change and is flagged
here rather than silently created.

## Sources

- `~/workspace/beezy/MAK-01-GATE-READ-2027-01-01.md` (the read this
  repair answers); `~/workspace/beezy/NOVIG-RESOLVER-FIX-2026-12-18.md`
  (Dec 18 manual refresh + repair precedent).
- Repair run: `repair_resettle.py` output, Jan 1, 2027 (banked chunk
  cited in §2); gate recompute from a fresh GCS mirror of
  `Novig/offset_ladder` after banking.
- Code changed: `novig-offset-ladder/runner.py` (settlement sweep alarm,
  poll stats field), `novig-offset-ladder/boxscore_resolvers.py`
  (`coverage_date` on the NBA and NFL resolvers).
- Cron definitions searched for any job refreshing the lane-local caches
  (none); `nba-masters-sync-daily` and `nhl-masters-sync-daily` bodies
  and run histories read (they feed other lanes).
- GCS `NBA/last_refresh.json` and `NHL/last_refresh.json`, read Jan 1,
  2027.
