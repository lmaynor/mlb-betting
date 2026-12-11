## Gemini prompt (copy-ready)

You are Gemini Argon, technical architect and final decider for the beezy.fyi stack. This is a DIRECTION consult, not a code review. You have no GitHub access; the complete evidence is in this packet: a session brief with the standing premises, the full soccer validation report of Nov 10, 2026, and the complete headline backtest statistics. Decide from this record.

The question: what should beezy DO with its soccer vertical, given that its Dixon-Coles engine (EPL + UCL, match markets priced off free data: Understat xG, ClubElo, football-data.co.uk) has now been measured against the Pinnacle close over five EPL seasons and lost on every headline metric?

Return explicit, numbered DIRECTIONS. For each direction give: (1) the action in one of these forms: KEEP (continue as is), PARK (stop active work, leave running, revisit on a named trigger), KILL (remove or stop serving), RETARGET (point the same machinery at a different market or use); (2) the rationale, tied to specific numbers in this packet; (3) a pre-registered success test: the exact measurement, threshold, and sample that would prove the direction right or wrong, stated before any work begins.

You must take an explicit position on each of these; "more research needed" without a measurement spec does not count as a position:

(a) The core market: does the Dixon-Coles engine have any plausible path against the Pinnacle close in EPL 1X2, or is that market dead for us? If a path exists, name the specific model change and the walk-forward result it must produce. If it is dead, say what that implies for UCL, which has no backtest corpus of its own.
(b) Softer soccer targets: are there soccer markets worth measuring instead, inside the data we already have or free data we already touch? Candidates named in the brief include totals niches beyond the 2.5 headline, Kalshi TIE contracts (the three-way structure exists and every sampled EPL event carries one), and lower-attention leagues the free fit data already covers (the fit runs on all Big-5 domestic leagues, only EPL is backtested). Rank any you endorse and give each its pre-registered test; kill the ones you do not endorse, with reasons.
(c) The Reep register coverage bug (396 of 1,900 backtest rows skipped on unresolved promoted-club names): is fixing it worth anything if your market verdict in (a) is negative? Answer for both branches: worth it because some direction above needs the coverage, or not worth it because no surviving direction consumes it.
(d) The validated flag: state the exact evidence that would ever justify flipping soccer rows from validated: false to true (metric, threshold, sample, market), or state that under your directions the flag should never flip and the vertical should present as permanently unvalidated or be removed.

Close with one line: RECOMMENDED FIRST MOVE, naming the single direction we execute first.

Do not hedge across contradictory directions. Luc's mandate, stated in the brief, is occasional edges in soft markets; a verdict that soccer earns nothing and should be parked or killed is an acceptable and useful answer if the numbers say so.

# Argon Direction Consult: the soccer vertical after a failed validation

Prepared Nov 10, 2026 for Luc's Argon High session. Self-contained packet: prompt first, session brief, the full validation report, then the complete headline backtest statistics.

## Session brief: standing premises (do not relitigate these)

- The mandate (Luc, Nov 10, 2026): beezy does NOT need a playable line for everything. The model goal is an OCCASIONAL edge in SOFT markets. Selectivity beats coverage; a surface with no edge is a surface we pass on, and zero plays on a no-edge day is the system working. Soccer does not need to justify existing by producing plays.
- The soft-market frame: the one proven edge in the whole portfolio so far is NHL goalie saves, a low-attention side market priced lazily. EPL 1X2 against the Pinnacle close is, by the same frame, the hardest market in the portfolio: Pinnacle's close is the sharpest public price in soccer. Judge soccer directions by whether they move TOWARD softness, not by whether they rescue the current engine.
- Budget rule (Luc, Nov 10, 2026): reallocate what beezy already spends, probably no new paid data sources, free data first. Soccer currently costs $0 in data (Understat, ClubElo, football-data.co.uk are free; ParlayAPI is already paid for other sports and supplies live soccer odds only, no model-fit data). Any direction requiring paid soccer data starts with a strike against it.
- The Reep register coverage bug is known and is NOT the question: 396 of 1,900 EPL backtest rows (2021-2025) were skipped because promoted clubs' names did not resolve in the identity register. It is fixable separately, and the validation report states it would not change the sign of any headline metric. Question (c) in the prompt asks only whether any surviving direction makes it worth fixing.
- Current live state: soccer rows are served on the site's game-lines surface stamped validated: false; the engine prices EPL and UCL match markets (1X2, totals ladder, BTTS, handicaps) from one 11x11 Dixon-Coles matrix; Kalshi soccer legs are constructed from the same fair prices (the adapter's Kalshi spread is disabled, margin grammar unverified). The Nov 10 odds probe confirmed the ParlayAPI feed carries soccer_epl and soccer_uefa_champs_league keys and that Kalshi's EPL game series carries a TIE contract on every sampled event; books-per-market on the live feed is still unmeasured because the probe landed in the FIFA international break (EPL resumes Nov 21, UCL Nov 24-25).
- What has NOT been measured anywhere in this packet, so do not assume it: BTTS against any closing reference (the free corpus carries no BTTS odds), UCL against any reference (no free UCL corpus exists), and any soccer market against a soft book rather than the Pinnacle close.

