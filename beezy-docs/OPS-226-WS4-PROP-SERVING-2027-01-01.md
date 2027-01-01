# OPS-226 WS4: Prop Serving Restoration and FV_MISSING Failure-Map Journaling

Date: Jan 1, 2027. Lane: Workstream 4 of Neon ruling RUL-20261231-s2-improvement-plan.md (Q1 Rank 4).

## Outcome in plain words

Part 1 is restored and live. The daily prop serving artifact was never automated: the Dec 29 and Dec 30 artifacts were built by hand, and when nobody ran the generator by hand for Dec 31, that slate simply had no artifact and the runner priced prop legs only when the tape happened to carry them. Artifacts for Dec 31, Jan 1, and Jan 2 are now built and sitting in the directory the live runner reads, well ahead of the Jan 1 slate (20:00Z). One thing still needs a hand: each future slate's artifact needs one manual run of the generator until Luc approves a daily cron. No cron was created by this lane, per Luc's Dec 30, 2026 posture that only dated-gate captures and the three retros run.

On the ruling's replay bar: with the restored artifact, 76.6% of the Dec 31 exact-strike prop legs in the families the artifact serves (rebounds, assists, threes) are priceable through the serving path, which clears the 50% bar on the population the artifact exists to serve. Across all prop legs the number is 38.4%, because about half of Dec 31's prop legs are in families the artifact has never served by design (points alone is 35.5% of prop legs) and the task froze that definition.

Part 2 is built and tested, not deployed. Every FV_MISSING rejection now journals which legs failed and which check failed, on both the Python runner path and the core runtime path. On a replayed Dec 31 sample, decisions were identical to the unmodified code (82 of 82, zero differences) and 77 of 77 FV_MISSING decisions carried the new failure-map record (100% attribution, zero unattributed). Deploy rides the WS2/Rust co-deploy restart, as the ruling specifies.

## Part 1: why the artifact stopped, and what was restored

### Root cause

The generator is `~/workspace/beezy/prop-model-serving/prop_forward.py`, a manual command-line tool. Run as `~/workspace/.minutes-venv/bin/python prop_forward.py --date YYYY-MM-DD`, it writes `serving_<date>.json` into `~/workspace/beezy/mak02-participation-s2/prop_serving/` and keeps a copy in `prop-model-serving/`.

It was never scheduled. The Dec 29 artifact was built by hand on Dec 29, 2026 at 06:47Z by the pricing-package lane, and the Dec 30 artifact was also built by hand, on Dec 29 at 18:55Z. That lane's own completion report (PRICING-PACKAGE-COMPLETION-2026-12-29.md) recorded the gap in plain terms: a nightly artifact build was not yet scheduled, the Dec 29 artifact was built by hand in that lane, and a slate with no artifact simply prices no prop legs (fail-closed). Checks on Jan 1, 2027 confirmed no Muse cron, system crontab entry, systemd timer, hook, or service-guard step has ever run it. Under Luc's Dec 30 posture (roughly 87 jobs paused; no new standing jobs without his tap), nothing picked it up. So the Dec 31 artifact, which needed a Dec 30 run, and the Jan 1 artifact, which needed a Dec 31 run, never happened. The runner fails closed per date and raises no alarm, which is why the stop was silent. On Dec 31, prop legs were 60.2% of all failing FV_MISSING legs (Rank 2 triage, OPS-226-FV-ATTRIBUTION-TRIAGE-2027-01-01.md).

### Restoration

On Jan 1, 2027 at 04:27 to 04:28Z the generator was run for the three missing dates. All three runs exited clean with full family coverage and injuries_status ok:

| Slate date | Games | Rostered players | Injury-tagged | File mtime (UTC) | Size |
|---|---|---|---|---|---|
| 2026-12-31 | 9 | 259 | 43 | Jan 1, 2027 04:27:46Z | 452,024 bytes |
| 2027-01-01 | 6 | 175 | 37 | Jan 1, 2027 04:27:10Z | 305,690 bytes |
| 2027-01-02 | 10 | 286 | 52 | Jan 1, 2027 04:28:18Z | 498,793 bytes |

The Jan 1 slate is SAS@WAS, ORL@DET, LAC@TOR, PHI@MIL, DAL@HOU, BOS@UTA. Rebounds, assists, and threes model rows are non-null for every rostered player in all three artifacts. All three files sit in `~/workspace/beezy/mak02-participation-s2/prop_serving/` alongside the Dec 29 and Dec 30 files, with copies in `prop-model-serving/`. The Jan 1 artifact was in place about 15.5 hours before the 20:00Z Jan 1 slate, inside the ruling's outer bound of Jan 2, 17:00Z.

Standing limitation, unchanged from Dec 29/30: states_asof is 2026-12-01 in every artifact (the trunk top-up rerun documented in trunk-forward-extension/TOPUP.md was never run). The distribution is re-anchored to the live main line at pricing time, which is the sanctioned design, so this does not block serving.

