# AUT-11 — verified Kalshi prop-mapping table for AUT-09 / AUT-10 (built Nov 16, 2026)

**Outcome: the paper bettor can now resolve NBA prop signals to real Kalshi markets. The verified table is banked, wired into the AUT-10 paper operation, and running on the existing job with no new standing infrastructure. Of the signal families the AUT-01 stream produces, NBA threes resolve completely, NBA rebounds resolve where Kalshi carries the same line, and NHL shots on goal can never resolve because Kalshi does not list that market at all (proven from its own catalog, below). Paper only: AUT-09's four real-money locks are untouched.**

Luc's direction (Nov 16, 2026): build the verified Kalshi prop-mapping table, under his compute-cost rule: no new Cloud Run jobs, no new schedulers, no new always-on anything, because every standing job pushes the mission hurdle farther away.

PR #328 (open, unmerged, stacked on AUT-10's PR #327 branch; retarget to main once #327 merges): https://github.com/lmaynor/mlb-betting/pull/328 — branch `feat/aut-11-kalshi-prop-mapping`, remote commit 5215b7aa (connector push; local commits e2c01e4 + b8e5a31 in worktree `~/workspace/mlb-betting-aut11`). New code: `ev/ownbettor/propmap.py`, a `ChainedResolver` in `ev/ownbettor/resolver.py`, the wiring in `ev/ownbettor/paper_job.py`, and `tests/test_ownbettor_propmap.py` (20 tests).

## What Kalshi actually lists, and what it does not

Checked against Kalshi's own public market metadata (read-only API, declared research User-Agent), Nov 16, 2026:

| Stream family | Kalshi series | Listed? | Live open slate (Nov 16) |
|---|---|---|---|
| NBA points | KXNBAPTS | yes | 393 markets / 8 events |
| NBA rebounds | KXNBAREB | yes | 427 markets / 8 events |
| NBA threes | KXNBA3PT | yes | 458 markets / 8 events |
| NHL goalie saves | KXNHLSAVE | yes, thin | 3 markets / 2 events |
| NHL shots on goal | none | **no** | n/a |

- **Shots on goal is not listed, with evidence:** a full scan of Kalshi's series catalog found no NHL shots-on-goal series anywhere; the only SOG series in the catalog are KXWCSOG and KXWCTEAMSOG (World Cup soccer). A second series, KXNHLSAVES, exists but is dormant (zero open events and markets). The table records this absence in its own family record, so SOG signals stay unmapped by construction rather than by failure, and the daily record can say why.
- All four listed series share one shape: the market title is "{Player}: {N}+ {stat}", the floor strike is N − 0.5 with strike type "greater", so YES is exactly the books' over on line N − 0.5. The market's rules text states the same proposition in words.
- The stream emits no points family today (its market set is NBA threes and rebounds, NHL shots on goal, and saves behind a flag that is off), but points is mapped anyway because Kalshi lists it and the table is also AUT-09's switch-on asset.
- Saves coverage is real but thin: across the settled Oct 23 to Nov 15 window Kalshi ran 328 saves events with only 741 markets (about two goalies per game). The family is mapped for when the stream's saves flag turns on; expect partial coverage.

## How a mapping earns its place (verified only, fail-closed)

A Kalshi market enters the table only when every one of Kalshi's own identity fields agrees: the event title parses to the two teams and the arena-local date; the market title parses to the player and threshold; the yes/no sub-titles match; the floor strike equals threshold − 0.5 with strike type "greater"; the rules text, parsed rather than string-matched, names the same player, threshold, stat, both teams, and the event date; the structured participant record is present; the ticker's player segment opens with one of the event's two team codes; and the occurrence timestamp falls in the game's night window on the event date. Any disagreement and the market is refused and counted by reason. Two different tickers claiming the same (player, stat, line, date) key are both dropped and recorded as ambiguous; the table never picks one.

Name matching follows the same rule. The signal side uses the repo's existing normalized name form, and the Kalshi side must produce the identical normalized form from its own title. There is no fuzzy matching anywhere: a name pair that is not certainly the same person stays unmapped.

Team agreement is token-based, with one verified Kalshi convention handled exactly: Kalshi truncates the nickname to a single letter to disambiguate shared cities, so its event titles carry "Los Angeles C" for the Clippers and "Los Angeles L" for the Lakers, while the odds feed writes "L.A. Clippers" and "LA Lakers". The check requires every Kalshi token but the last to equal the signal's token in position, and the last to be either the full token or its single first letter, with one closed alias expanding the feed's LA abbreviation. The wrong Los Angeles team still refuses, in both directions, and that is tested.

Two date facts were measured, not assumed. The stream's recorded game day is the ET date of the first snapshot that saw the game, not the game date; and Kalshi stamps occurrence at the scheduled start plus exactly 3 hours across the whole sampled slate. The resolver therefore tries the small set of candidate dates (recorded day, ET date of the scheduled start, and the day before), requires the full player, stat, line, and team-pair match on any candidate, and uses the verified occurrence offset only to break a genuine back-to-back tie. If the tie cannot be broken, the signal stays unmapped.

