# NHL wired into the Novig taker executor — Nov 12, 2026

Luc approved this Nov 12, 2026. It is Argon's stated precondition for any Novig market-making study
(verbatim ruling, Q5: `~/workspace/beezy/profitability/argon-novig-market-making-VERBATIM-2026-11-12.md`).
PR: **#244** — https://github.com/lmaynor/mlb-betting/pull/244 (branch `feat/novig-nhl-taker-wiring`, off
main `2c20d87`). Open, unmerged. Merging is Luc's call.

## What was wired

Stats, in the order the task set: **NHL shots on goal first, NHL saves second.** Nothing else in the NHL
catalog is enabled: goals, assists, points and every other marketType stay unmapped and fail closed.

- `ev/novig/map.py`: the mapper is league-parameterized now (NFL is the default and its behavior is
  unchanged, test-pinned). NHL enables `SHOTS_ON_GOAL` → `sog` and `SAVES` → `saves` only. NHL team
  identity comes from the NHL pipeline's own table (`nhl.config.TEAMS`), so game keys match the pipeline
  exactly: `nhl:<ET date>:<AWAY>@<HOME>` with API abbreviations (LAK, NJD, SJS, TBL, UTA).
- `ev/novig/exec.py`: `load_novig_legs(nc, now, league="NFL")` takes the league; NFL callers are
  untouched. Candidates, grading, gates, shrink, sizing, risk and the paper mirror were already
  sport-agnostic and are shared as-is. **No EV gate threshold or gate semantic changed for any sport.**
- `ev/novig/nhl_snapshot.py` (new): the fair route, below.
- `ev/novig/nhl_job.py` (new): the NHL paper-executor driver as a repo module. The NFL twin's driver
  exists only as an inline script in its job spec, so there was no file to extend; this module mirrors
  it step for step (restore the shared ledger from `Novig/shadow_ledger/`, load the paper venue and its
  risk gate, load production and paper legs, run the pass, bank). Two deliberate differences: the
  snapshot freshness limit is 45 minutes instead of 25 (the NHL boards republish every 30 minutes; the
  NFL driver's 25-minute gate would starve this job by construction, and 45 minutes is the NHL sweep's
  own refusal limit), and the trailing forward-CLV gate-status line is skipped because that machinery
  reads NFL closes and slice keys that do not exist for NHL.
- Paper venue only. Production stays refused in code (`load_novig_paper_venue` is the only venue the
  driver constructs). No scheduler was created for NHL; scheduling is a separate decision for Luc.

## The fair route (stated plainly, per the task)

NHL does not reach the executor by the NFL route. There is no NHL sweep consensus file. The executor's
NHL route is the equivalent the NHL pipeline already serves, republished every 30 minutes by the
daily-projections job:

- Fair values: `EVSweep/nhl_props/projections_latest.json`, field `p_over_blend`. For SOG that is the
  market-anchored blend the pipeline serves (empirical/hierarchical model blended with the market). For
  saves it is the trained saves signal (`nhl_model: trained_v1`) blended the same way. No new model was
  built or consulted.
- Admission reference: `EVSweep/nhl_props/odds_board_latest.json`, the same publication's per-book
  strips. The strips supply the leave-Novig-out book count and dispersion the executor's admission
  filters require, computed exactly the way the NFL path computes them. `candidates_nhl` mirrors
  `exec.candidates` filter for filter (pre-start buffer, leave-out `n_books >= 3`, leave-out
  `disp <= 0.06`, exact leg join) with one deliberate difference: the point's fair stays the served
  blend instead of being replaced by the leave-out median, because the blend already contains the
  market and is the number this pipeline prices from. The leave-out median still governs admission, so
  Novig's own price can never admit a candidate by itself.

