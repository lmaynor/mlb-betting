# NHL early-market logger — build-ready spec (Workstream C, Nov 11, 2026)

Source of authority: Argon game-lines directions, Direction 2
(`~/workspace/beezy/profitability/argon-gamelines-directions-2026-11-10.md` and the
VERBATIM file beside it). Repo verification against `mlb-betting-fix` at main
`3429be50` (post #209/#210) and live GCS / Scheduler state on Nov 11, 2026.
SPEC ONLY. No code was changed, nothing deployed, no PR opened.

---

## 1. Feasibility verdict (read this first)

**The logger is buildable now, from components that already exist, at zero
incremental ParlayAPI credits. It is FORWARD-ONLY as a judgment instrument.
Historical data can estimate its qualifying rate and give a prior, but cannot
substitute for the forward sample, because the pre-registered unit is a
timestamped pick with a frozen early quote and a goalie status, and no such
pick log exists for game lines today.**

Three sub-verdicts:

1. **Historical open-to-close pairs: partially reconstructable, in two stores.**
   - BettingPros banked history, 2021-01-13 to 2026-11-04
     (`gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/{moneyline,spread,total}/{day}.parquet`,
     543,371 rows): each book's LAST quote (a closing proxy; median last change
     42 min pre-drop) plus ONE opening quote per side from ONE book. Same-book
     open-to-close pairing is already implemented
     (`nhl/game/market_eval.py::same_book_clv`, `opening_pairs`). This is the
     dataset the +0.88% / +0.51% / +0.56% CLV-vs-blind numbers came from.
     It cannot reproduce Argon's ">=4 opening books" condition: there are no
     per-book opens in it.
   - OddsAccum ParlayAPI snapshots, Oct 15, 2026 to present
     (`OddsAccum/icehockey_nhl/raw/{ET date}/game_lines_{HHMM}.json`, 6 runs/day):
     full multi-book quotes (~10 books/event, per-book `last_update`) at
     01:00, 03:35, 12:35, 17:35, 21:35, 22:35 UTC. Earliest-banked vs
     last-pre-drop snapshot per event gives a true multi-book early-to-close
     pair, for ~4 weeks (~200 games) so far. Enough for a pilot and an
     accrual-rate estimate, not for the judgment.
2. **First possible judgment date: Jan 15, 2027 binds first, at small n.**
   Argon's test reads "n=200 settled picks OR Jan 15, 2027." NHL runs ~48
   games/week. From a Dec 1, 2026 logger start, ~320 games are played by
   Jan 15. The qualifying fraction (>=6h pre-drop, >=2.5% EV outlier,
   calibrated-lean agreement) is unmeasured; scenarios:

   | Qualifying rate | Picks by Jan 15, 2027 | n=200 reached |
   |---|---|---|
   | 5% of games | ~16 | not in 2026-27 (needs ~83 weeks) |
   | 10% | ~32 | not in 2026-27 (needs ~42 weeks) |
   | 20% | ~64 | ~late Apr 2027 (playoffs) |

   So under every plausible rate the Jan 15 date fires first with n roughly
   15-65, and n=200 lands April 2027 at the very earliest, more likely in
   2027-28. At n=30, a true +1.5% mean CLV with typical per-pick dispersion
   will rarely produce t >= 2.5. The Jan 15 read should therefore be treated
   as a checkpoint, and the promotable/killable judgment taken at n=200,
   unless Luc ratifies a different reading of the test (see Ambiguity A4 and
   the power note in §7). This is the single most important flag in this spec.
3. **The one historical number Argon listed as missing CAN be approximated
   before building** (Step 0 in §5): the conditional opening ROI restricted to
   outlier early quotes, computed on the BettingPros history plus the
   OddsAccum pilot window. It will not match the live gate exactly (see §3.3),
   so it informs the expected qualifying rate and the prior, nothing more.

---

## 2. Argon's Direction 2, extracted as an implementable checklist

Verbatim substance (gamelines VERBATIM, Direction 2 + its success test):

- [ ] **S1. Team code.** "Patch the ARI team-code mapping gap in the NHL game
  replay so all ~301 historical Coyotes games price cleanly." (§3.4: this is a
  replay fix; it is NOT on the forward logger's critical path.)
- [ ] **S2. Calibration.** "Fit out-of-sample temperature scaling on dev
  seasons to reduce NHL model ECE from the 0.054-0.083 range down to the
  market's ~0.012 level." (§4.3 gives the method.)
- [ ] **S3. Goalie feed.** "Wire a free pre-game starting goalie confirmation
  check into the NHL game runner before morning projections publish."
  (§3.5: already wired for the daily runner via RotoWire; the logger must
  record the status on each pick.)
