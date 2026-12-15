"""Data loading, window splitting, and BettingPros RA grading panel builder for OPS-185."""

import os
import re
import subprocess
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

import config

REQUIRED_FRAME_COLUMNS = (
    "game_id",
    "person_id",
    "team_id",
    "game_date",
    "reb36_mu",
    "ast36_mu",
    "exp_minutes",
    "t1_pace",
    "t1_pts",
)

OUTCOME_COLUMNS = ["game_id", "person_id", "reb", "ast"]

PANEL_COLUMNS = [
    "game_id",
    "person_id",
    "player",
    "line",
    "p_panel",
    "n_books",
    "actual",
    "y_over",
    "dnp_priced",
    "game_date",
]

BOOK_PREFERENCE = (
    "DraftKings",
    "FanDuel",
    "BetMGM",
    "Caesars",
    "Fanatics",
    "Hard Rock",
)
_BOOK_RANK = {name: idx for idx, name in enumerate(BOOK_PREFERENCE)}

_TEAM_TRICODE_ALIASES = (("NOR", "NOP"), ("PHO", "PHX"), ("UTH", "UTA"))


def norm(s: object) -> str:
    """Normalize player name identically to mod-pra-refinement/code/panel_2526.py."""
    s_norm = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s_norm = s_norm.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s_norm = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s_norm)
    return re.sub(r"\s+", " ", s_norm).strip()


def implied_prob(odds: float | np.ndarray) -> np.ndarray:
    """Convert American odds to raw implied probability."""
    arr = np.asarray(odds, dtype=float)
    if arr.ndim == 0:
        val = float(arr)
        return np.array((-val) / (-val + 100.0) if val < 0 else 100.0 / (val + 100.0))
    neg = arr < 0
    out = np.empty_like(arr, dtype=float)
    out[neg] = (-arr[neg]) / (-arr[neg] + 100.0)
    out[~neg] = 100.0 / (arr[~neg] + 100.0)
    return out


def load_frame(path: str) -> pd.DataFrame:
    """Load a MOD-36 pregame-pool frame parquet and assert required columns."""
    df = pd.read_parquet(path)
    missing = [col for col in REQUIRED_FRAME_COLUMNS if col not in df.columns]
    assert not missing, f"Missing required frame columns: {missing}"
    return df


def load_outcomes(path: str) -> pd.DataFrame:
    """Load repaired player-game outcomes and derive RA = reb + ast."""
    try:
        df = pd.read_parquet(path, columns=OUTCOME_COLUMNS)
    except (TypeError, ValueError):
        df = pd.read_parquet(path)[OUTCOME_COLUMNS].copy()
    df["ra"] = df["reb"] + df["ast"]
    return df


def _gcloud_env() -> dict:
    env = os.environ.copy()
    env["GOOGLE_APPLICATION_CREDENTIALS"] = config.GOOGLE_APPLICATION_CREDENTIALS
    return env


def _list_gcs_dates(start: str, end: str) -> List[Tuple[str, str]]:
    """List available YYYY-MM-DD.parquet objects under BP_RA_GCS_PREFIX within [start, end]."""
    cmd = [config.GCLOUD_BIN, "storage", "ls", config.BP_RA_GCS_PREFIX]
    res = subprocess.run(cmd, env=_gcloud_env(), capture_output=True, text=True, check=True)
    found: List[Tuple[str, str]] = []
    for line in res.stdout.splitlines():
        uri = line.strip()
        if not uri.endswith(".parquet"):
            continue
        base = os.path.basename(uri)
        date_str = base[:-8]  # strip .parquet
        if len(date_str) == 10 and start <= date_str <= end:
            found.append((date_str, uri))
    found.sort(key=lambda item: item[0])
    return found


def _download_missing_gcs_files(
    date_uris: Sequence[Tuple[str, str]],
    cache_dir: str,
    batch_size: int = 100,
) -> List[str]:
    """Download any missing daily parquet files into cache_dir using gcloud storage cp."""
    os.makedirs(cache_dir, exist_ok=True)
    local_paths: List[str] = []
    missing_uris: List[str] = []
    for date_str, uri in date_uris:
        local_path = os.path.join(cache_dir, f"{date_str}.parquet")
        local_paths.append(local_path)
        if not os.path.exists(local_path):
            missing_uris.append(uri)

    env = _gcloud_env()
    dest = cache_dir.rstrip("/") + "/"
    for i in range(0, len(missing_uris), batch_size):
        chunk = missing_uris[i : i + batch_size]
        cmd = [config.GCLOUD_BIN, "storage", "cp", *chunk, dest]
        subprocess.run(cmd, env=env, check=True)

    return local_paths


