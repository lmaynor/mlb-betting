# DUCK-02 Build Report: Repair of the NBA Training Archive Exposure Data

**Bottom line.** All three DUCK-01 defects are repaired and verified from a fresh session. Possession durations were rebuilt from the events' own clocks for all 5,255 core games (no game needed the fallback rescale-only route, none was quarantined). Player assists are reconstructed to 274,307 of 274,538 description credits (99.92%), up from DUCK-01's 95.3%. Per the owner's clarification, official box-score minutes from `nba05-work/player_boxscores_master.csv` are now the primary exposure column, covering 110,267 of 112,345 player-games (98.15%); the remaining 2,078 fall back to corrected possession-clock minutes, and zero player-games are left with no exposure at all. Points reconcile exactly (1,199,926) and stint possessions reconcile exactly (1,045,567). The box-score cross-check also surfaced one defect class the original duration test could not see (Section 5).

All outputs are new files in `~/workspace/beezy/refit-program/duck02/`. DUCK-01 outputs and the source archive were not modified. Build script: `build_duck02.py` (DuckDB, memory_limit 1.2GB, threads 2, full run about 40 seconds). Independent verification: `verify_duck02.py`, fresh session, outputs reloaded from disk.

## 1. Diagnosis: why the stored durations were wrong

The events themselves are sound. In every game checked, the events' period and clock values reconcile exactly to the final score (period points and PERIOD_END running scores match `games.parquet`), and every one of the 1,045,567 possessions has a coherent set of linked events (zero orphans via `events.possession_id`).

The corruption is in the source files' row order, and in bookkeeping the original stitcher derived from that order:

- The stitcher computed each possession's start, end, and duration by walking rows in file order (`event_seq`). In the damaged games that order is **block-scrambled**: blocks of rows are physically displaced inside the file. In the worst game (22300835), period 2 contains an opening jump ball and a period-2 timeout glued mid-stream, and a PERIOD_END marker at event_seq 223 is followed by more period-2 fragments. Walking that order produces nonsense durations (game total 8,222.2s stored for a 2,880s game) even though every event's own clock is correct.
- A second, smaller layer sits on top: 1,403 possessions have event sets spanning more than 120 seconds of game clock because one distant stray event got glued to the possession at a scramble seam (for example, a first-quarter miss and rebound plus an overtime turnover in one "possession"; two third-quarter free throws plus the period-1 opening jump ball). The strays are single events, adjacent in the file but distant on the clock.

DUCK-01's headline count reproduces exactly under its own definition: 428 of 5,255 games have a stored possession-duration total outside the absolute 2,700–3,400s band. For reference, a regulation-only recount gives 364 and an OT-adjusted recount gives 404; the differences are definitional (how overtime games are banded), not disagreements about which games are damaged.

## 2. The duration and minutes repair

Repair pipeline, applied to every game (route A in the repair log):

1. **Clean each possession's event set.** Split the possession's events at absolute-clock gaps over 45 seconds and keep the largest cluster (ties go to the cluster holding the earliest file row). This dropped **3,551 stray events across 2,221 possessions**. Dropped events are excluded from duration math only; no event's stats were changed, which is why points still reconcile exactly.
2. **Recompute durations from the events' clocks.** Possessions are ordered by their first event's absolute clock (period base plus period length minus clock; 720s periods, 300s overtime), and durations are chained within each period: a possession starts where the previous possession's last event ended. This chaining is the stitcher's own convention, proven on games whose stored order was sound: on those clean games the recompute reproduces the stored duration within 1 second for **97.45%** of 958,302 possessions. (A naive next-start-minus-start rule matched only about 12% and was rejected.)
3. **Rescale to official length.** Each game's recomputed durations are scaled proportionally so the game total equals its official length (2,880s plus 300s per overtime period from `games.parquet`). Scale factors are tight: minimum 0.998, maximum 1.0472; 3,783 games fall in 1.00–1.03 and 1,471 in 1.03–1.07.