- [ ] **S4. Shadow logger.** "Log zero-stake timestamped paper picks at least
  6 hours pre-puck-drop when a book or exchange opener has >=2.5% EV over
  >=4 opening books and agrees with the calibrated model lean."
- [ ] **S5. Close capture.** "Record the exact target book's closing price and
  the de-vigged multi-book closing consensus 15 minutes before puck drop on
  every logged row."
- [ ] **Judgment (pre-registered).** "Judge at n=200 settled early-window NHL
  paper picks or January 15, 2027; promote to live only if mean same-book
  price CLV is >= +1.5% (t >= 2.5) and realized ROI at logged opening prices
  exceeds +1.0%, otherwise kill the NHL game engine permanently."
- [ ] **Missing number (pre-work).** "Compute historical 2021-2026 NHL
  opening-line ROI restricted to early quotes where a soft book or exchange
  also beat the concurrent multi-book opener by at least 2.0% EV."

Context numbers the design must respect: closing-line record is dead
(all 21 season x market cells negative; ML LL gain -0.0284 z -8.6, puck line
-0.0315 z -10.0, total -0.0178 z -6.9, n ~6,394-6,740 per market, 2021-22 to
2025-26); the opening lead is CLV vs blind control +0.88% ML (z +10.7),
+0.51% puck line (z +6.6), +0.56% total (z +7.8) with unconditional opening
ROI still -1.6% to -3.5%. The logger exists to test whether conditioning on
an early outlier plus the calibrated lean converts that movement signal into
>= +1.5% CLV and > +1.0% ROI. Nothing else about NHL game lines is alive.

### Ambiguities in Argon's text (flagged, with the reading this spec adopts)

- **A1. Two EV thresholds.** The missing-number backtest uses >=2.0% EV; the
  live logger gate uses >=2.5% EV. Adopted: 2.0% for the historical estimate
  only, 2.5% live. If the difference was unintentional, Luc should say so
  before the build, because the live gate sets the accrual rate.
- **A2. What "opener" means in live banking.** Argon wrote "a book or
  exchange opener." Our live store does not contain any book's first post;
  it contains snapshots from 01:00 UTC on game day (earliest is ~18h pre-drop
  for an evening game, but the market may have opened days earlier).
  Adopted: "opener" is operationalized as the target book's quote in the
  snapshot the pick is logged from, where the pick is logged in the window
  [drop - 36h, drop - 6h] and frozen. The word in the stored schema is
  `early_*`, not `open_*`, to keep the distinction honest. The BettingPros
  historical "open" is a genuine first post; the two are not the same object
  and the pilot must not conflate them.
- **A3. EV against what.** ">=2.5% EV over >=4 opening books" is read as:
  the target quote's implied EV against the de-vigged early consensus of
  >=4 books (target book excluded from its own consensus) is >= +2.5%, AND
  the calibrated model probability is on the same side of the consensus as
  the target quote ("agrees with the calibrated lean"). The model-side EV
  (calibrated p x target decimal - 1) is stored on the row but is not the
  gate. Alternative reading (gate on model EV) would change the accrual rate
  materially; flagged for Luc.
- **A4. Pooled or per-market judgment.** The success table lists one CLV and
  one ROI figure for "early paper picks," read here as POOLED across ML,
  puck line, and total, with per-market figures reported alongside. If any
  single market is to be promotable on its own, that needs its own n and its
  own test; not in Argon's text.
- **A5. Same-book close when the target stops quoting.** If the target book
  has no quote in the close capture (book pulled the market), the row cannot
  produce same-book CLV. Adopted: row is settled for ROI, excluded from CLV,
  counted in a `clv_missing` tally that the judgment report prints. A
  `clv_missing` share above ~20% invalidates the CLV leg of the test and
  must be surfaced, not silently dropped.
- **A6. Goalie strictness.** Game-lines Step 3 says "a free pre-game
  starting goalie confirmation check" (one source). The data-methods pack
  (D2, for saves officials) imposes a stricter dual rule: RotoWire Confirmed
  AND ESPN not scratched. No ESPN NHL availability fetcher exists in the repo
  today. Adopted for the logger: record RotoWire status (Confirmed /
  Expected / none) for both starters at log time and again at the close
  capture; do NOT gate picks on it in v1 (the forward test is about price
  movement; goalie status is a covariate the judgment can split on). If Luc
  wants the dual-source gate, the ESPN fetcher is a separate build (it is
  already owed to the saves workstream).
