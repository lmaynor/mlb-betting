"""Banked walk-forward evidence tables (OPS-20 lane B).

One family's graded history as a single immutable artifact: for every graded
event, the probability that was actually produced BEFORE the event, its market
contemporary, and the outcome -- so a gate read is a table lookup instead of a
re-derivation. Pattern copied from bayesratings' banked walk-forward table
(19 s for 4,879 NFL games) with the guards from Neon RUL-20261127c Q3:

  * Immutable, content-addressed partitions keyed by
    (prop_family, code_git_sha, feature_schema_hash). A partition is written
    once; the writer refuses to overwrite it. New model/code versions bank
    into a NEW partition, never into an existing one.
  * Hard point-in-time constraint: every row carries feature_cutoff_ts (when
    the probability's inputs were last observable) and event_start_ts, and
    `assert_pit` -- called by the writer on every write -- raises unless
    feature_cutoff_ts < event_start_ts for EVERY row. A source whose only
    production stamp cannot prove pre-event production (e.g. a daily archive
    file written after the first puck drop) fails this screen row by row and
    is counted in the build coverage, never stamped with an earlier time.
  * Audit / decomposition payloads live in a sidecar table joined by
    prediction_id, not inline in the lean main table.
  * Provenance is per row: `series` + `provenance` + `source_ref` say exactly
    which as-served record the probability came from. Nothing in this module
    re-prices history: rows are copied from banked as-served records
    (the NHL paper track, the MOD-03 all-rows store), never regenerated.

The canary (`canary_check`) pushes a fixed slice of banked serving inputs
(mu / alpha / line from the sidecar) back through the serving path's own
probability transform (nhl.props.hierarchical.NegBinDist, the exact class
nhl.props.paper_track.snapshot_records prices with) and fails on any drift
beyond tolerance. It covers the distribution-transform seam -- the seam class
that broke silently in Nov 2026 -- not feature construction, which the repo's
train/serve feature-parity harness (scripts/nhl_serving_parity.py) covers.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

MAIN_COLUMNS: tuple[str, ...] = (
    "prediction_id",
    "family",
    "series",
    "provenance",
    "source_ref",
    "source_day",
    "game_key",
    "game_date",
    "player",
    "player_id",
    "player_norm",
    "team",
    "opp",
    "line",
    "p_model",
    "p_served",
    "p_market",
    "model_version",
    "engine",
    "feature_cutoff_ts",
    "event_start_ts",
    "outcome_actual",
    "won_over",
    "graded",
    "outcome_source",
    "banked_at",
)

SIDECAR_COLUMNS: tuple[str, ...] = (
    "prediction_id",
    "mu_first",
    "mu_last",
    "alpha_last",
    "first_ts",
    "first_p_model",
    "first_p_mkt",
    "first_over_odds",
    "first_under_odds",
    "last_over_odds",
    "last_under_odds",
    "n_snaps",
    "n_books",
    "proj_mean",
    "consensus_line",
    "is_alt",
    "best_over_odds",
    "best_over_book",
    "best_under_odds",
    "best_under_book",
    "archive_updated_at",
    "settled_ts",
    "snapshot_ref",
    "settled_ref",
)

PIT_EXCLUSION = "pit_cutoff_not_before_start"


class PITAssertionError(AssertionError):
    """A banked row's feature cutoff is not strictly before its event start."""


def _parse_ts(ts) -> datetime | None:
    if ts is None or (isinstance(ts, float) and math.isnan(ts)):
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d


def _f(x) -> float | None:
    if x is None or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if (math.isnan(v) or math.isinf(v)) else v


def prediction_id(family: str, series: str, game_key: str, player_key: str, line: float) -> str:
    """Deterministic row id: sha256 of the natural key. Same source row -> same id, always."""
    raw = f"{family}|{series}|{game_key}|{player_key}|{float(line):.2f}"
    return hashlib.sha256(raw.encode()).hexdigest()


