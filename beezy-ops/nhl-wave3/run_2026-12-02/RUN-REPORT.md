# NHL goals shadow — run 2026-12-02 (Wed, ET slate)

Slate: 3 games — TB@MTL 19:30 ET, PIT@STL 20:00 ET, WPG@UTA 21:30 ET (ESPN + Kalshi verified).

## Tonight's bank (shadow_bank/2026-12-02.jsonl + .summary.json)
- Bundle: 20261129T140554Z via nhl.props.trained.load_bundle under venv214 (xgboost 2.1.4, canary PASS in-run), local mirror (Wednesday; Sunday is refresh day). Goals alpha 0.04.
- Predictions: 123 full-roster goals preds (PITSTL 43, TBMTL 41, WPGUTA 39) from the bundle's live path. Provenance note: this run's own re-score (masters + xG from GCS mirror, build_live, predict_live) died silently mid-build under VM load (load avg 13+, several other heavy jobs running; no traceback, process gone — OOM-consistent). Preds were therefore taken from today's production serve_trained score output, GCS EVSweep/nhl_props/trained_latest.json (ts 2026-12-02T19:31Z, version 20261129T140554Z, same bundle), which is the identical live path run by the production scorer. NOT the paper track's board-priced subset.
- Kalshi: 184 KXNHLGOAL markets listed across the 3 events; 138 with a resting touch snapshotted pregame 22:28Z via canary kalshi_side.py (public REST, read-only).
- Panel: canary panel.py POWER-devig on the live BestBook tape. Fix applied: BestBook keys Tampa as TBL (bb_event nhl:2026-12-02-TBL-MTL); serve game_key also uses TBL, Kalshi uses TB — preds mapped TBL->TB for the scorer join. Only 18 panel rows at any strike; 2 reached the >=2-book matched rule.
- Scorer result: rows_total 138, rows_scored 130, rows_no_prediction 8, Cohort A matched 2, Cohort B unmatched 128, witness coverage 1.0 (vintage 2026-11-14, stamped per row, never an input).
- Fires: hard 0, soft-only 0, Cohort B 3 — all YES over 0.5: Juraj Slafkovský (TBMTL) ask 0.22, p_model 0.270; Barrett Hayton (WPGUTA) ask 0.18, p_model 0.240; Lawson Crouse (WPGUTA) ask 0.19, p_model 0.244.
- Known defect sighting: the only 2 Cohort A rows are Dylan Larkin under TBMTL (wrong game label in both Kalshi/BestBook upstream, consistent with the Nov 30 flag). Neither fired. Rows banked as-is; join on (player, ticker).
- No-prediction (8 rows, 5 players): Ivan Demidov (x2 strikes), Dominic James, Thomas Novak (x2), Bryan Rust (x2), Viggo Bjorck — not in the bundle's current-entities set (recent-appearance threshold).

## Track A clock (RUL-20261201: 7 verified slates, mean CLV >= +1.5c, Dec 15 read)
- Verified full slates banked: 1 of 7 (2026-12-02). The Nov 30 bank is dry-run scale (23 rows, 9 scored) and does not count as a verified full slate; Dec 1 was never banked.

## Yesterday grading
- Dec 1 (yesterday): NO banked shadow slate exists on disk — nothing to grade. Stated plainly, not filled in.
- Most recent banked slate (2026-11-30) graded instead, grade appended to shadow_bank/2026-11-30.summary.json (detail: run_2026-12-02/grade_2026-11-30.json): 9 scored rows, box-score outcomes vs Kalshi results agree 9/9. Fires: 1 hard (Cole Caufield NO @ 0.63, strike 0.5) — won (0 goals). Mean CLV of fires: -0.5c (closing NO mid 0.625 from Kalshi 1-min candlesticks at the 02:30Z drop vs entry ask 0.63). Cohort B calibration: n=0 (all 9 scored rows were Cohort A), slope/bias not computable.

## Files
- run_2026-12-02/preds.jsonl, kalshi.jsonl (22:28Z snapshot), panel.jsonl, trained_latest.json (production serve output used for preds), score_preds.py / kalshi_panel.py / panel_only.py / grade_2026-11-30.py (drivers), data_local/ (GCS masters+shots mirror, refreshed 2026-12-02T12:32Z).
- Bank: shadow_bank/2026-12-02.jsonl + shadow_bank/2026-12-02.summary.json.

Shadow only. No orders, no arming.
