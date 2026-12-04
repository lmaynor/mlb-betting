# NOV-03 launch runner — build spec (2026-11-14)

Repo worktree: ~/workspace/mlb-betting-nov03-launch (branch feat/nov03-maker-launch, base main 682e5315).
Luc authorized launch Sat Nov 14, 2026 ("Start NOV-03 now"). Build exactly this; nothing more.

## Existing code to reuse (read first)
- ev/novig/maker.py — pure decision logic: decide(MakerCandidate) -> MakerDecision (modes TAKER/MAKER_PAPER/WITNESS/ABSTAIN), cancel_reasons(RestingQuote, ...), lockout_until, requote_blocked, STAT_CFG, SHARP_BOOKS.
- ev/novig/maker_study.py — STUDY_ARMED (flip to True, see below), WINDOW_START/END 2026-11-14..28, QUOTE_LOG_FIELDS (16), FILL_FIELDS (14), compute_metrics/evaluate_study.
- ev/novig/client.py — NovigClient: "public-data" (GET /v3/public/* only) and "paper" (signed, api.paper.novig.com; production refused in code). place_order(outcome_id, price, qty, tif, client_id) with tif in GTC/GTT/IOC/FOK/PO; cancel_order(order_id); get_order; list_orders(**q); fills(**q); get_book(market_id, depth) -> Book with bids per outcome_id, best_bid(outcome_id).
- ev/novig/paper_orders.py — NovigPaperVenue (IOC taker mirror; do NOT reuse for resting orders), PaperRiskGate (subclass of kalshi RiskGate with its own key "kill_reason:novig_paper": killed/kill_reason/trip/reset, note_submit_error/note_submit_ok), leg_key(leg), client_id_for(intent_id) (uuid5 "ev-novig-paper/"+intent).
- ev/novig/exec.py — load_novig_legs(nc, now, league) -> {(game_key, stat, player_norm, strike): NovigLeg}; leave_out(point) -> point dict with p_over replaced by leave-Novig-out median, n_books, disp (needs point["book_fair"]); UNIT=100 (Novig contracts per $1-payout unit); PAPER_MODE="novig_paper".
- ev/novig/liability.py — load_liability_config(), check_liability(cfg, contracts=, price=, game_key=, player_norm=, exposures=, fee_charged=) -> LiabilityResult(allowed, contracts, stake, reason, binding); ledger_exposures(ledger, day, mode); Exposure dataclass.
- ev/novig/shadow_bank.py — make_store(kind, bucket) (gcs|gcloud|dir:PATH), GcsStore/GcloudStore/DirStore with list/read/write_new/put; restore_into(ledger, store, days=, tables=); bank(ledger, store, known=, modes=); et_day(now); new_run_id(now); _ET (America/New_York ZoneInfo).
- ev/novig/shadow_job.py — load_snapshot() (NFL consensus EVSweep/nfl_props/consensus.json -> {"ts","events":[...]}), snapshot_age_min, games_in_window.
- ev/novig/nba_snapshot.py / nhl_snapshot.py — read_latest() -> (proj, board); build_snapshot(proj, board); snapshot_age_min(proj, now); _strip_fairs(board) -> {(game_key, player_norm, stat, point): {book: fair_over}}; STATS tuples. Projections rows carry: game_key, commence, player_norm, stat, line, has_line, p_over_blend, p_over_model, team, n_books.
- ev/novig/nba_job.py / nhl_job.py — job driver shape to mirror: jlog(step, **kw) JSON lines, _write_paper_env() (materialize ~/.novig/paper.env from NOVIG_PAPER_TRADING_KEY_ID + NOVIG_PAPER_TRADING_KEY_PATH env), Ledger(":memory:"), restore prev/day/next ET days tables ("orders","fills","kv"), exit codes 0 ok / 1 broken / 3 no fresh in-window snapshot.
- ev/props_exec.py load_novig_paper_venue() — builds NovigPaperVenue from trading key with positions() preflight. For the maker venue build the client directly: ev.novig.setup.trading_client(setup.read_env()) + client.positions() preflight.
- mlb/execution/kalshi/ledger.py Ledger — record_order(day=, mode=, intent_id=, client_order_id=, order_id=, ticker=, game_pk=, side=, contracts=, limit_price=, status=, fill_count=, filled_cost=, fee=, raw=), record_fill(fill_id=, order_id=, ticker=, side=, count=, price=, fee=, ts=, mode=), has_intent, kv_get/kv_set/kv_del.
- mlb_core.storage.read_bytes(key) for GCS reads (goalie cache, NBA injury pointer/CSV).
- nhl/data/rotowire_lineups.py — CACHE_KEY "EVSweep/nhl_games/confirmed_goalies.json", payload {"fetched_at", "day", "confirmed": {team_abbrev: goalie name}}; CACHE_MAX_AGE_MIN=120.
- nba/data/injury_bank.py — LATEST pointer "NBA/injuries/espn/latest.json" {hash, key, fetched_at, checked_at, rows}; snapshot CSV at pointer["key"] with columns team_abbrev, espn_player_id, player, status, detail, updated. Classified statuses: Out, Doubtful, Questionable, Day-To-Day, Probable, Other. UNCERTAIN = {Questionable, Day-To-Day, Doubtful}.

## Files to create

### 1. ev/novig/maker_venue.py — resting paper placement
Class MakerPaperVenue(client, paper_legs=None): client is a PAPER NovigClient (trading key).
- set_legs(dict), paper_leg(prod_leg) via leg_key.
- place_resting(prod_leg, *, intent_id, side, price, contracts_units) -> dict:
  - paper leg lookup; missing -> {"status": "NO_MARKET", "client_id": cid, "order_id": None, "error": ...} and NO request sent.
  - qty = int(round(contracts_units * UNIT)) (contracts_units are $1-payout units, == maker.MakerDecision.contracts); qty <= 0 -> ERROR dict.
  - outcome_id = paper leg over_id if side=="yes" else under_id.
  - cid = uuid5(NAMESPACE_URL, "ev-novig-maker/" + intent_id) as string (own helper client_id_for_maker).
  - resp = client.place_order(outcome_id, snap_price(price, "down"), qty, "PO", client_id=cid). Post-only: a maker bid must never cross/take. (If the venue rejects PO, the error surfaces; do NOT fall back to IOC/GTC.)
  - NovigAPIError with status < 500 -> {"status": "ERROR", ...} (definite rejection). Status >= 500 or requests.RequestException/OSError -> reconcile via fills_for(cid): fills found -> {"status": "OPEN", "reconciled": True, ...}; none -> {"status": "UNKNOWN", ...} and NEVER resend.
  - success -> {"status": "OPEN", "order_id": resp orderId/id, "client_id": cid, "paper_market_id": ..., "qty": qty, "price": snapped string, "raw": resp}.
- cancel(order_id) -> client.cancel_order(order_id) (return dict; let exceptions propagate to caller).
- get_order(order_id) passthrough.
- list_open_orders() -> list of raw order dicts: page client.list_orders() following "next" with {"after": next} up to 5 pages, collect items.
- fills_for(client_id) -> list of raw fill dicts: page client.fills() following "next" up to 5 pages, filter clientId == client_id (same pattern as paper_orders._fills_for).
- Module docstring: paper sandbox only; production refused by the client itself; no idempotency on Novig, one POST per intent, reconcile-don't-resend.
No real-money path anywhere: this module must not construct a NovigClient; it receives one.

### 2. ev/novig/maker_bank.py — the study bank (append-only, GCS via shadow_bank stores)
PREFIX = "Novig/maker_study". Chunk format mirrors shadow_bank: gzip JSONL, header {"hdr": {...}}, rows {"t": kind, "r": rec}; key f"{PREFIX}/{ET day}/{run_id}_{sha8}.jsonl.gz", write_new create-only.
Kinds: "quote_state" (one evolving record per order_id; loader keeps LAST occurrence per order_id) and "run" (one summary record per runner firing).
- bank_rows(store, rows: list[tuple[kind, dict]], run_id=None, now=None) -> {"key", "rows", "created"} or None when rows empty. Group into ONE chunk per call (day = et_day(now)).
- load_quote_states(store) -> {order_id: record}: read all chunks under PREFIX (sorted by key), apply quote_state rows in order, last wins.
- load_run_summaries(store) -> list of run records in key order.
Quote-state record shape (superset of maker_study.QUOTE_LOG_FIELDS + FILL_FIELDS + internal):
  order_id, client_id, intent_id, game_key, game_day (ET date of game), sport (league), stat, player_norm, player (display), line, side,
  t_post (ISO), t_end (ISO or None), quote_price, contracts_units, qty (Novig contracts),
  novig_bid_at_post, novig_ask_at_post, novig_spread_at_post, p_cons_at_post (SIDE prob), p_blend_at_post (SIDE prob),
  p_cons_close (SIDE prob or None), terminal_status (RESTING | FILLED | PARTIAL | CANCELLED | EXPIRED | UNKNOWN | NO_MARKET | ERROR),
  cancel_reason (str or None), fill_qty_units (float), p_fill (avg price or None), t_fill (ISO or None),
  p_cons_fill_plus_5m (or None), p_cons_fill_plus_30m (or None), p_novig_close (or None), in_news_window (bool),
  fair_floor, delta, commence (ISO).
Keep it a plain dict; helper new_quote_state(**kw) filling defaults is welcome but optional.

### 3. ev/novig/maker_runner.py — the launch driver (python -m ev.novig.maker_runner)
Mirror nba_job.py conventions (jlog JSON lines with executor_step + study="nov03", argparse main, exit codes).
MAKER_MODE = "novig_maker" (ledger mode for maker orders/fills).

Startup:
- If not maker_study.STUDY_ARMED: jlog("armed", ok=False, reason="STUDY_ARMED is False") and return 2.
- Window guard: ET today outside [WINDOW_START, WINDOW_END] -> log + return 2 (no venue constructed).
- _write_paper_env() (copy the helper from nba_job).
- Ledger(":memory:"); restore prev/day/next tables ("orders","fills","kv"); keep known set.
- Store: sb.make_store(args.store, args.bucket).
- Paper venue: trading client via ev.novig.setup (env from paper.env), positions() preflight; failure -> return 1. MakerPaperVenue(client). PaperRiskGate(props_config(), ledger, MAKER_MODE) — the mandated PaperRiskGate hook: if killed at startup, log kill_reason and return 1 (do not post; still reconcile/bank).
- Public client NovigClient("public-data").
- Liability config load_liability_config().
- Load resting state: maker_bank.load_quote_states(store); states with terminal_status RESTING/UNKNOWN/PARTIAL -> reconcile against venue: list_open_orders() (match by orderId or clientId) + fills_for(client_id): update fill_qty/p_fill; if order not open and no fills -> CANCELLED (terminal_status, t_end); if fills complete qty -> FILLED. Keep still-open ones as the active resting set. UNKNOWN with no venue trace stays UNKNOWN and its intent is never resent (dedup by intent_id AND by (game_key, player_norm, stat, side) while an UNKNOWN/RESTING state exists for it).

Candidate assembly (per league, per poll). Common output: list of dicts with leg (NovigLeg), MakerCandidate, book_fair_side sources, sharp_at_post candidates, snapshot_age_sec, commence datetime.
- NFL: snap = shadow_job.load_snapshot(); if None or age > 25 min -> league skipped this poll (log). For each event/point: lo = exec.leave_out(point) (skip None); leg = legs.get((game_key, stat, player_norm, point)); p_cons = lo["p_over"]; p_model = p_cons (ruling: NFL anchors on pure P_cons, c=0 for every NFL stat; the disagreement guard is inert for NFL by design — say so in the docstring); n_books = lo["n_books"]; disp = lo["disp"]; book_fair = point["book_fair"] (per-book OVER fairs); snapshot_age_sec = age*60.
- NHL/NBA: proj, board = xsnap.read_latest(); if proj None or age > 45 min -> skip. strips = xsnap._strip_fairs(board). For each proj row with stat in xsnap.STATS, has_line, line, p_over_model not None, commence: point = {"book_fair": strips.get(key, {})}; lo = exec.leave_out(point) (skip None — need n_books>=1 here; maker.decide enforces >=4); leg lookup; p_cons = lo["p_over"]; p_model = float(row["p_over_model"]); n_books/disp from lo; snapshot_age_sec = age*60.
- Book: kb = public_nc.get_book(leg.market_id, depth=10); bid_over = kb.best_bid(leg.over_id) (Decimal -> float or None); bid_under = kb.best_bid(leg.under_id); novig_ask_over = 1 - bid_under if bid_under is not None else None; novig_bid_over = float(bid_over) if not None else None. Book fetch failure -> skip candidate (log count).
- League-specific injected inputs:
  - NBA: injury state loaded once per poll from injury_bank pointer + CSV (csv module, no pandas): fresh iff pointer checked_at within 90 min of now. uncertain_by_team = {team_abbrev: [player_norms with status in UNCERTAIN]}. game teams parsed from game_key ("nba:YYYY-MM-DD:AWAY@HOME"). game_unresolved_q = any uncertain on either team. injury_reports_clean = fresh AND NOT game_unresolved_q... NO — decide() abstains when game_unresolved_q inside the window via the cleanliness check; set injury_reports_clean = fresh (feed usable) and game_unresolved_q separately; ALSO when feed is stale/missing set injury_reports_clean=False AND game_unresolved_q=True (fail closed both ways). news_surcharge = any uncertain player on the candidate's own team (row["team"]).
  - NHL saves: goalie cache read once per poll: confirmed = payload["confirmed"] if payload day == game's ET date and fetched_at within 120 min else {}. goalie_confirmed = norm_name(confirmed.get(row_team)) == player_norm (row_team = proj row["team"]); missing/stale -> False (fail closed; the blackout in decide() then abstains saves). NHL sog: goalie_confirmed=True (unused). news_surcharge=False for NHL (no wired feed — docstring).
  - NFL: all injected flags default (news_surcharge False, injury_reports_clean True, goalie_confirmed True).
- Only assemble candidates whose (league, stat) is in maker.STAT_CFG (others can never quote; still count them as considered? No — filter early and count skipped_unmapped).

Poll loop (args: --poll-sec default 30.0, --max-runtime-sec default 1500.0, --pace-s default 0.2, --horizon-hours default 30.0, --store/--bucket like other jobs, --leagues default "NFL,NHL,NBA"):
Loop until max_runtime elapsed:
  1. now = clock(). If PaperRiskGate killed: cancel ALL resting (venue.cancel each; mark CANCELLED with cancel_reason "paper_risk_killed:<reason>"), bank, break with exit 1.
  2. Refresh legs per league at most every 600s (load_novig_legs on public client for production legs AND on paper client for paper legs; maker_venue.set_legs(paper_legs)).
  3. Assemble candidates per league (above). Track per-game commence map across polls: if a resting quote's game commence changed vs the previous poll, or the game vanished from its league snapshot while now < commence - 5min, add game_key to status_changed set (persist lockouts in-memory: lockout_until per game via maker.lockout_until(now); requote_blocked check before posting in that game; post-news books ok := a later poll shows the game back in snapshot with n_books>=4 for the candidate — implement flag per game: after lockout set, require one poll where game present before quoting again, plus lockout time elapsed).
  4. Manage resting quotes FIRST: for each resting state: find current point for its leg in this poll's assembled data (any mode); compute p_cons_side_now (side-adjusted), sharp_now {book: side prob} from book_fair for books in SHARP_BOOKS present, n_books_now, snapshot_age_sec_now; reasons = maker.cancel_reasons(RestingQuote(...from state...), now=now, ..., status_changed_game_keys=status_changed). If reasons: venue.cancel(order_id) — CONFIRM the cancel before any replace: re-read get_order / list_open_orders and require the order no longer open; if confirm fails, mark state UNKNOWN, trip nothing, do NOT re-quote that leg this firing. On confirmed cancel: terminal_status = FILLED if fill_qty>=qty_units else PARTIAL if fill_qty>0 else CANCELLED; t_end=now; cancel_reason = ",".join(reasons). Also poll fills_for(client_id) for every resting/recently-cancelled state each cycle and update fill_qty_units/p_fill/t_fill (aggregate: units = sum(qty)/100, p_fill = total cost / units where cost per fill = float(fill["cost"]) dollars for qty Novig contracts... note paper_orders: FillRec price = cost / (qty/UNIT) i.e. dollars per $1 unit; aggregate p_fill = sum(cost)/sum(units)).
     Markout capture: for FILLED/PARTIAL states: if p_cons_fill_plus_5m is None and now >= t_fill + 5min and current point exists -> set from current p_cons_side. Same for +30m. For ALL non-terminal and terminal states: if p_cons_close is None and now >= commence - 15min and current point exists -> set p_cons_close (side prob) and p_novig_close (Novig's own side price at that moment: side ask? use side mid = (side bid+side ask)/2 from current book; if book missing leave None).
     in_news_window for a fill: True iff t_fill falls within [status_change_time - 0, +15min] of a status change in that game, or the fill happened while its game was in lockout; default False. (Track status-change times in memory; cross-firing approximation documented.)
  5. Post new quotes: for each assembled candidate: skip if a RESTING/UNKNOWN state exists for (game_key, player_norm, stat) (one resting quote per player/stat/game across sides — study hygiene); skip if requote_blocked for its game; d = maker.decide(candidate). Count modes in a histogram. Only MAKER_PAPER proceeds:
     - dedup intent: intent_id = f"mk-{ET day}-{game_key}-{player_norm}-{stat}-{side}-{bid_price:.3f}" ; if ledger.has_intent("p-" + intent_id) or an existing quote_state has this intent_id -> skip. (Prefix "p-" mirrors exec._paper_attempt's paper intent convention; record_order intent_id = "p-" + intent_id.)
     - liability: exposures = liability.ledger_exposures(ledger, ET day, MAKER_MODE) + resting exposure Exposure(game_key, player_norm, stat, cost=contracts_units * quote_price) for each resting state; res = check_liability(liability_cfg, contracts=d.contracts, price=d.bid_price, game_key=, player_norm=, exposures=, fee_charged=leg.fee_charged); if not allowed -> count REJ_LIABILITY, skip. Use res.contracts (may shrink).
     - place: ack = maker_venue.place_resting(leg, intent_id=intent_id, side=d.side, price=d.bid_price, contracts_units=res.contracts); paper_risk.note_submit_ok() on OPEN, note_submit_error() on ERROR/UNKNOWN.
     - record_order(day=ET day, mode=MAKER_MODE, intent_id="p-"+intent_id, client_order_id=ack client_id, order_id=ack order_id, ticker=ack paper_market_id or leg.market_id, game_pk=leg.game_key, side=d.side, contracts=res.contracts, limit_price=d.bid_price, status=ack status, fill_count=0, filled_cost=0, fee=0, raw=ack raw/meta).
     - write quote_state (fields above; terminal_status RESTING if ack OPEN else ack status; p_cons_at_post/p_blend_at_post side-adjusted: p_blend_side = maker.p_blend(p_cons_side, p_model_side, c_stat) using STAT_CFG c; novig bid/ask at post side-adjusted? QUOTE_LOG_FIELDS are not side-qualified: store the OVER-side book values as posted (novig_bid_at_post = candidate.novig_bid_over etc.) — NO: p_cons_at_post is explicitly "SIDE prob" per maker_study docstring ("All probabilities for a fill are on the SIDE WE BOUGHT"); for consistency store novig_bid_at_post/novig_ask_at_post as OUR SIDE's bid/ask (bid = our side's best bid, ask = our side's best ask). Document the choice in the docstring.)
  6. Bank: sb.bank(ledger, store, known=known, modes=(MAKER_MODE,)) + maker_bank.bank_rows(store, changed quote_states + nothing else). Banking failure -> log, count, exit 1 at end (mirror shadow_job: bank_errors make the firing fail).
  7. jlog a per-poll summary (candidates per league, mode histogram, posted, cancelled, resting count). Sleep poll_sec between polls (injected sleep for tests).
End: final bank; jlog("done", ...totals...); return 0 (or 1 if bank_errors or risk killed).
Also a `--once` flag: run exactly one poll cycle (used for the first live verification).

### 4. ev/novig/maker_study.py — flip ONLY:
- STUDY_ARMED = True, and update the module docstring's first paragraph + the comment on STUDY_ARMED to record: armed by Luc's launch decision 2026-11-14; the launch runner is ev.novig.maker_runner; real-money stays refused (the only client the runner builds is the paper sandbox + public read-only catalog).
- DO NOT touch maker.py's logic or its docstring parameters (its header says the module is wired into nothing — update ONLY if trivial: leave maker.py untouched; the runner docstring carries the wiring note).
- Update tests/test_novig_maker.py::test_study_config_is_the_ruling_verbatim: STUDY_ARMED is now True (assert True with comment "armed at launch 2026-11-14"). All other assertions unchanged.

### 5. tests/test_novig_maker_launch.py — new suite, all fakes, no network:
Fake paper client (records place_order calls; configurable fills/list_orders/get_order/cancel), fake public client (get_book from canned Book objects — construct ev.novig.client.Book directly), fake store = shadow_bank.DirStore(tmp_path). Cover at least:
- venue: NO_MARKET sends nothing; PO tif used; qty = units*100; snap_price applied; ambiguous 5xx with fills -> OPEN reconciled; without fills -> UNKNOWN.
- runner once-cycle with injected candidate assembly: simplest is to test run_cycle-level helpers if you structure them, OR run() with monkeypatched snapshot readers + fake clients and --once: a wide-book NHL sog candidate posts exactly one resting order, records ledger order in mode novig_maker, and banks a quote_state row with terminal_status RESTING; a second cycle posts nothing new for the same player/stat.
- cancel path: resting state + consensus drop >= 1.5pp -> venue cancel called, state CANCELLED with reason consensus_velocity_against, and only after cancel confirmation.
- kill switch: PaperRiskGate tripped -> no posts, resting cancelled.
- STUDY_ARMED gate: monkeypatch maker_study.STUDY_ARMED False -> run returns 2 and venue never constructed (inject a venue factory or assert via fake client counts).
- liability cap: tiny bankroll config -> oversized quote shrunk or rejected, never enlarged.
Structure runner code so run(args, *, store=None, public_nc=None, paper_client=None, clock=None, sleep=..., snapshot_fns=None) allows injection like nba_job.run does.

### 6. deploy/setup_novig_maker.sh — mirror deploy/setup_novig_shadow.sh + the NBA paper job spec:
- Job novig-maker-study, command python -m ev.novig.maker_runner, image default feeds image with branch-tag note (IMAGE env override), SA mlb-betting-sa, env MLB_GCS_BUCKET (plain value via --set-env-vars like the NBA job: concrete bucket from secret? The NBA job spec carries MLB_GCS_BUCKET as a plain env value and GOOGLE_CLOUD_PROJECT plain; mirror the NBA job: --set-env-vars MLB_GCS_BUCKET from ${BUCKET:?}, GOOGLE_CLOUD_PROJECT=${PROJECT_ID}, NOVIG_PAPER_TRADING_KEY_PATH=/secrets/novig/paper_trading.pem; --set-secrets NOVIG_PAPER_TRADING_KEY_ID=novig-paper-trading-key-id:latest; volume mount secret novig-paper-trading-private-key at /secrets/novig (items key latest -> path paper_trading.pem).)
- NO scheduler (unscheduled, like novig-paper-executor-nba at creation): print the manual execute command. Header comment: paper only, study window 2026-11-14..28, scheduler is a separate decision.
- memory 2Gi cpu 1 task-timeout 1800 max-retries 0.

## Hard rules
- Paper only. Never construct a production Novig client (client.py refuses it anyway); never add any real-money path; no ParlayAPI calls or credits anywhere (snapshots are read from GCS as published).
- maker.decide() is the only quoting authority: never quote a TAKER/WITNESS/ABSTAIN candidate, never two sides, never re-quote while a RESTING/UNKNOWN state exists for the same player/stat/game.
- Confirm-cancel-before-replace is mandatory.
- STUDY_ARMED flip ships in this same change; nothing else in maker_study.py changes.
- Keep the diff scoped: new files above + maker_study.py flip + the one test assertion + new test file + deploy script. Do not modify maker.py, exec.py, paper_orders.py, shadow_bank.py, or existing jobs.

## Verify before finishing (report exact output)
- ~/workspace/.pra-venv/bin/python -m pytest tests/test_novig_maker.py tests/test_novig_maker_launch.py tests/test_novig_paper_orders.py tests/test_novig_nba.py tests/test_novig_nhl.py -q (adjust file names to what exists: list tests/test_novig_* first).
- python -m py_compile on the three new modules.