def feature_schema_hash(columns=MAIN_COLUMNS, trained_features: list[str] | None = None) -> str:
    """Content hash of the bank's row schema (+ the producing model's feature list when known).

    Part of the partition key: if the schema or the model's features change, the
    hash changes and the new bank lands in a different partition instead of
    silently mixing into the old one."""
    payload = {"columns": list(columns), "trained_features": list(trained_features or [])}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def nhl_saves_trained_features() -> list[str]:
    """The feature list the served trained saves model is fit on (no-xG set)."""
    from nhl.props.xgfeat import SAVES_FEATURES_NOXG

    return list(SAVES_FEATURES_NOXG)


def pit_passes(rec: dict) -> bool:
    """True iff the row's feature cutoff is provably strictly before its event start."""
    cut, start = _parse_ts(rec.get("feature_cutoff_ts")), _parse_ts(rec.get("event_start_ts"))
    return cut is not None and start is not None and cut < start


def assert_pit(records: list[dict]) -> None:
    """Write-time PIT assertion. Raises PITAssertionError on the first violation:
    a missing stamp, or feature_cutoff_ts >= event_start_ts. Non-negotiable --
    a row that cannot prove pre-event production does not enter the bank."""
    for rec in records:
        cut, start = _parse_ts(rec.get("feature_cutoff_ts")), _parse_ts(rec.get("event_start_ts"))
        if cut is None or start is None:
            raise PITAssertionError(
                f"missing PIT stamp on {rec.get('prediction_id')}: "
                f"feature_cutoff_ts={rec.get('feature_cutoff_ts')!r} event_start_ts={rec.get('event_start_ts')!r}")
        if not cut < start:
            raise PITAssertionError(
                f"PIT violation on {rec.get('prediction_id')}: feature_cutoff_ts {cut.isoformat()} "
                f"is not before event_start_ts {start.isoformat()}")


# ------------------------------------------------------------------------------------------------- converters
def trained_records_from_paper_track(
    settled_by_day: dict[str, list[dict]],
    snapshots_by_day: dict[str, list[dict]],
    banked_at: str,
    family: str = "nhl_saves",
    stat: str = "saves",
) -> tuple[list[dict], list[dict], dict]:
    """Paper-track settled saves records -> (main rows, sidecar rows, coverage).

    The graded probability is the LAST pre-game sighting (the paper track
    report's own closing-proxy convention); its snapshot timestamp is the
    feature cutoff and the snapshot's commence is the event start. mu / alpha
    at the last sighting are recovered from the snapshot file (settled records
    carry mu but not alpha) into the sidecar, where the canary consumes them.
    """
    from mlb_core.data.cockpit_form import norm_name

    snap_at: dict[tuple, dict] = {}
    commence_of: dict[tuple, str] = {}
    for day, snaps in snapshots_by_day.items():
        for s in snaps:
            if s.get("stat") != stat:
                continue
            key = (s["game_key"], s["player_id"], s["stat"], float(s["line"]))
            snap_at[key + (s["ts"],)] = s
            commence_of[key] = s["commence"]

    records: list[dict] = []
    sidecars: list[dict] = []
    coverage = {"rows_in": 0, "rows_banked": 0, "excluded": {}}
    seen: set[str] = set()

    def exclude(reason: str) -> None:
        coverage["excluded"][reason] = coverage["excluded"].get(reason, 0) + 1

    for day in sorted(settled_by_day):
        for r in settled_by_day[day]:
            if r.get("stat") != stat:
                continue
            coverage["rows_in"] += 1
            key = (r["game_key"], r["player_id"], r["stat"], float(r["line"]))
            pid = prediction_id(family, "trained", r["game_key"], str(r["player_id"]), r["line"])
            if pid in seen:
                exclude("duplicate_prediction_id")
                continue
            last_snap = snap_at.get(key + (r["last"]["ts"],))
            commence = commence_of.get(key)
            if last_snap is None or commence is None:
                exclude("snapshot_join_missing")
                continue
            seen.add(pid)
            won = r.get("won_over")
            rec = {
                "prediction_id": pid,
                "family": family,
                "series": "trained",
                "provenance": "paper_track_as_served",
                "source_ref": f"NHL/paper_track/settled/{day}.jsonl",
                "source_day": day,
                "game_key": r["game_key"],
                "game_date": r["game_key"].split(":")[1],
                "player": r.get("player"),
                "player_id": r.get("player_id"),
                "player_norm": norm_name(r.get("player", "")),
                "team": last_snap.get("team"),
                "opp": last_snap.get("opp"),
                "line": float(r["line"]),
                "p_model": _f(r["last"]["p_model"]),
                "p_served": None,
                "p_market": _f(r["last"]["p_mkt"]),
                "model_version": r.get("version"),
                "engine": "nhl_trained_v1",
                "feature_cutoff_ts": r["last"]["ts"],
                "event_start_ts": commence,
                "outcome_actual": _f(r.get("actual")),
                "won_over": _f(won),
                "graded": won is not None,
                "outcome_source": "paper_track_settled",
                "banked_at": banked_at,
            }
            records.append(rec)
            sidecars.append({
                "prediction_id": pid,
                "mu_first": _f(r["first"].get("mu")),
                "mu_last": _f(r["last"].get("mu")),
                "alpha_last": _f(last_snap.get("alpha")),
                "first_ts": r["first"].get("ts"),
                "first_p_model": _f(r["first"].get("p_model")),
                "first_p_mkt": _f(r["first"].get("p_mkt")),
                "first_over_odds": _f(r["first"].get("over_odds")),
                "first_under_odds": _f(r["first"].get("under_odds")),
                "last_over_odds": _f(last_snap.get("over_odds")),
                "last_under_odds": _f(last_snap.get("under_odds")),
                "n_snaps": r.get("n_snaps"),
                "n_books": last_snap.get("n_books"),
                "proj_mean": None,
                "consensus_line": None,
                "is_alt": None,
                "best_over_odds": None,
                "best_over_book": None,
                "best_under_odds": None,
                "best_under_book": None,
                "archive_updated_at": None,
                "settled_ts": r.get("settled_ts"),
                "snapshot_ref": f"NHL/paper_track/snapshots/{day}.jsonl",
                "settled_ref": f"NHL/paper_track/settled/{day}.jsonl",
            })
    coverage["rows_banked"] = len(records)
    return records, sidecars, coverage