## Evidence A: soccer validation report, Nov 10, 2026 (in full)

# Soccer validation — PR #173 UNVALIDATED gate, measured Nov 10, 2026

Repo: lmaynor/mlb-betting @ main `3429be50`. Measurement only; no code or flags changed.
Raw artifacts: `probe_soccer_odds_2026-11-10.json` (full probe output), `soccer_backtest_epl_2021-2025.json` (full backtest report) in this directory.

## Verdict (input for the audit)

**Soccer stays UNVALIDATED.** The backtest gate is now measured and it fails: the Dixon-Coles model adds no
measurable information over the Pinnacle close and its edge bets lose money at every entry price tested.

**Single summary number: pooled EPL 1X2 log loss, model 0.9915 vs Pinnacle close 0.9670** (1,269 matches,
2021-22 through 2025-26). The model is worse than the close it would have to beat, and the promotion bar set
in `soccer/game/backtest.py` is CLV-based; measured mean price CLV is **-4.1%**.

The odds-probe gate is only half-answered: the ParlayAPI key and feed are healthy and both soccer league keys
exist on the plan, but the slate was empty at probe time (international break), so live per-market book
coverage is still unmeasured. That half needs a re-probe on a normal matchweek; it no longer blocks on access.

## 1. Data provenance (verified from code, per Luc's correction)

Luc's belief is confirmed by the code, with one nuance: ParlayAPI feeds fixture discovery and the market
reference, never the model fit.

### Model inputs (what the Dixon-Coles ratings are fit on — all free, $0)

| Source | Role in the code |
|---|---|
| **Understat** (understat.com league pages, via `soccer/data/ingest.py`) | Primary fit data for the daily engine: match-level xG (`xg_variant "understat_shot_v1"`), results, and the fixture list for the Big-5 domestic leagues (EPL, La Liga, Bundesliga, Serie A, Ligue 1). The composite observation is 0.70*xG + 0.30*goals where xG exists. Understat has no UCL page; UCL ratings are one pooled fit across the five domestic leagues. |
| **ClubElo** (api.clubelo.com daily CSV) | Ratings prior/anchor for the fit (Elo-derived attack/defense priors), fallback ratings for UCL clubs the domestic sample never covered, and the Elo sanity reference. |
| **football-data.co.uk** (season CSVs, mmz4281) | The backtest corpus and ground truth: results, shots/shots-on-target (the no-xG composite observation path: 0.60*SOT proxy + 0.40*goals), and the Pinnacle opening/closing odds used as the market reference. Not the live daily fit source for EPL (Understat is). |
| **Reep register** (`soccer/data/reep_register.py`, club CSV in storage) | Identity bridge only: maps each provider's club spelling to one canonical code (Kalshi ticker codes). Not a priced input. **Coverage hole:** 396 of 1,900 EPL rows (2021-2025) were skipped because football-data club names did not resolve (promoted clubs such as Ipswich and Southampton are among the unresolved). |

There is no `soccer/data/transform_footballdata.py`; the transform is `ingest.parse_football_data_csv`,
shared by the live pull and the backtest so they cannot drift.

### Odds sources (the market side — separate list)

| Source | Role in the code |
|---|---|
| **ParlayAPI** | The live odds source. Banked slates (`odds-bank-epl-game-lines` / `odds-bank-ucl-game-lines` jobs, keys `soccer_epl` / `soccer_uefa_champs_league`, game_lines snapshots) feed `ev/game_odds_board.py`'s soccer board: the de-vigged 3-way consensus is the market reference for the Elo sanity guard in `soccer/game/run_daily.py`. run_daily also unions the banked ParlayAPI slate with Understat fixtures so any book-posted match gets priced with its real commence_time. ParlayAPI supplies **no** model-fit data. |
| **Kalshi** (public API) | Series exist per league (`kalshi_prefix` in `soccer/config.py`); canonical club codes are Kalshi ticker codes so `ev.kalshi_game_legs` can construct legs. Probe results below. |
| **BestBook** (local crawl) | Checked by the probe: the latest crawl has **no soccer game-lines file** (0 games). BestBook does not currently expose soccer. |
| **football-data.co.uk Pinnacle columns** | Historical closing-line reference for the backtest only (PSCH/PSCD/PSCA, PC>2.5 / PC<2.5), not a live feed. |