def _load_default_panel_lookups() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load person_map, team_map, team_game home rows, and regular-season RA outcomes."""
    person_map = pd.read_parquet(config.PERSON_MAP_PATH)
    team_map = pd.read_parquet(config.TEAM_MAP_PATH)
    team_game = pd.read_parquet(
        config.TEAM_GAME_PATH,
        columns=["game_id", "team_id", "is_home", "season", "season_type", "game_date", "home_team_id"],
    )
    outcomes = pd.read_parquet(
        config.OUTCOMES_PATH,
        columns=["game_id", "person_id", "reb", "ast", "season_type"],
    )
    return person_map, team_map, team_game, outcomes


def _empty_panel() -> pd.DataFrame:
    return pd.DataFrame({col: pd.Series(dtype=dt) for col, dt in [
        ("game_id", "int64"),
        ("person_id", "int64"),
        ("player", "object"),
        ("line", "float64"),
        ("p_panel", "float64"),
        ("n_books", "int64"),
        ("actual", "float64"),
        ("y_over", "int64"),
        ("dnp_priced", "bool"),
        ("game_date", "object"),
    ]})


def panel_from_frames(
    frames: Sequence[pd.DataFrame],
    person_map_df: Optional[pd.DataFrame] = None,
    team_map_df: Optional[pd.DataFrame] = None,
    team_game_df: Optional[pd.DataFrame] = None,
    outcomes_df: Optional[pd.DataFrame] = None,
    files_read: Optional[int] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Transform raw BettingPros RA DataFrames into the de-vigged grading panel.

    Pure transform factored out from GCS I/O so synthetic unit tests run offline.
    """
    stats: Dict[str, Any] = {
        "files_read": int(files_read if files_read is not None else len(frames)),
        "files_nonempty": 0,
        "rows_raw": 0,
        "dropped_season_type": 0,
        "dropped_event_status": 0,
        "dropped_book_kind": 0,
        "dropped_not_main": 0,
        "dropped_missing_fields": 0,
        "dropped_stale_snapshot": 0,
        "dropped_unpaired_sides": 0,
        "dropped_non_chosen_line": 0,
        "dropped_skin_dupes": 0,
        "dropped_lt2_books": 0,
        "unmapped_game": 0,
        "unmapped_player": 0,
        "no_outcome_kept": 0,
        "panel_rows": 0,
    }

    nonempty = [f for f in frames if f is not None and len(f) > 0]
    stats["files_nonempty"] = len(nonempty)
    if not nonempty:
        return _empty_panel(), stats

    raw = pd.concat(nonempty, ignore_index=True)
    stats["rows_raw"] = int(len(raw))

    # Filter rules (track drops sequentially for clean accounting)
    mask_reg = raw["season_type"] == "REG"
    stats["dropped_season_type"] = int((~mask_reg).sum())
    df = raw[mask_reg].copy()

    mask_closed = df["event_status"] == "closed"
    stats["dropped_event_status"] = int((~mask_closed).sum())
    df = df[mask_closed].copy()

    mask_book = df["book_kind"] == "book"
    stats["dropped_book_kind"] = int((~mask_book).sum())
    df = df[mask_book].copy()

    is_main = df["is_main"].fillna(False).astype(bool)
    stats["dropped_not_main"] = int((~is_main).sum())
    df = df[is_main].copy()

    req_cols = ["event_id", "player_id", "player", "book", "line", "side", "odds", "scheduled", "home", "updated"]
    valid = df[req_cols].notna().all(axis=1)
    df["side"] = df["side"].astype(str).str.lower().str.strip()
    valid = valid & df["side"].isin(["over", "under"]) & (df["odds"].astype(float) != 0.0)
    stats["dropped_missing_fields"] = int((~valid).sum())
    df = df[valid].copy()

    if len(df) == 0:
        return _empty_panel(), stats

    # Latest snapshot per (event_id, player_id, book, line, side) by updated
    df["_updated_dt"] = pd.to_datetime(df["updated"])
    n_before_snap = len(df)
    df = (
        df.sort_values("_updated_dt")
        .drop_duplicates(["event_id", "player_id", "book", "line", "side"], keep="last")
        .copy()
    )
    stats["dropped_stale_snapshot"] = int(n_before_snap - len(df))

    # Derive NY game_date from scheduled timestamp (UTC -> America/New_York)
    df["gdate"] = (
        pd.to_datetime(df["scheduled"], utc=True)
        .dt.tz_convert("America/New_York")
        .dt.date
    )
    df["line"] = df["line"].astype(float)
    df["odds"] = df["odds"].astype(float)

    # Event metadata (scheduled date & home tricode) and player name per (event_id, player_id)
    event_meta = (
        df.drop_duplicates("event_id")
        .set_index("event_id")[["gdate", "home"]]
        .to_dict("index")
    )
    player_names = (
        df.drop_duplicates(["gdate", "event_id", "player_id"])
        .set_index(["gdate", "event_id", "player_id"])["player"]
        .to_dict()
    )

    # Pair over and under per (gdate, event_id, player_id, book, line)
    over = df[df["side"] == "over"][
        ["gdate", "event_id", "player_id", "book", "line", "odds"]
    ].rename(columns={"odds": "over_odds"})
    under = df[df["side"] == "under"][
        ["gdate", "event_id", "player_id", "book", "line", "odds"]
    ].rename(columns={"odds": "under_odds"})

    paired = over.merge(
        under,
        on=["gdate", "event_id", "player_id", "book", "line"],
        how="inner",
    )
    n_lines_total = df[["gdate", "event_id", "player_id", "book", "line"]].drop_duplicates().shape[0]
    stats["dropped_unpaired_sides"] = int(n_lines_total - len(paired))

    if len(paired) == 0:
        return _empty_panel(), stats

    q_over = implied_prob(paired["over_odds"].to_numpy())
    q_under = implied_prob(paired["under_odds"].to_numpy())
    paired["q_over"] = q_over
    paired["q_under"] = q_under
    paired["p_over"] = q_over / (q_over + q_under)
    paired["dist_even"] = np.abs(q_over - 0.5)

    # Closest-to-even line per (gdate, event_id, player_id, book)
    n_paired = len(paired)
    chosen = (
        paired.sort_values(["gdate", "event_id", "player_id", "book", "dist_even", "line"])
        .drop_duplicates(["gdate", "event_id", "player_id", "book"], keep="first")
        .copy()
    )
    stats["dropped_non_chosen_line"] = int(n_paired - len(chosen))

    # Skin dedupe within (gdate, event_id, player_id) by (line, over_odds, under_odds)
    chosen["_book_rank"] = chosen["book"].map(lambda b: _BOOK_RANK.get(str(b), len(BOOK_PREFERENCE)))
    n_before_skin = len(chosen)
    indep = (
        chosen.sort_values(["gdate", "event_id", "player_id", "_book_rank", "book"])
        .drop_duplicates(
            ["gdate", "event_id", "player_id", "line", "over_odds", "under_odds"],
            keep="first",
        )
        .copy()
    )
    stats["dropped_skin_dupes"] = int(n_before_skin - len(indep))

    # Load lookup tables if not provided
    if any(x is None for x in (person_map_df, team_map_df, team_game_df, outcomes_df)):
        def_pm, def_tm, def_tg, def_oc = _load_default_panel_lookups()
        person_map_df = person_map_df if person_map_df is not None else def_pm
        team_map_df = team_map_df if team_map_df is not None else def_tm
        team_game_df = team_game_df if team_game_df is not None else def_tg
        outcomes_df = outcomes_df if outcomes_df is not None else def_oc

    tri2id = dict(zip(team_map_df["tricode"], team_map_df["team_id"]))
    for alias, canon in _TEAM_TRICODE_ALIASES:
        if canon in tri2id:
            tri2id[alias] = tri2id[canon]

    name2id = dict(zip(person_map_df["norm_name"], person_map_df["person_id"]))

    tg_home = team_game_df[team_game_df["is_home"]].copy()
    if "season_type" in tg_home.columns:
        tg_home = tg_home[tg_home["season_type"] == "regular_season"].copy()
    tg_home["gdate"] = pd.to_datetime(tg_home["game_date"]).dt.date
    game_lookup = {
        (r.gdate, int(r.home_team_id)): (int(r.game_id), str(r.game_date)[:10])
        for r in tg_home.itertuples(index=False)
    }

    oc_df = outcomes_df
    if "season_type" in oc_df.columns:
        oc_df = oc_df[oc_df["season_type"] == "regular_season"]
    outcome_map = {
        (int(r.game_id), int(r.person_id)): float(r.reb + r.ast)
        for r in oc_df.itertuples(index=False)
    }

    # Panel line (modal chosen line across independent books; ties: median) & p_panel
    rows: List[Dict[str, Any]] = []
    for (gdate, ev_id, bp_pid), grp in indep.groupby(["gdate", "event_id", "player_id"], sort=False):
        counts = grp["line"].value_counts()
        max_cnt = counts.max()
        modes = counts[counts == max_cnt].index.to_numpy(dtype=float)
        panel_line = float(np.median(modes)) if len(modes) > 1 else float(modes[0])

        at_line = grp[grp["line"] == panel_line]
        n_books = int(len(at_line))
        if n_books < 2:
            stats["dropped_lt2_books"] += 1
            continue

        p_panel = float(np.median(at_line["p_over"].to_numpy(dtype=float)))
        ev_info = event_meta[ev_id]
        hid = tri2id.get(ev_info["home"])
        gkey = (ev_info["gdate"], int(hid)) if hid is not None else None
        if gkey is None or gkey not in game_lookup:
            stats["unmapped_game"] += 1
            continue
        game_id, game_date_str = game_lookup[gkey]

        pname = player_names[(gdate, ev_id, bp_pid)]
        pid = name2id.get(norm(pname))
        if pid is None:
            stats["unmapped_player"] += 1
            continue
        pid = int(pid)

        actual = outcome_map.get((game_id, pid))
        dnp_priced = actual is None
        if dnp_priced:
            stats["no_outcome_kept"] += 1
            actual = 0.0

        rows.append(
            {
                "game_id": game_id,
                "person_id": pid,
                "player": str(pname),
                "line": panel_line,
                "p_panel": p_panel,
                "n_books": n_books,
                "actual": float(actual),
                "y_over": int(actual > panel_line),
                "dnp_priced": bool(dnp_priced),
                "game_date": game_date_str,
            }
        )

    if not rows:
        return _empty_panel(), stats

    out = (
        pd.DataFrame(rows)
        .drop_duplicates(["game_id", "person_id"])
        .sort_values(["game_date", "game_id", "person_id"])
        .reset_index(drop=True)
    )
    out = out[PANEL_COLUMNS]
    stats["panel_rows"] = int(len(out))
    return out, stats


