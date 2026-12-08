"""OPS-102: BettingPros first-basket price witness (grading only, never features).

SCHEMA TRAP (OPS-101): in this series player_id/player/team/position are constant
per event; the candidate key is the `side` name string only. Event join is
(date, away, home); player join is a fail-closed normalized-name map.

Variant per verified book rules (book_rules): FanDuel -> first_pt (free throws
count), DraftKings -> first_fg, BetMGM -> first_fg. Consensus rows are
witness-only and are never graded here.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)
from ev import first_scorer_grader as G  # noqa: E402  (devig_n, normalize_player)

import stages as S  # noqa: E402

BOOK_VARIANT = {"FanDuel": "pt", "DraftKings": "fg", "BetMGM": "fg"}
TEAM_FIX = {"PHO": "PHX", "UTA": "UTAH", "WAS": "WSH", "NO": "NOP", "GS": "GSW",
            "SA": "SAS", "NY": "NYK"}


def load_bp(dates):
    frames = []
    for d in dates:
        for f in glob.glob(f"data/bp/first-basket/{d}.parquet"):
            frames.append(pd.read_parquet(f))
    if not frames:
        return pd.DataFrame()
    bp = pd.concat(frames, ignore_index=True)
    bp["away"] = bp.away.replace(TEAM_FIX)
    bp["home"] = bp.home.replace(TEAM_FIX)
    bp["side_key"] = bp.side.map(lambda x: G.normalize_player(str(x)))
    return bp


def project_onto_board(model_dist, board_keys, team_of_key):
    """model_dist: {player_key or 'bench_other:<team>': prob} over the model's set.
    Listed starters keep their prob; listed non-starters split their team's
    bench_other mass equally; returns (probs over board, coverage mass)."""
    listed_bench = {}
    probs = {}
    coverage = 0.0
    for k in board_keys:
        if k in model_dist:
            probs[k] = model_dist[k]
            coverage += model_dist[k]
    for k in board_keys:
        if k not in probs:
            t = team_of_key.get(k)
            listed_bench.setdefault(t, []).append(k)
    for t, ks in listed_bench.items():
        mass = model_dist.get(f"bench_other:{t}", 0.0)
        if ks and mass > 0:
            for k in ks:
                probs[k] = mass / len(ks)
            coverage += mass
    for k in board_keys:
        probs.setdefault(k, 0.0)
    return probs, coverage


def grade_bp(bp, model_dists, outcomes_by_game):
    """model_dists: {(game_id): {'pt': {key: p}, 'fg': {key: p}, 'meta': {...}}}
    outcomes_by_game: {game_id: {'pt': scorer_key, 'fg': scorer_key,
                                 'home': ab, 'away': ab, 'date': str,
                                 'team_of': {player_key: team_ab}}}
    Returns per (book, kind) rows + per-game detail."""
    detail = []
    for (date, away, home), ev in bp.groupby(["date", "away", "home"]):
        gid = None
        for g, meta in outcomes_by_game.items():
            if meta["date"] == str(date)[:10] and meta["home"] == home and meta["away"] == away:
                gid = g
                break
        if gid is None or gid not in model_dists:
            continue
        meta = outcomes_by_game[gid]
        for (book, kind), rows in ev.groupby(["book", "book_kind"]):
            if book not in BOOK_VARIANT or kind not in ("open", "book"):
                continue
            variant = BOOK_VARIANT[book]
            scorer = meta[variant]
            if scorer is None:
                continue
            board = rows.drop_duplicates("side_key")
            keys = list(board.side_key)
            if scorer not in keys or len(keys) < 8:
                continue
            odds = dict(zip(board.side_key, board.odds.astype(float)))
            implied = [G.implied_prob(odds[k]) for k in keys]
            fairs = G.devig_n(implied, "power")
            book_fair = dict(zip(keys, fairs))
            probs, coverage = project_onto_board(model_dists[gid][variant], keys,
                                                 meta["team_of"])
            tot = sum(probs.values())
            if tot <= 0:
                continue
            probs = {k: max(v / tot, 1e-4) for k, v in probs.items()}
            z = sum(probs.values())
            probs = {k: v / z for k, v in probs.items()}
            top = max(probs, key=probs.get)
            dec = G.american_to_decimal(odds[top])
            profit = (dec - 1.0) if top == scorer else -1.0
            detail.append({
                "game_id": gid, "date": str(date)[:10], "book": book, "kind": kind,
                "variant": variant, "n_board": len(keys), "coverage": coverage,
                "ll_model": G.log_loss(probs[scorer]),
                "ll_book": G.log_loss(book_fair[scorer]),
                "top": top, "scorer": scorer, "stake_profit": profit,
            })
    return pd.DataFrame(detail)


def summarize(detail):
    import math
    out = []
    for (book, kind), grp in detail.groupby(["book", "kind"]):
        diffs = grp.ll_book - grp.ll_model  # positive = model better
        ci = S and None
        from forks import cluster_ci
        c = cluster_ci(list(diffs), list(grp.date))
        out.append({"book": book, "kind": kind, "n": len(grp),
                    "ll_model": float(grp.ll_model.mean()),
                    "ll_book": float(grp.ll_book.mean()),
                    "gain_mean": c["mean"], "gain_ci_lo": c["ci_lo"],
                    "gain_ci_hi": c["ci_hi"],
                    "roi_top": float(grp.stake_profit.mean()),
                    "coverage": float(grp.coverage.mean())})
    return pd.DataFrame(out)
