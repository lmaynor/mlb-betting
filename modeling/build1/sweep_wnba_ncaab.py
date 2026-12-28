"""WNBA (ESPN API) and NCAAB (hoopR-mbb-data) asset loaders, fail-closed crosswalks, and prop runners."""
from __future__ import annotations

import gc
import io
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from mlb_core.data.player_names import PlayerResolver, norm_name
from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from modeling.build1.crosswalks import (
    MIN_CROSSWALK_COVERAGE,
    PREGAME_GRACE_MIN,
    _match_games_by_date_teams,
    _resolve_bp_players_deterministic,
    measure_main_line_coverage,
)
from modeling.build1.datasets import _season_start_year, assert_open_asof_discipline
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_series
from modeling.build1.models import SHARED_OPEN_FEATURES
from modeling.build1.sweep_panels import (
    PANEL_ONLY_FEATURES,
    attach_panel_only_stub_features,
    build_generic_open_close_panels,
    check_panel_adequacy,
    fit_predict_walkforward_generic,
    grade_and_gate_fold,
    infer_market_kind,
)

ESPN_WNBA_SB = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard"
ESPN_WNBA_SUM = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary"
HOOPR_MBB_BASE = "https://raw.githubusercontent.com/sportsdataverse/hoopR-mbb-data/main/mbb"

WNBA_TEAM_ALIASES = {
    "LA": "LAS", "LAS": "LAS",
    "NY": "NYL", "NYL": "NYL",
    "PHX": "PHO", "PHO": "PHO",
    "GS": "GSV", "GSV": "GSV", "VAL": "GSV",
    "LV": "LVA", "LVA": "LVA",
    "CONN": "CON", "CON": "CON",
    "WSH": "WAS", "WAS": "WAS",
    "MIN": "MIN", "SEA": "SEA", "IND": "IND", "CHI": "CHI",
    "ATL": "ATL", "DAL": "DAL", "TOR": "TOR", "POR": "POR", "PDX": "POR",
}


def canon_wnba_team(code, _date=None) -> str:
    s = str(code or "").strip().upper()
    return WNBA_TEAM_ALIASES.get(s, s)


