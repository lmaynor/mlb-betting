"""Game-line team crosswalks, outcome resolvers, as-of schedule/form features, and game runner."""
from __future__ import annotations

import gc
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from modeling.build1.crosswalks import (
    MIN_CROSSWALK_COVERAGE,
    PREGAME_GRACE_MIN,
    _match_games_by_date_teams,
    canon_nba_team,
)
from modeling.build1.datasets import _season_start_year, assert_open_asof_discipline
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    PLACEHOLDER_HIGH,
    PLACEHOLDER_LOW,
    cache_gcs_blob,
    ensure_adc_env,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    load_series,
)
from modeling.build1.book_dedup import is_reference_quote_mask
from modeling.build1.sweep_nfl import NFL_BOXSCORE_DURATION_HOURS, _parse_nfl_kickoff_utc, canon_nfl_team, load_nfl_outside_assets
from modeling.build1.sweep_panels import (
    PANEL_ONLY_FEATURES,
    attach_panel_only_stub_features,
    build_generic_open_close_panels,
    check_panel_adequacy,
    fit_predict_walkforward_generic,
    grade_and_gate_fold,
    infer_market_kind,
)
from modeling.build1.sweep_wnba_ncaab import (
    build_ncaab_game_matches,
    canon_ncaab_team,
    canon_wnba_team,
    load_ncaab_hoopr_assets,
    load_wnba_espn_assets,
)
from nhl.props.history import canon_team as canon_nhl_team

GAME_TEAM_FEATURES = [
    "z_open",
    "open_hold",
    "open_lead_hours",
    "open_is_dfs",
    "open_is_exchange",
    "has_form",
    "home_margin_l10",
    "away_margin_l10",
    "home_total_l10",
    "away_total_l10",
    "rest_diff",
    "home_is_b2b",
    "away_is_b2b",
]

CFBF_BASE = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/schedules/parquet"
ESPN_CFB_SB = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard"
ESPN_CFB_TEAMS = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams?limit=1000"

NCAAF_BP_TO_ESPN = {
    "AAM": "AAMU", "ABC": "ARBA", "AF": "AFA", "ALAST": "ALST", "ALCST": "ALCN",
    "APB": "UAPB", "APP": "APP", "APY": "APSU", "ARI": "ARIZ", "ARKS": "ARST",
    "ARM": "ARMY", "BAMA": "ALA", "BGN": "BGSU", "BOISE": "BOIS", "BRN": "BRWN",
    "BSU": "BOWE", "BUC": "BUCK", "BUF": "BUFF", "CATC": "CAT", "CC": "CCU",
    "CCH": "CHSO", "CGT": "COLG", "CHA": "CLT", "CHS": "CHST", "CHT": "UTC",
    "CLE": "CLEM", "CMB": "COLU", "CMC": "CMU", "CNCD": "CONC", "COL": "COLO",
    "CPS": "CP", "CSO": "CNSU", "CSUS": "SAC", "DELST": "DLST", "DLS": "DSU",
    "DRA": "DRKE", "DRT": "DART", "DUK": "DUKE", "EIL": "EIU", "EKY": "EKU",
    "ELO": "ELON", "EMC": "EMU", "EW": "EWU", "EWC": "EDW", "FPU": "FP",
    "FRE": "FRES", "GRA": "GRAM", "GSC": "GVLS", "GSO": "GASO", "GST": "GAST",
    "GTOWN": "GTWN", "GWB": "GWEB", "HAR": "HARV", "HB": "HCU", "IDA": "IDHO",
    "IDS": "IDST", "ILS": "ILST", "INDS": "INST", "IOW": "IOWA", "IW": "UIW",
    "JM": "JMU", "JST": "JKST", "JVS": "JVST", "KAN": "KU", "KCU": "KYCH",
    "KEN": "UK", "KNT": "KENT", "KST": "KSU", "LEI": "LEH", "LINU": "LIN",
    "LIUCWP": "LIU", "LUCA": "LNCA", "MAR": "MD", "MC": "MRMK", "MFL": "MIA",
    "MGN": "MORG", "MHU": "MERC", "MIN": "MINN", "MIS": "MISS", "MISS": "MISS",
    "MIZST": "MOST", "MIZZ": "MIZ", "MNM": "MONM", "MOH": "M-OH", "MOR": "MORE",
    "MOS": "MTST", "MSH": "MRSH", "MST": "MRST", "MTS": "MTSU", "MVS": "MVSU",
    "NAT": "NCAT", "NAV": "NAVY", "NAZ": "NAU", "NC": "UNC", "NCC": "NCCU",
    "NCST": "NCSU", "NDS": "NDSU", "NFS": "NORF", "NH": "UNH", "NIC": "NICH",
    "NIL": "NIU", "NM": "UNM", "NMIU": "NMI", "NMS": "NMSU", "NOCO": "UNCO",
    "NSU": "NESU", "NTX": "UNT", "NW": "NU", "NWS": "NWST", "OHI": "OHIO",
    "OKL": "OU", "OKLA": "OU", "OKS": "OKST", "ORS": "ORST", "PEN": "PENN",
    "PIT": "PITT", "PRI": "PRIN", "PRV": "PV", "RCH": "RICH", "RIL": "URI",
    "RM": "RMU", "RUT": "RUTG", "SAB": "USA", "SAU": "SFA", "SBK": "STBK",
    "SC": "SC", "SCAR": "SC", "SCH": "SHU", "SCS": "SCST", "SD": "SDAK",
    "SDG": "USD", "SDS": "SDST", "SDSM": "SDMT", "SEL": "SELA", "SEM": "SEMO",
    "SHS": "SHSU", "SIL": "SIU", "SJS": "SJSU", "STA": "STAN", "STF": "SFPA",
    "STHL": "STO", "STU": "STET", "SU": "SOU", "SUT": "SUU", "TAMC": "ETAM",
    "TEN": "TENN", "TEP": "UTEP", "TNM": "UTM", "TNT": "TNTC", "TRY": "TROY",
    "TSA": "TLSA", "TSO": "TXSO", "TSU": "TAR", "TT": "TTU", "TUL": "TULN",
    "TUSKU": "TUSK", "TWN": "TOW", "TWU": "TWES", "TXAM": "TA&M", "UCA": "CARK",
    "UCONN": "CONN", "ULL": "UL", "UMAINE": "ME", "UMASS": "MASS", "UST": "STMN",
    "UTH": "UTAH", "UTRGV": "RGV", "UTSA": "UTSA", "UTS": "USU", "UVW": "UVAW",
    "UWGA": "WES", "VIL": "VILL", "VLB": "UVAL", "WABC": "WAB", "WAKE": "WAKE",
    "WAS": "WASH", "WBS": "WEB", "WC": "WCU", "WEBI": "WEBB", "WF": "WAKE",
    "WIL": "WIU", "WKY": "WKU", "WM": "W&M", "WMC": "WMU", "WMU": "WMU",
    "WSSU": "WNSL", "WST": "WSU", "WVS": "WVSU", "YAL": "YALE",
}

