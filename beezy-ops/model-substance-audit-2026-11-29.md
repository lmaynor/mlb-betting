# Model Substance Audit — Are the Prop Models Built From Fundamentals or Fitted to the Odds? (Nov 29, 2026)

Answer to Luc's challenge, from the code. Short version: he is mostly right about the
models that produced the recent verdicts, with one correction. Build 1 and the sweep are
not pure odds fits: they carry a real but narrow fundamental layer (player form, minutes,
rest, injuries). But every one of them is architecturally a **predict-the-close machine
anchored on the opening price**, so the market's own number is the spine and the
fundamentals only bend it. The RFQ combo pricer is exactly what he suspected: legs are
raw book consensus with no adjustment layer at all. And the one genuinely fundamental
NFL engine in the repo (play-by-play EPA, target share, air yards) exists, was
benchmarked against the market in an earlier program, lost, and is switched off; Build 1
never used it, and never used the play-by-play data we already bank.

## 1. Classification table

Feature classes: **ODDS** = derived from book lines/consensus/dispersion/movement.
**FUND** = player/team performance data. **CTX** = injuries, lineups, schedule.

| Model | Training target (plain) | Odds-derived inputs | Fundamental inputs | Contextual inputs | Verdict |
|---|---|---|---|---|---|
| Build 1 Phase 1 + family sweep (NBA/NFL/NHL props) `modeling/build1/models.py`, `datasets.py`, `sweep_nfl.py`, `sweep_runner.py` | Predict the **closing consensus probability** at the open line. Output = logit(open) + learned correction (offset GLM / LightGBM with the open as init score) | `z_open` (the anchor itself), `open_hold`, `open_lead_hours`, `open_is_dfs`, `open_is_exchange`, opening-book identity dummies, sample weights ∝ close book depth | Player trailing form vs the line (`z_form_l10/l5` from box scores / skater logs / nflverse weekly stats), minutes/TOI trend (`usage_ratio`), games played. NHL only: SOG per 60, opponent shots/goals against L10, opponent goalie save % L10, primary/secondary assist split | Rest days, back-to-back, games in 7d, home. NBA: official injury report features (own status, team Out/Q counts, teammate missing minutes). NFL: nflverse injury features, QB status for 4 families only | Market is the spine by construction; independent signal is real but narrow (form, minutes, rest, injuries). No pace, no matchup defense for NBA/NFL, no play-by-play, no weather, no lineup projection |
| Game-lines sweep (NBA/NFL/NHL/NCAAB games) `modeling/build1/sweep_games.py` | Same: predict the close from the open | Same open panel features, or panel-only mode | Team margin/total form L10 (home/away) | Rest diff, back-to-back flags | Same design, team-grain. No Elo, no EPA, no QB term |
| STACK+E rebounds (the one PASS) `modeling/build1/rebounds_shadow.py` (`STACK_E_FEATURES`), `consensus_open.py`, `line_move_pairs.py`, `rebounds_hardening.py` | Same close-prediction GLM, refit frozen ≤ 2026-11-25 | Base set **plus** Change A: contemporaneous peer consensus at open (peer depth, consensus distance, quote age rank) — pure odds. Change B: line-move pairing (training scope). Change E: side-aware fire thresholds (a bet-rule change, not information) | Identical to Build 1 base (form, minutes, injuries). Nothing new | Identical to base | The changes that survived (A, B, E) are all market-microstructure or rule changes. Change C, the one independent outcome model (MOD-02 blend), produced ~0 fires and is **not** in STACK+E. Change D shrinkage/interactions did not survive |
| RFQ combo pricer (fill test) `ev/kalshi_rfq_pricer.py` (mlb-betting-mak03) | No training. Leg fair → joint → padded NO bid | Leg fair = leave-Kalshi-out de-vigged **sportsbook consensus**, full stop. Gates: book count, dispersion, staleness (all odds). Demanded edge = per-leg constant × legs | None on legs. `p_model_yes` slot exists; blend weight c = 0 for every NFL stat and every stat without a walk-forward fit (`blend_true_prob` returns consensus); the prop feed (`ev/kalshi_rfq_props.py`) sets `p_model_yes=None` | Hot/scratch flag gate only | 100% odds-derived pricing. Only non-odds input is the same-game correlation table (measured from historical SGP proxy data), floored at 0 in the pricing joint, plus a per-pair buffer. Diagnosis (Nov 29) measured the result: price = consensus joint − ~6.5c, implied equicorrelation 0.66 vs market-revealed 0.10 on deep stat-cluster SGPs |
| Served daily card `ev/daily_projections.py` (mlb-betting-modeling) | Predict the **outcome** (player stat distribution), then blend toward the market | Consensus line/prices; served probability = logit blend of model and market, c = 0.10 default, 0.03–0.37 by stat (NBA rebounds 0.14), clamped to ±8pp from market | Empirical EWM engine: player's own game-log rate × projected usage (targets/carries/attempts/TOI/minutes) × opponent-allowed factor (shrunk, clipped 0.85–1.15). NBA `hier_v1` adds a minutes model + role redistribution | Rosters for team assignment. File header states it does **not** model injuries, lineups, minutes restrictions, weather, rest, or teammate-absence redistribution, and has never been validated against closing prices | A real outcome model, but a shallow one (trailing averages, no play-by-play), and the served number is market-anchored by the blend. The trained research models cannot serve: their artifacts are local-only |
| Trained research engines (not in any verdict above) `nfl/features/props_features.py`, `nfl/models/props.py`, `nhl/props/train.py` analogs | Predict the outcome | Market used as benchmark only | NFL: EPA per dropback/rush, target share, air-yards share, WOPR, red-zone targets, opponent defense-vs-position, team context — the full fundamental stack, from banked nflverse play-by-play | Teammate-absence usage shares built but marked experimental / not model inputs | This is the MLB-style engine Luc is asking about. It **exists for NFL**. It failed the vs-market benchmark (log-loss gain −0.0066 to −0.0447) and is gated OFF in serving (`live_served_rows` drops hierarchical NFL rows). Build 1 did not reuse it |

