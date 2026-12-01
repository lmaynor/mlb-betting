"""
Read-only query helpers for the public API endpoints in main.py.
All queries use text() wrapper -- required for pg8000 named params (CONTEXT.md ss8).
"""
import logging
from datetime import date as _date, timedelta
from zoneinfo import ZoneInfo as _ZoneInfo
from sqlalchemy import text


def _ct_today() -> str:
    """Return today's date in US/Central as an isoformat string."""
    from datetime import datetime
    return datetime.now(_ZoneInfo("America/Chicago")).date().isoformat()


logger = logging.getLogger(__name__)


def _sport(sport) -> str:
    """Validated sport key for the bets table ('mlb' default). Raises ValueError on anything unknown, which the
    Flask routes turn into a 400 -- an unqualified call keeps returning MLB exactly as before 2026-10-14."""
    from mlb_core.tracking.bet_tracker import norm_sport
    return norm_sport(sport)


def _ensure_proj_col(engine) -> None:
    """The readers below SELECT bets.proj_mean; the API can be the first process to run after a deploy."""
    from mlb_core.tracking.bet_tracker import ensure_proj_mean_column
    ensure_proj_mean_column(engine)


def _require_api_key(request_headers: dict, site_api_key: str) -> bool:
    """Return True if the X-API-Key header matches the configured key."""
    # HTTP/2 lowercases headers -- check both forms
    key = request_headers.get("X-API-Key", "") or request_headers.get("x-api-key", "")
    return key.strip() == site_api_key


def _with_projection(rows) -> list:
    """Row dicts with `proj_mean` filled in for K / OUTS rows logged before the column existed.

    proj_k is the simulated mean strikeouts for a K row and the projected INNINGS for an OUTS row (outs = IP * 3). It is
    read only to back-fill and is not part of the response. Every other system has no stored projection before
    proj_mean, so those stay None (HR and the game markets have none at all)."""
    out = []
    for r in rows:
        d = dict(r)
        pk = d.pop("proj_k", None)
        if d.get("proj_mean") is None and pk is not None and pk == pk:
            if d.get("system") == "K":
                d["proj_mean"] = float(pk)
            elif d.get("system") == "OUTS":
                d["proj_mean"] = float(pk) * 3.0
        out.append(d)
    return out


def get_today_picks(engine, include_all: bool = False, sport: str = "mlb"):
    """Today's picks. include_all=True returns EVERY scored prediction
    (kelly_triggered false rows have stake 0) -- The Edge cockpit uses this
    so every player with a model probability is browsable, not just the
    qualified card."""
    gate = "" if include_all else "AND kelly_triggered = true "
    params = {"_today": _ct_today()}
    if sport and str(sport).strip().lower() != "all":
        sport_clause = "sport = :_sport AND "
        params["_sport"] = _sport(sport)
    else:
        sport_clause = ""
    _ensure_proj_col(engine)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, system, sport, game_date, game_pk, bet_type, player, "
            "away_team, home_team, odds, stake, model_prob, market_prob, "
            "edge, kelly_pct, kelly_triggered, result, profit, paper, notes, created_at, "
            # Added 2026-08-17 (finding C6.6): the historical fix that added
            # closing_odds/clv_pct/morning_odds/line_move_pct covered
            # get_picks and get_clv_data below but missed this third query
            # function -- the endpoint backing The Edge cockpit itself.
            "closing_odds, clv_pct, morning_odds, line_move_pct, "
            # book + the model projection (added 2026-10-16 for the MLB projections board). proj_k is read only to
            # back-fill proj_mean for K / OUTS rows logged before proj_mean existed, and is not returned.
            "book, proj_mean, proj_k "
            "FROM bets "
            f"WHERE {sport_clause}game_date = :_today {gate}"
            "ORDER BY system, created_at DESC"
        ), params).mappings().all()
    return _with_projection(rows)


def get_picks(engine, system=None, date=None, status=None, limit=50, offset=0, book=None, sport="mlb"):
    conditions = ["kelly_triggered = true"]
    params = {}
    if sport and str(sport).strip().lower() != "all":
        conditions.append("sport = :_sport")
        params["_sport"] = _sport(sport)

    if system:
        conditions.append("system = :system")
        params["system"] = system
    if book:
        conditions.append("book = :book")
        params["book"] = book

    if date == "today":
        params["_today"] = _ct_today()
        conditions.append("game_date = :_today")
    elif date == "yesterday":
        params["_yesterday"] = (_date.fromisoformat(_ct_today()) - timedelta(days=1)).isoformat()
        conditions.append("game_date = :_yesterday")
    elif date == "last7":
        params["_last7"] = (_date.fromisoformat(_ct_today()) - timedelta(days=7)).isoformat()
        conditions.append("game_date >= :_last7")
    elif date:
        conditions.append("game_date = :game_date")
        params["game_date"] = date

    if status == "pending":
        conditions.append("result IS NULL")
    elif status == "settled":
        conditions.append("result IS NOT NULL")
    elif status == "won":
        conditions.append("result = 'win'")
    elif status == "lost":
        conditions.append("result = 'loss'")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    # Capped 2026-08-17 (finding C6.14): this is the one endpoint hit on
    # every public page load and had no upper bound on caller-supplied
    # limit -- get_clv_data below already hardcodes LIMIT 2000, so the
    # pattern was known but never applied here.
    # Capped 2026-08-17 (finding C6.14): this is the one endpoint hit on
    # every public page load and had no upper bound on caller-supplied
    # limit -- get_clv_data below already hardcodes LIMIT 2000, so the
    # pattern was known but never applied here.
    params["limit"] = min(int(limit), 200)
    params["offset"] = int(offset)
    _ensure_proj_col(engine)

    sql = text(
        "SELECT id, system, sport, game_date, game_pk, bet_type, player, "
        "away_team, home_team, odds, stake, model_prob, market_prob, "
        "edge, kelly_pct, kelly_triggered, result, profit, paper, notes, created_at, book, "
        "closing_odds, clv_pct, morning_odds, line_move_pct, proj_mean, proj_k "
        f"FROM bets {where} "
        "ORDER BY game_date DESC, created_at DESC "
        "LIMIT :limit OFFSET :offset"
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    return _with_projection(rows)


def get_recent_settled(engine, limit=20, sport="mlb"):
    limit = max(1, min(int(limit), 100))
    params = {"limit": limit}
    if sport and str(sport).strip().lower() != "all":
        sport_clause = "sport = :_sport AND "
        params["_sport"] = _sport(sport)
    else:
        sport_clause = ""
    _ensure_proj_col(engine)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, system, sport, game_date, game_pk, bet_type, player, "
            "away_team, home_team, odds, stake, model_prob, market_prob, "
            "edge, kelly_pct, kelly_triggered, result, profit, paper, notes, created_at, book, "
            "closing_odds, clv_pct, morning_odds, line_move_pct, proj_mean, proj_k "
            "FROM bets "
            f"WHERE {sport_clause}result IS NOT NULL AND kelly_triggered = true AND stake > 0 "
            "ORDER BY game_date DESC, created_at DESC "
            "LIMIT :limit"
        ), params).mappings().all()
    return _with_projection(rows)


def get_pnl_sparkline(engine, days=30, system=None, sport="mlb"):
    """Daily cumulative P&L for the last N days, kelly_triggered=true only.
    Optionally scoped to a single system (e.g. "NRFI"); when omitted, covers
    all systems. Returns list of {date, daily_pnl, cum_pnl} dicts sorted
    ascending by date.
    """
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    conditions = [
        "result IS NOT NULL",
        "kelly_triggered = true",
        "stake > 0",
        "game_date >= :cutoff",
        "sport = :_sport",
    ]
    params: dict = {"cutoff": cutoff, "_sport": _sport(sport)}
    if system and str(system).strip():
        conditions.append("system = :system")
        params["system"] = str(system).strip().upper()
    where = "WHERE " + " AND ".join(conditions)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT game_date, COALESCE(SUM(profit), 0) AS daily_pnl "
            "FROM bets "
            f"{where} "
            "GROUP BY game_date "
            "ORDER BY game_date ASC"
        ), params).mappings().all()
    cum = 0.0
    out = []
    for r in rows:
        cum += float(r["daily_pnl"])
        out.append({
            "date":      r["game_date"],
            "daily_pnl": round(float(r["daily_pnl"]), 2),
            "cum_pnl":   round(cum, 2),
        })
    return out


