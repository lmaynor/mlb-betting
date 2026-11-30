# NHL SOG replication audit and design — 2026-11-11

Workstream A, authorized by Luc Nov 11, 2026. Source claim: qtc8m722n9-dot/nhl-bettings-pipeline,
`data/shots2/report.md` (shots model v2, "M6"). Scratch and run artifacts: `~/workspace/beezy/sog-work/`
(clone, BettingPros downloads, `run_firstpass.py`, `firstpass_matched.csv`). Read-only on production
throughout: no deploys, no job changes, no PRs, no author contact, **0 ParlayAPI credits spent**.

## Verdict: REPLICABLE AFTER BACKFILL (one paid-data decision), with the headline already verified and a first-pass run completed today

Three parts, in order of strength:

1. **Their headline arithmetic verifies exactly.** Recomputed from the repo's own committed
   `data/shots2/lines.csv`: model log loss **0.6806**, Pinnacle at pick time **0.6820**, Pinnacle close
   **0.6823**, n = **16,267** (close subset 15,786). Every digit in the claim reproduces.
2. **A first-pass replication on beezy's banked data ran today** (their frozen model probabilities vs
   our BettingPros multi-book consensus, same 2025-26 test window, n = 16,010 matched props). Result is
   more nuanced than the claim and, on the soft layer, better than their own bet test:
   - Model vs median consensus on log loss: **tie** (0.6816 vs 0.6815). The model does **not** beat the
     multi-book median, even though it beats the single Pinnacle price.
   - Encompassing weight on the model vs consensus: **b = 0.509, 95% CI [0.324, 0.668]** (day-cluster
     bootstrap). The model carries real information the consensus lacks; the consensus carries the rest.
   - Their frozen blend weights transferred onto our consensus (Pinnacle slot replaced by consensus):
     log loss **0.6806**, better than either input alone. A blend refit on Oct–Dec and tested Jan–Apr
     also wins out of sample (0.6811 vs consensus 0.6823, model 0.6820).
   - **Soft layer (the test Luc's doctrine calls for):** at the saves-style gate (model-blended fair vs
     best soft/exchange price, gap 3–12pp), n = 1,653, **ROI +5.1%, 95% CI [+0.2%, +10.0%]**, officials
     rate 10.4% of props. Pure-model gate: n = 4,192, **ROI +4.1%, CI [+1.0%, +7.0%]**. Blind best-price
     betting loses (-3.0% unders / -4.0% overs), so the gate, not the shopping, is doing the work.
     Caveats in section 5; these are best-price, once-daily-snapshot numbers with no CLV, not a promotion.
3. **An exact replication of the Pinnacle comparison is not possible from banked data.** Pinnacle SOG
   history exists nowhere in our stack: BettingPros carries no Pinnacle, ParlayAPI carries no Pinnacle.
   Their lines came from The Odds API historical archive (paid credits). Exact replication is therefore
   a Luc decision (buy historical SOG pulls) or a forward-banking project, not a data pull we can do
   free. Everything else (features, outcomes, soft prices) is replicable after the free backfill in
   section 4.

Net read: the SOG signal is real but it is an **information** result, not a standalone forecast beat.
Against the sharp single book it wins on log loss; against the median book it ties on log loss and wins
only when blended. That is exactly the profile Luc's doctrine monetizes (fair first, harvest soft
outliers), and the soft-layer first pass is the strongest soft result we have measured on any skater
stat. It also has to be read next to our own prior SOG evidence (section 3), where beezy's model found
information (c = +0.30 to +0.34) but no soft ROI. The difference between the two programs is the model
form and the feature set, which is what a full replication would adjudicate.

## 1. Method extraction (from repo code, not just the report)

