# Sonnet fleet verification, batch 2 (items 10, 11, 13, 14, and the re-scoped item 3 gate map)

Dec 27, 2026. Read-only verification. Every deliverable was read from its branch through the GitHub API and checked against git, the live code branch, or local disk. Nothing was merged, no worker branch was edited, and no repo owner was contacted. No secret value was read into this report; the one secret check below reports file, line, variable name, and length only.

Branch tips read: beezy-ops/sonnet-s1-gap-analysis, beezy-ops/sonnet-branch-decision-cards, beezy-ops/sonnet-mod02-phase2-verdict, beezy-ops/sonnet-registry-refresh, beezy-ops/sonnet-gate-audit-map. Code checked in ~/workspace/mlb-betting-mak02-participation at 2156057 (the live mak02 branch tip the workers cited).

## Item 10, S1 round-4 gap analysis: claim (a) FAILED, claim (b) VERIFIED

**Claim (a), "no round-4 / 251-test suite state exists as described": FAILED as stated.** The worker wrote that "nothing on git is called round 4, and 251 appears nowhere." Both halves fail against the branch tip it read (2156057):

- Fourteen tests named `test_r4_*` are committed at that tip in tests/test_s1_runner.py, tests/test_s1_clv.py, and tests/test_s1_read.py (test_r4_c1 through c5 and l1 through l4). They match, name for name, the 14 new tests in the parent-reviewed local build report (~/workspace/beezy/OPS-225-ROUND4-BUILD-2026-12-26.md), which documents the round-4 fix build on Dec 26: all nine round-3 blockers built in the S1 layer, suite 237 to **251 passed in S1 scope**, nothing deployed, S1 left kill-paused on pre-fix code.
- The worker's own counts are right and match mine exactly (380 test functions in beezy-ops/mak02-participation/tests at the tip, 73 of them in the S1 test files), which is how the miss happened: it counted the S1 files without reading their names, and searched documents rather than test names for "round 4."
- What remains true in the worker's framing: no suite at the current tip totals 251 (the count was the build-time S1-scope figure and the tree has grown since; the reports cite 410 passing in the full mak02 suite after the gate-audit fixes), and the round-4 code was never deployed to the S1 service. The correct statement is: a round-4 fix suite exists on git and was never launched; the gap analysis's objection mapping is a mapping against that post-round-4 code, not against pre-fix code.

**Claim (b), kill recovery marks a quote cancelled after two empty scans and 120 s via an un-paginated list call: VERIFIED, every citation.**

- s1_runner.py:79-80: `SEND_UNCERTAIN_ABSENT_ROUNDS = 2`, `SEND_UNCERTAIN_GRACE_S = 120.0`. `_record_absent_round` at :1735, proof condition (rounds >= 2 and elapsed >= 120 s) at :1755-1756. The kill-recovery path sets Q_CANCELLED with note `kill_recovery_absent_past_grace` at :2242 (resolution `absent_past_grace`, :2251 and :2261); the no-ID uncertain-send path at :2279-2325 resolves the same way, as the report says.
- The scans: s1_runner.py:1832 `client.get_quotes(status="open")` and :1884 `client.get_quotes(status="executed")`. In mlb/execution/kalshi/rfq_client.py, both `get_quotes` definitions (:134 and :145, two client classes) are a single request with no cursor handling; only `get_rfqs` (:72-86) follows a cursor. The watchdog's docstring (ttl_watchdog.py:339-346) records that the production list endpoint rejects unfiltered queries with HTTP 403, live-verified Dec 26. The report's conclusion stands: the absence proof rests on listings that cannot paginate and would error unfiltered in production; the error path retains the reservation (fails safe) but cannot resolve by listing.

## Item 11, the 35 decision branches: VERIFIED WITH NOTES

The combined claim (premise check plus the 18 cards): 25 of the 35 audit branches already have their content on main (17 merged with PR head equal to tip, 8 more of the remaining 18 landed via replacement PRs), and only a handful hold unique work. I spot-checked seven landed claims and all five unique-work cards.

**Landed claims, all confirmed against the API:**