def board_records_from_all_rows(
    board: pd.DataFrame,
    archive_updated_at: dict[str, str],
    settled_actuals: dict[tuple[str, str], float],
    banked_at: str,
    family: str = "nhl_saves",
) -> tuple[list[dict], list[dict], dict]:
    """MOD-03 all-rows board saves rows -> (main rows, sidecar rows, coverage).

    feature_cutoff_ts is the source archive's own `updated_at` stamp -- the
    only production-time evidence the banked board copy carries. The daily
    archive is written after the first puck drop on most days, so most board
    rows fail the PIT screen in `bank_family` and are counted there; the
    converter itself stamps honestly and never backdates.
    Outcomes join from the paper track's settled actuals by (game_key,
    player_norm); rows without a joinable outcome bank as ungraded.
    """
    records: list[dict] = []
    sidecars: list[dict] = []
    coverage = {"rows_in": 0, "rows_banked": 0, "excluded": {}}
    for row in board.to_dict("records"):
        coverage["rows_in"] += 1
        day = str(row.get("day"))
        pid = prediction_id(family, "board", str(row.get("game_key")), str(row.get("player_norm")), row.get("line"))
        actual = settled_actuals.get((str(row.get("game_key")), str(row.get("player_norm"))))
        won = None
        if actual is not None:
            won = None if float(actual) == float(row["line"]) else float(actual > float(row["line"]))
        rec = {
            "prediction_id": pid,
            "family": family,
            "series": "board",
            "provenance": "all_rows_board_as_served",
            "source_ref": f"mod03-allrows-backfill/sport=nhl/day={day}/family=saves/data.parquet",
            "source_day": day,
            "game_key": row.get("game_key"),
            "game_date": day,
            "player": row.get("player"),
            "player_id": None,
            "player_norm": row.get("player_norm"),
            "team": row.get("team"),
            "opp": row.get("opp"),
            "line": _f(row.get("line")),
            "p_model": _f(row.get("p_model")),
            "p_served": _f(row.get("p_served")),
            "p_market": _f(row.get("p_market")),
            "model_version": row.get("engine"),
            "engine": row.get("engine"),
            "feature_cutoff_ts": archive_updated_at.get(day),
            "event_start_ts": row.get("commence"),
            "outcome_actual": actual,
            "won_over": won,
            "graded": won is not None,
            "outcome_source": "paper_track_settled" if actual is not None else None,
            "banked_at": banked_at,
        }
        records.append(rec)
        sidecars.append({
            "prediction_id": pid,
            "mu_first": None,
            "mu_last": None,
            "alpha_last": None,
            "first_ts": None,
            "first_p_model": None,
            "first_p_mkt": None,
            "first_over_odds": None,
            "first_under_odds": None,
            "last_over_odds": None,
            "last_under_odds": None,
            "n_snaps": None,
            "n_books": row.get("n_books"),
            "proj_mean": _f(row.get("proj_mean")),
            "consensus_line": _f(row.get("consensus_line")),
            "is_alt": bool(row.get("is_alt")) if row.get("is_alt") is not None else None,
            "best_over_odds": _f(row.get("best_over_odds")),
            "best_over_book": row.get("best_over_book"),
            "best_under_odds": _f(row.get("best_under_odds")),
            "best_under_book": row.get("best_under_book"),
            "archive_updated_at": archive_updated_at.get(day),
            "settled_ts": None,
            "snapshot_ref": None,
            "settled_ref": None,
        })
    coverage["rows_banked"] = len(records)
    return records, sidecars, coverage