def build_ra_panel_with_stats(
    start: str,
    end: str,
    cache_dir: str,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Download missing BP RA daily parquets in [start, end] and build the grading panel."""
    date_uris = _list_gcs_dates(start, end)
    local_paths = _download_missing_gcs_files(date_uris, cache_dir)
    frames = [pd.read_parquet(p) for p in local_paths]
    return panel_from_frames(frames, files_read=len(local_paths))


def build_ra_panel(start: str, end: str, cache_dir: str) -> pd.DataFrame:
    """Build the BettingPros RA grading witness panel and print assembly stats."""
    panel, stats = build_ra_panel_with_stats(start, end, cache_dir)
    print(f"build_ra_panel stats ({start}..{end}): {stats}")
    return panel


def split_windows(df: pd.DataFrame) -> pd.DataFrame:
    """Assign each row to 'fit', 'dev', 'holdout', or 'other' by game_date."""
    out = df.copy()
    dates = pd.to_datetime(out["game_date"]).dt.strftime("%Y-%m-%d")
    window = pd.Series("other", index=out.index, dtype="object")

    for name, (start, end) in config.WINDOWS.items():
        mask = (dates >= start) & (dates <= end)
        window = window.where(~mask, name)

    out["window"] = window
    return out


if __name__ == "__main__":
    frame = load_frame(config.FRAME_2526_PATH)
    print(f"Loaded {config.FRAME_2526_PATH}: {len(frame)} rows")
