#!/usr/bin/env python3
"""
scripts/res06_prelec_spike.py -- RES-06 spike: Prelec de-vig vs proportional de-vig on
skewed NFL prop markets (Snowberg & Wolfers adopt, RUL via Argon research consult,
set 2 chunk 06; synthesis ~/workspace/beezy/argon-research-papers-synthesis-2026-11-13.md).

OFFLINE ONLY. Reads banked data (zero new ParlayAPI credits), writes nothing to any
production path. Stages:

  fetch     Download each event's CLOSING raw ParlayAPI payload (latest snapshot whose
            reconstructed fetch time precedes kickoff) from
            gs://concrete-crow-445205-m4-mlb-data/EVSweep/nfl_props/raw/{day}/ into
            the local cache (~/workspace/beezy/prelec-spike-data/payloads/).
  panels    Parse closing payloads with the production parser (ev.props.parse_event_props)
            into per-book two-sided quote rows -> panels.parquet.
  outcomes  Derive player-game stat outcomes from banked nflverse play-by-play
            (pbp_2026.parquet) and validate against banked player_stats_2026 where both
            exist -> outcomes.parquet.
  run       Fit alpha on the FIT window only, evaluate on the EVAL window, print and
            save the full results JSON (results.json in the data dir).

Pre-registered design (fixed before any eval number was seen):
  * Unit = (game, player, stat, point) with >= 2 two-sided non-DFS books in the closing
    panel. Row = (unit, held-out book); the prediction is the leave-one-out consensus
    (median of the OTHER books' de-vigged fairs) -- the production construction.
  * Skewed set: full-panel proportional consensus fair P(over) <= 0.35 or >= 0.65.
  * Families: ladder = point is not the (game, player, stat) modal point, or any quote
    at the unit came from an *_alternate market; main = modal-point units (the lopsided
    main-line props). First-scorer is NOT evaluable (no banked prices exist).
  * Fit window: game dates 2026-10-04..2026-10-25. Eval window: 2026-10-26..2026-11-12.
    Alpha minimizes mean log-loss of the unit consensus fair on FIT skewed units.
  * Bars (from the ruling): paired log-loss improvement p < 0.05 (paired t-test on
    per-unit mean log-loss differences); overall ECE <= 0.015 and tail-decile
    |gap| <= 0.015 on eval LOO rows; soft-layer ROI at the 3-12pp gate not degraded
    vs the proportional baseline on the same eval rows.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BUCKET = "concrete-crow-445205-m4-mlb-data"
RAW_PREFIX = "EVSweep/nfl_props/raw"
DATA_DIR = Path.home() / "workspace" / "beezy" / "prelec-spike-data"
GCLOUD = str(Path.home() / "google-cloud-sdk" / "bin" / "gcloud")

FIT_END = "2026-10-25"          # fit window: game dates <= FIT_END
EVAL_END = "2026-11-12"         # eval window: FIT_END < game dates <= EVAL_END
SKEW_LO, SKEW_HI = 0.35, 0.65
MIN_BOOKS = 2                   # panel floor (books in the unit); sensitivity at 3/4 reported
EVAL_STATS = ("pass_yds", "rush_yds", "rec_yds", "receptions", "pass_tds")


# ----------------------------------------------------------------------------- fetch
def _gcloud_ls(prefix: str) -> list[str]:
    out = subprocess.run([GCLOUD, "storage", "ls", f"gs://{BUCKET}/{prefix}"],
                         capture_output=True, text=True, check=True).stdout
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def stage_fetch() -> None:
    from ev.alt_ladder_sink import snapshot_ts
    days = [d.rstrip("/").rsplit("/", 1)[1] for d in _gcloud_ls(f"{RAW_PREFIX}/")]
    dest_root = DATA_DIR / "payloads"
    total = 0
    for day in sorted(days):
        objs = _gcloud_ls(f"{RAW_PREFIX}/{day}/")
        by_event: dict[str, list[tuple]] = {}
        for url in objs:
            fname = url.rsplit("/", 1)[1]
            event_id = fname.rsplit("_", 1)[0]
            try:
                ts = snapshot_ts(day, fname)
            except ValueError:
                continue
            by_event.setdefault(event_id, []).append((ts, url))
        dest = dest_root / day
        dest.mkdir(parents=True, exist_ok=True)
        want = []
        for event_id, cands in by_event.items():
            cands.sort(key=lambda t: t[0])
            for ts, url in cands[-3:]:                    # 3 newest snapshots per event
                local = dest / url.rsplit("/", 1)[1]
                if not local.exists():
                    want.append(url)
        if want:
            subprocess.run([GCLOUD, "storage", "cp", *want, str(dest) + "/"],
                           capture_output=True, text=True, check=True)
        total += len(by_event)
        print(f"fetch {day}: {len(by_event)} events, {len(want)} new files")
    print(f"fetch done: {total} event-days")


# ----------------------------------------------------------------------------- panels
def stage_panels() -> None:
    from ev.alt_ladder_sink import _event_game, snapshot_ts
    from ev.props import DFS_BOOKS, parse_event_props
    from mlb_core.odds.utils import american_to_implied_prob

    rows = []
    skipped = {"no_game": 0, "post_kick": 0}
    for day_dir in sorted((DATA_DIR / "payloads").iterdir()):
        day = day_dir.name
        by_event: dict[str, list[Path]] = {}
        for f in day_dir.glob("*.json"):
            by_event.setdefault(f.name.rsplit("_", 1)[0], []).append(f)
        for event_id, files in by_event.items():
            cands = []
            for f in files:
                try:
                    cands.append((snapshot_ts(day, f.name), f))
                except ValueError:
                    continue
            cands.sort(key=lambda t: t[0], reverse=True)
            chosen = None
            for ts, f in cands:
                payload = json.loads(f.read_text())
                eg = _event_game(payload)
                if eg is None:
                    skipped["no_game"] += 1
                    break
                gk, start = eg
                if ts < start:
                    chosen = (payload, gk, start)
                    break
            if chosen is None:
                if cands:
                    skipped["post_kick"] += 1
                continue
            payload, gk, start = chosen
            quotes, _ = parse_event_props(payload)
            for q in quotes:
                if q.book in DFS_BOOKS or not q.two_sided:
                    continue
                rows.append({
                    "game_key": gk, "game_date": gk.split(":")[1], "player": q.player,
                    "player_norm": q.player_norm, "stat": q.stat, "point": float(q.point),
                    "alt": bool(q.alt), "book": q.book,
                    "over": int(q.over), "under": int(q.under),
                    "imp_over": american_to_implied_prob(q.over),
                    "imp_under": american_to_implied_prob(q.under),
                })
    df = pd.DataFrame(rows)
    df.to_parquet(DATA_DIR / "panels.parquet")
    print(f"panels: {len(df)} two-sided non-DFS quote rows, "
          f"{df['game_key'].nunique()} games, skipped={skipped}")


# ----------------------------------------------------------------------------- outcomes
def stage_outcomes() -> None:
    pbp = pd.read_parquet(DATA_DIR / "pbp_2026.parquet")
    players = pd.read_parquet(DATA_DIR / "players.parquet")[["gsis_id", "display_name"]]
    sched = pd.read_parquet(DATA_DIR / "schedules.parquet")
    from ev.props import norm_name
    name_of = dict(zip(players["gsis_id"], players["display_name"]))
    gid_to_key = {}
    for r in sched[sched["season"] == 2026].itertuples():
        gid_to_key[r.game_id] = f"nfl:{r.gameday}:{r.away_team}@{r.home_team}"

    p = pbp[pbp["season_type"] == "REG"] if "season_type" in pbp.columns else pbp
    stats: dict[tuple, dict] = {}

    def add(gid, pid, stat, val):
        if pid is None or (isinstance(pid, float) and math.isnan(pid)):
            return
        key = (gid, pid)
        d = stats.setdefault(key, {})
        d[stat] = d.get(stat, 0.0) + val

    # Official-stat conventions (validated against player_stats below): individual
    # passing yards do NOT deduct sacks; on lateral plays the pre-lateral yards stay
    # with the first ball-carrier and the lateral yards go to the lateral player.
    def _lat(r, col):
        v = getattr(r, col, 0.0)
        return float(v) if v is not None and pd.notna(v) and float(v) > 0 else 0.0

    passes = p[p["play_type"] == "pass"]
    for r in passes.itertuples():
        if r.complete_pass == 1:
            lat = _lat(r, "lateral_receiving_yards")
            add(r.game_id, r.passer_player_id, "pass_yds", r.yards_gained)
            add(r.game_id, r.receiver_player_id, "rec_yds", r.yards_gained - lat)
            add(r.game_id, r.receiver_player_id, "receptions", 1)
            if lat:
                add(r.game_id, getattr(r, "lateral_receiver_player_id", None), "rec_yds", lat)
        if r.pass_touchdown == 1:
            add(r.game_id, r.passer_player_id, "pass_tds", 1)
    runs = p[p["play_type"].isin(["run", "qb_kneel"])]  # kneels are official rush yards
    for r in runs.itertuples():
        lat = _lat(r, "lateral_rushing_yards")
        add(r.game_id, r.rusher_player_id, "rush_yds", r.yards_gained - lat)
        if lat:
            add(r.game_id, getattr(r, "lateral_rusher_player_id", None), "rush_yds", lat)

    rows = []
    for (gid, pid), d in stats.items():
        disp = name_of.get(pid)
        if disp is None or gid not in gid_to_key:
            continue
        rows.append({"game_key": gid_to_key[gid], "player_norm": norm_name(disp),
                     "pass_yds": d.get("pass_yds", 0.0), "rush_yds": d.get("rush_yds", 0.0),
                     "rec_yds": d.get("rec_yds", 0.0), "receptions": d.get("receptions", 0.0),
                     "pass_tds": d.get("pass_tds", 0.0)})
    out = pd.DataFrame(rows)
    out.to_parquet(DATA_DIR / "outcomes.parquet")
    print(f"outcomes: {len(out)} player-games over {out['game_key'].nunique()} games")

    # ---- validation against banked player_stats (independent nflverse product)
    ps = pd.read_parquet(DATA_DIR / "player_stats_2026.parquet")
    ps = ps[ps["season_type"] == "REG"].copy()
    ps["game_key"] = ps["game_id"].map(gid_to_key)
    ps["player_norm"] = ps["player_display_name"].map(norm_name)
    colmap = {"pass_yds": "passing_yards", "rush_yds": "rushing_yards",
              "rec_yds": "receiving_yards", "receptions": "receptions_ps",
              "pass_tds": "passing_tds"}
    ps = ps.rename(columns={"receptions": "receptions_ps"})
    m = out.merge(ps[["game_key", "player_norm", *colmap.values()]],
                  on=["game_key", "player_norm"], how="inner")
    print(f"validation overlap: {len(m)} player-games")
    for ours, theirs in colmap.items():
        if theirs in m.columns:
            exact = (m[ours] == m[theirs]).mean()
            print(f"  {ours}: exact-match rate vs player_stats = {exact:.4f} "
                  f"(n={len(m)})")


# ----------------------------------------------------------------------------- run
def _fairs(row_books: pd.DataFrame, method: str, alpha: float) -> dict:
    """{book: de-vigged fair P(over)} for one unit's panel under one method."""
    from mlb_core.odds.utils import devig_two_way
    out = {}
    for r in row_books.itertuples():
        f, _ = devig_two_way(r.imp_over, r.imp_under, method, alpha=alpha)
        out[r.book] = float(f)
    return out