- **A7. Temperature-scaling cadence.** Argon says fit on dev seasons,
  out-of-sample. Adopted: fit once pre-launch on 2021-22 to 2023-24 harness
  events, validate on 2024-25 + 2025-26, freeze the three per-market
  temperatures for the logger's first judgment period. No in-period refits;
  a refit restarts the pre-registration.
- **A8. Scope of "kill the NHL game engine."** If the test fails, Argon's
  consequence is killing the engine permanently. Whether that also retires
  the daily board rows (`nhl/game/run_daily.py` output feeding
  `EVSweep/nhl_games/`) is a product decision for Luc at judgment time, not
  something the logger build decides.

---

## 3. Data availability, verified

### 3.1 What is banked today, and where

Bucket for everything below: `concrete-crow-445205-m4-mlb-data`
(project `concrete-crow-445205-m4`, us-central1).

| Store | Contents | Span / cadence | Role for the logger |
|---|---|---|---|
| `Odds/bettingpros_nhl_games/{moneyline,spread,total}/{day}.parquet` | Per (event, market, side, book, line): last quote + `updated` stamp; `is_open` rows = one opening quote per side. Columns include `book_kind`, `is_main`, `scheduled`, `season_type`. | 2021-01-13 to 2026-11-04; one-off crawl, NOT a job ("Coverage after 2026-11-04 is not banked" per the harness doc). Top-up = re-run `python -m mlb_core.odds.bettingpros_games --sport NHL` (~6 s/day of crawl). | Historical pairs; Step 0 estimate; authoritative close cross-check (close = last quote <= +10 min after drop, `close_quotes`). |
| `OddsAccum/icehockey_nhl/raw/{ET date}/game_lines_{HHMM}.json` + flattened `OddsAccum/icehockey_nhl/{ET date}/game_lines_{HHMM}.csv` | Full ParlayAPI slate per run: per event ~10 bookmakers with h2h/spreads/totals outcomes (price, point) and per-book `last_update`. Flattened CSV columns: event_id, commence_time, event_date, home_team, away_team, book, market, outcome, price, point. | Oct 15, 2026 to present; 6 scheduled runs/day at 01:00, 03:35, 12:35, 17:35, 21:35, 22:35 UTC (job `odds-bank-nhl-game-lines`, schedulers ENABLED, verified live Nov 11). Cost: 3 credits/run (1 per market, whole slate). | The logger's live early quotes AND its primary close capture (last snapshot strictly before drop). |
| `EVSweep/nhl_games/predictions_latest.json` + `EVSweep/nhl_games/archive/{date}.json` | The daily engine payload (see §3.2). Archive is one file per ET date, overwritten by later same-day runs. | Written by `nhl/game/run_daily.py`, invoked from `ev/daily_projections.py::_run_game_models` inside the `daily-projections` job (every 30 min, :25/:55 CT). | Source of the engine lean at log time. The archive is NOT a pick log and cannot be backfilled into one (single daily snapshot, timing varies). |
| `NHL/lineups/rotowire/{ET day}.json` (archive) + `EVSweep/nhl_games/confirmed_goalies.json` (cache) | RotoWire confirmed starters by team, archived per ET day (last pre-game state of the day). | Job `nhl-lineups-refresh`, every 30 min :15/:45, 09:00-19:45 ET. Free; one request per run; consent-gated deploy flag. | The Step 3 goalie check (see §3.5). |
| `NHL/{games,team_boxscores,goalie_boxscores}_master.csv` | Schedule + results + box masters the engine replays from. | Nightly `nhl-refresh-data` (12:30 UTC). | Engine inputs; settlement results (final score incl. OT/SO, goals ex-SO for totals). |

### 3.2 The engine lean: still produced post #209/#210, fields verified

Producer chain, unchanged by #209 (score gate) and #210 (signal allowlists),
which touched the props card path, not the game engine:
`daily-projections` job -> `ev/daily_projections.py::_run_game_models("nhl")`
-> `nhl/game/run_daily.py::run_nhl_game_predictions` ->
Kalman ratings (`nhl/game/kalman_ratings.py`) + FeatureStore +
GoalieTracker (GSAx) -> `DistributionalNHLMatrixEngine`
(`nhl/game/matrix_pricer.py`, Dixon-Coles / ENG score matrix).
Odds input: `nba/game/odds_feed.py::read_banked_game_lines("icehockey_nhl")`,
i.e. the latest OddsAccum game_lines snapshot (refuses snapshots older than
its max-age bound). Confirmed goalies: `cached_confirmed_goalies` from the
RotoWire cache is already consumed here, fail-open.

