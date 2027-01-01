# OPS-226: Player Name-Matching Fix (Diacritics Fold)

Date: Jan 1, 2027. Lane: Luc-approved fix (approval card tap, Jan 1, 2027) for the WS4 / FV-gap-scoping finding that 783 Dec 31 prop legs were unresolved purely on name forms.

## Outcome in plain words

The fix is built, proven on the Dec 31 replay, and committed. It is **not deployed**: it is a runner-side code change, so it rides the WS2/Rust co-deploy restart, exactly as the task specified for that case. Nothing about the live runner changed tonight.

Where the mismatch lived: one function. `prop_pricing.surname_of` is the surname identity used by every serving match, and its docstring cites the DUCK-02 surname token — but it never applied the fold that defines that token. The generator's own normalizer (`prop_forward.normalize_surname`, matching `reb_row_builder.surname`) ASCII-folds via NFKD; the tape's name-code builder (`consensus_tape._player_namecode`) ASCII-folds; Kalshi ticker subjects are plain ASCII by construction. The serving comparison was the one unfolded link in the chain, so an artifact row written "Luka Dončić" (the banked roster name, diacritics intact) could never equal the ticker subject "doncic", and a tape name in diacritic form could never equal an ASCII artifact row either.

Why not generator-side: folding only the artifact's surname field would have fixed the ticker-subject fallback (the measured 783) but broken the tape-name path in the other direction. The live BestBook stream provably carries diacritics in player names (the current stream contains "Nikola Vučević" in diacritic form), and today the tape-name path works precisely when both sides carry the same diacritic form. Folding the artifact alone would regress those matches. The fold has to live in the shared identity function so both sides of every comparison fold identically. That is a runner code change, so per the task it is built and tested but held for the co-deploy.

## The fix

Branch `beezy-ops/ops-226-name-matching`, commit `9400ee7`, worktree `~/workspace/mlb-betting-ops226-namematch`, based on the live tip 9947524. One production file changed: `beezy-ops/mak02-participation/prop_pricing.py` (`prop_pricing.py` is byte-identical across the live, WS2, and WS4 trees, and is not in the frozen manifest's CODE_FILES, so there is no file overlap with the WS2/WS4 branches and no manifest re-freeze is required).

`surname_of` now NFKD-folds the input to ASCII (diacritics stripped) before the existing steps, which are unchanged: whitespace tokenize, trailing period/comma strip, generational-suffix drop (jr/sr/ii/iii/iv/v), last token, casefold. Every comparison in the prop path routes through this function — `PropServingStore.row_for` on both sides, the `s2_runner` ticker-subject surname fallback on the row side (the ticker side is ASCII already), and `parlay_anchor.prop_anchor` on both sides — so mixed forms now match in both directions. Folding is a pure function applied to both sides, so previously-equal pairs stay equal.

The ambiguity invariant is preserved by construction and verified by measurement: a normalized match that resolves to more than one distinct player still hits the existing unique-match checks (`len(matches) != 1` → refusal) in both `row_for` and the runner fallback. No new suffix or punctuation rules were invented; Jr/Sr handling is exactly what the code did before.

Tests added (`tests/test_prop_pricing.py`): nine diacritic surname cases (Dončić, Jokić, Vučević, Jović, Dëmin, Diabaté, Šarić, Valančiūnas, plus ASCII Doncic unchanged); a store test that a diacritic artifact row resolves from queries in either form; a store test that an ASCII artifact row resolves from a diacritic query; and a fold-collision test (two distinct players, "Dario Šarić" and "Dario Saric", same game) proving the match refuses rather than guesses. Full package suite in the worktree: **731 passed, 2 skipped, 0 failed** (live-tip baseline 719/2, plus the 12 new tests).

## Replay proof (WS4 method and population)

Method: WS4's replay verbatim (`~/workspace/beezy/ws4-state/replay_prop_priceability.py`, adapted only to take the package path as an argument and to record matched-row identity), same population — all 7,598 Dec 31 gate-window (20:00Z–01:00Z) FV_MISSING baskets, 14,333 failing prop leg instances, 7,183 in the served families (rebounds/assists/threes). The before run against the live package reproduced WS4's published numbers exactly (76.6% served-family, 38.4% all-prop, identical basket recovery), confirming the harness is faithful. State retained in `~/workspace/beezy/namematch-state/`.

| Measure | Before (live code) | After (fixed code) |
|---|---:|---:|
| Served-family legs priceable | 5,505 / 7,183 = 76.6% | 6,286 / 7,183 = **87.5%** |
| All prop legs priceable | 5,505 / 14,333 = 38.4% | 6,286 / 14,333 = 43.9% |
| Served-family legs row-unresolved | 1,523 | 740 |
| Baskets with every failing prop leg priceable | 513 | 646 |

The 87.5% lands on the figure the WS4 report and the FV-gap scoping projected (87.5%). The transition table is exact: **783 legs newly resolved, 0 legs regressed** (nothing that resolved before fails after). Of the 783 newly resolved, 781 became priceable and 2 went on to refuse at the model-FV stage (tail guard), which is downstream of name matching and unchanged behavior. The still-unresolved 740 decompose exactly as before into **341 legs with 2 matches (surname ambiguity — the identical count to the pre-fix run, every one still refusing)** and 399 with 0 matches (genuinely absent from the artifact). Folding created no new ambiguity anywhere in this population, and unlocked none of the existing ambiguity.

## False-match audit

Population: all 783 newly resolved legs (a census, not a sample — the set is small enough to audit whole). Each newly resolved match was verified three independent ways:

1. **Ticker identity**: production `consensus_tape._player_namecode` of the matched row's full name equals the leg's ticker subject (e.g. row "Luka Dončić" → LDONCIC = subject). This is the same identity the tape itself uses to attribute book rows to players.
2. **Team and game agreement**: the matched row's team is one of the two teams in the leg's event, and the row's game string equals the event's game.
3. **Bank cross-check**: the matched row's `person_id` maps in the DUCK-02 bank (`player_game_repaired.parquet`, the generator's own roster source) to a player whose name folds to the row's name.

Result: **783 of 783 pass all three checks; zero wrong-player matches.** Audit script and result: `~/workspace/beezy/namematch-state/audit_compare.py` and `audit_result.json`.

## What landed live vs what waits

- **Live tonight: nothing.** The live runner still runs tip 9947524 without the fold; Dec 31-form artifacts for Jan 1 and Jan 2 were generated by WS4 with the unchanged generator, and no regeneration is needed for this fix — because the fold is applied at lookup time inside `surname_of`, the existing artifacts (diacritic forms intact) resolve correctly the moment the fixed code is running. No artifact regeneration, no runner restart was done or is needed from this lane.
- **Waiting on the WS2/Rust co-deploy restart:** commit `9400ee7` on `beezy-ops/ops-226-name-matching`. The co-deploy merge takes `prop_pricing.py` from this branch; WS2 and WS4 do not touch that file, so no reconciliation is expected. After the co-deploy, the first live slate should be checked for the prop serving resolution rate moving from the ~76.6% replay baseline toward ~87.5% on served families (the live number also depends on the tape-name path mix, which the replay cannot isolate from surviving Dec 31 data — the same caveat WS4 recorded).
- The nightly artifact build still needs Luc's separate decision (scheduled build vs per-slate hand run; WS4 report, "What is left" item 1). This fix does not change that: a missing artifact still prices no prop legs, folded names or not.