**Model form.** Two-stage. Stage 1 builds a structural mean `mu_base` per skater-game:
projected EV minutes × EV shot-attempt rate/60 × on-net share, plus PP minutes × PP attempt rate/60 ×
on-net share, plus SH/other minutes at a fixed 0.6 attempts/60. Rates are exponentially decayed
(half-lives: role 6 games, skill 40, on-net 80, team 20) and shrunk to position means (300 min prior
for attempt rates, 150 attempts for on-net). Stage 2 is a Poisson GLM (sklearn `PoissonRegressor`,
alpha 1e-3 in code; report's fit alpha 0.047/0.054 in the frozen artifact) on the ratio y/mu_base with
offset log(mu_base), i.e. the GLM only corrects the structural mean. A HistGradientBoosting variant
was fit and lost on validation (NB log score -1.5435 vs GLM -1.5428 on 2024-25). Over/under
probabilities come from a negative binomial with dispersion alpha fit on train (frozen alpha 0.0544).
This is market-anchored residual modeling one level down: a hand-built workload mean, with the learned
model as a correction. It is the same shape as Argon's Pack 4 D1 design for saves.

**Features (26, frozen in `model_v2.json`).** log_mu_base (dominant, +12.6% per SD), position (F),
ev_toi / pp_toi / sh_toi (decayed projected splits), toi_jump and pp_jump (last game vs decayed mean:
role-change signal, +2.5% / +0.7%), on_net (-4.8%: high on-net share regresses), ev_att60 / pp_att60,
oz_start (zone starts; coefficient 0.0 in the frozen fit, immaterial), home, b2b / opp_b2b, rest_days /
opp_rest_days, tz_shift, road_trip, log_opp_sa (opponent shot attempts allowed, +4.3%), log_team_ca,
xg_edge (own minus opponent decayed MoneyPuck xG share), log_opp_pen, missing_toi (decayed minutes of
regular teammates absent from the team's last game), traded flag, h2h_resid (shrunk past residuals vs
this opponent), log_n_prior (experience shrinkage).

**Data inputs.** Player-game stats from the NHL stats API (`api.nhle.com/stats/rest/en/skater`),
four reports: summary (shots), timeonice (EV/PP/SH TOI), realtime (total shot attempts), powerplay
(PP attempts/shots), pulled per day and cached. Schedule from api-web.nhle.com. Team rates from
MoneyPuck's all-teams game-by-game CSV. Odds from The Odds API historical archive.

**Line set and snapshots.** Every `player_shots_on_goal` line from the book panel in their Odds API
pull; the graded forecast comparison uses **Pinnacle only**: pick-time price from the **13:50 ET**
snapshot, close from a snapshot ~2 min before each game's start. Fair prices are power-de-vigged
(their `power_devig`), not proportional. Bet test: best price per player across all venues (US books
plus Underdog/PrizePicks at a fixed 1/1.73 cost), edge 3–12% vs blended fair, max 3 players per game,
blend weights for betting fit Oct 15–Dec 31 2025 and frozen before the Jan–Apr test.

**Settlement / outcomes.** y = (actual SOG > line), SOG from the NHL stats summary report. Lines are
half-points in practice (no pushes in the graded set). A player who does not dress never matches to a
skater-game, so DNP lines drop out of the sample by construction (the sample is conditioned on
playing). 98% of Pinnacle lines matched to a skater-game.

**Protocol.** Validation: fit 2023-24, score 2024-25 skater-games, choose GLM vs HGB. Test: refit on
2023-24 + 2024-25 (141,296 train rows), score every 2025-26 skater-game (47,110) and every Pinnacle
line Oct 15 2025 – Apr 16 2026. Encompassing: logistic regression of outcome on logit(Pinnacle) and
logit(model), CI by day-cluster bootstrap.

**Leakage assessment.** The feature code is genuinely point-in-time: decayed sums are strictly-earlier
by construction (`_decay` shifts one step), team state attaches with `merge_asof` strictly before the
game date, priors use only games before the test-season cutoff, h2h residuals are cumsum-minus-current,
and the repo ships a `leaktest.py` that rebuilds features with the target day's results zeroed and
checks predictions are identical. Residual risks, in order:
- **Early-start games at the pick snapshot.** A 13:50 ET snapshot is after puck drop for matinee games
  (12:00–13:30 ET starts). Any Pinnacle line for those games in the graded set was priced with the game
  already live. Size unknown from the report; it can only flatter the market, not the model, so it does
  not explain the model's win, but it contaminates the pick-time benchmark slightly.
- **The frozen live blend is fit on the full test set.** `model_v2.json`'s blend block has
  fit_rows = 16,267, i.e. the encompassing coefficients (a 0.357, b 0.651) were fit on all of 2025-26.
  For live use from Nov 2026 that is legitimately forward (fit on a completed season), but the report's
  encompassing CI is partly in-sample for the blend weights. The clean out-of-sample object is the pure
  model vs Pinnacle log-loss comparison, which does not use the blend.
- **Position priors span the training window.** Priors are computed from all games before the test
  cutoff, including the training seasons themselves. Standard practice, tiny effect, worth noting.
- **MoneyPuck team logs** are revised/corrected after games in principle; the as-of attach is
  date-strict, but a backfilled correction to an old game would enter later features. Second-order.
- **Bet-test fills are line-shopped best prices** and the pick'em legs use a fixed assumed cost; the
  author labels it paper. Not leakage, but optimistic execution, same caveat as our own best-price tests.

## 2. Beezy data inventory (GCS, project concrete-crow-445205-m4, bucket concrete-crow-445205-m4-mlb-data)

**Outcomes and player-game history: strong.**
- `NHL/skater_boxscores_master.csv`: 2019–2026, per skater-game SOG (the outcome), total TOI seconds,
  shifts, position, PP goals/assists/points. **No EV/PP/SH TOI splits, no shot attempts, no zone starts.**
- `NHL/games_master.csv`, `NHL/team_boxscores_master.csv`, `NHL/players_master.csv`: schedule, scores,
  team SOG for/against per game.
- `NHL/shots/shots_{2019..2026}.csv`: shot-event level (1.15M attempts with x/y, type, strength) — shot
  attempts and PP attempts per skater-game are derivable from our own play-by-play, as the Oct SOG study's
  `from_masters` loader already does (98.5% populated).
- `NHL/raw/pbp/` and `NHL/raw/boxscores/`: cached raw for 9,977 games.

**TOI splits: not banked, two routes.**
- Their route is **not** shift charts: the NHL stats API `timeonice` report returns EV/PP/SH TOI per
  skater-game directly, and `realtime`/`powerplay` return attempts and PP attempts. Cost to backfill
  three seasons (2023-24, 2024-25, 2025-26): 4 reports × ~190 game days × ~7 pages ≈ **5,000–6,000 free
  API requests per season**, six threads in their code; hours, not days. This is the correct backfill.
- Our own route exists and is validated but inferior for this purpose: `nhl/data/toi_splits.py` builds
  EV/PP/PK splits from shift charts (1 request per game, ~1,312/season; validated Nov 5, 2026 on 64
  games against the NHL's published splits; `--write-gcs` was never run, so nothing is banked). It gives
  splits only, not attempts. The ~9,400-request figure in earlier planning is the shift-chart cost of the
  full 2019–2026 masters; it is **not** needed for SOG replication if the stats-API route is used.

**Team rates: rebuild, do not ingest.** Their team features come from MoneyPuck. Beezy's licensing
review (Oct 16, 2026) bars MoneyPuck data in a commercial product (non-commercial terms). For a
research replication the file is a download away, but the production-shaped replication should rebuild
CF/CA per 60, penalty rates and xG share from our own shots/PBP masters plus the in-repo `nhl/xg/`
model. Coefficients on the team block are small (opp_sa +4.3%, xg_edge +1.7%, team_ca -1.1%), so an
own-data rebuild is low-risk to the result.

**Odds history: soft layer yes, Pinnacle no.**
- `Odds/bettingpros_nhl/shots/`: **1,107 daily parquets, 2022-10-01 to 2026-10-14**, ~14 book rows per
  prop-day: BetMGM, BetRivers, Caesars, DraftKings, FanDuel, Fliff, Hard Rock, Novig, PartyCasino,
  SugarHouse, theScore Bet (+ Underdog/Sleeper DFS, Consensus and Open rows). **No Pinnacle.** One
  snapshot per day, close-ish (the Oct 16 grace-window fix showed the surviving quotes sit minutes
  around start; there is no open/close pair, so no CLV from this archive).
- `OddsAccum/icehockey_nhl/`: intraday props snapshots (~9/day) since **2026-10-15**, but best-price
  summary only (best over/under + book + n_books; markets include shots_on_goal and saves). Forward CLV
  raw material, not a per-book history.
- `EVSweep/nhl_props/archive/`: daily boards since 2026-10-17 with per-book two-sided SOG prices from
  the live panel, plus `odds_board_latest.json` going forward.
- `NHL/paper_track/`: snapshots and settled rows only for 2026-11-01 → 2026-11-10. Too thin to grade.

**Models on hand.** The production trained bundle (`Models/nhl_props/20261108T140430Z`,
`trained_latest.json`, 2,892 rows for 2026-11-11) covers **goals, assists, points, saves only — no
SOG**. The SOG count model is the code-only pillar in `nhl/props/` (XGBoost count:poisson + NegBin),
never deployed. Any SOG replication is a new model build, not a config change.

## 3. What beezy already measured on SOG (prior evidence, must not be skipped)

- **Oct 14, 2026 validation** (`docs/analysis/nhl_sog_validation_2026-10-14.md`): XGBoost model trained
  on ~3 months, single-snapshot quote DB (Jan–Mar 2026, 46,606 graded quotes, no closes): model log
  loss **0.6872 vs consensus 0.6816**, blend **c = +0.10 ± 0.11** — NO_EDGE. Sink A (soft vs consensus):
  n = 60 qualifying, INSUFFICIENT_N.
- **Oct 15–16, 2026 long-history check** (2019+ masters vs BettingPros consensus, 72,485 props at 98%
  coverage after the team-code fix): blend **c = +0.34 (t 8.2)**; the Oct 15 subset run (n = 30,625)
  gives c = +0.30 (t 4.9), model log loss 0.68288 vs market 0.68208 (model worse), and flat-betting every
  Under at best price returned **-0.08% (CI -1.2% to +1.1%)**, n = 28,960.
- Reading the three results together: beezy's model also carries information beyond the market
  (c > 0, strongly, with long training), does not beat the market on log loss, and its information did
  not convert to soft ROI under an unselective under-betting rule. The external model's differences:
  structural mu_base with TOI-split role features (our Oct model had total TOI and attempts, no splits),
  GLM-on-ratio instead of boosted trees, power de-vig, and a Pinnacle (not consensus) benchmark. Their
  encompassing weight (0.651 vs Pinnacle) is larger than ours (0.30–0.34 vs consensus); part of that gap
  is the benchmark (a median is harder to add to than a single book — confirmed in today's run, where
  their own model scores b = 0.509 vs our consensus).

## 4. ParlayAPI SOG coverage (0 credits spent; measured from the production board and caches)

Today's live board (`EVSweep/nhl_props/odds_board_latest.json`, 2026-11-11, lines_source ParlayAPI +
BettingPros supplement): **99 SOG rows across 6 games**, panel of 9 books. Two-sided SOG quotes by
book: ESPN BET 91 rows, Hard Rock 90, Caesars 57, ProphetX 56, Novig 38, DraftKings 7. FanDuel, Bet365
and Fanatics quote other NHL stats today but no SOG rows. Books per SOG row: median ~4–5, range 2–7.
**No Pinnacle, and no offshore/sharp book for SOG in the panel.** The Oct 14 gotcha (a captured fixture
where two-sided SOG existed only from a DFS app) has not materialized in the current panel: real books
carry SOG two-sided now, with the two exchanges (Novig, ProphetX) as first-class soft sources. Forward
officials would be priced off a soft panel with a consensus anchor, exactly the saves pattern; a sharp
anchor for SOG does not exist in our feed.

## 5. First-pass run (executed today; labeled, with caveats)

**Design.** Their frozen model's own probabilities (`p_v2` from their committed `lines.csv`, computed
from mu + frozen NB alpha) joined to our BettingPros archive on (date, normalized player, line) for
2025-10-15 → 2026-04-16. Consensus = median de-vigged fair (proportional de-vig, the repo's own convention;
theirs used power de-vig on Pinnacle) across ≥3 two-sided real
books (DFS and Consensus/Open rows excluded, main lines only). 16,010 of their 16,155 unambiguous lines
matched (99.1%). This tests their model against our benchmark on our data; it does not rerun their
feature pipeline (that is the backfill in section 6).