Per-market row fields the logger consumes (from `run_daily` board rows):
`game_key` (`nhl:{date}:{away}@{home}`), `system` (NHL_ML / NHL_SPREAD /
NHL_TOTAL), `side`, `line`, `p_model`, `p_fair` (de-vigged multi-book
consensus at the snapshot the runner read), `p_blended`, `best_odds`,
`best_book`, `n_books`, `model_edge`, `market_ev`, `push_prob`, `commence`.
Per-game fields: `lambda_h`, `lambda_a`, `exp_total`, `home_goalie`,
`away_goalie`, `home_goalie_confirmed`, `away_goalie_confirmed`.
Payload-level: `ts` (run time), `odds_meta` (snapshot identity/age),
`engine_version` (currently `2026-11-01.1`).

The logger's lean per (game, market, side) = sign and size of
`p_model - p_fair_early`, replaced by the calibrated probability (§4.3)
before any gating. Note the runner prices against the LATEST snapshot, so at
the moment of logging, `p_fair` is the early consensus of that snapshot;
the logger must also store the snapshot's raw key (`date` + `hhmm`) so the
exact quotes behind `p_fair` are recoverable.

### 3.3 Can open-to-close pairs be reconstructed for past games?

- **2021-2026 (BettingPros): yes, in the harness's restricted sense.**
  Same-book, same-line pairs: the opening book's first post vs that book's
  last pre-drop quote. Already computed by `market_eval.same_book_clv`.
  Restrictions: one opening book per event (not >=4 books); close is a
  last-quote proxy (median stamp 42 min pre-drop, 7.1% of quotes stamped
  >1 day pre-drop because the line never moved); condition "same line at
  open and close" drops line-moved games.
- **Oct 15, 2026 onward (OddsAccum): yes, in the logger's sense.**
  Earliest banked snapshot vs last pre-drop snapshot, per book, multi-book
  consensus at both ends. Caveat: "earliest banked" is not the market open
  (A2). ~200 games by Nov 11; grows ~48/week.
- **Before Oct 2026 in the logger's sense: no.** No multi-book early quotes
  exist. Any historical version of the >=4-book gate is an approximation
  (Step 0 uses the BettingPros open as the target quote and the closing
  consensus as a stand-in reference; it must be labelled as such).

### 3.4 The ARI gap, concretely

Three distinct holes, often conflated:

1. **Engine code (the one Argon means).** `nhl/config.py::TEAMS` lists the
   32 current teams with UTA and no ARI. `KalmanTeamTracker._init_teams`
   builds state only for those 32, so `predict_game` raises
   `Unknown team code` on any Arizona Coyotes game (franchise spelled ARI
   through 2024-04), `market_eval.replay` catches the ValueError and skips
   the game, and `update_game` silently skips it too: 301 Coyotes games that
   had a market went unpriced in the harness, and ~82 games/season of rating
   information for their opponents was dropped. The dated canonicalization
   already exists (`nhl/props/history.py::canon_team`: ARI before
   2024-07-01, UTA after). Patch shape: add ARI as a 33rd historical team
   state (seeded at the league prior), and decide franchise continuity at
   the 2024-07-01 switch: either UTA starts fresh (simplest; the
   `--ari-as-uta` sensitivity run showed the closing-line verdict is
   unchanged either way) or UTA's state is seeded from ARI's final state
   (franchise-correct). Note `tests/test_nhl_data.py::test_team_table_matches_standings`
   pins TEAMS to the current 32-team standings, so ARI must be added as a
   historical alias outside that table or the test must be taught the
   exception. This is a production-pricing change and needs its own PR,
   exactly as the harness doc already says.
2. **Provider data.** BettingPros' offers for Coyotes games carry only the
   opponent's selection: no ARI side, hence no moneyline or puck-line pair
   for ~300 games no matter what the engine does (totals are complete).
   Patching hole 1 therefore mostly restores totals rows and opponent rating
   updates in the replay; it does not restore ML/puck n for ARI games.
3. **Forward logger: unaffected.** There is no ARI team in the 2026-27
   league; UTA is in TEAMS and prices today. S1 is pre-work for the Step 0
   historical estimate's cleanliness, not a logger blocker, and the build
   order in §5 reflects that.

### 3.5 Goalie check: what exists

RotoWire is already the free, wired source: `nhl/data/rotowire_lineups.py`
fetches the one lineups page per refresh (30-min job), keeps only goalies
marked "Confirmed," writes the cache the game runner reads and a per-day
archive (`NHL/lineups/rotowire/`). The daily runner already prices with the
confirmed starter when present and records `*_goalie_confirmed` per game.
For the logger, S3 is therefore a RECORDING requirement, not a new feed:
store both starters' names + confirmation status at log time, and re-read
the cache at close capture to store the final pre-game status (a starter
confirmed at log time can be scratched; the judgment may want the split).
The stricter dual-source rule (RotoWire Confirmed AND ESPN not scratched)
belongs to the saves directions; no ESPN NHL fetcher exists yet (A6).