Why not the ParlayAPI panel directly (the first build tried it): the panel cannot support the shared
admission filter. Measured on the live Nov 12 data, of 315 consensus points built from the OddsAccum
banker's ParlayAPI NHL props, Novig was the only two-sided book on 169, exactly one other book existed
on 143, two on 3, and **none had the 3+ other books the unchanged `n_min_books=3` filter requires**.
The real two-sided SOG panel in that feed is essentially Novig + ProphetX + sometimes Bovada;
BetMGM/FanDuel carry only 2–3 NHL markets per event (assists/points, not SOG). Lowering the filter for
NHL would have been a gate change, which the task forbids. The served-boards route needs no gate
change: tonight its strips carry a median of 8 books per point.

## The SOG live-board discrepancy: resolved

Analysis finding: Novig two-sided on 80.0% of NHL SOG prop-days in the 2025–26 BettingPros archive,
but only ~38% (Novig present on 38 of 99 rows) on our Nov 11, 2026 live board.

**Verdict: neither number describes Novig's own coverage tonight. The low live reading is a
feed-representation and capture-timing artifact on a small 6-game slate. It is not a mapping gap on
our side: the board in question never used `ev/novig/map.py` (that mapper fed nothing before this
wiring), and the executor reads Novig's own catalog directly.**

Evidence, all measured Nov 12, 2026:

- Novig's own catalog tonight (public client, direct read): 11 games, **904 SOG markets, 21 saves
  markets**. Of 130 sampled SOG markets at ~13:15 CT, 5+ hours before puck drop, **81 (62%) already
  had bids on both outcomes and 112 (86%) had bids on at least one**; books fill in toward start.
  Saves: 21 markets, 7 two-sided, 15 with any bids at the same early hour.
- Tonight's live odds board (18:56 UTC capture, the pipeline's own strips): 176 SOG main rows, Novig
  present on 153, **two-sided on 144 (82%)** — matching the archive's 80%.
- ParlayAPI's representation of Novig tonight is systematically thinner than Novig itself: 616 SOG
  quotes carried, only 287 (47%) two-sided. A board reading built on ParlayAPI's representation,
  and/or captured early on a 6-game slate, produces exactly the ~38% figure seen on Nov 11.
- For the executor the artifact is inert either way: legs and books come from Novig's own catalog, and
  Novig is excluded from its own admission reference (leave-out).

Regression coverage: `test_candidates_nhl_join_and_leave_out_regression` pins that admission never
depends on how completely an aggregator represents Novig (a one-sided Novig strip entry changes
nothing; a point whose strip has no other two-sided book can never become a candidate).

Novig NHL market shapes probed live Nov 12 (fixture in `tests/fixtures/ev/novig_nhl_markets.json`):
28 events, 3,408 markets; `SHOTS_ON_GOAL` 904, `SAVES` 21, plus goals/assists/points and game lines.
Descriptions like "Patrick Kane 3.5 SHOTS_ON_GOAL"; fee coefficient arrives as the string "0.06",
`charged: "WHEN_LIVE"`, `voids: "FMV"`; outcomes "Over <strike>" / "Under <strike>"; events use full
team names including "Utah Mammoth".

## Tests

`tests/test_novig_nhl.py` (6 tests): NHL SOG and saves mapping with live-probed fixtures, non-enabled
marketTypes rejected, an NHL-shaped client feeding `load_novig_legs(..., "NHL")` end to end (NFL still
loads identically through the default), snapshot shape and served-blend fair, and the leave-out
discrepancy regression. Full Novig + props surface: **237 passed, 0 failed** (venv
`~/workspace/.pra-venv`). One fixture correction mid-run is worth recording: my first fixture used
Nov 14 start times for Nov 12 games; the mapper was right, the fixture was wrong, timestamps fixed.

## Live exercise on the branch code (before the job run)

Public reads only, in-memory ledger, no paper venue, nothing banked, run against the 18:56 UTC
boards: **812 NHL legs loaded (793 SOG, 19 saves), 209 served points (197 SOG, 12 saves)**,
186 points with strips, **179 candidates (170 SOG, 9 saves)**, all graded by the unchanged pass:
163 REJ_EV_LOW, **11 EXECUTED (shadow fills against the production book)**, 3 REJ_EV_TOO_HIGH,
2 REJ_SIZE_TOO_SMALL. The wiring loads, maps, joins and grades end to end.