Route B (rescale the stored durations without recompute) was needed **0 times**, because the event clocks were sound in every game. Quarantine: **0 games**. Every game has a repair-log row with route, stored total, recomputed total, official total, scale factor, and stray-event count.

Worst game 22300835, before and after: stored total 8,222.2s, recomputed 2,795.2s, rescaled to exactly 2,880s (factor 1.0303, 6 stray events dropped). Repaired team minutes are exactly 240.0 per team; top player minutes 37.06 and 33.83.

Corrected possession-clock minutes (the `minutes` column) now sum to the official team length exactly in 9,996 of 10,510 team-games and within 1 minute in 10,031; mean absolute deviation 0.242 minutes. The residual deviation comes from possessions whose on-court lineups the source never resolved (about 0.7–0.9% of possessions); the rescale cannot distribute that time correctly, and 479 team-games deviate by more than a minute (worst 39.95). This is one reason official box minutes, below, are the primary exposure.

## 3. Official box-score minutes and assists (owner clarification)

The master file (`player_boxscores_master.csv`, 320,838 rows) uses UUID game and player ids from a different system, so both bridges had to be built and validated:

- **Game bridge.** Master abbreviations were mapped to archive tricodes (SA to SAS, NO to NOP, GS to GSW, NY to NYK, PHO to PHX). Candidate games were matched on home team, away team, and date within one day, then **validated on final scores**: the master's player points sums must equal `games.parquet` finals for both teams. Result: **5,255 of 5,255 core games matched uniquely, every one score-validated.** One quirk worth knowing: the master's dates run one day behind the archive's dates for 3,977 of the 5,255 games (same date for the other 1,278). The score validation makes the bridge safe despite this, but any future naive date join against this master will silently mismatch about three quarters of games.
- **Player bridge.** Within each bridged game and team, master full names were matched to archive players by normalized name (accents stripped, suffixes Jr/Sr/II/III/IV/V stripped): a unique last-name match, or a full-name match for lineup-only players named through `player_impact_priors.parquet`. Remaining same-name ties were broken by first name from the priors file. Where several master rows still landed on one archive player (same-surname teammates the archive does not carry as separate people, Section 6), the surviving row was chosen by corroboration: master points equal to the player's event points first, then played status, then minutes.

Coverage of the 112,345 DUCK-01 player-games:

| Exposure source | Player-games | Share |
|---|---|---|
| `official_box` (minutes_official present) | 110,267 | 98.15% |
| `possession_clock_corrected` (fallback) | 2,078 | 1.85% |
| `none` | 0 | 0% |

The 2,078 fallback rows are almost all bit players: 2,020 are the lineup-only player-games that have no name in any archive source (average 1.85 corrected minutes), and 58 have names the bridge could not match. New columns on `player_game_repaired.parquet`: `minutes_official`, `ast_official`, `played_official`, `box_match_rule`, and `exposure_source`. The corrected possession-clock columns (`minutes`, `poss_on_floor`, plus `seconds_on_floor_orig`, `game_scale_factor`, `repair_route` for audit) remain as diagnostics. **Downstream fits should read `minutes_official` where present and `minutes` otherwise; `exposure_source` says which.**

## 4. Assists: the dropped credits were mostly not ambiguous

The brief's premise needs correcting, because it changes what the fix had to be. DUCK-01 dropped 12,993 of 274,538 description credits believing they were shared-last-name ambiguities. On inspection, **only 1 credit was a true shared-last-name ambiguity**. The other 12,992 matched no roster player at all, because the feed prints disambiguated or variant name forms the roster does not use: initial-prefixed forms ("G. Antetokounmpo" 1,032 credits, "Jal. Williams" 1,007, "L. James" 880, "F. Wagner" 681, "Ja. Green" 585), diacritics the roster strips ("Demin" for Dëmin, "Jakucionis" for Jakučionis), and suffix mismatches ("Bullock" for roster "Bullock Jr.", credit "Martin Jr." for roster "Martin").

