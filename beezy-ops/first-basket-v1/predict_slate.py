"""OPS-102 bottom_up_v1 nightly arm banking (guarded).

For every DEC-08 priced game tonight whose T-30 snapshot has banked and whose
tip has not passed, compose the bottom_up_v1 distributions (both variants) and
bank one record per game under FirstScorer/model_arms/bottom_up_v1/{date}/.

Lineups at the T-30 decision point (digest spec):
  - confirmed starters from the game's ESPN summary when posted ("confirmed");
  - otherwise the team's most recent starters, adjusted by the latest banked
    official injury report, with scenario marginalization over uncertain
    starters using play probabilities fitted on historical injury-report data
    only (locked in the model spec). Replacements come from the team's recent
    rotation (recent starters first, then minutes).
Distributions are projected onto the grading book's listed set (grader D1)
with the DEC-09 floor-and-renormalize treatment. Prices are never features:
the listed set only defines the projection support.

Guard: plan mode by default; execute requires --execute AND
FIRST_BASKET_MODEL_ENABLED=1. Games already banked are skipped (idempotent),
so the runner can fire on a repeating intraday cadence across tip waves.
"""
from __future__ import annotations

import argparse
import io
import itertools
import json
import logging
import os
import pickle
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "first_basket_v1"))

import pandas as pd  # noqa: E402

from mlb_core import storage  # noqa: E402
from ev import first_scorer_grader as G  # noqa: E402
from first_basket_v1 import features as F  # noqa: E402
from first_basket_v1 import model as M  # noqa: E402

logger = logging.getLogger("predict_slate")
ENV_GATE = "FIRST_BASKET_MODEL_ENABLED"
ARM_PREFIX = "FirstScorer/model_arms/bottom_up_v1"
ET = ZoneInfo("America/New_York")
PLAY_RATE_FALLBACK = {"Available": 0.78, "Probable": 0.91, "Questionable": 0.51,
                      "Doubtful": 0.01, "Out": 0.0}


def et_today():
    return datetime.now(ET).date().isoformat()


def load_artifact():
    blob = storage.read_bytes(f"{ARM_PREFIX}/artifacts/artifact_latest.pkl")
    return pickle.loads(blob)


def latest_injury_statuses(date_iso):
    """{player_key: status} from the latest banked official report for date_iso
    at or before the 17:30 ET edition (the final pre-game update)."""
    prefix = f"NBA/injuries/official/{date_iso}/"
    keys = [k for k in storage.list_keys(prefix)
            if k.rsplit("/", 1)[-1].startswith("report_") and k.endswith(".csv")]
    if not keys:
        return {}
    def hour(k):
        try:
            return int(k.rsplit("report_", 1)[-1][:2])
        except ValueError:
            return -1
    pre = [k for k in keys if hour(k) <= 17] or keys
    key = max(pre, key=hour)
    df = pd.read_csv(io.BytesIO(storage.read_bytes(key)))
    out = {}
    for r in df.itertuples():
        out[F.norm(r.player)] = r.status
    return out


def last_game_starters(tables, team, before_date):
    pg = tables["pgame"]
    games = tables["games"]
    team_games = games[(games.game_date < before_date)
                       & ((games.home_team == team) | (games.away_team == team))]
    if team_games.empty:
        return [], []
    last = team_games.sort_values("game_date").iloc[-1]
    box = pg[pg.game_id == str(last.game_id)]
    starters = [r.player for r in box[(box.team == team) & (box.starter)].itertuples()]
    recent = pg[(pg.game_date >= (pd.Timestamp(before_date)
                                  - pd.Timedelta(days=21)).date().isoformat())
                & (pg.team == team)]
    minutes = (recent.groupby("player").minutes.mean().sort_values(ascending=False))
    pool = [p for p in minutes.index if p not in starters]
    started_recently = set(recent[recent.starter].player)
    pool.sort(key=lambda p: (p not in started_recently, -minutes.get(p, 0)))
    return starters, pool


def team_scenarios(starters, pool, statuses, play_rates):
    """[(five_names, weight)] for one team."""
    uncertain = []
    five = list(starters)
    for name in starters:
        st = statuses.get(F.norm(name))
        if st == "Out":
            uncertain.append((name, 0.0))
        elif st in ("Doubtful", "Questionable", "Probable"):
            uncertain.append((name, play_rates.get(st, PLAY_RATE_FALLBACK[st])))
    if not uncertain:
        return [(five, 1.0)]
    if len(uncertain) > 4:
        uncertain = uncertain[:4]
    repl_pool = [p for p in pool if statuses.get(F.norm(p)) != "Out"]
    scenarios = []
    for bits in itertools.product([0, 1], repeat=len(uncertain)):
        w = 1.0
        out_names = []
        for (name, p), b in zip(uncertain, bits):
            w *= p if b else (1 - p)
            if not b:
                out_names.append(name)
        if w < 0.01:
            continue
        five_s = [n for n in five if n not in out_names]
        for name in out_names:
            for cand in repl_pool:
                if cand not in five_s:
                    five_s.append(cand)
                    break
        if len(five_s) == 5:
            scenarios.append((five_s, w))
    if not scenarios:
        return [(five, 1.0)]
    z = sum(w for _, w in scenarios)
    return [(f, w / z) for f, w in scenarios]


