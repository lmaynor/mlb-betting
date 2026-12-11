# RES-13 — Prose binary availability test: PRE-REGISTRATION

Written Nov 18, 2026, at Luc's direction (~20:34 CT), BEFORE any grading pass touches outcomes. The population counts in §2 are input-side only (frame construction reads player/game/date/name columns and prose text; it never reads the `played` flag, stats, or official statuses). No outcome column has been joined to any prose item as of this writing.

## 0. The claim under test, and the prior

Luc's thesis: RotoWire-style prose carries **early-warning** availability value. If prose indicates a player will sit (his example: Donovan Mitchell), the absorbing teammates' stat lines reprice upward — and the capture window is BEFORE the official injury report confirms the sit and the books move.

The prior, written in as required: **MIN-02 (Arm T) is KILLED.** On Nov 13, 2026 the Decisions-API prose arm, graded on 187 cases against the structured Arm S comparator, improved minutes MAE by +1.78% against a ≥10% bar, +0.083 min against a ≥0.40 bar, and its band-probability log-loss was **−0.2210 nats vs climatology** (Arm T 1.3485 vs base-rate 1.1275) — its distributions were actively misinformative. Records: `armt-grade-2026-11-13.md`, `armt-graded-run-2026-11-13.md`.

Arm T graded prose as a forecaster of a player's OWN minutes distribution. It never tested: (a) binary sit/play calls, (b) lead time against the official report, (c) teammate absorber effects. This test grades exactly those three narrower claims, separately, each with its own bars. Nothing in a pass here resurrects Arm T or licenses prose-derived probabilities as pricing inputs; the strongest adoption a pass supports is the soft-availability design in §7.

Argon's Nov 18, 2026 ruling demoted RotoWire prose to offline/diagnostic use for CONFIRMATION. This test does not contest that; it grades the distinct EARLY-WARNING claim.

## 1. Data (inventory, measured Nov 18, 2026)

| Source | Bank | Coverage | Fidelity |
|---|---|---|---|
| RotoWire prose (BNK-06 / MIN-04) | `NBA/news/rotowire_archive/parsed/{rotowire_id}.jsonl` | 258 players, 71,193 records, 2017-03-31 → 2026-11-11; bulk 2021-22 → 2025-26 + 2026-27 partial | **Day-granular ONLY: 100% of `published_ts` are the midnight-UTC fallback; zero intraday timestamps.** RSS forward snapshots were never banked (prefix empty) |
| Official injury reports (MIN-07 / MIN-08) | `NBA/injuries/official/{date}/report_{HHMM}.csv` (+ raw PDFs) | 1,092 day-dirs, 2021-10-19 → 2026-11-18; parsed CSVs per edition (13/day hourly in backfill era, 52/day at 15-min cadence in the live era), each row timestamped `report_ts_et` with `game_date`, `player`, `status`, `reason` | Edition-precise (ET) |
| Box scores (ground truth) | `NBA/player_boxscores_master.csv` | 321,604 rows, 2019-10-04 → 2026-11-18; explicit `played` flag (117,538 DNP rows); exactly 10 starters/game | Game-final |
| Games | `NBA/games_master.csv` | 9,396 games, 2019-10-04 → 2026-11-18 | — |
| Intraday odds | `OddsAccum/basketball_nba/{date}/*_{HHMM}.csv`; `EVSweep/nba_props/{date}/` (21 dated dirs) | **Oct 16 – Nov 18, 2026 only** | Intraday snapshots |
| Name join | normalized-name match (lowercase, punctuation/suffix-stripped) | 258 of 258 archive players match box-score names; 0 unmatched | — |

Consequences, stated in advance: (i) lead time on the historic archive is gradable only in **whole days**; (ii) the market-move half of claim (b) and the price-capture half of claim (c) are gradable only inside the Oct 16 – Nov 11, 2026 overlap (odds bank × prose archive end), where n may fall below the verdict floor — those halves carry their own n bars and may return UNMEASURABLE; (iii) the 258-player archive is the minutes program's injury-case population (rotation players with injury history), NOT a league-wide random sample — all verdicts are scoped to that population.

## 2. Population

