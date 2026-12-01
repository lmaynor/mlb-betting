"""
Cloud Run entrypoint v3.

Routes:
    GET  /healthz          Health check
    POST /run              Score all systems + post bets
    POST /build-features   Build features for one system
    POST /snapshot-odds    Fetch SGO slate → GCS
    POST /settle           Settle pending bets
    POST /refresh-data     Nightly weather + umpire master refresh
    POST /monitor          Rolling performance monitor (model health)
    POST /monitor-ops      Infrastructure health monitor (schedulers, GCS)

Environment variables required:
    MLB_GCS_BUCKET          GCS bucket name
    MLB_DB_URL              Cloud SQL connection string
    DISCORD_WEBHOOK_URL     Discord webhook (or per-system variants)
    GCP_PROJECT             GCP project id
    MLB_BASE_DATA           (optional, for local dev)
    SGO_API_KEY             SportsGameOdds API key
"""
import os
import json
import logging
import traceback
from datetime import date, datetime
from zoneinfo import ZoneInfo
_CT = ZoneInfo("America/Chicago")

# Model health verdict thresholds (Task A / Task B shared constants).
# Task B gate uses the same numeric values -- update both here.
MIN_HEALTH_N  = int(os.getenv("HEALTH_MIN_N",   "20"))   # min bets before non-underpowered verdict
CAL_ERR_TOL   = float(os.getenv("HEALTH_CAL_TOL", "0.10"))  # |hit_rate - avg_model_prob| threshold
ROI_FLOOR     = float(os.getenv("HEALTH_ROI_FLOOR", "-10"))  # roi% below which "degraded" fires

from flask import Flask, request, jsonify

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

def _require_db_url() -> str:
    """MLB_DB_URL or a clear 500-able error instead of a bare KeyError."""
    url = os.environ.get("MLB_DB_URL")
    if not url:
        raise RuntimeError("MLB_DB_URL env var is not set -- check Cloud Run secret wiring")
    return url


def _off_season() -> bool:
    """True from the offseason start (Nov 5 by default, MLB_OFFSEASON_START=MM-DD overrides) through March 19 (resumes March 20,
    4 days before Opening Day). Logic lives in mlb_core.config.is_mlb_offseason; "today" is the America/Chicago date.

    Scheduler jobs fire year-round; the heavy handlers no-op with 202 in this
    window instead of fetching odds / building features for an empty slate.
    Override with MLB_FORCE_RUN=1 (manual backfills, testing).
    """
    from mlb_core.config import is_mlb_offseason
    return is_mlb_offseason(datetime.now(_CT).date())


def _off_season_response():
    return jsonify({
        "status": "skipped",
        "reason": "off_season",
        "message": "MLB off-season (after the World Series, Nov 5 by default, through Mar 19). Resumes March 20. Set MLB_FORCE_RUN=1 to override.",
    }), 202


VALID_SYSTEMS = {"1IOU", "HR", "F5", "K", "BATTER_HITS", "GAME", "BATTER_TB", "SB", "1I"}
DEFAULT_RUN_SYSTEMS = ["HR", "1IOU", "F5", "K", "BATTER_HITS", "BATTER_TB", "SB", "GAME", "1I"]
DEFAULT_FEATURE_BUILD_SYSTEMS = ["HR", "1IOU", "K", "F5", "BATTER_HITS", "BATTER_TB", "SB", "GAME"]


def _run_system(system: str, run_type: str, run_date: str) -> dict:
    """Dispatch to the correct system runner. Returns result dict."""
    try:
        if system == "1IOU":
            from mlb.runners.run_nrfi import run
        elif system == "HR":
            from mlb.runners.run_hr import run
        elif system == "F5":
            from mlb.runners.run_f5 import run
        elif system == "K":
            from mlb.runners.run_k import run
        elif system == "BATTER_HITS":
            from mlb.runners.run_batter_hits import run
        elif system == "GAME":
            from mlb.runners.run_game import run
        elif system == "BATTER_TB":
            from mlb.runners.run_batter_tb import run
        elif system == "SB":
            from mlb.runners.run_sb import run
        elif system == "1I":
            from mlb.runners.run_1i import run
        else:
            return {"system": system, "status": "error", "error": "unknown system"}

        result = run(run_type=run_type, run_date=run_date)
        return {"system": system, "status": "ok", **result}

    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"{system} runner failed:\n{tb}")
        try:
            from mlb_core.notify.discord import post_error
            post_error(system, f"Runner crashed:\n```\n{tb[:1500]}\n```", run_date)
        except Exception as _de:  # noqa: BLE001
            logger.warning(f"discord notify failed (alert not delivered): {_de}")
        return {"system": system, "status": "error", "error": str(e)}


@app.after_request
def add_noindex_header(response):
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@app.route("/robots.txt", methods=["GET"])
def robots_txt():
    return "User-agent: *\nDisallow: /\n", 200, {"Content-Type": "text/plain"}


@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify({"status": "ok"}), 200


@app.route("/run", methods=["POST"])
def run_handler():
    err = _scheduler_auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()
    body     = request.get_json(silent=True) or {}
    systems  = body.get("systems", DEFAULT_RUN_SYSTEMS)
    run_type = body.get("run_type", "morning")
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())

    unknown = set(systems) - VALID_SYSTEMS
    if unknown:
        return jsonify({"error": f"Unknown systems: {unknown}"}), 400

    logger.info(f"Starting run | systems={systems} type={run_type} date={run_date}")

    results = []
    for system in systems:
        logger.info(f"Running {system}...")
        result = _run_system(system, run_type, run_date)
        results.append(result)
        logger.info(f"{system} finished: {result.get('status')}")

    errors      = [r for r in results if r["status"] == "error"]
    http_status = 207 if errors else 200

    return jsonify({"results": results, "date": run_date}), http_status


@app.route("/build-features", methods=["POST"])
def build_features_handler():
    err = _auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()
    body     = request.get_json(silent=True) or {}
    system   = body.get("system", "HR")
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())

    if system == "HR":
        from mlb.runners.build_hr_features import run
    elif system == "1IOU":
        from mlb.runners.build_nrfi_features import run
    elif system == "F5":
        from mlb.runners.build_f5_features import run
    elif system == "K":
        from mlb.runners.build_k_features import run
    elif system == "BATTER_HITS":
        from mlb.runners.build_batter_hits_features import run
    elif system == "BATTER_TB":
        from mlb.runners.build_batter_tb_features import run
    elif system == "SB":
        from mlb.runners.build_sb_features import run
    elif system == "GAME":
        from mlb.runners.build_game_features import run
    else:
        return jsonify({"status": "error", "error": f"Unknown system: {system}"}), 400

    result = run(run_date=run_date)
    return jsonify(result), 200


@app.route("/build-all-features", methods=["POST"])
def build_all_features_handler():
    err = _auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()
    """Run all feature builders sequentially in dependency order.

    Dependency order: HR -> NRFI -> K -> F5 (F5 reads NRFI pitcher_start_features.csv).
    1I uses NRFI half-inning features, so it does not need a separate feature
    build today.

    Body (all optional):
        systems: list[str]  -- subset to run, default trained feature builders
        continue_on_error: bool -- default false (fail fast)
    Returns HTTP 207 if any system errored, 200 if all clean.
    """
    import time
    body             = request.get_json(silent=True) or {}
    run_date         = body.get("run_date", datetime.now(_CT).date().isoformat())
    continue_on_err  = body.get("continue_on_error", False)
    systems          = body.get("systems", DEFAULT_FEATURE_BUILD_SYSTEMS)
    requested         = ["1IOU" if str(x).upper() == "NRFI" else str(x).upper() for x in systems]
    # Enforce dependency order even if caller passes a subset
    ordered = [s for s in DEFAULT_FEATURE_BUILD_SYSTEMS if s in requested]

    builders = {
        "HR":          "mlb.runners.build_hr_features",
        "NRFI":        "mlb.runners.build_nrfi_features",
        "1IOU":        "mlb.runners.build_nrfi_features",  # 1IOU is the registry ID for NRFI
        "K":           "mlb.runners.build_k_features",
        "F5":          "mlb.runners.build_f5_features",
        "BATTER_HITS": "mlb.runners.build_batter_hits_features",
        "BATTER_TB":   "mlb.runners.build_batter_tb_features",
        "SB":          "mlb.runners.build_sb_features",
        "GAME":        "mlb.runners.build_game_features",
    }

    results = []
    any_error = False
    for sys_name in ordered:
        t0 = time.time()
        logger.info(f"build-all-features: starting {sys_name}")
        try:
            import importlib
            mod = importlib.import_module(builders[sys_name])
            result = mod.run(run_date=run_date)
            duration = round(time.time() - t0, 1)
            results.append({"system": sys_name, "status": "ok",
                            "duration_sec": duration, "result": result})
            logger.info(f"build-all-features: {sys_name} done in {duration}s")
        except Exception as e:
            duration = round(time.time() - t0, 1)
            tb = traceback.format_exc()
            logger.error(f"build-all-features: {sys_name} failed: {tb[:500]}")
            results.append({"system": sys_name, "status": "error",
                            "duration_sec": duration, "error": str(e)})
            any_error = True
            if not continue_on_err:
                break

    http_status = 207 if any_error else 200
    return jsonify({"status": "error" if any_error else "ok",
                    "results": results}), http_status


@app.route("/snapshot-odds", methods=["POST"])
def snapshot_odds_handler():
    err = _scheduler_auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    # Optional overrides: provider ("sgo"/"parlay", default env ODDS_PRIMARY) and
    # out_prefix (default "Odds/sgo"; pass a scratch prefix for a shadow run that
    # never touches the live latest.json).
    provider    = body.get("provider")
    out_prefix  = body.get("out_prefix", "Odds/sgo")
    day_offset  = int(body.get("day_offset", 0))    # 1 = tomorrow (late-night jobs)
    include_sgo = body.get("include_sgo")            # True on the 4 SGO runs, False on parlay-only
    # Best-effort provider label for alerting, mirroring snapshot_odds.run()'s own
    # fallback (body override, else live ODDS_PRIMARY env, default "parlay") -- used
    # if the call crashes before returning a result dict with its own "provider" key.
    requested_provider = (provider or os.environ.get("ODDS_PRIMARY", "parlay")).upper()
    try:
        from mlb.runners.snapshot_odds import run as snapshot_run
        result = snapshot_run(run_date=run_date, provider=provider, out_prefix=out_prefix,
                              day_offset=day_offset, include_sgo=include_sgo)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"snapshot-odds failed:\n{tb}")
        try:
            from mlb_core.notify.discord import post_error
            post_error(requested_provider, f"Snapshot crashed:\n```\n{tb[:1500]}\n```", run_date)
        except Exception as _de:  # noqa: BLE001
            logger.warning(f"discord notify failed (alert not delivered): {_de}")
        return jsonify({"status": "error", "error": str(e)}), 500

    http_status = 200 if result.get("status") == "ok" else 500
    if result.get("status") == "error":
        try:
            from mlb_core.notify.discord import post_error
            # Label with the provider that actually ran (falls back to the
            # pre-call guess if the result dict didn't carry one) -- a "parlay"
            # failure must not be reported as "SGO" just because the snapshot
            # path/module names are legacy-SGO-shaped.
            actual_provider = str(result.get("provider", requested_provider)).upper()
            post_error(actual_provider, f"Snapshot returned error:\n```\n{result.get('error', '?')}\n```", run_date)
        except Exception as _de:  # noqa: BLE001
            logger.warning(f"discord notify failed (alert not delivered): {_de}")
    return jsonify(result), http_status