### 3.6 Snapshot timing vs the T-15 close requirement

Argon's S5 says capture the close "15 minutes before puck drop." The
existing game-lines cadence does not land at T-15: for a 19:00 ET drop
(00:00 UTC), banked snapshots fall at 12:35 ET (T-6.4h), 16:35 ET (T-2.4h)
and 17:35 ET (T-1.4h); the next is after the drop. For a 22:00 ET drop,
the last pre-drop snapshot is 20:00 ET (T-2h). Consequences and options:

- **Adopted (v1):** close capture = the last OddsAccum snapshot strictly
  before the drop, with `close_age_min` stored on the row. Expected age
  ~85-145 min for evening games. This matches the repo's existing
  closing-snapshot pattern (`nba/props/forward.py::closing_snapshot`,
  generalized from kind=props to kind=game_lines) and costs nothing.
- **Optional tightening:** add two accumulator runs/day at ~23:42 UTC and
  ~02:42 UTC (+6 credits/day, ~+180/month) to bring east-coast drops to
  T-15-45 and west-coast drops to ~T-18. Same job, two more schedulers.
  Decide before launch; changing cadence mid-period changes the close
  definition mid-test.
- **Cross-check (free):** the BettingPros top-up crawl's `close_quotes`
  gives the same target book's last quote with a +10 min grace window
  (median stamp 42 min pre-drop). Store its price as `close_bp_*` when the
  book maps; disagreements between the two closes are a data-quality signal,
  not a judgment input.

The judgment (§7) is defined on the adopted close, whichever option Luc
picks, and the pick must be frozen in the build PR.

---

## 4. Design decisions the build needs (specified here)

### 4.1 Components

Follow the repo's existing shadow-logger template, `nhl/props/paper_track.py`
(snapshot / settle / report subcommands writing JSONL to GCS), rather than
inventing a new shape.

1. **`nhl/game/early_market.py`** (new module) with three subcommands:
   - `log`: one pass over today's + tomorrow's slate. For each game not yet
     logged, evaluate the gate (§4.2) against the CURRENT
     `EVSweep/nhl_games/predictions_latest.json` payload and the OddsAccum
     snapshot that payload was priced from (`odds_meta`). Append qualifying
     picks to `NHL/early_market/picks/{ET date}.jsonl`. Idempotent per
     (game, market): a game-market is logged at most once, at its FIRST
     qualifying pass inside the window.
   - `settle`: daily pass over unsettled picks whose games are final.
     Attaches the close capture (last pre-drop OddsAccum snapshot; BettingPros
     cross-check), the result from the games master, ROI, and CLV inputs.
     Writes `NHL/early_market/settled/{ET date}.jsonl` (one row per pick,
     complete).
   - `report [--through YYYY-MM-DD]`: aggregates all settled rows and prints
     the judgment table (§7) plus coverage tallies (picks/day, per market,
     `clv_missing` share, close-age distribution, goalie-confirmation split).
2. **Cloud Run job `nhl-early-market-log`**: runs `log` every 30 min,
   offset from the daily-projections job (e.g. :10/:40 CT, mirroring the
   nhl-paper-snapshot cadence), on the feeds image. Reads GCS only.
   A second job (or the same job with `settle`) runs `settle` + `report`
   once daily at ~12:00 UTC, after `nhl-refresh-data` (12:30 UTC masters;
   settle should run after it, so ~13:00 UTC) — settle needs final scores,
   which the nightly refresh banks.
3. **Temperature artifact**: `NHL/game_calibration/temperature_v1.json` in
   GCS (per-market T, fit window, validation ECEs), written once by the
   offline fit (§4.3) and read by `log`. Versioned; the version is stored
   on every pick row.
4. **No changes** to `run_daily.py`, the accumulator fleet, or the daily
   card. The logger is read-only against all of them. The ARI patch (S1) is
   a separate PR and does not gate this build.

### 4.2 The gate (per game, market, side), evaluated at each `log` pass

A pick is logged when ALL of the following hold, using the snapshot the
current predictions payload was priced from:

1. `commence - now` is in [6h, 36h]. (Before 36h the game is usually not in
   the banked slate yet; after 6h the Argon window closes.)