**Results.**
- Log loss: model **0.6816**, consensus **0.6815** (tie). Brier 0.2443 vs 0.2442.
  For reference, on nearly the same props their Pinnacle numbers were model 0.6806 / close 0.6823, and
  our consensus at 0.6815 is itself sharper than Pinnacle's close: the median of 12 books is a stronger
  benchmark than the sharp book alone here.
- Encompassing vs consensus: a = 0.582, **b = 0.509 [0.324, 0.668]** — the model adds substantial
  information beyond the consensus, less than its 0.651 vs Pinnacle, same conclusion.
- Frozen blend transferred (their a/b/c with consensus in the Pinnacle slot): **0.6806**, beats both
  inputs. Refit-on-Oct–Dec / test-Jan–Apr (n = 9,018): blend **0.6811** vs consensus 0.6823 vs model
  0.6820; refit weights a = 0.754, b = 0.379.
- Monthly model-minus-consensus log-loss gain flips sign (Oct -0.0023, Nov -0.0012, Dec +0.0004,
  Jan -0.0007, Feb -0.0026, Mar +0.0008, Apr +0.0031): the standalone model is not stably better than
  the consensus; the blend is the stable object.
- **Soft layer.** Gap = blended fair minus best available price's implied probability, per side.
  Distribution of the best-side gap: median +0.06pp, 75th +1.5pp, 90th +3.1pp, 99th +6.6pp. The books
  agree tightly at the BP snapshot; the soft layer is a tail, as with saves. Gates (flat 1u at best
  price, day-cluster bootstrap CIs):
  - Blended fair, gap ≥ 3pp: n = 1,658 (10.4% of props), ROI **+5.3%**.
  - Blended fair, 3–12pp (their bet band): n = 1,653, ROI **+5.1% [+0.2%, +10.0%]**; unders 1,147 bets
    +3.6%, overs 506 bets +8.7%. Largest best-price source: Novig (527), then FanDuel (316).
  - Blended fair, gap ≥ 5pp: n = 456, ROI **+7.0%**.
  - Pure model, 3–12pp: n = 4,192, ROI **+4.1% [+1.0%, +7.0%]**.
  - References: blind over at best price **-4.0%**, blind under **-3.0%** (n = 16,010). The gate earns
    ~7–9 points over the no-skill best-price baseline.
  - Per-book log loss on the consensus set: theScore Bet sharpest (0.6815), Fliff softest (0.6834),
  FanDuel 0.6827, Novig 0.6826 with a -0.08pp mean fair bias vs consensus (it prices overs cheaper,
  consistent with it being the top best-price source). All books sit within 0.002 of each other; there
  is no wildly stale book, the edge is in the per-prop tail, not a bad book.