@app.route("/settle", methods=["POST"])
def settle_handler():
    err = _scheduler_auth_required(request)
    if err:
        return err
    body        = request.get_json(silent=True) or {}
    settle_date = body.get("settle_date", None)  # optional; defaults to yesterday
    try:
        from mlb.runners.settle_bets import run as settle_run
        result = settle_run(settle_date=settle_date)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"settle failed:\n{tb}")
        try:
            from mlb_core.notify.discord import post_error
            post_error("SETTLE", f"Settlement crashed:\n```\n{tb[:1500]}\n```",
                       settle_date or datetime.now(_CT).date().isoformat())
        except Exception as _de:  # noqa: BLE001
            logger.warning(f"discord notify failed (alert not delivered): {_de}")
        return jsonify({"status": "error", "error": str(e)}), 500

    return jsonify(result), 200


@app.route("/refresh-data", methods=["POST"])
def refresh_data_handler():
    err = _scheduler_auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    try:
        from mlb_core.data.weather import weather_nightly_gcs
        from mlb_core.data.umpires import umpires_nightly_gcs
        from mlb_core.config import GCS_BUCKET
        from mlb_core.data.scoring import scoring_nightly_gcs
        from mlb_core.data.statcast import statcast_nightly_gcs
        from mlb_core.data.sb_boxscore import sb_nightly_gcs
        from mlb_core.data.lineups import catcher_identity_nightly_gcs
        fetcher_results = {}

        for label, fn, args in [
            ("weather",  weather_nightly_gcs,  (GCS_BUCKET, "Weather/weather_master.csv")),
            ("umpires",  umpires_nightly_gcs,   (GCS_BUCKET, "Umpires/umpscorecards_master.csv")),
        ]:
            try:
                fetcher_results[label] = fn(*args) or {"status": "ok"}
                logger.info(f"refresh-data: {label} ok")
            except Exception as fe:
                logger.error(f"refresh-data: {label} failed: {fe}")
                fetcher_results[label] = {"status": "error", "error": str(fe)}

        # sb_boxscore/catcher_identity added 2026-08-20 for the SB model --
        # both are one-arg (gcs_master_key only, bucket resolved internally
        # via mlb_core.storage), unlike scoring_nightly_gcs's (bucket, key)
        # signature, so their args tuples are single-element -- fn(*args)
        # still calls correctly either way.
        for label, fn, args in [
            ("scoring",       scoring_nightly_gcs,          (GCS_BUCKET, "Scoring/scoring_master.csv")),
            ("sb_boxscore",   sb_nightly_gcs,                ("Scoring/sb_boxscore_master.csv",)),
            ("catcher_identity", catcher_identity_nightly_gcs, ("AuxData/catcher_identity_master.csv",)),
        ]:
            try:
                fn(*args)
                fetcher_results[label] = {"status": "ok"}
                logger.info(f"refresh-data: {label} ok")
            except Exception as fe:
                logger.error(f"refresh-data: {label} failed: {fe}")
                fetcher_results[label] = {"status": "error", "error": str(fe)}

        if GCS_BUCKET:
            try:
                statcast_nightly_gcs(GCS_BUCKET, "Statcast/statcast_master.csv")
                fetcher_results["statcast"] = {"status": "ok"}
                logger.info("refresh-data: statcast ok")
            except Exception as fe:
                logger.error(f"refresh-data: statcast failed: {fe}")
                fetcher_results["statcast"] = {"status": "error", "error": str(fe)}

        savant_results = {}
        try:
            from mlb_core.data.savant_leaderboards import savant_leaderboards_nightly_all_gcs
            savant_results = savant_leaderboards_nightly_all_gcs()
            ok_count = sum(1 for r in savant_results.values() if isinstance(r, dict) and r.get("status") == "ok")
            logger.info(f"refresh-data: savant leaderboards {ok_count}/6 refreshed")
        except Exception as se:
            logger.error(f"refresh-data: savant_leaderboards failed: {se}")
            savant_results = {"error": str(se)}

        # auxiliary_features_nightly_gcs()'s own docstring has claimed since it
        # was written that it's "Called by /refresh-data (Loop A, 08:00 UTC)"
        # -- it never actually was. Confirmed by grep: zero references to
        # auxiliary_features/manager_hooks/team_schedule/fangraphs_pitching/
        # swing_take anywhere in this file before this fix. Result: bref/
        # FanGraphs pitching (FIP/WHIP/SO9/BB9) and Savant swing-take
        # (heart/shadow/chase/waste), which feed NRFI/K/HR/BATTER_HITS/
        # BATTER_TB via aux_joins.py, were frozen at whatever the last manual
        # CLI run happened to leave them (~2026-06-02, 11+ weeks stale as of
        # this fix). manager_hooks (feeds NRFI/K/F5/GAME) had ZERO rows past
        # 2026-05-31. team_schedule happened to look fresh only because it's
        # forward-looking schedule data captured once per season, not because
        # anything was refreshing it. See docs/audits/
        # 2026-08-19_feature_data_pipeline_review.md finding 2.3.
        auxiliary_results = {}
        try:
            from mlb_core.data.auxiliary_features import auxiliary_features_nightly_gcs
            auxiliary_results = auxiliary_features_nightly_gcs()
            ok_count = sum(1 for r in auxiliary_results.values() if isinstance(r, dict) and r.get("status") == "ok")
            logger.info(f"refresh-data: auxiliary_features {ok_count}/{len(auxiliary_results)} sources refreshed")
        except Exception as ae:
            logger.error(f"refresh-data: auxiliary_features failed: {ae}")
            auxiliary_results = {"error": str(ae)}

        all_ok = all(v.get("status") == "ok" for v in fetcher_results.values())
        result = {
            "status": "ok" if all_ok else "partial",
            "fetchers": fetcher_results,
            "savant_leaderboards": savant_results,
            "auxiliary_features": auxiliary_results,
        }
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"refresh-data failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500

    return jsonify(result), 200

@app.route("/backfill-data", methods=["POST"])
def backfill_data_handler():
    """
    One-time backfill for weather, scoring, and umpires masters.
    Body:
      start_date: str  (required, e.g. "2026-04-01")
      end_date:   str  (optional, defaults to yesterday)
      systems:    list (optional, e.g. ["weather","scoring","umpires"], defaults to all)

    Weather: loops date-by-date calling _pull_weather_date().
    Scoring: resolves each date to game_pks then calls scoring_backfill_gcs().
    Umpires: calls umpires_backfill_gcs() with the date range directly.

    Runs synchronously -- use only from Cloud Shell proxy, not Scheduler.
    Gunicorn timeout 3600s is adequate for a full season backfill.
    """
    err = _auth_required(request)
    if err:
        return err
    from datetime import date as _date, timedelta as _td
    body       = request.get_json(silent=True) or {}
    start_date = body.get("start_date")
    end_date   = body.get("end_date",
                          (_date.today() - _td(days=1)).isoformat())
    systems    = body.get("systems", ["weather", "scoring", "umpires"])

    if not start_date:
        return jsonify({"status": "error",
                        "error": "start_date required"}), 400

    from mlb_core.config import GCS_BUCKET
    results = {}

    # -- Weather backfill --
    if "weather" in systems:
        try:
            import pandas as pd
            from mlb_core.data.weather import _pull_weather_date
            from google.cloud import storage as _gcs
            WX_KEY = "Weather/weather_master.csv"
            client = _gcs.Client()
            bucket = client.bucket(GCS_BUCKET)
            blob   = bucket.blob(WX_KEY)
            existing = (pd.read_csv(blob.open("r"), low_memory=False)
                        if blob.exists() else pd.DataFrame())
            already  = set(existing["game_pk"].astype(str)) if not existing.empty else set()
            frames   = [existing] if not existing.empty else []
            cur = _date.fromisoformat(start_date)
            end = _date.fromisoformat(end_date)
            fetched, skipped, errors = 0, 0, 0
            while cur <= end:
                ds = cur.isoformat()
                try:
                    day_df = _pull_weather_date(ds, is_forecast=False)
                    if day_df.empty:
                        skipped += 1
                    else:
                        new_rows = day_df[~day_df["game_pk"].astype(str).isin(already)]
                        if not new_rows.empty:
                            frames.append(new_rows)
                            already.update(new_rows["game_pk"].astype(str))
                            fetched += len(new_rows)
                except Exception as de:
                    logger.warning(f"weather backfill: {ds} failed: {de}")
                    errors += 1
                cur += _td(days=1)
            if frames:
                combined = pd.concat(frames, ignore_index=True)
                combined = combined.drop_duplicates(subset=["game_pk"], keep="last")
                tmp = "/tmp/weather_backfill.csv"
                combined.to_csv(tmp, index=False)
                blob.upload_from_filename(tmp, content_type="text/csv", timeout=600)
                results["weather"] = {
                    "status": "ok",
                    "fetched": fetched,
                    "skipped": skipped,
                    "errors":  errors,
                    "total_rows": len(combined),
                }
            else:
                results["weather"] = {"status": "ok", "fetched": 0}
        except Exception as e:
            logger.error(f"backfill-data: weather failed: {e}")
            results["weather"] = {"status": "error", "error": str(e)}

    # -- Scoring backfill --
    if "scoring" in systems:
        try:
            from mlb_core.data.lineups import _get_games_for_date
            from mlb_core.data.scoring import scoring_backfill_gcs
            import pandas as pd
            cur = _date.fromisoformat(start_date)
            end = _date.fromisoformat(end_date)
            game_pks = []
            while cur <= end:
                try:
                    games = _get_games_for_date(cur.isoformat())
                    game_pks.extend(g["game_pk"] for g in games)
                except Exception:
                    pass
                cur += _td(days=1)
            game_pks = list(set(game_pks))
            logger.info(f"backfill-data: scoring {len(game_pks)} game_pks "
                        f"({start_date} -> {end_date})")
            scoring_backfill_gcs(GCS_BUCKET, "Scoring/scoring_master.csv",
                                 game_pks)
            results["scoring"] = {
                "status": "ok",
                "game_pks": len(game_pks),
            }
        except Exception as e:
            logger.error(f"backfill-data: scoring failed: {e}")
            results["scoring"] = {"status": "error", "error": str(e)}

    # -- Umpires backfill --
    if "umpires" in systems:
        try:
            from mlb_core.data.umpires import umpires_backfill_gcs
            df = umpires_backfill_gcs(
                GCS_BUCKET, "Umpires/umpscorecards_master.csv",
                start_date, end_date,
            )
            results["umpires"] = {
                "status": "ok",
                "rows": len(df),
            }
        except Exception as e:
            logger.error(f"backfill-data: umpires failed: {e}")
            results["umpires"] = {"status": "error", "error": str(e)}

    all_ok = all(v.get("status") == "ok" for v in results.values())
    return jsonify({
        "status":     "ok" if all_ok else "partial",
        "start_date": start_date,
        "end_date":   end_date,
        "results":    results,
    }), 200