Contrast, for the record: the MLB stack is what Luc remembers. `mlb/runners/build_game_features.py`
loads the Statcast master (xwOBA, velocity, K%), run-scoring park factors, and dome/weather
handling. No prop model in the November program has an equivalent layer.

## 2. Per-model receipts

**Build 1 / sweep.** `models.py` module docstring: "Close-prediction models."
`attach_close_target()` builds the target from the closing consensus panel;
`WeightedOffsetGLM` and the LightGBM benchmark both take `z_open` (logit of the Shin
de-vigged opening fair) as a fixed offset / init score. A calibration-only control
(a + b·logit(open)) is fit alongside, and the pass bar requires beating it, which is an
honest design — but it defines the game as "explain the open-to-close move," not "price
the event." Feature lists are `SHARED_OPEN_FEATURES` + family sets in `models.py`
(`family_feature_names`), reused verbatim by `sweep_runner.py`. The fundamental features
are computed in `datasets.py`: `build_nba_pit_features` (hoopR box scores: stat L5/L10/L20
means and SD, minutes L5/L20, rest/B2B/games-in-7d, all strictly as-of the open quote),
`build_nhl_pit_features` (skater/goalie logs + opponent context), and in `sweep_nfl.py`
`_build_nfl_outcome_and_features` (nflverse `player_stats` rolling means; usage = raw
targets/carries/attempts counts from `NFL_PROP_SPEC`; snap counts used only to establish
played/DNP and teammate missing snaps). Point-in-time discipline is genuinely strong
(`assert_open_asof_discipline`, future-garble test) — the weakness is feature depth, not rigor.

**NFL specifically.** `load_nfl_outside_assets` pulls exactly five nflverse tables:
schedules, players, player_stats, snap_counts, injuries. The schedules file it already
loads carries `roof`, `temp`, `wind`, `surface`, `spread_line`, `total_line`, starting QB
ids/names, and rest (verified on the cached file, 46 columns) — the code reads only
gameday/gametime/teams from it. Injury features exist (`NFL_INJURY_BASE_FEATURES`,
QB features for receiving-yards/receptions/rushing families), but nflverse dropped
`date_modified` for 2025–2026, so as-of coverage in the graded era is 0.0% and the rerun
showed injuries moved nothing.

**STACK+E.** `rebounds_shadow.py`: `STACK_E_FEATURES = SHARED_OPEN_FEATURES +
NBA_OUTSIDE_FEATURES + OPEN_CONSENSUS_FEATURES`. Change A features
(`consensus_open.py`) are other books' quotes near the open — odds-derived by definition.
Change C (`outcome_conjunction.py`, the MOD-02 served outcome engine: hoopR cockpit pool
and shotmaking factors, role boosts) is the only component that prices the event
independently of the close-prediction frame; per `modeling-improvement-results.md` it
never reached Fold 2 (0–1 inner fires per family) and is not in the shipped variant.

**RFQ pricer.** `LegFairValue.p_cons_yes` is documented in code as "leave-Kalshi-out
de-vigged consensus P(YES)"; `blend_true_prob` falls back to consensus whenever the model
is missing, diverges > 0.15, or has c = 0. `_joint()`: independence across games, Gaussian
copula inside a game with pairwise rho from the SGP taxonomy table
(`lookup_sgp_rho`), conservative joint floored at independence with correlations floored
at 0 plus `sgp_pair_buffer` per pair. `no_bid = (1 − p_cons) − edge`,
`edge = clamp(k × per_leg_edge)`. There is no leg-level fundamental input anywhere in the file.

**Served card.** `daily_projections.py` header, verbatim in substance: the live board
runs `empirical_ewm_v2` because the trained models' artifacts never leave local disk;
"none of it has been validated against closing prices: every row is `validated: false`."

## 3. Gap map — what a real fundamental model needs vs what we hold

Verified against GCS (`concrete-crow-445205-m4-mlb-data`) and the local build cache on Nov 29.

