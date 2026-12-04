# RES-17 Build Packet — BetMGM Unders Shadow (logging + grading)

Implement EXACTLY this spec in the worktree `~/workspace/mlb-betting-mgm-shadow` (branch `feat/res17-betmgm-under-shadow`, based on main 5394863). Create ONLY these files:

- `ev/betmgm_under_shadow.py` — logging pass + finalize (closes/outcomes pairing)
- `ev/betmgm_under_grading.py` — verdict report module
- `tests/test_betmgm_under_shadow.py`
- `tests/test_betmgm_under_grading.py`

Do NOT modify any existing file. Do NOT touch BNK-11 banking code, `ev/res11_shadow.py`, `ev/res11_pop.py`, `scripts/discovery_screen.py`, PRD-04 code, schedulers, or deploy scripts. Shadow only: no staking, no order path, no venue calls.

The governing protocol is RUL-20261119 (BetMGM unders shadow, Neon) — the full text is at `~/workspace/beezy/argon-rulings/RUL-20261119-betmgm-unders-shadow-verbatim.md`; read it if any parameter below is unclear. Where this packet and the ruling differ, THIS PACKET governs (it encodes verified stack facts and labeled adaptations).

## 1. Verified stack facts (checked against the repo and the live bucket, Nov 19, 2026)

### 1.1 BNK-11 Action Network partitions (the trigger source)
- Bucket key: `Odds/actionnetwork_{league}/{market}/{date}.parquet`, league ∈ {nba, nhl}, date = ET slate date (YYYY-MM-DD). Markets for this build: nba → points, rebounds, assists, threes; nhl → assists, points. (The stat name equals the market slug for all six.)
- Parquet schema (one row per book × player × side): date, event_id (int), player_id (int), player_name, team_id, team_abbr, home_abbr, away_abbr, start_time (ISO, Z), game_status, market, source_type, is_milestone (bool), threshold, book_id (int), book_name, side ('over'/'under'), line (float), odds (int, American), is_alt_market (bool), line_status, period, market_id, outcome_id, scraped_at (ISO; ONE capture timestamp per partition).
- Book ids: 15 consensus (aggregate, NOT a book), 30 open (NOT a book), 68 draftkings, 69 fanduel, 75 betmgm, 79 bet365, 123 caesars. REAL_BOOKS = {68, 69, 75, 79, 123}; REF_BOOKS (leave-BetMGM-out) = {68, 69, 79, 123}.
- Main-line core filter (RES-15 forward-check convention, verified): `~is_alt_market & (line_status == "normal") & side in (over, under)`. Do not filter on period.
- A BetMGM two-sided pair = book 75 rows for one (event_id, player_id, line) with both sides present in the core frame.
- There are NO line_mgm / line_cons columns in the bank; both are derived (see §3).
- BNK-11 banks ONE partition per (league, market, date), captured the following morning (e.g. the 2026-11-15 NBA points partition has scraped_at 2026-11-16T07:22Z). BetMGM was present Nov 15, 2026 and absent Nov 16–17 (verified in the real partitions).