### Proof the runner's prop path loads it

`PropServingStore` in prop_pricing.py stats the serving file on every lookup and caches by (date, mtime), so the already-running runner picks up new artifacts with no restart. This lane did not restart the live runner; restarts belong to the WS2/Rust co-deploy. Direct probe with the production class against the live serving directory (Jan 1, about 04:30Z): rows_for_event returned 28 rows for SAS@WAS, 26 for ORL@DET, and 32 for BOS@UTA from the Jan 1 artifact, with injuries_status ok and states_asof 2026-12-01; single-row lookups (row_for) resolve. Jan 1 game RFQs only begin about 09:30Z Jan 1 (the 840-minute window before the evening tips), so live-flow confirmation lands with the slate itself; the mechanism plus the probe are the verification available ahead of it, and the same store and artifact format priced live on Dec 29 and 30.

### What still requires a hand

There is still no scheduled daily build. The Jan 2 artifact exists because this lane ran the command for it, not because a pipeline produced it unattended. From Jan 3 onward, one hand run per slate is required, the day before the slate (the Dec 29 pattern) and in any case before that slate's first RFQs (about 09:30Z on slate day):

```
cd ~/workspace/beezy/prop-model-serving && ~/workspace/.minutes-venv/bin/python prop_forward.py --date <slate-date>
```

Closing this for good takes one small daily cron, which needs Luc's approval under the Dec 30 job posture. Exact-only serving under the frozen split policy is unchanged; nothing about what the artifact serves was widened.

### Replay bar: Dec 31 priceability with the restored serving path

Method (offline replay, production code only): all 7,598 funnel baskets decided S2_ABSTAIN_FV_MISSING in the gate window Dec 31, 2026 20:00Z to Jan 1, 2027 01:00Z. Failing legs are the multiset difference between the funnel legs and the journal decision legs (the triage method). Each failing prop leg was tested for priceability through the serving path exactly as production resolves it: production ticker identity parse (consensus_tape._ticker_key_candidates with the estate catalog floors), family map (prop_pricing.FAMILY_BY_MARKET), serving-row resolution via the production ticker-subject surname fallback, then prop_pricing.model_fv_price, plus prop_pricing.prot_adjust for protected legs. Script and full per-leg output: ~/workspace/beezy/ws4-state/replay_prop_priceability.py and replay_prop_priceability.json.

Results: 14,333 failing prop leg instances.