2. The snapshot carries >=4 books quoting BOTH sides of the market at one
   line (modal line for puck line / total). De-vigged consensus fair
   `p_fair_early` = median across those books of each book's proportionally
   de-vigged probability, target book excluded.
3. There is a target book (real book or exchange present in the snapshot;
   no Consensus pseudo-book, no DFS) whose price for one side implies
   EV vs the consensus: `p_fair_early * dec_target - 1 >= 0.025`.
   If several books qualify on the same side, take the best price (that is
   the executable outlier); if both sides qualify (near-impossible after
   de-vig), take the larger EV.
4. The calibrated model probability (§4.3) agrees: it sits on the same side
   of `p_fair_early` as the target quote, i.e.
   `sign(p_cal - p_fair_early) == sign(p_target_implied_gap)` where the gap
   is the side the outlier prices generously. (Equivalently: the model does
   not think the outlier is generous because the consensus is right and the
   model is wrong in the opposite direction.)
5. The game has confirmed-goalie data recorded either way (status may be
   "unconfirmed"; A6: recorded, not gated).

One pick per (game, market): if ML, puck line, and total all qualify, all
three are logged (they are separate rows in the judgment pool, per A4).

### 4.3 Temperature scaling (S2), method

- Data: the harness events tables. Re-run
  `python -m nhl.game.market_eval --save-events <dir>` (optionally
  `--ari-as-uta` for the fit only, to include ARI totals) to get per-game
  `p_model`, `p_mkt`, `y` per market for 2021-22..2025-26.
- Fit: per market, a single temperature T > 0 applied on the logit scale,
  `p_cal = sigmoid(logit(p_model) / T)`, chosen to minimize log loss on the
  DEV seasons 2021-22..2023-24 (1-D search over T in [0.5, 5.0], e.g.
  scipy `minimize_scalar`). T > 1 expected (the engine is overconfident).
- Validate: report ECE (10-bin, `mlb_core/eval/market_scoring.ece`) and log
  loss of `p_cal` on the held-out seasons 2024-25 + 2025-26, dev-fit T
  frozen. Success is directional (ECE from 0.054-0.083 toward ~0.012);
  Argon sets no hard ECE threshold for this direction, so the report prints
  the numbers and the logger uses `p_cal` for the agreement test only.
  `p_cal` is NOT blended into pricing and does not change any board output.
- Note: `mlb_core/risk/calibration.py` exists but serves the props systems'
  per-system calibrators + edge shrinkage; the game path has no temperature
  scaler today (verified by grep). Build this one inside
  `nhl/game/early_market.py` (fit subcommand) rather than extending the
  props calibrator store.

### 4.4 Storage schema

`NHL/early_market/picks/{ET date}.jsonl`, one row per pick at log time:

```
pick_id            "nhl-early:{game_key}:{system}:{side}"   (idempotency key)
logged_at_utc      ISO ts of the log pass
game_key, game_date_et, commence_utc, home, away
market             moneyline | spread | total
system             NHL_ML | NHL_SPREAD | NHL_TOTAL
side               home | away | over | under
line               modal line at log (null for ML)
target_book        ParlayAPI book key of the outlier book
target_dec_open    decimal price logged (the "opening price" for ROI)
target_odds_open   American price
p_fair_early       de-vigged consensus, target book excluded
n_books_early      books in the consensus (>= 4)
ev_consensus       p_fair_early * target_dec_open - 1   (>= 0.025)
p_model_raw        engine p_model for the side, from the payload
p_cal              temperature-scaled p_model
temp_version       e.g. "temperature_v1"
ev_model           p_cal * target_dec_open - 1
snapshot_key       OddsAccum raw key the payload was priced from
snapshot_age_min   age of that snapshot at log time
hours_to_drop      (commence - logged_at) in hours  (>= 6)
goalie_home, goalie_away            names or null
goalie_home_confirmed, goalie_away_confirmed   bool (RotoWire cache state)
engine_version     payload engine_version
payload_ts         predictions payload ts
```

`NHL/early_market/settled/{ET date}.jsonl`: the pick row plus, appended by
`settle`:

```
close_snapshot_key     last OddsAccum game_lines key strictly before drop
close_age_min          drop - close snapshot time, minutes
target_dec_close       target book's price for the picked side at the same
                       line in the close snapshot (null if absent -> A5)
line_close             modal line at close
p_fair_close           de-vigged consensus at close (same construction)
close_bp_dec           BettingPros close cross-check for the mapped book
                       (null if unmapped / not yet crawled)
goalie_*_confirmed_final   RotoWire archive state for the game day
final_home_goals, final_away_goals        incl. OT/SO (games master)
final_goals_ex_so                          for total settlement
y                      1 if the picked side won, 0 if lost, null if push
                       (integer-line total landing on the line; puck line
                       at +-1.5 cannot push; ML cannot push)
clv_same_book          target_dec_open / target_dec_close - 1
                       (null if target_dec_close null or line moved for
                       spread/total: line_open != line_close)
roi_open               y * target_dec_open - 1   (null on push)
settled_at_utc
```