### NFL props / QB-driven game lines
| Source a real model needs | Status |
|---|---|
| Play-by-play with EPA (`nflverse/pbp`) | **Banked, unused by Build 1.** GCS `NFL/nflverse/pbp/pbp_{2018..2026}.parquet`; also in the local cache (2021–2026). Used only by the shelved trained engine. Derived per-player/team game PBP aggregates at `NFL/derived/` |
| Snap counts / snap share | Banked (`NFL/nflverse/snap_counts/`). Build 1 uses snaps only for played/DNP and injury missing-snaps; snap **share** is never a form feature |
| Target share / air-yards share / WOPR | Source data banked (nflverse `player_stats` carries the columns; FTN charting banked 2022–2026). Computed only inside the shelved `nfl/features/props_features.py`; never in Build 1 |
| QB status | Partial. Schedules carry QB ids/names (unused). Injury QB features exist for 4 prop families but the timestamped injury feed is dead for 2025–2026 (nflverse `date_modified` dropped). No forward timestamped NFL injury capture exists |
| Weather (roof/temp/wind) | Sitting in the schedules file Build 1 already loads; never read. `nfl/data/weather.py` computes forecasts at decision time and banks nothing. No historical forecast bank (observed post-game temp/wind would leak if used naively) |
| Opponent defense / defense-vs-position | Computable from banked PBP and `team_stats`; implemented only in the shelved engine |
| Game context (spread, team total) | In schedules (`spread_line`, `total_line`), unused by Build 1; the served engine's NFL calibration uses an implied-team-total term for a few stats |
| Depth charts | Banked (`NFL/nflverse/depth_charts/`), deliberately unused (2025 format break); snap share carries most of the same signal |

### NBA props (rebounds focus)
| Source a real model needs | Status |
|---|---|
| Box scores (form, minutes) | Banked (hoopR) and **used** — the one fundamental layer Build 1 actually has |
| Play-by-play (rebound chances, on/off) | **Banked, unused.** GCS `NBA/hoopr/pbp/` (2002 → current). Build 1 never opens it |
| Pace (team possessions) | Computable from banked `NBA/team_boxscores_master.csv` / hoopR team box scores; never a feature in any November model |
| Opponent rebound rates / matchup | Not built for NBA anywhere in Build 1 (opponent context exists only for NHL SOG/assists) |
| Minutes / rotation projection | Only trailing minutes + injury-report teammate missing minutes (used). GCS `NBA/minutes_restriction/` exists and is unused by Build 1. No starting-lineup feature |
| Shot charts / tracking (rebound chances, contested %) | Banked (`NBA/shots/`, `NBA/tracking/` season aggregates; rebound-chance tables incomplete after 2023 per the outside-data inventory). Never used |
| Injuries | The one contextual layer done right: official NBA reports, strictly as-of the open (the original Phase 1 leak was in the join rule, since fixed and re-run clean) |

Never collected anywhere: a timestamped forward NFL injury feed (the known bottleneck),
historical weather **forecasts** (only post-game observed values exist), and NBA
lineup/starting-five history as a model input.

## 4. Scoped build: the fundamental layer for NBA rebounds

Why this family: it is the only survivor, it is in a live paper shadow until Dec 12, and
every input it needs is already banked. Zero new data collection.

**Data (all on disk/GCS today):** hoopR player + team box scores (in use); hoopR
play-by-play (banked, unused) for rebound opportunities; official NBA injury reports
(in use); `NBA/minutes_restriction/` (banked, unused).

**Code (one new feature module beside `build_nba_pit_features`, same as-of discipline):**
1. Rebound-chance rate: from PBP, missed shots (FG + last FT) occurring while the player
   is on the floor → chances per minute, L10/L20, split offensive/defensive.
2. Chance share and competition: player's share of team chances; frontcourt teammates'
   combined share; redistribution term when a high-share frontcourt teammate is Out
   (extends today's minutes-weighted `team_missing_min_l10` to chance-weighted).
3. Matchup/pace block: game pace projection (both teams' trailing possessions per 48),
   opponent offensive-rebound % and defensive-rebound % allowed, opponent missed-shot
   volume (chances created).
4. Minutes projection: trailing starts + L5/L20 minutes + restriction flags, replacing
   the raw minutes ratio.
5. Target change (the substantive one): fit an outcome model — projected chances ×
   conversion rate → stat distribution → P(over the line) — and grade it through the
   **same** bet-rule CLV gates (realized EV-at-close governs, per RUL-20261128). Run it
   first as a conjunction/blend candidate against the frozen STACK+E shadow, not as a
   replacement, so the Dec 12 read stays clean.

**What it would prove either way:** if chance-based features cannot beat the
calibration-only control on Fold 2, the rebounds edge really is market microstructure
(stale opens), and the program should say so. If they do beat it, the family gains its
first signal that is not the market talking about itself.

**NFL alternative, one paragraph:** a QB-driven game-line model needs less new plumbing
than it looks — team EPA/success-rate form from banked PBP, a QB-change indicator from
schedules QB ids joined to a forward injury capture (the one genuinely missing feed),
rest features that already exist in `nfl/game/pbp_features.py`, and a forecast-weather
join from `nfl/data/weather.py`. The honest caveat: the repo's EPA-rich prop engine
already failed its vs-market benchmark once, so this build starts as a benchmark
exercise against the close, not as a presumed improvement.
