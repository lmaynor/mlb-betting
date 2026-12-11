# Alt-ladder sink: measured numbers

**Run date:** Nov 12, 2026 CT (read at ~23:30 CT, Nov 12, 2026). **Sink:** `gs://concrete-crow-445205-m4-mlb-data/EVSweep/nfl_props/alt_ladder/{ET day}.jsonl.gz`. **Day files used:** all 29 files present, 2026-10-04 through 2026-11-13; 27 files hold rows (182,985 rows), 2026-11-10 and 2026-11-13 hold 0 rows. Most recent non-empty days: 2026-11-11 (4,350 rows) and 2026-11-12 (5,669 rows), both containing only the WAS@NYG game (`nfl:2026-11-12:WAS@NYG`, Thursday night).

**Method:** Downloaded every day file with `gcloud storage cp` (2.38 MB total) and counted/streamed all rows locally with Python (gzip + json); no sampling. Grouping keys: player = `player_norm`, ladder group = (player, game_key, stat), snapshot = one `raw_object` payload.

**Freshness note vs the Nov 12 banking doc:** the doc's headline was 182,386 rows. The fresh count is **182,985 rows (+599)**, because the 2026-11-11 and 2026-11-12 day files were re-extracted at 23:16 CT on Nov 12 with later sweeps included. A new empty `2026-11-13.jsonl.gz` (the current ET day, 0 rows at read time) has also appeared since the doc was written.

## 1. Grand totals

| Measure | Value |
|---|---|
| Total rows | 182,985 |
| Day files with rows | 27 (2026-10-04 to 2026-11-12) |
| Empty day files | 2026-11-10, 2026-11-13 (0 rows each) |
| Distinct game_keys (= distinct event_ids) | 74 |
| Distinct players (player_norm) | 618 |
| Distinct (player, game, stat) ladder groups | 2,913 |
| Distinct (player, game, stat, book) groups | 7,829 |
| Two-sided rows | 81,629 (44.61%) |
| One-sided rows | 101,356 (55.39%) |
| Source / sport | 100% parlayapi / 100% nfl |
| DFS rows (is_dfs) | 11,759 (6.43%) |

Rows by day file: 10-04: 22,452; 10-05: 70; 10-12: 10,691; 10-14: 444; 10-17: 11,056; 10-18: 16,121; 10-19: 2,114; 10-21: 2,885; 10-22: 3,864; 10-23: 1,677; 10-24: 12,123; 10-25: 19,918; 10-26: 3,703; 10-28: 1,678; 10-29: 1,043; 10-30: 153; 10-31: 5,878; 11-01: 20,269; 11-02: 3,592; 11-04: 1,958; 11-05: 2,561; 11-06: 834; 11-07: 7,937; 11-08: 15,094; 11-09: 4,851; 11-10: 0; 11-11: 4,350; 11-12: 5,669; 11-13: 0.

## 2. Per book

Book names are the sink's slugs. "Ladders touched" = distinct (player, game, stat) groups the book appears in.

| Book | Rows | Two-sided | One-sided | Two-sided share | Ladders touched | Games |
|---|---|---|---|---|---|---|
| novig | 76,412 | 61,743 | 14,669 | 80.80% | 1,308 | 41 |
| bovada | 72,653 | 11,592 | 61,061 | 15.96% | 2,285 | 74 |
| fanduel | 11,219 | 334 | 10,885 | 2.98% | 657 | 60 |
| underdog | 10,879 | 736 | 10,143 | 6.77% | 670 | 65 |
| draftkings | 2,996 | 1,872 | 1,124 | 62.48% | 622 | 57 |
| caesars | 2,251 | 1,454 | 797 | 64.59% | 457 | 52 |
| bet365 | 1,648 | 854 | 794 | 51.82% | 362 | 49 |
| betmgm | 1,156 | 443 | 713 | 38.32% | 236 | 36 |
| fanatics | 1,085 | 518 | 567 | 47.74% | 226 | 46 |
| parx | 891 | 587 | 304 | 65.88% | 335 | 60 |
| sleeper | 846 | 846 | 0 | 100.00% | 337 | 72 |
| betrivers | 797 | 551 | 246 | 69.13% | 276 | 55 |
| hardrock | 66 | 65 | 1 | 98.48% | 33 | 4 |
| thescore_bet | 52 | 0 | 52 | 0.00% | 8 | 1 |
| fliff | 34 | 34 | 0 | 100.00% | 17 | 16 |

Read: Novig is the two-sided ladder engine (61,743 of the 81,629 two-sided rows, 75.6%). Bovada touches the most distinct ladders (2,285 of 2,913 groups) but is 84% one-sided. FanDuel and Underdog volume is almost entirely one-sided.

## 3. Per stat (market)

Stat codes as stored in the sink.