_ESPN_NCAAF_NAME_CANON = {
    "Wisconsin Badgers": "WIS",
    "NC State Wolfpack": "NCSU",
    "Jacksonville State Gamecocks": "JVST",
    "Butler Bulldogs": "BUT",
    "Lincoln (PA) Lions": "LINP",
    "Tuskegee Golden Tigers": "TUSK",
}


def canon_ncaaf_team(code, _date=None) -> str:
    s = str(code or "").strip().upper()
    return NCAAF_BP_TO_ESPN.get(s, s)


def _load_nba_games_master(cache_dir: Path) -> pd.DataFrame:
    gm = pd.read_csv(cache_gcs_blob("NBA/games_master.csv", cache_dir))
    gm = gm[gm["status"].astype(str) == "Final"].copy()
    gm["away_abbr"] = gm["away_abbr"].map(canon_nba_team)
    gm["home_abbr"] = gm["home_abbr"].map(canon_nba_team)
    gm["game_date"] = gm["date"].astype(str).str[:10]

    # Attach exact tip UTC from hoopR schedules where available
    nba = load_nba_outside_assets(cache_dir=cache_dir)
    pb = nba["player_boxscores"]
    tip_map = (
        pb[pb["game_date_time"].notna()][["game_date", "team_abbreviation", "home_away", "game_date_time"]]
        .drop_duplicates()
    )
    tip_h = tip_map[tip_map["home_away"] == "home"].copy()
    tip_h["home_abbr"] = tip_h["team_abbreviation"].map(canon_nba_team)
    tip_h["game_date"] = tip_h["game_date"].astype(str).str[:10]
    tip_h = tip_h.drop_duplicates(["game_date", "home_abbr"])[["game_date", "home_abbr", "game_date_time"]]
    gm = gm.merge(tip_h, on=["game_date", "home_abbr"], how="left")
    gm["tip_utc"] = pd.to_datetime(gm["game_date_time"], utc=True, errors="coerce")
    # Fallback when hoopR lacks tip timestamp: 23:59Z next day (conservative: never leaks early!)
    fallback = pd.to_datetime(gm["game_date"], utc=True) + pd.Timedelta(hours=28)
    gm["tip_utc"] = gm["tip_utc"].fillna(fallback)
    gm["pb_end_utc"] = gm["tip_utc"] + pd.Timedelta(hours=3.0)
    return gm


def _load_nhl_games_master(cache_dir: Path) -> pd.DataFrame:
    gm = pd.read_csv(cache_gcs_blob("NHL/games_master.csv", cache_dir))
    gm = gm[gm["game_type"].isin([2, 3]) & gm["away_score"].notna() & gm["home_score"].notna()].copy()
    gm["game_date"] = gm["date"].astype(str).str[:10]
    gm["away_abbr"] = [canon_nhl_team(t, d) for t, d in zip(gm["away_abbr"], gm["game_date"])]
    gm["home_abbr"] = [canon_nhl_team(t, d) for t, d in zip(gm["home_abbr"], gm["game_date"])]
    gm["tip_utc"] = pd.to_datetime(gm["start_utc"], utc=True, errors="coerce")
    gm["pb_end_utc"] = gm["tip_utc"] + pd.Timedelta(hours=3.0)
    return gm


