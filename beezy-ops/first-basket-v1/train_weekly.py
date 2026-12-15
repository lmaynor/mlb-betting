"""OPS-102 bottom_up_v1 weekly refit (guarded).

Rebuilds the point-in-time feature state from the hoopR mirror + the ESPN
backfill (games after the mirror end), refits the three stages with the LOCKED
spec (config/model_spec_v1.yaml), and banks a versioned model artifact to
FirstScorer/model_arms/bottom_up_v1/artifacts/.

Firewall: stage fits train ONLY on the spec's training window (2021-10-19 ..
2026-10-20). The 2026-27 judged live sample is never a training row. Feature
state, by contrast, ingests every settled game so live features stay current.

Guard: plan mode by default; execute requires --execute AND
FIRST_BASKET_MODEL_TRAIN_ENABLED=1. The assembly modules use cwd-relative
"data/" paths (house style), so the build runs inside --workdir.
"""
from __future__ import annotations

import argparse
import io
import logging
import os
import pickle
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "first_basket_v1"))

import pandas as pd  # noqa: E402

from mlb_core import storage  # noqa: E402
from first_basket_v1 import features as F  # noqa: E402
from first_basket_v1 import model as M  # noqa: E402

logger = logging.getLogger("train_weekly")
ENV_GATE = "FIRST_BASKET_MODEL_TRAIN_ENABLED"
ARM_PREFIX = "FirstScorer/model_arms/bottom_up_v1"
ET = ZoneInfo("America/New_York")


def load_spec():
    return M.load_spec(os.path.join(HERE, "config"))


def download_mirror(workdir):
    data = os.path.join(workdir, "data")
    os.makedirs(os.path.join(data, "raw"), exist_ok=True)
    for s in range(2020, 2028):
        for kind in ("play_by_play", "player_box"):
            try:
                blob = storage.read_bytes(f"NBA/hoopr/{kind}_{s}.parquet")
            except Exception:
                continue
            with open(os.path.join(data, "raw", f"{kind}_{s}.parquet"), "wb") as fh:
                fh.write(blob)
    for s in range(2019, 2028):
        try:
            blob = storage.read_bytes(
                f"FirstScorer/outcomes/basketball_nba/first_basket_{s}.parquet")
        except Exception:
            continue
        with open(os.path.join(data, f"first_basket_{s}.parquet"), "wb") as fh:
            fh.write(blob)
    live_keys = [k for k in storage.list_keys("FirstScorer/outcomes_live/")
                 if k.endswith(".parquet")]
    if live_keys:
        frames = [pd.read_parquet(io.BytesIO(storage.read_bytes(k)))
                  for k in sorted(live_keys)]
        live = pd.concat(frames, ignore_index=True)
        path = os.path.join(data, "first_basket_2027.parquet")
        if os.path.exists(path):
            mirror = pd.read_parquet(path)
            keep = ~live.game_id.astype(str).isin(set(mirror.game_id.astype(str)))
            pd.concat([mirror, live[keep]], ignore_index=True).to_parquet(path, index=False)
        else:
            live.to_parquet(path, index=False)
    # heights: static BRef reference table, banked beside the arm (not in git)
    try:
        blob = storage.read_bytes(
            f"{ARM_PREFIX}/reference/bref_player_heights.csv")
        with open(os.path.join(data, "bref_player_heights.csv"), "wb") as fh:
            fh.write(blob)
    except Exception:
        logger.warning("heights reference not banked yet; height features NaN")
        with open(os.path.join(data, "bref_player_heights.csv"), "w") as fh:
            fh.write("name,height_str,year_min,year_max,height_in\n")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--workdir", default=os.path.join(HERE, ".work"))
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    execute = bool(args.execute and os.environ.get(ENV_GATE) == "1")
    if not execute:
        logger.warning("PLAN mode (execute needs --execute and %s=1); no writes", ENV_GATE)
        return 0
    spec = load_spec()
    workdir = os.path.abspath(args.workdir)
    os.makedirs(workdir, exist_ok=True)
    data = download_mirror(workdir)
    cwd = os.getcwd()
    os.chdir(workdir)
    try:
        import assemble_hoopr
        import assemble2_hoopr
        import assemble_espn
        assemble_hoopr.OUT = "data"
        assemble_hoopr.SEASONS = list(range(2020, 2028))
        assemble_hoopr.main()
        assemble2_hoopr.OUT = "data"
        assemble2_hoopr.SEASONS = list(range(2020, 2028))
        assemble2_hoopr.main()
        games = pd.read_parquet("data/games.parquet")
        mirror_end = str(games.game_date.max())
        yesterday = (datetime.now(ET).date() - timedelta(days=1)).isoformat()
        if mirror_end < yesterday:
            start = (datetime.fromisoformat(mirror_end).date()
                     + timedelta(days=1)).isoformat()
            assemble_espn.CACHE = os.path.join(workdir, "espn_cache")
            os.makedirs(assemble_espn.CACHE, exist_ok=True)
            assemble_espn.main(start, yesterday)
    finally:
        os.chdir(cwd)
    tables = F.load_tables(data)
    espn_dir = os.path.join(data, "espn")
    if os.path.isdir(espn_dir) and os.listdir(espn_dir):
        extra = {k: pd.read_parquet(os.path.join(espn_dir, f"{k}.parquet"))
                 for k in ("games", "tips", "early", "earlyshot", "earlyposs",
                           "poss", "stints", "pgame")}
        extra["hmap"] = tables["hmap"]
        extra["outcomes"] = tables["outcomes"]
        tables = F.merge_tables(tables, extra)
    asm = F.Assembler(tables)
    gf, pf = asm.run()
    art = M.fit_model(gf, pf, tables["tips"], tables["games"], tables["hmap"],
                      spec, spec["training_window"]["start"],
                      spec["training_window"]["end"])
    artifact = {**art, "assembler": asm, "tables": tables,
                "state_through": str(tables["games"].game_date.max()),
                "built_at": datetime.now(timezone.utc).isoformat()}
    blob = pickle.dumps(artifact)
    stamp = datetime.now(ET).strftime("%Y%m%d")
    storage.write_bytes(blob, f"{ARM_PREFIX}/artifacts/artifact_{stamp}.pkl")
    storage.write_bytes(blob, f"{ARM_PREFIX}/artifacts/artifact_latest.pkl")
    logger.info("banked artifact_%s.pkl (state through %s, trained through %s)",
                stamp, artifact["state_through"], art["trained_through"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