- **Frame:** regular-season player-games for the 258 archive players, game dates 2021-10-19 → 2026-11-11, where the player has ≥ 1 availability-relevant prose item dated in the window **[g−2, g−1]** (calendar dates as banked; game-day-dated items are EXCLUDED from the primary population because day-granular stamps cannot prove they preceded tip).
- **Availability-relevant** = the deterministic keyword pre-filter over headline+body (lowercased substring match), fixed here: `questionable, doubtful, probable, will play, will not play, ruled out, out for, sidelined, available, expected to, set to, likely to, game-time, game time, sit, rest, return, cleared, inactive, uncertain, miss`. (Input-side count under this filter: 17,540 player-games in [g−2, g−1]; 21,005 in [g−2, g] — the [g−2, g] set is a secondary stratum, reported separately, never pooled into the primary verdict.)
- **Primary population ("new-risk"):** flagged player-games where the player **played in his team's immediately preceding game** (walk-forward population definition, fixed here before grading; it excludes continuing absences, where daily "still out" prose would manufacture free true positives and prove nothing about early warning).
- **Secondary population:** all flagged player-games (reported descriptively, no verdict).
- **Ground truth (sit):** the player did not play in game g (`played` != True in the box-score master). Ground-truth designation: final official status = status in the last banked edition with `game_date` = g published before 23:59 ET on g; first-Out timestamp = earliest `report_ts_et` with `game_date` = g and status = Out.

## 3. Classifier and sit-call rule (fixed)