def _logloss(p: float, y: int) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def _ece(rows: pd.DataFrame, pred_col: str) -> tuple[float, float, int]:
    """(overall ECE, tail-decile |gap|, tail n) with equal-frequency decile bins."""
    d = rows.sort_values(pred_col).reset_index(drop=True)
    d["bin"] = pd.qcut(d.index, 10, labels=False)
    tot, tail_gap, tail_n = 0.0, 0.0, 0
    for b, g in d.groupby("bin"):
        gap = abs(g["y"].mean() - g[pred_col].mean())
        tot += len(g) / len(d) * gap
        if b == 0:
            tail_gap, tail_n = gap, len(g)
    return float(tot), float(tail_gap), int(tail_n)


def _roi(rows: pd.DataFrame, fair_col: str) -> dict:
    """Soft-layer ROI at the 3-12pp gate: bet the held-out book's side when the LOO
    fair beats that book's own implied prob by [3pp, 12pp]; flat 1-unit stakes."""
    from mlb_core.odds.utils import american_to_decimal
    bets, profit = 0, 0.0
    for r in rows.itertuples():
        fair_over = getattr(r, fair_col)
        for side, fair, imp, odds, win in (
                ("over", fair_over, r.imp_over, r.over, r.y == 1),
                ("under", 1.0 - fair_over, r.imp_under, r.under, r.y == 0)):
            edge = fair - imp
            if 0.03 <= edge <= 0.12:
                bets += 1
                profit += (american_to_decimal(odds) - 1.0) if win else -1.0
    return {"bets": bets, "profit": round(profit, 3),
            "roi": round(profit / bets, 4) if bets else None}