def espn_confirmed_starters(date_iso, home_ab, away_ab):
    """Starters from the ESPN summary when posted pre-tip; else None."""
    import assemble_espn as AE
    board = AE.get_json(AE.SCOREBOARD, {"dates": date_iso.replace("-", "")},
                        cache_key=f"sb_live_{date_iso.replace('-', '')}.json")
    ids = [str(e.get("id")) for e in board.get("events", []) or []]
    for gid in ids:
        try:
            summary = AE.get_json(AE.SUMMARY, {"event": gid},
                                  cache_key=f"live_{gid}.json")
        except Exception:
            continue
        header = summary.get("header") or {}
        comps = (header.get("competitions") or [{}])[0]
        teams = {}
        for c in comps.get("competitors", []) or []:
            t = c.get("team") or {}
            teams[AE.ABBR.get(t.get("abbreviation"), t.get("abbreviation"))] = c.get("homeAway")
        if set(teams) != {home_ab, away_ab}:
            continue
        out = {}
        for group in (summary.get("boxscore") or {}).get("players", []) or []:
            ab = AE.ABBR.get((group.get("team") or {}).get("abbreviation"),
                             (group.get("team") or {}).get("abbreviation"))
            names = []
            for stats in group.get("statistics", []) or []:
                for entry in stats.get("athletes", []) or []:
                    if entry.get("starter"):
                        names.append((entry.get("athlete") or {}).get("displayName"))
            if len(names) == 5:
                out[ab] = names
        if len(out) == 2:
            return out
    return None


def zero_bank_reason(today, todays_all, todays, n_already_banked, n_tipped):
    """One-line, self-explaining reason for a run that banks nothing.

    Every zero-bank night must say WHY in the run log: no games on the slate,
    no priced board (with each game's drop reason and board sizes), or every
    priced game already banked / already tipped. A silent zero is a defect."""
    if not todays_all:
        return f"no banked events carry date_et={today} (upstream slate empty or not yet banked)"
    if not todays:
        parts = []
        for g in todays_all:
            parts.append("%s: %s board_sizes=%s" % (
                g["event_id"], g.get("drop_reason", "?"), g.get("board_sizes", {})))
        return ("0 priced games today; unpriced: " + "; ".join(parts))
    return ("0 new games to bank: %d priced today, %d already banked, %d already tipped"
            % (len(todays), n_already_banked, n_tipped))


