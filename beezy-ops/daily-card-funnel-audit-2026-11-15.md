# Daily Card funnel audit — Nov 15, 2026 (PRD-02)

## Verdict

Luc's count is exactly right, and the missing plays are mostly not the gates' fault. In the last 7 complete days (Nov 8–14) the backend logged **26 official plays**; the site displayed **9**. **17 official plays were logged, graded, and never shown**, because the card page fetches at most 200 ledger rows per day while the logger writes 450–730 rows per day, and the fetch takes the 200 most recent. Officials are logged at first sighting, often in the morning; by evening they fall out of the fetch window. One more play (Nov 13) was dropped by the card's own max-2-per-game dedupe. That is the "plays dropping off" Luc sensed: they were never displayed in the first place, on every day since officials began on Nov 10.

Underneath that, the funnel is genuinely narrow by design, and two deliberate changes account for most of the thinness: the Nov 11 officials trims (NBA assists and NHL trained skater stats removed, NFL officials ended) cost about 10 plays over Nov 11–14 on final-state rows, and the score gate's history explains the empty first week (the old 68 cut admitted nothing at all Nov 4–9; the recalibration to 40 on Nov 10 is what turned officials on). The Nov 13 changes Luc might suspect (D4 caps, saves hardening, the IA-01 rebuild) measure at approximately zero lost plays in this window. The BestBook outage also measures at zero. Details and counts below; options Luc can decide on are at the end.

Method, briefly: official counts come from the production ledger as the site's own API serves it (system PROPS, tier read from each bet's notes), cross-checked against the site's exact display logic in `beezy-vip/lib/top-picks-data.ts` and `lib/top-picks.ts`. The funnel is a replay of the archived board rows (`EVSweep/{sport}_props/archive/{day}.json`, final pre-game state) through the repo's own gate code (`ev/model_picks.qualifies`, `ev/daily_card`, `nhl/props/saves_hardening`); the stage decomposition matched `qualifies()` on all ~29,000 rows with zero mismatches. The replay holds each row's final state, so it cannot see intraday first sightings; where the two views differ, both numbers are given and the difference is named.

## 1. The headline: official plays by day

Ledger officials (tier = official in the bet notes, stake > 0), and what the site actually showed:

| Day | Logged officials | By sport / stat | Shown on the card |
|---|---|---|---|
| Nov 1 | 0 | tracker not yet live | 0 |
| Nov 2 | 1 | NBA rebounds 1 | 1 |
| Nov 3 | 0 | nothing logged at all (see §3) | 0 |
| Nov 4 | 0 | score gate still 68 | 0 |
| Nov 5 | 0 | score gate still 68 | 0 |
| Nov 6 | 0 | score gate still 68 | 0 |
| Nov 7 | 0 | score gate still 68 | 0 |
| Nov 8 | 0 | score gate still 68 | 0 |
| Nov 9 | 0 | score gate still 68 | 0 |
| Nov 10 | 7 | NBA threes 1, rebounds 2, assists 1; NHL points 3 | 4 |
| Nov 11 | 5 | NBA threes 2, rebounds 1, assists 1; NHL points 1 | **0** |
| Nov 12 | 4 | NBA threes 2; NHL saves 1; NFL rec_yds 1 | 1 |
| Nov 13 | 7 | NBA rebounds 7 | 2 |
| Nov 14 | 3 | NBA threes 1, rebounds 2 | 2 |
| Nov 15 (to ~10:10 CT) | 5 | NBA threes 2, rebounds 3 | 3 (Luc's screenshot) |

"9 in the last 7 days" = Nov 8–14 as displayed: 0+0+4+0+1+2+2 = **9**. The ledger says 26. Nov 11 is the worst day: five officials logged, zero displayed.

Today's screenshot reconciles exactly: 5 logged − Tari Eason (cut by the 200-row fetch) − Stephon Castle (third official in SAS@UTA; the max-2-per-game cap kept Vassell and Bailey) = the 3 shown.

Why the fetch cuts officials: `loadLedgerBets` calls the picks API with `limit: 200` and no paging; the API orders by created_at descending. The logger (hourly `props-model-picks` job, first-sighting wins) writes 450–730 PROPS rows on a normal day. Any official logged before the day's 200th-newest row is invisible to Today's Card, Past Cards, and Graded History alike. The limit dates to the card page's construction on Nov 2 (commit 87f86e3); it began hiding plays the day officials first existed, Nov 10. With a complete fetch, Nov 8–14's cards would have shown **25** plays (26 officials minus the one game-cap drop).

## 2. The funnel

### The gate stack as it exists in code today

In order, for a winter prop row (`ev/model_picks.qualifies` is the one definition; the board stamps its verdict as `pick_tier`):

1. **Line and price**: row has a real line; the model's preferred side has a best quote at a non-offshore, non-DFS book.
2. **Confluence** (board-level, `ev/daily_projections.edge_fields`): model edge > 0, market EV > 0, edge not capped (either edge ≤ 0.15), ≥ 3 books in the consensus. This is also the tracked-pick test.
3. **Timing (logging only)**: the hourly job logs a row on first sighting if the board payload is ≤ 45 minutes old and the game is ≥ 30 minutes from starting.
4. **Card gate** (`ev/daily_card.is_confluence_play`): ≥ 4 books, market EV within [3%, 10%], model edge ≥ 1.5%, Beezy Score ≥ 40.
5. **Measured-signal allowlist**: NBA threes and rebounds only; NHL saves only; NFL nothing (hierarchical stats gated out of live serving entirely on Nov 11).
6. **NHL saves hardening** (stamped rows only): dual starter confirmation, trailing-14-day regime gate, ≥ 4-book median price gate.
7. **Official caps** (Argon D4): winner's-curse-shrunk blended EV within [3.5%, 10%], ≥ 4 books again, and sharp agreement (a quoting sharp book must not price the side against us).
8. **Publication**: no count cap (uncapped since Nov 2), then dedupe: max 1 play per player, max 2 per game.

Correction to the audit brief's stage list: **there is no dispersion (disp) gate in the official path.** Board rows do not carry a disp field at all; disp ≤ 0.06 exists only in the Tier-2 outlier gate and disp ≤ 0.035 in the dislocation fallback, neither of which feeds the Daily Card.

### Funnel counts, final board state, current gates

| Stage | Nov 1–7 | Nov 8–14 |
|---|---|---|
| Board rows | 14,874 | 14,303 |
| With a line | 12,891 | 12,600 |
| Tracked-eligible (confluence + price + book) | 1,442 | 1,483 |
| Pass the card gate | 138 | 114 |
| Pass the allowlist | 21 | 19 |
| Pass saves hardening | 21 | 19 |
| **Official (final state)** | **10** | **6** |
| of which NBA / NHL / NFL | 9 / 1 / 0 | 6 / 0 / 0 |

Where tracked-eligible rows die in Nov 8–14 (a row can fail several; 1,420 of 1,483 fail two or more): Beezy Score < 40 kills 1,324 (89%); stat outside the allowlist 1,245 (84%); market EV below the 3% floor 1,081 (73%); shrunk blended EV outside the band 970 (65%); model edge < 1.5% 369 (25%); sharp disagreement 281 (19%); fewer than 4 books 275 (19%); market EV above the 10% cap 36 (2%); saves hardening 0.

Before the tracked stage, the big cut is confluence itself: of 12,600 lined rows in Nov 8–14, 11,117 (88%) never have model and market agreeing on a positive-EV side at ≥ 3 books.

### Reconciliation: final state vs what actually published

The ledger logged 26 officials in Nov 8–14 against the final-state replay's 6, and logged ~500–700 tracked picks per day against ~200 tracked-eligible rows at final state. The difference is first sighting: the hourly job locks a play the first time it qualifies during the day, and prices move afterward. The funnel above is therefore the "at the close" picture; the published card is the intraday picture. Both agree on the shape: a very thin tail clears the full stack, on the order of 0–7 plays a day, averaging 3.7 logged officials/day since Nov 10.

## 3. Change impact, last ~10 days

- **Score gate 68 → 40 (PR #209, live Nov 10): turned officials ON.** Replaying Nov 4–9 rows under the era's rules gives 0 officials at a 68 score cut and 14 at 40 (final state). Every Nov 10 official scored 41–52; none could have existed under the old cut, whose observed maximum on qualifying rows was 63. The empty Nov 4–9 card was a miscalibrated gate, since fixed. This change added volume; it removed none.
- **Officials trims (PR #215, live Nov 11): the largest deliberate volume reduction.** Replaying Nov 11–14 rows with the pre-trim allowlist (NBA assists in; NHL trained goals/assists/points in; NFL hierarchical stats in) yields 16 final-state officials instead of 6. The 10 removed: NBA assists ×4 (Jaime Jaquez Jr., Jalen Johnson, De'Anthony Melton, Egor Demin) and NHL trained skaters ×6 (Kris Letang points, Jesper Bratt assists, William Nylander assists, Gavin McKenna points, Quinn Hughes points, Tim Stützle assists). Since Nov 13, every official is an NBA threes or rebounds play. (The Nov 12 NFL official, Stefon Diggs rec_yds, was logged Nov 10 evening under pre-trim rules for a Nov 12 game.)
- **D4 official caps (live in the Nov 13 batch): ≈ 0 measured cost.** On Nov 13–14 rows, current caps vs the pre-D4 rule (unshrunk blend ≥ 2.5%, sharp not against) both yield 2 officials. The genuinely new parts (shrinkage, the 10% top, the 3.5% floor) bind on almost nothing in this window; the one photo-finish is in §4. Note the sharp-agreement requirement itself predates D4 (it has been in `qualifies` since Nov 2 in "not False" form); its near-miss cluster is real but it is not a Nov 13 change.
- **NHL saves hardening (PR #256, live Nov 13): 0 measured cost so far.** No saves row in Nov 13–15 reached the gate: the seven tracked-eligible saves rows on Nov 14 all failed earlier checks (market EV 0.1%–3.0%, scores 1–40), and they carried no hardening stamps, so the gate would have failed open anyway. The last saves official was Akira Schmid on Nov 12, before the merge. The gate is armed (its second starter source is a fail-closed stub) but has not yet been the binding constraint on any row.
- **IA-01 stack and picks alignment (Nov 13): 0 measured cost.** No gate, ledger, or logging change; officials went 4 (Nov 12) → 7 (Nov 13) → 3 (Nov 14), slate-driven. The display behavior that hides plays (the 200-row fetch) predates IA-01 by 11 days.
- **BestBook feed outage (per-game streams dead since Nov 5, OPS-01): 0 measured cost.** BestBook was a filler feed for events the other feeds missed, not a consensus book source: final daily payloads list only ParlayAPI + BettingPros as line sources from Nov 2 onward. The share of tracked-eligible rows with ≥ 4 books shows no Nov 5 break (Nov 4: 89%, Nov 5: 80%, Nov 6: 91%; the window bounces 73–98% with slate size), and relaxing the book minimum from 4 to 3 adds 0 officials in Nov 8–14.
- **Nov 3 pipeline gap: real, but cost the card nothing.** The picks job executed 27 times on Nov 3 and logged zero picks; no NBA board archive exists for Nov 3 at all, though the NHL board computed (11 games, 1,495 rows, 174 tracked-eligible at final state). Retained job logs show clean exits and do not reveal the mechanism; the pattern is consistent with the fail-closed freshness rule (a board older than 45 minutes logs nothing) during a board-compute disruption. Because the score gate was still 68 that day, officials would have been zero regardless; the loss is one day of tracked history.
- **Snapshot/sweep cadence**: board archives exist for every day Nov 1–15 (except NBA Nov 3); NFL archives exist only on game days, as expected. No other banking gaps found. The structural timing risk stands (hourly job + 30-minute floor + 45-minute freshness): a candidate that first qualifies inside the last run before its game can be missed, but it is not separately countable in this window's data.

## 4. Near-misses: plays that failed exactly one gate

Final board state, Nov 8–14, tracked-eligible rows failing exactly one official sub-check (57 rows total):

**Only the allowlist (37 rows)** — the biggest cluster. These pass everything else; the stat itself is not official-eligible. Top of the list: De'Anthony Melton assists under 2.5 @Novig +135 (Nov 13, score 58, EV 8.4%); Luke Evangelista shots on goal over 2.5 @Novig +153 (Nov 12, score 55); Jalen Suggs points over 9.5 @ProphetX +115 (Nov 13, score 53); Kevin Fiala SOG under 2.5 @Novig −108 (Nov 14, score 53); Jalen Johnson assists under 7.5 @Novig +115 (Nov 13, score 50); Egor Demin assists over 2.5 @ESPN BET −110 (Nov 14, score 50); Shai Gilgeous-Alexander assists over 5.5 @ESPN BET +135 (Nov 10, score 48). The cluster is mostly NBA assists and NHL shots on goal, both unmeasured stats by the repo's own studies (assists' blend c decayed to noise; board-engine SOG was 1–10, −77% ROI in the forward replay).

**Only sharp agreement (11 rows, all NBA)** — pass everything; a quoting sharp book priced the side against us (sharp_agrees = False): RJ Barrett rebounds under 5.5 @Novig +127 (Nov 11, score 60, official EV 6.7%); Christian Braun rebounds under 3.5 @Novig +135 (Nov 9, score 57, EV 8.2%); Nolan Traore threes over 1.5 @FanDuel +162 (Nov 14, score 54); Andre Drummond rebounds over 6.5 @Novig +113 (Nov 13, score 51); Devin Vassell rebounds over 3.5 @Novig +104 (Nov 13, score 49); Julian Champagnie threes over 2.5 @Novig +156 (Nov 13, score 49); Cameron Boozer rebounds over 9.5 @Novig +133 (Nov 11, score 44); Spencer Jones threes over 0.5 @Novig +106 (Nov 11, score 44); Bilal Coulibaly threes over 0.5 @Novig +104 (Nov 11, score 43); Ryan Rollins threes over 1.5 @Novig −100 (Nov 11, score 42); Terrence Shannon Jr. threes under 1.5 @Novig −138 (Nov 12, score 41).

**Only the score floor (7 rows)** — scores 30–39 against the 40 cut: Pelle Larsson threes under 0.5 @BetRivers +175 (Nov 8, score 39); Daniss Jenkins rebounds under 2.5 @BetRivers +115 (Nov 8, score 38); Franz Wagner threes under 1.5 @DraftKings −118 (Nov 11, score 38); Cedric Coward rebounds over 7.5 @Novig +130 (Nov 14, score 38); LeBron James threes over 1.5 @Novig +186 (Nov 10, score 37); Devin Booker threes over 1.5 @Novig −100 (Nov 9, score 33); Michael Porter Jr. threes over 3.5 @Novig +138 (Nov 14, score 30).

**Photo-finishes (1 row each)**: Georges Niang rebounds over 2.5 @Novig −106 (Nov 9) failed only the market-EV floor, 2.96% vs 3.0%. Franz Wagner rebounds under 6.5 @BetMGM −120 (Nov 11) failed only the blended-EV floor, shrunk EV 3.47% vs 3.5%.

**Zero rows** failed only the book count, only the EV cap, only model edge, or only the saves gate at final state.

Intraday view (ledger first sightings, Nov 8–14, tracked rows in allowlist stats only, checking the four conditions the ledger records): 57 rows failed only the score floor, 20 failed only the market-EV band (EVs of 2.0%–2.7% against the 3% floor), and 2 failed only the book count (Donovan Clingan rebounds under 10.5 @Novig +117 and Andre Drummond rebounds over 5.5 @BetRivers −122, both Nov 11, both at exactly 3 books). None failed only the blend floor on the unshrunk proxy. The ledger does not record sharp agreement or shrinkage, so these clusters are "failed at most this one recorded check," an upper bound on the true single-gate counts.

## 5. Verdict, bucketed (Nov 8–14)

Of the gap between what the system produced and what Luc saw:

- **Display truncation (a bug, not a gate): 17 of 26 logged officials (65%) never displayed.** Plus 1 more play (Nov 15's Tari Eason) already cut today. This is the whole of the "dropping off" phenomenon.
- **Card dedupe, by design: 1 play** (the third official in MEM@NOP on Nov 13; the same cap cost Stephon Castle today).
- **Gates working as designed: the rest of the thinness.** The full stack passes 6 of 1,483 tracked-eligible rows at final state; the published 26 came from intraday first sightings. Officials exist only since Nov 10 and average 3.7/day. Nov 8–9 were zero days: the score fix had not landed, and under today's gates those slates still produce nothing (NFL Sundays contribute nothing while NFL officials are disabled).
- **Deliberate gate changes: the Nov 11 trims are the only ones that measurably cost plays** (≈10 final-state officials over Nov 11–14, all in stats the repo's studies found unmeasured or decayed). D4 caps ≈ 0, saves hardening 0, IA-01 0.
- **Data/pipeline gaps: no card plays lost in this window.** BestBook's outage costs nothing measurable; the Nov 3 logging gap cost tracked history only, on a day the card would have been empty anyway.

So: 9-in-7 as displayed is roughly one-third "the gates are narrow on purpose" and two-thirds "the site hid plays that cleared them." Even with the display fixed, the current gates produce about 25 plays in a week like this one (3.6/day), short of a reliable five a day.

## 6. Options the numbers support (computed on Nov 8–14; not recommendations)

Display side, no gate change:

- **Fix the ledger fetch** (page through all rows, or fetch officials separately): the card shows **25 instead of 9** in Nov 8–14, and 4 instead of 3 today. Every other number below is on top of this.

Gate relaxations, final-state replay (baseline 6 officials in Nov 8–14; intraday gains would likely run larger, per the ledger-side clusters in §4):

- Score floor 40 → 35: **+5** (→ 11). Score floor 40 → 30: **+7** (→ 13).
- Sharp-agreement check removed: **+11** (→ 17). This is a standing rule since Nov 2, not a recent change; the 11 rows are listed in §4.
- Pre-trim allowlist restored (NBA assists; NHL trained goals/assists/points): **+15** (→ 21). Combined with score 30: **→ 42**. This reverses the Nov 11 evidence decisions; the stats involved measured as noise or negative in the repo's own studies.
- Blended-EV floor 3.5% → 2.5%: **+1**. Market-EV floor 3% → 2.5%: **+1**. Book minimum 4 → 3: **+0**. Market-EV cap 10% → 12%: **+0**.

Structural, unquantified here: the hourly logging cadence against the 30-minute floor means late-forming candidates can be missed entirely; the Nov 3 gap shows the freshness rule can also zero a day silently. A watcher on the ModelPicks heartbeat (it exists; `monitor_ops` reads it) is the cheap guard.

---

*Sources: production bets ledger via the site's public API (read Nov 15, 2026); GCS board archives `EVSweep/{nba,nhl,nfl}_props/archive/`; gate code at main 4b5baaa (`ev/model_picks.py`, `ev/daily_card.py`, `ev/daily_projections.py`, `nhl/props/saves_hardening.py`); frontend display logic at `beezy-vip/lib/top-picks-data.ts`, `lib/top-picks.ts`, `mlb/runners/public_api.py`; git history for PRs #209, #215, #254, #256 and commits e08ee97, aa1d0e8, bdf7a28, ddb46a0, 87f86e3. Replay verification: stage decomposition vs `qualifies()`, 0 mismatches on ~29,000 archived rows.*
