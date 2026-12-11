# RES-17 settlement alias fix — decision memo for Luc (Nov 22, 2026)

**The one-line version:** a name-spelling mismatch between the odds feed and the outcome records quietly drops about 1 in 13 shadow bets from grading. The fix is built, tested, and sitting in PR #358 unmerged. Your yes merges it and redeploys one job before the Nov 24 cohort starts; your no leaves the pre-registered protocol exactly as it is.

## What the leak is and how much it touches

Measured by re-running the Nov 15–17 dry-run partitions through the production code on a local mirror (145 priced triggers, the same data the Nov 19 dry run used; it reproduced the banked counts exactly):

- 131 of 145 triggers settled. **14 did not settle (9.7%). Of those 14, 11 (79%) are pure dialect mismatches** — the bet is never settled *wrong*, it is excluded from every graded number (settled ROI, calibration, family counts).
- **NBA generational suffixes — 4 rows.** The outcome master carries the suffix, the feed does not, and the matcher's name normalization keeps the suffix, so the two spellings never meet. Verbatim pairs:
  - Trigger "Jabari Smith" (HOU) vs master "Jabari Smith Jr." — 3 triggers (points 13.5, rebounds 6.5, threes 2.5)
  - Trigger "Derrick Jones" (LAC) vs master "Derrick Jones Jr." — 1 trigger (assists, which is the standalone NBA Assists verdict family)
- **NHL team abbreviation dialect — 7 rows.** The feed writes the Kings as "LA", the master writes "LAK", and the NHL matching branch applies no team alias at all. All 7 are LA Kings rows on Nov 17 — half of that day's triggers, and every Kings trigger in the window. Verbatim pairs (trigger team → master team): "Mats Zuccarello" LA → LAK; "Kevin Fiala" LA → LAK (assists + points); "Adrian Kempe" LA → LAK (assists + points); plus 2 more Kings rows. The same dialect gap exists for NJ/NJD, SJ/SJS, TB/TBL.
- The remaining 3 unresolved rows (Ryan Nugent-Hopkins; Pavel Dorofeyev ×2) have **no master row on the target date under any spelling**. The fix correctly leaves them unresolved — it does not invent settlements.

## Which way it biases the Dec 9 / Dec 29 grades

The excluded rows are not a random sample. One entire NHL team drops out whenever it plays, and specific suffix-named NBA players drop out every night. Two consequences:

1. **Settled n shrinks toward the protocol's floors.** The NHL families each need n≥75 to pass and are auto-shelved at the Dec 29 backstop if short; the Kings are roughly 1/32 of NHL slates but their rows vanish at 100%, and on Kings-heavy days the NHL accrual halves (Nov 17: 7 of 14). The unambiguous direction is downward, toward INSUFFICIENT_N / SHELVED_FOR_COVERAGE verdicts that say "not enough data" when the data existed.
2. **The settled sample is unrepresentative in a way whose ROI sign nobody can know in advance.** If Kings unders (or Jabari Smith Jr. unders) behave differently from the pool, the graded ROI is off by that difference, in either direction. What is certain is that the grade would describe a pool with one team silently amputated.

## The fix (PR #358, open and unmerged)

Settlement matching only, inside `finalize_day` in `ev/betmgm_under_shadow.py`:

- The existing exact match runs **byte-identically** — every row that settles today settles the same way, against the same master row.
- Only when the exact match fails to produce exactly one candidate does a fallback try canonical forms: names with trailing generational suffixes stripped (Jr./Sr./II/III/IV/V), teams mapped through the NHL dialect table (LA→LAK, NJ→NJD, SJ→SJS, TB→TBL; NBA reuses the alias table the code already had). Exactly one canonical candidate → settle through the identical outcome logic. Zero or several → stays unresolved; it never guesses.
- Trigger selection, pricing, gates, grading, and every protocol bar are untouched. A new `alias_rescued` counter in the finalize summary makes the rescue visible in every run report.

Verification (coordinator's own runs, not the coder's): 38 tests pass (20 RES-17 including 5 new — suffix rescue, dialect rescue, exact-match no-op, ambiguous-stays-unresolved, helper units — plus the 18 RES-11 suites). On the real Nov 15–17 data the fixed finalizer settles 142 of 145 (Nov 15: 124→128; Nov 17: 7→14; Nov 16 unchanged), rescues exactly the 11 alias rows, and changes the match of **zero** already-settled rows.

## The protocol-purity argument, both ways

**For fixing:** the pre-registration governs what counts as a bet and how it is judged — triggers, gates, bars. Settlement is bookkeeping: matching a logged bet to its box score. A spelling dialect between two data vendors is not a hypothesis being tested; leaving it in does not make the test more honest, it makes the grade describe a different pool than the one that was logged. The fix also cannot move any already-settled row, so it cannot be tuned to flatter the result — on the dry-run data it rescues favorites and losers alike, sight unseen.

**Against fixing:** the protocol was registered with this matcher, leaks and all, and the Nov 19 ruling record flagged the alias fix as a candidate "not silently adopted" for a reason. Any change between registration and cohort start, however mechanical, is a degree of freedom: if the rescued rows happened to be losers, the same fix would look like sabotage, and the only defense is that the decision was made before any cohort row existed. Fixing also sets a precedent that pre-launch repairs are free, which can erode the discipline that makes the Dec 9 / Dec 29 verdicts credible.

## Recommendation

**Fix it, and log the amendment.** The change is confined to identity matching, is provably inert on every row that already settles, and the alternative is grading a five-week cohort with a known, measured, one-team-shaped hole in it. The purity concern is real but answerable: merge before the first cohort slate exists (Nov 24), cite this memo in the registry as a pre-cohort amendment, and the Dec 9 / Dec 29 reports carry an `alias_rescued` count so the rescued share is never hidden. If you would rather hold the registered line, the no is clean too — the shadow runs exactly as deployed, and the leak's size is now measured, so the grades can be read with the hole in mind.

## What your yes sets in motion (nothing else is needed from you)

1. Merge PR #358.
2. Rebuild the feeds image from merged main under a new tag and update the **betmgm-under-shadow** job (the only job that runs the settlement code; it logs the prior slate and finalizes slate-minus-2 each morning, 07:15 CT). The grading job never executes the matcher; it can stay on the current image or be re-pointed to the same tag for tidiness.
3. Deadline: the merge + redeploy should land before the cohort starts Nov 24; the hard deadline is the first cohort finalize, the morning of Nov 26 for the Nov 24 slate. No scheduler changes, no protocol changes, no re-finalization of anything (production finalize has not run yet — the dry run was local).

**What your no leaves untouched:** everything. Jobs keep running the Nov 19 image, the protocol grades exactly as registered, and the Dec 9 / Dec 29 reports will show the unresolved counts this memo measured (~8% of triggers, ~100% of Kings triggers) for what they are.