def run(execute=False):
    today = et_today()
    games, funnel = G.assemble_games(storage, G.SPORT_NBA, snapshot_fallback=True)
    todays = [g for g in games if g.get("date_et") == today and "listed" in g]
    todays_all = [g for g in games if g.get("date_et") == today]
    logger.info("funnel %s; %d priced games today (%d via snapshot fallback)",
                funnel, len(todays),
                sum(1 for g in todays if g.get("snapshot_used") != "T-30"))
    for g in todays_all:
        if "listed" not in g:
            logger.info("unpriced today %s (%s @ %s): %s board_sizes=%s",
                        g["event_id"], g.get("away_team"), g.get("home_team"),
                        g.get("drop_reason", "?"), g.get("board_sizes", {}))
    banked_keys = set(storage.list_keys(f"{ARM_PREFIX}/{today}/"))
    now = datetime.now(timezone.utc)
    todo = []
    n_already_banked = 0
    n_tipped = 0
    for g in todays:
        if f"{ARM_PREFIX}/{today}/{g['event_id']}.json" in banked_keys:
            n_already_banked += 1
            continue
        try:
            tip = datetime.fromisoformat(g["commence_time"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if tip <= now:
            n_tipped += 1
            logger.info("%s already tipped; skipped (arm banks pre-tip only)",
                        g["event_id"])
            continue
        todo.append(g)
    if not todo:
        reason = zero_bank_reason(today, todays_all, todays, n_already_banked, n_tipped)
        logger.info("nothing to bank: %s", reason)
        return {"banked": 0, "zero_reason": reason}
    if not execute:
        logger.warning("PLAN mode: %d games would be banked", len(todo))
        return {"banked": 0, "planned": len(todo)}

    artifact = load_artifact()
    asm = artifact["assembler"]
    tables = artifact["tables"]
    spec = artifact["spec"]
    play_rates = spec.get("injury_play_rates", PLAY_RATE_FALLBACK)
    # ingest any games settled since the artifact's state was built
    state_through = artifact["state_through"]
    yesterday = (pd.Timestamp(today) - pd.Timedelta(days=1)).date().isoformat()
    if state_through < yesterday:
        import assemble_espn as AE
        AE.CACHE = os.path.join(HERE, ".work", "espn_cache")
        os.makedirs(AE.CACHE, exist_ok=True)
        cwd = os.getcwd()
        os.makedirs(os.path.join(HERE, ".work"), exist_ok=True)
        os.chdir(os.path.join(HERE, ".work"))
        try:
            AE.main((pd.Timestamp(state_through) + pd.Timedelta(days=1)).date().isoformat(),
                    (pd.Timestamp(today) - pd.Timedelta(days=1)).date().isoformat())
        finally:
            os.chdir(cwd)
        espn_dir = os.path.join(HERE, ".work", "data", "espn")
        if os.path.isdir(espn_dir) and os.listdir(espn_dir):
            extra = {k: pd.read_parquet(os.path.join(espn_dir, f"{k}.parquet"))
                     for k in ("games", "tips", "early", "earlyshot", "earlyposs",
                               "poss", "stints", "pgame")}
            extra["hmap"] = tables["hmap"]
            extra["outcomes"] = tables["outcomes"]
            added = asm.add_games(extra)
            artifact["tables"] = asm.tables
            tables = asm.tables
            logger.info("ingested %d new games into feature state", len(added))

    statuses = latest_injury_statuses(today)
    pg = tables["pgame"]
    latest_team = {}
    for r in pg.sort_values("game_date").itertuples():
        latest_team[F.norm(r.player)] = r.team
    n_banked = 0
    for g in todo:
        home_ab = G.NBA_TEAM_ABBREV.get(g["home_team"])
        away_ab = G.NBA_TEAM_ABBREV.get(g["away_team"])
        # the banked outcomes convention writes Utah as UTAH
        home_ab = "UTAH" if home_ab == "UTA" else home_ab
        away_ab = "UTAH" if away_ab == "UTA" else away_ab
        listed_keys = [G.player_key(G.SPORT_NBA, r["player"]) for r in g["listed"]]
        team_of_key = {}
        for k in listed_keys:
            t = latest_team.get(k)
            if t in (home_ab, away_ab):
                team_of_key[k] = t
        confirmed = espn_confirmed_starters(today, home_ab, away_ab)
        scen = {}
        if confirmed:
            lineup_status = "confirmed"
            scen = {home_ab: [(confirmed[home_ab], 1.0)],
                    away_ab: [(confirmed[away_ab], 1.0)]}
        else:
            lineup_status = "projected"
            for ab in (home_ab, away_ab):
                starters, pool = last_game_starters(tables, ab, today)
                scen[ab] = team_scenarios(starters, pool, statuses, play_rates)
        pairs = [(hs, hw, as_, aw) for hs, hw in scen[home_ab]
                 for as_, aw in scen[away_ab]]
        pairs.sort(key=lambda x: -(x[1] * x[3]))
        pairs = pairs[:64]
        z = sum(hw * aw for _, hw, _, aw in pairs)
        acc = {"first_fg": {}, "first_pt": {}}
        diag0 = None
        season = int(today[:4]) + 1 if int(today[5:7]) >= 10 else int(today[:4])
        for hs, hw, as_, aw in pairs:
            w = hw * aw / z
            grow, prows = asm.emit_live(g["event_id"], season, today, home_ab, away_ab,
                                        {home_ab: [(n, None) for n in hs],
                                         away_ab: [(n, None) for n in as_]})
            dists, diag = M.predict_game(artifact, grow, prows)
            if diag0 is None:
                diag0 = diag
            for v, key in (("fg", "first_fg"), ("pt", "first_pt")):
                proj = M.project_onto_listed(dists[v], listed_keys, team_of_key)
                for k, p in proj.items():
                    acc[key][k] = acc[key].get(k, 0.0) + w * p
        record = {
            "event_id": g["event_id"], "arm": "bottom_up_v1",
            "model_version": spec["model_version"],
            "config_hash": artifact["config_hash"],
            "trained_through": artifact["trained_through"],
            "banked_at": datetime.now(timezone.utc).isoformat(),
            "commence_time": g["commence_time"], "date_et": today,
            "home_team": g["home_team"], "away_team": g["away_team"],
            "grading_book": g.get("grading_book"),
            "decision_snapshot": g.get("snapshot_used", "T-30"),
            "variants": acc,
            "diagnostics": {"jumpers": diag0["jumpers"],
                            "p_tip_home": diag0["p_tip_home"],
                            "p_team_home": diag0["p_team_home"],
                            "lineup_status": lineup_status,
                            "scenario_count": len(pairs)},
        }
        key = f"{ARM_PREFIX}/{today}/{g['event_id']}.json"
        storage.write_bytes(json.dumps(record, default=str).encode(), key)
        n_banked += 1
        logger.info("banked %s (%s, %d scenarios)", g["event_id"],
                    lineup_status, len(pairs))
    return {"banked": n_banked}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    execute = bool(args.execute and os.environ.get(ENV_GATE) == "1")
    if args.execute and not execute:
        logger.warning("execute requested but %s != 1: PLAN mode", ENV_GATE)
    print(json.dumps(run(execute=execute), default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
