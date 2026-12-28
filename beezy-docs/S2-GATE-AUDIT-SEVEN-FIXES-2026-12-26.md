# Gate-Audit Seven Fixes — the shared/frozen-code corruptions, fixed

**Date:** Dec 26, 2026 (landed overnight into Dec 27, ~03:20Z)
**Authorization:** Luc, Dec 26, 2026: the Thompson-twin tape defect at 20:31 CT ("Fix the Thompson-twin tape defect now under the same authorization"), then "Fix the 7 too" at 20:31 CT. That word covers exactly the seven decision items in the gate-integrity audit (S2-GATE-INTEGRITY-AUDIT-2026-12-26.md), in the shared tape reader and the frozen control's code, and nothing beyond them.
**Outcome: all seven fixed, each with its own commit and a named test that fails on the pre-fix code and passes after. Full mak02 suite: 403 passed at start, 410 passed at the end, zero failures. Both runners restarted onto the fixed code (control first, then S2) and verified armed and advancing. Money state unchanged throughout: 0 quotes, 0 executions, $0 moved in both arms.**

## What each defect could have done, and what changed

1. **The Thompson twins could have repriced a live quote onto the wrong brother.** The tape reader's protection against Amen/Ausar Thompson sharing one name-code only fired when the second twin's name was first registered on the very line a ticker had claimed. If his first rows landed on a different line, the claimed line was never poisoned, and his later rows overwrote the first twin's book slots, so a claimed ticker priced off the wrong player's quotes. Now the moment a name-code carries two players, every keyed key under that code is poisoned, on every line, in either arrival order. Ambiguous identity still stays unmapped; nothing is guessed. Commit 4dbeba1; test `test_twin_arrival_order_cannot_defeat_revocation` replays the audit's traced counterexample.
2. **A prop ticker demanded too early was dead until the runner restarted.** The reader cached a failed ticker resolution permanently: a ticker first looked up before its tape rows arrived stayed unmapped even after the rows were polled in. Failed resolutions are now tagged with the keyed-rows generation they were computed in and recomputed once new tickerless rows land; successful resolutions stay cached. Commit ecc238e; test `test_negative_resolution_does_not_stick` replays the audit's counterexample shape.
3. **A producer-side tape rewrite would have silently priced a file that no longer exists.** The reader treated every file shrink as a rotation and carried state across it, so a shorter in-place rewrite mixed the replacement with the old content and kept returning books the new file no longer contains. Now an inode change (the producer rotating to a new file) still carries state, as the keying-join landing intended, while a same-inode shrink is a content replacement: state resets and the replacement is re-read from the start. The two rotation tests that simulated rotation by rewriting the same path now rotate by atomic replacement, matching the producer; their carry-over assertions are unchanged. Commit e062bac; test `test_poll_in_place_rewrite_resets_state`.
4. **The admission schedule map had no aliases at all.** Even the Pelicans and Jazz games the leg builder could resolve never entered the schedule cache both arms' admission filters read. The map now resolves through the same alias fallback as the leg lookups, and the game keys it emits stay tape-canonical. Commit b1c7ff0; test `test_schedule_mapping_resolves_espn_alias_games`.
5. **The frozen control was blind to five teams.** It had no ESPN alias fallback at any of its three lookup sites, so every basket touching NOP, UTA, GSW, NYK, or SAS died before the engine as NO_ESPN_STATE: 42,150 baskets on Dec 26 flow, its largest silent-kill class after timing. All three sites now resolve through the alias fallback; unresolvable games still fail closed. Commit ab1c59c; test `test_alias_games_reach_the_engine_instead_of_no_espn_state`. **Live proof:** the last NO_ESPN_STATE skip in the control's log is 03:11:29Z, before the restart; at 03:14:18Z a NOP@BKN + PHX@DAL basket reached the engine and was journaled as a decision (ABSTAIN_TIMING, on the merits, the game had tipped). It is the first alias-game decision in the arm's history.
6. **The control's first-ever quote would have been aborted as "stale."** Its send-freshness guard was wired to the RFQ's websocket receipt time, so the 250ms bound measured receipt-to-decision latency (funnel median 17.7s, p95 94.6s) instead of snapshot-to-transmission. It never fired only because the control has never produced a quote. The guard now measures from the handler's snapshot-assembly time, the same correction S2 received earlier on Dec 26; constituent freshness is still enforced independently by the leg-age check. Commit 20e3842; test `test_queue_lagged_rfq_still_transmits` (a quotable basket received an hour before decision now transmits; pre-fix it journaled UNSENT).
7. **A leg timestamped in the future counted as fresh.** The frozen candidate's leg-age check was one-sided: a future source_ts yields a negative age and passed. The check is now two-sided (0 <= age <= 2s), matching S2's three staleness checks, and the control's last-look basket-state check takes the same bound. Commit 08a9b09; test `test_future_input_rejected`.