**Caveats (why this is a first pass, not a verdict).** (1) Best-price fills are line-shopped and
optimistic; a bettor cannot always transact the stale best price, and BP's once-daily snapshot is
close-ish, not a 13:50 ET pick-time snapshot, so some "best prices" may already have moved. (2) No CLV
is computable from BP (single snapshot); the repo rule (CLV is the go/no-go) cannot be applied to this
run. (3) The gated ROI is under-heavy (69% unders), the same shape as their bet test (473 of 495
unders) and as the known market-wide under bias that flattered our 2023–25 saves numbers; regime risk
is real. (4) Their model was fit on 2023–25 and this is its genuine out-of-sample season, so the model
side is clean; the blend transfer uses weights fit on the same season's Pinnacle lines (in-sample for
the weights, out-of-sample for the benchmark swap) — the refit/test split above is the cleaner blend
evidence. (5) Two-sided BP quotes at the modal line only; alt ladders ignored.

## 6. Replication design (full, pre-registered shape)

**Backfill required first (free except the optional item).**
1. NHL stats API reports (summary, timeonice, realtime, powerplay) for 2023-24, 2024-25, 2025-26,
   ~5,000–6,000 requests/season, cached per day. This is the only hard blocker for rebuilding their
   features.
2. Team-game rates from our own shots/PBP masters (attempts for/against per 60, penalties, xG share
   via `nhl/xg/`), replacing MoneyPuck. No new requests; a build job on banked data.