Recovery ladder, applied only to the dropped credits (DUCK-01's 261,545 exact resolutions were left untouched):

| Rule | Credits recovered |
|---|---|
| (a) Unique normalized-base match (accents and suffixes normalized) | 7,292 |
| (b) Feed disambiguator prefix matched to first names from the impact priors | 5,468 |
| (c) Exactly one candidate on the floor for that possession (the brief's rule) | 2 |
| (d) Exactly one candidate who played in the game (the brief's fallback) | 0 |
| Still dropped | 231 |

Total reconstructed: **274,307 of 274,538 credits (99.92%)**, versus DUCK-01's 95.3%. The brief's on-floor rule recovered only 2 credits, because by the time a credit is genuinely ambiguous between two same-name players, both are usually rotation players who share the floor; the name-form rules did the real work. The 231 still dropped have zero normalized-name candidates on the shooter's team at all (long tail: "Hansen" 22 credits, "McLaughlin" 8, "Walker" 6, and similar). They were left unattributed rather than guessed.

**Validation against the official box totals** (this is where the master's official assists earn their keep):

- At player-game level, reconstructed `ast` equals official `ast_official` **exactly in 110,250 of 110,267 matched player-games (99.985%)**; the largest disagreement anywhere is 2 assists. If the ladder were misattributing same-name credits at any scale, this agreement would be impossible, since a wrong attribution moves two player-games off their official totals at once.
- At game level, the identity (official assists minus reconstructed assists) equals the game's still-dropped credit count **exactly in 5,062 of 5,255 games**, with the residual never larger than 3. The official totals therefore bound the residual ambiguity almost perfectly: the 231 unattributed credits are confirmed real assists belonging to those games, and at most a handful of credits per game could be attributed differently than the box implies.
- Column precedence: `ast_official` is the authoritative player-game total; `ast` keeps the per-play credit attribution. Use the official column for totals, the reconstructed column for attribution.

## 5. The box cross-check found damage the duration test missed

Per-game divergence between DUCK-01 possession-clock team minutes and official box team minutes is now in the repair log (`box_official_minutes_home/away`, `box_divergence_orig_max_pct`, `box_divergence_flag` at >3%). Distribution: median 3.4%, p95 21.5%, maximum 185% (game 22300835); 3,089 games flag over 3%, dominated by the systematic lightness DUCK-01 already reported. Of the 428 stored-band games, 196 also diverge from the box by more than 25%, confirming the severe stitching cases from an independent source.

The new finding: **430 games that pass the stored-duration band test have at least one side whose possession-clock team minutes exceed the official box minutes by more than 10%.** A game total can look fine while the lineup lists are over-populated (more than five players credited on the floor at once, or modal-lineup fallbacks double-counting), and the duration test cannot see that. In those games the per-player possession-clock splits are distorted even after rescaling. This is the practical case for the owner's change: with `minutes_official` as primary exposure, those games' player minutes are right even where the archive's lineup bookkeeping is not. The stint table's on-court lists were not rebuilt (possession counts and points in it are exact); treat per-player possession-clock exposure in the flagged games as diagnostic only.

## 6. What could not be fixed, and why

- **231 assist credits remain unattributed.** Their name strings match no player on the shooter's team in any normalized form, so any assignment would be a guess. The official totals bound them exactly at game level (Section 4), and player-game assist totals are still correct through `ast_official`.
- **2,157 master played player-games have no distinct person in our archive.** The box master lists 112,390 played player-games inside the 5,255 bridged games; 110,233 matched a distinct archive player. The gap is same-surname teammates the source feed's lineup resolution merged or never separated: Sacramento's game 22400285 is the clean example, where the box lists Colby Jones (3:04), Isaac Jones (9:26, 6 points), and Mason Jones (DNP), but the archive carries exactly one Jones person (the one whose 6 event points match Isaac's line). Those players' minutes exist only in the box master; no archive table has rows for them as separate people, and inventing person ids for them was out of scope.
- **2,078 player-games have no official minutes** (Section 3) and rely on corrected possession-clock minutes. 2,020 of them have no name in any source we hold, so no name bridge can reach them.
- **34 player-games flatly disagree between the sources.** The box says the player did not play (official minutes 0.0); the archive has him in events or lineups. Four carry about 12 possession-clock minutes (Nunn in 22200117, Bryant in 22300810, Williams III in 22501045, Johnson in 42300126); the other 30 have events but no on-floor possessions. Per the owner's rule the official value governs (`minutes_official` = 0.0) and the possession-clock value stays visible as a diagnostic.
- **The within-game distribution of corrected minutes is proportional, not exact**, wherever the source left lineups unresolved (Section 2): 479 team-games deviate more than a minute from official length in possession-clock terms. `minutes_official` supersedes wherever it exists.
- **About 430 games carry over-populated lineup lists** (Section 5). The repair fixes durations and totals; it does not rewrite who was on the floor. `lineup_stint_repaired.parquet` inherits the source lineup lists, with possession counts and points exact.
- **Two inherited DUCK-01 findings stand.** Games 22301202 and 22500232 keep ESPN finals that disagree with the events feed (the box master agrees with ESPN's finals in both, so the events feed is the outlier). Separately, stint `home_pts`/`away_pts` are NULL rather than 0 when a stint has no possessions for that side, in both DUCK-01's and the repaired table; the convention was inherited verbatim rather than silently changed, and the correct stint points total is the sum of the two columns summed separately: 1,195,846, equal to the source's exact possession points.
- **The source archive still contains the corrupted stored durations.** The fix lives in the DUCK-02 outputs by design; anything reading the source possessions table directly still sees the defect.

## 7. Verification (fresh session, outputs reloaded)

- Player points: repaired total **1,199,926**, source events total **1,199,926**. Exact.
- Stint possessions: **1,045,567**. Exact. Stint points (columns summed separately): **1,195,846**, equal to source possession points. Exact.
- Assists: reconstructed total **274,307** of 274,538 credits; per-rule recovery counts in Section 4; official agreement 110,250 of 110,267 player-games exact.
- Team-minute deviation of corrected possession-clock minutes vs official length: mean 0.242 min, median 0.0, p95 0.0, max 39.95; 9,996 of 10,510 team-games exact.
- Worst game 22300835: stored 8,222.2s to recomputed 2,795.2s to official 2,880s; repaired team minutes exactly 240.0 per team.
- Box bridge: 5,255 of 5,255 games matched and score-validated; official team-minute sums land in the plausible band (240 plus 25 per OT period, allowing for the uncarried players of Section 6) in 10,411 of 10,510 team-games.
- Repair log: 5,255 rows, all route A; scale factors 0.998 to 1.0472; 3,551 stray events dropped. Quarantine file: 0 rows.

## 8. Files

- `player_game_repaired.parquet` — 112,345 rows. Primary exposure: `minutes_official` (fallback `minutes`, per `exposure_source`). Authoritative assist totals: `ast_official`; credit attribution: `ast`. Audit columns: `seconds_on_floor_orig`, `game_scale_factor`, `repair_route`, `box_match_rule`.
- `lineup_stint_repaired.parquet` — 158,856 rows, same grouping as DUCK-01, durations and points rebuilt on cleaned, rescaled possessions.
- `repair_log.parquet` — one row per game: route, stored/recomputed/official totals, scale factor, stray-event count, per-rule assist recovery counts, official box team minutes, and the >3% box-divergence flag.
- `quarantine.parquet` — 0 rows (schema present; no game was judged unrepairable).
- `build_duck02.py`, `verify_duck02.py` — the build and the fresh-session verification.