- feat/anon-traffic-id: PR #202 closed unmerged, head c07ef8f equal to the branch tip. Replacement PR #208 merged (head feat/anon-traffic-id-v2); its merge commit is an ancestor of main (compare: ahead 637, behind 0). The premise check's "genuinely unmerged" label for this branch was wrong, as the card says.
- feat/rfq-taker-window2-wiring: PR #348 closed unmerged, head 1f0b36e equal to tip. Replacement PR #356 merged, head 3ddcec3f; merge commit an ancestor of main (ahead 281, behind 0). All four branch files are byte-identical to their blobs at 3ddcec3f (ev/kalshi_rfq_taker_replay.py, scripts/kalshi_rfq_taker_replay.py, and both test files). Landed, exactly as the card says.
- feat/kalshi-rfq-quote-more: PR #146 merged, head 27a3251 equal to tip, merge commit an ancestor of main (ahead 861, behind 0). The audit's top money-adjacent "do not land" item is already on main.
- claude/kalshi-rfq-combo-lay-2b9f5e: PR #115 merged, head 5a84be4 equal to tip, merge commit an ancestor of main (ahead 913, behind 0).
- claude/nfl-props-generative-model-dafff0: PR #148 merged, head 56d600c equal to tip, merge commit an ancestor of main (ahead 864, behind 0). The engine the audit called "the only copy" is on main.
- feat/confidence-gated-engine-eval: PR #196 closed unmerged, head 95e9073 equal to tip; replacements #197, #198, #199 all merged, all three merge commits ancestors of main (behind 0 each).
- feat/nba-skewed-points-marginal (seventh, beyond the required six): PR #189 closed; replacement #207 merged, merge commit an ancestor of main (ahead 639, behind 0).

**Unique-work cards, core claims confirmed at the tasked level:**

