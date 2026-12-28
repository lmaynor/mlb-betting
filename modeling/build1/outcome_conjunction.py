"""Change C: Open-as-of reconstruction of the served NBA outcome model (hier_v1 + MOD-02 blend)
and close-predictor + outcome-model conjunction fire rule.

Strict open-as-of discipline:
  - Player boxscores, league StatContext, and TeamGames use ONLY games with
    prior_boxscore_end_utc = game_date_time + 3h <= open_upd_utc.
  - Official NBA injury reports use ONLY report versions with ts_utc <= open_upd_utc.
  - Opening game spreads (when present) use ONLY is_open quotes with upd_utc <= open_upd_utc.
  - Blending uses `p_open` (the open quote's Shin fair probability) and the exact MOD-02
    `BLEND_C_BY_SPORT_STAT["nba"]` weights from PR #370 (`6d717ba`).
  - Families whose MOD-02 blend weight is 0.00 (`assists`, `pr`, `pa`, `ra`, `steals`) are
    marked conjunction-unavailable with the explicit reason (never approximated with future data).
"""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path

import numpy as np
import pandas as pd

from ev import daily_projections as DP
from mlb_core.data import cockpit_form as cf
from nba.data import espn_injuries as EI
from nba.props import hierarchical as _hier
from nba.props import team_context as _tc
from modeling.build1.crosswalks import canon_nba_team
from modeling.build1.datasets import BOXSCORE_DURATION_HOURS, CLIP, _select_open_injury_versions
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_nba_outside_assets, load_series
from modeling.build1.models import grade_bet_rule

# Exact MOD-02 NBA blend weights (PR #370, commit 6d717ba)
MOD02_BLEND_C_NBA: dict[str, float] = {
    "threes": 0.07,
    "rebounds": 0.14,
    "assists": 0.00,
    "ra": 0.00,
    "pr": 0.00,
    "pa": 0.00,
    "pra": 0.06,
    "points": 0.06,
    "steals": 0.00,
    "blocks": 0.03,
}

SERIES_TO_ENGINE_STAT: dict[str, str] = {
    "nba/props/points": "points",
    "nba/props/rebounds": "rebounds",
    "nba/props/assists": "assists",
    "nba/props/threes": "threes",
    "nba/props/points-assists-rebounds": "pra",
    "nba/props/points-rebounds": "pr",
    "nba/props/points-assists": "pa",
    "nba/props/rebounds-assists": "ra",
    "nba/props/steals": "steals",
    "nba/props/blocks": "blocks",
}

MOD02_CONJUNCTION_MIN_EDGE = 0.02


def conjunction_availability(series: str) -> tuple[bool, str, float]:
    """Return (available, reason, mod02_c) for a family under MOD-02."""
    stat = SERIES_TO_ENGINE_STAT.get(series)
    if stat is None:
        return False, f"No MOD-02 engine stat mapping for {series}", 0.0
    c = float(MOD02_BLEND_C_NBA.get(stat, 0.0))
    if c <= 0.0:
        return (
            False,
            f"MOD-02 served blend weight c=0.00 for nba/{stat} (level-only / unserved outcome blend)",
            c,
        )
    return True, "ok", c


