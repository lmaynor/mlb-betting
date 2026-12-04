# BNK-18: NHL advanced stats bank, coverage report

Pulled Dec 2, 2026. Owner direction: build the on-ice advanced stats layer our models do not have (ice-time splits by strength, linemates, quality of competition, Corsi-style on-ice numbers).

## The short version

Six of the seven target concepts are now banked, all from MoneyPuck's downloadable season summaries, for 2023-24, 2024-25, and 2025-26 (2025-26 partial, as of the Dec 2 pull). The one miss is quality of competition and quality of teammates: MoneyPuck does not publish them, and Natural Stat Trick, the canonical free source for them, is blocked from this machine (details below). The join to our existing player identity is exact: all 500 of the RES-31 qualified skaters match in both required seasons, because both sides key on the NHL player id.

Banked tables, all under `~/workspace/beezy/nhl-advanced/`:

| Table | Rows | Grain |
|---|---|---|
| player_onice.csv | 13,920 (4,620 / 4,600 / 4,700 by season) | player x season x situation (5on5, 5on4, 4on5, other, all) |
| player_strength_toi.csv | 2,784 player-seasons (924 / 920 / 940) | player x season, TOI split wide |
| lines_banked.csv | 9,010 combos (2,948 / 3,056 / 3,006) | forward line or defense pairing x season, 5on5 |
| linemates.csv | 12,127 (top 5 mates per player-season) | player x season x mate rank |

Re-run any time with `pull_nhl_advanced.py` (idempotent, reuses raw downloads in `raw/`, two-second sleeps, declared user agent).

## Coverage by concept, in the order requested

### 1. EV / PP / PK ice-time splits: BANKED

Source: MoneyPuck skater season summaries, which break every player-season into manpower situations. Our mapping: 5on5 is even strength, 5on4 is power play time, 4on5 is penalty kill time, and "other" holds the rest (4on4, 3on3, 6on5, and similar). `player_strength_toi.csv` carries each split in seconds plus its share of total TOI. This is the gap the SOG-v2 bias defect and the RES-31 extension both pointed at, and it is now closed for three seasons.

One definition difference that matters: Natural Stat Trick's "EV" bundles every even-strength state (5v5, 4v4, 3v3) into one bucket. MoneyPuck splits by manpower state, so our EV number is strictly 5on5 and the 4on4/3v3 time sits in "other". Anyone comparing our EV TOI to an NST page will see a small gap for players with real 4on4 or overtime 3on3 time. The split sums reconcile with the box master: MoneyPuck all-situations TOI matches the box-score `toi_min` in the RES-31 aggregates with a median difference of 0.000%, and 99.8% of 1,860 player-seasons land within 2%.

### 2. On-ice Corsi For % and Fenwick For %: BANKED, raw and score-adjusted

`player_onice.csv` carries the source's raw on-ice CF% and FF% per situation, plus score-adjusted versions we computed from MoneyPuck's score-adjusted attempt counts (score-adjusted unblocked attempts for FF%). MoneyPuck publishes the adjusted counts, not adjusted percentages, so the adjusted percentages are our arithmetic on their counts. There is no venue adjustment for shot attempts in the source; venue adjustment exists only inside their xG columns (next item).

### 3. On-ice expected goals for % (xGF%): BANKED, two flavors

The source's headline `onIce_xGoalsPercentage` (their xG model, which includes a flurry adjustment family) and an adjusted version we computed from their flurry, score, and venue adjusted xG counts (`xgf_pct_adj`). Flavor warning: MoneyPuck xG and Natural Stat Trick xG are different models. NST xG is built on unblocked shots only and its own danger weighting; MoneyPuck xG covers all shot attempts with rebound and flurry handling. The two xGF% series track closely but are not interchangeable, and only the MoneyPuck flavor exists in our bank.

### 4. High-danger chances for and against while on ice: BANKED

Per situation: high-danger shots for/against, high-danger xG for/against, and high-danger goals for/against (plus the medium and low danger inputs in the raw files). Flavor warning: MoneyPuck danger tiers come out of its xG model (shot location and type). NST high-danger chances are a location rule (shots from the home plate area). Same concept name, different ruler; our bank holds the MoneyPuck ruler.

### 5. Quality of competition and quality of teammates: NOT COVERED

Neither source delivers these from this machine:

- MoneyPuck publishes no QoC or QoT in any of its downloadable files. Checked the full 154-column skater schema and the lines schema: nothing opponent- or teammate-quality shaped.
- Natural Stat Trick is the canonical free source (its player report carries QoC and QoT, defined there as TOI-weighted averages of the on-ice shot share of the opponents faced and the teammates skated with). Two probe requests to its player report on Dec 2 returned Cloudflare 403 ("Attention Required"), once with the declared Beezy user agent and once with a plain named user agent. Per standing instructions the source was stopped there, not hammered. Nothing from NST is in this bank.

Fallback cost, stated honestly: QoC and QoT are computable from the NHL's own shift charts joined to our PBP shot bank. The league serves one shift chart per game, so a season is about 1,312 requests; we already own the pull machinery from the 163-game shifts bank. At a polite rate that is roughly an hour of pulling per season, plus a real build and validation pass (on-ice interval attribution, TOI-weighted opponent and teammate quality, spot checks against known deployments). Call it one focused lane of work per the full three-season set, not a quick add. It is the same machinery that would give exact linemate WOWY at every strength state, so the cost buys more than the two missing columns.

### 6. Linemates and WOWY: BANKED at 5on5

Source: MoneyPuck's lines file (forward lines and defense pairings, 5on5 only, which is the one structural limit: no power play units exist in this source). `linemates.csv` gives each player's top 5 linemates by shared 5on5 TOI per season, with the player's on-ice CF% and adjusted xGF% with that mate, and without that mate. The without side is derived by subtracting the combo counts of every listed line or pairing containing both players from the player's own 5on5 on-ice totals. That derivation is only as good as the combo coverage, and the coverage is strong: listed combos account for a median 100% of a player's 5on5 TOI (10th percentile 91.8%). Between 866 and 900 players per season have at least one mate row. Example, 2024-25 Connor McDavid: top mate Zach Hyman, 39,901 shared seconds, adjusted xGF% 0.633 with him and 0.571 without him.

### 7. Zone starts and deployment: BANKED, shift-start flavor

`player_onice.csv` carries offensive, defensive, and neutral zone shift starts per player per situation, plus `oz_start_pct` (offensive starts over offensive plus defensive starts). Flavor warning: NST's zone-start percentage is faceoff based (on-ice offensive-zone faceoffs over offensive plus defensive). Ours counts the player's own shift starts by zone. The two measure the same deployment intent with different instruments and will differ by a few points for centers who take many faceoffs mid-shift.

## Join key and coverage

Join key: `player_id`, the NHL API player id, identical to the `player_id` in the RES-31 signal-vs-noise aggregates and the goals/SOG banks. Coverage against the RES-31 qualified skater list (500 players, 40+ games in both 2024-25 and 2025-26): 500 of 500 matched in both seasons, 100%. Names are carried for readability only and are never a join key: 1,824 of 1,860 player-seasons match the box master name exactly (98.1%); the differences are MoneyPuck stripping some diacritics (Jani Hakanpää becomes Jani Hakanp) and first-name variants (Josh vs Joshua Mahura).

## Verification performed

- Row counts above were read back from the banked CSVs on disk, per season.
- Spot checks against the raw source files matched exactly for three skaters at both 5on5 and 5on4: Connor McDavid (star forward), Quinn Hughes (defenseman), Jaccob Slavin (defensive defenseman). TOI, CF%, xGF%, and high-danger shots for/against all identical between source and bank.
- TOI reconciliation against the box master: median difference 0.000%, 99.8% of player-seasons within 2% (see concept 1).
- Linemate derivation sanity: McDavid's mate ranking and WOWY split (concept 6) match a hand read of his season.

## Source quirks found and handled

- MoneyPuck collapses traded players to one row per season (single listed team, full-season totals). There are no per-stint rows, so team in our tables is the source's listed team and cannot support stint-level analysis.
- Team labels follow the franchise: ARI in 2023-24, UTA from 2024-25. The RES-31 aggregates carry the same franchise under team ids 59 then 68. Immaterial here because the join key is the player id, but anyone joining on team strings across seasons will trip on it.
- The lines file's display name cannot be split on hyphens to count members (surnames like Nugent-Hopkins). The build counts members from the lineId, which is the member NHL ids concatenated at 7 digits each.
- MoneyPuck's own archive reaches back to 2008-09 in the same format. We banked the three required seasons; older seasons are a re-run with a longer season list, nothing more.
- Goalies are out of scope for this layer by design: the target concepts are skater on-ice concepts. MoneyPuck does publish a goalie season summary if a future lane wants it.