| Stat | Rows | Two-sided rows | Two-sided share | Distinct (player, game) pairs |
|---|---|---|---|---|
| rec_yds | 67,894 | 37,917 | 55.85% | 891 |
| receptions | 37,271 | 13,248 | 35.55% | 680 |
| rush_yds | 32,574 | 18,826 | 57.79% | 433 |
| anytime_td | 27,170 | 0 | 0.00% | 607 |
| pass_yds | 15,979 | 11,376 | 71.19% | 146 |
| pass_tds | 1,954 | 147 | 7.52% | 112 |
| rush_attempts | 93 | 65 | 69.89% | 28 |
| pass_attempts | 28 | 28 | 100.00% | 10 |
| pass_completions | 22 | 22 | 100.00% | 6 |

Anytime TD is structurally one-sided in this sink (27,170 rows, zero two-sided): it contributes volume but no ladder curve.

## 4. Ladder anatomy and the 4-book eligibility floor

Rung counts per (player, game, stat, book) group, counting distinct rungs across all snapshots in the sink: 5,722 of 7,829 groups (73.09%) have 2+ distinct rungs. Distribution across those 5,722 groups: median 4 rungs, p90 17, p99 24, max 39. Histogram: 2 rungs: 2,430 groups; 3: 351; 4: 278; 5: 187; 6: 168; 7: 230; 8: 276; 9: 277; 10 or more: 1,525.

Snapshot-level depth (one payload, one book, one player/game/stat): 56,470 snapshots total; 21,923 (38.82%) carry 2+ rungs; among those, median 5 rungs, p90 15, max 30. Two-sided snapshots with 2+ rungs: 13,165; median 4 rungs, p90 14, max 30. Richest snapshot overall: Mike Evans, novig, rec_yds, `nfl:2026-10-19:WAS@SF`, 30 distinct rungs (day file 2026-10-19). Richest two-sided snapshot overall: A.J. Brown, novig, rec_yds, `nfl:2026-10-22:NE@CHI`, 30 distinct rungs (day file 2026-10-21).

Book coverage per (player, game, stat) group, all 2,913 groups:

| Distinct books quoting the group | Groups (any rung) | Groups (two-sided rungs only) |
|---|---|---|
| 0 | n/a | 756 |
| 1 | 1,003 | 820 |
| 2 | 667 | 547 |
| 3 | 556 | 288 |
| 4 | 232 | 180 |
| 5 | 166 | 110 |
| 6 | 109 | 88 |
| 7 | 78 | 56 |
| 8 | 65 | 41 |
| 9 | 27 | 18 |
| 10 | 8 | 7 |
| 11 | 1 | 1 |
| 12 | 1 | 1 |

**The eligibility table (floor = 4+ distinct reference books):**

| Denominator | 4+ books, any rung | 4+ books, two-sided rungs |
|---|---|---|
| All 2,913 (player, game, stat) groups | 687 groups, **23.58%** | 502 groups, **17.23%** |
| 2,157 groups with at least one two-sided row | n/a | 502 groups, **23.27%** |
| 2,204 groups with a real ladder (2+ rungs from at least one book) | 537 groups, 24.36% | 502 groups, 22.78% |

Companion counts: 2+ books any-rung: 1,910 groups (65.57%); 3+ books any-rung: 1,243 (42.67%). 2+ two-sided books: 1,337 (45.90%); 3+ two-sided books: 790 (27.12%). Note 756 groups (25.95%) have no two-sided quote from any book at all.

Caveat on the 4-book test: these counts pool every snapshot in the Oct 4 to Nov 12 window, so a group clears the floor if 4 books quoted it at any point before that game, not necessarily in the same snapshot. A same-snapshot version of this test would come in lower.

## 5. Timestamp coverage

| Field | Non-null | Share |
|---|---|---|
| quote_ts | 182,985 | 100.00% |
| commence_ts | 182,985 | 100.00% |
| mins_to_kick | 182,985 | 100.00% |
| player_id | 0 | 0.00% |
| team_hint | 70,844 | 38.72% |

mins_to_kick distribution (minutes, all 182,985 rows): min 20.0, median 478.8 (~8.0 hours), p90 1,878.3, p99 2,353.2, max 2,713.9 (~45.2 hours). Share at least 15 minutes pre-kickoff: **100.00%** (no row is under 15 minutes; the observed floor is exactly 20.0 minutes, hit by 202 rows; 9,174 rows are under 60 minutes). Ordering check: 0 rows have quote_ts >= commence_ts, so every banked quote precedes its kickoff.

## 6. Worked example: richest two-sided ladder in the most recent day