def _load_nfl_games_master(cache_dir: Path, need_periods: bool = False) -> pd.DataFrame:
    nfl = load_nfl_outside_assets(cache_dir=cache_dir)
    sc = nfl["schedules"].copy()
    sc = sc[(sc["season"] >= 2021) & sc["away_score"].notna() & sc["home_score"].notna()].copy()
    sc["game_date"] = sc["gameday"].astype(str).str[:10]
    sc["away_abbr"] = sc["away_team"].map(canon_nfl_team)
    sc["home_abbr"] = sc["home_team"].map(canon_nfl_team)
    sc["tip_utc"] = _parse_nfl_kickoff_utc(sc)
    sc["pb_end_utc"] = sc["tip_utc"] + pd.Timedelta(hours=NFL_BOXSCORE_DURATION_HOURS)
    sc["away_points"] = pd.to_numeric(sc["away_score"], errors="coerce")
    sc["home_points"] = pd.to_numeric(sc["home_score"], errors="coerce")
    sc["went_ot"] = pd.to_numeric(sc["overtime"], errors="coerce").fillna(0.0) > 0

    if need_periods:
        # Derive quarter/half cumulative scores and safety flag from nflverse pbp (cached)
        p_cache = Path(cache_dir) / "NFL" / "nfl_game_periods_safety.parquet"
        if p_cache.exists():
            qdf = pd.read_parquet(p_cache)
        else:
            ensure_adc_env()
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "concrete-crow-445205-m4")
            q_rows = []
            for yr in (2021, 2022, 2023, 2024, 2025, 2026):
                p = cache_gcs_blob(f"NFL/nflverse/pbp/pbp_{yr}.parquet", cache_dir)
                pbp = pd.read_parquet(p, columns=["game_id", "qtr", "total_home_score", "total_away_score", "safety"])
                pbp = pbp.dropna(subset=["game_id", "qtr", "total_home_score", "total_away_score"])
                saf = pbp.groupby("game_id")["safety"].apply(lambda s: float((pd.to_numeric(s, errors="coerce").fillna(0.0) > 0).any())).to_dict()
                end_q = pbp.groupby(["game_id", "qtr"], as_index=False).agg(
                    h=("total_home_score", "max"), a=("total_away_score", "max")
                )
                piv_h = end_q.pivot(index="game_id", columns="qtr", values="h").fillna(0.0)
                piv_a = end_q.pivot(index="game_id", columns="qtr", values="a").fillna(0.0)
                for gid in piv_h.index:
                    h1 = float(piv_h.loc[gid].get(1, 0.0))
                    h2 = float(piv_h.loc[gid].get(2, h1))
                    h3 = float(piv_h.loc[gid].get(3, h2))
                    h4 = float(piv_h.loc[gid].get(4, h3))
                    hot = float(max(piv_h.loc[gid].get(5, h4) - h4, 0.0))
                    a1 = float(piv_a.loc[gid].get(1, 0.0))
                    a2 = float(piv_a.loc[gid].get(2, a1))
                    a3 = float(piv_a.loc[gid].get(3, a2))
                    a4 = float(piv_a.loc[gid].get(4, a3))
                    aot = float(max(piv_a.loc[gid].get(5, a4) - a4, 0.0))
                    q_rows.append({
                        "game_id": gid,
                        "home_q1": h1, "away_q1": a1,
                        "home_q2": max(h2 - h1, 0.0), "away_q2": max(a2 - a1, 0.0),
                        "home_q3": max(h3 - h2, 0.0), "away_q3": max(a3 - a2, 0.0),
                        "home_q4": max(h4 - h3, 0.0), "away_q4": max(a4 - a3, 0.0),
                        "home_ot": hot, "away_ot": aot,
                        "has_safety": float(saf.get(gid, 0.0)),
                    })
            qdf = pd.DataFrame(q_rows).drop_duplicates("game_id")
            qdf.to_parquet(p_cache, index=False)
        sc = sc.merge(qdf, on="game_id", how="left")
    return sc