# ---------------------------------------------------------------------------------------------------- storage
def partition_dir(root: str | Path, family: str, code_sha: str, schema_hash: str) -> Path:
    return Path(str(root)).expanduser() / f"family={family}" / f"code={code_sha}" / f"schema={schema_hash[:16]}"


def write_partition(
    records: list[dict],
    sidecars: list[dict],
    root: str | Path,
    family: str,
    code_sha: str,
    schema_hash: str,
    manifest_extra: dict | None = None,
    force: bool = False,
) -> Path:
    """Write one immutable partition (data.parquet + sidecar.parquet + manifest.json).

    Runs the PIT assertion on the full record set first -- a violating write
    fails loudly and writes nothing. Refuses to overwrite an existing
    partition unless force=True (a rebuild under the same code/schema key is a
    deliberate act, never an accident)."""
    assert_pit(records)
    pdir = partition_dir(root, family, code_sha, schema_hash)
    if pdir.exists() and any(pdir.iterdir()) and not force:
        raise FileExistsError(f"partition already banked (immutable): {pdir}")
    pdir.mkdir(parents=True, exist_ok=True)
    main = pd.DataFrame(records)
    for col in MAIN_COLUMNS:
        if col not in main.columns:
            main[col] = None
    main = main[list(MAIN_COLUMNS)]
    side = pd.DataFrame(sidecars)
    for col in SIDECAR_COLUMNS:
        if col not in side.columns:
            side[col] = None
    side = side[list(SIDECAR_COLUMNS)]
    main.to_parquet(pdir / "data.parquet", index=False, engine="pyarrow")
    side.to_parquet(pdir / "sidecar.parquet", index=False, engine="pyarrow")
    manifest = {
        "family": family,
        "code_git_sha": code_sha,
        "feature_schema_hash": schema_hash,
        "rows": int(len(main)),
        "sidecar_rows": int(len(side)),
        "built_at": datetime.now(timezone.utc).isoformat(),
        **(manifest_extra or {}),
    }
    (pdir / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str))
    return pdir


def find_partitions(root: str | Path, family: str) -> list[Path]:
    base = Path(str(root)).expanduser() / f"family={family}"
    if not base.exists():
        return []
    return sorted(p for p in base.glob("code=*/schema=*") if (p / "data.parquet").exists())