def stage_run() -> None:
    from scipy import stats as sstats
    from mlb_core.odds.leg_product import leg_product_record, log_leg_product_baseline

    panels = pd.read_parquet(DATA_DIR / "panels.parquet")
    outcomes = pd.read_parquet(DATA_DIR / "outcomes.parquet")
    panels = panels[panels["stat"].isin(EVAL_STATS)]

    # ---- units: >= MIN_BOOKS two-sided non-DFS books; modal point -> family
    units = []
    for (gk, pn, stat), g in panels.groupby(["game_key", "player_norm", "stat"]):
        by_point = g.groupby("point")["book"].nunique()
        modal_point = float(by_point.idxmax())
        for point, pg in g.groupby("point"):
            books = pg.drop_duplicates("book")
            if len(books) < MIN_BOOKS:
                continue
            units.append({"game_key": gk, "game_date": gk.split(":")[1],
                          "player_norm": pn, "stat": stat, "point": float(point),
                          "family": "main" if float(point) == modal_point and not pg["alt"].any()
                                    else "ladder",
                          "books": books})
    print(f"units with >= {MIN_BOOKS} books: {len(units)}")

    # ---- outcomes join (units whose player has no derived outcome row are dropped)
    oc = outcomes.set_index(["game_key", "player_norm"])
    kept, dropped = [], 0
    for u in units:
        try:
            orow = oc.loc[(u["game_key"], u["player_norm"])]
        except KeyError:
            dropped += 1
            continue
        if isinstance(orow, pd.DataFrame):
            orow = orow.iloc[0]
        u["y"] = int(float(orow[u["stat"]]) > u["point"])
        u["actual"] = float(orow[u["stat"]])
        kept.append(u)
    units = kept
    print(f"units with outcomes: {len(units)} (dropped {dropped} without an outcome row)")

    # ---- proportional consensus + skewed filter
    for u in units:
        fairs = _fairs(u["books"], "proportional", 1.0)
        u["cons_prop"] = float(np.median(list(fairs.values())))
    skewed = [u for u in units if u["cons_prop"] <= SKEW_LO or u["cons_prop"] >= SKEW_HI]
    print(f"skewed units: {len(skewed)} "
          f"(ladder {sum(u['family'] == 'ladder' for u in skewed)}, "
          f"main {sum(u['family'] == 'main' for u in skewed)})")

    fit_units = [u for u in skewed if u["game_date"] <= FIT_END]
    eval_units = [u for u in skewed if FIT_END < u["game_date"] <= EVAL_END]
    print(f"fit units: {len(fit_units)} | eval units: {len(eval_units)}")

    # ---- alpha fit (fit window only): minimize mean unit-consensus log-loss
    def fit_alpha(us: list) -> float:
        if not us:
            return float("nan")
        grid = np.arange(0.50, 1.301, 0.005)
        best = (None, np.inf)
        for a in grid:
            ll = np.mean([_logloss(float(np.median(list(_fairs(u["books"], "prelec", a).values()))), u["y"])
                          for u in us])
            if ll < best[1]:
                best = (float(a), float(ll))
        return best[0]

    alpha = fit_alpha(fit_units)
    alpha_ladder = fit_alpha([u for u in fit_units if u["family"] == "ladder"])
    alpha_main = fit_alpha([u for u in fit_units if u["family"] == "main"])
    print(f"alpha (pooled fit) = {alpha} | ladder-only = {alpha_ladder} | main-only = {alpha_main}")

    # ---- eval rows: (unit, held-out book) LOO predictions per method
    methods = {"proportional": ("proportional", 1.0), "prelec": ("prelec", alpha),
               "power_ref": ("log", 1.0)}
    rows = []
    for u in eval_units:
        per_method = {m: _fairs(u["books"], meth, a) for m, (meth, a) in methods.items()}
        for book in per_method["proportional"]:
            row = {"game_key": u["game_key"], "game_date": u["game_date"],
                   "player_norm": u["player_norm"], "stat": u["stat"], "point": u["point"],
                   "family": u["family"], "book": book, "y": u["y"]}
            brow = u["books"][u["books"]["book"] == book].iloc[0]
            row.update({"over": int(brow["over"]), "under": int(brow["under"]),
                        "imp_over": float(brow["imp_over"]), "imp_under": float(brow["imp_under"])})
            for m, fairs in per_method.items():
                others = [p for b, p in fairs.items() if b != book]
                row[f"fair_{m}"] = float(np.median(others))
                row[f"ll_{m}"] = _logloss(row[f"fair_{m}"], u["y"])
            rows.append(row)
    ev = pd.DataFrame(rows)
    ev.to_parquet(DATA_DIR / "eval_rows.parquet")

    def summarize(d: pd.DataFrame) -> dict:
        if not len(d):
            return {"units": 0, "rows": 0}
        unit_ll = d.groupby(["game_key", "player_norm", "stat", "point"])[["ll_proportional", "ll_prelec"]].mean()
        diff = unit_ll["ll_prelec"] - unit_ll["ll_proportional"]
        t = sstats.ttest_rel(unit_ll["ll_prelec"], unit_ll["ll_proportional"])
        try:
            w = sstats.wilcoxon(unit_ll["ll_prelec"], unit_ll["ll_proportional"])
            wp = float(w.pvalue)
        except ValueError:
            wp = None
        ece_p, tail_p, tn = _ece(d, "fair_proportional")
        ece_r, tail_r, _ = _ece(d, "fair_prelec")
        return {
            "units": int(len(unit_ll)), "rows": int(len(d)),
            "mean_ll_proportional": round(float(d["ll_proportional"].mean()), 4),
            "mean_ll_prelec": round(float(d["ll_prelec"].mean()), 4),
            "mean_ll_power_ref": round(float(d["ll_power_ref"].mean()), 4),
            "mean_unit_ll_diff_prelec_minus_prop": round(float(diff.mean()), 4),
            "paired_t_p_two_sided": float(t.pvalue), "wilcoxon_p": wp,
            "ece_proportional": round(ece_p, 4), "ece_prelec": round(ece_r, 4),
            "tail_gap_proportional": round(tail_p, 4), "tail_gap_prelec": round(tail_r, 4),
            "tail_n": tn,
            "roi_proportional": _roi(d, "fair_proportional"),
            "roi_prelec": _roi(d, "fair_prelec"),
        }

    results = {
        "alpha_pooled": alpha, "alpha_ladder_fit_only": alpha_ladder,
        "alpha_main_fit_only": alpha_main,
        "fit_window": f"2026-10-04..{FIT_END}", "eval_window": f"{FIT_END}..{EVAL_END}",
        "n_units_total": len(units), "n_skewed": len(skewed),
        "n_fit_units": len(fit_units), "n_eval_units": len(eval_units),
        "pooled": summarize(ev),
        "ladder": summarize(ev[ev["family"] == "ladder"]),
        "main": summarize(ev[ev["family"] == "main"]),
    }
    for nb in (3, 4):
        sub = ev.groupby(["game_key", "player_norm", "stat", "point"])["book"].nunique()
        keep_keys = set(sub[sub >= nb].index)
        d = ev.set_index(["game_key", "player_norm", "stat", "point"])
        d = d[d.index.isin(keep_keys)].reset_index()
        results[f"pooled_minbooks_{nb}"] = summarize(d)
    # ---- quote-level evaluation (secondary, powered): every two-sided non-DFS quote
    # on a skewed unit is a paired observation; prediction = the quoting book's own
    # de-vigged fair under each method. Same windows, same skew band, same families.
    from mlb_core.odds.utils import devig_two_way as _dv
    q_units = []
    for (gk, pn, stat), g in panels.groupby(["game_key", "player_norm", "stat"]):
        by_point = g.groupby("point")["book"].nunique()
        modal_point = float(by_point.idxmax())
        for point, pg in g.groupby("point"):
            books = pg.drop_duplicates("book")
            fam = "main" if float(point) == modal_point and not pg["alt"].any() else "ladder"
            q_units.append({"game_key": gk, "game_date": gk.split(":")[1], "player_norm": pn,
                            "stat": stat, "point": float(point), "family": fam, "books": books})
    q_kept = []
    for u in q_units:
        try:
            orow = oc.loc[(u["game_key"], u["player_norm"])]
        except KeyError:
            continue
        if isinstance(orow, pd.DataFrame):
            orow = orow.iloc[0]
        u["y"] = int(float(orow[u["stat"]]) > u["point"])
        q_kept.append(u)

    def quote_rows(us: list) -> pd.DataFrame:
        out = []
        for u in us:
            for r in u["books"].itertuples():
                f_prop, _ = _dv(r.imp_over, r.imp_under, "proportional")
                if SKEW_LO < f_prop < SKEW_HI:
                    continue  # skewed quotes only (the quoting book's own fair)
                out.append({"game_key": u["game_key"], "game_date": u["game_date"],
                            "player_norm": u["player_norm"], "stat": u["stat"],
                            "point": u["point"], "family": u["family"], "book": r.book,
                            "y": u["y"], "imp_over": r.imp_over, "imp_under": r.imp_under})
        return pd.DataFrame(out)

    q_all = quote_rows(q_kept)
    q_fit = q_all[q_all["game_date"] <= FIT_END]
    q_eval = q_all[(q_all["game_date"] > FIT_END) & (q_all["game_date"] <= EVAL_END)]

    def fit_alpha_quotes(d: pd.DataFrame) -> float:
        if not len(d):
            return float("nan")
        grid = np.arange(0.50, 1.301,  0.005)
        best = (None, np.inf)
        for a in grid:
            lls = []
            for r in d.itertuples():
                f, _ = _dv(r.imp_over, r.imp_under, "prelec", alpha=float(a))
                lls.append(_logloss(float(f), int(r.y)))
            m = float(np.mean(lls))
            if m < best[1]:
                best = (float(a), m)
        return best[0]

    alpha_q = fit_alpha_quotes(q_fit)
    alpha_q_ladder = fit_alpha_quotes(q_fit[q_fit["family"] == "ladder"])
    alpha_q_main = fit_alpha_quotes(q_fit[q_fit["family"] == "main"])
    print(f"quote-level: fit quotes {len(q_fit)}, eval quotes {len(q_eval)}, "
          f"alpha_q = {alpha_q} (ladder {alpha_q_ladder}, main {alpha_q_main})")

    for name, d in (("q_eval", q_eval),):
        for meth, a in (("proportional", 1.0), ("prelec", alpha_q), ("power_ref", 1.0)):
            mname = {"proportional": "proportional", "prelec": "prelec",
                     "power_ref": "log"}[meth]
            d[f"fair_{meth}"] = [_dv(r.imp_over, r.imp_under, mname, alpha=a)[0]
                                 for r in d.itertuples()]
            d[f"ll_{meth}"] = [_logloss(p, int(y)) for p, y in zip(d[f"fair_{meth}"], d["y"])]
    q_eval.to_parquet(DATA_DIR / "quote_eval_rows.parquet")

    def summarize_q(d: pd.DataFrame) -> dict:
        if not len(d):
            return {"units": 0, "rows": 0}
        unit_ll = d.groupby(["game_key", "player_norm", "stat", "point"])[["ll_proportional", "ll_prelec"]].mean()
        diff = unit_ll["ll_prelec"] - unit_ll["ll_proportional"]
        t = sstats.ttest_rel(unit_ll["ll_prelec"], unit_ll["ll_proportional"])
        try:
            wp = float(sstats.wilcoxon(unit_ll["ll_prelec"], unit_ll["ll_proportional"]).pvalue)
        except ValueError:
            wp = None
        ece_p, tail_p, tn = _ece(d, "fair_proportional")
        ece_r, tail_r, _ = _ece(d, "fair_prelec")
        return {"units": int(len(unit_ll)), "rows": int(len(d)),
                "mean_ll_proportional": round(float(d["ll_proportional"].mean()), 4),
                "mean_ll_prelec": round(float(d["ll_prelec"].mean()), 4),
                "mean_ll_power_ref": round(float(d["ll_power_ref"].mean()), 4),
                "mean_unit_ll_diff_prelec_minus_prop": round(float(diff.mean()), 4),
                "paired_t_p_two_sided": float(t.pvalue), "wilcoxon_p": wp,
                "ece_proportional": round(ece_p, 4), "ece_prelec": round(ece_r, 4),
                "tail_gap_proportional": round(tail_p, 4), "tail_gap_prelec": round(tail_r, 4),
                "tail_n": tn}

    results["quote_level"] = {
        "alpha_q": alpha_q, "alpha_q_ladder_fit_only": alpha_q_ladder,
        "alpha_q_main_fit_only": alpha_q_main,
        "n_fit_quotes": int(len(q_fit)), "n_eval_quotes": int(len(q_eval)),
        "pooled": summarize_q(q_eval),
        "ladder": summarize_q(q_eval[q_eval["family"] == "ladder"]),
        "main": summarize_q(q_eval[q_eval["family"] == "main"]),
    }
    (DATA_DIR / "results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results["quote_level"], indent=2))

    # ---- leg-product baseline logging demonstration (spike-only, local file):
    # every same-game pair of skewed eval units as a 2-leg combo; legs priced with the
    # prelec unit consensus; no reduced prob exists in the spike, so reduced_prob=None.
    demo_path = DATA_DIR / "leg_product_baseline_demo.jsonl"
    if demo_path.exists():
        demo_path.unlink()
    n_rec = 0
    by_game: dict[str, list] = {}
    for u in eval_units:
        fairs = _fairs(u["books"], "prelec", alpha)
        by_game.setdefault(u["game_key"], []).append(
            (f"{u['player_norm']} {u['stat']} o{u['point']}",
             float(np.median(list(fairs.values())))))
    for gk, legs in sorted(by_game.items()):
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                rec = leg_product_record([legs[i], legs[j]],
                                         context={"game_key": gk, "spike": "RES-06",
                                                  "leg_source": "prelec unit consensus"})
                log_leg_product_baseline(rec, demo_path)
                n_rec += 1
    print(f"leg-product demo records written: {n_rec} -> {demo_path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fetch", "panels", "outcomes", "run"])
    a = ap.parse_args()
    {"fetch": stage_fetch, "panels": stage_panels,
     "outcomes": stage_outcomes, "run": stage_run}[a.stage]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