- Served families (rebounds, assists, threes; the artifact's Dec 29/30 definition): 7,183 instances. Priceable: 5,505 (76.6%). Not priceable: 1,523 serving-row unresolved, 133 protected-leg refusals, 22 model-FV refusals.
- Unserved families: 7,150 instances (49.9% of all prop legs). Points 5,090 (35.5%), points-rebounds-assists 1,062, blocks 160, steals 204, stocks 68, and the 2D/3D combo series 84. These have no sanctioned serving model in the frozen package definition and the restoration does not add one.
- All prop legs: 5,505 of 14,333 priceable (38.4%).
- Basket level: of 4,136 baskets with at least one failing prop leg, 513 had every failing prop leg priceable and 1,842 had some priceable.

Bar verdict: the ruling's bar (>= 50% of Dec 31 exact-strike prop legs priceable with the restored serving path) is met on the population the artifact serves (76.6% of served-family legs) and is not met if read across all prop legs (38.4%), because half the prop flow sits in families the artifact never served. That gap is a definition boundary, not a restoration failure. One honest bound in the other direction: 783 of the 1,523 unresolved legs would resolve if diacritics were folded (for example the artifact stores "Dončić" and the ticker subject is "doncic"); whether production's primary path (tape player names) resolves those depends on the tape's name form, which cannot be determined from surviving Dec 31 data. If all 783 resolved, served-family priceability would be 87.5% and all-prop priceability 43.9%. The remaining unresolved legs split into 341 surname-ambiguity cases (two same-surname players in one game; production fails closed identically) and 399 genuinely absent from the artifact.

Caveat on the route measured: the replay measures the tape-independent model-FV route, which is the route that exists precisely when the tape does not carry the leg. In production, a leg that also has a fresh two-book tape main line prices through the anchor instead, and an anchor refusal does not fall back to model FV, so the replay number is the serving path's standalone recovery rate, not a promise about any individual leg's live outcome.

## Part 2: fv_missing failure-map journaling (built, not deployed)

### Design

The leg builder `_build_leg_inputs_partial` already computed a per-leg failure map (`leg_failures`: ticker to "fv_missing" / "book_count" / "other") on every screen and discarded it. The change keeps that computation and journals it for FV_MISSING decisions:

- `_build_leg_inputs_partial` now also builds `leg_failure_detail` and returns it as a fifth value. It is populated at the single site where "fv_missing" is assigned (verified: exactly one assignment site in the function). Each entry records: `check` = "lt2_constituents" (the terminal check that fired: tape.leg_constituents returned None, fewer than 2 contributing books, no midpoint construction, prop pricing and fallbacks did not build the leg), `is_prop`, `prop_refusal` (the serving path's refusal string when it was reached and refused, for example anchor_books, strike_distance, tail_guard, witness_disagreement, prot_*; this is the exact-only coverage refusal family), and `prop_unpriced` (true for a prop leg the serving path produced no price for: no serving row or identity unresolved).
- All abstain decisions flow through the single recording choke point `_record_abstain_with_funnel`. When the recorded decision's reason is S2_ABSTAIN_FV_MISSING and a detail map is present, it now emits a journal event `s2_fv_missing_legs` (payload: the failing legs sorted by ticker) inside the same once-only guard as record_decision, wrapped so a journaling failure can never break the decision path.
- The detail is threaded through fast_screen (via a new `_ScreenOutcome.leg_failure_detail` field and record_fast_abstain) and through handle_rfq's main path.
- A review pass found a second recording path: S2CoreRuntime in core_runtime.py (the Rust co-deploy runtime) mirrors handle_rfq and records FV_MISSING decisions through the same choke point. The follow-up commit forwards the detail there too, so the deployed configuration attributes on both paths. Without that, the 100% bar would have failed exactly in the configuration Part 2 deploys with.
- No decision logic, reason, price, record_decision payload, or legs_json content changed. journal.py is untouched; the event uses the existing journal event mechanism (the s2_decision_meta pattern).

One taxonomy note: in current code, staleness failures never produce an FV_MISSING basket. A leg whose constituents exist but are all stale takes the partial-leg branch and fails as book_count/other. So the check recorded at the fv_missing site is always lt2_constituents, with the prop context fields distinguishing the exact-only coverage cases. The journaling records the check that actually fired rather than a reconstructed guess.

### Build

- Worktree: ~/workspace/mlb-betting-ops226-ws4, branch beezy-ops/ops-226-ws4-fv-journal, based on the live tip 9947524 (timing-order fix on the wedge-fix lineage).
- Commits: a2ea48f (journal the map; s2_runner.py, core_runtime.py and profile_replay.py unpack updates, tests) and cc8cb3d (forward the detail on the core runtime path). Not pushed as a PR and not deployed; deploy rides the WS2/Rust co-deploy restart.
- Code hand: agy, briefed in writing (~/workspace/beezy/ws4-state/agy-brief-part2.md and agy-brief-part2-followup.md), diff-reviewed and independently verified by this lane.
- File overlap with the WS2 lane, flagged per instructions rather than merged: s2_runner.py and core_runtime.py are also edited by the WS2 decoupled-reader lane (their worktree is based on 2d29281). journal.py is NOT touched by this change, which removes the sharpest overlap. The co-deploy merge needs to reconcile s2_runner.py and core_runtime.py across the two branches.

### Verification

- Full package suite in the worktree: 722 passed, 2 skipped, 0 failed (independently re-run by this lane after both commits). New tests cover the event on the handle_rfq path, the fast_screen path, the prop-refusal variant (prop_refusal recorded on the journaled leg), and the absence of the event for non-FV_MISSING decisions.
- Parity: parity_replay.py compare mode, reference = live code (9947524), candidate = this branch, fast screen on both sides, frozen tape = the surviving BestBook roll for Jan 1, 2027 03:55:19Z to 04:40:19Z (Dec 31, 21:55 to 22:40 CT; earlier Dec 31 tape had already rotated out under the rolling retention policy, so this is the latest Dec 31 window that still exists). 82 reference outcomes vs 82 candidate outcomes, 0 outcome differences, reader rollups identical, conservation discrepancy 0 on both sides.
- Attribution: in the candidate replay's journal, 77 decisions carried reason S2_ABSTAIN_FV_MISSING and all 77 have exactly one s2_fv_missing_legs event: 100% attribution, 0 unattributed, 0 duplicates, 0 orphan events. The 77 events journal 257 failing legs, every one with check lt2_constituents; 26 are prop legs, all prop_unpriced in this thin overnight sample (the prop_refusal variant is covered by the new unit tests rather than this sample). Artifacts: ~/workspace/beezy/ws4-state/parity-out/ (diff) and ~/workspace/beezy/ws4-state/attrib-worker/journal.sqlite3 (candidate journal).

## What is left

1. Luc's call: approve a small daily cron for the serving artifact build, or keep the per-slate hand run. Until then, Jan 3's artifact needs the one command above run on Jan 2.
2. The WS2/Rust co-deploy merge reconciles s2_runner.py and core_runtime.py between this branch and the WS2 branch; Part 2 deploys in that restart, not before.
3. Live-flow confirmation that Jan 1 prop legs price through the restored artifact lands with the Jan 1 slate itself (first RFQs about 09:30Z Jan 1); the store probe and the Dec 29/30 live precedent are the ahead-of-slate evidence.