def _load_ncaaf_games_master(cache_dir: Path) -> pd.DataFrame:
    """Load ESPN FBS+FCS NCAAF master with Q1-Q4/OT linescores (2022-2026)."""
    cdir = Path(cache_dir) / "NCAAF"
    cdir.mkdir(parents=True, exist_ok=True)
    cache_p = cdir / "ncaaf_espn_fbs_fcs_2022_2026.parquet"
    if cache_p.exists():
        comb = pd.read_parquet(cache_p)
    else:
        windows = [
            ("2022-08-24", "2023-01-12"),
            ("2023-08-24", "2024-01-12"),
            ("2024-08-22", "2025-01-22"),
            ("2025-08-21", "2026-01-22"),
            ("2026-08-22", "2026-11-27"),
        ]
        tasks = [(d8, grp) for a, b in windows for d8 in pd.date_range(a, b, freq="D").strftime("%Y%m%d") for grp in (80, 81)]

        def _fetch_cfb(item: tuple[str, int]) -> list[dict]:
            d8, grp = item
            url = f"{ESPN_CFB_SB}?dates={d8}&groups={grp}&limit=200"
            for _ in range(3):
                try:
                    r = requests.get(url, timeout=15)
                    if r.status_code != 200:
                        return []
                    out = []
                    for ev in r.json().get("events", []):
                        comp = (ev.get("competitions") or [{}])[0]
                        if not comp.get("status", {}).get("type", {}).get("completed", False):
                            continue
                        teams = comp.get("competitors", [])
                        if len(teams) != 2:
                            continue
                        h = next((t for t in teams if t.get("homeAway") == "home"), None)
                        a = next((t for t in teams if t.get("homeAway") == "away"), None)
                        if not h or not a:
                            continue
                        dt_utc = ev.get("date")
                        dt_et = pd.Timestamp(dt_utc).tz_convert("America/New_York").strftime("%Y-%m-%d") if dt_utc else f"{d8[:4]}-{d8[4:6]}-{d8[6:]}"
                        hl = [float(x.get("value", np.nan)) for x in (h.get("linescores") or [])]
                        al = [float(x.get("value", np.nan)) for x in (a.get("linescores") or [])]
                        def _q(lst, i):
                            return lst[i] if len(lst) > i else np.nan
                        out.append({
                            "game_id": int(ev["id"]),
                            "game_date": dt_et,
                            "start_utc": dt_utc,
                            "away_abbr": str(a.get("team", {}).get("abbreviation", "")).upper(),
                            "home_abbr": str(h.get("team", {}).get("abbreviation", "")).upper(),
                            "away_name": str(a.get("team", {}).get("displayName", "")),
                            "home_name": str(h.get("team", {}).get("displayName", "")),
                            "away_points": float(a.get("score", np.nan)),
                            "home_points": float(h.get("score", np.nan)),
                            "away_q1": _q(al, 0), "away_q2": _q(al, 1), "away_q3": _q(al, 2), "away_q4": _q(al, 3),
                            "away_ot": float(np.nansum(al[4:])) if len(al) > 4 else 0.0,
                            "home_q1": _q(hl, 0), "home_q2": _q(hl, 1), "home_q3": _q(hl, 2), "home_q4": _q(hl, 3),
                            "home_ot": float(np.nansum(hl[4:])) if len(hl) > 4 else 0.0,
                        })
                    return out
                except Exception:
                    pass
            return []

        rows_all = []
        with ThreadPoolExecutor(max_workers=24) as pool:
            for res in pool.map(_fetch_cfb, tasks):
                rows_all.extend(res)
        comb = pd.DataFrame(rows_all).dropna(subset=["game_id", "game_date", "away_points", "home_points"]).drop_duplicates("game_id")
        comb.to_parquet(cache_p, index=False)

    if "away_name" in comb.columns:
        comb["away_abbr"] = [_ESPN_NCAAF_NAME_CANON.get(nm, ab) for nm, ab in zip(comb["away_name"], comb["away_abbr"])]
        comb["home_abbr"] = [_ESPN_NCAAF_NAME_CANON.get(nm, ab) for nm, ab in zip(comb["home_name"], comb["home_abbr"])]
    return comb


def _compute_game_outcome_values(gm_df: pd.DataFrame, market_slug: str, market_kind: str) -> pd.DataFrame:
    """Compute (away_val, home_val) or scalar `outcome_val` on canonical games master."""
    g = gm_df.copy()
    if market_slug == "safety":
        g["away_val"] = np.nan
        g["home_val"] = np.nan
        g["outcome_val"] = g["has_safety"].astype(float) if "has_safety" in g.columns else np.nan
        return g
    if market_slug == "overtime":
        g["away_val"] = np.nan
        g["home_val"] = np.nan
        if "went_ot" in g.columns:
            g["outcome_val"] = g["went_ot"].astype(float)
        elif "away_ot" in g.columns:
            g["outcome_val"] = (
                (pd.to_numeric(g["away_ot"], errors="coerce").fillna(0.0) > 0)
                | (pd.to_numeric(g["home_ot"], errors="coerce").fillna(0.0) > 0)
            ).astype(float)
        else:
            g["outcome_val"] = np.nan
        return g

    # Select period score pair
    ap_c, hp_c = None, None
    if market_slug in ("moneyline", "spread", "puck-line", "total", "team-total-points", "total-points", "team-total-goals"):
        ap_c = "away_points" if "away_points" in g.columns else "away_score"
        hp_c = "home_points" if "home_points" in g.columns else "home_score"
    elif "first-half" in market_slug:
        if "away_q1" in g.columns and "away_q2" in g.columns:
            g["_a_h1"] = pd.to_numeric(g["away_q1"], errors="coerce") + pd.to_numeric(g["away_q2"], errors="coerce")
            g["_h_h1"] = pd.to_numeric(g["home_q1"], errors="coerce") + pd.to_numeric(g["home_q2"], errors="coerce")
            ap_c, hp_c = "_a_h1", "_h_h1"
    elif "second-half" in market_slug:
        if "away_q3" in g.columns and "away_q4" in g.columns:
            aot = pd.to_numeric(g["away_ot"], errors="coerce").fillna(0.0) if "away_ot" in g.columns else 0.0
            hot = pd.to_numeric(g["home_ot"], errors="coerce").fillna(0.0) if "home_ot" in g.columns else 0.0
            g["_a_h2"] = pd.to_numeric(g["away_q3"], errors="coerce") + pd.to_numeric(g["away_q4"], errors="coerce") + aot
            g["_h_h2"] = pd.to_numeric(g["home_q3"], errors="coerce") + pd.to_numeric(g["home_q4"], errors="coerce") + hot
            ap_c, hp_c = "_a_h2", "_h_h2"
    elif market_slug.startswith(("q1-", "q2-", "q3-", "q4-")):
        q = market_slug[:2]
        if f"away_{q}" in g.columns and f"home_{q}" in g.columns:
            ap_c, hp_c = f"away_{q}", f"home_{q}"

    if ap_c is None or hp_c is None:
        g["away_val"] = np.nan
        g["home_val"] = np.nan
        g["outcome_val"] = np.nan
        return g

    av = pd.to_numeric(g[ap_c], errors="coerce")
    hv = pd.to_numeric(g[hp_c], errors="coerce")
    g["away_val"] = av
    g["home_val"] = hv
    if market_kind in ("spread", "moneyline"):
        g["outcome_val"] = hv - av  # home margin (> open_line, where ML open_line == 0.0)
    elif market_kind == "ou":
        g["outcome_val"] = hv + av  # combined total (> open_line)
    else:
        g["outcome_val"] = np.nan
    return g