def _build_hoopr_cockpit_rows(pb_real: pd.DataFrame) -> tuple[dict[int, list[dict]], dict[int, list[int]], pd.DataFrame]:
    """Convert hoopR player_boxscores into chronologically sorted cockpit-shaped row dicts per athlete_id."""
    played = pb_real[(~pb_real["did_not_play"].fillna(False).astype(bool)) & pb_real["minutes"].notna()].copy()
    played["athlete_id"] = played["athlete_id"].astype(int)
    played["game_id"] = played["game_id"].astype(int)
    played["pb_tip_utc"] = pd.to_datetime(played["game_date_time"], utc=True, errors="coerce")
    played["pb_end_utc"] = played["pb_tip_utc"] + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    played = played[played["pb_end_utc"].notna()].copy()
    played["pb_end_ns"] = played["pb_end_utc"].astype("int64")
    played["team_c"] = played["team_abbreviation"].map(canon_nba_team)
    played["opp_c"] = played["opponent_team_abbreviation"].map(canon_nba_team)
    played["g_date_str"] = played["game_date"].astype(str).str[:10]
    played = played.sort_values(["pb_end_ns", "game_id", "athlete_id"], kind="mergesort").reset_index(drop=True)

    # Season start year in hoopR: e.g. 2024-25 has season == 2025 -> season_year = 2024
    dt = pd.to_datetime(played["g_date_str"])
    played["season_year"] = np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1).astype(int)

    cols_num = [
        "minutes", "points", "rebounds", "assists",
        "three_point_field_goals_made", "three_point_field_goals_attempted",
        "free_throws_made", "free_throws_attempted",
        "field_goals_made", "field_goals_attempted",
        "steals", "blocks", "fouls",
    ]
    for c in cols_num:
        if c in played.columns:
            played[c] = pd.to_numeric(played[c], errors="coerce")

    by_ath: dict[int, list[dict]] = {}
    by_ns: dict[int, list[int]] = {}

    for r in played.itertuples(index=False):
        aid = int(r.athlete_id)
        rec = {
            "player_id": aid,
            "game_id": int(r.game_id),
            "_date": str(r.g_date_str),
            "_sort": str(r.g_date_str),
            "season_year": int(r.season_year),
            "team_abbr": str(r.team_c) if r.team_c else None,
            "_opp": str(r.opp_c) if r.opp_c else None,
            "position": str(r.athlete_position_abbreviation) if getattr(r, "athlete_position_abbreviation", None) else "",
            "minutes": float(r.minutes) if np.isfinite(r.minutes) else float("nan"),
            "points": float(r.points) if np.isfinite(r.points) else float("nan"),
            "rebounds": float(r.rebounds) if np.isfinite(r.rebounds) else float("nan"),
            "assists": float(r.assists) if np.isfinite(r.assists) else float("nan"),
            "three_points_made": float(r.three_point_field_goals_made) if np.isfinite(r.three_point_field_goals_made) else float("nan"),
            "three_points_attempted": float(r.three_point_field_goals_attempted) if np.isfinite(r.three_point_field_goals_attempted) else float("nan"),
            "free_throws_made": float(r.free_throws_made) if np.isfinite(r.free_throws_made) else float("nan"),
            "free_throws_attempted": float(r.free_throws_attempted) if np.isfinite(r.free_throws_attempted) else float("nan"),
            "field_goals_made": float(r.field_goals_made) if np.isfinite(r.field_goals_made) else float("nan"),
            "field_goals_attempted": float(r.field_goals_attempted) if np.isfinite(r.field_goals_attempted) else float("nan"),
            "steals": float(r.steals) if np.isfinite(r.steals) else float("nan"),
            "blocks": float(r.blocks) if np.isfinite(r.blocks) else float("nan"),
            "fouls": float(r.fouls) if np.isfinite(r.fouls) else float("nan"),
            "pb_end_ns": int(r.pb_end_ns),
        }
        by_ath.setdefault(aid, []).append(rec)
        by_ns.setdefault(aid, []).append(int(r.pb_end_ns))

    return by_ath, by_ns, played


class _SafeOpenTeamGames:
    """Wrapper around TeamGames enforcing team-game date < min(target_day, (open_utc - 3h).date())."""

    def __init__(self, tg: _tc.TeamGames, cutoff_day: str):
        self._tg = tg
        self._cut = cutoff_day

    def pool_factor(self, rows: list, team: str, opp: str, day: str, gamma: float = 1.0) -> float:
        return self._tg.pool_factor(rows, team, opp, min(day, self._cut), gamma)

    def shotmaking_factor(self, rows: list, team: str, opp: str, day: str, gamma: float = 1.0) -> float:
        return self._tg.shotmaking_factor(rows, team, opp, min(day, self._cut), gamma)