## 2. Odds probe — ran live Nov 10, 2026 (~00:47 CT)

Key hunt: no local `.env` exists (only `.env.example`). The key lives in **Secret Manager as `parlay-api-key`**
and is wired into Cloud Run jobs as `PARLAY_API_KEY=parlay-api-key:latest` (see `deploy/setup_parlay_accumulator.sh`,
`deploy/setup_kalshi_rfq_recorder.sh`). It was reachable from this VM via gcloud; the probe ran with it in env
only. The key value was never printed or written anywhere.

Feed health (controls, same run):
- `GET /sports`: 200, **92 sport keys**, including `soccer_epl`, `soccer_uefa_champs_league`, and `soccer_other`.
- Control slate `basketball_nba`: 200, **18 events, 13 books** on the first event. Credits remaining after all
  probe calls: **81,677**. Auth and plan are fine; nothing about the zero below is an access failure.

ParlayAPI soccer coverage — **the timed truth**:
- `soccer_epl`: 200, **0 events**. `soccer_uefa_champs_league`: 200, **0 events**. `soccer_other` props slate: **0 events**.
- Because the slates were empty, books-per-market (3-way h2h / totals / btts) could not be measured: 0 is the
  count of a slate that was not there, not evidence the feed lacks those markets.
- Timing explanation: Nov 10, 2026 sits inside a FIFA international break. EPL has no fixtures until Nov 21
  and the next men's UCL matchday is Nov 24-25; the feed's listing horizon appears shorter than that.
- **Follow-up owed:** re-run `scripts/probe_soccer_odds.py` on a normal matchweek (EPL + UCL both in window)
  to get the real books-per-market numbers. Access is no longer the blocker; scheduling is.

Kalshi (no key needed):
- EPL: 39 series under `KXEPL*`; game series `KXEPLGAME`; 30 open game markets sampled; **all 10 sampled
  events carry a `-TIE` contract** alongside home/away — the three-way structure soccer needs exists.
- UCL: 55 series under `KXUCL*`. The probe's game-series picker landed on `KXUCLWGAME` (women's; the men's
  `KXUCLGAME` also exists in the list). Sampled women's events (Nov 11-12) all carry `-TIE` contracts
  (9 events with a tie contract in the sample).

BestBook: 0 soccer games in the latest crawl; meta reason "no BestBook game-lines file yet".

## 3. Backtest — EPL walk-forward vs Pinnacle close, ran in full on this VM

Sizing: trivially light. Five season CSVs (380 matches each) from football-data.co.uk; one season of
walk-forward (refit per match date, 1,200 Adam iterations per fit) took ~10s; **the full 2021-2025 run took
74 seconds**. No GCP run and no Mac bundle were needed.

Command: `python -m soccer.game.backtest --leagues epl --seasons 2021-2025 --data-dir <csv dir>`
(CSVs named `epl_{2122,2223,2324,2425,2526}.csv`, the ingest cache naming.)

Coverage caveats: 1,900 raw rows -> 1,504 loaded (396 skipped on unresolved club names, see provenance) ->
**1,269 matches scored** (the rest fall in the early <60-match training window or lack Pinnacle closing odds).

### Pooled results (1,269 matches)

| Metric | Model | Pinnacle close |
|---|---|---|
| 1X2 log loss | **0.9915** | **0.9670** |
| 1X2 Brier | 0.5901 | 0.5745 |
| Totals 2.5 log loss (n=1,265) | 0.6817 | 0.6686 |
| Totals 2.5 Brier | 0.2441 | 0.2380 |
| Blend c, home win (t) | -0.047 (-0.29) | — |
| Blend c, over 2.5 (t) | +0.067 (+0.36) | — |

Blend c near zero with |t| < 0.4 on both markets: the model adds **no measurable information** the close lacks.

Edge bets (>3pp model edge over closing fair prob, 1X2 only, flat stake, n=938):
- ROI at Pinnacle **opening** prices: **-9.90%**
- ROI at market **max** prices: **-3.19%**
- Mean price CLV (open entry vs close): **-4.08%**

Notes on what the harness does not produce: there is no at-close ROI (the close is the reference, not an
entry), no totals ROI (totals are scored on Brier/log loss only), and **BTTS cannot be scored from this
corpus** — the pricer emits `p_btts_yes` but football-data.co.uk carries no BTTS odds columns, so no closing
reference exists.

### By season (start year; expanding-window history, same run)

