"""Canonical manifest-enforcing reader and local cache for BettingPros library v1 + outside assets.

Enforces all manifest exclusions, feed-glitch filtering (odds < -100,000), read-time repairs,
and unconditional hard drop of the BettingPros `team` column (which is current-team, not PIT).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Iterable

import pandas as pd

DEFAULT_MANIFEST_PATH = Path(
    os.environ.get(
        "BETTINGPROS_MANIFEST_PATH",
        "/home/hatch/workspace/beezy/bettingpros-library-v1/manifest.json",
    )
)
DEFAULT_CACHE_DIR = Path(
    os.environ.get(
        "MODELING_BUILD1_CACHE",
        "/home/hatch/workspace/beezy/modeling-build1-cache",
    )
)
DEFAULT_ADC_PATH = "/home/hatch/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"
PROJECT_ID = "concrete-crow-445205-m4"
BUCKET_NAME = "concrete-crow-445205-m4-mlb-data"

GLITCH_ODDS_FLOOR = -100_000
PLACEHOLDER_LOW = -5000
PLACEHOLDER_HIGH = 10000
MAX_TWO_WAY_HOLD = 0.12
_DATE_FILE_RE = re.compile(r"/(\d{4}-\d{2}-\d{2})\.parquet$")

BUILD1_SERIES = (
    "nba/props/points",
    "nba/props/rebounds",
    "nhl/props/shots",
    "nhl/props/assists",
)

NBA_HOOPR_SEASONS = (2022, 2023, 2024, 2025, 2026, 2027)


class ExcludedSeriesError(ValueError):
    """Raised when attempting to load an EXCLUDED series from the manifest."""


class UnknownSeriesError(KeyError):
    """Raised when a series id is absent from the manifest."""


def manifest_path() -> Path:
    return DEFAULT_MANIFEST_PATH


def load_manifest(path: Path | None = None) -> dict:
    p = path or manifest_path()
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def manifest_sha256(path: Path | None = None) -> str:
    p = path or manifest_path()
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ensure_adc_env() -> None:
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") and Path(DEFAULT_ADC_PATH).exists():
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = DEFAULT_ADC_PATH


def _gcs_bucket():
    ensure_adc_env()
    from google.cloud import storage

    return storage.Client(project=PROJECT_ID).bucket(BUCKET_NAME)


def clean_bettingpros_frame(df: pd.DataFrame, entry: dict | None = None) -> pd.DataFrame:
    """Apply manifest repairs and hard-drop the non-PIT `team` column on read."""
    if df is None or len(df) == 0:
        out = pd.DataFrame() if df is None else df.copy()
        if "team" in out.columns:
            out = out.drop(columns=["team"])
        return out

    out = df.copy()
    if "team" in out.columns:
        out = out.drop(columns=["team"])

    if entry:
        if entry.get("relabel_market_to") and "market" in out.columns:
            out = out.drop_duplicates().reset_index(drop=True)
            out["market"] = entry["relabel_market_to"]
        restriction = entry.get("read_restriction") or {}
        if restriction.get("earliest_date") and "date" in out.columns:
            out = out[out["date"].astype(str).str[:10] >= restriction["earliest_date"]]

    if "odds" in out.columns:
        odds_num = pd.to_numeric(out["odds"], errors="coerce")
        out = out[odds_num.notna() & ~(odds_num < GLITCH_ODDS_FLOOR)].copy()

    if "date" in out.columns and len(out):
        out = out.sort_values("date", kind="mergesort").reset_index(drop=True)
    return out


def _download_blobs_parallel(bucket, blob_names: list[str], max_workers: int = 16) -> list[pd.DataFrame]:
    def _one(name: str) -> pd.DataFrame:
        data = bucket.blob(name).download_as_bytes()
        return pd.read_parquet(io.BytesIO(data))

    frames: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_one, nm): nm for nm in blob_names}
        for fut in as_completed(futs):
            df = fut.result()
            if len(df):
                frames.append(df)
    return frames


def load_series(
    series: str,
    start: str | None = None,
    end: str | None = None,
    cache_dir: Path | None = None,
    manifest_file: Path | None = None,
    force_refresh: bool = False,
    max_workers: int = 16,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """Load a BettingPros library v1 series, enforcing manifest exclusions and caching locally."""
    manifest = load_manifest(manifest_file)
    entries = {s["id"]: s for s in manifest["series"]}
    if series not in entries:
        raise UnknownSeriesError(f"{series!r} is not in manifest")
    entry = entries[series]
    if entry["status"] == "EXCLUDED":
        raise ExcludedSeriesError(f"{series!r} is EXCLUDED: {entry.get('reason', '')}")

    cdir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
    cdir.mkdir(parents=True, exist_ok=True)
    cache_file = cdir / f"bp_{series.replace('/', '_')}.parquet"

    if not cache_file.exists() or force_refresh:
        bucket = _gcs_bucket()
        restriction = entry.get("read_restriction") or {}
        eff_lo = restriction.get("earliest_date") or entry["date_start"]
        eff_hi = entry["date_end"]
        blob_names: list[str] = []
        for src in entry["sources"]:
            lo = max(eff_lo, src.get("from") or eff_lo)
            hi = min(eff_hi, src.get("to") or eff_hi)
            if lo > hi:
                continue
            prefix = f"{src['prefix']}/{src['folder']}/"
            for blob in bucket.list_blobs(prefix=prefix):
                m = _DATE_FILE_RE.search(blob.name)
                if m and (lo <= m.group(1) <= hi):
                    blob_names.append(blob.name)
        frames = _download_blobs_parallel(bucket, sorted(blob_names), max_workers=max_workers)
        raw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        cleaned = clean_bettingpros_frame(raw, entry=entry)
        cleaned.to_parquet(cache_file, index=False)
        if columns is not None:
            cols_keep = [c for c in columns if c != "team" and c in cleaned.columns]
            cleaned = cleaned[cols_keep]
    else:
        cols_read = [c for c in columns if c != "team"] if columns is not None else None
        cleaned = pd.read_parquet(cache_file, columns=cols_read)
        if "team" in cleaned.columns:
            cleaned = cleaned.drop(columns=["team"])

    if len(cleaned) and (start is not None or end is not None):
        d = cleaned["date"].astype(str).str[:10]
        if start is not None:
            cleaned = cleaned[d >= str(start)[:10]]
            d = cleaned["date"].astype(str).str[:10]
        if end is not None:
            cleaned = cleaned[d <= str(end)[:10]]
        cleaned = cleaned.reset_index(drop=True)
    return cleaned


def cache_gcs_blob(gcs_key: str, cache_dir: Path | None = None, force_refresh: bool = False) -> Path:
    """Download a single GCS blob into cache_dir mirroring its relative key."""
    cdir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
    local_path = cdir / gcs_key
    if local_path.exists() and not force_refresh:
        return local_path
    local_path.parent.mkdir(parents=True, exist_ok=True)
    bucket = _gcs_bucket()
    local_path.write_bytes(bucket.blob(gcs_key).download_as_bytes())
    return local_path


def load_nba_outside_assets(
    seasons: Iterable[int] = NBA_HOOPR_SEASONS,
    cache_dir: Path | None = None,
    force_refresh: bool = False,
) -> dict[str, pd.DataFrame]:
    """Load cached NBA hoopR player_boxscores, schedules, and players_xwalk."""
    pb_frames = []
    sched_frames = []
    for s in seasons:
        p_pb = cache_gcs_blob(f"NBA/hoopr/player_boxscores/player_box_{s}.parquet", cache_dir, force_refresh)
        p_sc = cache_gcs_blob(f"NBA/hoopr/schedules/nba_schedule_{s}.parquet", cache_dir, force_refresh)
        pb_frames.append(pd.read_parquet(p_pb))
        sched_frames.append(pd.read_parquet(p_sc))
    xw_path = cache_gcs_blob("NBA/players_xwalk.csv", cache_dir, force_refresh)
    return {
        "player_boxscores": pd.concat(pb_frames, ignore_index=True),
        "schedules": pd.concat(sched_frames, ignore_index=True),
        "players_xwalk": pd.read_csv(xw_path),
    }


def sync_nba_official_injuries(
    dates: Iterable[str],
    cache_dir: Path | None = None,
    max_workers: int = 16,
) -> Path:
    """Sync parsed report_*.csv files from GCS NBA/injuries/official/{date}/ into cache_dir."""
    cdir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
    inj_root = cdir / "NBA" / "injuries" / "official"
    inj_root.mkdir(parents=True, exist_ok=True)
    target_dates = sorted({str(d)[:10] for d in dates})
    missing_dates = [d for d in target_dates if not (inj_root / d).exists()]
    if not missing_dates:
        return cdir

    bucket = _gcs_bucket()
    to_fetch: list[str] = []

    def _list_day(day: str) -> list[str]:
        return [
            bl.name
            for bl in bucket.list_blobs(prefix=f"NBA/injuries/official/{day}/")
            if bl.name.endswith(".csv")
        ]

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for res in pool.map(_list_day, missing_dates):
            to_fetch.extend(res)

    def _fetch(key: str) -> None:
        lp = cdir / key
        lp.parent.mkdir(parents=True, exist_ok=True)
        lp.write_bytes(bucket.blob(key).download_as_bytes())

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [pool.submit(_fetch, k) for k in to_fetch]
        for f in as_completed(futs):
            f.result()

    for d in missing_dates:
        (inj_root / d).mkdir(parents=True, exist_ok=True)
    return cdir


def load_nhl_outside_assets(
    cache_dir: Path | None = None,
    force_refresh: bool = False,
) -> dict[str, pd.DataFrame]:
    """Load cached NHL masters (games, skaters, goalies, players, assist_split)."""
    keys = {
        "games": "NHL/games_master.csv",
        "skaters": "NHL/skater_boxscores_master.csv",
        "goalies": "NHL/goalie_boxscores_master.csv",
        "players": "NHL/players_master.csv",
        "assist_split": "NHL/assist_split/assist_split.csv",
    }
    out = {}
    for name, gcs_key in keys.items():
        p = cache_gcs_blob(gcs_key, cache_dir, force_refresh)
        out[name] = pd.read_csv(p)
    return out