class _OpenAsofLogs(DP.GameLogs):
    """GameLogs stub supplying pre-built as-of StatContext, TeamGames, role boosts, and open spreads."""

    def __init__(self, team_games, ctx_by_stat: dict[str, DP.StatContext]):
        super().__init__("nba", {"all": {}})
        self._tg = team_games
        self._pre_ctx = ctx_by_stat
        self.boosts: dict[str, dict] = {}
        self.spreads: dict[str, float] = {}
        self.nba_replay = False  # `prior` is already pre-sliced strictly <= open_upd_utc!
        self._safe_tg_day: str | None = None

    def context(self, stat: str, as_of: str | None = None) -> DP.StatContext:
        return self._pre_ctx.get(stat) or DP.StatContext()

    def nba_team_games(self):
        if self._safe_tg_day is not None:
            return _SafeOpenTeamGames(self._tg, self._safe_tg_day)
        return self._tg

    def nba_role_boosts(self, team: str | None, as_of: str | None) -> dict:
        return self.boosts.get(team or "", {})

    def nba_spread(self, game_key: str | None) -> float | None:
        return self.spreads.get(game_key)


def _load_open_spread_map(nba_gm: pd.DataFrame, cache_dir: Path) -> dict[int, tuple[int, float]]:
    """Map game_id -> (spread_open_ns, |open_spread_line|) from BettingPros nba/games/spread."""
    try:
        sp = load_series(
            "nba/games/spread",
            cache_dir=cache_dir,
            columns=["event_id", "line", "side", "is_open", "updated"],
        )
    except Exception:
        return {}
    if len(sp) == 0:
        return {}
    op = sp[sp["is_open"].fillna(False).astype(bool)].copy()
    op["upd_utc"] = pd.to_datetime(op["updated"], utc=True, errors="coerce", format="mixed")
    op["line"] = pd.to_numeric(op["line"], errors="coerce")
    op = op[op["upd_utc"].notna() & op["line"].notna()].sort_values("upd_utc", kind="mergesort")
    op = op.drop_duplicates("event_id", keep="first")
    gm_ok = nba_gm[nba_gm["game_id"].notna()][["event_id", "game_id"]].drop_duplicates("event_id")
    m = op.merge(gm_ok, on="event_id", how="inner")
    return {
        int(r.game_id): (int(r.upd_utc.value), abs(float(r.line)))
        for r in m.itertuples(index=False)
    }


def _build_month_contexts(
    by_ath: dict[int, list[dict]],
    by_ns: dict[int, list[int]],
    cutoff_ns: int,
    stats_needed: tuple[str, ...],
) -> dict[str, DP.StatContext]:
    """Build StatContext for each stat using ONLY games strictly with pb_end_ns < cutoff_ns."""
    trunc: dict[str, list[dict]] = {}
    for aid, rows in by_ath.items():
        idx = bisect_right(by_ns[aid], cutoff_ns - 1)
        if idx > 0:
            # Keep last 2 seasons worth (at most ~170 rows) matching production HISTORY_SEASONS=2
            trunc[str(aid)] = rows[max(0, idx - 170) : idx]
    gl = DP.GameLogs("nba", {"all": trunc})
    return {st: gl._build_context(st, None) for st in stats_needed}