| Season | n | 1X2 LL model | 1X2 LL close | Tot LL model | Tot LL close | Blend c O2.5 (t) | Bets | ROI @ open | ROI @ max | CLV |
|---|---|---|---|---|---|---|---|---|---|---|
| 2021 | 179 | 0.9691 | 0.9315 | 0.6773 | 0.6815 | +0.665 (1.53) | 147 | -17.9% | -11.0% | -4.0% |
| 2022 | 303 | 0.9833 | 0.9590 | 0.6863 | 0.6723 | +0.015 (0.04) | 205 | +2.5% | +8.9% | -3.0% |
| 2023 | 306 | 0.9523 | 0.9253 | 0.6618 | 0.6408 | -0.021 (-0.05) | 237 | -18.0% | -10.7% | -4.9% |
| 2024 | 272 | 1.0455 | 1.0323 | 0.6834 | 0.6800 | +0.130 (0.26) | 206 | -0.4% | +9.5% | -5.1% |
| 2025 | 209 | 1.0095 | 0.9853 | 0.7051 | 0.6773 | -0.213 (-0.51) | 143 | -19.6% | -18.3% | -3.0% |

No season clears the bar either: 1X2 log loss trails the close in all five seasons, CLV is negative in all
five, and the only positive-ROI seasons at max prices (2022, 2024) flip negative at Pinnacle open prices in
2024 and are outweighed by the pooled result. Home-win blend c is negative in four of five seasons.

UCL: no backtest is possible from this corpus (football-data.co.uk publishes no UCL season CSV), as
designed in PR #173. UCL's verdict rides on EPL's, and EPL's fails.

## 4. What would change the verdict

1. Re-probe ParlayAPI on a normal matchweek to finish the odds half (books per market for 3-way h2h, totals,
   btts). Necessary for live operation, not sufficient for validation.
2. A model change that moves pooled 1X2 log loss at or below the close and turns edge-bet CLV positive on a
   fresh walk-forward. On the current numbers there is no near-miss to tune around: the gap is consistent
   across five seasons.
3. Fixing the Reep register gaps (396 skipped rows) would widen coverage; it would not by itself change the
   sign of any headline metric, since the scored 1,269 already include the model's best-covered clubs.

## Evidence B: headline backtest statistics

### Pooled headline stats (from soccer_backtest_epl_2021-2025.json, in full)

Matches scored: 1269 (totals scored on 1265). "validated" flag in the JSON: false.

| Market / metric | Model | Pinnacle close |
|---|---|---|
| 1X2 log loss | 0.9915 | 0.967 |
| 1X2 Brier | 0.5901 | 0.5745 |
| Totals 2.5 log loss | 0.6817 | 0.6686 |
| Totals 2.5 Brier | 0.2441 | 0.238 |

| Blend / edge-bet stat | Value |
|---|---|
| Blend c, home win | -0.047 (t -0.29) |
| Blend c, over 2.5 | 0.067 (t 0.36) |
| Edge bets taken (n) | 938 |
| ROI at Pinnacle open | -9.90% |
| ROI at market max | -3.19% |
| Mean price CLV (open entry vs close) | -4.08% |

The complete raw JSON (it is a summary file, no per-match rows):

```json
{
  "leagues": {
    "epl": {
      "matches_scored": 1269,
      "brier_1x2_model": 0.5901,
      "brier_1x2_pinnacle_close": 0.5745,
      "logloss_1x2_model": 0.9915,
      "logloss_1x2_pinnacle_close": 0.967,
      "totals_matches": 1265,
      "brier_totals25_model": 0.2441,
      "brier_totals25_pinnacle_close": 0.238,
      "logloss_totals25_model": 0.6817,
      "logloss_totals25_pinnacle_close": 0.6686,
      "blend_home_win": {
        "c": -0.047,
        "t": -0.29
      },
      "blend_over25": {
        "c": 0.067,
        "t": 0.36
      },
      "edge_bets": 938,
      "roi_at_pinnacle_open": -0.099,
      "roi_at_market_max": -0.0319,
      "mean_price_clv_open_vs_close": -0.0408
    }
  },
  "validated": false,
  "pooled": {
    "matches_scored": 1269,
    "brier_1x2_model": 0.5901,
    "brier_1x2_pinnacle_close": 0.5745,
    "logloss_1x2_model": 0.9915,
    "logloss_1x2_pinnacle_close": 0.967,
    "totals_matches": 1265,
    "brier_totals25_model": 0.2441,
    "brier_totals25_pinnacle_close": 0.238,
    "logloss_totals25_model": 0.6817,
    "logloss_totals25_pinnacle_close": 0.6686,
    "blend_home_win": {
      "c": -0.047,
      "t": -0.29
    },
    "blend_over25": {
      "c": 0.067,
      "t": 0.36
    },
    "edge_bets": 938,
    "roi_at_pinnacle_open": -0.099,
    "roi_at_market_max": -0.0319,
    "mean_price_clv_open_vs_close": -0.0408
  }
}
```

Per-season and per-market detail beyond this pooled JSON lives in the validation document below (Section 3, by-season table) and is part of the full record.