@app.route("/backfill-savant", methods=["POST"])
def backfill_savant_handler():
    """One-time historical backfill for Savant leaderboard datasets.
    Body: dataset (str, optional), start_year (int), end_year (int), force (bool).
    """
    err = _auth_required(request)
    if err:
        return err
    body       = request.get_json(silent=True) or {}
    dataset    = body.get("dataset")
    start_year = body.get("start_year")
    end_year   = body.get("end_year")
    force      = body.get("force", False)
    logger.info(f"backfill-savant: dataset={dataset or 'ALL'} start={start_year} end={end_year} force={force}")
    try:
        from mlb_core.data.savant_leaderboards import (
            savant_leaderboard_backfill_gcs,
            savant_leaderboards_backfill_all_gcs,
            DATASET_START_YEAR,
        )
        if dataset:
            if dataset not in DATASET_START_YEAR:
                return jsonify({"error": f"Unknown dataset {dataset!r}", "valid": list(DATASET_START_YEAR)}), 400
            results    = savant_leaderboard_backfill_gcs(dataset, start_year=start_year, end_year=end_year, force=force)
            total_rows = sum(v for v in results.values() if isinstance(v, int) and v > 0)
            return jsonify({"status": "ok", "dataset": dataset, "results": {str(k): v for k, v in results.items()}, "total_rows": total_rows}), 200
        else:
            results = savant_leaderboards_backfill_all_gcs(start_year=start_year, end_year=end_year, force=force)
            summary = {}
            for ds, res in results.items():
                if isinstance(res, dict) and "error" not in res:
                    summary[ds] = {"total_rows": sum(v for v in res.values() if isinstance(v, int) and v > 0)}
                else:
                    summary[ds] = res
            return jsonify({"status": "ok", "summary": summary}), 200
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"backfill-savant failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500


@app.route("/monitor", methods=["POST"])
def monitor_handler():
    """Rolling performance monitor — model health (ROI, hit rate)."""
    err = _scheduler_auth_required(request)
    if err:
        return err
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    try:
        from mlb.runners.monitor_performance import run as monitor_run
        result = monitor_run(run_date=run_date)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"monitor failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500

    return jsonify(result), 200


@app.route("/monitor-ops", methods=["POST"])
def monitor_ops_handler():
    """Infrastructure health monitor — schedulers, GCS freshness, model artifacts."""
    err = _scheduler_auth_required(request)
    if err:
        return err
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    try:
        from mlb.runners.monitor_ops import run as monitor_ops_run
        result = monitor_ops_run(run_date=run_date)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"monitor-ops failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500

    http_status = 200 if result.get("healthy") else 207
    return jsonify(result), http_status

@app.route("/backfill-statcast", methods=["POST"])
def backfill_statcast():
    """Backfill Statcast master for missing dates.
    Body: {"dates": ["2026-05-09", "2026-05-10"]}
    """
    err = _auth_required(request)
    if err:
        return err
    from mlb_core.config import GCS_BUCKET
    from mlb_core.data.statcast import statcast_backfill_gcs
    body  = request.get_json(silent=True) or {}
    dates = body.get("dates")
    if not dates:
        return jsonify({"error": "dates list required"}), 400
    try:
        results = statcast_backfill_gcs(
            GCS_BUCKET,
            "Statcast/statcast_master.csv",
            dates,
        )
        return jsonify({"status": "ok", "dates": results})
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"backfill-statcast failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500

@app.route("/reset-and-run", methods=["POST"])
def reset_and_run():
    """Reset bets for a date and immediately rerun all systems. For recovery use only."""
    err = _auth_required(request)
    if err:
        return err
    from sqlalchemy import text
    from mlb_core.tracking.bet_tracker import BetTracker
    from mlb.runners.run_hr import run as run_hr
    from mlb.runners.run_nrfi import run as run_nrfi
    from mlb.runners.run_f5 import run as run_f5
    from mlb.runners.run_k import run as run_k
    from mlb.runners.run_batter_hits import run as run_batter_hits
    from mlb.runners.run_game import run as run_game
    from mlb.runners.run_batter_tb import run as run_batter_tb
    from mlb.runners.run_sb import run as run_sb
    from mlb.runners.run_1i import run as run_1i
    body     = request.get_json(silent=True) or {}
    run_date = body.get("date", datetime.now(_CT).date().isoformat())
    systems  = body.get("systems", DEFAULT_RUN_SYSTEMS)
    bt = BetTracker(_require_db_url(), "HR")
    deleted = {}
    for sys in systems + ["OUTS"]:
        with bt.engine.begin() as conn:
            r = conn.execute(text(
                "DELETE FROM bets WHERE game_date = :d AND system = :s AND sport = 'mlb'"
            ), {"d": run_date, "s": sys})
            deleted[sys] = r.rowcount
    logger.info(f"reset-and-run: deleted {deleted} for {run_date}")
    results = {}
    runner_map = {"HR": run_hr, "1IOU": run_nrfi, "F5": run_f5, "K": run_k, "BATTER_HITS": run_batter_hits, "GAME": run_game, "BATTER_TB": run_batter_tb, "SB": run_sb, "1I": run_1i}
    for sys in systems:
        if sys in runner_map:
            try:
                results[sys] = runner_map[sys](run_type="morning", run_date=run_date)
            except Exception as e:
                results[sys] = {"error": str(e)}
    return jsonify({"deleted": deleted, "results": results})