class OpenAsofOutcomeEngine:
    """Strictly open-as-of reconstructor for the served MOD-02 NBA outcome model."""

    def __init__(self, cache_dir: Path = DEFAULT_CACHE_DIR, out_dir: Path = Path("docs/analysis/modeling_build1")):
        self.cache_dir = Path(cache_dir)
        assets = load_nba_outside_assets(cache_dir=self.cache_dir)
        pb = assets["player_boxscores"]
        pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
        pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
        pb_real["game_id"] = pb_real["game_id"].astype(int)

        self.by_ath, self.by_ns, played = _build_hoopr_cockpit_rows(pb_real)

        # Team-game index for TeamGames (used for assists shotmaking_factor)
        tg_idx = {str(aid): rows for aid, rows in self.by_ath.items()}
        self.team_games = _tc.TeamGames(tg_idx)

        # Team rosters (active team players per game_id from boxscores, same as datasets.py)
        self.pt_map = (
            pb_real[["game_id", "athlete_id", "team_abbreviation"]]
            .drop_duplicates(["game_id", "athlete_id"])
            .assign(team_c=lambda x: x["team_abbreviation"].map(canon_nba_team))
            .set_index(["game_id", "athlete_id"])["team_c"]
            .to_dict()
        )
        tg_h = pb_real[pb_real["home_away"] == "home"].drop_duplicates("game_id")[["game_id", "game_date", "team_abbreviation"]]
        tg_a = pb_real[pb_real["home_away"] == "away"].drop_duplicates("game_id")[["game_id", "team_abbreviation"]]
        gb = tg_h.merge(tg_a, on="game_id", suffixes=("_h", "_a"))
        gb["hc"] = gb["team_abbreviation_h"].map(canon_nba_team)
        gb["ac"] = gb["team_abbreviation_a"].map(canon_nba_team)
        gb["gd"] = gb["game_date"].astype(str).str[:10]
        self.game_teams = {int(r.game_id): (str(r.gd), str(r.hc), str(r.ac)) for r in gb.itertuples(index=False)}

        # Recent team players lookup: for any (team_c, open_ns), last 20 games per player <= open_ns
        self.team_players: dict[str, set[int]] = {}
        for aid, rows in self.by_ath.items():
            for r in rows:
                if r["team_abbr"]:
                    self.team_players.setdefault(r["team_abbr"], set()).add(aid)

        # Official injury reports cache
        res_cache = self.cache_dir / "nba_official_injuries_resolved.parquet"
        self.reports_res = pd.read_parquet(res_cache) if res_cache.exists() else pd.DataFrame()
        if len(self.reports_res):
            self.reports_res["game_date"] = pd.to_datetime(self.reports_res["game_date"])
            self.reports_res["ts_utc"] = pd.to_datetime(self.reports_res["ts_utc"], utc=True, errors="coerce")

        # Open game spreads
        gm_path = out_dir / "game_matches_nba.csv"
        nba_gm = pd.read_csv(gm_path) if gm_path.exists() else pd.DataFrame()
        self.open_spreads = _load_open_spread_map(nba_gm, self.cache_dir) if len(nba_gm) else {}

        self._month_ctx_cache: dict[tuple[str, tuple[str, ...]], dict[str, DP.StatContext]] = {}

    def _get_month_ctx(self, month: str, cutoff_ns: int, stats_needed: tuple[str, ...]) -> dict[str, DP.StatContext]:
        key = (month, stats_needed)
        if key not in self._month_ctx_cache:
            self._month_ctx_cache[key] = _build_month_contexts(self.by_ath, self.by_ns, cutoff_ns, stats_needed)
        return self._month_ctx_cache[key]

    def score_frame(self, df: pd.DataFrame, series: str) -> pd.DataFrame:
        """Score `df` with open-as-of served outcome probabilities `p_outcome_model` and `p_outcome_blend`."""
        stat = SERIES_TO_ENGINE_STAT[series]
        c_blend = float(MOD02_BLEND_C_NBA.get(stat, 0.0))
        avail, reason, _ = conjunction_availability(series)

        n = len(df)
        p_model_arr = np.full(n, np.nan, dtype=float)
        p_blend_arr = np.full(n, np.nan, dtype=float)
        max_pb_ns_arr = np.full(n, -1, dtype="int64")

        if n == 0:
            return pd.DataFrame(
                {
                    "p_outcome_model": p_model_arr,
                    "p_outcome_blend": p_blend_arr,
                    "outcome_conj_available": np.full(n, avail, dtype=bool),
                },
                index=df.index,
            )

        op_ts = pd.to_datetime(df["open_upd_utc"], utc=True, errors="coerce")
        if op_ts.isna().any():
            raise ValueError("open_upd_utc contains NaT")
        op_ns_arr = op_ts.astype("int64").to_numpy()
        g_dates = df["g_date"].astype(str).str[:10].to_numpy()

        # Stats needed in StatContext
        members = _hier.COMBOS.get(stat)
        needed_stats = tuple(sorted(set((members or (stat,)) + (("threes",) if stat == "points" or (members and "points" in members) else ()))))

        # Precompute monthly cutoffs strictly < min(open_upd_utc) in each month
        months = pd.Series(g_dates).str[:7].to_numpy()
        month_cutoffs: dict[str, int] = {}
        for mo in np.unique(months):
            min_op_ns = int(op_ns_arr[months == mo].min())
            mo_start_ns = int(pd.Timestamp(f"{mo}-01T00:00:00Z").value)
            month_cutoffs[str(mo)] = min(min_op_ns, mo_start_ns)

        # Pre-select official injury reports <= open_upd_utc per unique (game_id, team, open_ns)
        q_recs = []
        row_inj_keys: list[tuple[int, str, int] | None] = []
        for r, o_ns in zip(df.itertuples(index=False), op_ns_arr):
            gid = int(r.game_id)
            aid = int(r.native_id)
            tm = self.pt_map.get((gid, aid))
            gt = self.game_teams.get(gid)
            if tm is None or gt is None:
                row_inj_keys.append(None)
                continue
            gd_str, hc, ac = gt
            opp = ac if tm == hc else hc
            row_inj_keys.append((gid, tm, int(o_ns)))
            q_recs.append((gid, tm, opp, gd_str, int(o_ns)))

        absences_by_key: dict[tuple[int, str, int], dict[str, float]] = {}
        if q_recs and len(self.reports_res):
            qdf = pd.DataFrame(q_recs, columns=["game_id", "team", "opp", "date", "open_ns"]).drop_duplicates()
            needed_dates = set(qdf["date"].unique())
            rep_sub = self.reports_res[self.reports_res["game_date"].dt.strftime("%Y-%m-%d").isin(needed_dates)]
            if len(rep_sub):
                _, listing = _select_open_injury_versions(rep_sub, qdf)
                for r in listing.itertuples(index=False):
                    w = float(EI.STATUS_ABSENCE_PROB.get(str(r.status), 0.0))
                    if w > 0:
                        k = (int(r.game_id), str(r.team), int(r.open_ns))
                        abs_d = absences_by_key.setdefault(k, {})
                        pn = str(int(r.espn_id))
                        abs_d[pn] = max(w, abs_d.get(pn, 0.0))

        boost_cache: dict[tuple[str, int, tuple], dict[str, float]] = {}

        def _team_boosts(team: str, o_ns: int, absences: dict[str, float]) -> dict[str, float]:
            if not team or not absences:
                return {}
            key = (team, o_ns, tuple(sorted(absences.items())))
            if key in boost_cache:
                return boost_cache[key]
            # Build strictly open-as-of team_rows for teammates on `team`
            cutoff_45d_ns = o_ns - 45 * 86400 * 1_000_000_000
            t_rows: dict[str, list[dict]] = {}
            for aid in self.team_players.get(team, ()):
                ns_list = self.by_ns.get(aid, [])
                idx = bisect_right(ns_list, o_ns)
                if idx <= 0:
                    continue
                last_r = self.by_ath[aid][idx - 1]
                if last_r["pb_end_ns"] < cutoff_45d_ns or last_r["team_abbr"] != team:
                    continue
                t_rows[str(aid)] = self.by_ath[aid][max(0, idx - 60) : idx]
            b = _hier.compute_vacated_shares(
                t_rows,
                absences,
                as_of=None,
                eta_scale=DP.NBA_FEATURES["eta_scale"],
                eta_off=DP.NBA_FEATURES["eta_off"],
            )["boost"]
            boost_cache[key] = b
            return b

        p_open_arr = df["p_open"].to_numpy(dtype=float)
        line_arr = df["open_line"].to_numpy(dtype=float)
        gid_arr = df["game_id"].to_numpy(dtype=int)
        aid_arr = df["native_id"].to_numpy(dtype=int)
        sched_arr = pd.to_datetime(df["sched_utc"], utc=True, errors="coerce") if "sched_utc" in df.columns else op_ts

        # Score row by row using exact DP._nba_projection + DP.p_over + DP.blend_p_over
        for i in range(n):
            aid = int(aid_arr[i])
            gid = int(gid_arr[i])
            o_ns = int(op_ns_arr[i])
            ns_list = self.by_ns.get(aid)
            if not ns_list:
                continue
            idx = bisect_right(ns_list, o_ns)
            if idx < DP.MIN_GAMES:
                continue
            prior = self.by_ath[aid][max(0, idx - DP.HISTORY_GAMES) : idx]
            max_pb_ns_arr[i] = int(prior[-1]["pb_end_ns"])
            if max_pb_ns_arr[i] > o_ns:
                raise AssertionError(f"OUTCOME_MODEL_ASOF_VIOLATION: pb_end_ns={max_pb_ns_arr[i]} > open_ns={o_ns}")

            mo = str(months[i])
            ctx_map = self._get_month_ctx(mo, month_cutoffs[mo], needed_stats)
            logs = _OpenAsofLogs(self.team_games, ctx_map)
            logs._safe_tg_day = (op_ts.iloc[i] - pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)).strftime("%Y-%m-%d")

            gt = self.game_teams.get(gid)
            tm = self.pt_map.get((gid, aid))
            if gt is not None and tm is not None:
                _, hc, ac = gt
                opp = ac if tm == hc else hc
            else:
                tm = prior[-1]["team_abbr"]
                opp = None

            inj_k = row_inj_keys[i]
            abs_d = absences_by_key.get(inj_k, {}) if inj_k is not None else {}
            if abs_d and tm:
                if abs_d.get(str(aid), 0.0) >= 0.8:
                    # Listed Out at open -> player still graded in panel if he ended up playing,
                    # but served pricer skips >=0.8 absence; treat own boost as neutral or skip
                    pass
                logs.boosts = {tm: _team_boosts(tm, o_ns, abs_d)}

            gk = f"nba:{g_dates[i]}:{gid}"
            sp_info = self.open_spreads.get(gid)
            if sp_info is not None and sp_info[0] <= o_ns:
                logs.spreads = {gk: sp_info[1]}

            start_dt = sched_arr.iloc[i].to_pydatetime() if pd.notna(sched_arr.iloc[i]) else pd.Timestamp(f"{g_dates[i]}T23:00:00Z").to_pydatetime()
            pn = str(aid)
            with DP.nba_features(**DP.NBA_FEATURES):
                nb = DP._nba_projection(stat, pn, prior, logs, tm, opp, gk, start_dt)
            if nb is None:
                continue

            mu = float(nb["mu"])
            ctx_s = ctx_map.get(stat) or DP.StatContext()
            s_mu3 = nb.get("mu3")
            s_sd3 = nb.get("sd3")
            p_m = DP.p_over(
                nb["family"],
                mu,
                float(line_arr[i]),
                ctx_s,
                sd=nb.get("sd"),
                alpha=nb.get("alpha"),
                zi=nb.get("zi", 0.0),
                mu3=s_mu3,
                sd3=s_sd3,
            )
            if p_m is None or not np.isfinite(p_m):
                continue
            p_m_clip = float(np.clip(p_m, *CLIP))
            p_model_arr[i] = p_m_clip
            p_open_i = float(np.clip(p_open_arr[i], *CLIP))
            pb = DP.blend_p_over(p_m_clip, p_open_i, c=c_blend, sport="nba", stat=stat)
            if pb is not None and np.isfinite(pb):
                p_blend_arr[i] = float(np.clip(pb, *CLIP))

        return pd.DataFrame(
            {
                "p_outcome_model": p_model_arr,
                "p_outcome_blend": p_blend_arr,
                "outcome_max_pb_ns": max_pb_ns_arr,
                "outcome_conj_available": np.full(n, avail, dtype=bool),
                "outcome_conj_reason": pd.Series([reason] * n, index=df.index, dtype="object"),
                "outcome_mod02_c": np.full(n, c_blend, dtype=float),
            },
            index=df.index,
        )


