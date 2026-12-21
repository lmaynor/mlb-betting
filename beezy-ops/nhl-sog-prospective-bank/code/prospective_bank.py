#!/usr/bin/env python3
"""NHL SOG prospective evidence bank — capture, settle, slices.

Banks the SOG card run's full prediction output at prediction time
(inside run_card.py's daily run), with prediction-time role state
and goalie status, per-slate manifests, and the v5 grade slices in
the adjudicated absolute kill-rule form. Schema: ../SCHEMA.md.

Append-only: capture refuses to overwrite an existing slate.
Outcomes are banked separately (settle) and joined at grade time;
slate files are never modified after banking.

CLI:
  prospective_bank.py capture-from-outputs --date D --out-dir DIR
      [--counts PATH] [--no-refresh]     (standalone / dry-run use;
      the production path is the hook inside run_card.py)
  prospective_bank.py settle --date D [--bank-root DIR]
  prospective_bank.py slices --date D [--bank-root DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

BEEZY = Path("/home/hatch/workspace/beezy")
BANK_ROOT = BEEZY / "nhl-sog-prospective-bank"
CARD = BEEZY / "sog-book-channel"
CARD_CODE = CARD / "code"
V5_DIR = BEEZY / "nhl-sog-v5"
GOALIE_ARCHIVE = BEEZY / "nhl-goalie-archive"
GOALIE_BANK = GOALIE_ARCHIVE / "bank"
NHLROOT = CARD / "data" / "nhlroot" / "NHL"
RES07_NHL = BEEZY / "res07-work" / "data" / "nhlroot" / "NHL"
BACKFILL_CSV = (BEEZY / "p8-screen-cache" / "masters" /
                "skater_boxscores_backfill_2026-12-04_2026-12-18.csv")
SCHEMA_VERSION = 2
V5_FREEZE_SHA = ("eeb55e7364797cd06e994c674c527a7aceb40b160d6347f"
                 "cda257bef5142f669")
MODEL_VERSION = "nhl-sog-v2-card-served"

STATE_COLS = ["lineup_state", "line_change", "pp_change", "mate_out",
              "mate_out_strict", "pp_move", "returning", "any_change",
              "control"]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ------------------------------------------------------------------
# lineup bank refresh (BNK-23 clone + our own parser)
# ------------------------------------------------------------------
def refresh_lineup_bank(timeout: int = 240) -> dict:
    """Pull the BNK-23 source clone and re-run our parser so the
    lineup bank extends to prediction time. Guarded: any failure
    leaves the existing bank in place and is reported, not raised."""
    info = {"ok": False, "git_head": None, "bank_max_captured_utc": None,
            "error": None}
    repo = GOALIE_ARCHIVE / "repo"
    try:
        r = subprocess.run(["git", "-C", str(repo), "pull", "--ff-only"],
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            info["error"] = f"git pull rc={r.returncode}: {r.stderr[-300:]}"
            return info
        r = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=30)
        info["git_head"] = r.stdout.strip() or None
        r = subprocess.run([sys.executable,
                            str(GOALIE_ARCHIVE / "bank_archive.py")],
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            info["error"] = f"bank_archive rc={r.returncode}: {r.stderr[-300:]}"
            return info
        idx = pd.read_csv(GOALIE_BANK / "lineup_snapshot_index.csv",
                          usecols=["captured_utc"])
        info["bank_max_captured_utc"] = str(idx.captured_utc.max())
        info["ok"] = True
    except Exception as e:  # noqa: BLE001 — refresh must never break the card
        info["error"] = f"{type(e).__name__}: {e}"
    return info


def _team_seq_box(slate_date: str, fx: pd.DataFrame) -> pd.DataFrame:
    """Game-ordering frame for build_lineup_state: one row per
    team-game from the games master, banked schedule files, and the
    slate fixtures. Only game_id/date/team columns are used."""
    teams = pd.read_csv(NHLROOT / "teams_master.csv")
    id_of = dict(zip(teams.abbrev, teams.team_id))
    rows = []
    gm = pd.read_csv(NHLROOT / "games_master.csv",
                     usecols=["game_id", "date", "away_abbr", "home_abbr"])
    for r in gm.itertuples(index=False):
        for abbr in (r.away_abbr, r.home_abbr):
            rows.append({"game_id": int(r.game_id), "date": r.date,
                         "team_id": id_of.get(abbr), "team_abbr": abbr,
                         "season_year": 2026})
    for path in sorted((CARD / "data").glob("schedule_*.json")):
        try:
            wk = json.loads(path.read_text())["gameWeek"]
        except Exception:  # noqa: BLE001
            continue
        for day in wk:
            for g in day.get("games", []):
                if g.get("gameType") != 2:
                    continue
                for side in ("awayTeam", "homeTeam"):
                    abbr = g[side]["abbrev"]
                    rows.append({"game_id": int(g["id"]), "date": day["date"],
                                 "team_id": id_of.get(abbr),
                                 "team_abbr": abbr, "season_year": 2026})
    if fx is not None and len(fx):
        for r in fx.drop_duplicates("game_id_fx").itertuples(index=False):
            for abbr in (r.away_abbr, r.home_abbr):
                rows.append({"game_id": int(r.game_id_fx),
                             "date": slate_date,
                             "team_id": id_of.get(abbr), "team_abbr": abbr,
                             "season_year": 2026})
    box = pd.DataFrame(rows).drop_duplicates(
        ["game_id", "team_abbr"]).reset_index(drop=True)
    box["date"] = pd.to_datetime(box["date"])
    return box


def _name2id() -> dict:
    pm = pd.read_csv(RES07_NHL / "players_master.csv",
                     usecols=["player_id", "full_name", "name_norm"])
    v5 = _load_module("sog_v5_model", V5_DIR / "sog_v5_model.py")
    out = {}
    for r in pm.itertuples(index=False):
        out[str(r.name_norm)] = int(r.player_id)
        out[v5.norm(r.full_name)] = int(r.player_id)
    return out


# ------------------------------------------------------------------
# capture
# ------------------------------------------------------------------
def capture_slate(date: str, *, probs: pd.DataFrame, ev_df: pd.DataFrame,
                  priced: pd.DataFrame, counts: dict, fx: pd.DataFrame,
                  starters: dict, flag_of: dict, out_root: Path,
                  mode: str = "production", refresh: bool = True,
                  prediction_ts: str | None = None,
                  card_model: pd.DataFrame | None = None,
                  card_control: pd.DataFrame | None = None) -> dict:
    """Bank one slate. Returns the manifest dict. Raises if the slate
    already exists under out_root/slates (append-only)."""
    out_root = Path(out_root)
    slate_path = out_root / "slates" / f"{date}.parquet"
    manifest_path = out_root / "slates" / f"{date}.manifest.json"
    if slate_path.exists():
        raise FileExistsError(f"slate already banked: {slate_path}")
    (out_root / "slates").mkdir(parents=True, exist_ok=True)
    prediction_ts = prediction_ts or _now_iso()
    v5 = _load_module("sog_v5_model", V5_DIR / "sog_v5_model.py")

    refresh_info = (refresh_lineup_bank() if refresh else
                    {"ok": False, "git_head": None,
                     "bank_max_captured_utc": None,
                     "error": "refresh skipped"})

    df = probs.copy()
    df["slate_date"] = date
    df = df.rename(columns={"player": "player_name", "team": "team_abbr",
                            "opp": "opp_abbr", "p_over": "p_over_served"})

    # player_id / pos_group from the priced frame (name-norm keyed)
    pid_map, pos_map = {}, {}
    if priced is not None and len(priced):
        for r in priced.itertuples(index=False):
            key = (int(r.game_id), v5.norm(r.player_name))
            pid_map[key] = int(r.player_id)
            pos = str(getattr(r, "position", "") or "")
            pos_map[key] = "D" if pos == "D" else "F"
    df["player_id"] = pd.array(
        [pid_map.get((int(g), n)) for g, n in
         zip(df.game_id, df.player_norm)], dtype="Float64").astype(float)
    df["pos_group"] = [pos_map.get((int(g), n)) for g, n in
                       zip(df.game_id, df.player_norm)]

    # ---- market inputs from the evaluated (joined) rows
    df["consensus_p"] = np.nan
    df["n_books"] = 0
    df["n_prints"] = 0
    df["price_snapshot_id"] = None
    df["offers_json"] = None
    df["avail_prices_ts_utc"] = None
    if ev_df is not None and len(ev_df):
        ev = ev_df.copy()
        ev["player_norm"] = ev.player.map(v5.norm)
        for (pn, ek, line), grp in ev.groupby(
                ["player_norm", "event_key", "line"]):
            m = ((df.player_norm == pn) & (df.event_key == ek)
                 & (df.line == line))
            if not m.any():
                continue
            prints = sorted(
                f"{r.book}|{r.side}|{r.american}|{r.decimal}|{r.print_ts}"
                for r in grp.itertuples(index=False))
            offers = {}
            for side in ("Over", "Under"):
                s = grp[grp.side == side]
                if len(s):
                    b = s.loc[s.decimal.idxmax()]
                    offers[side.lower()] = {
                        "book": str(b.book), "american": float(b.american),
                        "decimal": float(b.decimal),
                        "print_ts": str(b.print_ts)}
            df.loc[m, "consensus_p"] = float(grp.consensus.iloc[0])
            df.loc[m, "n_books"] = int(grp.book.nunique())
            df.loc[m, "n_prints"] = int(len(grp))
            df.loc[m, "price_snapshot_id"] = _sha256_text("\n".join(prints))
            df.loc[m, "offers_json"] = json.dumps(offers)
            df.loc[m, "avail_prices_ts_utc"] = str(grp.print_ts.max())

    # ---- card selections by arm (schema v2, Dec 19, 2026): which
    # offers each card picked, so the model arm and the consensus-
    # only control arm (Astra profit-hunt ruling) can be graded
    # against each other on the identical universe. Per rung row, a
    # JSON object {"over": {book, american, decimal}, "under": {...}}
    # holding the sides that arm selected at that rung, null when
    # the arm picked neither side. The card frames are the run's own
    # post-dedupe displays (the model frame is post verify-on-hit;
    # the control is never placed, so it carries no verification).
    for _arm, _card in (("model", card_model),
                        ("control", card_control)):
        _col = f"card_{_arm}_sel"
        df[_col] = None
        if _card is None or not len(_card):
            continue
        _picks = {}
        for r in _card.itertuples(index=False):
            _key = (v5.norm(str(r.player)), str(r.event_key),
                    float(r.line))
            _side = "over" if r.side == "Over" else "under"
            _picks.setdefault(_key, {})[_side] = {
                "book": str(r.book), "american": float(r.american),
                "decimal": float(r.decimal)}
        df[_col] = [json.dumps(_picks[k]) if k in _picks else None
                    for k in zip(df.player_norm, df.event_key,
                                 df.line)]

    # ---- main-line flag: most books, most prints, closest to mu
    df["is_main_line"] = False
    main_line_basis = "most_books_then_prints_then_closest_to_mu"
    cand = df[df.consensus_p.notna()].copy()
    if not len(cand):
        # no market rows at all (tape failure): fall back to the rung
        # closest to the model mean so the slate still carries a
        # main-line population; the basis is recorded in the manifest
        cand = df.copy()
        main_line_basis = "fallback_closest_to_mu_no_market_rows"
    if len(cand):
        cand["_dist"] = (cand.line - cand.mu).abs()
        cand = cand.sort_values(
            ["n_books", "n_prints", "_dist", "line"],
            ascending=[False, False, True, True])
        main_idx = cand.groupby(["game_id", "player_id"],
                                dropna=False).head(1).index
        df.loc[main_idx, "is_main_line"] = True

    # ---- role state as known at prediction time (player-game grain)
    pg = (df.dropna(subset=["player_id"])
          .drop_duplicates(["game_id", "player_id"])
          [["game_id", "player_id", "team_abbr"]].copy())
    pg["player_id"] = pg.player_id.astype(int)
    pg["date"] = pd.to_datetime(date)
    state_note = None
    try:
        box = _team_seq_box(date, fx)
        stated = v5.build_lineup_state(box, pg, _name2id(),
                                       bank_dir=str(GOALIE_BANK))
        keep = ["game_id", "player_id"] + STATE_COLS + [
            "change_age_games", "days_since_change"]
        pg = pg.merge(stated[keep], on=["game_id", "player_id"],
                      how="left", suffixes=("", "_st"))
    except Exception as e:  # noqa: BLE001
        state_note = f"lineup state unavailable: {type(e).__name__}: {e}"
        for c in STATE_COLS:
            pg[c] = None
    pg["player_id"] = pg.player_id.astype(float)
    df = df.merge(pg[["game_id", "player_id"] + STATE_COLS],
                  on=["game_id", "player_id"], how="left")

    # snapshot stamp per team from the (refreshed) bank index
    snap_id, snap_ts = {}, {}
    try:
        idx = pd.read_csv(GOALIE_BANK / "lineup_snapshot_index.csv")
        gb = pd.read_csv(GOALIE_BANK / "goalie_board.csv",
                         usecols=["date", "team", "start_utc"])
        starts = gb.groupby(["date", "team"]).start_utc.min().to_dict()
        idx["captured_utc"] = pd.to_datetime(idx.captured_utc, utc=True)
        for (d, t), s in idx[idx.date == date].groupby(["date", "team"]):
            st = starts.get((d, t))
            if st is None:
                continue
            pre = s[s.captured_utc < pd.to_datetime(st, utc=True)]
            if len(pre):
                row = pre.sort_values("captured_utc").iloc[-1]
                snap_id[t] = f"{row.snapshot_stamp}:{row.hash}"
                snap_ts[t] = str(row.captured_utc)
    except Exception as e:  # noqa: BLE001
        state_note = (state_note or "") + f" snapshot id: {e}"
    df["lineup_snapshot_id"] = df.team_abbr.map(snap_id)
    df["avail_lineup_ts_utc"] = df.team_abbr.map(snap_ts)

    # ---- frozen v5 arms on main-line rows (exact frozen pipeline)
    df["p_over_v2_frozen"] = np.nan
    df["p_over_v5_frozen"] = np.nan
    df["role_multiplier"] = np.nan
    frozen_note = None
    params_file_sha = _sha256_file(V5_DIR / "model_params.json")
    params = json.loads((V5_DIR / "model_params.json").read_text())
    params_sha = str(params.get("sha256", ""))
    if params_sha != V5_FREEZE_SHA:
        frozen_note = (f"v5 params sha256 field {params_sha[:12]} != "
                       f"freeze {V5_FREEZE_SHA[:12]}; frozen arms "
                       "not computed")
    else:
        try:
            beta = params["role_layer"]["beta"]
            main = df[df.is_main_line].copy()
            pf = priced.drop_duplicates(["game_id", "player_id"])
            feat = pf.set_index(
                pf.game_id.astype(int) * 100000000
                + pf.player_id.astype(int))
            keys = (main.game_id.astype(int) * 100000000
                    + main.player_id.astype(int))
            need = ["mu_raw", "log_mu", "toi_min", "att60", "onnet_sh",
                    "opp_factor", "is_home", "posD", "log_gp"]
            missing = [c for c in need if c not in feat.columns]
            if missing:
                raise ValueError(f"priced frame lacks {missing}")
            g5 = feat.loc[keys.values, need].reset_index(drop=True)
            g5["line"] = main.line.values
            g5["pos_group"] = main.pos_group.values
            for c in ["mate_out", "mate_out_strict", "pp_move",
                      "returning"]:
                g5[c] = main[c].values if c in main else None
            _, p2, _ = v5.score(g5, params, [0.0] * len(beta))
            _, p5, mult = v5.score(g5, params, beta)
            df.loc[main.index, "p_over_v2_frozen"] = p2
            df.loc[main.index, "p_over_v5_frozen"] = p5
            df.loc[main.index, "role_multiplier"] = mult
        except Exception as e:  # noqa: BLE001
            frozen_note = f"frozen arms unavailable: {type(e).__name__}: {e}"

    # ---- goalie status as known at prediction time
    conf_ts = {}
    conf_path = CARD / "data" / f"goalie_confirmations_{date}.jsonl"
    if conf_path.exists():
        for line in conf_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                conf_ts[(int(r["game_id"]), int(r["goalie_id"]))] = \
                    str(r.get("confirm_ts_utc", ""))

    def goalie_cols(team_abbr_series, gid_series):
        gid_out, status_out, class_out, ts_out = [], [], [], []
        for gid, abbr, ek in zip(gid_series, team_abbr_series,
                                 df.event_key):
            goalie_id = starters.get((int(gid), abbr))
            gid_out.append(goalie_id)
            status_out.append("CONFIRMED" if goalie_id is not None
                              else "UNCONFIRMED")
            class_out.append(flag_of.get((ek, abbr), "UNKNOWN"))
            ts_out.append(conf_ts.get((int(gid), int(goalie_id)))
                          if goalie_id is not None else None)
        return gid_out, status_out, class_out, ts_out

    (df["opp_goalie_id"], df["opp_goalie_status"], df["opp_goalie_class"],
     df["opp_goalie_confirm_ts_utc"]) = goalie_cols(df.opp_abbr, df.game_id)
    (df["own_goalie_id"], df["own_goalie_status"], df["own_goalie_class"],
     df["own_goalie_confirm_ts_utc"]) = goalie_cols(df.team_abbr, df.game_id)

    # ---- fixtures / availability / hashes
    start_map = {}
    if fx is not None and len(fx):
        for r in fx.drop_duplicates("game_id_fx").itertuples(index=False):
            start_map[int(r.game_id_fx)] = str(r.start_utc)
    df["start_utc"] = df.game_id.map(start_map)
    df["avail_schedule_start_utc"] = df["start_utc"]
    df["prediction_ts_utc"] = prediction_ts
    df["slate_date"] = date
    df["model_version"] = MODEL_VERSION
    df["avail_box_through"] = counts.get("box_max_date")
    served = {"level": counts.get("served_level"),
              "alpha": counts.get("served_alpha"),
              "fit_n": counts.get("served_fit_n"),
              "box_through": counts.get("box_max_date")}
    card_code_sha = _sha256_file(CARD_CODE / "run_card.py")
    config_hash = _sha256_text(json.dumps(
        {"served": served, "card_code": card_code_sha,
         "schema": SCHEMA_VERSION, "bank_code": _sha256_file(Path(__file__))},
        sort_keys=True, default=str))
    df["model_config_hash"] = config_hash

    cols = ["slate_date", "game_id", "event_key", "start_utc",
            "player_id", "player_name", "player_norm", "team_abbr",
            "opp_abbr", "is_home", "pos_group", "prediction_ts_utc",
            "model_version", "model_config_hash", "mu", "line",
            "p_over_served", "is_main_line", "p_over_v2_frozen",
            "p_over_v5_frozen", "role_multiplier", "consensus_p",
            "n_books", "n_prints", "price_snapshot_id", "offers_json",
            "avail_prices_ts_utc", "card_model_sel",
            "card_control_sel"] + STATE_COLS + [
            "lineup_snapshot_id", "avail_lineup_ts_utc",
            "opp_goalie_id", "opp_goalie_status", "opp_goalie_class",
            "opp_goalie_confirm_ts_utc", "own_goalie_id",
            "own_goalie_status", "own_goalie_class",
            "own_goalie_confirm_ts_utc", "avail_box_through",
            "avail_schedule_start_utc"]
    df = df[[c for c in cols if c in df.columns]]
    df = df.sort_values(["game_id", "player_id", "line"]).reset_index(
        drop=True)
    df.to_parquet(slate_path, index=False)

    masters = {}
    for name in ("games_master.csv", "skater_boxscores_master.csv"):
        p = NHLROOT / name
        if p.exists():
            masters[name] = {"path": str(p),
                             "mtime_utc": datetime.fromtimestamp(
                                 p.stat().st_mtime, timezone.utc).isoformat()}
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "slate_date": date,
        "mode": mode,
        "bank_start_note": (
            "Coverage starts with the first slate this bank captures "
            f"({date} in this root). No earlier slate is backfilled "
            "into this bank, by design."),
        "prediction_ts_utc": prediction_ts,
        "rows": int(len(df)),
        "games": int(df.game_id.nunique()),
        "players_priced": int(df.player_id.nunique()),
        "rows_with_consensus": int(df.consensus_p.notna().sum()),
        "main_line_rows": int(df.is_main_line.sum()),
        "main_line_basis": main_line_basis,
        "model": {
            "version": MODEL_VERSION,
            "config_hash": config_hash,
            "served": served,
            "card_code_sha256": card_code_sha,
            "v5_params_sha256": params_sha,
            "v5_params_file_sha256": params_file_sha,
            "v5_params_matches_freeze": params_sha == V5_FREEZE_SHA,
            "frozen_arm_note": frozen_note,
            "lineup_state_note": state_note,
        },
        "inputs": {
            "prices": {
                "source": counts.get("snapshot_source"),
                "chunks_read": counts.get("snapshot_chunks_read"),
                "chunks_failed": counts.get("snapshot_chunks_failed"),
                "tape_rows_slate_sog": counts.get("tape_rows_slate_sog"),
                "live_prints": counts.get("live_prints"),
            },
            "lineups": {
                "bank_dir": str(GOALIE_BANK),
                "refresh": refresh_info,
            },
            "goalie": {
                "confirmations_file": str(conf_path),
                "confirmations_present": conf_path.exists(),
                "games_with_confirmed_goalie": int(
                    df.drop_duplicates("game_id").opp_goalie_status.eq(
                        "CONFIRMED").sum()),
            },
            "box": {"box_max_date": counts.get("box_max_date"),
                    "masters": masters},
        },
        "coverage": {
            "lineup_states_main_line": (
                df[df.is_main_line].lineup_state.value_counts()
                .to_dict() if "lineup_state" in df else {}),
        },
        "cards": {
            "model_rows": (int(len(card_model))
                           if card_model is not None else None),
            "control_rows": (int(len(card_control))
                             if card_control is not None else None),
            "model_rungs_selected": int(df.card_model_sel.notna().sum()),
            "control_rungs_selected": int(
                df.card_control_sel.notna().sum()),
            "control": counts.get("control_card"),
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=1, default=str))
    return manifest


# ------------------------------------------------------------------
# settle + slices
# ------------------------------------------------------------------
def settle_slate(date: str, bank_root: Path = BANK_ROOT) -> pd.DataFrame:
    """Bank realized SOG for a slate from box-score sources (card
    masters, then the Dec 4-18 backfill file). Separate file; slate
    files are never modified."""
    frames = []
    master = NHLROOT / "skater_boxscores_master.csv"
    if master.exists():
        m = pd.read_csv(master, usecols=["game_id", "player_id", "date",
                                         "sog"])
        frames.append(m[m.date == date])
    if BACKFILL_CSV.exists():
        b = pd.read_csv(BACKFILL_CSV, usecols=["game_id", "player_id",
                                               "date", "sog"])
        frames.append(b[b.date == date])
    if not frames:
        raise FileNotFoundError("no box-score source available")
    out = pd.concat(frames).drop_duplicates(["game_id", "player_id"],
                                            keep="first")
    out = out[["game_id", "player_id", "sog"]].reset_index(drop=True)
    dest = Path(bank_root) / "outcomes" / f"{date}.parquet"
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest, index=False)
    return out


SLICES = {
    "pooled": lambda d: np.ones(len(d), bool),
    "line_1_5": lambda d: d.line == 1.5,
    "control": lambda d: d.control.fillna(False),
    "any_change": lambda d: d.any_change.fillna(False),
    "line_change_only": lambda d: (d.line_change.fillna(False)
                                   & ~d.pp_change.fillna(False)
                                   & ~d.mate_out.fillna(False)),
    "pp_change": lambda d: d.pp_change.fillna(False),
    "mate_out_broad": lambda d: d.mate_out.fillna(False),
    "mate_out_broad_line_1_5": lambda d: (d.mate_out.fillna(False)
                                          & (d.line == 1.5)),
    "mate_out_strict": lambda d: d.mate_out_strict.fillna(False),
    "returning": lambda d: d.returning.fillna(False),
    "defensemen_any_change": lambda d: ((d.pos_group == "D")
                                         & d.any_change.fillna(False)),
    "defensemen_any_change_line_1_5": lambda d: (
        (d.pos_group == "D") & d.any_change.fillna(False)
        & (d.line == 1.5)),
    "defensemen_control": lambda d: ((d.pos_group == "D")
                                     & d.control.fillna(False)),
    "forwards_mate_out": lambda d: ((d.pos_group == "F")
                                    & d.mate_out.fillna(False)),
    "defensemen_mate_out": lambda d: ((d.pos_group == "D")
                                      & d.mate_out.fillna(False)),
}

ARMS = {"served": "p_over_served", "v2_frozen": "p_over_v2_frozen",
        "v5_frozen": "p_over_v5_frozen"}


def compute_slices(slate: pd.DataFrame, outcomes: pd.DataFrame) -> dict:
    """§6.4 slices on main-line rows + the adjudicated kill rule."""
    d = slate[slate.is_main_line].merge(
        outcomes, on=["game_id", "player_id"], how="inner")
    d["realized"] = (d.sog > d.line).astype(float)
    table = {}
    for name, fn in SLICES.items():
        s = d[fn(d)]
        row = {"rows": int(len(s)), "games": int(s.game_id.nunique())}
        for arm, col in ARMS.items():
            if col in s and s[col].notna().any():
                row[f"bias_{arm}_pp"] = round(
                    float((s[col] - s.realized).mean() * 100), 3)
            else:
                row[f"bias_{arm}_pp"] = None
        table[name] = row
    broad = table["mate_out_broad"]
    strict = table["mate_out_strict"]
    pooled = table["pooled"]
    kill = {"form": "absolute (Luc adjudication, Dec 18, 2026)",
            "B2_pp": broad["bias_v2_frozen_pp"],
            "B5_pp": broad["bias_v5_frozen_pp"],
            "floors": {"broad_rows": broad["rows"],
                       "strict_rows": strict["rows"],
                       "pooled_rows": pooled["rows"],
                       "broad_min": 150, "strict_min": 50,
                       "pooled_min": 3000}}
    if None in (kill["B2_pp"], kill["B5_pp"]):
        kill["verdict"] = "NOT READABLE: frozen-arm bias missing"
    elif kill["B2_pp"] >= -0.5:
        kill["verdict"] = ("MOOT: B2 >= -0.5pp, the defect did not "
                           "appear; verdict rests on the §6.5 bars")
    elif (broad["rows"] < 150 or strict["rows"] < 50
          or pooled["rows"] < 3000):
        kill["verdict"] = ("DESCRIPTIVE ONLY: §6.7 floors not met on "
                           "this population")
    else:
        kill["verdict"] = ("SURVIVES" if abs(kill["B5_pp"])
                           <= 0.5 * abs(kill["B2_pp"]) else "KILLED")
    return {"population_rows": int(len(d)), "slices": table,
            "kill_rule": kill}


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------
def _capture_from_outputs(args) -> dict:
    rc = _load_module("run_card", CARD_CODE / "run_card.py")
    out_dir = Path(args.out_dir)
    probs = pd.read_csv(out_dir / f"probs_{args.date}.csv")
    joined_path = out_dir / f"joined_{args.date}.csv"
    ev_df = (pd.read_csv(joined_path) if joined_path.exists()
             else pd.DataFrame())
    counts = json.loads((out_dir / f"counts_{args.date}.json").read_text())
    fx, _ = rc.load_fixtures(args.date)
    primaries = rc.season_primaries(args.date)
    starters = rc.load_confirmations(args.date)
    flag_of = {}
    name_of = {}
    teams = pd.read_csv(NHLROOT / "teams_master.csv")
    for r in fx.drop_duplicates("game_id_fx").itertuples(index=False):
        ek = rc.event_key(r.away_abbr, r.home_abbr)
        for abbr in (r.away_abbr, r.home_abbr):
            flag_of[(ek, abbr)] = rc.goalie_flag(
                abbr, starters.get((int(r.game_id_fx), abbr)), primaries)
    # priced frame is not persisted by run_card; rebuild the identity
    # map from players_master (frozen arms need the live frame and
    # are therefore hook-only; standalone capture records that via
    # the manifest's frozen_arm_note).
    v5 = _load_module("sog_v5_model", V5_DIR / "sog_v5_model.py")
    pm = pd.read_csv(RES07_NHL / "players_master.csv",
                     usecols=["player_id", "full_name", "name_norm",
                              "position_group"])
    by_norm = {str(r.name_norm): (int(r.player_id), str(r.full_name),
                                  str(r.position_group))
               for r in pm.itertuples(index=False)}
    recs = []
    seen = set()
    for r in probs.itertuples(index=False):
        key = (int(r.game_id), str(r.player_norm))
        if key in seen or str(r.player_norm) not in by_norm:
            continue
        seen.add(key)
        pid, full, pgrp = by_norm[str(r.player_norm)]
        recs.append({"game_id": int(r.game_id), "player_id": pid,
                     "player_name": full,
                     "position": "D" if pgrp == "D" else "F"})
    priced = pd.DataFrame(recs)
    return capture_slate(
        args.date, probs=probs, ev_df=ev_df, priced=priced,
        counts=counts, fx=fx, starters=starters, flag_of=flag_of,
        out_root=Path(args.bank_root), mode=args.mode,
        refresh=not args.no_refresh)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture-from-outputs")
    c.add_argument("--date", required=True)
    c.add_argument("--out-dir", required=True)
    c.add_argument("--bank-root", default=str(BANK_ROOT))
    c.add_argument("--mode", default="standalone")
    c.add_argument("--no-refresh", action="store_true")
    s = sub.add_parser("settle")
    s.add_argument("--date", required=True)
    s.add_argument("--bank-root", default=str(BANK_ROOT))
    g = sub.add_parser("slices")
    g.add_argument("--date", required=True)
    g.add_argument("--bank-root", default=str(BANK_ROOT))
    args = ap.parse_args()
    if args.cmd == "capture-from-outputs":
        print(json.dumps(_capture_from_outputs(args), indent=1,
                         default=str))
    elif args.cmd == "settle":
        out = settle_slate(args.date, Path(args.bank_root))
        print(f"settled {args.date}: {len(out)} player-games")
    elif args.cmd == "slices":
        root = Path(args.bank_root)
        slate = pd.read_parquet(root / "slates" / f"{args.date}.parquet")
        outcomes = pd.read_parquet(
            root / "outcomes" / f"{args.date}.parquet")
        print(json.dumps(compute_slices(slate, outcomes), indent=1,
                         default=str))


if __name__ == "__main__":
    main()
