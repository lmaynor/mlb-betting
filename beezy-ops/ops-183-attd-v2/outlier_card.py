"""MOD-45 price-outlier shadow card runner (owner-directed Dec 11, 2026).

SHADOW ONLY. This module emits a dated card artifact; it places no orders,
arms nothing, and sizes nothing. The card exists to forward-grade one
context-restricted CLAIM from the MOD-45 Lane C hillclimb (build report
MOD-45-NFL-ANYTIME-TD-V2-2026-12-10.md, grade_outputs/hillclimb_results.json):

  CLAIM (price-outlier shard, untouched 2025, n=792 / 226 games):
  on rows where the best single-book YES implied probability is at least
  5 probability points below the cross-book median, the frozen MOD-45 blend
  gains +0.00762 [+0.00185, +0.01315] log loss vs the market alone.

  The second shard CLAIM (SGP-leg proxy rows, +0.00788) is OUT of this card:
  it is proxy evidence only (no SGP menu data is banked) and no SGP row is
  emitted, scored, or implied by anything in this module.

Frozen configuration (do not refit; provenance in hillclimb_results.json):
  - band-wise monotone recalibration fit on 2024 OOF rows only
    (band_recalibration.BandTable rebuilt from the banked anchors),
  - blend weight w = 0.32 fit on 2024 band-recalibrated rows only,
    blend_p = w * recalibrated_model_p + (1 - w) * cross_book_median_p.

RB REVERT (Dec 11, 2026, AI Studio ruling section 6; see frozen_blend.py):
  served blend_probability for RB rows equals the cross-book median exactly
  (the frozen blend's RB shard on 2025 was -0.00476 [-0.00856, -0.00117],
  n=1,876). This changes only the VALUE of blend_probability on RB rows:
  qualification (best <= median - 0.05, >= 2 books, injury screen) does not
  involve the blend, so the qualifying set is unchanged, and the CLAIM
  above stands as graded — it was measured on the pre-revert blend and is
  NOT re-based here. Every card summary carries an "rb_revert" note so
  the served-vs-graded difference on RB rows is never silent.

Pipeline per slate date:
  1. INJURY SCREEN FIRST. Pregame statuses come from the injury poller's
     timestamped snapshots (~/workspace/beezy/nfl-injuries/upstream/snapshots/,
     capture time in the filename, change_log.csv carries captured_utc per
     change) — the detection-time source the Dec 11 timestamp audit named as
     the forward fix. Only statuses captured before the run are used.
     Players designated Out or Doubtful for the slate week are EXCLUDED and
     every exclusion is recorded in the card summary. (The historical
     grade's teammate-out caveat — nflverse final designations with no
     as-of timestamp — is documented in the build report and does not apply
     to this forward screen, which is timestamped by construction.)
  2. MODEL PROBABILITIES. Raw P(anytime TD) per player-game comes from the
     frozen ATTD v2 walk-forward (attd_v2.ATTDv2Model, fold fit on
     train <= prior season, predicted causally). That fit is heavy and is
     governed by the standing memory gate (>= 1.5 GB MemAvailable); this
     runner consumes a predictions parquet produced by that fit
     (--predictions, columns: game_id, player_id, p_anytime) and never
     refits the recalibration or the blend weight. Without predictions the
     card is still emitted with blend_probability = null and
     model_status recorded — prices are never fabricated and neither are
     probabilities.
  3. PRICES. BestBook normalized tape (~/workspace/beezy/live-odds-measurement/,
     the package's live source; the banked BettingPros panel is a historical
     library whose file ends 2026-11-26 and carries no forward slate).
     Market player_tds, line 0.5, side yes. Per (game, player, book) the
     LATEST quote at card time is the executable price; the cross-book
     median is taken over books' latest implied probabilities. (The claim's
     historical per-book statistic was a whole-window median in the
     Yes-only BettingPros library; the forward card's per-book statistic is
     the latest quote, which is the executable snapshot — same shard
     definition: best-book implied <= median - 0.05.)
  4. QUALIFY + EMIT. Rows with n_books >= 2 and
     best_implied <= median_implied - 0.05, minus injury exclusions, are
     the card. Banked as cards/card_<date>.csv + cards/card_<date>.json.

Grading (--grade cards/card_<date>.csv): outcomes from the banked
player_stats (anytime TD = rushing_tds + receiving_tds >= 1, the
touchdown-scored market definition); closing price = each book's last tape
quote before kickoff (schedules gametime, ET); reports hit rate vs mean
blend probability, realized log loss on card rows (blend and market-median
arms), and CLV (closing best implied minus card best implied; positive =
the price shortened after the card). If outcomes are not yet banked the
grade step reports pending and writes nothing false.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from frozen_blend import FROZEN_BLEND_W as _FBW, blend_one

PKG = Path(__file__).resolve().parent
CACHE = Path("/home/hatch/workspace/beezy/modeling-build1-cache")
TAPE_DIR = Path("/home/hatch/workspace/beezy/live-odds-measurement")
INJ_DIR = Path("/home/hatch/workspace/beezy/nfl-injuries/upstream")
CARDS_DIR = PKG / "cards"

CLAIM_GAP = 0.05          # exact claim definition: best <= median - 0.05
MIN_BOOKS = 2             # a cross-book median needs at least two books
FROZEN_BLEND_W = _FBW     # fit on 2024 band-recalibrated rows only (frozen)
EXCLUDE_STATUSES = {"Out", "Doubtful"}
TAPE_TEAM_MAP = {"LAR": "LA"}  # tape code -> nflverse schedule code


# --------------------------------------------------------------------------
# Frozen recalibration (rebuilt from banked anchors; never refit here)
# --------------------------------------------------------------------------

def load_frozen_band_table() -> dict:
    res = json.loads((PKG / "grade_outputs" / "hillclimb_results.json").read_text())
    bt = res["step1_band_recalibration"]["band_table"]
    w = res["step2_honest_revalidation"]["blend_weight_fit_on_2024_bandwise"]
    if abs(float(w) - FROZEN_BLEND_W) > 1e-9:
        raise ValueError(f"frozen blend weight drift: banked {w} != {FROZEN_BLEND_W}")
    return bt


def band_recal_apply(p: np.ndarray, bt: dict) -> np.ndarray:
    """Identical map to band_recalibration.BandTable.apply at strength 1.0:
    piecewise-linear through the banked (anchor_pred, anchor_cal_isotonic)."""
    anchors_p = np.asarray(bt["anchor_pred"], dtype=float)
    anchors_c = np.asarray(bt["anchor_cal_isotonic"], dtype=float)
    return np.clip(np.interp(np.asarray(p, dtype=float), anchors_p, anchors_c),
                   1e-6, 1 - 1e-6)


def blend_prob(model_p: float, median_p: float, bt: dict,
               position: Optional[str] = None) -> float:
    """Served blend for one row. RB rows revert to the market median
    exactly (frozen_blend.blend_one; AI Studio ruling section 6)."""
    recal = float(band_recal_apply(np.array([model_p]), bt)[0])
    return blend_one(recal, median_p, position=position, w=FROZEN_BLEND_W)


# --------------------------------------------------------------------------
# Names / identity
# --------------------------------------------------------------------------

def norm_name(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    s = re.sub(r"[.'\\`-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def build_name_map() -> Dict[str, set]:
    players = pd.read_parquet(
        CACHE / "NFL" / "nflverse" / "players" / "players.parquet")
    name_map: Dict[str, set] = {}
    for row in players.itertuples(index=False):
        keys = set()
        if isinstance(row.display_name, str):
            keys.add(norm_name(row.display_name))
        if isinstance(row.first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.first_name} {row.last_name}"))
        if isinstance(row.common_first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.common_first_name} {row.last_name}"))
        if isinstance(row.football_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.football_name} {row.last_name}"))
        for k in keys:
            if k:
                name_map.setdefault(k, set()).add(str(row.gsis_id))
    return name_map


def position_by_player() -> Dict[str, str]:
    """gsis_id -> position_group (RB/WR/TE/QB/...) from the players
    registry; drives the RB revert in the served blend."""
    pl = pd.read_parquet(
        CACHE / "NFL" / "nflverse" / "players" / "players.parquet",
        columns=["gsis_id", "position_group"])
    return dict(zip(pl["gsis_id"].astype(str), pl["position_group"]))


def latest_team_by_player(season: int) -> Dict[str, str]:
    """gsis_id -> team from the players registry's latest_team field
    (snap_counts carries pfr ids, not gsis ids, so it cannot key this map)."""
    pl = pd.read_parquet(
        CACHE / "NFL" / "nflverse" / "players" / "players.parquet",
        columns=["gsis_id", "latest_team"])
    return dict(zip(pl["gsis_id"].astype(str), pl["latest_team"]))


# --------------------------------------------------------------------------
# 1. Injury screen (timestamped poller snapshots; pregame information only)
# --------------------------------------------------------------------------

def injury_screen(season: int, week: int) -> dict:
    snaps = sorted(glob.glob(str(INJ_DIR / "snapshots" / f"injuries_{season}__*.csv")))
    if not snaps:
        return {"source": None, "captured_utc": None, "exclusions": [],
                "status_rows": 0, "note": "no poller snapshot banked"}
    path = snaps[-1]
    captured = path.rsplit("__", 1)[-1].replace(".csv", "")
    df = pd.read_csv(path, low_memory=False)
    wk = df[(df["season"] == season) & (df["week"] == week)]
    excl = wk[wk["report_status"].isin(EXCLUDE_STATUSES)]
    exclusions = [
        {"player_id": r.gsis_id, "player": r.full_name, "team": r.team,
         "position": r.position, "report_status": r.report_status,
         "primary_injury": (r.report_primary_injury
                            if isinstance(r.report_primary_injury, str) else "")}
        for r in excl.itertuples(index=False)
    ]
    return {"source": path, "captured_utc": captured, "exclusions": exclusions,
            "status_rows": int(len(wk)),
            "note": "statuses are the poller's latest captured pregame designations "
                    "at card time; final inactive designations land ~90 min pre-kickoff "
                    "and the weekly run after inactives re-screens"}


# --------------------------------------------------------------------------
# 3. Prices from the BestBook tape
# --------------------------------------------------------------------------

def _iter_tape_rows(paths, needle: Optional[str] = None):
    for path in paths:
        opener = gzip.open if path.endswith(".gz") else open
        try:
            with opener(path, "rt") as f:
                for line in f:
                    if needle is not None and needle not in line:
                        continue  # raw-line pre-filter; avoids parsing the whole board
                    try:
                        yield json.loads(line)
                    except Exception:
                        continue
        except (EOFError, OSError):
            continue  # a segment caught mid-rotation; its rows are in neighbours


def tape_paths_recent(hours: int = 72) -> list:
    now = datetime.now(timezone.utc).timestamp()
    out = []
    for p in glob.glob(str(TAPE_DIR / "bestbook_books.jsonl*")):
        try:
            if now - Path(p).stat().st_mtime <= hours * 3600:
                out.append(p)
        except OSError:
            pass
    return sorted(out)


def collect_prices(date_str: str, name_map: Dict[str, set],
                   team_by_player: Dict[str, str],
                   kickoff_by_game: Optional[Dict[str, float]] = None,
                   closing: bool = False, hours: int = 8) -> pd.DataFrame:
    """Latest-per-book YES quotes for player_tds 0.5 on `date_str`.

    closing=True instead takes each book's last quote strictly before
    kickoff (used by the grading step for CLV)."""
    sched = pd.read_parquet(CACHE / "NFL" / "nflverse" / "schedules" / "schedules.parquet",
                            columns=["game_id", "gameday", "away_team", "home_team"])
    day = sched[sched["gameday"] == date_str]
    game_by_pair = {(r.away_team, r.home_team): r.game_id for r in day.itertuples(index=False)}

    latest: Dict[tuple, dict] = {}
    for r in _iter_tape_rows(tape_paths_recent(hours=hours), needle='"player_tds"'):
        if r.get("market") != "player_tds" or r.get("side") != "yes":
            continue
        if float(r.get("line") or -1) != 0.5:
            continue
        ev = str(r.get("bb_event") or "")
        parts = ev.split(":")
        if len(parts) != 2 or parts[1][:10] != date_str:
            continue
        teams = parts[1][11:].split("-")
        if len(teams) != 2:
            continue
        away = TAPE_TEAM_MAP.get(teams[0], teams[0])
        home = TAPE_TEAM_MAP.get(teams[1], teams[1])
        gid = game_by_pair.get((away, home))
        if gid is None:
            continue
        ts = float(r.get("t") or 0)
        if closing and kickoff_by_game and ts >= kickoff_by_game.get(gid, float("inf")):
            continue
        key = (gid, norm_name(r.get("player")), str(r.get("book")))
        if key not in latest or ts > latest[key]["ts"]:
            latest[key] = {"game_id": gid, "player_norm": key[1],
                           "player": r.get("player"), "book": key[2], "ts": ts,
                           "ts_iso": r.get("ts"), "american": r.get("american"),
                           "implied": (100.0 / (r["american"] + 100.0) if r.get("american", 0) > 0
                                       else (-r["american"]) / ((-r["american"]) + 100.0))}
    if not latest:
        return pd.DataFrame()
    per_book = pd.DataFrame(latest.values())
    rows = []
    for (gid, pnorm), g in per_book.groupby(["game_id", "player_norm"]):
        ids = name_map.get(pnorm, set())
        team = None
        pid = None
        if len(ids) == 1:
            pid = next(iter(ids))
            team = team_by_player.get(pid)
        med = float(g["implied"].median())
        best = g.loc[g["implied"].idxmin()]
        rows.append({
            "game_id": gid, "player_id": pid, "player": g["player"].iloc[0],
            "team": team, "n_books": int(g["book"].nunique()),
            "median_implied": med,
            "best_book": best["book"], "best_american": best["american"],
            "best_implied": float(best["implied"]), "best_ts": best["ts_iso"],
            "gap": med - float(best["implied"]),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Card run
# --------------------------------------------------------------------------

def run_card(date_str: str, season: int, week: int,
             predictions: Optional[Path]) -> dict:
    CARDS_DIR.mkdir(exist_ok=True)
    bt = load_frozen_band_table()
    screen = injury_screen(season, week)
    excluded_ids = {e["player_id"] for e in screen["exclusions"]}

    name_map = build_name_map()
    team_by_player = latest_team_by_player(season)
    prices = collect_prices(date_str, name_map, team_by_player)

    sched = pd.read_parquet(CACHE / "NFL" / "nflverse" / "schedules" / "schedules.parquet",
                            columns=["game_id", "gameday", "away_team", "home_team"])
    slate_games = sched[sched["gameday"] == date_str]["game_id"].tolist()

    summary = {
        "card": "MOD-45 price-outlier shadow card",
        "shadow_only": True,
        "date": date_str, "season": season, "week": week,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "claim": "price-outlier shard only: frozen blend gain +0.00762 "
                 "[+0.00185, +0.01315] on best-book >=5pp below cross-book median "
                 "(untouched 2025, n=792/226 games)",
        "sgp_shard": "OUT of this card by design: SGP-leg shard (+0.00788) is proxy "
                     "evidence only (no SGP menu data banked); no SGP rows emitted.",
        "frozen_config": {"blend_weight": FROZEN_BLEND_W, "gap": CLAIM_GAP,
                          "min_books": MIN_BOOKS,
                          "band_anchors_pred": bt["anchor_pred"],
                          "band_anchors_cal": bt["anchor_cal_isotonic"]},
        "injury_screen": {k: screen[k] for k in ("source", "captured_utc",
                                                 "status_rows", "note")},
        "exclusions": screen["exclusions"],
        "slate_games": slate_games,
    }
    if prices.empty:
        summary["coverage"] = {"games_with_prices": [], "games_pending": slate_games}
        summary["rows"] = 0
        summary["status"] = "no banked prices for this date in the BestBook tape"
        _write_card(date_str, pd.DataFrame(), summary)
        return summary

    covered = sorted(prices["game_id"].unique().tolist())
    summary["coverage"] = {
        "games_with_prices": covered,
        "games_pending": [g for g in slate_games if g not in covered],
        "priced_player_games": int(len(prices)),
        "unmatched_player_rows": int(prices["player_id"].isna().sum()),
    }

    model_status = "pending: no predictions parquet supplied"
    prices["position"] = prices["player_id"].map(position_by_player())
    if predictions is not None and Path(predictions).exists():
        preds = pd.read_parquet(predictions)
        prices = prices.merge(
            preds[["game_id", "player_id", "p_anytime"]],
            on=["game_id", "player_id"], how="left")
        have = prices["p_anytime"].notna()
        prices.loc[have, "blend_probability"] = [
            blend_prob(p, m, bt, position=pos) for p, m, pos in
            zip(prices.loc[have, "p_anytime"], prices.loc[have, "median_implied"],
                prices.loc[have, "position"])]
        model_status = f"predictions merged from {predictions} " \
                       f"({int(have.sum())}/{len(prices)} priced rows)"
    else:
        prices["p_anytime"] = np.nan
        prices["blend_probability"] = np.nan
    summary["model_status"] = model_status
    summary["rb_revert"] = {
        "rule": "served blend_probability on RB rows equals the cross-book "
                "median exactly (AI Studio ruling, MOD-45-WRTE, section 6; "
                "frozen blend RB shard on 2025: -0.00476 [-0.00856, -0.00117], "
                "n=1,876)",
        "claim_basis": "UNCHANGED: the price-outlier claim above was graded on "
                       "the pre-revert blend; qualification does not involve "
                       "the blend, so the qualifying set is unchanged",
        "priced_rows_rb_reverted": int(((prices["position"] == "RB")
                                        & prices["blend_probability"].notna()).sum()),
    }

    prices["excluded_injury"] = prices["player_id"].isin(excluded_ids)
    qual = prices[(prices["gap"] >= CLAIM_GAP) & (prices["n_books"] >= MIN_BOOKS)
                  & (~prices["excluded_injury"])].copy()
    screened_out = prices[(prices["gap"] >= CLAIM_GAP)
                          & (prices["n_books"] >= MIN_BOOKS)
                          & (prices["excluded_injury"])]
    summary["qualifying_before_screen"] = int(len(qual) + len(screened_out))
    summary["excluded_qualifiers"] = screened_out[
        ["player", "team", "game_id"]].to_dict("records") if len(screened_out) else []
    summary["rows"] = int(len(qual))
    summary["status"] = "card emitted (shadow only)"
    qual = qual.sort_values(["game_id", "gap"], ascending=[True, False])
    _write_card(date_str, qual, summary)
    return summary


def _write_card(date_str: str, qual: pd.DataFrame, summary: dict) -> None:
    cols = ["player", "player_id", "team", "game_id", "best_book", "best_american",
            "best_ts", "best_implied", "median_implied", "gap", "n_books",
            "p_anytime", "blend_probability"]
    out = qual.reindex(columns=[c for c in cols if c in qual.columns or True])
    out.to_csv(CARDS_DIR / f"card_{date_str}.csv", index=False)
    (CARDS_DIR / f"card_{date_str}.json").write_text(json.dumps(summary, indent=2))


# --------------------------------------------------------------------------
# Grading
# --------------------------------------------------------------------------

def grade_card(card_csv: Path) -> dict:
    card = pd.read_csv(card_csv)
    date_str = card_csv.stem.replace("card_", "")
    season = int(date_str[:4])
    sched = pd.read_parquet(CACHE / "NFL" / "nflverse" / "schedules" / "schedules.parquet")
    day = sched[sched["gameday"] == date_str]
    result = {"card": str(card_csv), "rows": int(len(card)), "date": date_str}
    if not len(card):
        result["status"] = "empty card; nothing to grade"
        return result
    ps_path = CACHE / "NFL" / "nflverse" / "player_stats" / f"player_stats_{season}.parquet"
    ps = pd.read_parquet(ps_path)
    day_stats = ps[ps["game_id"].isin(set(day["game_id"]))]
    if not len(day_stats):
        result["status"] = ("pending: outcomes for this slate are not yet banked "
                            f"in {ps_path.name}")
        return result
    day_stats = day_stats.assign(
        anytime=((day_stats["rushing_tds"].fillna(0)
                  + day_stats["receiving_tds"].fillna(0)) >= 1).astype(int))
    outcomes = day_stats.groupby(["game_id", "player_id"])["anytime"].max()
    card["y"] = [outcomes.get((g, p), 0) for g, p in zip(card["game_id"], card["player_id"])]

    def ll(p, y):
        p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
        y = np.asarray(y, dtype=float)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

    result["hit_rate"] = float(card["y"].mean())
    result["logloss_market_median"] = ll(card["median_implied"], card["y"])
    if card["blend_probability"].notna().all():
        result["mean_blend_probability"] = float(card["blend_probability"].mean())
        result["logloss_blend"] = ll(card["blend_probability"], card["y"])
        result["paired_gain_vs_market"] = result["logloss_market_median"] - result["logloss_blend"]
    else:
        result["logloss_blend"] = None
        result["note"] = "blend probabilities were pending at card time; blend arm ungraded"

    # CLV: last tape quote per book before kickoff (gametime is ET).
    from zoneinfo import ZoneInfo
    kickoff = {}
    for r in day.itertuples(index=False):
        et = datetime.strptime(f"{r.gameday} {r.gametime}", "%Y-%m-%d %H:%M")
        kickoff[r.game_id] = et.replace(tzinfo=ZoneInfo("America/New_York")).timestamp()
    name_map = build_name_map()
    team_by_player = latest_team_by_player(season)
    closing = collect_prices(date_str, name_map, team_by_player,
                             kickoff_by_game=kickoff, closing=True, hours=24 * 14)
    if len(closing):
        m = card.merge(closing[["game_id", "player_id", "best_implied"]],
                       on=["game_id", "player_id"], how="inner",
                       suffixes=("", "_close"))
        if len(m):
            m["clv"] = m["best_implied_close"] - m["best_implied"]
            result["clv_rows"] = int(len(m))
            result["clv_mean_prob_points"] = float(m["clv"].mean())
            result["clv_positive_share"] = float((m["clv"] > 0).mean())
    result["status"] = "graded"
    out_path = card_csv.with_name(card_csv.stem + "_grade.json")
    out_path.write_text(json.dumps(result, indent=2))
    return result


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="MOD-45 price-outlier shadow card")
    ap.add_argument("--date", help="slate date YYYY-MM-DD")
    ap.add_argument("--season", type=int)
    ap.add_argument("--week", type=int)
    ap.add_argument("--predictions", type=Path, default=None,
                    help="frozen walk-forward predictions parquet "
                         "(game_id, player_id, p_anytime)")
    ap.add_argument("--grade", type=Path, default=None, help="card CSV to grade")
    args = ap.parse_args(argv)
    if args.grade:
        print(json.dumps(grade_card(args.grade), indent=2))
        return
    if not (args.date and args.season and args.week):
        ap.error("--date, --season and --week are required for a card run")
    print(json.dumps(run_card(args.date, args.season, args.week, args.predictions),
                     indent=2))


if __name__ == "__main__":
    main()