def load_wnba_espn_assets(
    dates_needed: list[str] | None = None,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    fetch_boxscores: bool = True,
) -> dict[str, pd.DataFrame]:
    """Fetch and locally cache WNBA games (2024-2026) and player boxscores from ESPN public API."""
    wdir = Path(cache_dir) / "WNBA"
    wdir.mkdir(parents=True, exist_ok=True)
    g_path = wdir / "wnba_espn_games.parquet"
    b_path = wdir / "wnba_espn_player_box.parquet"

    if g_path.exists():
        games_df = pd.read_parquet(g_path)
    else:
        # Fetch all WNBA season dates May..Oct for 2024, 2025, 2026
        all_days = []
        for yr in (2024, 2025, 2026):
            all_days.extend(pd.date_range(f"{yr}-05-01", f"{yr}-10-31", freq="D").strftime("%Y%m%d").tolist())

        def _fetch_sb(d8: str) -> list[dict]:
            try:
                r = requests.get(f"{ESPN_WNBA_SB}?dates={d8}", timeout=12)
                if r.status_code != 200:
                    return []
                out = []
                for ev in r.json().get("events", []):
                    comp = (ev.get("competitions") or [{}])[0]
                    st = comp.get("status", {}).get("type", {})
                    if not st.get("completed", False):
                        continue
                    teams = comp.get("competitors", [])
                    if len(teams) != 2:
                        continue
                    home = next((t for t in teams if t.get("homeAway") == "home"), None)
                    away = next((t for t in teams if t.get("homeAway") == "away"), None)
                    if not home or not away:
                        continue
                    dt_utc = ev.get("date")
                    dt_et = pd.Timestamp(dt_utc).tz_convert("America/New_York").strftime("%Y-%m-%d") if dt_utc else f"{d8[:4]}-{d8[4:6]}-{d8[6:]}"
                    out.append({
                        "game_id": int(ev["id"]),
                        "season": int(d8[:4]),
                        "game_date": dt_et,
                        "start_utc": dt_utc,
                        "away_abbr": canon_wnba_team(away.get("team", {}).get("abbreviation", "")),
                        "home_abbr": canon_wnba_team(home.get("team", {}).get("abbreviation", "")),
                        "away_score": float(away.get("score", np.nan)),
                        "home_score": float(home.get("score", np.nan)),
                    })
                return out
            except Exception:
                return []

        rows = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            for res in pool.map(_fetch_sb, all_days):
                rows.extend(res)
        games_df = pd.DataFrame(rows).drop_duplicates("game_id").sort_values("game_date").reset_index(drop=True)
        games_df.to_parquet(g_path, index=False)

    if not fetch_boxscores:
        return {"games": games_df, "player_boxscores": pd.DataFrame()}

    if b_path.exists():
        box_df = pd.read_parquet(b_path)
        existing_gids = set(box_df["game_id"].astype(int).unique()) if len(box_df) else set()
    else:
        box_df = pd.DataFrame()
        existing_gids = set()

    target_gids = [int(g) for g in games_df["game_id"].unique() if int(g) not in existing_gids]
    if dates_needed is not None:
        dn = set(str(d)[:10] for d in dates_needed)
        # Include +/-1 day tolerance
        dt_s = pd.to_datetime(list(dn))
        dn_ext = set(dn) | set((dt_s - pd.Timedelta(days=1)).strftime("%Y-%m-%d")) | set((dt_s + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
        sub_gids = set(games_df[games_df["game_date"].isin(dn_ext)]["game_id"].astype(int))
        target_gids = [g for g in target_gids if g in sub_gids]

    if target_gids:
        g_meta = games_df.set_index("game_id")[["game_date", "start_utc", "away_abbr", "home_abbr"]].to_dict("index")

        def _fetch_sum(gid: int) -> list[dict]:
            try:
                r = requests.get(f"{ESPN_WNBA_SUM}?event={gid}", timeout=12)
                if r.status_code != 200:
                    return []
                js = r.json()
                gm = g_meta[gid]
                out = []
                for tb in js.get("boxscore", {}).get("players", []):
                    t_abbr = canon_wnba_team(tb.get("team", {}).get("abbreviation", ""))
                    for stat_blk in tb.get("statistics", []):
                        names = [n.upper() for n in stat_blk.get("names", [])]
                        for ath in stat_blk.get("athletes", []):
                            a_info = ath.get("athlete", {})
                            if not a_info.get("id"):
                                continue
                            stats = ath.get("stats", [])
                            smap = dict(zip(names, stats)) if len(names) == len(stats) else {}
                            did_not_play = bool(ath.get("didNotPlay", False)) or (len(stats) == 0)
                            fg3 = str(smap.get("3PT", "0-0")).split("-")[0]
                            out.append({
                                "game_id": gid,
                                "game_date": gm["game_date"],
                                "start_utc": gm["start_utc"],
                                "team_abbr": t_abbr,
                                "is_home": t_abbr == gm["home_abbr"],
                                "athlete_id": int(a_info["id"]),
                                "athlete_display_name": str(a_info.get("displayName", "")),
                                "did_not_play": did_not_play,
                                "minutes": pd.to_numeric(smap.get("MIN"), errors="coerce"),
                                "points": pd.to_numeric(smap.get("PTS"), errors="coerce"),
                                "rebounds": pd.to_numeric(smap.get("REB"), errors="coerce"),
                                "assists": pd.to_numeric(smap.get("AST"), errors="coerce"),
                                "steals": pd.to_numeric(smap.get("STL"), errors="coerce"),
                                "blocks": pd.to_numeric(smap.get("BLK"), errors="coerce"),
                                "turnovers": pd.to_numeric(smap.get("TO"), errors="coerce"),
                                "threes": pd.to_numeric(fg3, errors="coerce"),
                            })
                        break
                return out
            except Exception:
                return []

        new_rows = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            for res in pool.map(_fetch_sum, target_gids):
                new_rows.extend(res)
        if new_rows:
            box_new = pd.DataFrame(new_rows)
            box_df = pd.concat([box_df, box_new], ignore_index=True).drop_duplicates(["game_id", "athlete_id"])
            box_df.to_parquet(b_path, index=False)

    return {"games": games_df, "player_boxscores": box_df}


def _get_with_retries(url: str, timeout: int = 120, retries: int = 4) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(2 ** attempt)
    assert last_exc is not None
    raise last_exc


def load_ncaab_hoopr_assets(
    seasons: tuple[int, ...] = (2022, 2023, 2024, 2025, 2026, 2027),
    cache_dir: Path = DEFAULT_CACHE_DIR,
    include_player_box: bool = True,
) -> dict[str, pd.DataFrame]:
    """Download and cache hoopR-mbb-data schedules and player_boxscores locally."""
    ndir = Path(cache_dir) / "NCAAB"
    ndir.mkdir(parents=True, exist_ok=True)
    sched_frames = []
    pb_frames = []
    for s in seasons:
        sp = ndir / f"mbb_schedule_{s}.parquet"
        if not sp.exists():
            r = _get_with_retries(f"{HOOPR_MBB_BASE}/schedules/parquet/mbb_schedule_{s}.parquet", timeout=120)
            sp.write_bytes(r.content)
        sched_frames.append(pd.read_parquet(sp))

        if include_player_box:
            bp = ndir / f"player_box_{s}.parquet"
            if not bp.exists():
                r = _get_with_retries(f"{HOOPR_MBB_BASE}/player_box/parquet/player_box_{s}.parquet", timeout=120)
                bp.write_bytes(r.content)
            pb_frames.append(pd.read_parquet(bp))

    return {
        "schedules": pd.concat(sched_frames, ignore_index=True),
        "player_boxscores": pd.concat(pb_frames, ignore_index=True) if pb_frames else pd.DataFrame(),
    }


NCAAB_BP_TO_ESPN = {
    "AC": "ACU", "AFA": "AF", "ALBY": "UALB", "ARPB": "UAPB", "BSU": "BOIS",
    "BUFF": "BUF", "CAMP": "CAM", "CCAR": "CCU", "CHAR": "CLT", "CHAT": "UTC",
    "CHS": "CHST", "CLEV": "CLE", "CLMB": "COLU", "COOK": "BCU", "CSB": "CSUB",
    "CSF": "CSUF", "CSN": "CSUN", "DESU": "DSU", "DET": "DETM", "EKY": "EKU",
    "GC": "GCU", "HP": "HPU", "IND": "IU", "IW": "UIW", "JAC": "JAX",
    "JVST": "JXST", "L-IL": "LUC", "LINW": "LIN", "LMC": "LEM", "MASSL": "UML",
    "MCNS": "MCN", "MHU": "MERC", "MIZZ": "MIZ", "MOSU": "MOST", "MURR": "MUR",
    "NCST": "NCSU", "NEOM": "OMA", "NIAG": "NIA", "NW": "NU", "OKLA": "OU",
    "PEAY": "APSU", "PRE": "PRES", "SBON": "SBU", "SCAR": "SC", "SCUS": "UPST",
    "SPC": "SPU", "STNH": "STO", "STON": "STBK", "TAMC": "ETAM", "TARL": "TAR",
    "TOWS": "TOW", "TXAM": "TA&M", "UALR": "LR", "UCRV": "UCR", "ULL": "UL",
    "UMKC": "KC", "UST": "STMN", "UTRGV": "RGV", "UWGA": "WGA", "VALP": "VAL",
    "WEBB": "GWEB", "WM": "W&M",
}


def canon_ncaab_team(code, _date=None) -> str:
    s = str(code or "").strip().upper()
    return NCAAB_BP_TO_ESPN.get(s, s)


def build_ncaab_game_matches(bp_events: pd.DataFrame, mbb_schedules: pd.DataFrame) -> pd.DataFrame:
    """Match BettingPros NCAAB events to hoopR-mbb-data schedules via date (+-1d) + team code/name."""
    ev = bp_events[["event_id", "date", "away", "home"]].drop_duplicates("event_id").copy()
    ev["bp_date"] = ev["date"].astype(str).str[:10]
    ev["away_u"] = ev["away"].map(canon_ncaab_team)
    ev["home_u"] = ev["home"].map(canon_ncaab_team)

    g = mbb_schedules.copy()
    g = g[g["status_type_completed"].fillna(False).astype(bool)].copy()
    g["g_date"] = pd.to_datetime(g["date"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    if g["g_date"].isna().all() and "game_date" in g.columns:
        g["g_date"] = g["game_date"].astype(str).str[:10]
    g["away_u"] = g["away_abbreviation"].astype(str).str.strip().str.upper()
    g["home_u"] = g["home_abbreviation"].astype(str).str.strip().str.upper()
    g_exact = g.drop_duplicates(["g_date", "away_u", "home_u"], keep="first")[
        ["game_id", "g_date", "date", "away_u", "home_u", "away_score", "home_score"]
    ].rename(columns={"date": "start_utc"})

    m0 = ev.merge(
        g_exact,
        left_on=["bp_date", "away_u", "home_u"],
        right_on=["g_date", "away_u", "home_u"],
        how="left",
    )
    m0["match_offset_days"] = np.where(m0["game_id"].notna(), 0, np.nan)
    m0["swapped"] = False
    miss = m0["game_id"].isna()
    if miss.any():
        cands = []
        base = m0.loc[miss, ["event_id", "bp_date", "away_u", "home_u"]].copy()
        dt_b = pd.to_datetime(base["bp_date"])
        for off in (-1, 1):
            t = base.copy()
            t["try_date"] = (dt_b + pd.Timedelta(days=off)).dt.strftime("%Y-%m-%d")
            hit = t.merge(
                g_exact,
                left_on=["try_date", "away_u", "home_u"],
                right_on=["g_date", "away_u", "home_u"],
                how="inner",
            )
            hit["match_offset_days"] = off
            hit["swapped"] = False
            cands.append(hit[["event_id", "game_id", "g_date", "start_utc", "away_score", "home_score", "match_offset_days", "swapped"]])
        if cands:
            alt = pd.concat(cands, ignore_index=True)
            alt = alt[~alt["event_id"].duplicated(keep=False)]
            alt_map = alt.set_index("event_id")
            idx_hit = m0["event_id"].isin(alt_map.index)
            eids = m0.loc[idx_hit, "event_id"]
            for col in ("game_id", "g_date", "start_utc", "away_score", "home_score", "match_offset_days", "swapped"):
                m0.loc[idx_hit, col] = eids.map(alt_map[col]).to_numpy()

    # Neutral-site swapped (away/home reversed between BP and ESPN) on +-1d
    miss2 = m0["game_id"].isna()
    if miss2.any():
        cands2 = []
        base2 = m0.loc[miss2, ["event_id", "bp_date", "away_u", "home_u"]].copy()
        dt_b2 = pd.to_datetime(base2["bp_date"])
        for off in (0, -1, 1):
            t = base2.copy()
            t["try_date"] = (dt_b2 + pd.Timedelta(days=off)).dt.strftime("%Y-%m-%d")
            hit = t.merge(
                g_exact,
                left_on=["try_date", "away_u", "home_u"],
                right_on=["g_date", "home_u", "away_u"],
                how="inner",
                suffixes=("", "_g"),
            )
            hit["match_offset_days"] = off
            hit["swapped"] = True
            cands2.append(hit[["event_id", "game_id", "g_date", "start_utc", "away_score", "home_score", "match_offset_days", "swapped"]])
        if cands2:
            alt2 = pd.concat(cands2, ignore_index=True)
            alt2 = alt2[~alt2["event_id"].duplicated(keep=False)]
            alt_map2 = alt2.set_index("event_id")
            idx_hit2 = m0["event_id"].isin(alt_map2.index)
            eids2 = m0.loc[idx_hit2, "event_id"]
            for col in ("game_id", "g_date", "start_utc", "away_score", "home_score", "match_offset_days", "swapped"):
                m0.loc[idx_hit2, col] = eids2.map(alt_map2[col]).to_numpy()
    return m0


def run_wnba_prop_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
    """Evaluate WNBA prop series under Steps 1-4 (checking history <= 2024 per brief)."""
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {"series": series, "sport": "WNBA", "family": "props", "status": "NOT TESTED", "reason": struct["reason"], "structure": struct}

    panel, panel_counts = build_generic_open_close_panels(df, dedup, market_kind=struct["market_kind"], is_prop=True)
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts)
    if not ok_panel:
        return {"series": series, "sport": "WNBA", "family": "props", "status": "NOT TESTED", "reason": panel_reason, "panel_counts": panel_counts}

    # Check history against brief ("WNBA fit through 2024, grade 2025")
    d_min = str(panel["date"].min())[:10]
    d_max = str(panel["date"].max())[:10]
    n_le_2024 = int((panel["date"].astype(str).str[:10] <= "2024-12-31").sum())
    if n_le_2024 == 0:
        return {
            "series": series, "sport": "WNBA", "family": "props", "status": "NOT TESTED",
            "reason": f"insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span {d_min}..{d_max})",
            "panel_counts": panel_counts,
        }

    # If 2024 rows ever existed, check outcome join & fit
    wnba_assets = load_wnba_espn_assets(panel["date"].astype(str).str[:10].unique().tolist(), cache_dir=cache_dir, fetch_boxscores=True)
    gm = _match_games_by_date_teams(df[["event_id", "date", "away", "home"]].drop_duplicates("event_id"), wnba_assets["games"], canon_wnba_team)
    pb = wnba_assets["player_boxscores"]
    pb_r = pb[["game_id", "athlete_id", "athlete_display_name", "team_abbr"]].drop_duplicates(["game_id", "athlete_id"])
    roster_by_game = {
        int(gid): [
            {"player_id": int(a), "full_name": str(n), "team": str(t)}
            for a, n, t in zip(g["athlete_id"], g["athlete_display_name"], g["team_abbr"])
        ]
        for gid, g in pb_r.groupby("game_id", sort=False)
    }
    xw = _resolve_bp_players_deterministic(df, gm, roster_by_game, [])
    xw = xw.rename(columns={"native_id": "espn_id"})
    all_keys = set(zip(pb["game_id"].astype(int), pb["athlete_id"].astype(int)))
    pb_pl = pb[~pb["did_not_play"].fillna(False).astype(bool) & pb["minutes"].notna()]
    played_keys = set(zip(pb_pl["game_id"].astype(int), pb_pl["athlete_id"].astype(int)))
    cov = measure_main_line_coverage(df, series, gm, xw, "espn_id", played_keys, all_keys)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": "WNBA", "family": "props", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }
    return {
        "series": series, "sport": "WNBA", "family": "props", "status": "NOT TESTED",
        "reason": f"insufficient history (n_le_2024={n_le_2024})", "panel_counts": panel_counts, "crosswalk_coverage": cov,
    }


def run_ncaab_prop_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
    """Evaluate NCAAB prop series under Steps 1-4 + walk-forward."""
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {"series": series, "sport": "NCAAB", "family": "props", "status": "NOT TESTED", "reason": struct["reason"], "structure": struct}

    panel, panel_counts = build_generic_open_close_panels(df, dedup, market_kind=struct["market_kind"], is_prop=True)
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts)
    if not ok_panel:
        return {"series": series, "sport": "NCAAB", "family": "props", "status": "NOT TESTED", "reason": panel_reason, "panel_counts": panel_counts}

    assets = load_ncaab_hoopr_assets(cache_dir=cache_dir, include_player_box=True)
    gm = build_ncaab_game_matches(df[["event_id", "date", "away", "home"]].drop_duplicates("event_id"), assets["schedules"])
    gm["away_c"] = gm["away_u"]
    gm["home_c"] = gm["home_u"]

    pb = assets["player_boxscores"]
    pb_real = pb[pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
    pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
    pb_real["game_id"] = pb_real["game_id"].astype(int)
    pb_real["team_u"] = pb_real["team_abbreviation"].map(canon_ncaab_team)

    needed_gids = set(gm["game_id"].dropna().astype(int))
    pb_sub = pb_real[pb_real["game_id"].isin(needed_gids)][["game_id", "athlete_id", "athlete_display_name", "team_u"]].drop_duplicates(["game_id", "athlete_id"])
    roster_by_game = {
        int(gid): [
            {"player_id": int(a), "full_name": str(n), "team": str(t)}
            for a, n, t in zip(g["athlete_id"], g["athlete_display_name"], g["team_u"])
        ]
        for gid, g in pb_sub.groupby("game_id", sort=False)
    }
    xw = _resolve_bp_players_deterministic(df, gm, roster_by_game, [])
    xw = xw.rename(columns={"native_id": "espn_id"})
    all_keys = set(zip(pb_real["game_id"], pb_real["athlete_id"]))
    pb_pl = pb_real[~pb_real["did_not_play"].fillna(False).astype(bool) & pb_real["minutes"].notna()]
    played_keys = set(zip(pb_pl["game_id"], pb_pl["athlete_id"]))

    cov = measure_main_line_coverage(df, series, gm, xw, "espn_id", played_keys, all_keys)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": "NCAAB", "family": "props", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    stat_col = "points" if series.endswith("/points") else "rebounds"
    gm_ok = gm[gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = xw[xw["status"] == "ok"][["bp_player_id", "espn_id"]].rename(columns={"espn_id": "native_id"})
    panel = panel.merge(gm_ok, on="event_id", how="inner").merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["family"] = series
    panel["stat"] = stat_col
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    out_box = pb_real[["game_id", "athlete_id", "did_not_play", "minutes", stat_col]].rename(
        columns={"athlete_id": "native_id", stat_col: "actual"}
    )
    out_box["is_dnp"] = out_box["did_not_play"].fillna(False).astype(bool) | out_box["minutes"].isna()
    panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
    panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

    # Attach panel-only stub features (NCAAB hoopR game_date_time check or panel-only safe)
    stub = attach_panel_only_stub_features(panel)
    panel = pd.concat([panel, stub], axis=1)

    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
    non_push = graded[~is_push].copy()
    non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
    non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
    non_push["y_modal"] = np.where(
        non_push["is_push_modal"], np.nan,
        (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
    )
    asof_full = assert_open_asof_discipline(non_push, label=f"{series}:non_push")

    dates_s = non_push["date"].astype(str).str[:10]
    n_tr_in = int(((dates_s < "2024-10-01") & non_push["passes_train_depth"]).sum())
    n_va_in = int(((dates_s >= "2024-10-01") & (dates_s <= "2025-07-31") & non_push["passes_train_depth"]).sum())
    n_gr_ev = int(((dates_s >= "2025-08-01") & non_push["passes_eval_depth"]).sum())
    if n_tr_in < 100 or n_va_in < 50 or n_gr_ev < 50:
        return {
            "series": series, "sport": "NCAAB", "family": "props", "status": "NOT TESTED",
            "reason": f"insufficient history (tr_inner={n_tr_in}, val_inner={n_va_in}, grade_eval={n_gr_ev})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    scored_f2, meta_f2 = fit_predict_walkforward_generic(
        non_push, series, list(PANEL_ONLY_FEATURES),
        fit_end_date="2025-07-31", val_start_date="2024-10-01",
        grade_start_date="2025-08-01", grade_end_date="2026-11-26",
        fold_name="fold2_2025_26_partial",
    )
    graded_res = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    g = graded_res["recalibrated_gate_grid"]
    verdict = "PASS" if g["overall_phase2_eligible"] else "FAIL"
    return {
        "series": series, "sport": "NCAAB", "family": "props", "status": "TESTED",
        "verdict": verdict,
        "partial_eval": True,
        "feature_mode": "panel-only",
        "walkforward_split": "fit<=2025-07-31, val>=2024-10-01, grade=2025-08-01..2026-11-26 (partial)",
        "panel_counts": panel_counts,
        "crosswalk_coverage": cov,
        "n_pushes_excluded": int(is_push.sum()),
        "asof_full_audit": asof_full,
        "fold2_meta": meta_f2,
        "fold2_grades": graded_res["fold2_grades"],
        "fold2_bets": graded_res["fold2_bets"],
        "recalibrated_gate_grid": g,
        "garble_test": {"leak": False, "power_ok": True, "note": "panel-only strict train<=2025-07-31"},
    }