## The banked table and the refresh pattern (cost)

- Banked at `OwnBettor/mapping/kalshi_props.json` in the existing bucket. First bank Nov 16, 2026 (19:42:59Z): **1,281 entries** (points 393, rebounds 427, threes 458, saves 3), zero rejected markets on the open slate, zero ambiguous keys, 739 KB.
- Refresh rides inside the existing `ownbettor-paper` firing, which is the cheaper of the two patterns allowed: each firing reads the banked table (one small bucket read, the negligible per-run addition) and rebuilds it inside that same firing only when it is older than 24 hours. A rebuild is about a dozen public-API calls (events, markets, and the fee lookup for each of four series), once a day, inside a run that already exists. If a rebuild fails, the firing keeps the stale table and records that; if no table exists and the build fails, the operation degrades to the recorded table alone and records that too. A table problem never fails a firing.
- **No new Cloud Run jobs, no new schedulers, no new always-on anything.** Added recurring cost: one small bucket read per firing plus roughly a dozen public API calls per day. Effectively zero against the mission hurdle, and stated here so the Dec 2 AUT-10 review can check it.

## Proof, from the operation's own records

Two pieces of evidence, both produced by the shipped code:

1. **Historical resolution proof.** The AUT-01 Nov-window cohort was re-derived locally with the stream's own code (37,812 ledger rows; **392 gate-passed FILLED signals**: 174 rebounds, 116 threes, 102 shots on goal) and resolved through the production resolver against a table built by the production builder from Kalshi's **settled** markets for the same window (31,488 mapped entries across the four listed families; about 6 to 7 percent of settled markets were refused because Kalshi's own participant fields disagreed with each other, and zero keys were ambiguous). Results:
   - **NBA threes: 116 of 116 resolved (100%).** Kalshi's threes ladder steps by one, so every book line has a counterpart.
   - **NBA rebounds: 80 of 174 resolved.** The 93 misses are lines Kalshi never carried: its rebounds ladder steps by two (a player is listed at 3.5, 5.5, 7.5, and so on), so a book line of 6.5 has no Kalshi market. One further miss is a date mismatch. This is a structural property of Kalshi's listing, not a matching failure, and it caps what the rebounds lane can ever execute on Kalshi at roughly half its signals.
   - **NHL shots on goal: 0 of 102, family not listed** (see the catalog evidence above).
   - Zero ambiguous, zero player-not-listed, zero team mismatches after the Los Angeles convention was handled.
2. **Live operation proof.** The updated image (`mlb-betting-feeds:ownbettor-paper-20261116b`) was deployed to the existing `ownbettor-paper` job (job and scheduler updated in place; nothing created). The first scheduler-fired run on it banked its summary at `OwnBettor/runs/run-2026-11-16T194905Z.json` with `mapping: {source: cache, entries: 1281, built_at: 2026-11-16T19:42:59Z, refreshed: false}`: the operation is reading the verified table on its own cadence. That firing scanned the current 462-row ledger and found zero actionable signals, which is still the truthful state of the stream (its first day passed nothing upstream); live resolution counts will accumulate in the run summaries and the daily record as the Nov 17 ledger refresh lands.

## Isolation

AUT-01's code, schedulers, evaluator, and banks are untouched (read-only ledger consumption, exactly as AUT-10 already did). No contact with PRD-04 or RES-11. AUT-09's four real-money locks are untouched and unweakened; `OWNBETTOR_LIVE_ARMED` remains set nowhere; the paper job still refuses to run under a live-armed config. The resolver change is additive: the recorded table is consulted first, the prop table second, and a signal that matched before matches identically now.

## Tests

20 new tests in `tests/test_ownbettor_propmap.py`: all-family build; rejects for strike shape, rules-text disagreement, participant disagreement, and occurrence outside the night window; the same-key collision drop; exact resolution; the Jr. suffix fold; the late western game resolving on a candidate date; line-not-carried, team-mismatch, and shots-on-goal refusals; the back-to-back occurrence tiebreak and its unmapped fallback; both Los Angeles directions; refresh build, bank, cache, and stale-fallback paths; and a paper-job integration test showing a FILLED prop signal that previously died as unmapped reaching the venue with the verified ticker. Ownbettor plus AUT-01 shadow suites: **91 of 91 pass**.

## Standing notes for the Dec 2 review

- Rebounds executability on Kalshi is capped near half by the two-step ladder; if the rebounds lane matters for switch-on, that cap belongs in the AUT-09 readiness picture.
- Saves coverage on Kalshi is thin (about two goalies per game in the settled window); the mapping is ready, the listings are the limit.
- The occurrence offset (+3h) is a measured Kalshi convention used only as a tiebreak; if Kalshi changes it, ties fall back to unmapped rather than to a wrong market.