Day file 2026-11-12, snapshot `raw_object = EVSweep/nfl_props/raw/2026-11-12/063a47e24ee699be73f725fd15c303c3_000155.json`. Player: Cam Skattebo; book: novig; stat: rush_yds; game_key: `nfl:2026-11-12:WAS@NYG`; event_id: 063a47e24ee699be73f725fd15c303c3; quote_ts (all rungs): `2026-11-13T00:01:55+00:00`; commence_ts (all rungs): `2026-11-13T01:15:00+00:00`; mins_to_kick: 73.1; two_sided: true on every rung; player_id: null; team_hint: null. 24 distinct rungs, verbatim:

| Rung | Over odds | Under odds |
|---|---|---|
| 19.5 | -14186 | +1233 |
| 24.5 | -1011 | +852 |
| 29.5 | -669 | +590 |
| 39.5 | -335 | +292 |
| 48.5 | -344 | -111 |
| 49.5 | -223 | +194 |
| 50.5 | -199 | +141 |
| 51.5 | -213 | +125 |
| 52.5 | -203 | +111 |
| 53.5 | -190 | +125 |
| 54.5 | -178 | +122 |
| 55.5 | -170 | -102 |
| 56.5 | -199 | +115 |
| 58.5 | -239 | +120 |
| 59.5 | -130 | +127 |
| 61.5 | -133 | -100 |
| 62.5 | -120 | -106 |
| 63.5 | -100 | -104 |
| 64.5 | -102 | -104 |
| 69.5 | +125 | -135 |
| 79.5 | +186 | -194 |
| 99.5 | +441 | -506 |
| 109.5 | +733 | -900 |
| 119.5 | +1011 | -1329 |

Runner-up snapshots the same day, also novig, same game: Stefon Diggs rec_yds, 24 rungs, same quote_ts; Antonio Williams rec_yds, 23 rungs, quote_ts `2026-11-12T06:01:46+00:00`.

## 7. Anomalies

1. **player_id is null on 100% of rows (182,985 of 182,985).** The sink carries no player IDs at all; any join to a player master has to go through player_norm / player name strings. team_hint is also null on 61.28% of rows.
2. **The `alt` flag is false on 100% of rows.** As stored, the field carries no information: nothing in the sink is marked alt, even though the sink's intake rule includes alternate markets. Alt vs main-line provenance cannot be recovered from this field.
3. **Novig placeholder tail price -99900:** 993 rows carry -99900 on at least one side, all novig, 987 of them flagged two-sided. It appears as over_odds on 129 rows and under_odds on 916 rows (52 rows carry it on both sides). It behaves like a hard cap on Novig's exchange tails, not a tradeable price. Related Novig tail values form a repeated ladder of caps: -9900 (80 over / 1,207 under rows), -12400, -19900, -24900, -33233, -49900.
4. **Bovada +15000 cap price:** exactly 151 rows, all bovada, all one-sided overs at extreme milestone rungs (for example Parker Washington rec_yds rung 336.5, C.J. Stroud pass_yds rung 554.5, both day file 2026-10-04). Reads as a posted cap price for far-tail milestones. Excluding the -99900 rows, 748 rows carry some odds with absolute value >= 10,000 (bovada 151, novig 597).
5. **Otherwise clean odds hygiene:** zero rows carry an impossible American price strictly between -100 and +100, and no zero odds anywhere. Observed odds ranges: over -99,900 to +15,000; under -99,900 to +1,567.
6. **Plateau rungs:** within single snapshots, 3,536 of 21,923 multi-rung snapshots (16.13%) contain at least one pair of adjacent rungs with identical over_odds; 5,394 such adjacent pairs in total. Some of this is genuine exchange-book shape (multiple makers), some is repeated pricing across milestone steps.
7. **Non-monotonic Novig curves:** the worked example above is not monotonic in the middle cluster: over odds run -344 (48.5), -223 (49.5), -199 (50.5), -213 (51.5), -203 (52.5), and under odds jump from +292 (39.5) to -111 (48.5). Consistent with an aggregated exchange book rather than one maker's curve; any consumer fitting a smooth distribution to these ladders needs to handle inversions and gaps (the example ladder also skips rungs, for example no 34.5, 44.5, 57.5, 60.5).
8. **Duplicate rows:** 158 exact duplicate quote keys (same player, game, stat, book, rung, quote_ts, and both odds), each appearing exactly twice, 158 extra rows (0.09% of the sink). At least some duplicates sit inside a single payload: Tyler Higbee, fanduel, rec_yds, `nfl:2026-10-04:LAR@PHI`, rung 31.5, over -113 / under -113, quote_ts `2026-10-04T13:28:07+00:00`, appears twice in raw object `EVSweep/nfl_props/raw/2026-10-04/94a04227083a23eab772c22a47cdb31d_132807.json`.
9. **Thin books:** thescore_bet (52 rows, 1 game, 0% two-sided) and hardrock (66 rows, 4 games) are near-noise contributors; fliff has 34 rows. Novig covers only 41 of the 74 games despite its volume, while bovada covers all 74.