def get_clv_data(engine, days=90, systems=None, sport="mlb"):
    """
    Returns settled, kelly-triggered bets with closing line data for CLV scatter tool.
    model_edge_pct: edge column (decimal) * 100 -> percentage like 8.2
    clv_pct: price-based CLV, percentage like 5.21 = (decimal_entry/decimal_close - 1)*100.
        Positive => we beat the close (got a better price).
    Only returns bets where closing_odds IS NOT NULL and clv_pct IS NOT NULL.
    """
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=int(days))).isoformat()

    conditions = [
        "kelly_triggered = true",
        "result IS NOT NULL",
        "result != 'void'",
        "closing_odds IS NOT NULL",
        "clv_pct IS NOT NULL",
        "game_date >= :cutoff",
        "sport = :_sport",
    ]
    params: dict = {"cutoff": cutoff, "_sport": _sport(sport)}

    if systems:
        sys_list = [s.strip().upper() for s in str(systems).split(",") if s.strip()]
        if sys_list:
            placeholders = ", ".join(f":s{i}" for i in range(len(sys_list)))
            conditions.append(f"system IN ({placeholders})")
            for i, s in enumerate(sys_list):
                params[f"s{i}"] = s

    where = "WHERE " + " AND ".join(conditions)
    sql = text(
        "SELECT system, game_date, bet_type, player, away_team, home_team, "
        "ROUND((COALESCE(edge, 0) * 100)::numeric, 2) AS model_edge_pct, "
        "ROUND(clv_pct::numeric, 2) AS clv_pct, "
        "result, odds AS opening_odds, closing_odds "
        f"FROM bets {where} "
        "ORDER BY game_date DESC "
        "LIMIT 2000"
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    return [dict(r) for r in rows]


def get_today_slate(engine):
    """
    Returns today's MLB slate with game metadata (teams, time, starters)
    and Beezy kelly-triggered picks grouped by game_pk.
    Uses MLB Stats API for schedule + DB for picks.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from mlb_core.data.lineups import get_today_schedule

    ct_now  = datetime.now(ZoneInfo("America/Chicago"))
    run_date = ct_now.date().isoformat()

    # Load today's schedule (game_pk, teams, time, probable pitchers)
    try:
        schedule = get_today_schedule(run_date)
    except Exception:
        schedule = None

    # Load today's picks from DB
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT game_pk, system, bet_type, "
            "ROUND((model_prob * 100)::numeric, 1) AS model_prob_pct, "
            "ROUND((market_prob * 100)::numeric, 1) AS market_prob_pct, "
            "ROUND((COALESCE(edge, 0) * 100)::numeric, 2) AS edge_pct, "
            "odds, result, notes, player, away_team, home_team "
            "FROM bets "
            "WHERE sport = 'mlb' AND game_date = :today AND kelly_triggered = true "
            "ORDER BY system, edge DESC NULLS LAST"
        ), {"today": run_date}).mappings().all()

    picks_by_game: dict = {}
    for r in rows:
        gpk = r["game_pk"]
        if gpk not in picks_by_game:
            picks_by_game[gpk] = []
        picks_by_game[gpk].append(dict(r))

    # Format game time UTC -> ET
    def _fmt_time(utc_str: str) -> str | None:
        if not utc_str:
            return None
        try:
            dt_utc = datetime.fromisoformat(utc_str.replace("Z", "+00:00"))
            dt_et  = dt_utc.astimezone(ZoneInfo("America/New_York"))
            h, m   = dt_et.hour, dt_et.minute
            suffix = "AM" if h < 12 else "PM"
            h12    = h % 12 or 12
            return f"{h12}:{m:02d} {suffix} ET"
        except Exception:
            return None

    games = []
    if schedule is not None and not schedule.empty:
        for _, row in schedule.iterrows():
            gpk = int(row["game_pk"])
            games.append({
                "game_pk":      gpk,
                "away_team":    str(row.get("away_team") or ""),
                "home_team":    str(row.get("home_team") or ""),
                "start_time":   _fmt_time(str(row.get("game_time_utc") or "")),
                "away_pitcher": row.get("away_pitcher_name") or None,
                "home_pitcher": row.get("home_pitcher_name") or None,
                "picks":        picks_by_game.get(gpk, []),
            })
    else:
        # Fallback: build game list from picks only (no schedule data)
        seen: set = set()
        for gpk, picks in picks_by_game.items():
            if gpk in seen:
                continue
            seen.add(gpk)
            first = picks[0]
            games.append({
                "game_pk":      gpk,
                "away_team":    str(first.get("away_team") or ""),
                "home_team":    str(first.get("home_team") or ""),
                "start_time":   None,
                "away_pitcher": None,
                "home_pitcher": None,
                "picks":        picks,
            })

    # Sort: games with picks first, then by start_time
    games.sort(key=lambda g: (0 if g["picks"] else 1, g["start_time"] or "99:99 ZZ"))

    return {
        "games":       games,
        "run_date":    run_date,
        "as_of":       ct_now.isoformat(),
        "total_picks": sum(len(g["picks"]) for g in games),
        "total_games": len(games),
    }


_SUMMARY_CACHE: dict = {}
_SUMMARY_CACHE_TTL = 60  # seconds; a rolled-up table would change freshness semantics, so the
# summary is cached in-process instead (same pattern as _GAME_ODDS_CACHE below). The OG card
# routes fetch this endpoint uncached, so repeat calls inside the window are the common case.


def get_summary_stats(engine, sport="mlb"):
    import time as _time
    sport = _sport(sport)
    hit = _SUMMARY_CACHE.get(sport)
    if hit and _time.monotonic() - hit[0] < _SUMMARY_CACHE_TTL:
        cached = hit[1]
        return {"overall": dict(cached["overall"]),
                "bySystem": [dict(r) for r in cached["bySystem"]]}
    with engine.connect() as conn:
        by_system = conn.execute(text(
            "SELECT system, "
            "COUNT(*) AS total_bets, "
            "COUNT(*) FILTER (WHERE result = 'win') AS wins, "
            "COUNT(*) FILTER (WHERE result = 'loss') AS losses, "
            "COUNT(*) FILTER (WHERE result = 'push') AS pushes, "
            "ROUND(COUNT(*) FILTER (WHERE result = 'win')::numeric / "
            "  NULLIF(COUNT(*) FILTER (WHERE result IN ('win','loss')), 0) * 100, 1) AS win_rate, "
            "ROUND((SUM(profit) / NULLIF(SUM(stake), 0) * 100)::numeric, 2) AS roi, "
            "ROUND(SUM(profit)::numeric, 2) AS total_pnl, "
            "ROUND((AVG(model_prob - market_prob) * 100)::numeric, 2) AS avg_edge "
            "FROM bets WHERE sport = :_sport AND result IS NOT NULL AND result != 'void' "
            "GROUP BY system ORDER BY roi DESC"
        ), {"_sport": sport}).mappings().all()

        overall = conn.execute(text(
            "SELECT COUNT(*) AS total_bets, "
            "ROUND(COUNT(*) FILTER (WHERE result = 'win')::numeric / "
            "  NULLIF(COUNT(*) FILTER (WHERE result IN ('win','loss')), 0) * 100, 1) AS win_rate, "
            "ROUND((SUM(profit) / NULLIF(SUM(stake), 0) * 100)::numeric, 2) AS roi, "
            "ROUND((AVG(model_prob - market_prob) * 100)::numeric, 2) AS avg_edge "
            "FROM bets WHERE sport = :_sport AND result IS NOT NULL AND result != 'void'"
        ), {"_sport": sport}).mappings().first()

    result = {
        "overall":  dict(overall) if overall else {},
        "bySystem": [dict(r) for r in by_system],
    }
    _SUMMARY_CACHE[sport] = (_time.monotonic(), result)
    return {"overall": dict(result["overall"]),
            "bySystem": [dict(r) for r in result["bySystem"]]}


def get_window_stats(engine, days: int, sport: str = "mlb") -> dict:
    """Settled-bet results over the last `days` completed Central days (game_date in [today - days, today)), one sport.

    Same bet filter as get_recent_settled (kelly_triggered, stake > 0, graded win/loss/push; voids excluded). `units` is the flat
    1u-per-bet convention the site and tweet drafter use (sum of profit / stake per bet); `roi` is stake-weighted
    (sum profit / sum stake). Both are None-safe: an empty window is all zeros with roi/win_rate None. The response echoes `days`
    so a caller talking to an older revision that ignores the parameter can tell."""
    sport = _sport(sport)
    days = int(days)
    if not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")
    today = _date.fromisoformat(_ct_today())
    since, until = (today - timedelta(days=days)).isoformat(), today.isoformat()
    with engine.connect() as conn:
        r = conn.execute(text(
            "SELECT COUNT(*) AS bets, "
            "COALESCE(SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END), 0) AS wins, "
            "COALESCE(SUM(CASE WHEN result = 'loss' THEN 1 ELSE 0 END), 0) AS losses, "
            "COALESCE(SUM(CASE WHEN result = 'push' THEN 1 ELSE 0 END), 0) AS pushes, "
            "COALESCE(SUM(profit), 0) AS profit, COALESCE(SUM(stake), 0) AS stake, "
            "COALESCE(SUM(profit / stake), 0) AS units "
            "FROM bets WHERE sport = :_sport AND result IN ('win', 'loss', 'push') AND kelly_triggered = true AND stake > 0 "
            "AND game_date >= :_since AND game_date < :_until"
        ), {"_sport": sport, "_since": since, "_until": until}).mappings().first()
    d = {k: float(v) if k in ("profit", "stake", "units") else int(v) for k, v in dict(r).items()}
    decided = d["wins"] + d["losses"]
    return {"sport": sport, "days": days, "since": since, "until": until, **d,
            "win_rate": round(100.0 * d["wins"] / decided, 1) if decided else None,
            "roi": round(100.0 * d["profit"] / d["stake"], 2) if d["stake"] else None}


# ---------------------------------------------------------------------------
# +EV terminal feed + analytics deep dive (added for the beezy.fyi v2 overhaul)
# ---------------------------------------------------------------------------
import json as _json
import re as _re
import threading as _threading
from datetime import datetime as _datetime, timezone as _timezone

_NFL_PREFIX = "EVSweep/nfl_props"
_NFL_STALE_MINUTES = 180
_EV_BANDS = [("0-3%", 0.0, 0.03), ("3-5%", 0.03, 0.05), ("5-8%", 0.05, 0.08),
             ("8-12%", 0.08, 0.12), ("12%+", 0.12, None)]
_NBOOKS_RE = _re.compile(r"\((\d+) books\)")


def _edge_frac(e):
    """edge is stored as a fraction (0.08) on most rows and already-percent (8) on a few."""
    if e is None:
        return None
    e = float(e)
    return e / 100.0 if abs(e) >= 2 else e


def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _strip_book_suffix(bet_type, book):
    bt = bet_type or ""
    tag = "_" + str(book).lower() if book else ""
    return bt[: len(bt) - len(tag)] if tag and bt.lower().endswith(tag) else bt


def _ev_mlb_rows(engine, min_ev, limit, days):
    since = (_date.fromisoformat(_ct_today()) - timedelta(days=int(days))).isoformat()
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, game_date, game_pk, player, away_team, home_team, bet_type, "
            "model_prob, market_prob, edge, kelly_pct, odds, stake, book, result, profit, "
            "notes, created_at "
            "FROM bets WHERE system = 'EV' AND sport = 'mlb' AND game_date >= :since AND edge >= :min_ev "
            "ORDER BY game_date DESC, edge DESC LIMIT :limit"
        ), {"since": since, "min_ev": float(min_ev), "limit": int(limit)}).mappings().all()
    out = []
    for r in rows:
        d = dict(r)
        notes = d.get("notes") or ""
        m = _NBOOKS_RE.search(notes)
        d["sport"] = "mlb"
        d["n_books"] = int(m.group(1)) if m else None
        d["anchored"] = "Pinnacle" in notes
        d["edge"] = _edge_frac(d.get("edge"))
        d["bet_type"] = _strip_book_suffix(d.get("bet_type"), d.get("book"))
        out.append(d)
    return out


# Sink A (a book/exchange quote beating the leave-self-out consensus of the OTHER books) rows are the one shape every
# non-MLB sport shares in the feed: NFL `book_outliers` (ev/sweep_nfl_props.py) and the NHL/NBA rows
# (ev/sweep_props_alerts.py). Frontend twin: EvBookOutlierRow in beezy-vip/lib/types.ts.
_OUTLIER_MAX_EV = 0.15      # mirrors ev.sweep_nfl_props.SINK_A_EV_CAP: a bigger "edge" is usually reference error
_OUTLIER_MIN_BOOKS = 4      # mirrors ev.sweep_nfl_props.SINK_A_MIN_BOOKS
_NFL_OUTLIER_LIVE_MINUTES = 45   # outlier-only snapshot (Kalshi blocked on Cloud Run): the sweep cycles every ~15 min


def _american_to_decimal(a):
    a = float(a)
    return 1.0 + (a / 100.0 if a > 0 else 100.0 / abs(a))


def _book_strip(raw):
    """Sink A `all_books` (ev.props._all_books) -> a clean [{book, over, under, fair}] list for the UI's line-shopping
    drawer, or None. Untrusted shape (it round-trips through JSON in GCS): anything malformed is dropped, not raised."""
    if not isinstance(raw, list):
        return None
    from ev.props import OFFSHORE_BOOKS
    out = []
    for b in raw:
        if not isinstance(b, dict) or not b.get("book") or str(b["book"]).lower() in OFFSHORE_BOOKS:
            continue                                  # offshore books are never shown, even from older stored snapshots
        over, under, fair = _f(b.get("over")), _f(b.get("under")), _f(b.get("fair"))
        ok = lambda x: x is not None and x == x and x != 0          # noqa: E731 -- finite, non-zero American price
        out.append({"book": str(b["book"]), "over": int(over) if ok(over) else None,
                    "under": int(under) if ok(under) else None,
                    "fair": round(fair, 4) if fair is not None and fair == fair else None})
    return out or None


def _outlier_row(r, sport, now, age_min=None, credible=None):
    """One raw Sink A row -> the public EvBookOutlierRow dict, or None when it cannot be shown: no usable EV/price, or
    the game has started (the quote is dead). Kick-off comes from `commence`; rows written before that column existed
    fall back to their stored minutes-to-kick minus the snapshot's age."""
    ev, american = _f(r.get("ev")), _f(r.get("american"))
    if ev is None or american is None or american == 0:
        return None
    from ev.props import OFFSHORE_BOOKS
    if str(r.get("book") or "").lower() in OFFSHORE_BOOKS:
        return None                                   # never point a reader at an offshore book (older stored rows too)
    mins_now = None
    try:
        mins_now = (_datetime.fromisoformat(str(r.get("commence"))) - now).total_seconds() / 60.0
    except Exception:  # noqa: BLE001
        stored = _f(r.get("mins_to_kick") if r.get("mins_to_kick") is not None else r.get("mins_to_start"))
        if stored is not None:
            mins_now = stored - (age_min or 0.0)
    if mins_now is None or mins_now <= 0:
        return None
    gk = r.get("game_key")
    teams = str(gk).split(":")[-1].split("@") if gk and "@" in str(gk) else []
    n_books = r.get("n_books")
    flag = r.get("flag")
    if flag is None:     # NFL rows carry no flag: use the same credibility gates the sweep's Discord alert uses
        flag = (credible if credible is not None
                else (ev <= _OUTLIER_MAX_EV and (n_books or 0) >= _OUTLIER_MIN_BOOKS))
    return {
        "sport": sport, "venue": "book", "game_key": gk, "commence": r.get("commence"),
        "mins_to_kick": round(mins_now, 1), "book": r.get("book"), "player": r.get("player"),
        "player_norm": r.get("player_norm"), "player_id": r.get("player_id"), "team": r.get("team"),
        "away_team": r.get("away") or r.get("away_team") or (teams[0] if len(teams) == 2 else None),
        "home_team": r.get("home") or r.get("home_team") or (teams[1] if len(teams) == 2 else None),
        "stat": r.get("stat"), "point": _f(r.get("point")), "side": r.get("side"),
        "american": int(american), "decimal": _f(r.get("decimal")) or round(_american_to_decimal(american), 4),
        "p_fair": _f(r.get("p_fair")), "ev": round(ev, 4), "n_books": n_books, "disp": _f(r.get("disp")),
        "flag": bool(flag), "reason": r.get("reason"),
        "all_books": _book_strip(r.get("all_books")), "books": r.get("books"),
    }


def _outlier_rows(raw, sport, min_ev, limit, now, age_min):
    rows = []
    for r in raw or []:
        row = _outlier_row(r, sport, now, age_min)
        if row is not None and row["ev"] >= min_ev:
            rows.append(row)
    rows.sort(key=lambda x: (not x["flag"], -x["ev"]))
    return rows[: int(limit)]


def _nfl_feed(min_ev, limit):
    """Shadow NFL prop sweep (ev/sweep_nfl_props.py -> latest.json). Evidence only: the sweep's own
    contract says these signals are unvalidated, so the payload carries status + freshness."""
    from mlb_core import storage as _st
    empty = {"rows": [], "count": 0, "book_outliers": [], "status": "unavailable", "as_of": None,
             "age_minutes": None, "stale": True, "summary": {}, "validated": False}
    try:
        snap = _json.loads(_st.read_bytes(_NFL_PREFIX + "/latest.json"))
    except Exception:  # noqa: BLE001 -- no sweep output yet
        return empty
    now = _datetime.now(_timezone.utc)
    ts = snap.get("ts")
    age = None
    try:
        age = (now - _datetime.fromisoformat(str(ts))).total_seconds() / 60.0
    except Exception:  # noqa: BLE001
        pass
    rows = []
    for r in snap.get("rows") or []:
        try:
            commence = _datetime.fromisoformat(str(r.get("commence")))
        except Exception:  # noqa: BLE001
            continue
        mins_now = (commence - now).total_seconds() / 60.0
        if mins_now <= 0:
            continue  # kicked off -- the quote is dead
        sides = []
        for side in ("yes", "no"):
            ev, ask = _f(r.get("ev_" + side)), _f(r.get("ask_" + side))
            if ev is not None and ask is not None:
                sides.append((ev, side, ask))
        if not sides:
            continue
        ev, side, ask = max(sides)
        flag = bool(r.get("flag"))
        if not flag and ev < min_ev:
            continue
        p_over = _f(r.get("p_over"))
        rows.append({
            "sport": "nfl", "venue": "kalshi", "ticker": r.get("ticker"), "game_key": r.get("game_key"),
            "stat": r.get("stat"), "player": r.get("player"), "team": r.get("team"),
            "strike": _f(r.get("strike")), "side": "OVER" if side == "yes" else "UNDER",
            "ask": ask, "net_ev": round(ev, 4),
            "fair_prob": None if p_over is None else round(p_over if side == "yes" else 1.0 - p_over, 4),
            "n_books": r.get("n_books"), "books": r.get("books"), "disp": _f(r.get("disp")),
            "spread": _f(r.get("spread")), "fee_mult": _f(r.get("fee_mult")),
            # pooled (adjacent half-point) consensus is a TAGGED fallback: UNVALIDATED, shown as such
            "consensus_src": r.get("consensus_src") or "exact", "interpolated": bool(r.get("interpolated")),
            "exact_n_books": r.get("exact_n_books"),
            "commence": r.get("commence"), "mins_to_kick": round(mins_now, 1),
            "flag": flag, "reason": r.get("reason"),
        })
    rows.sort(key=lambda x: (not x["flag"], -x["net_ev"]))
    rows = rows[: int(limit)]
    # Sink A: book/exchange outliers from the same pull. Present even when Kalshi blocked the cloud egress IP (rows == []).
    outliers = _outlier_rows(snap.get("book_outliers"), "nfl", min_ev, limit, now, age)
    # An outlier-only snapshot has no Kalshi leg to lean on, so hold it to the sweep's own ~15-minute cadence.
    window = _NFL_STALE_MINUTES if (snap.get("rows") or not snap.get("book_outliers")) else _NFL_OUTLIER_LIVE_MINUTES
    stale = age is None or age > window
    return {"rows": rows, "count": len(rows), "book_outliers": outliers,
            "status": "idle" if stale else "shadow_live",
            "as_of": ts, "age_minutes": None if age is None else round(age, 1), "stale": stale,
            "summary": snap.get("summary") or {}, "validated": False}


_PROPS_STALE_MINUTES = 120


def _props_feed(sport, min_ev, limit):
    """NHL/NBA soft-line alerts (ev/sweep_props_alerts.py -> EVSweep/{sport}_props/latest.json). Sportsbook quotes that
    beat the consensus of the OTHER books; evidence only, never validated. Rows whose game has started are dropped
    (the quote is dead) and the payload carries status + freshness, same contract as _nfl_feed."""
    from mlb_core import storage as _st
    empty = {"rows": [], "count": 0, "status": "unavailable", "as_of": None, "age_minutes": None,
             "stale": True, "summary": {}, "validated": False}
    try:
        snap = _json.loads(_st.read_bytes(f"EVSweep/{sport}_props/latest.json"))
    except Exception:  # noqa: BLE001 -- sweep has not produced output yet
        return empty
    now = _datetime.now(_timezone.utc)
    ts = snap.get("ts")
    age = None
    try:
        age = (now - _datetime.fromisoformat(str(ts))).total_seconds() / 60.0
    except Exception:  # noqa: BLE001
        pass
    rows = _outlier_rows(snap.get("rows"), sport, min_ev, limit, now, age)
    stale = age is None or age > _PROPS_STALE_MINUTES
    return {"rows": rows, "count": len(rows), "status": "idle" if stale else "shadow_live", "as_of": ts,
            "age_minutes": None if age is None else round(age, 1), "stale": stale,
            "summary": snap.get("summary") or {}, "validated": False}


def get_ev_scanner_feed(engine, sport="all", min_ev=0.02, limit=100, days=2):
    """+EV terminal feed. MLB: tracked system='EV' rows (real graded history, flat stake at the flagged
    price). NFL: latest shadow sweep rows (Kalshi ask vs book consensus), flagged unvalidated."""
    sport = (sport or "all").lower()
    min_ev = float(min_ev)
    limit = max(1, min(int(limit), 200))
    out = {"sport": sport, "min_ev": min_ev, "as_of": _datetime.now(_timezone.utc).isoformat(),
           "mlb": {"rows": [], "count": 0}, "nfl": None, "nhl": None, "nba": None}
    if sport in ("all", "mlb"):
        mlb = _ev_mlb_rows(engine, min_ev, limit, days)
        out["mlb"] = {"rows": mlb, "count": len(mlb)}
    if sport in ("all", "nfl"):
        out["nfl"] = _nfl_feed(min_ev, limit)
    for sp in ("nhl", "nba"):
        if sport in ("all", sp):
            out[sp] = _props_feed(sp, min_ev, limit)
    return out


# -- multi-sport prop research cockpit (/edge) ----------------------------------------------------------------------
# One unified row shape across MLB / NFL / NHL / NBA so the frontend's master-detail inspector needs no per-sport
# branching for the list: every row is a player + stat + line + the book quote being flagged, optionally with the
# player's last-10 game log vs that line (`recentForm`, mlb_core.data.cockpit_form). NFL/NHL/NBA rows come from the
# shadow sweeps (UNVALIDATED, `shadow: true`); MLB rows are today's model predictions plus tracked system='EV' alerts.
_COCKPIT_SPORTS = ("mlb", "nfl", "nhl", "nba")
_MLB_SYS_STAT = {"HR": "home_runs", "K": "strikeouts", "OUTS": "outs", "BATTER_HITS": "hits",
                 "BATTER_TB": "total_bases", "PITCHER_ER": "earned_runs", "SB": "stolen_bases"}
_MLB_BET_RE = _re.compile(r"^(?P<sys>[A-Z_]+?)_(?P<side>OVER|UNDER|\d+PLUS)_(?P<line>\d+(?:\.\d+)?)$")


def _decimal_to_american(dec):
    dec = float(dec)
    if dec <= 1.0:
        return None
    return int(round((dec - 1.0) * 100.0)) if dec >= 2.0 else int(round(-100.0 / (dec - 1.0)))


def _enrich_key(name):
    """Same folding the enrichment builder keys its players by: NFD, strip combining marks, lowercase."""
    import unicodedata
    s = unicodedata.normalize("NFD", str(name or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().strip()


def _parse_mlb_prop(bet_type):
    """'K_OVER_7.5' -> ('K', 'OVER', 7.5); '3PLUS' thresholds -> Over N-0.5; HR / HR_NO -> 0.5. None for anything that
    is not a player prop (NRFI, F5, GAME ... have no player and no game log)."""
    bt = (bet_type or "").upper()
    if bt == "HR":
        return "HR", "OVER", 0.5
    if bt == "HR_NO":
        return "HR", "UNDER", 0.5
    m = _MLB_BET_RE.match(bt)
    if not m or m.group("sys") not in _MLB_SYS_STAT:
        return None
    side, line = m.group("side"), float(m.group("line"))
    if side.endswith("PLUS"):
        side, line = "OVER", int(side[:-4]) - 0.5
    return m.group("sys"), side, line


def _cockpit_form(sport, stat, line, player, player_id):
    from mlb_core.data import cockpit_form
    try:
        return cockpit_form.recent_form(sport, stat, line, player, player_id)
    except Exception:  # noqa: BLE001 -- a bad game-log row must never take the cockpit down
        logger.exception("cockpit recent_form failed (%s %s %s)", sport, stat, player)
        return None


def _cockpit_book_row(o, sport, source):
    """A Sink A row (`_outlier_row` output) -> the unified cockpit row."""
    stat, line, side = o.get("stat"), o.get("point"), str(o.get("side") or "").upper()
    return {
        "id": f"{sport}|{o.get('game_key')}|{o.get('player_norm') or o.get('player')}|{stat}|{line}|{side}|{o.get('book')}",
        "sport": sport, "source": source, "shadow": True,
        "player": o.get("player"), "player_id": o.get("player_id"), "team": o.get("team"),
        "matchup": " @ ".join(x for x in (o.get("away_team"), o.get("home_team")) if x) or None,
        "commence": o.get("commence"), "mins_to_kick": o.get("mins_to_kick"),
        "stat": stat, "side": side, "line": line, "book": o.get("book"),
        "american": o.get("american"), "decimal": o.get("decimal"), "ev": o.get("ev"), "p_fair": o.get("p_fair"),
        "n_books": o.get("n_books"), "flag": bool(o.get("flag")), "reason": o.get("reason"),
        "all_books": o.get("all_books"), "recentForm": _cockpit_form(sport, stat, line, o.get("player"), o.get("player_id")),
    }


def _cockpit_kalshi_row(r):
    """An NFL Kalshi-ask row (`_nfl_feed` rows) -> the unified cockpit row (the ask is the price, as an American quote)."""
    ask = _f(r.get("ask"))
    american = _decimal_to_american(1.0 / ask) if ask and 0.0 < ask < 1.0 else None
    if american is None:
        return None
    gk = r.get("game_key")
    teams = str(gk).split(":")[-1].split("@") if gk and "@" in str(gk) else []
    stat, line = r.get("stat"), r.get("strike")
    return {
        "id": f"nfl|{r.get('ticker')}|{r.get('side')}", "sport": "nfl", "source": "kalshi", "shadow": True,
        "player": r.get("player"), "player_id": None, "team": r.get("team"),
        "matchup": " @ ".join(teams) if len(teams) == 2 else None,
        "commence": r.get("commence"), "mins_to_kick": r.get("mins_to_kick"),
        "stat": stat, "side": r.get("side"), "line": line, "book": "kalshi",
        "american": american, "decimal": round(1.0 / ask, 4), "ev": r.get("net_ev"), "p_fair": r.get("fair_prob"),
        "n_books": r.get("n_books"), "flag": bool(r.get("flag")), "reason": r.get("reason"), "all_books": None,
        "recentForm": _cockpit_form("nfl", stat, line, r.get("player"), None),
    }


def _sort_rows(rows, limit):
    rows.sort(key=lambda x: (not x.get("flag"), -(x.get("ev") or 0.0)))
    return rows[: int(limit)]


def _mlb_cockpit_rows(engine, min_ev, limit):
    """Today's MLB player-prop candidates: model predictions (any system with a player + line) and tracked system='EV'
    alerts, each with the Statcast enrichment (last-12 form for that stat, spray chart, EV/LA scatter) when built."""
    import json as _j
    from mlb_core import storage as _st
    today = _ct_today()
    try:
        players = _j.loads(_st.read_bytes(f"Enrich/edge/{today}.json")).get("players") or {}
    except Exception:  # noqa: BLE001 -- enrichment not built yet / transient: rows still render, just without form
        players = {}
    cands = []
    for p in get_today_picks(engine, include_all=True):
        if p.get("system") == "EV" or not p.get("player"):
            continue
        parsed = _parse_mlb_prop(p.get("bet_type"))
        ev = _edge_frac(p.get("edge"))
        if parsed is None or ev is None or ev < min_ev or p.get("result") is not None or not p.get("odds"):
            continue
        cands.append(("model", p, parsed, ev, _f(p.get("market_prob")), bool(p.get("kelly_triggered")), None))
    for p in _ev_mlb_rows(engine, min_ev, limit * 3, 0):
        if p.get("result") is not None or not p.get("player") or not p.get("odds"):
            continue
        parsed = _parse_mlb_prop(p.get("bet_type"))
        if parsed is None or p.get("edge") is None:
            continue
        cands.append(("ev_alert", p, parsed, p["edge"], _f(p.get("model_prob")), True, p.get("n_books")))
    from mlb_core.data import cockpit_form
    out = []
    for source, p, (system, side, line), ev, p_fair, flag, n_books in cands:
        stat = _MLB_SYS_STAT[system]
        american = int(p["odds"])
        en = players.get(_enrich_key(p["player"])) or {}
        rf = en.get("recent_form") or {}
        form = None
        if rf.get("stat") == stat and rf.get("games"):
            form = cockpit_form.form_from_pairs([(g.get("date"), g.get("value")) for g in rf["games"]], line)
        row = {
            "id": f"mlb|{source}|{p.get('id')}", "sport": "mlb", "source": source, "shadow": False,
            "player": p["player"], "player_id": None, "team": None,
            "matchup": " @ ".join(x for x in (p.get("away_team"), p.get("home_team")) if x) or None,
            "commence": None, "mins_to_kick": None, "stat": stat, "side": side, "line": line,
            "book": p.get("book"), "american": american, "decimal": round(_american_to_decimal(american), 4),
            "ev": round(ev, 4), "p_fair": p_fair, "n_books": n_books, "flag": flag, "reason": None, "all_books": None,
            "recentForm": form, "system": system, "bet_type": p.get("bet_type"),
            "model_prob": _f(p.get("model_prob")) if source == "model" else None,
            "spray": en.get("spray") or None, "ev_la": en.get("ev_la") or None,
        }
        out.append(row)
    return _sort_rows(out, limit)


def get_multisport_cockpit(sport="all", limit=60, engine=None, min_ev=0.02):
    """The /edge research cockpit: prop candidates for MLB, NFL, NHL and NBA in ONE row shape, each with the player's
    last-10 game log against the line (`recentForm`, None when the sport's game-log master is absent). `engine` is
    only needed for the MLB rows (a DB read); without it MLB reports status 'unavailable'. Every non-MLB row is a
    SHADOW sweep signal (unvalidated); the payload carries per-sport status/freshness exactly like /ev/feed."""
    sport = (sport or "all").lower()
    if sport != "all" and sport not in _COCKPIT_SPORTS:
        raise ValueError(f"unknown sport {sport!r}")
    limit = max(1, min(int(limit), 150))
    min_ev = float(min_ev)
    want = _COCKPIT_SPORTS if sport == "all" else (sport,)
    out = {"as_of": _datetime.now(_timezone.utc).isoformat(), "sport": sport, "min_ev": min_ev, "rows": [], "sports": {}}
    for sp in want:
        meta = {"status": "unavailable", "count": 0, "as_of": None, "age_minutes": None, "stale": True, "validated": sp == "mlb"}
        rows = []
        try:
            if sp == "mlb":
                if engine is not None:
                    rows = _mlb_cockpit_rows(engine, min_ev, limit)
                    meta.update(status="live" if rows else "idle", stale=False)
            elif sp == "nfl":
                feed = _nfl_feed(min_ev, limit)
                rows = [_cockpit_book_row(o, "nfl", "sink_a") for o in feed["book_outliers"]]
                rows += [r for r in (_cockpit_kalshi_row(k) for k in feed["rows"]) if r]
                meta.update({k: feed[k] for k in ("status", "as_of", "age_minutes", "stale")})
            else:
                feed = _props_feed(sp, min_ev, limit)
                rows = [_cockpit_book_row(o, sp, "sink_a") for o in feed["rows"]]
                meta.update({k: feed[k] for k in ("status", "as_of", "age_minutes", "stale")})
        except Exception:  # noqa: BLE001 -- one sport failing must not blank the others
            logger.exception("cockpit %s failed", sp)
            rows = []
        rows = _sort_rows(rows, limit)
        meta["count"] = len(rows)
        out["sports"][sp] = meta
        out["rows"].extend(rows)
    out["rows"].sort(key=lambda x: (not x.get("flag"), -(x.get("ev") or 0.0)))
    return out


# -- daily multi-sport projection board (ev/daily_projections.py) ----------------------------------------------------
# GET /api/public/projections?sport=nfl|nhl|nba[&market=<stat>][&limit=N][&day=YYYY-MM-DD][&date=YYYY-MM-DD]: one row per
# player x stat joining the sport's game-log projection to the market (consensus line, best prices, edge, confluence,
# Beezy Score). Served by ev.daily_projections.get_daily_projections(allow_compute=False): process cache -> the
# precomputed GCS JSON; a missing or stale board starts a BACKGROUND recompute and the request answers immediately (never
# computes inline).
#   day=   keep only the rows / games whose game starts on that America/Chicago day (a live board spans up to a week);
#   date=  the ARCHIVED board for that Central game day (each row's last pre-game state; works for today too and then
#          includes games already under way): same shape + `archive: true`, or status 'unavailable' with no rows.
_PROJ_SPORTS = ("nfl", "nhl", "nba")
_PROJ_MARKET_ALIAS = {"pts": "points", "reb": "rebounds", "ast": "assists", "3pm": "threes", "td": "anytime_td"}
_PROJ_DAY_RE = _re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PROJ_LIMIT_MAX = 1200


def _proj_day(value, name):
    """'YYYY-MM-DD' (a real calendar date) or ValueError; None/'' -> None."""
    if value is None or str(value).strip() == "":
        return None
    v = str(value).strip()
    if not _PROJ_DAY_RE.match(v):
        raise ValueError(f"{name} must be YYYY-MM-DD, got {v!r}")
    try:
        _datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"{name} is not a calendar date: {v!r}") from None
    return v


def get_sport_projections(sport, market=None, limit=300, date=None, day=None):
    """Daily projection board for one of nfl / nhl / nba (ValueError otherwise). Never raises on missing data and never
    blocks on a compute: the payload then carries status 'unavailable' with no rows. Every row is `validated: false`."""
    sport = (sport or "").lower()
    if sport not in _PROJ_SPORTS:
        raise ValueError(f"unknown sport {sport!r}; expected one of {_PROJ_SPORTS}")
    limit = max(1, min(int(limit), _PROJ_LIMIT_MAX))
    date, day = _proj_day(date, "date"), _proj_day(day, "day")
    from ev import daily_projections as _dp
    now = _datetime.now(_timezone.utc)
    empty = {"sport": sport, "engine": None, "validated": False, "status": "unavailable", "stale": True,
             "as_of": None, "age_minutes": None, "stats": [], "count": 0, "rows": [], "games": [], "summary": {},
             "gamelog_latest": None, "stale_gamelog": None, "lines_age_minutes": None, "lines_stale": False,
             "lines_source": [], "archive": bool(date)}
    if date:
        try:
            payload = _dp.get_archive(sport, date)
        except Exception:  # noqa: BLE001 -- serve the empty shape
            logger.exception("projections archive read failed for %s %s", sport, date)
            payload = None
        if not payload:
            return {**empty, "stale": False, "date": date}
        age = None
    else:
        try:
            payload = _dp.get_daily_projections(sport, limit=_dp.MAX_ROWS, allow_compute=False)
        except Exception:  # noqa: BLE001 -- serve the empty shape
            logger.exception("projections read failed for %s", sport)
            payload = None
        age = _dp.payload_age_min(payload, now) if payload else None
        if not payload:
            return empty
    rows = payload.get("rows") or []
    games = payload.get("games") or []
    if day:
        rows = [r for r in rows if _dp.ct_day(r.get("commence")) == day]
        games = [g for g in games if _dp.ct_day(g.get("start")) == day]
    if market:
        m = _PROJ_MARKET_ALIAS.get(str(market).lower(), str(market).lower())
        rows = [r for r in rows if r.get("stat") == m]
    out = {k: payload.get(k) for k in ("sport", "engine", "validated", "status", "stats", "summary", "gamelog_latest",
                                       "stale_gamelog", "lines_age_minutes", "lines_stale", "lines_source")}
    out["lines_source"] = out["lines_source"] or []
    out["lines_stale"] = bool(out["lines_stale"])
    out.update(as_of=payload.get("ts"), age_minutes=None if age is None else round(age, 1),
               stale=False if date else (age is None or age > _dp.PROJ_STALE_MINUTES), count=len(rows),
               rows=rows[:limit], games=games, validated=False, archive=bool(date))
    if date:
        out["date"] = date
    if day:
        out["day"] = day
    return out


def get_odds_board(sport, day=None, stat=None, limit=2000):
    """Full per-book prop price matrix for one of nfl / nhl / nba / mlb (ValueError otherwise): the data behind /ev/odds. One row
    per game x player x stat x line with every real book's American over / under price (`books`), NO fair value (the screen
    de-vigs the viewer's chosen reference books). Read from the precomputed GCS file (ev/odds_board.py), never computed on
    a request; a missing board answers `status: 'unavailable'` with no rows. Every row is unvalidated."""
    from ev import daily_projections as _dp
    from ev import odds_board as _ob
    sport = (sport or "").lower()
    if sport not in _ob.SPORTS:
        raise ValueError(f"unknown sport {sport!r}; expected one of {_ob.SPORTS}")
    limit = max(1, min(int(limit), 3000))
    day = _proj_day(day, "day")
    now = _datetime.now(_timezone.utc)
    empty = {"sport": sport, "validated": False, "status": "unavailable", "stale": True, "as_of": None, "age_minutes": None,
             "count": 0, "rows": [], "books": [], "offshore_books": [], "stats": [], "games": [], "lines_source": [],
             "lines_age_minutes": None, "summary": {}}
    try:
        payload = _ob.read_board(sport)
    except Exception:  # noqa: BLE001 -- serve the empty shape
        logger.exception("odds board read failed for %s", sport)
        payload = None
    if not payload:
        return empty
    age = _ob.board_age_min(payload, now)
    rows, games = payload.get("rows") or [], payload.get("games") or []
    if day:
        rows = [r for r in rows if _dp.ct_day(r.get("commence")) == day]
        games = [g for g in games if _dp.ct_day(g.get("start")) == day]
    if stat:
        rows = [r for r in rows if r.get("stat") == str(stat).lower()]
    started = now.isoformat()
    rows = [r for r in rows if str(r.get("commence")) > started]       # a cached board outlives game starts
    games = [g for g in games if str(g.get("start")) > started]
    books = sorted({b["book"] for r in rows for b in r.get("books") or []})
    status = payload.get("status")
    if not rows and status == "live":
        status = "idle"
    out = {k: payload.get(k) for k in ("sport", "status", "stats", "summary", "lines_age_minutes", "lines_source")}
    out["status"] = status
    # Stale = the BOARD is old (or has no timestamp), whether or not rows survive the filters. The only old-board case that is
    # not reported stale is a sport that is genuinely out of season (MLB offseason), where an idle board is the correct state;
    # an old board with no rows left in any other sport means the feed stopped, and saying "not stale" would hide that.
    board_old = age is None or age > _ob.STALE_MINUTES
    if board_old and not rows and sport == "mlb":
        from mlb_core.config import is_mlb_offseason
        board_old = not is_mlb_offseason()
    out.update(as_of=payload.get("ts"), age_minutes=None if age is None else round(age, 1),
               stale=board_old, count=len(rows), rows=rows[:limit], games=games,
               books=books, offshore_books=[b for b in payload.get("offshore_books") or [] if b in books], validated=False)
    out["lines_source"] = out["lines_source"] or []
    if day:
        out["day"] = day
    return out


_GAME_PROJ_CACHE: dict = {}
_GAME_PROJ_CACHE_TTL = 300  # 5 minutes


def get_game_projections(sport: str, day: str | None = None, market: str | None = None, limit: int = 300) -> dict:
    """Quantitative game-line projections (Moneyline, Spread/Puck Line, Total) for NBA / NHL, and the soccer
    Dixon-Coles match markets (1X2, totals, BTTS, double chance) for soccer.
    Reads precomputed payload from EVSweep/{sport}_games/predictions_latest.json."""
    import json as _json
    import time as _time
    sport = (sport or "").lower()
    if sport not in ("nba", "nhl", "soccer"):
        raise ValueError(f"unknown game projections sport {sport!r}; expected 'nba', 'nhl' or 'soccer'")
    limit = max(1, min(int(limit), 500))
    day = _proj_day(day, "day") if day else None
    market_filter = str(market).lower().strip() if market else None

    now = _datetime.now(_timezone.utc)
    key = f"EVSweep/{sport}_games/predictions_latest.json"

    hit = _GAME_PROJ_CACHE.get(sport)
    if hit and _time.monotonic() - hit[0] < _GAME_PROJ_CACHE_TTL:
        payload = hit[1]
    else:
        try:
            from mlb_core import storage
            if storage.exists(key):
                raw = storage.read_bytes(key)
                payload = _json.loads(raw.decode("utf-8"))
                _GAME_PROJ_CACHE[sport] = (_time.monotonic(), payload)
            else:
                payload = None
        except Exception:
            logger.exception("game projections read failed for %s", sport)
            payload = None

    empty = {
        "sport": sport, "status": "unavailable", "engine": None, "as_of": None, "age_minutes": None,
        "stale": True, "count": 0, "rows": [], "priced_games": [], "games": [], "markets": ["spread", "total", "ml"],
    }
    if not payload:
        return empty

    ts_str = payload.get("ts")
    age = None
    if ts_str:
        try:
            ts = _datetime.fromisoformat(ts_str)
            age = max(0.0, (now - ts).total_seconds() / 60.0)
        except Exception:
            pass

    rows = payload.get("rows") or []
    priced_games = payload.get("priced_games") or []
    games = payload.get("games") or []

    if market_filter and market_filter != "all":
        def _match_m(r):
            m = str(r.get("market") or r.get("stat") or r.get("system") or "").lower()
            if market_filter in ("ml", "moneyline"):
                return "moneyline" in m or "_ml" in m
            if market_filter in ("spread", "puck_line", "puckline"):
                return "spread" in m or "puck" in m
            if market_filter == "total":
                return "total" in m
            return market_filter in m
        rows = [r for r in rows if _match_m(r)]

    if day:
        from ev import daily_projections as _dp
        rows = [r for r in rows if _dp.ct_day(r.get("commence") or r.get("commence_time")) == day]
        priced_games = [g for g in priced_games if g.get("game_date") == day]

    return {
        "sport": sport,
        "status": payload.get("status", "live"),
        "engine": payload.get("engine"),
        "engine_version": payload.get("engine_version"),
        # No validated edge exists for NBA/NHL game lines: default to unvalidated even if an old payload lacks the flag.
        "validated": bool(payload.get("validated", False)),
        "label": payload.get("label") or "UNVALIDATED model estimate, not a tested edge",
        "as_of": ts_str,
        "age_minutes": None if age is None else round(age, 1),
        "stale": (bool(payload.get("stale")) or age is None or age > 90) if rows else False,
        "stale_reason": payload.get("stale_reason"),
        "count": len(rows),
        "rows": rows[:limit],
        "priced_games": priced_games,
        "games": games,
        "markets": payload.get("markets") or ["spread", "total", "ml"],
    }



_GAME_ODDS_CACHE: dict = {}
_GAME_ODDS_CACHE_TTL = 60  # seconds; the job rewrites the file every 30 min


def get_game_odds_board(sport, day=None, market=None, limit=1500):
    """Per-book NBA / NHL GAME-LINE price matrix (moneyline / spread / total): the data behind the Scanner's Game Lines tab.
    Reads the precomputed GCS file (ev/game_odds_board.py), never computed on a request. ValueError on a bad sport / day /
    market / limit. A missing file answers `status: 'unavailable'` with no rows. Games that have started are dropped at read
    time (a cached board outlives game starts); `day` is the America/New_York game day, the date inside `game_key`. Every
    row is unvalidated."""
    import time as _time
    from zoneinfo import ZoneInfo
    from ev import game_odds_board as _gob
    sport = (sport or "").lower()
    if sport not in _gob.SPORTS:
        raise ValueError(f"unknown game odds sport {sport!r}; expected one of {_gob.SPORTS}")
    mkt = str(market).lower().strip() if market else None
    if mkt == "all":
        mkt = None
    if mkt is not None and mkt not in _gob.MARKETS:
        raise ValueError(f"unknown market {market!r}; expected one of {_gob.MARKETS}")
    limit = max(1, min(int(limit), 3000))
    day = _proj_day(day, "day")
    now = _datetime.now(_timezone.utc)
    empty = {"sport": sport, "status": "unavailable", "as_of": None, "age_minutes": None, "stale": True, "validated": False,
             "lines_source": _gob.LINES_SOURCE, "count": 0, "books": [], "offshore_books": [], "games": [], "rows": [],
             "history": {}}

    hit = _GAME_ODDS_CACHE.get(sport)
    if hit and _time.monotonic() - hit[0] < _GAME_ODDS_CACHE_TTL:
        payload = hit[1]
    else:
        payload = None
        try:
            from mlb_core import storage
            key = _gob.OUT_KEY.format(sport=sport)
            if storage.exists(key):
                payload = _json.loads(storage.read_bytes(key).decode("utf-8"))
                _GAME_ODDS_CACHE[sport] = (_time.monotonic(), payload)
        except Exception:  # noqa: BLE001 -- serve the empty shape
            logger.exception("game odds board read failed for %s", sport)
            payload = None
    if not isinstance(payload, dict) or payload.get("status") == "unavailable":
        return empty

    as_of = payload.get("as_of") or payload.get("ts")
    age = None
    try:
        age = max(0.0, (now - _datetime.fromisoformat(str(as_of).replace("Z", "+00:00"))).total_seconds() / 60.0)
    except (TypeError, ValueError):
        pass
    started = now.isoformat()
    live = [r for r in payload.get("rows") or [] if str(r.get("commence")) > started]     # a cached board outlives game starts
    rows = live
    if day:
        et = ZoneInfo("America/New_York")

        def _et_day(v):
            try:
                return _datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(et).date().isoformat()
            except (TypeError, ValueError):
                return None
        rows = [r for r in rows if _et_day(r.get("commence")) == day]
    if mkt:
        rows = [r for r in rows if r.get("market") == mkt]
    stale = age is None or age > _gob.STALE_MINUTES or bool(payload.get("stale"))
    status = "awaiting_lines" if not live else ("stale" if stale else "live")
    count = len(rows)
    books = sorted({b["book"] for r in rows for b in r.get("books") or []})
    per_game: dict = {}
    for r in rows:
        g = per_game.setdefault(r.get("game_key"), {"game_key": r.get("game_key"), "away": r.get("away"),
                                                    "home": r.get("home"), "start": r.get("commence"), "n_rows": 0})
        g["n_rows"] += 1
    rows = rows[:limit]
    # price history: only the games in the returned rows (started games, other days and rows cut by `limit` take theirs along),
    # and only the requested market
    shown = {r.get("game_key") for r in rows}
    hist = payload.get("history")
    history = {k: v for k, v in hist.items()
               if isinstance(k, str) and "|" in k and k.rsplit("|", 1)[0] in shown and (not mkt or k.rsplit("|", 1)[1] == mkt)
               } if isinstance(hist, dict) else {}
    return {"sport": sport, "status": status, "as_of": as_of, "age_minutes": None if age is None else round(age, 1),
            "stale": stale, "validated": False, "lines_source": payload.get("lines_source") or _gob.LINES_SOURCE,
            "count": count, "books": books,
            "offshore_books": [b for b in payload.get("offshore_books") or [] if b in books],
            "games": sorted(per_game.values(), key=lambda g: (str(g["start"]), str(g["game_key"]))),
            "rows": rows, "history": history, "team_names": payload.get("team_names") or {}}


def _roi(profit, stake):
    return round(profit / stake * 100.0, 2) if stake else None


def get_analytics_deep_dive(engine, system=None, bankroll=1000.0, kelly_mult=1.0, cap=0.05, sport="mlb"):
    """Institutional views over settled bets.

    system scopes edge_buckets + book_leaderboard (None = every system). bankroll_curve and ev_headline
    always compare system='EV' (flat vs Kelly) against the MLB model systems. Voids are excluded from
    every ROI denominator (the stake is refunded). Kelly is the non-compounding rescale used by
    mlb.analysis.ev_kelly_bankroll: stake = clip(kelly_pct * kelly_mult, 0, cap) * bankroll, return =
    the REAL profit/stake ratio of the graded bet.

    Edge buckets and the book leaderboard are aggregated IN SQL (they are plain sums / counts /
    averages over the scoped rows); only the EV rows are still read per-row, because the bankroll
    curve is sequential per-row math and the headline counts distinct (date, game, player, market)
    tuples after Python-side book-suffix stripping. The float columns are CAST to DOUBLE PRECISION
    inside the aggregates so Postgres (where they are REAL / float4) accumulates in float8, matching
    the Python sums this replaced."""
    bankroll = float(bankroll)
    kelly_mult = max(0.0, float(kelly_mult))
    cap = max(0.0, float(cap))
    sport = _sport(sport)
    cond = "kelly_triggered = true AND stake > 0 AND result IN ('win','loss','push') AND sport = :_sport"
    params = {"_sport": sport}
    if system and str(system).strip():
        cond += " AND system = :system"
        params["system"] = str(system).strip().upper()

    # _edge_frac as a SQL expression: edge is stored as a fraction on most rows, already-percent on a few.
    ef_sql = ("CASE WHEN edge IS NULL THEN NULL "
              "WHEN ABS(edge) >= 2 THEN CAST(edge AS DOUBLE PRECISION) / 100.0 "
              "ELSE CAST(edge AS DOUBLE PRECISION) END")
    # The band CASE is generated from _EV_BANDS so the bands keep exactly one home.
    band_params = {}
    band_whens = []
    for i, (label, lo, hi) in enumerate(_EV_BANDS):
        band_params[f"band_label_{i}"] = label
        band_params[f"band_lo_{i}"] = lo
        if hi is None:
            band_whens.append(f"WHEN ef >= :band_lo_{i} THEN :band_label_{i}")
        else:
            band_params[f"band_hi_{i}"] = hi
            band_whens.append(f"WHEN ef >= :band_lo_{i} AND ef < :band_hi_{i} THEN :band_label_{i}")
    bucket_sql = (
        f"WITH scoped AS (SELECT result, stake, profit, model_prob, market_prob, clv_pct, {ef_sql} AS ef "
        f"FROM bets WHERE {cond}) "
        "SELECT band, COUNT(*) AS n, "
        "SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) AS wins, "
        "SUM(CASE WHEN result = 'loss' THEN 1 ELSE 0 END) AS losses, "
        "SUM(CAST(stake AS DOUBLE PRECISION)) AS stake_sum, "
        "SUM(CAST(COALESCE(profit, 0) AS DOUBLE PRECISION)) AS profit_sum, "
        "SUM(CAST(model_prob AS DOUBLE PRECISION)) AS mp_sum, COUNT(model_prob) AS mp_n, "
        "SUM(CAST(market_prob AS DOUBLE PRECISION)) AS kp_sum, COUNT(market_prob) AS kp_n, "
        "SUM(CAST(clv_pct AS DOUBLE PRECISION)) AS clv_sum, COUNT(clv_pct) AS clv_n "
        f"FROM (SELECT *, CASE {' '.join(band_whens)} END AS band FROM scoped) AS banded "
        "WHERE band IS NOT NULL GROUP BY band")
    leaderboard_sql = (
        f"WITH scoped AS (SELECT game_date, id, result, stake, profit, clv_pct, "
        f"LOWER(COALESCE(NULLIF(book, ''), 'unknown')) AS book_key, {ef_sql} AS ef "
        f"FROM bets WHERE {cond}), "
        "agg AS (SELECT book_key, COUNT(*) AS n, "
        "SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) AS wins, "
        "SUM(CASE WHEN result = 'loss' THEN 1 ELSE 0 END) AS losses, "
        "SUM(CAST(stake AS DOUBLE PRECISION)) AS stake_sum, "
        "SUM(CAST(COALESCE(profit, 0) AS DOUBLE PRECISION)) AS profit_sum, "
        "SUM(CAST(COALESCE(profit, 0) AS DOUBLE PRECISION) / CAST(stake AS DOUBLE PRECISION)) AS units_sum, "
        "SUM(CAST(clv_pct AS DOUBLE PRECISION)) AS clv_sum, COUNT(clv_pct) AS clv_n, "
        "SUM(ef) AS ef_sum, COUNT(ef) AS ef_n, MIN(game_date) AS first_date "
        "FROM scoped GROUP BY book_key), "
        "firsts AS (SELECT a.book_key AS book_key, MIN(s.id) AS first_id FROM agg a "
        "JOIN scoped s ON s.book_key = a.book_key AND s.game_date = a.first_date GROUP BY a.book_key) "
        "SELECT a.book_key, a.n, a.wins, a.losses, a.stake_sum, a.profit_sum, a.units_sum, "
        "a.clv_sum, a.clv_n, a.ef_sum, a.ef_n "
        "FROM agg a JOIN firsts f ON f.book_key = a.book_key "
        "ORDER BY a.n DESC, a.first_date, f.first_id")
    ev_sql = ("SELECT id, system, game_date, game_pk, bet_type, player, odds, stake, model_prob, "
              "market_prob, edge, kelly_pct, result, profit, book, clv_pct FROM bets "
              "WHERE system IN ('EV') AND sport = :_sport AND stake > 0 AND result IN ('win','loss','push') "
              "ORDER BY game_date, id")
    model_sql = ("SELECT game_date, COALESCE(SUM(profit), 0) AS pnl FROM bets WHERE system <> 'EV' "
                 "AND sport = :_sport AND kelly_triggered = true AND stake > 0 AND result IN ('win','loss','push') "
                 "GROUP BY game_date ORDER BY game_date")
    counts_sql = ("SELECT COUNT(*) AS logged, "
                  "COUNT(*) FILTER (WHERE result = 'win') AS wins, "
                  "COUNT(*) FILTER (WHERE result = 'loss') AS losses, "
                  "COUNT(*) FILTER (WHERE result = 'push') AS pushes, "
                  "COUNT(*) FILTER (WHERE result = 'void') AS voids, "
                  "COUNT(*) FILTER (WHERE result IS NULL) AS pending, "
                  "MIN(game_date) AS first_date, MAX(game_date) AS last_date "
                  "FROM bets WHERE system = 'EV' AND sport = :_sport")
    with engine.connect() as conn:
        band_rows = {r["band"]: r for r in conn.execute(text(bucket_sql), {**params, **band_params}).mappings().all()}
        lb_rows = conn.execute(text(leaderboard_sql), params).mappings().all()
        sp = {"_sport": sport}
        ev_rows = [dict(r) for r in conn.execute(text(ev_sql), sp).mappings().all()]
        model_days = [dict(r) for r in conn.execute(text(model_sql), sp).mappings().all()]
        counts = dict(conn.execute(text(counts_sql), sp).mappings().first() or {})

    # a) edge buckets ---------------------------------------------------------
    buckets = []
    for label, lo, hi in _EV_BANDS:
        r = band_rows.get(label)
        if r is None:
            buckets.append({"bucket": label, "n": 0, "wins": 0, "losses": 0, "hit_rate": None,
                            "avg_model_prob": None, "avg_market_prob": None, "roi_pct": None,
                            "mean_clv": None})
            continue
        wins, losses = int(r["wins"]), int(r["losses"])
        buckets.append({
            "bucket": label, "n": int(r["n"]), "wins": wins, "losses": losses,
            "hit_rate": round(wins / (wins + losses) * 100, 1) if wins + losses else None,
            "avg_model_prob": round(r["mp_sum"] / r["mp_n"] * 100, 1) if r["mp_n"] else None,
            "avg_market_prob": round(r["kp_sum"] / r["kp_n"] * 100, 1) if r["kp_n"] else None,
            "roi_pct": _roi(r["profit_sum"], r["stake_sum"]),
            "mean_clv": round(r["clv_sum"] / r["clv_n"], 2) if r["clv_n"] else None,
        })

    # b) book leaderboard -------------------------------------------------------
    # The query returns the books in the old Python order: count DESC, ties by first appearance
    # in (game_date, id) order.
    leaderboard = []
    for r in lb_rows:
        wins, losses = int(r["wins"]), int(r["losses"])
        leaderboard.append({
            "book": r["book_key"], "n": int(r["n"]), "wins": wins,
            "hit_rate": round(wins / (wins + losses) * 100, 1) if wins + losses else None,
            "roi_pct": _roi(r["profit_sum"], r["stake_sum"]),
            "profit_units": round(r["units_sum"], 2),
            "mean_clv": round(r["clv_sum"] / r["clv_n"], 2) if r["clv_n"] else None,
            "avg_edge": round(r["ef_sum"] / r["ef_n"] * 100, 2) if r["ef_n"] else None,
        })

    # c) bankroll curve (EV flat vs EV Kelly vs MLB model systems) -----------------
    days_map = {}
    flat_pnl = flat_stake = kelly_pnl = kelly_stake_total = 0.0
    for r in ev_rows:
        stake, profit = float(r["stake"]), float(r["profit"] or 0)
        ratio = profit / stake
        kp = _f(r.get("kelly_pct"))
        k_stake = min(max((kp or 0.0) * kelly_mult, 0.0), cap) * bankroll
        d = days_map.setdefault(r["game_date"], {"flat": 0.0, "kelly": 0.0, "models": 0.0})
        d["flat"] += ratio * 100.0
        d["kelly"] += ratio * k_stake
        flat_pnl += ratio * 100.0
        flat_stake += 100.0
        kelly_pnl += ratio * k_stake
        kelly_stake_total += k_stake
    for m in model_days:
        days_map.setdefault(m["game_date"], {"flat": 0.0, "kelly": 0.0, "models": 0.0})["models"] += float(m["pnl"])
    curve, cf, ck, cm = [], 0.0, 0.0, 0.0
    for day in sorted(days_map):
        d = days_map[day]
        cf += d["flat"]
        ck += d["kelly"]
        cm += d["models"]
        curve.append({"date": day, "ev_flat_pnl": round(d["flat"], 2), "ev_kelly_pnl": round(d["kelly"], 2),
                      "models_pnl": round(d["models"], 2), "ev_flat_cum": round(cf, 2),
                      "ev_kelly_cum": round(ck, 2), "models_cum": round(cm, 2)})

    # d) EV headline ---------------------------------------------------------------
    unique = {(r["game_date"], r.get("game_pk"), r.get("player"), _strip_book_suffix(r.get("bet_type"), r.get("book")))
              for r in ev_rows}
    graded = len(ev_rows)
    headline = {
        "logged": int(counts.get("logged") or 0), "graded": graded,
        "wins": int(counts.get("wins") or 0), "losses": int(counts.get("losses") or 0),
        "pushes": int(counts.get("pushes") or 0), "voids": int(counts.get("voids") or 0),
        "pending": int(counts.get("pending") or 0),
        "first_date": counts.get("first_date"), "last_date": counts.get("last_date"),
        "flat_stake_unit": 100.0, "flat_roi_pct": _roi(flat_pnl, flat_stake),
        "flat_pnl_dollars": round(flat_pnl, 2),
        "bankroll": bankroll, "kelly_mult": kelly_mult, "kelly_cap": cap,
        "kelly_roi_pct": _roi(kelly_pnl, kelly_stake_total),
        "kelly_pnl_dollars": round(kelly_pnl, 2),
        "kelly_ending_bankroll": round(bankroll + kelly_pnl, 2),
        "unique_props_graded": len(unique),
        "voids_excluded_from_roi": True,
    }
    return {"edge_buckets": buckets, "book_leaderboard": leaderboard, "bankroll_curve": curve,
            "ev_headline": headline, "system": params.get("system")}