def _build_team_pit_features(panel: pd.DataFrame, games_df: pd.DataFrame) -> pd.DataFrame:
    """Build strictly open-as-of team form & rest features from prior finished games (`pb_end_utc <= open_upd_utc`)."""
    if "pb_end_utc" not in games_df.columns or games_df["pb_end_utc"].isna().mean() > 0.25:
        return attach_panel_only_stub_features(panel)

    op_ts = pd.to_datetime(panel["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError("open_upd_utc contains NaT in game panel")

    ap_col = "away_points" if "away_points" in games_df.columns else "away_score"
    hp_col = "home_points" if "home_points" in games_df.columns else "home_score"
    g = games_df.dropna(subset=["pb_end_utc", ap_col, hp_col]).copy()
    g["g_dt"] = pd.to_datetime(g["game_date"].astype(str).str[:10]).astype("datetime64[ns]")
    g["ap"] = pd.to_numeric(g[ap_col], errors="coerce")
    g["hp"] = pd.to_numeric(g[hp_col], errors="coerce")

    home_log = pd.DataFrame({
        "team_c": g["home_abbr"],
        "g_dt": g["g_dt"],
        "tip_utc": pd.to_datetime(g["tip_utc"], utc=True),
        "pb_end_utc": pd.to_datetime(g["pb_end_utc"], utc=True),
        "margin": g["hp"] - g["ap"],
        "tot": g["hp"] + g["ap"],
    })
    away_log = pd.DataFrame({
        "team_c": g["away_abbr"],
        "g_dt": g["g_dt"],
        "tip_utc": pd.to_datetime(g["tip_utc"], utc=True),
        "pb_end_utc": pd.to_datetime(g["pb_end_utc"], utc=True),
        "margin": g["ap"] - g["hp"],
        "tot": g["hp"] + g["ap"],
    })
    tlog = pd.concat([home_log, away_log], ignore_index=True).sort_values(
        ["team_c", "pb_end_utc", "g_dt"], kind="mergesort"
    )
    by = tlog.groupby("team_c", sort=False)
    tlog["margin_l10"] = by["margin"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    tlog["total_l10"] = by["tot"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    tlog["last_g_dt"] = tlog["g_dt"]

    q = panel[["away_c", "home_c", "g_date"]].copy()
    q["_pos"] = np.arange(len(q))
    q["open_upd_utc"] = op_ts.to_numpy()
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q["target_dt"] = pd.to_datetime(q["g_date"].astype(str).str[:10]).astype("datetime64[ns]")
    q_s = q.sort_values("open_upd_utc", kind="mergesort")
    tl_s = tlog.sort_values("pb_end_utc", kind="mergesort")

    mh = pd.merge_asof(
        q_s.rename(columns={"home_c": "team_c"}),
        tl_s[["team_c", "margin_l10", "total_l10", "last_g_dt", "tip_utc", "pb_end_utc"]],
        left_on="open_upd_utc",
        right_on="pb_end_utc",
        by="team_c",
        allow_exact_matches=True,
        direction="backward",
    ).sort_values("_pos")

    ma = pd.merge_asof(
        q_s.rename(columns={"away_c": "team_c"}),
        tl_s[["team_c", "margin_l10", "total_l10", "last_g_dt", "tip_utc", "pb_end_utc"]],
        left_on="open_upd_utc",
        right_on="pb_end_utc",
        by="team_c",
        allow_exact_matches=True,
        direction="backward",
    ).sort_values("_pos")

    q_day = mh["target_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    h_day = mh["last_g_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    a_day = ma["last_g_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    rest_h = np.where(mh["last_g_dt"].notna(), np.clip(q_day - h_day, 0, 14), 7.0)
    rest_a = np.where(ma["last_g_dt"].notna(), np.clip(q_day - a_day, 0, 14), 7.0)

    has_form = (mh["margin_l10"].notna() & ma["margin_l10"].notna()).to_numpy(float)
    max_pb_end = pd.concat([mh["pb_end_utc"], ma["pb_end_utc"]], axis=1).max(axis=1)
    max_pb_tip = pd.concat([mh["tip_utc"], ma["tip_utc"]], axis=1).max(axis=1)
    max_pb_end = max_pb_end.where(has_form == 1.0, pd.NaT)
    max_pb_tip = max_pb_tip.where(has_form == 1.0, pd.NaT)

    n = len(panel)
    return pd.DataFrame(
        {
            "has_form": has_form,
            "home_margin_l10": mh["margin_l10"].fillna(0.0).to_numpy(float),
            "away_margin_l10": ma["margin_l10"].fillna(0.0).to_numpy(float),
            "home_total_l10": mh["total_l10"].fillna(0.0).to_numpy(float),
            "away_total_l10": ma["total_l10"].fillna(0.0).to_numpy(float),
            "rest_diff": rest_h - rest_a,
            "home_is_b2b": (rest_h == 1).astype(float),
            "away_is_b2b": (rest_a == 1).astype(float),
            "inj_covered": np.zeros(n, dtype=float),
            "own_inj_listed": np.zeros(n, dtype=float),
            "own_inj_q_or_worse": np.zeros(n, dtype=float),
            "team_out_count": np.zeros(n, dtype=float),
            "team_q_count": np.zeros(n, dtype=float),
            "team_missing_min_l10": np.zeros(n, dtype=float),
            "inj_report_id": pd.Series([None] * n, index=panel.index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
            "prior_boxscore_tip_utc": pd.to_datetime(max_pb_tip.to_numpy(), utc=True),
            "prior_boxscore_end_utc": pd.to_datetime(max_pb_end.to_numpy(), utc=True),
        },
        index=panel.index,
    )


def _measure_game_outcome_coverage(
    df: pd.DataFrame,
    series: str,
    game_matches: pd.DataFrame,
    valid_game_ids: set,
    grace_min: float = PREGAME_GRACE_MIN,
    min_coverage: float = MIN_CROSSWALK_COVERAGE,
) -> dict:
    ref_mask = is_reference_quote_mask(df)
    d = df[ref_mask].copy()
    if "season_type" in d.columns:
        d = d[d["season_type"].astype(str).str.upper() != "PRE"]
    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    d = d[d["odds"].notna() & (d["odds"] > PLACEHOLDER_LOW) & (d["odds"] < PLACEHOLDER_HIGH) & (d["odds"].abs() >= 100)]
    sched = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    upd = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = upd.notna() & sched.notna() & (((upd - sched).dt.total_seconds() / 60.0) > grace_min)
    d = d[~late]
    evs = d[["event_id", "date"]].drop_duplicates("event_id").copy()
    gm_map = game_matches.set_index("event_id")["game_id"].to_dict()
    evs["game_id"] = evs["event_id"].map(gm_map)
    has_match = evs["game_id"].notna() & evs["game_id"].isin(valid_game_ids)
    cov_rate = float(has_match.mean()) if len(evs) else 0.0
    return {
        "series": series,
        "n_events": int(len(evs)),
        "n_matched_with_outcome": int(has_match.sum()),
        "joint_coverage_rate": round(cov_rate, 6),
        "coverage_bar": min_coverage,
        "passes_bar": bool(len(evs) > 0 and cov_rate >= min_coverage),
        "status": "PASS" if (len(evs) > 0 and cov_rate >= min_coverage) else "FAIL_CLOSED",
    }


def _sport_walkforward_spec(sport: str) -> dict:
    if sport in ("NBA", "NHL"):
        return {
            "fit_end_date": "2025-07-31", "val_start_date": "2024-10-01",
            "grade_start_date": "2025-08-01", "grade_end_date": "2026-07-31",
            "cutoff": "2026-01-15", "fold_name": "fold2_2025_26", "partial": False,
        }
    if sport == "NFL":
        return {
            "fit_end_date": "2025-03-01", "val_start_date": "2024-08-01",
            "grade_start_date": "2025-08-01", "grade_end_date": "2026-03-01",
            "cutoff": "2025-11-15", "fold_name": "fold2_2025", "partial": False,
        }
    if sport == "WNBA":
        return {
            "fit_end_date": "2024-12-31", "val_start_date": "2024-07-15",
            "grade_start_date": "2025-01-01", "grade_end_date": "2025-12-31",
            "cutoff": "2025-07-15", "fold_name": "fold2_2025", "partial": False,
        }
    if sport in ("NCAAB", "NCAAF"):
        return {
            "fit_end_date": "2025-07-31", "val_start_date": "2024-09-01",
            "grade_start_date": "2025-08-01", "grade_end_date": "2026-11-26",
            "cutoff": "2026-01-15", "fold_name": "fold2_2025_26_partial", "partial": True,
        }
    # UFC
    return {
        "fit_end_date": "2024-12-31", "val_start_date": "2024-01-01",
        "grade_start_date": "2025-01-01", "grade_end_date": "2025-12-31",
        "cutoff": "2025-07-01", "fold_name": "fold2_2025", "partial": False,
    }


def run_game_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
    """Run Steps 1-4 + walk-forward + gates + garble check for any game-line series."""
    sport_prefix, _, market_slug = series.split("/")
    sport = sport_prefix.upper()
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {"series": series, "sport": sport, "family": "games", "status": "NOT TESTED", "reason": struct["reason"], "structure": struct}

    panel, panel_counts = build_generic_open_close_panels(df, dedup, market_kind=struct["market_kind"], is_prop=False)
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts, min_paired=150, min_eval_depth=80)
    if not ok_panel:
        return {"series": series, "sport": sport, "family": "games", "status": "NOT TESTED", "reason": panel_reason, "panel_counts": panel_counts}

    # UFC lacks fighter-ID outcome crosswalk in BettingPros (away/home are numeric BP fighter IDs)
    if sport == "UFC":
        del df
        gc.collect()
        return {
            "series": series, "sport": sport, "family": "games", "status": "NOT TESTED",
            "reason": "outcome join below 95% (0.00%; numeric BP fighter IDs without fighter-ID crosswalk)",
            "panel_counts": panel_counts,
        }

    ev_df = df[["event_id", "date", "away", "home"]].drop_duplicates("event_id").copy()
    need_periods = any(tok in market_slug for tok in ("first-half", "second-half", "q1-", "q2-", "q3-", "q4-", "safety"))

    if sport == "NBA":
        gm_master = _load_nba_games_master(cache_dir)
        gm_matches = _match_games_by_date_teams(ev_df, gm_master, canon_nba_team)
    elif sport == "NHL":
        gm_master = _load_nhl_games_master(cache_dir)
        gm_matches = _match_games_by_date_teams(ev_df, gm_master, canon_nhl_team)
    elif sport == "NFL":
        gm_master = _load_nfl_games_master(cache_dir, need_periods=need_periods)
        gm_matches = _match_games_by_date_teams(ev_df, gm_master, canon_nfl_team)
    elif sport == "WNBA":
        w_assets = load_wnba_espn_assets(cache_dir=cache_dir, fetch_boxscores=False)
        gm_master = w_assets["games"].copy()
        gm_master["tip_utc"] = pd.to_datetime(gm_master["start_utc"], utc=True, errors="coerce")
        gm_master["pb_end_utc"] = gm_master["tip_utc"] + pd.Timedelta(hours=2.5)
        gm_matches = _match_games_by_date_teams(ev_df, gm_master, canon_wnba_team)
    elif sport == "NCAAB":
        mbb = load_ncaab_hoopr_assets(cache_dir=cache_dir, include_player_box=False)
        sched = mbb["schedules"]
        gm_matches = build_ncaab_game_matches(ev_df, sched)
        gm_matches["away_c"] = gm_matches["away_u"]
        gm_matches["home_c"] = gm_matches["home_u"]
        gm_master = sched[sched["status_type_completed"].fillna(False).astype(bool)].copy()
        gm_master["game_date"] = pd.to_datetime(gm_master["date"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        gm_master["away_abbr"] = gm_master["away_abbreviation"].map(canon_ncaab_team)
        gm_master["home_abbr"] = gm_master["home_abbreviation"].map(canon_ncaab_team)
        gm_master["tip_utc"] = pd.to_datetime(gm_master["date"], utc=True, errors="coerce")
        gm_master["pb_end_utc"] = gm_master["tip_utc"] + pd.Timedelta(hours=2.5)
        if "status_period" in gm_master.columns and "format_regulation_periods" in gm_master.columns:
            sp_n = pd.to_numeric(gm_master["status_period"], errors="coerce")
            reg_n = pd.to_numeric(gm_master["format_regulation_periods"], errors="coerce").fillna(2.0)
            gm_master["went_ot"] = (sp_n > reg_n).where(sp_n.notna(), np.nan)
    elif sport == "NCAAF":
        gm_master = _load_ncaaf_games_master(cache_dir)
        gm_master["tip_utc"] = pd.to_datetime(gm_master["start_utc"], utc=True, errors="coerce")
        gm_master["pb_end_utc"] = gm_master["tip_utc"] + pd.Timedelta(hours=3.5)
        gm_matches = _match_games_by_date_teams(ev_df, gm_master, canon_ncaaf_team)
    else:
        raise ValueError(f"Unsupported game sport: {sport}")

    gm_out = _compute_game_outcome_values(gm_master, market_slug, struct["market_kind"])
    if struct["market_kind"] == "team_ou":
        valid_gids = set(gm_out.loc[gm_out["away_val"].notna() & gm_out["home_val"].notna(), "game_id"].tolist())
    else:
        valid_gids = set(gm_out.loc[gm_out["outcome_val"].notna(), "game_id"].tolist())

    cov = _measure_game_outcome_coverage(df, series, gm_matches, valid_gids)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": sport, "family": "games", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    gm_cols = ["event_id", "game_id", "g_date", "away_c", "home_c"] + (["swapped"] if "swapped" in gm_matches.columns else [])
    gm_ok = gm_matches[gm_matches["game_id"].notna()][gm_cols].drop_duplicates("event_id")
    panel = panel.merge(gm_ok, on="event_id", how="inner")
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["family"] = series
    panel["stat"] = market_slug
    panel["row_id"] = [f"{series}:{e}:{it}" for e, it in zip(panel["event_id"], panel["item_id"])]

    panel = panel.merge(gm_out[["game_id", "outcome_val", "away_val", "home_val"]].drop_duplicates("game_id"), on="game_id", how="left")
    swapped = panel["swapped"].fillna(False).to_numpy(bool) if "swapped" in panel.columns else np.zeros(len(panel), dtype=bool)
    if struct["market_kind"] == "team_ou":
        h_v = np.where(swapped, panel["away_val"], panel["home_val"])
        a_v = np.where(swapped, panel["home_val"], panel["away_val"])
        panel["actual"] = np.where(panel["item_id"] == "home", h_v, a_v)
    elif struct["market_kind"] in ("spread", "moneyline"):
        panel["actual"] = np.where(swapped, -panel["outcome_val"], panel["outcome_val"])
    else:
        panel["actual"] = panel["outcome_val"]
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

    feat = _build_team_pit_features(panel, gm_master)
    use_team_feat = (feat["has_form"].mean() >= 0.50) if "home_margin_l10" in feat.columns else False
    feat_cols = list(GAME_TEAM_FEATURES) if use_team_feat else list(PANEL_ONLY_FEATURES)
    panel = pd.concat([panel, feat], axis=1)

    graded = panel[panel["actual"].notna()].copy()
    if struct["market_kind"] == "yesno":
        non_push = graded.copy()
        non_push["y_open"] = (non_push["actual"].to_numpy(float) >= 0.5).astype(float)
        non_push["is_push_modal"] = False
        non_push["y_modal"] = non_push["y_open"]
        n_pushes = 0
    else:
        is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
        n_pushes = int(is_push.sum())
        non_push = graded[~is_push].copy()
        non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
        non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
        non_push["y_modal"] = np.where(
            non_push["is_push_modal"], np.nan,
            (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
        )

    asof_full = assert_open_asof_discipline(non_push, label=f"{series}:non_push")
    wf = _sport_walkforward_spec(sport)

    dates_s = non_push["date"].astype(str).str[:10]
    n_tr_in = int(((dates_s < wf["val_start_date"]) & non_push["passes_train_depth"]).sum())
    n_va_in = int(((dates_s >= wf["val_start_date"]) & (dates_s <= wf["fit_end_date"]) & non_push["passes_train_depth"]).sum())
    n_gr_ev = int(((dates_s >= wf["grade_start_date"]) & (dates_s <= wf["grade_end_date"]) & non_push["passes_eval_depth"]).sum())
    if n_tr_in < 80 or n_va_in < 40 or n_gr_ev < 40:
        return {
            "series": series, "sport": sport, "family": "games", "status": "NOT TESTED",
            "reason": f"insufficient history (tr_inner={n_tr_in}, val_inner={n_va_in}, grade_eval={n_gr_ev})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    scored_f2, meta_f2 = fit_predict_walkforward_generic(
        non_push, series, feat_cols,
        fit_end_date=wf["fit_end_date"], val_start_date=wf["val_start_date"],
        grade_start_date=wf["grade_start_date"], grade_end_date=wf["grade_end_date"],
        fold_name=wf["fold_name"],
        min_train_inner=80, min_val_inner=40, min_grade_eval=40,
    )
    graded_res = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    clean_p = scored_f2[["row_id", "date", "p_glm", "p_lgb"]].copy()
    del scored_f2
    gc.collect()

    # Future-garble check
    if use_team_feat:
        drop_feat = [c for c in feat.columns if c in non_push.columns]
        base_panel = non_push.drop(columns=drop_feat).copy()

        def _g_score(gm_t: pd.DataFrame) -> pd.DataFrame:
            ft = _build_team_pit_features(base_panel, gm_t)
            full = pd.concat([base_panel, ft], axis=1)
            sc, _ = fit_predict_walkforward_generic(
                full, series, feat_cols,
                fit_end_date=wf["fit_end_date"], val_start_date=wf["val_start_date"],
                grade_start_date=wf["grade_start_date"], grade_end_date=wf["grade_end_date"],
                fold_name="garble_check",
                min_train_inner=80, min_val_inner=40, min_grade_eval=40,
            )
            return sc[["row_id", "date", "p_glm", "p_lgb"]]

        gm_g = gm_master.copy()
        ap_c = "away_points" if "away_points" in gm_g.columns else "away_score"
        hp_c = "home_points" if "home_points" in gm_g.columns else "home_score"
        gm_g = garble_columns(gm_g, [ap_c, hp_c], gm_g["game_date"].astype(str).str[:10] >= wf["cutoff"], seed=123)
        garb_p = _g_score(gm_g)
        diff_b = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto=wf["cutoff"], after=False)
        diff_a = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto=wf["cutoff"], after=True)
        garble_res = garble_summarize(diff_b, diff_a, int((clean_p["date"].astype(str) <= wf["cutoff"]).sum()))
        garble_res["cutoff_date"] = wf["cutoff"]
    else:
        garble_res = {"leak": False, "power_ok": True, "note": "panel-only strict train<=fit_end"}

    g = graded_res["recalibrated_gate_grid"]
    verdict = "PASS" if g["overall_phase2_eligible"] else "FAIL"
    return {
        "series": series, "sport": sport, "family": "games", "status": "TESTED",
        "verdict": verdict,
        "partial_eval": wf["partial"],
        "feature_mode": f"panel+{sport.lower()}_pit_team_form_rest" if use_team_feat else "panel-only",
        "walkforward_split": f"fit<={wf['fit_end_date']}, val>={wf['val_start_date']}, grade={wf['grade_start_date']}..{wf['grade_end_date']}",
        "panel_counts": panel_counts,
        "crosswalk_coverage": cov,
        "n_pushes_excluded": n_pushes,
        "asof_full_audit": asof_full,
        "fold2_meta": meta_f2,
        "fold2_grades": graded_res["fold2_grades"],
        "fold2_bets": graded_res["fold2_bets"],
        "recalibrated_gate_grid": g,
        "garble_test": garble_res,
    }