### 1.2 Served distributions (p_dist source)
- EVSweep archives: bucket key `EVSweep/{sport}_props/archive/{day}.json`, sport ∈ {nba, nhl}; a dict with `rows`: {row_key: row}. Row fields include: stat, player, player_norm, team, opp, game_key, commence (ISO), line, proj_mean, p_over_model.
- Distribution reconstruction (the RES-11 method, `scripts/run_res11_stage1.py::build_distributions`): family = "normal" if (sport == "nba" and stat == "points") else "negbin"; disp = `ev.res11_pop.invert_dispersion(family, mu=proj_mean, line, p_over_model)`; skip rows with missing line/p_over_model/proj_mean/commence or failed inversion.
- DO NOT reuse `run_res11_stage1.build_distributions` itself: its stat set is RES-11-scoped (`ev/res11_pop.py` STATS_BY_SPORT = nba points/rebounds/threes, nhl sog/saves — no assists, no NHL points). Write a sibling builder in the new module using `ev.res11_pop.invert_dispersion` and `ev.res11_pop.dist_side_prob` for the math, with OUR stat set: nba {points, rebounds, assists, threes}, nhl {assists, points}. (ADAPTATION A4 — document it in the module docstring.)
- p_dist_under = `dist_side_prob(family, mu, disp, line_mgm, "under")` (handles integer-line push mass).
- Name normalization for the archive join: `ev.props.norm_name` (the archives' player_norm uses the production convention).

### 1.3 Closes (the closing banker)
- `ev/closing_panel.py` banks `ClosingPanel/{sport}/{ET day}.json.gz` (sport ∈ {nba, nhl}) built from OddsAccum snapshots. This IS the stack's T-15m close standard (RUL-20261115: close mark = commence_time, t15 mark = commence − 15 min; per book, the latest snapshot at or before the mark quoting that line). The ruling's "standing T-15m close standard" citation is therefore VERIFIED in substance.
- Panel JSON: dict with `rows`: [{event_id (hash string — NOT the AN event id), market (e.g. 'player_points'), player (display name), point (float), commence_time (ISO Z), home_team, away_team, close: {books: {book_name: {prices: {"Over <Player>": int, "Under <Player>": int}, snap_ts}}, cons_p_over, cons_n_books}, t15: {same shape}}].
- Markets map: points → player_points, rebounds → player_rebounds, assists → player_assists, threes → player_threes (both leagues use player_points / player_assists).
- BetMGM appears as book name 'betmgm' (verified present in the Nov 15, 2026 NBA panel). CP reference books (the OddsAccum names of the AN ref set): {"draftkings", "fanduel", "bet365", "caesars"}.
- Join panel rows to triggers on (norm_name(player) == trigger player_norm via ev.props.norm_name, market, and |commence_time − trigger commence| ≤ 6h). Never join on event_id.

### 1.4 Outcomes (the canonical settler)
- Masters in the bucket: `NBA/player_boxscores_master.csv` (columns include date, name, team_abbr, game_id, played, points, rebounds, assists, three_points_made), `NHL/skater_boxscores_master.csv` (date, name, team_abbr, game_id, played, points, assists, goals, ...). Conventions mirror `scripts/discovery_screen.py::actuals_nba / actuals_nhl`: master name_key = `scripts/discovery_screen.py`'s own `norm_name` (a DIFFERENT function from ev.props.norm_name — it does not drop generational suffixes; import it from the scripts module the way ev/res11_shadow.py puts scripts/ on sys.path, or replicate it exactly with an attribution comment — prefer importing `run_res11_stage1`-style: add scripts/ to sys.path and `from discovery_screen import norm_name as settler_norm_name`; if import cost/side effects make that fragile, replicate the 6-line function verbatim with a comment citing scripts/discovery_screen.py:140).
- NBA master `date` is the UTC tip date (RES-13 catch): match master rows by settler_norm_name(name) == settler_norm_name(trigger player_name), master date == trigger commence's UTC date, and team_abbr consistency (master team_abbr == trigger team_abbr, applying discovery_screen.TEAM_ALIAS["nba"] mapping to the AN abbr if needed). NHL master `date` is the local slate date: master date == trigger game_date (ET slate date) + same name/team checks.
- Exactly one candidate row → settle. Zero or >1 candidates → leave outcome unset (unresolved; counted, never guessed). Candidate with played == 0 → void.

### 1.5 Store abstraction and ledger pattern (mirror ev/res11_shadow.py)
- Use `ev.novig.shadow_bank.make_store(kind, bucket)` (kinds: gcs | gcloud | dir:PATH) with `store.list(prefix)`, `store.read(key) -> bytes`, `store.write_new(key, bytes) -> bool` (create-only).
- Ledger prefix: `RES17/shadow`. Layout: `chunks/{run_id}-{sha8}.jsonl.gz` (create-only trigger chunks), `runs/{run_id}.json` (per-run summary), `telemetry/{date}.json` (create-only per-day pair telemetry), `finalized/{et_day}.jsonl.gz` (create-only), `reports/{as_of}.json` + `reports/{as_of}.md` (grading output).
- Kill switch: banking requires env `BETMGM_UNDER_SHADOW_ARMED=1`; in `main()`, if not dry-run and the env is not "1", print a message and exit 3 before touching the bank (mirror res11_shadow). `--dry-run` computes and prints the summary but banks nothing.
- JSON encoding helper: mirror res11_shadow's `_json_default` (timestamps, numpy types).

### 1.6 House ECE
- Replicate `scripts/discovery_screen.py::ece` exactly (10 equal-frequency bins; signature ece(p, y)) in the grading module with an attribution comment.

## 2. Adaptations to the ruling (already decided; implement as written, document each in module docstrings)

- **A1 — Trigger snapshot.** BNK-11 banks one partition per (league, market, slate date), captured the next morning. The ruling's "first qualifying BNK-11 sighting of the day" is therefore that partition, and `t_trigger` = the partition's `scraped_at` (max if several). `minutes_to_start` is logged as computed (it will be negative; that honestly records the daily-banking cadence). The closing-only replication in grading is defined over ClosingPanel presence (§5.4), not over a second BNK-11 partition.
- **A2 — The "12.0pp winner's-curse ceiling."** No such named standing standard exists. The stack's real 0.120 figure is the capability mask's winner's-curse hard veto (`ev/capability_mask.py`: pop_delta > 0.120 vetoes). The ruling itself sets the OVERFLOW bucket at gate_delta > 0.12; implement the bucket at 0.12 and cite the mask value as provenance in a comment — the bucket is a logging boundary, not a veto.
- **A3 — The "4-book closing consensus floor."** No closing-consensus floor exists by that name. The stack's standing 4-book rule is the discovery screen's coverage gate (`scripts/discovery_screen.py` MIN_BOOKS = 4). Adopt ≥ 4 reference books as the subset restriction for `p_cons_under_close` (compute it only when ≥ 4 CP ref books quote line_mgm two-sided at the close mark; always record the count in `n_ref_books_close`).
- **A4 — Distribution builder.** Sibling builder with our stat set (§1.2), same inversion math.
- **A5 — Consensus fields.** `line_cons` = leave-BetMGM-out MODAL line (the ruling's definition), not AN's book-15 line (RES-15's integrity check used book 15 as a proxy; the ruling governs). `cons_median_age_min` = 0.0 by construction (one capture timestamp per BNK-11 partition); log 0.0 and document.

## 3. Logging pass — `ev/betmgm_under_shadow.py`

### 3.1 Pure core (DataFrame in/out; this is what tests exercise)
- `implied(odds)`, `decimal(odds)` helpers (American → implied prob / decimal).
- `core_frame(df)`: the §1.1 filter.
- `extract_pairs(core) -> DataFrame`: one row per BetMGM two-sided pair: game_date (from df 'date'), event_id, player_id, player_name, team_abbr, home_abbr, away_abbr, start_time, stat (= market), line_mgm, odds_under_mgm, odds_over_mgm, scraped_at (max per partition).
- `consensus_fields(core) -> DataFrame`: per (date, event_id, player_id): line_cons (modal REF_BOOKS two-sided line; each ref book contributes one line — if a book quotes two-sided at multiple lines, its modal line; mode ties across books → the line closest to line_mgm, then the lower line), n_ref_books (ref books with any two-sided quote for the player-game), plus per-pair fields computed in build step: for each pair, p_cons_under_at_mgm_line (median of devigged under probs across ref books quoting line_mgm two-sided; None if none), cons_dispersion (population stdev of those probs; None if < 2).
- `build_distributions(archives: dict[str, dict]) -> DataFrame`: §1.2 builder over mirrored archive payloads; columns: sport, stat, player_norm, player, team, opp, mu, disp, family, commence (tz-aware UTC), et_day.
- `match_distribution(pair, dists) -> row | None`: candidates on (sport, stat, player_norm == ev.props.norm_name(player_name), et_day == game_date); pick min |commence − start_time|; require ≤ 6h.
- `gate_bucket(delta)`: 'overflow' if delta > 0.12; '8pp' if delta >= 0.08; '5pp' if >= 0.05; '3pp' if >= 0.03; else 'sub_3pp'.
- `build_trigger_rows(pairs, cons, dists, run_id, banked_at) -> (rows, stats)`: rows = priced pairs only (unpriced pairs counted in stats, not logged). Trigger row fields (exact names):
  ruling, run_id, banked_at, game_date, game_key (str(event_id)), sport, stat, player_id, player_name, player_norm, team_abbr, home_abbr, away_abbr, side ("under"), line_mgm, t_trigger, commence_ts, minutes_to_start,
  odds_under_mgm, odds_over_mgm, dec_under_mgm, p_imp_under_mgm, p_imp_over_mgm, two_sided_sum_mgm, p_devig_under_mgm,
  line_cons, line_diff, line_eq_cons, n_ref_books, p_cons_under_at_mgm_line, cons_dispersion, cons_median_age_min (0.0),
  mu, disp, family, p_dist_under, gate_delta (= p_dist_under − p_imp_under_mgm), ev_net (= p_dist_under * dec_under_mgm − 1), gate_bucket,
  close fields all None: t_close, mgm_present_at_close, line_mgm_close, odds_under_mgm_close, p_imp_under_mgm_close, line_cons_close, p_cons_under_close, n_ref_books_close,
  outcome fields all None: actual_stat, outcome_under, flat_pnl_1u.
- `natural_key(row)` = game_date|game_key|player_id|stat|line_mgm(2dp).
- `telemetry_for_day(pairs_all, cons) -> dict`: per (sport, stat): n_pairs (ALL BetMGM two-sided pairs incl. unpriced), n_pairs_unpriced, n_line_eq (line_eq_cons True count), sums (list of two_sided_sum_mgm floats). Plus day-level: present_books etc. not needed.

### 3.2 IO shell
- `run(store, dates, dry_run=False) -> dict summary`: for each slate date: read the six market parquets (missing → note in summary, continue), mirror EVSweep archives for [date−1, date, date+1] into memory (store.read → json), build core/pairs/cons/dists/rows; restore banked natural keys from existing chunks; bank only new rows (chunk write_new); write telemetry/{date}.json if absent (create-only; if it exists, leave it and note telemetry_exists). Summary counts: per date — partitions found/missing, pairs, priced, unpriced, banked_new, already_banked. Write runs/{run_id}.json unless dry_run.
- Parquet reading: `pd.read_parquet(io.BytesIO(store.read(key)))`.
- `main()` CLI: `--store` (default gcs), `--bucket`, `--date` (single) or `--start`/`--end` (inclusive range), default = yesterday ET; `--finalize-day` (run finalize for that ET day instead of logging); `--dry-run`. Arm check per §1.5 (finalize also banks → same arm rule).

### 3.3 Finalize (same module)
- `finalize_day(store, et_day, dry_run=False) -> dict`: if `finalized/{et_day}.jsonl.gz` exists → return {"already_finalized": True}. Load the day's trigger rows from chunks (game_date == et_day); if none → return zeros. Read ClosingPanel/{sport}/{et_day}.json.gz for both sports (missing → closes stay None, counted). Read the masters (store.read → temp files → pd.read_csv).
- Close pairing per §1.3: candidate CP rows for the trigger; the row at point == line_mgm (within 1e-9) is the same-line row.
  - mgm_present_at_close: True iff any candidate row has 'betmgm' in close.books with both Over and Under prices.
  - If betmgm quotes at the same-line row → line_mgm_close = line_mgm, odds_under_mgm_close from its prices (key f"Under {cp_row['player']}").
  - Elif mgm present at another point → line_mgm_close = that point (closest to line_mgm if several), odds from that row.
  - Else line_mgm_close / odds_under_mgm_close = None.
  - p_imp_under_mgm_close = implied(odds_under_mgm_close) if present.
  - t_close = snap_ts of the betmgm close quote used; if mgm absent but a same-line row exists, the max snap_ts among CP ref books at that row; else None.
  - n_ref_books_close / p_cons_under_close: at the same-line row's close books, CP ref books with two-sided prices → devigged under prob each; n = count; p_cons_under_close = median if n >= 4 else None (A3).
  - line_cons_close: among candidate rows, per point count CP ref books two-sided at close; modal point (max count; tie → closest to line_mgm); None if no ref quotes anywhere.
- Outcome per §1.4: actual_stat (float), outcome_under ∈ {"win", "loss", "push", "void"} or None (unresolved), flat_pnl_1u = dec_under_mgm − 1 (win) / −1.0 (loss) / None (push, void, unresolved).
- Bank enriched rows to finalized/{et_day}.jsonl.gz (gzip JSONL, sorted keys), unless dry_run (then return the would-be counts + the enriched rows count). Summary: triggers, closes_paired, mgm_present, settled, pushes, voids, unresolved.

## 4. Grading — `ev/betmgm_under_grading.py`

Pure functions over a ledger DataFrame (columns = trigger row fields) + telemetry dict {date: telemetry}. Constants: START_DATE 2026-11-24, BACKSTOP 2026-12-29, DAY15 2026-12-09, GREY_END 2027-01-12; floors {pooled_nba: (200, 10), assists: (60, 10), trio: (140, 10), nhl: (75, 10)}; GOVERNING gate band [0.03, 0.12].

- `clustered_t(values_by_day: dict[str, list[float]]) -> dict`: pooled mean μ over all values; cluster-robust variance Var = (G/(G−1)) * Σ_d (S_d − n_d·μ)^2 / N^2 where S_d = day sum, n_d = day count, N = total; se = sqrt(Var); t = μ/se; two-sided p and 95% CI from scipy.stats.t with G−1 df. Return {mean, lo, hi, p, G, n}. If G < 2 or N == 0 or se == 0 → lo/hi/p = None (mean still reported if N > 0).
- `ece(p, y)`: §1.6 replication.
- `slice_stats(df) -> dict`: for a settled slice (outcome_under in {win, loss}): n, G (distinct game_date), roi = clustered_t of flat_pnl_1u by day; hit_bias = clustered_t of (win?1:0 − p_dist_under) by day → {mean, lo, hi}.
- `family_frames(df)`: assists = nba & stat == assists; trio = nba & stat in {points, rebounds, threes}; pooled_nba = nba all four; nhl = nhl (assists+points); nhl_assists, nhl_points subsets. NHL rows NEVER enter NBA frames.
- `same_book_clv(df_slice)`: rows with line_mgm_close == line_mgm and p_imp_under_mgm_close present → mean of (dec_under_mgm / dec_under_mgm_close − 1) where dec_under_mgm_close = 1 / p_imp_under_mgm_close... (dec from American close odds: store odds_under_mgm_close; dec_close = decimal(odds_under_mgm_close)). Also line_move_rate = share of close-paired rows with line_mgm_close != line_mgm.
- `consensus_clv(df_slice)`: rows with p_cons_under_close not None → mean of (p_cons_under_close / p_imp_under_mgm − 1); plus mean Δ line_cons (line_cons_close − line_cons) over close-paired rows.
- `premise_kill(telemetry, as_of) -> dict`: pool NBA telemetry over all dates ≤ as_of: N = Σ n_pairs, eq_rate = Σ n_line_eq / N; present days = dates with NBA n_pairs ≥ 1. Triggered iff N ≥ 400 and ≥ 4 present days and eq_rate ≥ 0.75. (The ruling says "G ≥ 4 consecutive present days" — implement as ≥ 4 present days total and ALSO report the longest consecutive-present-day run; triggered requires the run ≥ 4 as well. Document.)
- `hold_drift(telemetry) -> dict`: pooled median of all sums lists (NBA+NHL? — BetMGM hold baseline 1.070–1.071 was NBA-measured; compute NBA-only and report NHL separately). Bands: median > 1.085 → regime_shift True; median < 1.055 → tightened True; else comparable.
- `verdict_for_family(...)`: implement the ruling Q3–Q7 state machine exactly:
  - Inputs: family stats (governing slice), ECE over ALL priced rows in family scope (settled or not: ECE uses rows with outcome win/loss — calibration needs outcomes; use settled rows regardless of gate: p = p_dist_under, y = win?1:0; pushes excluded), CLV guardrail values, as_of, premise_kill flag (NBA families), cadence state, holm threshold for the family.
  - Order of evaluation: (1) premise kill (NBA only) → KILLED_PREMIS. (2) cadence breaker: as_of ≥ DAY15 and present_days < 4 and floors unmet → PAUSED_INSUFFICIENT_COVERAGE. (3) early kills for pooled_nba (EK1: n ≥ 75, G ≥ 5, roi mean ≤ −0.02 and roi CI hi < +0.08 → KILLED_EARLY_ROI; EK2: n ≥ 75, G ≥ 5, bias mean < −0.05 and bias CI hi < −0.015 → KILLED_EARLY_WC; EK4: n ≥ 75, G ≥ 5, roi mean ≤ 0.0 and same-book CLV ≤ −0.015 → KILLED_EARLY_ADVERSE) and for assists (EK1/EK2 with n ≥ 35, G ≥ 5 minimums). (4) floors met → PASS evaluation: PASS iff roi mean ≥ 0.04 and roi CI lo > 0 and holm pass and ECE ≤ 0.015 and bias mean ≥ −0.02 and same-book CLV mean ≥ −0.005 (CLV subset empty → PASS blocked, verdict HOLD_UNEVALUABLE_CLV). KILL checks (any): roi mean < 0.01 or roi CI hi < 0.04 → KILLED_ROI; bias mean < −0.04 and bias CI hi < −0.01 → KILLED_WC; ECE > 0.015 → KILLED_CALIB (note in report: ruling requires persistence after recalibration; flag as kill-flag pending that judgment — verdict string "KILLED_CALIB_FLAG"). Grey zone: roi mean in [0.01, 0.04) and roi CI lo ≤ 0 and ECE ≤ 0.015 and CLV guardrail ok → if as_of < GREY_END: EXTENDED_GREY else KILLED_ROI. Otherwise (floors met, no bar resolves) → HOLD.
    Trio drop rule: if trio verdict == PASS, check each trio stat with settled governing n ≥ 35 and roi mean < −0.05 → verdict PASS_WITH_DROPPED_STAT + dropped_stats list.
    NHL graduation: compute nhl_assists and nhl_points sub-verdicts with the same PASS/KILL bar logic on their subsets (floors: family floor applies to pooled nhl; sub-verdicts evaluated on bars only, reported with their own n/G). Family nhl verdict: if pooled nhl passes bars but nhl_assists sub-verdict != PASS → HOLD_POINTS_BLOCKED (points cannot graduate before assists). If pooled passes and assists passes → PASS.
  - (5) floors unmet: if as_of ≥ BACKSTOP: if n ≥ 100 and G ≥ 7 → apply ROI-failure kill only (roi mean < 0.01 or CI hi < 0.04 → KILLED_ROI; else INSUFFICIENT_N_SHELVED); else INSUFFICIENT_N_SHELVED. If as_of < BACKSTOP → ACCRUING.
  - Every verdict dict carries: family, verdict, n, G, floors, roi {mean, lo, hi}, bias, ece, clv_same_book, clv_consensus, holm {p, threshold, pass}, diagnostics {diag_5pp: slice_stats, diag_8pp: slice_stats} (labeled non-governing), reasons list.
- `artifact_cuts(df_pooled_nba_governing_settled)`: roi_all; roi by mgm_present_at_close True/False; roi_closing_only = rows with mgm_present_at_close True and line_mgm_close == line_mgm; signature bool per ruling Q4: (roi_all mean ≤ 0 and same-book CLV < −0.01) and (roi_closing_only − roi_all ≥ 0.05 or roi_present_false ≤ roi_present_true − 0.05) — with None-safety (missing cuts → signature None).
- `hold_normalized_roi(df_slice, sums_by_row)`: when regime_shift: per row p_adj = p_imp_under_mgm * (1.070 / two_sided_sum_mgm); dec_adj = 1/p_adj; pnl_adj = dec_adj − 1 if win else −1.0; report clustered mean.
- `holm(pvals: dict[str, float|None]) -> dict`: standard step-down over the three governing families [assists, trio, nhl] (only non-None p enter; thresholds α/(k − rank) with α = 0.05 over the entered set — use m = number of entered families; sorted ascending; pass while p < threshold in order).
- `build_report(ledger_df, telemetry, as_of) -> dict`: assembles everything: meta (ruling, as_of, start, backstop), present_days, premise_kill, hold_drift, per-family verdicts (pooled_nba reported as context family too — verdicts required for assists, trio, nhl; pooled_nba gets full stats + early-kill evaluation + verdict via same machine with its floor (200, 10) labeled as the pooled context verdict), artifact_cuts, cadence state.
- `render_markdown(report) -> str`: plain-language summary: per family — verdict, n/G vs floors, ROI with CI, ECE, bias, CLV lines; premise/hold/cadence flags; artifact cuts. No jargon without a gloss.
- `main()` CLI: `--store`, `--bucket`, `--as-of` (default today ET), `--out-dir` (if given, also write report JSON+MD to local files), writes reports/{as_of}.json/.md via store unless dry-run flag `--no-bank`.

Ledger loading for grading: prefer finalized/{day}.jsonl.gz rows; fall back to chunk rows for unfinalized days. Implement `load_ledger(store) -> DataFrame` in the grading module (reads RES17/shadow chunks + finalized, finalized wins per natural key... finalized rows are the same triggers enriched; dedupe by the shadow module's natural key — import it from ev.betmgm_under_shadow).

## 5. Tests (must all pass; use ~/workspace/.minutes-venv/bin/python -m pytest)

`tests/test_betmgm_under_shadow.py`:
- Synthetic AN-format DataFrames (build a helper making rows for a fake slate: 2 games, several players, books 68/69/75/79/123 + 15).
- test_two_sided_pair_extraction: one-sided BetMGM rows (only over) do NOT form pairs; alt-market and line_status != normal rows excluded.
- test_consensus_modal_and_refcount: line_cons is the modal ref line, excludes book 75 and book 15; n_ref_books counts only ref books.
- test_gate_buckets: deltas 0.029/0.03/0.049/0.05/0.079/0.08/0.12/0.121 → sub_3pp/3pp/3pp/5pp/5pp/8pp/8pp/overflow.
- test_trigger_idempotence: run the logging run() twice against a DirStore in tmp_path with fixture partitions + archives mirrored as files; second run banks 0 new rows and chunk count unchanged. (Mirror the store layout: Odds/..., EVSweep/... keys under the dir root.)
- test_unpriced_pair_counted_not_logged: a pair with no matching distribution is absent from rows but present in telemetry n_pairs and n_pairs_unpriced.
- test_finalize_close_pairing: fixture ClosingPanel payload (write the .json.gz into the DirStore) + fixture masters as CSVs in the DirStore; a trigger whose BetMGM line moved at close gets line_mgm_close != line_mgm and mgm_present_at_close True; a trigger absent at close gets False; outcome win/loss/push computed from the master (include an integer-line push case and a DNP void case).

`tests/test_betmgm_under_grading.py`:
- test_clustered_t_known_example: hand-computed two-day example (compute expected mean/CI in the test from the formula with scipy directly, assert close).
- test_family_assignment_nhl_never_pooled: ledger with NHL rows that would pass → pooled_nba/assists/trio n unchanged (NHL excluded); nhl frame includes them.
- test_premise_kill: telemetry with N ≥ 400, ≥ 4 consecutive present days, eq_rate 0.80 → triggered; eq_rate 0.74 → not; N = 399 at 0.80 → not.
- test_backstop_disposition: as_of 2026-12-29, family at n = 50, G = 6 → INSUFFICIENT_N_SHELVED; as_of 2026-12-20 same numbers → ACCRUING; as_of 2026-12-09 with present_days = 3 → PAUSED_INSUFFICIENT_COVERAGE.
- test_diagnostics_non_governing: a family whose 5pp slice passes but governing slice fails ROI → verdict is not PASS (assert verdict in KILL/HOLD set and report marks diag slices non-governing).
- test_grey_zone_extension: floors met, roi mean 0.02, CI lo < 0, calib/CLV ok, as_of 2026-12-30 → EXTENDED_GREY; as_of 2027-01-13 → KILLED_ROI.
- test_ece_house: ece() on a small known vector matches a hand computation.

## 6. Style / house rules
- Module docstrings must state: the ruling ID, the protocol in brief, adaptations A1–A5 where relevant, the isolation fence (reads BNK-11 partitions / EVSweep archives / ClosingPanel / masters; writes only under RES17/), and the kill switch.
- Every magic number from the ruling gets a named constant with a source comment (ruling Q# or packet §).
- No new dependencies (pandas, numpy, scipy are already used by the repo).
- Python 3.11+; type hints light; follow the surrounding code style (see ev/res11_shadow.py).

## 7. Definition of done
- The four files exist; `~/workspace/.minutes-venv/bin/python -m pytest tests/test_betmgm_under_shadow.py tests/test_betmgm_under_grading.py -q` passes from the worktree root; the pre-existing suites `tests/test_res11_shadow.py tests/test_res11_pop.py` still pass (no collateral damage).
- Report back: file list with line counts, test counts, and anything in this packet that proved impossible or ambiguous (do NOT silently improvise around a contradiction — flag it).