3. Optional, Luc's call: The Odds API historical `player_shots_on_goal` pulls for 2025-26 to reproduce
   the Pinnacle 13:50 ET / close comparison exactly (their method; credit cost is the real expense —
   their operation runs a 100k-credit/month plan and budgets 15–20k/month to shadow closes).

**Holdout protocol.** Match theirs, then go stricter:
- Match: fit 2023-24 → validate 2024-25 (model-form choice only); refit 2023-25 → test full 2025-26.
  Report NB log score per skater-game, and log loss / Brier vs (a) Pinnacle if item 3 is bought,
  (b) BP median consensus ≥3 books, (c) BP consensus ≥4 books (saves gate parity).
- Stricter: (i) freeze the spec and weights, then score the **forward 2026-27 live board** (EVSweep
  archive + OddsAccum intraday snapshots) as a second, untouched test with real open/close pairs, so
  CLV exists; (ii) per-season and per-month stability tables (the claim must not be one month);
  (iii) day-cluster bootstrap CIs on every headline number; (iv) encompassing reported against both
  benchmarks; (v) the model must beat the **blend-free** bar: standalone LL ≤ consensus is not required
  for promotion under Luc's doctrine, but b must be > 0 with CI excluding 0 and the blend must beat the
  consensus on LL out of sample.