def grade_conjunction_rule(
    scored_df: pd.DataFrame,
    close_col: str = "p_glm",
    close_threshold: float = 0.01,
    max_edge: float | None = 0.08,
    outcome_col: str = "p_outcome_blend",
    outcome_min_edge: float = MOD02_CONJUNCTION_MIN_EDGE,
    base_fire_mask: np.ndarray | None = None,
) -> dict:
    """Grade close-predictor fire AND served outcome model >= 2pp edge in the same direction."""
    p_close_hat = scored_df[close_col].to_numpy(dtype=float)
    imp_o = scored_df["imp_open_over"].to_numpy(dtype=float)
    imp_u = scored_df["imp_open_under"].to_numpy(dtype=float)

    edge_c_o = p_close_hat - imp_o
    edge_c_u = (1.0 - p_close_hat) - imp_u
    bet_over = edge_c_o >= edge_c_u
    best_c_edge = np.where(bet_over, edge_c_o, edge_c_u)
    cap = float(max_edge) if max_edge is not None else float("inf")
    if base_fire_mask is not None:
        close_fire = np.asarray(base_fire_mask, dtype=bool)
    else:
        close_fire = (best_c_edge >= float(close_threshold)) & (best_c_edge <= cap)

    avail = bool(scored_df["outcome_conj_available"].iloc[0]) if "outcome_conj_available" in scored_df.columns and len(scored_df) else False
    reason = str(scored_df["outcome_conj_reason"].iloc[0]) if "outcome_conj_reason" in scored_df.columns and len(scored_df) else "missing"

    p_out = scored_df[outcome_col].to_numpy(dtype=float) if outcome_col in scored_df.columns else np.full(len(scored_df), np.nan)
    out_edge_same = np.where(bet_over, p_out - imp_o, (1.0 - p_out) - imp_u)
    conj_fire = close_fire & np.isfinite(p_out) & (out_edge_same >= float(outcome_min_edge))

    if not avail and outcome_col == "p_outcome_blend":
        return {
            "available": False,
            "reason": reason,
            "n_close_fires": int(close_fire.sum()),
            "n_outcome_scored": int(np.isfinite(p_out).sum()),
            "n_conj_fires": 0,
            "bet_metrics": {"n_bets": 0, "G": 0},
        }

    if int(conj_fire.sum()) == 0:
        bm = grade_bet_rule(scored_df.iloc[:0].copy(), close_col, threshold=close_threshold, max_edge=max_edge)
    else:
        bm = grade_bet_rule(
            scored_df.loc[conj_fire].copy(),
            close_col,
            threshold=-1.0,
            max_edge=None,
            include_line_move_at_open=True,
        )
        dates_all = pd.to_datetime(scored_df["date"].astype(str).str[:10])
        weeks = (max(int((dates_all.max() - dates_all.min()).days) + 1, 1) if len(dates_all) else 1) / 7.0
        bm["fire_rate_per_week"] = round(int(bm["n_bets"]) / max(weeks, 1e-6), 2)
    bm["threshold"] = close_threshold
    bm["max_edge"] = max_edge
    return {
        "available": avail,
        "reason": reason,
        "n_close_fires": int(close_fire.sum()),
        "n_outcome_scored": int(np.isfinite(p_out).sum()),
        "n_conj_fires": int(conj_fire.sum()),
        "bet_metrics": bm,
    }