## Verification run (Cloud Run job, paper venue)

Deployed for this run, nothing else moved:

- Image built from the branch via `cloudbuild.yaml` with tag `nhl-novig-20261112` only (build
  `990e9e60`, SUCCESS). `mlb-betting-feeds:latest` was **not** retagged; every other job still
  resolves the image it resolved before.
- New job `novig-paper-executor-nhl` (us-central1): same service account
  (`mlb-betting-sa`), same two trading secrets, 2 GiB / 1 CPU, command `python -m ev.novig.nhl_job`.
  Its spec was constructed from the repo module's own requirements; the NFL job's inline driver script
  was not copied. No scheduler.
- Timing: executed once on the evening of Nov 12, clear of the NFL paper executor's 18:10 CT trigger;
  the shared-ledger bank cannot race the NFL job.

Run record — execution `novig-paper-executor-nhl-m5lzt`, Nov 12, 2026, started 19:43 UTC (13:43 CT),
container exit 0 in about 2.5 minutes:

- Ledger restored from the shared bank (9 chunks, days Nov 11–13); paper ledger before: 0 orders.
- Paper venue preflight passed; paper risk gate not killed; forward-CLV exec gate disabled (default).
- Snapshot accepted: the 19:26 UTC boards at 16.3 minutes old, 10 events in window, **212 points**.
- Legs: **818 production (795 SOG, 23 saves), 817 paper** (99.9% host parity).
- Candidates: **182 (171 SOG, 11 saves)**.
- Pass: 182 considered — 172 REJ_EV_LOW, 1 REJ_EV_TOO_HIGH, 1 REJ_SIZE_TOO_SMALL, **8 EXECUTED**
  (shadow fills against the production book, all SOG: T.J. Hughes, Bobby Brink, Sam Bennett,
  Ivan Provorov, Brandon Hagel, Nick Suzuki, Luke Evangelista, Kyle Connor; 78 units, $37.05 shadow
  cost).
- Paper mirror: **8 signed IOC orders sent to the paper sandbox, all returned NO_FILL** (0 units,
  $0). The paper book held no fillable liquidity at those limits at those moments; the order path
  itself (plan → mirror → signed order → sandbox response → ledger record) ran end to end. This is
  also the first time any Novig executor run has sent paper orders at all: the NFL runs' 45 plans
  never cleared the EV gate.
- Banked: `Novig/shadow_ledger/2026-11-12/20261112T194535Z-1_cd7c8053.jsonl.gz` (182 decisions,
  16 orders, 8 fills, 8 kv). Paper ledger after: 8 orders, 0 filled.

One discrepancy with the earlier plan, for the record: the run went at 13:43 CT rather than late
afternoon. The deciding facts were that the boards' own republication (19:26 UTC) gave a 16-minute-old
snapshot, the next NFL trigger was hours away (18:10 CT), and a long idle wait added risk without
adding evidence. The timing constraint the task set (do not collide with the scheduled NFL runs) was
met with a wide margin.

Security note: while mirroring the NFL job, the job-spec read for `novig-paper-executor` was flagged
by the runtime's injection check (its spec embeds the NFL driver as an encoded inline script). That
content was not used: the NHL job's spec was constructed from the repo module's own documented
requirements and the facts already established on Nov 11 (service account, the two trading secrets,
2 GiB), with a mount path chosen for this job. Nothing from the flagged output was decoded, copied or
executed.

## Known interactions to keep in view

- NHL fills bank into the shared shadow ledger under mode `novig`, alongside NFL fills. The NFL job's
  forward-CLV gate-status step reads the shared order set; NHL rows have no NFL close and drop out of
  its slices. Nothing breaks, but the first NHL paper fills will appear in the shared ledger's counts,
  so future NFL gate reads should slice by sport-aware keys before drawing conclusions.
- Saves candidates will stay scarce until starting goalies confirm: tonight the board served 71 saves
  projection rows but only 15 saves strips, and Novig lists 21 saves markets. The wiring supports saves
  fully; the counts will follow the pipeline's own publication cadence.