**Soft-layer protocol (theirs was best-price only; ours should be executable-shaped).**
- Fair = frozen blend (model + consensus), fit on the early window only.
- Gates, mirroring saves officials: gap ≥ 3pp vs the ≥4-book median fair, cap 12pp, dispersion
  (MAD across books) ≤ 0.06, max 3 per game; report the would-be-officials rate (first pass: 10.4% of
  props at ≥3pp vs best price; expect lower vs median-anchored gates).
- Price the bets three ways: best price (optimistic bound), the specific soft book's own price for the
  two softest books (Novig, FanDuel from the first pass), and median price (pessimistic bound).
- CLV: from OddsAccum intraday snapshots going forward (first snapshot of the day vs last pre-start
  snapshot per prop) and from EVSweep board pairs; a promotion needs CLV, per the standing repo rule,
  not ROI alone.
- Side balance monitoring: if the gated set runs >70% unders for a month, flag regime dependence
  explicitly (the 2025 saves lesson).

**Decision rules (proposed, for Luc/Argon ratification, mirroring D1/D5 bars).** Promote SOG to the
discovery-screen cohort if, on the full 2025-26 rebuild: encompassing b ≥ 0.25 with CI > 0 vs the
≥4-book consensus, blend LL gain ≥ +0.0010 vs consensus, and the forward soft test reaches ROI > 0 with
CLV > 0 at n ≥ 400 officials or by the Dec 21, 2026 saves judgment date. Kill if b's CI includes 0 on
the rebuild or the forward CLV is ≤ 0 at n = 400.

## 7. What is missing, and its cost — summary

| Missing piece | Needed for | Cost |
|---|---|---|
| NHL stats API TOI-split + attempts history, 2023–2026 | Rebuilding their features from scratch | Free; ~15–18k API requests total, hours of wall time, cache once |
| Team rates from own PBP (replacing MoneyPuck) | Feature parity without the licensing problem | Build time only, on banked data |
| Pinnacle SOG line history (13:50 ET + closes), 2025-26 | Exact replication of the headline comparison | The Odds API historical credits — a paid decision for Luc; not required for the consensus/soft replication |
| Forward open/close SOG pairs | CLV for any promotion | Already banking (OddsAccum intraday since Oct 15, 2026; EVSweep boards since Oct 17); time, not money |
| An SOG model in the serving stack | Any live use | New build; trained bundle currently has no SOG stat |

**Bottom line.** Verified claim, real information, soft-layer first pass positive with CIs excluding
zero, and a replication whose only paid ingredient is the Pinnacle history we do not need for Luc's
soft-market doctrine. The honest blocker list is one free backfill (stats-API splits) plus time for
forward CLV. Recommend: run the free backfill, rebuild the model on our data under the protocol in
section 6, and let the Nov 24 discovery screen / Dec 21 judgment cadence absorb SOG alongside blocked
shots, which rides the same shift and attempts data.