- **Classifier:** the existing DEC-02 availability machinery (`ev/decisions_availability.py`), unmodified: the `availability_status` **choice** question (options: confirmed / questionable / scratched_out / no_change) over DEC-02's `build_status_input` context (player, team, matchup, game date, report text), served by the merged Decisions client (`ev/decisions_client.py`). No new questions, no prompt edits.
- **Item selection:** one classification per player-game — the input text is the **most recent** availability-relevant prose item in the window (latest `published_date`; ties broken by archive file order, which the puller banks in chronological cursor order). This mirrors what a live system acts on: the freshest word before the game.
- **Sit probability:** P_sit = P(scratched_out) from the choice distribution.
- **Sit call:** P_sit ≥ 0.50. (DEC-02's production gate threshold STATUS_OUT_P = 0.80 is reported as a secondary operating point, descriptively.)
- **Abstentions:** an API abstention or malformed response excludes that player-game from scoring and is counted. If abstentions exceed 33.9% of the primary population (Arm T's implied cap from its n bar), the run is NOT verdict-grade and all claims return UNMEASURABLE with the abstention rate reported.
- **Claim (b) signal date:** for player-games that are true-positive sit calls, every availability-relevant item in [g−2, g−1] is additionally classified; the signal date is the earliest item date whose classification is itself a sit call (P_sit ≥ 0.50). If none of the earlier items calls the sit, the signal date is the primary item's date.

## 4. Claim (a) — binary accuracy vs climatology

Scored on the primary population. Climatology = the constant realized sit rate of the primary population, used as the comparison probability for every case (Arm T's construction).

**Bars (all three required for PASS):**
1. **Sample:** ≥ 300 primary player-games classified AND ≥ 100 sit calls. Below either, claim (a) is UNMEASURABLE.
2. **Precision:** precision of sit calls ≥ population sit rate + 0.15 (15 points over climatology).
3. **Utility:** recall of realized sits ≥ 0.25.
4. **Calibration (decisive prong, Arm T form):** mean log-loss of P_sit beats climatology by ≥ 0.010 nats, with the paired per-case log-loss difference tested one-sided with game-date-clustered (CR1) variance, p < 0.05.

**KILL** if the calibration gain is < 0.000 nats (prose probabilities worse than the base rate — the Arm T signature) OR precision ≤ population sit rate (no discrimination). Otherwise, failing any pass prong = **FAIL** (no adoption; not a kill).

## 5. Claim (b) — lead time

Scored on true-positive sit calls in the primary population. Lead_days = date(first official Out edition, ET) − prose signal date (whole days; day-granular prose makes intraday lead unmeasurable on this bank, §1).

**Bars:** PASS if ≥ 50% of true positives have lead ≥ 1 day AND median lead ≥ 1 day. **KILL** if median lead ≤ 0 AND < 25% have lead ≥ 1 day (prose never meaningfully precedes the official word). Otherwise FAIL. Sample floor: ≥ 100 true positives, else UNMEASURABLE.

**Market-move half (secondary, separately reported):** inside Oct 16 – Nov 11, 2026 only: for true positives whose game has OddsAccum snapshots, a material move = ≥ 3pp change in the de-vigged implied probability of the sitter's or a top-3 absorber's main prop line between the first snapshot on/after the prose signal date and the final pre-tip snapshot. Report the count and the share moving after the signal date. n < 20 games → UNMEASURABLE (expected, given the 27-day overlap).

## 6. Claim (c) — absorber effect

- **Sit set:** confirmed sits in the primary population's games — archive player with final official status Out AND realized DNP — split into **early-flagged** (prose sit call with lead ≥ 1 day, per §5) and **all confirmed sits**.
- **Absorbers (fixed definition):** the sitter's teammates who played in game g with trailing-8-game baseline minutes ≥ 15.0, ranked by baseline minutes, top 3 per sit. Baselines = the player's mean over his team's previous 8 games (Arm S baseline construction), computed only from games before g.
- **Outcomes:** absorber realized minutes − baseline minutes; realized points − baseline points; usage proxy (FGA + 0.44·FTA + AST) per 36 minutes, realized vs baseline.
- **Bars:** the effect prong PASSES if pooled mean minutes delta ≥ +2.0 min with the game-date-clustered 95% CI excluding 0, AND pooled mean points delta > 0 with its clustered 95% CI excluding 0 — evaluated on the **early-flagged** set (sample floor ≥ 100 absorber-observations, else UNMEASURABLE). The same deltas on all confirmed sits are the selection check (descriptive): if early-flagged deltas are materially smaller, prose's early subset is adversely selected and that is reported as part of the verdict.
- **Price-capture half (secondary):** OddsAccum window only; an absorber line is "captured" if the first snapshot on/after the prose signal date offered a price whose implied probability was ≥ 3pp more favorable than the final pre-tip snapshot for the absorber's Over. Report captured share; < 30 absorber-line observations → UNMEASURABLE.
- Claim (c) verdict = PASS / FAIL / KILL / UNMEASURABLE on the effect prong (KILL if the minutes-delta CI lies entirely below 0 — early-flagged absorbers do WORSE, i.e. the signal anti-predicts the effect it is supposed to capture); the price half is reported alongside, never pooled into the verdict.

## 7. What each verdict licenses (fixed in advance)

- Any claim PASSING supports only the **soft-availability design**: prose moves an availability weight partway (never to zero on prose alone), reprices absorbers proportionally, every prose-touched price is flagged and graded as its own class, and the official report remains the confirmation source of record. A pass on (a) alone, without (b), does NOT license repricing (a right-but-late signal has no capture window). A pass on (b) without (a) is impossible to act on (early but wrong).
- Any claim KILLED closes its part of the prose thesis on this population; a kill on (a)'s calibration prong closes the whole design, as Arm T closed the minutes design.
- UNMEASURABLE claims go to the forward-accrual plan (existing BNK-06 puller cadence only; no new standing jobs), never to a verdict manufactured from a thinner slice.

## 8. Methods discipline

- Bars in §§4–6 do not move once grading starts. Any change is a dated amendment appended to this document with its reason, never a silent edit, and any grade computed before an amendment is reported alongside the amended grade.
- Inference: game-date clustering throughout (CR1 cluster-robust variance, one-sided t with G−1 df for the calibration prong, per Arm T's `grade_t`); 95% CIs for claim (c) are cluster-robust on game date.
- The classifier's answers are cached by item hash; the run is resumable and the cache is part of the grade artifact. The Decisions API key is fetched from Secret Manager into the process environment only and appears in no file or log.
- Analysis only: no live-path wiring, no projection changes, no deploys, no new schedulers or jobs.

Registered as **RES-13 prose-binary-availability-test** in `~/workspace/beezy/WORKSTREAMS.md`. Cross-refs: MIN-02 (the prior), DEC-02 (the classifier), BNK-06 (the prose bank), MIN-07 / MIN-08 (the official-report bank).

---

## Amendment 1 — 2026-11-18 (dated per §8, before any re-grading; bars unchanged)

**Discovery (from the coordinator's hand spot-check of the first pass, not from the
harness):** the banked box-score and games masters do not date games by US Eastern
date. A subset of games carries a date one day later than the ET date the NBA itself
uses — e.g., Milwaukee at Miami, actually played Thu 2021-10-21 ET (official report
game_date 2021-10-21, RotoWire headline "Downgraded to out Thursday"), is dated
2021-10-22 in both masters; the masters also show 81 impossible same-team
double-headers on a single master date inside the window. The first grading pass,
which joined official reports on master dates, therefore missed the official-report
rows for every shifted game (2,039 of 2,595 true-positive sit calls showed zero
report rows — an artifact of the join, not a property of the reports). **All
first-pass numbers are superseded and are not verdicts.**

**Fix (measurement definition only; no bar, threshold, population rule, or claim
changes):** every date-based join and window in this test uses the game's **ET
date**, reconstructed from the official reports' own banked fields (game_date,
game_time_et, matchup — the last parsed edition of each publication day lists that
day's and the next day's games). The frame is rebuilt with ET game dates (prose
window [g−2, g−1] in ET dates; previous-team-game by ET order); classifications
are re-run for any player-game whose chosen item changes (the answer cache is
keyed by input hash, so unchanged items are not re-billed). Official-report joins
(final status, first-Out) key on ET game date. Claim (c) baselines order games by
(ET date, master date, game_id) and take games strictly before the target game in
that order. Games the report-derived schedule cannot match keep their master date
and are counted and disclosed. Prose `published_date` values are used as banked
(they behave as US calendar dates in every hand-checked case).