- analysis/hr-model-bakeoff: branch exists; diff vs main is exactly as the premise table states (30 commits ahead, 14 files, +2468/-11), including the held-back HR feature work in mlb/runners/build_hr_features.py (+245/-3) and the bakeoff tooling. Archive-as-tag holds up.
- analysis/nrfi-historical-odds: final diff matches exactly (11 commits, 10 files, +1665/-20). The history claim also checks out: commits ece14a3d and 9593c231 each carry about 146k changed lines (146,001 and 145,986 by the API's per-commit totals), and a filename under a literal Windows user path exists in the branch's history (existence confirmed; the path is not reproduced here). The card's squashed-tag advice follows from evidence.
- feat/nba-game-models: diff matches (5 commits, 30 files, +2681/-3). One counting note: 23 files carry "added" status against the merge base where the card says 22 of 30 are absent from main; path-absence on today's main was not re-proved file by file, so read the unique count as 22 to 23, not an exact 22. The dangling-reference claim is confirmed: main's CONTEXT.md names the branch ("written by nba/games/bp_games.py on feat/nba-game-models").
- spike/first-inning-runsim: diff matches (2 commits, 5 files, +679/-0). The decision doc exists only on this branch (handoffs/handoff_runsim_decision_2026-06-11.md) and carries the FAIL verdict with its gate table (AUC 0.535 vs 0.624 against a >= 0.55 gate, n=3843). Tag-or-copy before deleting, as the card says.
- reference/feature-recipes: diff matches (2 commits, 3 files, +1379/-0). The third-party / no-license claim is confirmed from the branch tree: no LICENSE file exists at the branch root or among the added files, and the added README and both file headers state the code was lifted or extracted verbatim from two named external projects (gmalbert/baseball-predictions and MLBDailyProjections). The card's delete-with-no-tag recommendation is evidence-backed; a tag would preserve unlicensed third-party code in a public repo permanently.

**Notes.** (1) The 22 vs 23 count above. (2) "25 of 35 on main" is an arithmetic sum of the premise check's 17 and the cards' 8; every structural claim I tested (PR state, head equality, merge ancestry, blob identity, diff totals) held, but the content-equivalence readings inside individual cards were sampled, not exhaustively re-proved. (3) Luc has already answered the delete-safe question ("Not now"); nothing in this verification changes that. The cards and this count are for when he wants them.

## The BettingPros key claim: CONFIRMED on main, in a public repo

Two cards flag a hard-coded BettingPros web key that main also carries. Verified by presence and location only (a scripted scan reported variable name and literal length; the value was never printed):

- mlb_core/odds/bettingpros.py, line 44 on main: `API_KEY` assigned a 40-character literal. (The branch version carries it at line 42; main has since moved on, as the card says.)
- scripts/bettingpros_hr_api.py, line 66 on main: `API_KEY` assigned a 40-character literal.

The repository lmaynor/mlb-betting is **public** (API visibility field: public). The code comment describes the constant as the public web key embedded in BettingPros' frontend; whether it is truly a public key is the cards' open question, not something this check settles. The exposure fact itself is settled: a 40-character API key literal sits in two files on main in a public repository. Rotation or removal is Luc's call, and it is a code change, not a branch decision.

**Addendum, owner ruling (Dec 27, 2026, 22:33 CT):** Luc ruled that the BettingPros key described in this section is a public frontend key by design. It stays as is: no rotation, no history scrub. Do not re-flag.

## Item 13, mod-02-phase2 verdict: VERIFIED

The branch's report (MOD-02-PHASE2-CHECKOUT-VERDICT-2026-12-27.md) states the same two blob hashes confirmed from this side: 28b5737f81bc... for tests/test_decisions_claim_packaging.py and a2179b84f511... for tests/test_nfl_props_hierarchical.py, identifies them as the OPS-18 CI repair already on main via the snapshot push (PR #371), and recommends DISCARD of the two uncommitted VM edits subject to the read-only VM hash check. That check has since been run from this side and came back clean (both files byte-identical to main), so the recommendation now stands on completed evidence. The report also corrects the cleanup record's framing (the remote tip is the plain merged head of PR #370, not a re-created replacement), which matches the PR record.

## Item 14, registry refresh: VERIFIED WITH NOTES

- **OPS-226 row byte-identical: confirmed.** The definition row is the same 28,428 characters with the same hash (0d259542...) in the refresh branch's WORKSTREAMS.md and in the docs branch's current registry (tip bd2d5416 line). The Dec 27 launch correction survived the refresh untouched.
- **Front matter and rollup changes present: confirmed.** The refresh file carries the added front-matter paragraph and the rollup under the new heading "In-flight epics rollup (refreshed Dec 27, 2026; first written Nov 13, 2026)" at line 20, grown from 17 to 20 prefix lines per the worker's note.
- **OPS-231 citation: fixed as claimed, target exists on disk.** The refresh removes the nonexistent NOTES.md from the tape-readback-rs file list and rests the row on RUST-TAPE-READBACK-2026-12-26.md (adding RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md to the artifacts cell). The read-back report exists on local disk at ~/workspace/beezy/RUST-TAPE-READBACK-2026-12-26.md. Note, as the worker disclosed: none of these report names is in git; they are local files, so the checker's clean rerun is a local confirmation, not a git one.
- **Other rows differing from the current docs registry: exactly two, and neither is the refresh worker's doing.** A row-by-row comparison of all 508 definition rows between the two files shows differences only in OPS-231 (the fix above), OPS-232, and OPS-37. The OPS-232 and OPS-37 differences are step notes pushed to the docs branch by the witness and tweet-drafter lanes after the refresh branch forked; the refresh file simply predates them. Against its own base, the worker's claim "exactly one definition row changed" holds.

## Gate map (re-scoped item 3), rows 44, 31, 34: all three VERIFIED

- **Row 44 (control has no Jan 17 stop): VERIFIED.** A search of the whole mak02-participation tree for the stop date and stop constants hits only S1 and S2 files: s1_config.py:22 (`QUOTES_STOP_TS`, Jan 17, 2027 23:59 UTC) and s2_config.py:53-54 (`QUOTES_STOP_UTC = "2027-01-17T23:59Z"`). candidate.py, engine.py, risk.py, runner.py, journal.py, settlement.py, and final_read.py contain no stop. The guard trap is real: service_guard.py exists to keep ops-223-runner installed and active ("Service not active -> start it"), run by the 5-minute health-check cron, with the kill switch as the only documented exception (exit 3, start nothing). And final_read.py sets the read's end to `time.time()` when no as-of is passed (the `end_ts` line at the head of the payload builder, :1368 in the map's numbering), with no clamp to Jan 17. A plain service stop on Jan 17 would be reversed by the guard within minutes, and a late read would silently include post-stop quoting. Both of Luc's options (operational stop of service plus guard together, or a dated amendment) are correctly framed in the map.
- **Row 31 (source_ts is tape receive time; book-side fields unread): VERIFIED.** consensus_tape.py builds source_ts from the tape rows' `t` values only: ts_a is set from the row's `t` (consensus_tape.py:951 `float(y.t)`, :995 `float(row_t.t)`), and the leg source_ts is the max over contributing books of those stamps (:721-722), per the map's table (ingestion at :562-568). A grep for `quote_ts` and `book_ts` across every Python file in mak02-participation, tests included, returns zero hits: nothing reads the book-side timestamp fields the rows have carried since OPS-217. The staleness gates therefore measure change-or-reprint age, not quote age, exactly as the map says.
- **Row 34 (timing_known at s2_runner.py:506, fails closed): VERIFIED.** Line 506 is exactly `timing_known = bool(starts)`, with `starts` built at :504 from only the built legs that carry a start time, so a basket with one start-less leg records timing_known true in its metadata. The decision itself does not use that field: the authoritative extraction is s2_decide.py's `_extract_timing`, which returns False if any leg's start is missing, and the runner's field is only written into the decision metadata (:443, :522, :593). Metadata wrong, decision fail-closed, as the map says. (The same expression at s2_engine.py:581 is reached only after a complete leg build, so the map's "harmless there" note also checks out.)

## What this batch did not check

- The remaining gate-map rows (29, 32, 36, 40, 43) and the rest of item 10's objection table and item 14's rollup line-by-line sourcing were not re-verified; only the tasked claims were.
- Item 11 cards beyond the spot checks above rest on the readers' own diff reads, as their index discloses.
- Nothing was run: no tests, no suites, no services. Test-count claims are counts of committed test functions, not run results.