## The frozen-six change, stated plainly

Item 7 changes candidate.py, one of the frozen six. It was made under Luc's explicit authorization above, and only that change: the manifest was re-frozen in commit 2156057 (new manifest_hash 41ca61c3…, candidate.py hash updated, the other five files' hashes and both configs byte-identical to the original freeze), manifest.verify() returns OK against the amended manifest, and the amendment is recorded as a dated addendum in OPS-223-LAUNCH-2026-12-23.md with the original freeze text and hash preserved. Items 4-6 touch runner.py, which is not one of the frozen six (the audit noted the manifest boundary never covered it). No term changed anywhere: envelope, caps, bands, windows, TTL, exactly-one quantity, and the Jan 17, 2027 quote stop are all untouched. No fix required changing a term rather than a mechanism, so no item was stopped as a decision item.

## Deployment and live state (Dec 27, ~03:12-03:16Z)

- ops-223-runner restarted first (new MainPID 39292, started 03:12:05Z): status mode "armed", killed=false, decisions advancing (142,887 -> 142,923 in the first minutes; 89 new decisions in the sampled window).
- ops-226-runner restarted second (new MainPID 41330, started 03:13:41Z): status armed, killed=false, probe_pending=false, decisions advancing (114,599 -> 114,672 in the sampled window), 0 quotes / 0 executions.
- Frozen manifest verifies True against its amended state (manifest.py verify: MANIFEST OK, and the startup manifest gate in the S1/S2 test files passes).
- ttl-watchdog: active throughout, never restarted; sweeps landing every ~2.3s at the post-restart check, 0 errors, owned_open 0.
- ops-225-runner (S1): inactive, untouched, still paused.
- Twin fix live verification: no Thompson-leg basket has reached S2 since the restart (241 decisions sampled, none carrying a Thompson leg; the HOU/DET slate is not in tonight's late window), so item 1 is verified by the replayed counterexample test, not by a live basket. Item 5 is verified live (above). Items 2, 3, 4, 6, 7 are verified by their named tests plus the runners' clean operation on the new code.

## Commits (branch beezy-ops/ops-223-mak02-nearfair-participation, local; the estate-wide push block is unchanged)

| Item | Commit | Test |
|------|--------|------|
| 1 twin revocation | 4dbeba1 | test_twin_arrival_order_cannot_defeat_revocation |
| 2 negative cache | ecc238e | test_negative_resolution_does_not_stick |
| 3 rewrite mixing | e062bac | test_poll_in_place_rewrite_resets_state |
| 4 schedule aliases | b1c7ff0 | test_schedule_mapping_resolves_espn_alias_games |
| 5 control alias fallback | ab1c59c | test_alias_games_reach_the_engine_instead_of_no_espn_state |
| 6 send-freshness wiring | 20e3842 | test_queue_lagged_rfq_still_transmits |
| 7 freshness future bound | 08a9b09 | test_future_input_rejected |
| manifest re-freeze | 2156057 | test_manifest + isolation manifest gate |

Suite progression: 403 (baseline) -> 404 -> 405 -> 406 -> 407 -> 408 -> 409 -> 410 after fix 7 plus the re-freeze. (The intermediate run after fix 7's code commit but before the re-freeze showed 8 failures, all of them the startup/isolation manifest gate refusing the drifted candidate hash; all passed once the amended manifest landed, which is the gate working as designed.)