@app.route("/reset-bets", methods=["POST"])
def reset_bets():
    """Delete bets by date, system, player, or game_pk. Requires at least date."""
    err = _auth_required(request)
    if err:
        return err
    from sqlalchemy import text
    from mlb_core.tracking.bet_tracker import BetTracker
    body    = request.get_json(silent=True) or {}
    date    = body.get("date")
    system  = body.get("system")
    player  = body.get("player")
    game_pk = body.get("game_pk")
    if not date:
        return jsonify({"error": "date is required"}), 400
    bt = BetTracker(_require_db_url(), "HR")
    # sport defaults to mlb so an unqualified call can never delete NHL/NBA rows (2026-10-14).
    from mlb_core.tracking.bet_tracker import norm_sport
    try:
        sport = norm_sport(body.get("sport"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    where = "WHERE game_date = :date AND sport = :sport"
    params = {"date": date, "sport": sport}
    if system:
        where += " AND system = :system"
        params["system"] = system.upper()
    if player:
        where += " AND player ILIKE :player"
        params["player"] = f"%{player}%"
    if game_pk:
        where += " AND game_pk = :game_pk"
        params["game_pk"] = int(game_pk)
    with bt.engine.begin() as conn:
        result = conn.execute(text(f"DELETE FROM bets {where}"), params)
        deleted = result.rowcount
    logger.info(f"reset-bets: deleted {deleted} rows for {body}")
    return jsonify({"deleted": deleted, "params": body})





@app.route("/dashboard", methods=["GET"])
def dashboard():
    err = _auth_required(request)
    if err:
        return err
    from sqlalchemy import text
    from mlb_core.tracking.bet_tracker import BetTracker
    system_filter = request.args.get("system", None)
    days = int(request.args.get("days", 7))
    bt = BetTracker(_require_db_url(), "HR")

    systems = ["HR", "1IOU", "F5", "K", "OUTS", "BATTER_HITS", "BATTER_TB", "SB", "GAME", "1I"]
    # One GROUP BY query for every system (was one aggregate SELECT per system). A system with
    # no rows in the window is absent from the result; it falls back to the same (0, NULL, NULL, 0)
    # tuple its per-system query returned, so the rendered rows are unchanged.
    with bt.engine.connect() as conn:
        grouped = {r[0]: r[1:] for r in conn.execute(text(
            "SELECT system, "
            "COUNT(*) FILTER (WHERE result IS NOT NULL AND kelly_triggered=true) as settled, "
            "SUM(profit) FILTER (WHERE result IS NOT NULL AND kelly_triggered=true) as pnl, "
            "AVG(edge) FILTER (WHERE kelly_triggered=true) as avg_edge, "
            "COUNT(*) FILTER (WHERE result IS NULL AND kelly_triggered=true) as pending "
            "FROM bets WHERE sport='mlb' "
            "AND game_date >= TO_CHAR(NOW() - INTERVAL '30 days', 'YYYY-MM-DD') "
            "GROUP BY system"
        )).fetchall()}
    summary_rows = ""
    for sys in systems:
        r = grouped.get(sys, (0, None, None, 0))
        settled  = r[0] or 0
        pnl      = round(r[1] or 0, 2)
        avg_edge = f"{r[2]*100:.1f}%" if r[2] else "-"
        pending  = r[3] or 0
        summary_rows += (
            f"<tr><td>{sys}</td><td>{settled}</td><td>{pending}</td>"
            f"<td>${pnl:+.2f}</td><td>{avg_edge}</td></tr>"
        )

    where_clause = f"WHERE sport = 'mlb' AND created_at >= NOW() - INTERVAL '{days} days'"
    bind_params: dict = {}
    if system_filter:
        # Whitelist — never interpolate user input into SQL strings.
        _VALID_SYSTEMS_DASH = {"HR","1IOU","F5","K","OUTS","F3","F1H","F7","GAME","1I",
                               "BATTER_K","BATTER_TB","BATTER_HITS","SB","PITCHER_ER"}
        if system_filter.upper() not in _VALID_SYSTEMS_DASH:
            return jsonify({"error": f"Invalid system: {system_filter}"}), 400
        where_clause += " AND system = :system_filter"
        bind_params["system_filter"] = system_filter.upper()
    with bt.engine.connect() as conn:
        rows = conn.execute(text(
            f"SELECT id, system, game_date, player, bet_type, model_prob, market_prob, "
            f"edge, odds, stake, kelly_triggered, lambda_k, proj_k, result, profit "
            f"FROM bets {where_clause} ORDER BY game_date DESC, model_prob DESC LIMIT 500"
        ), bind_params).fetchall()

    bet_rows_html = ""
    for b in [dict(r._mapping) for r in rows]:
        prob  = b.get("model_prob") or 0
        edge  = b.get("edge") or 0
        flag  = ' style="background:#3d0000"' if (prob >= 0.95 or edge >= 0.40) else ''
        kt    = "Y" if b.get("kelly_triggered") else "n"
        lk    = f'{b["lambda_k"]:.2f}' if b.get("lambda_k") is not None else "-"
        pk    = f'{b["proj_k"]:.2f}' if b.get("proj_k") is not None else "-"
        res   = b.get("result") or "-"
        pnl_s = f'${b["profit"]:+.2f}' if b.get("profit") is not None else "-"
        bet_rows_html += (
            f"<tr{flag}>"
            f"<td>{b.get('game_date','')}</td>"
            f"<td>{b.get('system','')}</td>"
            f"<td>{b.get('player','')}</td>"
            f"<td>{b.get('bet_type','')}</td>"
            f"<td>{prob:.1%}</td>"
            f"<td>{edge:+.1%}</td>"
            f"<td>{b.get('odds','')}</td>"
            f"<td>${b.get('stake') or 0:.0f}</td>"
            f"<td>{kt}</td><td>{lk}</td><td>{pk}</td>"
            f"<td>{res}</td><td>{pnl_s}</td>"
            f"</tr>"
        )

    html = (
        '<!DOCTYPE html><html><head><title>MLB Dashboard</title>'
        '<style>'
        'body{background:#111;color:#eee;font-family:monospace;padding:20px}'
        'h1,h2{color:#f90;margin:16px 0 8px}'
        'table{border-collapse:collapse;width:100%;margin-bottom:30px}'
        'th,td{border:1px solid #444;padding:5px 9px;font-size:12px}'
        'th{background:#222;color:#f90}'
        'tr:hover{background:#1a1a1a}'
        'a{color:#f90;margin-right:8px}'
        '</style></head><body>'
        '<h1>MLB Betting Dashboard</h1>'
        '<div>Days: '
        '<a href="/dashboard?days=1">1</a>'
        '<a href="/dashboard?days=3">3</a>'
        '<a href="/dashboard?days=7">7</a>'
        '<a href="/dashboard?days=30">30</a>'
        '&nbsp;| System: '
        '<a href="/dashboard">All</a>'
        '<a href="/dashboard?system=K">K</a>'
        '<a href="/dashboard?system=NRFI">NRFI</a>'
        '<a href="/dashboard?system=F5">F5</a>'
        '<a href="/dashboard?system=HR">HR</a>'
        '<a href="/dashboard?system=OUTS">OUTS</a>'
        '</div>'
        '<h2>30-day Summary</h2>'
        '<table><tr><th>System</th><th>Settled</th><th>Pending</th>'
        '<th>P&amp;L</th><th>Avg Edge</th></tr>'
        f'{summary_rows}</table>'
        f'<h2>Recent Bets (last {days}d)'
        ' -- <span style="color:#f66">red = prob&gt;95% or edge&gt;40%</span></h2>'
        '<table><tr>'
        '<th>Date</th><th>Sys</th><th>Player</th><th>Type</th>'
        '<th>Prob</th><th>Edge</th><th>Odds</th><th>Stake</th>'
        '<th>KT</th><th>Lambda</th><th>ProjK</th><th>Result</th><th>P&amp;L</th>'
        f'</tr>{bet_rows_html}</table>'
        '</body></html>'
    )
    return html, 200, {"Content-Type": "text/html"}



# ---------------------------------------------------------------------------
# Public API -- authenticated with X-API-Key header
# Used by the Beezy frontend. Read-only except /api/public/waitlist (POST).
# ---------------------------------------------------------------------------

from mlb.runners.waitlist import add_waitlist_signup
from mlb.runners.public_api import (
    get_pnl_sparkline,
    get_today_picks, get_picks, get_recent_settled,
    get_summary_stats, get_window_stats, _require_api_key,
    get_clv_data, get_today_slate,
    get_ev_scanner_feed, get_analytics_deep_dive, get_multisport_cockpit, get_sport_projections, get_odds_board,
    get_game_projections,
    get_game_odds_board,
)

SITE_API_KEY = os.environ.get("SITE_API_KEY", "")
DEFAULT_SITE_ORIGINS = "https://beezy.fyi,https://www.beezy.fyi"
ALLOWED_ORIGINS = {
    origin.strip().rstrip("/")
    for origin in os.environ.get("SITE_ORIGINS", os.environ.get("SITE_ORIGIN", DEFAULT_SITE_ORIGINS)).split(",")
    if origin.strip()
}


# Module-level singleton -- one engine per gunicorn worker, not per request.
# BetTracker init runs schema/migration once at startup, not on every API call.
_PUBLIC_API_ENGINE = None

def _get_engine():
    global _PUBLIC_API_ENGINE
    if _PUBLIC_API_ENGINE is None:
        from mlb_core.tracking.bet_tracker import BetTracker
        _PUBLIC_API_ENGINE = BetTracker(_require_db_url(), "HR").engine
    return _PUBLIC_API_ENGINE





def _cors_headers(methods="GET, OPTIONS"):
    origin = request.headers.get("Origin", "").rstrip("/")
    allow_origin = origin if origin in ALLOWED_ORIGINS else "https://beezy.fyi"
    return {
        "Access-Control-Allow-Origin":  allow_origin,
        "Access-Control-Allow-Methods": methods,
        "Access-Control-Allow-Headers": "X-API-Key, Content-Type",
        "Vary": "Origin",
    }


def _auth_required(req):
    if not SITE_API_KEY:
        return jsonify({"error": "SITE_API_KEY not configured"}), 500
    if not _require_api_key(req.headers, SITE_API_KEY):
        return jsonify({"error": "Unauthorized"}), 401
    return None


_SCHEDULER_INVOKER_EMAIL = os.environ.get(
    "SCHEDULER_INVOKER_EMAIL",
    "scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com",
)


def _verify_scheduler_oidc(req) -> bool:
    """Verify the inbound Authorization: Bearer <token> is a real Google-signed
    OIDC token issued to the Cloud Scheduler invoker service account.

    Cloud Run IAM's allUsers grant (required for the public /api/public/*
    routes) means IAM no longer blocks any route on this service -- the
    Scheduler's OIDC token is sent on every scheduled call but nothing here
    has ever verified it (see docs/audits/
    2026-08-16_cloud_efficiency_and_profitability_review.md finding A5).
    This verifies it server-side. Returns False (not raises) on any
    malformed/missing/invalid token so callers can fail closed uniformly.
    """
    auth_header = req.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return False
    token = auth_header[len("Bearer "):]
    try:
        from google.auth.transport import requests as _grequests
        from google.oauth2 import id_token as _id_token
        claims = _id_token.verify_oauth2_token(token, _grequests.Request())
    except Exception as e:  # noqa: BLE001 -- any verification failure = reject
        logger.warning(f"scheduler OIDC verification failed: {e}")
        return False
    return bool(claims.get("email_verified")) and claims.get("email") == _SCHEDULER_INVOKER_EMAIL


def _scheduler_auth_required(req):
    """Auth gate for the 9 Cloud-Scheduler-triggered routes (/run, /settle,
    /refresh-data, /monitor, /monitor-ops, /monitor-drift, /snapshot-odds,
    /capture-closing, /retrain-weekly).

    OFF BY DEFAULT: only enforces once ENFORCE_SCHEDULER_AUTH is set to a
    truthy value. This ships the verification logic ready to use, but it
    cannot be exercised against a genuine Scheduler-signed token from a dev
    sandbox -- flip ENFORCE_SCHEDULER_AUTH=1 on the live service only after
    confirming a real Scheduler-triggered call still succeeds (e.g. `gcloud
    scheduler jobs run <job-name>` followed by a Cloud Logging check), since
    a false-positive rejection here would silently stop every automated
    betting/settlement/monitoring run with no other safety net.
    """
    if os.environ.get("ENFORCE_SCHEDULER_AUTH", "").lower() not in ("1", "true", "yes"):
        return None
    if _verify_scheduler_oidc(req):
        return None
    return jsonify({"error": "Unauthorized -- scheduler OIDC verification failed"}), 401


# Bankroll Challenge (play-money contest): /api/contest/* and /contest-refresh. OFF unless CONTEST_ENABLED is on; a missing contest/
# directory in the image must never take the rest of the service down, so a failed import only logs.
try:
    from contest.api import register_contest_api
    register_contest_api(app, _get_engine, _auth_required, _scheduler_auth_required)
except ImportError as _contest_exc:  # noqa: BLE001
    logger.warning(f"contest API not registered: {_contest_exc}")


@app.route("/api/public/picks/today", methods=["GET", "OPTIONS"])
def public_picks_today():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        include_all = request.args.get("all") == "1"
        sport = request.args.get("sport") or ("all" if _off_season() else "mlb")
        picks = get_today_picks(_get_engine(), include_all=include_all, sport=sport)
        resp  = jsonify({"picks": picks, "count": len(picks)})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_picks_today failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/picks", methods=["GET", "OPTIONS"])
def public_picks():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        picks = get_picks(
            _get_engine(),
            system=request.args.get("system"),
            date=request.args.get("date"),
            status=request.args.get("status"),
            limit=request.args.get("limit", 50),
            offset=request.args.get("offset", 0),
            book=request.args.get("book"),
            sport=request.args.get("sport", "mlb"),
        )
        resp = jsonify({"picks": picks, "count": len(picks)})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_picks failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/picks/recent", methods=["GET", "OPTIONS"])
def public_picks_recent():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        limit = int(request.args.get("limit", 20))
        sport = request.args.get("sport") or ("all" if _off_season() else "mlb")
        picks = get_recent_settled(_get_engine(), limit=limit, sport=sport)
        resp  = jsonify({"picks": picks, "count": len(picks)})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=120"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_picks_recent failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/alerts/today", methods=["GET", "OPTIONS"])
def public_alerts_today():
    """Today's +EV outlier alerts (fast_alert_loop / odds_alert log) for The Edge.

    Reads Alerts/{day}/log.parquet from GCS. Short cache: the fast loop
    refreshes every 15 minutes inside the strike window."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        import io as _io
        import pandas as _pd
        from mlb_core import storage as _st
        day = request.args.get("date") or datetime.now(_CT).date().isoformat()
        try:
            df = _pd.read_parquet(_io.BytesIO(_st.read_bytes(f"Alerts/{day}/log.parquet")))
        except Exception:  # noqa: BLE001 -- no alerts banked yet today
            df = _pd.DataFrame()
        alerts = []
        if len(df):
            df = df.sort_values("snapshot_ts").groupby(
                [c for c in ["market", "game_pk", "player_id", "line", "selection", "book"]
                 if c in df.columns], dropna=False, as_index=False).tail(1)
            for _, r in df.iterrows():
                alerts.append({
                    "market": r.get("market"),
                    "player_name": r.get("player_name") or None,
                    "away_team": r.get("away_team") or None,
                    "home_team": r.get("home_team") or None,
                    "game_pk": int(r["game_pk"]) if _pd.notna(r.get("game_pk")) else None,
                    "player_id": int(r["player_id"]) if _pd.notna(r.get("player_id")) else None,
                    "selection": r.get("selection"),
                    "line": float(r["line"]) if _pd.notna(r.get("line")) else None,
                    "book": r.get("book"),
                    "american": int(r["american"]) if _pd.notna(r.get("american")) else None,
                    "ev": round(float(r["ev"]), 4) if _pd.notna(r.get("ev")) else None,
                    "anchored": bool(r.get("anchored", False)),
                    "snapshot_ts": str(r.get("snapshot_ts", "")),
                })
        resp = jsonify({"alerts": alerts, "count": len(alerts), "date": day})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=120"
        return resp
    except Exception as exc:
        logger.exception("public_alerts_today failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/ev/feed", methods=["GET", "OPTIONS"])
def public_ev_feed():
    """+EV terminal feed: tracked MLB system='EV' rows + the shadow NFL prop sweep."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_ev_scanner_feed(
            _get_engine(),
            sport=request.args.get("sport", "all"),
            min_ev=float(request.args.get("min_ev", 0.02)),
            limit=int(request.args.get("limit", 100)),
            days=int(request.args.get("days", 2)),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except Exception as exc:
        logger.exception("public_ev_feed failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/edge/cockpit", methods=["GET", "OPTIONS"])
def public_edge_cockpit():
    """/edge multi-sport prop research cockpit: MLB + NFL + NHL + NBA candidates in one row shape, each with the
    player's last-10 game log vs the line (`recentForm`, null when that sport's game-log master is absent)."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_multisport_cockpit(
            sport=request.args.get("sport", "all"),
            limit=int(request.args.get("limit", 60)),
            engine=_get_engine(),
            min_ev=float(request.args.get("min_ev", 0.02)),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:      # unknown sport
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_edge_cockpit failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/edge/shotchart", methods=["GET", "OPTIONS"])
def public_edge_shotchart():
    """/edge NBA shot chart: one player's season of shot locations vs the league (nba/shots). Read from the built
    `NBA/shots/` artifacts; `status` is "no_data" / "no_player" (HTTP 200) when they are absent or the player never
    shot enough, so the page can say so."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        from nba.shots.charts import shot_chart
        if (request.args.get("sport") or "nba").lower() != "nba":
            return jsonify({"error": "shot charts are NBA only"}), 400
        season = request.args.get("season")
        data = shot_chart(
            request.args.get("player"),
            season=int(season) if season and season.isdigit() else None,
            opp=(request.args.get("opp") or "").upper() or None,
            last=int(request.args["last"]) if request.args.get("last", "").isdigit() else None,
            venue=request.args.get("venue") or None,
            vs=(request.args.get("vs") or "").upper() or None,
            period=int(request.args["period"]) if request.args.get("period", "").isdigit() else None,
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except Exception as exc:
        logger.exception("public_edge_shotchart failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/edge/trends", methods=["GET", "OPTIONS"])
def public_edge_trends():
    """/edge NBA prop trends (nba/trends.py): one player's game log vs the line with distribution, rolling form, home/away and
    rest splits, minutes, teammate-out splits and the box-score drivers of variance. `player` is a NAME; `stat` is a cockpit
    market (points, rebounds, ...); `line` and `opp` (tricode) are optional. `status` is "no_data" / "no_player" (HTTP 200)."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        from nba.trends import trends
        if (request.args.get("sport") or "nba").lower() != "nba":
            return jsonify({"error": "trends are NBA only"}), 400
        raw_line = request.args.get("line")
        try:
            line = float(raw_line) if raw_line not in (None, "") else None
        except ValueError:
            return jsonify({"error": "line must be a number"}), 400
        data = trends(request.args.get("player"), request.args.get("stat") or "points", line=line,
                      opp=(request.args.get("opp") or "").upper() or None)
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:      # unsupported stat
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_edge_trends failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/projections", methods=["GET", "OPTIONS"])
def public_projections():
    """Daily NFL / NHL / NBA projection board (ev/daily_projections.py): model projection + market lines + edge +
    confluence + Beezy Score per player x stat, plus the games list. `date=YYYY-MM-DD` = that Central game day's archived
    board; `day=YYYY-MM-DD` filters the live board to one day. Unvalidated; status/freshness travel with the payload."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        extra = {k: request.args[k] for k in ("date", "day") if request.args.get(k)}   # YYYY-MM-DD, Central game day
        data = get_sport_projections(
            request.args.get("sport", ""),
            market=request.args.get("market") or None,
            limit=int(request.args.get("limit", 300)),
            **extra,
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:      # unknown sport / bad limit / bad date
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_projections failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/odds/board", methods=["GET", "OPTIONS"])
def public_odds_board():
    """/ev/odds screen feed: every real book's over/under price per NFL / NHL / NBA prop line (ev/odds_board.py), no fair
    value (the screen de-vigs the viewer's reference books). `day=YYYY-MM-DD` keeps one Central game day, `stat=` one market."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_odds_board(
            request.args.get("sport", ""),
            day=request.args.get("day") or None,
            stat=request.args.get("stat") or None,
            limit=int(request.args.get("limit", 2000)),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:      # unknown sport / bad limit / bad day
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_odds_board failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/games/projections", methods=["GET", "OPTIONS"])
def public_game_projections():
    """Daily quantitative game-line projections (ML, Spread/Puck Line, Total) for NBA / NHL."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_game_projections(
            request.args.get("sport", ""),
            day=request.args.get("day") or None,
            market=request.args.get("market") or None,
            limit=int(request.args.get("limit", 300)),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_game_projections failed")
        return jsonify({"error": str(exc)}), 500



@app.route("/api/public/games/odds", methods=["GET", "OPTIONS"])
def public_game_odds_board():
    """Per-book NBA / NHL game-line price board (moneyline, spread, total), read from the precomputed GCS file."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_game_odds_board(
            request.args.get("sport", ""),
            day=request.args.get("day") or None,
            market=request.args.get("market") or None,
            limit=int(request.args.get("limit", 1500)),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=60"
        return resp
    except ValueError as exc:      # unknown sport / market / bad limit / bad day
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_game_odds_board failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/analytics/deep-dive", methods=["GET", "OPTIONS"])
def public_analytics_deep_dive():
    """Edge-bucket calibration, per-book leaderboard, EV-vs-model bankroll curve, EV headline."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_analytics_deep_dive(
            _get_engine(),
            system=request.args.get("system"),
            bankroll=float(request.args.get("bankroll", 1000)),
            kelly_mult=float(request.args.get("kelly_mult", 1.0)),
            sport=request.args.get("sport", "mlb"),
        )
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_analytics_deep_dive failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/stats/sparkline", methods=["GET", "OPTIONS"])
def public_stats_sparkline():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        days = int(request.args.get("days", 30))
        system = request.args.get("system")
        data = get_pnl_sparkline(_get_engine(), days=days, system=system, sport=request.args.get("sport", "mlb"))
        resp = jsonify({"sparkline": data, "days": days, "system": system})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_stats_sparkline failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/stats/window", methods=["GET", "OPTIONS"])
def public_stats_window():
    """Results over the last ?days= completed Central days (default 7) for ?sport= -- the L7 / L30 lines in #tweet-queue."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        stats = get_window_stats(_get_engine(), days=int(request.args.get("days", 7)), sport=request.args.get("sport", "mlb"))
        resp  = jsonify(stats)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_stats_window failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/stats/summary", methods=["GET", "OPTIONS"])
def public_stats_summary():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        stats = get_summary_stats(_get_engine(), sport=request.args.get("sport", "mlb"))
        resp  = jsonify(stats)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_stats_summary failed")
        return jsonify({"error": str(exc)}), 500




@app.route("/api/public/stats/clv", methods=["GET", "OPTIONS"])
def public_stats_clv():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        days    = request.args.get("days", 90)
        systems = request.args.get("systems")
        data    = get_clv_data(_get_engine(), days=days, systems=systems, sport=request.args.get("sport", "mlb"))
        resp    = jsonify({"data": data, "count": len(data)})
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.exception("public_stats_clv failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/slate/today", methods=["GET", "OPTIONS"])
def public_slate_today():
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    try:
        data = get_today_slate(_get_engine())
        resp = jsonify(data)
        resp.headers.update(_cors_headers())
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
    except Exception as exc:
        logger.exception("public_slate_today failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/public/edge-enrich", methods=["GET", "OPTIONS"])
def public_edge_enrich():
    """Per-player enrichment for The Edge dashboard (weather / recent form / spray).
    Reads a small precomputed JSON (Enrich/edge/{date}.json) built by
    runners/build_edge_enrichment.py. Fail-soft: returns empty players on any miss
    or error so the dashboard degrades gracefully."""
    if request.method == "OPTIONS":
        return "", 204, _cors_headers()
    err = _auth_required(request)
    if err:
        return err
    import zoneinfo
    from datetime import datetime as _dt
    date = request.args.get("date") or _dt.now(zoneinfo.ZoneInfo("America/Chicago")).date().isoformat()
    payload = {"date": date, "players": {}}
    try:
        from mlb_core import storage
        key = f"Enrich/edge/{date}.json"
        if storage.exists(key):
            payload = json.loads(storage.read_bytes(key))
        # Optional ?player= -- return just one player's enrichment (lazy fetch
        # from the cockpit on select) to keep the payload small.
        player = request.args.get("player")
        if player and isinstance(payload.get("players"), dict):
            one = payload["players"].get(player)
            payload = {"date": payload.get("date", date),
                       "players": ({player: one} if one else {})}
    except Exception:
        logger.exception("public_edge_enrich read failed (fail-soft)")
    resp = jsonify(payload)
    resp.headers.update(_cors_headers())
    resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@app.route("/api/public/waitlist", methods=["POST", "OPTIONS"])
def public_waitlist():
    """Pre-launch waitlist signup -- the public API's one write path.

    The address comes from the site's own opt-in form via the beezy-vip
    /api/waitlist proxy (which validates before forwarding); it is validated
    again here and stored once, keyed on the normalized address. Resubmits
    just refresh source/updated_at. The address is never logged here or in
    mlb.runners.waitlist. No rate limiter exists on this service yet --
    abuse control is the X-API-Key gate plus the proxy; adding a limiter is
    a follow-up, not part of this route.
    """
    if request.method == "OPTIONS":
        return "", 204, _cors_headers("POST, OPTIONS")
    err = _auth_required(request)
    if err:
        return err
    try:
        data = request.get_json(silent=True) or {}
        result = add_waitlist_signup(_get_engine(), data.get("email"), data.get("source"))
        resp = jsonify({"ok": True, "status": result["status"]})
        resp.headers.update(_cors_headers("POST, OPTIONS"))
        return resp
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        logger.exception("public_waitlist failed")
        return jsonify({"error": "waitlist signup failed"}), 500


_MODEL_HEALTH_CACHE: dict = {}
_MODEL_HEALTH_CACHE_TTL = 60  # seconds; see model_health_handler for why this is a cache, not SQL


@app.route("/model-health", methods=["GET", "POST"])
def model_health_handler():
    """
    GET/POST /model-health
    Full model diagnostics per system:
      - AUC (model_prob and market_prob)
      - Brier score and Brier skill score
      - Calibration error (hit_rate - avg_model_prob)
      - ROI and edge-ROI gap
      - CLV mean + t-stat
      - Feature null rates vs training (NRFI only for now)
      - Data master freshness
    """
    import math
    import time as _time
    from sqlalchemy import text as _text

    def _auc(probs, outcomes):
        pos = [p for p, o in zip(probs, outcomes) if o == 1]
        neg = [p for p, o in zip(probs, outcomes) if o == 0]
        if not pos or not neg:
            return None
        concordant = sum(1 for p in pos for n in neg if p > n)
        tied       = sum(1 for p in pos for n in neg if p == n)
        return (concordant + 0.5 * tied) / (len(pos) * len(neg))

    def _brier(probs, outcomes):
        if not probs:
            return None
        return sum((p - o) ** 2 for p, o in zip(probs, outcomes)) / len(probs)

    def _brier_naive(outcomes):
        if not outcomes:
            return None
        base = sum(outcomes) / len(outcomes)
        return sum((base - o) ** 2 for o in outcomes) / len(outcomes)

    def _clv_tstat(clvs):
        n = len(clvs)
        if n < 2:
            return None, None
        mu  = sum(clvs) / n
        var = sum((x - mu) ** 2 for x in clvs) / (n - 1)
        se  = math.sqrt(var / n)
        return round(mu, 4), round(mu / se, 3) if se > 1e-9 else 0.0

    def _health_verdict(n, auc_model, cal_err, roi,
                        mean_clv=None, clv_tstat=None, clv_n=0):
        """Return flags, health, recommended_action for a system's season stats.

        CLV is folded in as a first-class scorecard axis (A4): it does NOT change
        the discrimination/ROI-based `health` label, but it adds the affirmative
        promotion verdict (T17 paper->live bar) and a leading negative-edge flag.
        Suppression stays ROI-only in monitor_performance -- CLV is observability
        + promotion here, never auto-suppression.
        """
        flags = []
        if n < MIN_HEALTH_N:
            flags.append("underpowered")
        if auc_model is not None and auc_model < 0.50:
            flags.append("inverted")
        if cal_err is not None and abs(cal_err) > CAL_ERR_TOL:
            flags.append("miscalibrated")
        if roi is not None and roi < ROI_FLOOR:
            flags.append("negative_roi")
        if auc_model is not None and 0.50 <= auc_model < 0.53:
            flags.append("no_edge")

        # Precedence: first match wins
        if n < MIN_HEALTH_N:
            health = "underpowered"
        elif auc_model is not None and auc_model < 0.50:
            health = "inverted"
        elif cal_err is not None and abs(cal_err) > CAL_ERR_TOL:
            health = "miscalibrated"
        elif auc_model is not None and auc_model < 0.53:
            health = "no_edge"
        elif roi is not None and roi < ROI_FLOOR:
            health = "degraded"
        elif auc_model is not None and auc_model < 0.57:
            health = "moderate"
        else:
            health = "healthy"

        _actions = {
            "underpowered":  "not enough data yet; monitor",
            "inverted":      "retrain (rank-ordering broken; calibrator cannot fix)",
            "miscalibrated": "recalibrate / check edge filter (overconfident point estimates)",
            "no_edge":       "market efficient; keep log-only, do not chase",
            "degraded":      "investigate pricing/variance; review per-book ROI",
            "moderate":      "monitor; edge is marginal",
            "healthy":       "ok",
        }
        action = _actions.get(health, "unknown")

        # CLV scorecard (A4): affirmative promotion signal + leading no-edge flag.
        from mlb_core.risk.clv import clv_verdict
        cv = clv_verdict(mean_clv, clv_tstat, clv_n)
        if cv["clv_status"] == "negative":
            flags.append("clv_negative")
        if cv["clv_promote_ready"]:
            flags.append("clv_promote_ready")
        # Enrich the action without overriding the discrimination/ROI verdict.
        if cv["clv_promote_ready"] and health in ("healthy", "moderate"):
            action = f"PROMOTION-READY -- {cv['clv_note']}"
        elif cv["clv_status"] == "negative" and health in ("healthy", "moderate", "degraded"):
            action = f"{action} | caution: {cv['clv_note']}"

        return {
            "flags":              flags,
            "health":             health,
            "recommended_action": action,
            "clv_status":         cv["clv_status"],
            "clv_promote_ready":  cv["clv_promote_ready"],
            "clv_note":           cv["clv_note"],
        }

    def _system_stats(rows):
        scorable = [r for r in rows if r.get("result") in ("win", "loss")]
        n = len(scorable)
        if n == 0:
            return {"n": 0}
        outcomes  = [1 if r["result"] == "win" else 0 for r in scorable]
        hit_rate  = sum(outcomes) / n
        staked    = sum(float(r.get("stake") or 0) for r in scorable)
        profit    = sum(float(r.get("profit") or 0) for r in scorable)
        roi       = profit / staked * 100 if staked > 0 else None

        model_probs  = [float(r["model_prob"])  for r in scorable if r.get("model_prob")  is not None]
        market_probs = [float(r["market_prob"]) for r in scorable if r.get("market_prob") is not None]
        out_m = [o for r, o in zip(scorable, outcomes) if r.get("model_prob")  is not None]
        out_k = [o for r, o in zip(scorable, outcomes) if r.get("market_prob") is not None]

        auc_model  = _auc(model_probs,  out_m)
        auc_market = _auc(market_probs, out_k)
        br         = _brier(model_probs, out_m)
        br_naive   = _brier_naive(out_m)
        brier_skill = round(1 - br / br_naive, 4) if br and br_naive else None

        avg_mp   = sum(model_probs) / len(model_probs) if model_probs else None
        cal_err  = round(hit_rate - avg_mp, 4) if avg_mp is not None else None

        edges = [float(r["edge"]) for r in scorable if r.get("edge") is not None]
        avg_edge = round(sum(edges) / len(edges) * 100, 2) if edges else None
        edge_roi_gap = round(avg_edge - roi, 2) if avg_edge and roi is not None else None

        clvs = [float(r["clv_pct"]) for r in scorable if r.get("clv_pct") is not None]
        mean_clv, clv_t = _clv_tstat(clvs) if clvs else (None, None)

        return {
            "n":            n,
            "hit_rate":     round(hit_rate, 4),
            "avg_model_prob": round(avg_mp, 4) if avg_mp else None,
            "cal_err":      cal_err,
            "auc_model":    round(auc_model,  4) if auc_model  is not None else None,
            "auc_market":   round(auc_market, 4) if auc_market is not None else None,
            "brier":        round(br, 4) if br else None,
            "brier_skill":  brier_skill,
            "roi":          round(roi, 2) if roi is not None else None,
            "avg_edge_pct": avg_edge,
            "edge_roi_gap": edge_roi_gap,
            "mean_clv":     mean_clv,
            "clv_tstat":    clv_t,
            "clv_n":        len(clvs),
            "signal": (
                "strong"   if auc_model and auc_model >= 0.57 else
                "moderate" if auc_model and auc_model >= 0.53 else
                "weak"     if auc_model and auc_model >= 0.50 else
                "inverted" if auc_model and auc_model < 0.50  else
                "unknown"
            ),
            **_health_verdict(n, auc_model, cal_err, roi, mean_clv, clv_t, len(clvs)),
        }

    try:
        engine = _get_engine()
        season = datetime.now(_CT).year
        # Optional since=YYYY-MM-DD: restrict to post-cutoff bets so a recent
        # fix (e.g. the 2026-06-24 calibration coverage fix) can be evaluated
        # without pre-fix bets polluting the season-cumulative stats.
        since = (request.get_json(silent=True) or {}).get("since") or request.args.get("since")
        _mh_params = {"y": f"{season}%"}
        _mh_since_sql = ""
        if since:
            _mh_since_sql = "AND game_date >= :since "
            _mh_params["since"] = since
        # The per-system stats are cached for _MODEL_HEALTH_CACHE_TTL seconds, keyed by
        # (season, since): the AUC is a pairwise rank statistic over the season's full
        # probability distribution, so unlike /edge-analysis this handler cannot aggregate
        # in SQL; the cache is what keeps repeat polls from re-reading the whole season.
        # Only the stats are cached -- the data-master freshness block below runs every call.
        _cache_key = (season, since or "")
        _hit = _MODEL_HEALTH_CACHE.get(_cache_key)
        if _hit and _time.monotonic() - _hit[0] < _MODEL_HEALTH_CACHE_TTL:
            results = _hit[1]
        else:
            with engine.connect() as conn:
                rows = [dict(r._mapping) for r in conn.execute(_text(
                    "SELECT system, result, stake, profit, model_prob, market_prob, "
                    "edge, clv_pct, game_date FROM bets "
                    "WHERE game_date LIKE :y AND sport = 'mlb' AND kelly_triggered = TRUE "
                    f"{_mh_since_sql}"
                    "ORDER BY game_date ASC"
                ), _mh_params)]

            systems = {}
            for r in rows:
                s = r["system"]
                systems.setdefault(s, []).append(r)

            results = {}
            for sys_name, sys_rows in sorted(systems.items()):
                results[sys_name] = _system_stats(sys_rows)
            _MODEL_HEALTH_CACHE[_cache_key] = (_time.monotonic(), results)

        # Data master freshness
        from mlb_core.storage import exists
        from mlb_core.config import GCS_BUCKET as _gcs_bucket
        import datetime as _dt
        now_utc = _dt.datetime.utcnow()
        freshness = {}
        for label, key in [
            ("weather",  "Weather/weather_master.csv"),
            ("scoring",  "Scoring/scoring_master.csv"),
            ("umpires",  "Umpires/umpscorecards_master.csv"),
            ("statcast", "Statcast/statcast_master.csv"),
        ]:
            try:
                from google.cloud import storage as gcs
                client = gcs.Client()
                bucket = client.bucket(_gcs_bucket)
                blob   = bucket.get_blob(key)
                if blob and blob.updated:
                    age_h = round((now_utc - blob.updated.replace(tzinfo=None)).total_seconds() / 3600, 1)
                    freshness[label] = {"age_hours": age_h, "stale": age_h > 26}
                else:
                    freshness[label] = {"age_hours": None, "stale": True}
            except Exception as fe:
                freshness[label] = {"error": str(fe)}

        return jsonify({
            "status":    "ok",
            "run_date":  datetime.now(_CT).date().isoformat(),
            "since":     since,
            "systems":   results,
            "freshness": freshness,
        }), 200

    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"model-health failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500


@app.route("/edge-analysis", methods=["GET", "POST"])
def edge_analysis_handler():
    """
    GET/POST /edge-analysis

    Adverse-selection diagnostic (Task #2). Stratifies settled, kelly-triggered
    bets by EDGE bucket (the gap between model_prob and the de-vigged fair line)
    and reports, per bucket, whether realized performance RISES or FALLS as the
    gap grows:
      - realized ROI and mean CLV (do bigger gaps convert to bigger edge?)
      - realized calibration: hit_rate vs avg_model_prob (is the gap real or
        is it overconfidence?)

    Reading the result:
      - ROI / CLV that DECLINE as edge grows  => adverse selection: your biggest
        apparent edges are mostly model error. Cap/down-weight extreme edges and
        calibrate before sizing (Task #3).
      - ROI / CLV that hold or RISE with edge  => the gaps are real EV. Keep them.
    Interpret per market liquidity: CLV is a strong test in liquid markets
    (GAME, F5), weak in thin prop/inning markets (use ROI there).
    """
    import math
    from sqlalchemy import text as _text

    # Edge buckets (the gap to the de-vigged line). Fixed bins for interpretability.
    BINS = [
        ("<5%",    -1.0,  0.05),
        ("5-10%",   0.05, 0.10),
        ("10-15%",  0.10, 0.15),
        ("15-20%",  0.15, 0.20),
        (">=20%",   0.20, 1.0),
    ]

    def _bucket_stats_agg(r):
        """The old _bucket_stats, fed by one SQL aggregate row instead of the bucket's raw rows.

        Every figure is the same sum / count / average the Python version computed; the CLV t-stat
        is rebuilt from SUM / SUMSQ / COUNT (variance floored at 0 against float cancellation).
        Note the preserved quirk: with exactly one CLV value the old _clv_tstat returned
        (None, None), so mean_clv is None whenever clv_n < 2."""
        n = int(r["n"])
        hit_rate = int(r["wins"]) / n
        staked    = float(r["staked"])
        profit    = float(r["profit"])
        roi       = round(profit / staked * 100, 2) if staked > 0 else None
        mean_edge = round(r["edge_sum"] / r["edge_n"] * 100, 2) if r["edge_n"] else None
        avg_mp    = r["mp_sum"] / r["mp_n"] if r["mp_n"] else None
        clv_n     = int(r["clv_n"])
        if clv_n >= 2:
            mu  = r["clv_sum"] / clv_n
            var = max((r["clv_sumsq"] - clv_n * mu * mu) / (clv_n - 1), 0.0)
            se  = math.sqrt(var / clv_n)
            mean_clv, clv_t = round(mu, 4), (round(mu / se, 3) if se > 1e-9 else 0.0)
        else:
            mean_clv, clv_t = None, None
        return {
            "n":            n,
            "mean_edge_pct": mean_edge,
            "hit_rate":     round(hit_rate, 4),
            "avg_model_prob": round(avg_mp, 4) if avg_mp is not None else None,
            "realized_cal_err": round(hit_rate - avg_mp, 4) if avg_mp is not None else None,
            "roi":          roi,
            "mean_clv":     mean_clv,
            "clv_tstat":    clv_t,
            "clv_n":        clv_n,
        }

    try:
        engine = _get_engine()
        season = datetime.now(_CT).year
        # Optional since=YYYY-MM-DD (see /model-health): post-cutoff view so the
        # adverse-selection curve can be read on post-fix bets only.
        since = (request.get_json(silent=True) or {}).get("since") or request.args.get("since")
        _ea_params = {"y": f"{season}%"}
        _ea_since_sql = ""
        if since:
            _ea_since_sql = "AND game_date >= :since "
            _ea_params["since"] = since
        # Aggregated in SQL (was: fetch the whole season's rows and bucket them in Python).
        # The bin CASE is generated from BINS; membership is on the RAW edge (lo <= edge < hi)
        # over scorable (win/loss) rows, exactly the old filter. Float columns are CAST to
        # DOUBLE PRECISION inside the aggregates so Postgres (REAL / float4 columns) accumulates
        # in float8, matching the Python sums this replaced.
        _bin_params = {}
        _bin_whens = []
        for i, (label, lo, hi) in enumerate(BINS):
            _bin_params[f"bin_label_{i}"] = label
            _bin_params[f"bin_lo_{i}"] = lo
            _bin_params[f"bin_hi_{i}"] = hi
            _bin_whens.append(f"WHEN edge >= :bin_lo_{i} AND edge < :bin_hi_{i} THEN :bin_label_{i}")
        _agg_cols = (
            "COUNT(*) AS n, "
            "SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) AS wins, "
            "SUM(CAST(COALESCE(stake, 0) AS DOUBLE PRECISION)) AS staked, "
            "SUM(CAST(COALESCE(profit, 0) AS DOUBLE PRECISION)) AS profit, "
            "SUM(CAST(edge AS DOUBLE PRECISION)) AS edge_sum, COUNT(edge) AS edge_n, "
            "SUM(CAST(model_prob AS DOUBLE PRECISION)) AS mp_sum, COUNT(model_prob) AS mp_n, "
            "SUM(CAST(clv_pct AS DOUBLE PRECISION)) AS clv_sum, "
            "SUM(CAST(clv_pct AS DOUBLE PRECISION) * CAST(clv_pct AS DOUBLE PRECISION)) AS clv_sumsq, "
            "COUNT(clv_pct) AS clv_n")
        _scoped = (
            "SELECT system, result, stake, profit, model_prob, edge, clv_pct, "
            f"CASE {' '.join(_bin_whens)} END AS bin FROM bets "
            "WHERE game_date LIKE :y AND sport = 'mlb' AND kelly_triggered = TRUE "
            f"{_ea_since_sql}"
            "AND result IN ('win', 'loss') AND edge IS NOT NULL")
        _agg_params = {**_ea_params, **_bin_params}
        with engine.connect() as conn:
            # Every system in the season population (a system whose rows are all unscorable or
            # edge-less still appears in the response, with no buckets -- as before).
            all_systems = [r[0] for r in conn.execute(_text(
                "SELECT DISTINCT system FROM bets "
                "WHERE game_date LIKE :y AND sport = 'mlb' AND kelly_triggered = TRUE "
                f"{_ea_since_sql}"
            ), _ea_params)]
            per_system = conn.execute(_text(
                f"SELECT system, bin, {_agg_cols} FROM ({_scoped}) AS s "
                "WHERE bin IS NOT NULL GROUP BY system, bin"
            ), _agg_params).mappings().all()
            all_rows = conn.execute(_text(
                f"SELECT bin, {_agg_cols} FROM ({_scoped}) AS s "
                "WHERE bin IS NOT NULL GROUP BY bin"
            ), _agg_params).mappings().all()

        def _assemble(agg_rows):
            by_bin = {r["bin"]: r for r in agg_rows}
            out = {}
            for label, lo, hi in BINS:
                if label in by_bin:
                    out[label] = _bucket_stats_agg(by_bin[label])
            return out

        per_sys_rows = {}
        for r in per_system:
            per_sys_rows.setdefault(r["system"], []).append(r)

        results = {"ALL": _assemble(all_rows)}
        for sys_name in sorted(all_systems):
            results[sys_name] = _assemble(per_sys_rows.get(sys_name, []))

        return jsonify({
            "status":   "ok",
            "season":   season,
            "since":    since,
            "note":     "Edge bucket = gap between model_prob and de-vigged line. "
                        "If roi/mean_clv decline as edge grows => adverse selection "
                        "(biggest gaps are model error). See edge_analysis_handler docstring.",
            "buckets":  [b[0] for b in BINS],
            "systems":  results,
        }), 200

    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"edge-analysis failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500


@app.route("/capture-closing", methods=["POST"])
def capture_closing_handler():
    """Capture closing lines for all open bets today. Run at T-5 min per game."""
    err = _scheduler_auth_required(request)
    if err:
        return err
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    try:
        if body.get("backfill_clv"):
            # One-off repair of historical clv_pct (price-based recompute).
            from mlb.runners.capture_closing_lines import backfill_clv
            result = backfill_clv()
        else:
            from mlb.runners.capture_closing_lines import run as capture_run
            result = capture_run(run_date=run_date)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"capture-closing failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500
    return jsonify(result), 200


@app.route("/monitor-drift", methods=["POST"])
def monitor_drift_handler():
    """PSI feature drift monitor. Run weekly (Monday mornings)."""
    err = _scheduler_auth_required(request)
    if err:
        return err
    body     = request.get_json(silent=True) or {}
    run_date = body.get("run_date", datetime.now(_CT).date().isoformat())
    try:
        from mlb.runners.monitor_drift import run as drift_run
        result = drift_run(run_date=run_date)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"monitor-drift failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500
    return jsonify(result), 200


@app.route("/diagnose-nrfi-drift", methods=["GET", "POST"])
def diagnose_nrfi_drift_handler():
    """NRFI v18 concept-drift attribution: per-sub-model live AUC vs OOS. (A2)

    Optional body/query `since` (YYYY-MM-DD) sets the recent-window lower bound;
    defaults to the last DRIFT_LOOKBACK_DAYS. Read-only diagnostic.
    """
    err = _auth_required(request)
    if err:
        return err
    body  = request.get_json(silent=True) or {}
    since = body.get("since") or request.args.get("since")
    try:
        from mlb.runners.diagnose_nrfi_drift import run as drift_run
        result = drift_run(since=since)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"diagnose-nrfi-drift failed:\n{tb}")
        return jsonify({"status": "error", "error": str(e)}), 500
    return jsonify(result), 200


@app.route("/retrain-outs", methods=["POST"])
def retrain_outs_handler():
    """Trigger OUTS Pro v1 retrain Cloud Run Job."""
    err = _auth_required(request)
    if err:
        return err
    import google.auth
    import google.auth.transport.requests
    import requests as _req_lib

    PROJECT = "concrete-crow-445205-m4"
    REGION  = "us-central1"
    JOB     = "mlb-retrain-outs-v1"
    url     = f"https://{REGION}-run.googleapis.com/v2/projects/{PROJECT}/locations/{REGION}/jobs/{JOB}:run"
    try:
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(google.auth.transport.requests.Request())
        r = _req_lib.post(url, headers={"Authorization": f"Bearer {creds.token}"}, json={}, timeout=30)
        return jsonify({"status": "triggered", "job": JOB, "http": r.status_code}), 200
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500


# -- Shared helpers for triggering Cloud Run Jobs via their REST API --------
# Used by /retrain-weekly and /calibrate-weekly, which used to be one route:
# retrain fired synchronously, then a `time.sleep(1800)` daemon thread fired
# calibrate 30 min later, AFTER the HTTP response had already returned. This
# service has no always-allocated-CPU annotation (confirmed via `gcloud run
# services describe`), so it runs under Cloud Run's default CPU throttling --
# CPU is only reliably allocated while a request is actively being served. A
# thread that needs to keep running 30 minutes past its own request's
# response is exactly the pattern that makes unreliable. Confirmed via full
# execution history, not just the latest run: retrain jobs never missed a
# scheduled Monday; the paired calibrate jobs for NRFI/F5/K/HR/GAME missed
# 4 straight Mondays (2026-07-27 through 2026-08-17) before this fix. See
# docs/audits/2026-08-19_feature_data_pipeline_review.md finding 2.4.
# Fixed 2026-08-19 by splitting into two Scheduler-triggered routes, each
# firing its own jobs synchronously within its own request -- the same
# pattern this codebase already uses correctly for /run relative to
# /snapshot-odds. mlb-calibrate-weekly is a new Scheduler job at 06:35 UTC
# Monday (35 min after mlb-retrain-weekly's 06:00 UTC).
_JOBS_PROJECT  = "concrete-crow-445205-m4"
_JOBS_REGION   = "us-central1"
_JOBS_BASE_URL = f"https://{_JOBS_REGION}-run.googleapis.com/v2/projects/{_JOBS_PROJECT}/locations/{_JOBS_REGION}/jobs"

RETRAIN_JOBS = [
    "mlb-retrain-nrfi-v18",
    "mlb-retrain-f5-v5",      # was mlb-retrain-f5-meta (T11: deprecated shim)
    "mlb-retrain-k-v1",
    "mlb-retrain-hr-v6",      # was mlb-retrain-hr-meta (T11: deprecated shim)
    "mlb-retrain-outs-v1",    # E04: OUTS trained model
    "mlb-retrain-game-v1",    # GAME Pro v1
    "mlb-retrain-batter-hits",
    "mlb-retrain-batter-tb",
    "mlb-retrain-sb-v1",      # SB (LOG_ONLY); was missing from this list until 2026-10-15
]
CALIBRATE_JOBS = [
    "mlb-calibrate-nrfi",
    "mlb-calibrate-f5",
    "mlb-calibrate-k",
    "mlb-calibrate-hr",
    "mlb-calibrate-game",
    "mlb-calibrate-batter-hits",
    "mlb-calibrate-batter-tb",
    "mlb-calibrate-sb",
]


def _jobs_get_token() -> str:
    import google.auth
    import google.auth.transport.requests
    creds, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    req = google.auth.transport.requests.Request()
    creds.refresh(req)
    return creds.token


def _jobs_trigger(job_name: str, token: str) -> dict:
    import requests as req_lib
    url = f"{_JOBS_BASE_URL}/{job_name}:run"
    r = req_lib.post(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={},
        timeout=30,
    )
    return {"job": job_name, "status": r.status_code, "ok": r.status_code in (200, 201)}


@app.route("/retrain-weekly", methods=["POST"])
def retrain_weekly():
    """
    Trigger weekly retrain for trained model systems.
    Called by mlb-retrain-weekly scheduler every Monday 06:00 UTC.
    Calibration is a separate route -- see /calibrate-weekly and the module
    comment above _jobs_get_token for why this is no longer one route.
    """
    err = _scheduler_auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()

    try:
        token = _jobs_get_token()
    except Exception as e:
        logger.error(f"retrain-weekly: failed to get credentials: {e}")
        return jsonify({"error": str(e)}), 500

    retrain_results = []
    for job in RETRAIN_JOBS:
        result = _jobs_trigger(job, token)
        retrain_results.append(result)
        logger.info(f"retrain-weekly retrain: {result}")

    return jsonify({
        "status":       "triggered",
        "retrain_jobs": retrain_results,
    })


@app.route("/calibrate-weekly", methods=["POST"])
def calibrate_weekly():
    """
    Trigger weekly calibrate for trained model systems.
    Called by mlb-calibrate-weekly scheduler every Monday ~06:35 UTC -- 35
    minutes after /retrain-weekly, enough for the 9 retrain jobs (each
    ~2-8 min per observed execution history) to finish. Split out from
    /retrain-weekly 2026-08-19 -- see the module comment above
    _jobs_get_token for why the old single-route + sleeping-thread design
    was unreliable.
    """
    err = _scheduler_auth_required(request)
    if err:
        return err
    if _off_season():
        return _off_season_response()

    try:
        token = _jobs_get_token()
    except Exception as e:
        logger.error(f"calibrate-weekly: failed to get credentials: {e}")
        return jsonify({"error": str(e)}), 500

    calibrate_results = []
    for job in CALIBRATE_JOBS:
        result = _jobs_trigger(job, token)
        calibrate_results.append(result)
        logger.info(f"calibrate-weekly: {result}")

    return jsonify({
        "status":         "triggered",
        "calibrate_jobs": calibrate_results,
    })

@app.route("/admin/backfill-notes", methods=["POST"])
def backfill_notes_handler():
    """
    Backfill null notes for a given date by re-scoring picks from feature CSVs.
    Body: { "date": "2026-05-25" }  (defaults to today)
    Auth: X-API-Key required.
    """
    err = _auth_required(request)
    if err:
        return err
    body     = request.get_json(silent=True) or {}
    run_date = body.get("date", datetime.now(_CT).date().isoformat())

    from mlb_core.registry   import SYSTEMS
    from mlb_core.storage    import read_csv, exists
    from mlb_core.rationale  import build_rationale
    from mlb_core.tracking.bet_tracker import _make_engine
    from sqlalchemy import text

    engine = _make_engine(db_path="unused")
    updated_total = 0
    skipped_total = 0
    results_out   = {}

    # Load bets with null notes for the target date
    with engine.connect() as conn:
        null_bets = conn.execute(text(
            "SELECT id, system, game_pk, player FROM bets "
            "WHERE game_date = :d AND sport = 'mlb' AND notes IS NULL"
        ), {"d": run_date}).fetchall()

    if not null_bets:
        return jsonify({"status": "ok", "message": "no null-notes bets found", "date": run_date})

    logger.info(f"backfill-notes: {len(null_bets)} null-notes bets for {run_date}")

    # Index bets by (system, game_pk, player) for fast lookup
    bet_index: dict[tuple, list[int]] = {}
    for b in null_bets:
        key = (b.system, int(b.game_pk), (b.player or "").strip().lower())
        bet_index.setdefault(key, []).append(b.id)

    # Process each active system's feature CSV
    seen_csvs: set[str] = set()
    for sys_name, cfg in SYSTEMS.items():
        if not cfg.active or cfg.feature_csv in seen_csvs:
            continue
        seen_csvs.add(cfg.feature_csv)

        if not exists(cfg.feature_csv):
            logger.warning(f"backfill-notes: {cfg.feature_csv} not found")
            continue

        try:
            df = read_csv(cfg.feature_csv)
        except Exception as e:
            logger.warning(f"backfill-notes: could not read {cfg.feature_csv}: {e}")
            continue

        # Filter to today's rows if game_date column exists
        if "game_date" in df.columns:
            df = df[df["game_date"].astype(str).str.startswith(run_date)]

        updated = 0
        with engine.begin() as conn:
            # The same updates in the same order (a later CSV row still overwrites an earlier
            # one for the same bet, and `updated` counts executions, not distinct bets), but
            # collected and issued as ONE executemany round trip instead of one execute per bet.
            pending_updates = []
            for _, row in df.iterrows():
                gp     = int(row.get("game_pk", 0))
                player = str(row.get("player", "") or "").strip().lower()

                for system_key in [sys_name, sys_name.replace("OUTS", "K")]:
                    ids = bet_index.get((system_key, gp, player), [])
                    if not ids:
                        continue
                    notes = build_rationale(row.to_dict(), system_key)
                    if notes:
                        pending_updates.extend({"n": notes, "id": bet_id} for bet_id in ids)
            if pending_updates:
                conn.execute(text("UPDATE bets SET notes = :n WHERE id = :id"), pending_updates)
            updated = len(pending_updates)

        results_out[sys_name] = updated
        updated_total += updated
        logger.info(f"backfill-notes: {sys_name} updated {updated}")

    return jsonify({
        "status":  "ok",
        "date":    run_date,
        "updated": updated_total,
        "by_system": results_out,
    })


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