Line-moved rows for spread/total follow the harness convention: excluded
from same-book CLV (the harness's CLV is defined on identical lines),
retained for ROI at the logged line, and counted in the report.

### 4.5 Data flow, end to end

```
odds-bank-nhl-game-lines (6x/day, existing, 3 cr/run)
        |  OddsAccum snapshots
        v
daily-projections (30 min, existing) -> predictions_latest.json (engine lean)
        |
nhl-early-market-log : log (30 min)  -> picks/{date}.jsonl      [gate §4.2]
        |
        |   (games play; last pre-drop snapshot banks itself)
nhl-early-market-log : settle (daily, after nhl-refresh-data)
        |  close from OddsAccum + BP top-up cross-check + masters results
        v
        settled/{date}.jsonl -> report -> judgment table (§7)
```

No new odds are bought at any step. The only new compute is two small
GCS-read/write jobs.

---

## 5. Build order

- **Step 0 (measurement, ~half a day, no build).** Argon's missing number,
  approximated and labelled: on the BettingPros history, opening ROI
  restricted to opens where the opening book's price beat the >=4-book
  CLOSING consensus by >=2.0% EV (stand-in for the unobservable concurrent
  opening consensus), ML/puck/total, per season; plus the OddsAccum pilot
  (Oct 15 onward) run through the exact §4.2 gate offline against banked
  predictions payloads where available, to estimate the live qualifying
  rate per week. Output: one table + the accrual estimate that replaces
  the scenario table in §1. If the pilot qualifying rate is <2% of games,
  take the rate problem back to Luc before building: n=200 would be a
  multi-season instrument.
- **Step 1.** Temperature fit + validation (§4.3); write
  `temperature_v1.json`. (ARI patch S1 in parallel as its own PR; it only
  affects the fit's ARI totals rows.)
- **Step 2.** `nhl/game/early_market.py` (log / settle / report) + tests
  in the paper_track style: gate arithmetic on a fixture snapshot, 
  idempotent re-log, push handling, line-moved CLV exclusion, A5 tally.
- **Step 3.** Job + scheduler provisioning script in the
  `setup_nhl_trained_jobs.sh` pattern. Decide the §3.6 close option
  (adopted last-snapshot vs +2 accumulator runs) in the same PR.
- **Step 4.** Dry-run week: logger runs, report prints daily, picks are
  labelled DRY_RUN and excluded from the judgment pool. Verify close
  capture completeness (target-book presence rate) before the clock starts.
- **Step 5.** Clock starts on a declared date; from then on the gate, the
  temperature artifact, and the close definition are frozen until judgment.

---

## 6. Cost

- **ParlayAPI credits: 0 incremental** in the adopted design. The logger
  reuses the existing `odds-bank-nhl-game-lines` snapshots (3 credits/run x
  6/day x ~30 days = ~540 credits/month, already inside the
  `icehockey_nhl` accumulator budget of 34,400/month in `nba/config.py`,
  which is dominated by props). Optional §3.6 tightening: +6 credits/day
  (~+180/month), same budget. No new paid source anywhere; BettingPros
  top-up and RotoWire are $0.
- **Compute:** `log` is a GCS read + small JSONL append, seconds per run,
  48 runs/day; `settle`+`report` once daily. Cloud Run job cost is
  negligible (well under $1/month at this size). No GCP-heavy work; the
  temperature fit is a one-off local/harness run (~7 min for market_eval).
- **Pool note:** credits_remaining on the Nov 10 game_lines pointer read
  80,524 of the 100k pool; nothing in this spec pressures the pool.

---

## 7. The judgment, exactly (Jan 15, 2027 checkpoint / n=200)

Population: all settled rows in `NHL/early_market/settled/` with
`logged_at` on or after the declared clock-start date, excluding DRY_RUN
rows. Pushes (y null) excluded from both metrics and counted.

Per row:
- `clv_same_book = target_dec_open / target_dec_close - 1`, computed only
  where `target_dec_close` is present and (for spread/total)
  `line_close == line`; rows failing either are in `clv_missing`.
- `roi_open = y * target_dec_open - 1`.

Statistics (pooled per A4; per-market printed alongside):
- `mean_clv` = mean of `clv_same_book`; t-statistic
  `t = mean_clv / (sd / sqrt(n_clv))`. The harness precedent clusters
  standard errors by game date (`mlb_core/eval/market_scoring.clustered_mean`);
  report BOTH the plain t and the date-clustered t, and take the judgment
  on the clustered one (picks on the same slate share market-wide moves;
  Argon's "t >= 2.5" does not specify, flagged here as A9).
- `mean_roi` = mean of `roi_open` over all settled non-push rows.

**Promote iff `mean_clv >= +0.015` AND `t_clustered >= 2.5` AND
`mean_roi > +0.010`. Otherwise kill the NHL game engine (consequence scope
per A8).**

Power note (from §1): at the Jan 15 checkpoint the expected n is ~15-65,
at which this test can pass only if the true effect is much larger than the
+1.5% threshold. Recommendation, for Luc's ratification, not Argon's text:
at Jan 15, kill early only if `mean_clv <= 0` on n >= 20; otherwise extend
to n=200 (expected Apr 2027 at a 20% qualifying rate, 2027-28 below that)
with the thresholds unchanged. If Luc instead wants Argon's date to bind as
written, the likely outcome is a kill verdict delivered by an underpowered
sample, and the report should say so in those words.

The `report` subcommand prints exactly this table, so the judgment is a
read, not a new analysis: n settled, n_clv, clv_missing share, mean_clv,
t plain, t clustered, mean_roi, per-market breakdown, close-age median,
qualifying picks/week since clock start.

---

## 8. Interactions

- **CLV banker (data-methods D1, props).** The props banker banks T-15
  closing snapshots for PROP markets and persists price-ratio CLV on settled
  prop rows, reallocating 10,000 ParlayAPI credits to a closing-snapshot
  job. Overlaps and how this spec avoids double work:
  1. Same raw store, different kind: props snapshots vs game_lines
     snapshots are separate accumulator kinds with separate budgets lines
     in the same NHL budget (34,400). The logger spends nothing from the
     props allocation.
  2. Same selection logic: "last banked snapshot strictly before start" is
     already implemented for props in `nba/props/forward.py::closing_snapshot`;
     the logger generalizes it to kind=game_lines rather than writing a
     second implementation. If D1 builds its unified closing table first,
     the logger's settle step should WRITE its close rows into that table's
     schema (keyed by event + commence time) instead of keeping a private
     copy; the settled JSONL remains the judgment artifact either way.
  3. Same T-15 grain problem: props snapshots land at :30 cadence
     (00:30..22:30 UTC), so the props banker's "T-15" is also really
     "last before start" unless its new job adds timed runs. If that job
     adds NHL timed runs, coordinate the times so one run serves both
     kinds where the slate overlaps (a game_lines run and a props run are
     different API calls; no credit sharing, only schedule coordination).
  4. Definitions must match: price-ratio CLV here is
     `dec_open / dec_close_same_book - 1`, the harness's definition. The
     props banker's CLV is entry-vs-close on prop rows. Keep the two
     series in separate tables/namespaces (`NHL/early_market/` vs the
     props closing table); do not pool them in any report.
- **Daily Play / Official Card.** None. The logger never emits plays, has
  `validated: false` semantics throughout, and reads the predictions
  payload read-only. NHL game rows on the board stay UNVALIDATED-labelled
  regardless of logger results until a promotion judgment.
- **Saves workstream (data-methods D2).** Shares the RotoWire cache and the
  (unbuilt) ESPN availability fetcher if Luc orders the dual-source gate
  (A6). No other coupling; the saves regime/centering work is props-side.
- **Novig shadow / exchanges.** If the target book on a pick is an exchange
  quoted in the ParlayAPI slate, "same-book close" is that exchange's last
  pre-drop quote in the snapshots. No Novig-specific plumbing is needed or
  added.

---

## 9. Open questions for Luc (blocking, in order)

1. §1 / §7: Jan 15 as a hard kill date on n~15-65, or checkpoint with the
   n=200 judgment as the binding one? (Argon's text says "or"; the power
   math says the date fires first and underpowered.)
2. A1/A3: confirm 2.5% live gate, consensus-EV definition, model agreement
   as specified.
3. §3.6: last-snapshot close (free, T-85-145) or +2 accumulator runs/day
   (~180 credits/month) for a T-15-45 close?
4. A6: RotoWire-only goalie recording (v1 as specced) or build the ESPN
   dual-source check first?
5. Step 0 go/no-go: if the pilot qualifying rate is under ~2% of games,
   build anyway (multi-season instrument) or shelve until a wider gate is
   argued to Argon?
