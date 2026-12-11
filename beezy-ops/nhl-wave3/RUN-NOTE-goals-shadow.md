# NHL goals shadow scorer — run note

Scorer: `~/workspace/beezy/nhl-wave3/goals_shadow_scorer.py` (shadow only;
no order path exists in the file). Bank: `~/workspace/beezy/nhl-wave3/shadow_bank/<date>.jsonl`
plus `<date>.summary.json`. The Track A clock needs 7 verified shadow
slates with mean CLV >= +1.5c by the Dec 15 read (RUL-20261201).

## What a daily run requires

1. **Bundle** (weekly refresh, Sundays): the production trained bundle in
   GCS `Models/nhl_props/latest.json`. Load ONLY through
   `nhl.props.trained.load_bundle` under xgboost **2.1.4** (the bundle's
   training version; the loader's canary refuses cross-version skew).
   A pinned venv lives at `~/workspace/beezy/nhl-wave3/venv214/`.
   Local mirror of the current version: `~/workspace/beezy/nhl-wave3/bundle/`.
2. **Predictions for the slate**: score every dressed skater with the
   bundle's own live path (`nhl.props.serve_trained score` machinery:
   masters + xG tables from GCS, `live_features.build_live`,
   `trained.predict_live`) and export rows
   `{game_code, player_id, player, mu, alpha}` (alpha = bundle nb_alpha,
   0.04 for goals in the current version). Do NOT substitute the paper
   track's board-priced subset in live operation: on Nov 30 it covered
   only 41 players across 6 games, and Kalshi lists ~195 goal markets
   per game. Full-roster scoring is what makes Cohort B real.
3. **Kalshi quotes**: KXNHLGOAL event markets + orderbook touches via
   public REST (the stopped canary's `kalshi_side.py` in
   `live-sniper-signals/nhl/props_canary/` is the working reader; read
   only). Snapshot pregame, ideally at a fixed decision time per game
   (e.g. T-30 min) so CLV grading has a consistent entry mark; record
   the closing touch separately when grading CLV.
4. **Panel**: BestBook normalized tape (`live-odds-measurement/
   bestbook_books.jsonl`) through the canary's `panel.py` POWER-devig
   builder; a strike is panel-matched only with a valid two-way fair
   from >= 2 books at the identical strike.
5. **Run**: `venv214/bin/python goals_shadow_scorer.py --preds P.jsonl
   --kalshi K.jsonl --panel PN.jsonl --date YYYY-MM-DD` (panel may be
   embedded in the Kalshi rows). One run per slate, pregame.
6. **Grading (next morning)**: join banked rows to box-score outcomes
   and Kalshi closes; report per-slate fires by arm, mean CLV of fires,
   and Cohort B calibration (slope, bias, BSS vs Kalshi mid) toward the
   Dec 15 Track A read.

Known data-quality flag: on Nov 30 both the paper track and the canary
audit carry a few players under a wrong game label (e.g. Larkin and
Trocheck under MTL@UTA in both sources, consistently). Join on
(player, ticker), not on game labels alone, and treat game_code as
advisory until the upstream assignment defect is fixed.

Witness column: trailing danger aggregates come from
`nhl-danger/out/player_game_danger.parquet` (pre-game-safe trail_*
columns). Its coverage ends with the local masters (Nov 14, 2026); the
column carries `witness_vintage` so staleness is explicit. Refreshing it
means re-running the NHL-XG-01 aggregate build on current masters.
The witness is never an input to any price.