def read_bank(root: str | Path, family: str) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Read every partition of a family -> (main, sidecar, manifests)."""
    mains, sides, manifests = [], [], []
    for pdir in find_partitions(root, family):
        mains.append(pd.read_parquet(pdir / "data.parquet"))
        sides.append(pd.read_parquet(pdir / "sidecar.parquet"))
        manifests.append(json.loads((pdir / "manifest.json").read_text()))
    if not mains:
        return (pd.DataFrame(columns=list(MAIN_COLUMNS)),
                pd.DataFrame(columns=list(SIDECAR_COLUMNS)), [])
    return pd.concat(mains, ignore_index=True), pd.concat(sides, ignore_index=True), manifests


# ----------------------------------------------------------------------------------------------------- canary
def canary_slice(main: pd.DataFrame, sidecar: pd.DataFrame, n: int = 50) -> pd.DataFrame:
    """The fixed canary slice: trained-series rows with sidecar serving inputs,
    chosen deterministically (sorted by prediction_id, evenly strided) so the
    slice is identical on every run."""
    cand = main[main["series"] == "trained"].merge(
        sidecar[["prediction_id", "mu_last", "alpha_last"]], on="prediction_id", how="inner")
    cand = cand[cand["mu_last"].notna() & cand["alpha_last"].notna()].sort_values("prediction_id")
    if len(cand) <= n:
        return cand.reset_index(drop=True)
    stride = len(cand) / float(n)
    idx = sorted({int(i * stride) for i in range(n)})
    return cand.iloc[idx].reset_index(drop=True)


def canary_check(main: pd.DataFrame, sidecar: pd.DataFrame, n: int = 50, tol: float = 1e-6) -> dict:
    """Re-price the canary slice through the serving path's own transform and
    compare against the banked probabilities. The transform is replicated
    exactly as nhl.props.paper_track.snapshot_records applies it:
    round(NegBinDist(mu, alpha).p_over(line), 5). Fails on max |diff| > tol."""
    from nhl.props.hierarchical import NegBinDist

    sl = canary_slice(main, sidecar, n=n)
    diffs = []
    for r in sl.to_dict("records"):
        p_live = round(NegBinDist(float(r["mu_last"]), float(r["alpha_last"])).p_over(float(r["line"])), 5)
        diffs.append(abs(p_live - float(r["p_model"])))
    max_diff = max(diffs) if diffs else float("nan")
    return {"n": int(len(sl)), "tol": tol, "max_abs_diff": max_diff,
            "passed": bool(diffs) and max_diff <= tol}


# -------------------------------------------------------------------------------------------------- gate read
def gate_read(main: pd.DataFrame, series: str, from_day: str, to_day: str) -> dict:
    """One family's grading figures as a pure table lookup + the repo's own
    scoring (mlb_core.odds.model_vs_market.score_model_vs_market, the same
    function nhl.props.paper_track.report_from uses, same [0.005, 0.995] clip
    and last-sighting convention the bank is built on)."""
    import numpy as np

    from mlb_core.odds import model_vs_market as MVM

    df = main[(main["series"] == series) & (main["source_day"] >= from_day)
              & (main["source_day"] <= to_day) & (main["won_over"].notna())]
    if not len(df):
        return {"n": 0}
    y = df["won_over"].to_numpy(dtype=float)
    pm = np.clip(df["p_model"].to_numpy(dtype=float), 0.005, 0.995)
    pk = np.clip(df["p_market"].to_numpy(dtype=float), 0.005, 0.995)
    sc = MVM.score_model_vs_market(y, pm, pk, df["game_key"].tolist())
    return {
        "n": int(sc["n"]),
        "n_games": int(sc["n_clusters"]),
        "over_rate": float(sc["over_rate"]),
        "logloss_model": float(sc["logloss_model"]),
        "logloss_market": float(sc["logloss_market"]),
        "brier_model": float(sc["brier_model"]),
        "brier_market": float(sc["brier_market"]),
        "blend_c": (sc.get("blend") or {}).get("c"),
        "blend_t": (sc.get("blend") or {}).get("t_c"),
        "bias_model_pp": float((pm.mean() - y.mean()) * 100.0),
    }
