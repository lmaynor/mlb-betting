"""OPS-188 grading panel: BestBook tape, FORWARD ONLY (PREREG).

No historical PPP price panel exists (BettingPros carries no PPP series;
verified by loading). This builder streams the local BestBook normalized
tape (live segment + rolled .gz segments), keeps market ==
player_power_play_points rows, and builds one row per
(player-game, side) with EVERY situation shard column stored (owner
grading directive, Dec 10 2026): line_rung, side, home_away,
pp_unit_proxy_tier, opponent_pk_tier, rest_days, game_total_env_band,
book_coverage_tier, position_group, snapshot_lead_time_band, price_band.
model_prob_band / edge_size_band are functions of the frozen predictions
and are added by grade.py, persisted in outputs/graded_panel.parquet.

Rules (PREREG): skins deduped to independent book families; latest
pre-puck-drop snapshot per (player, game, book, line, side); closest-to-
even two-sided line per player-game-book; two-side normalization de-vig
per book; modal panel line; relaxed multi-book rule — single_book_only
rows admitted and TIERED, never silently treated as consensus. Priced
players with toi_sec == 0 are VOID, flagged, excluded from settled n.
Name join (v2, Dec 11 2026, MOD-42..47 Neon fix program ITEM 1): every tape
name is resolved through the canonical player registry
(~/workspace/beezy/player-registry/, registry v1) — a static player-level
map built from pre-freeze masters. NO match is guessed: names the registry
cannot resolve (no entry, or same-name ambiguous with no DOB supplied) are
dropped and ledgered by reason; dictionary-handled matches are ledgered as
dictionary matches. If the registry artifact is missing, the resolver is
built in-memory from the passed skater master (same names, no aliases) so
synthetic tests still run — production builds use the artifact.
"""
import gzip
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

import config
from devig import power_devig_pair

REGISTRY_DIR = os.path.expanduser("~/workspace/beezy/player-registry")
REGISTRY_PATH = os.path.join(REGISTRY_DIR, "registry_v1.parquet")


def _load_registry(skater):
    """Registry resolver for the tape name join. Falls back to an in-memory
    registry built from the skater master when the artifact is absent."""
    import sys
    if REGISTRY_DIR not in sys.path:
        sys.path.insert(0, REGISTRY_DIR)
    from registry import Registry
    if os.path.exists(REGISTRY_PATH):
        return Registry.load(REGISTRY_PATH), "artifact"
    import pandas as pd
    df = (skater.drop_duplicates("player_id")
          [["player_id", "name", "position", "team_abbr"]]
          .rename(columns={"name": "canonical_name", "team_abbr": "team"}))
    df["league"] = "NHL"
    df["source_system"] = "nhl_master"
    df["source_id"] = df["player_id"].astype(str)
    df["registry_id"] = "NHL:nhl_master:" + df["source_id"]
    df["dob"] = None
    from registry import name_key as _nk
    df["name_key"] = df["canonical_name"].map(_nk)
    return Registry(df), "in_memory_skater_fallback"


def _norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "")
    s = re.sub(r"\b(jr|sr|ii|iii)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _ts_of(r):
    for k in ("ts_recv", "received_at", "ts", "timestamp", "time"):
        if r.get(k):
            return r[k]
    return None


def _american(r):
    if r.get("american") is not None:
        return float(r["american"])
    p = r.get("prob") or r.get("decimal")
    if r.get("decimal"):
        d = float(r["decimal"])
        return (d - 1) * 100 if d >= 2 else -100 / (d - 1)
    return np.nan


def iter_tape_rows(tape_dir):
    paths = [os.path.join(tape_dir, "bestbook_books.jsonl")]
    paths += sorted(os.path.join(tape_dir, f) for f in os.listdir(tape_dir)
                    if f.endswith(".gz"))
    for path in paths:
        if not os.path.exists(path):
            continue
        opener = gzip.open if path.endswith(".gz") else open
        with opener(path, "rt", errors="replace") as fh:
            for line in fh:
                if "power_play" not in line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("market") == config.BESTBOOK_MARKET:
                    yield r


def build_panel(tape_dir=None, skater=None, games=None, team=None,
                feat=None):
    """Returns (panel_df, ledger_dict). feat: OPS-188 causal features
    (features.build_player_features + team PP environment merged), used
    for the causal shard columns; rows before the tape window are fine.
    """
    tape_dir = os.path.expanduser(tape_dir or config.BESTBOOK_TAPE_DIR)
    registry, registry_source = _load_registry(skater)
    sk = skater.set_index(["player_id", "game_id"])
    games_idx = games.set_index("game_id")
    # team rest days from the games schedule
    team_dates = defaultdict(list)
    for _, g in games.iterrows():
        team_dates[int(g["home_id"])].append((g["date"], int(g["game_id"])))
        team_dates[int(g["away_id"])].append((g["date"], int(g["game_id"])))
    for k in team_dates:
        team_dates[k].sort()

    raw = []
    unmatched = 0
    total_ppp_rows = 0
    ledger_detail = Counter()
    for r in iter_tape_rows(tape_dir):
        total_ppp_rows += 1
        row, method, reason = registry.resolve("NHL", r.get("player", ""))
        if row is None:
            unmatched += 1
            ledger_detail[reason] += 1
            continue
        if method == "dictionary":
            ledger_detail["dictionary_matched_rows"] += 1
        raw.append((int(row.source_id), r))
    ledger = {"tape_ppp_rows": total_ppp_rows,
              "unmatched_or_ambiguous_rows": unmatched,
              "unmatched_rate": (unmatched / total_ppp_rows) if total_ppp_rows else 0.0,
              "registry_source": registry_source,
              "join_detail": dict(ledger_detail)}

    # resolve game: the player's game whose start_utc is the first puck
    # drop after the snapshot ts (within 36h); snapshot must be pre-drop.
    skater_by_player = {pid: g for pid, g in skater.groupby("player_id")}
    snaps = []
    for pid, r in raw:
        ts = _ts_of(r)
        if ts is None:
            continue
        ts = pd.Timestamp(ts)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        pg = skater_by_player.get(pid)
        if pg is None:
            continue
        cand_games = pg[(pg["date"] >= str((ts - pd.Timedelta(days=1)).date()))
                        & (pg["date"] <= str((ts + pd.Timedelta(days=2)).date()))]
        best = None
        for _, gr in cand_games.iterrows():
            gid = int(gr["game_id"])
            if gid not in games_idx.index:
                continue
            start = pd.Timestamp(games_idx.loc[gid, "start_utc"])
            if start.tzinfo is None:
                start = start.tz_localize("UTC")
            lead_h = (start - ts).total_seconds() / 3600.0
            if 0 <= lead_h <= 36 and (best is None or lead_h < best[0]):
                best = (lead_h, gid, gr, start)
        if best is None:
            continue
        lead_h, gid, gr, start = best
        side_raw = str(r.get("side", "")).lower()
        side = "over" if side_raw in ("over", "yes", "o") else (
            "under" if side_raw in ("under", "no", "u") else None)
        if side is None:
            continue
        book = config.SKIN_FAMILIES.get(str(r.get("book", "")).lower(),
                                         str(r.get("book", "")).lower())
        snaps.append({
            "player_id": pid, "game_id": gid, "book": book,
            "line": float(r["line"]), "side": side,
            "american": _american(r), "ts": ts, "lead_h": lead_h,
            "team_id": int(gr["team_id"]), "is_home": bool(gr["is_home"]),
            "date": gr["date"], "position": gr["position"],
            "actual_ppp": float(gr["power_play_points"] or 0),
            "actual_toi_sec": float(gr["toi_sec"] or 0),
            "played": bool(gr["played"]),
        })
    if not snaps:
        return pd.DataFrame(), ledger
    s = pd.DataFrame(snaps)
    # latest snapshot per (player, game, book, line, side)
    s = s.sort_values("ts").groupby(
        ["player_id", "game_id", "book", "line", "side"], as_index=False).last()

    # per player-game-book: two-sided closest-to-even line
    rows = []
    for (pid, gid, book), grp in s.groupby(["player_id", "game_id", "book"]):
        lines = sorted(set(grp["line"]))
        chosen = None
        for L in lines:
            o = grp[(grp["line"] == L) & (grp["side"] == "over")]
            u = grp[(grp["line"] == L) & (grp["side"] == "under")]
            if len(o) and len(u):
                ao, au = float(o["american"].iloc[0]), float(u["american"].iloc[0])
                score = abs(np.log(_dec(ao) / _dec(au)))
                if chosen is None or score < chosen[0]:
                    chosen = (score, L, o.iloc[0], u.iloc[0])
        if chosen is None:
            continue
        _, L, o, u = chosen
        po, pu = _imp(o["american"]), _imp(u["american"])
        tot = po + pu
        # ITEM 3 (Dec 11, 2026): power de-vig alongside the legacy
        # proportional pair. The tiered grader's witness is the power
        # de-vig (see devig.py); proportional columns are kept only so
        # old panels remain comparable.
        po_pow, pu_pow, _k = power_devig_pair(po, pu)
        rows.append({"player_id": pid, "game_id": gid, "book": book,
                     "line": L, "p_over_devig": po / tot, "p_under_devig": pu / tot,
                     "p_over_pow": po_pow, "p_under_pow": pu_pow,
                     "am_over": o["american"], "am_under": u["american"],
                     "lead_h": float(o["lead_h"]), "date": o["date"],
                     "team_id": o["team_id"], "is_home": o["is_home"],
                     "position": o["position"], "actual_ppp": o["actual_ppp"],
                     "actual_toi_sec": o["actual_toi_sec"], "played": o["played"]})
    if not rows:
        return pd.DataFrame(), ledger
    b = pd.DataFrame(rows)
    # modal line per player-game; cross-book median de-vig on that line
    out = []
    feat_idx = None
    if feat is not None and len(feat):
        feat_idx = feat.set_index(["player_id", "game_id"])
    for (pid, gid), grp in b.groupby(["player_id", "game_id"]):
        modal_line = grp["line"].mode().iloc[0]
        g = grp[grp["line"] == modal_line]
        n_books = g["book"].nunique()
        first = g.iloc[0]
        frow = None
        if feat_idx is not None and (pid, gid) in feat_idx.index:
            frow = feat_idx.loc[(pid, gid)]
            if isinstance(frow, pd.DataFrame):
                frow = frow.iloc[0]
        # rest days
        rest = np.nan
        td = team_dates.get(int(first["team_id"]), [])
        dates_only = [d for d, gg in td]
        if first["date"] in dates_only:
            i = dates_only.index(first["date"])
            if i > 0:
                rest = (pd.Timestamp(first["date"]) - pd.Timestamp(dates_only[i - 1])).days - 1
        lead = float(g["lead_h"].max())
        base = {
            "player_id": pid, "game_id": gid, "game_date": first["date"],
            "line": modal_line, "line_rung": modal_line,
            "n_books": int(n_books),
            "book_coverage_tier": "multi_book" if n_books >= 2 else "single_book_only",
            "p_mkt_over": float(g["p_over_devig"].median()),
            "p_mkt_under": float(g["p_under_devig"].median()),
            "p_mkt_over_pow": float(g["p_over_pow"].median()),
            "p_mkt_under_pow": float(g["p_under_pow"].median()),
            "home_away": "home" if first["is_home"] else "away",
            "position_group": "D" if first["position"] == "D" else "F",
            "rest_days": (0 if rest == 0 else 1 if rest == 1 else 2) if not np.isnan(rest) else 2,
            "snapshot_lead_time_band": "early" if lead > 6 else ("mid" if lead >= 1 else "close"),
            "actual_ppp": first["actual_ppp"],
            "void": bool((not first["played"]) or first["actual_toi_sec"] == 0),
            "pp_unit_proxy_tier": (frow["pp_unit_proxy_tier"] if frow is not None
                                   and "pp_unit_proxy_tier" in frow else "Low/None"),
            "opponent_pk_tier": (frow["opponent_pk_tier"] if frow is not None
                                 and "opponent_pk_tier" in frow else "avg"),
            "game_total_env_band": (frow["game_total_env_band"] if frow is not None
                                    and "game_total_env_band" in frow else "mid"),
        }
        for side, am_col, p_col, p_pow_col in (
                ("over", "am_over", "p_mkt_over", "p_mkt_over_pow"),
                ("under", "am_under", "p_mkt_under", "p_mkt_under_pow")):
            am_best = float(g[am_col].max()) if side == "over" else float(g[am_col].max())
            r2 = dict(base)
            r2["side"] = side
            r2["american"] = am_best
            r2["p_mkt"] = base[p_col]
            r2["p_mkt_pow"] = base[p_pow_col]
            r2["price_band"] = _price_band(am_best)
            r2["y"] = int(first["actual_ppp"] > modal_line) if side == "over" else int(
                first["actual_ppp"] < modal_line)
            out.append(r2)
    panel = pd.DataFrame(out)
    ledger["panel_player_games"] = int(panel.groupby(["player_id", "game_id"]).ngroups) \
        if len(panel) else 0
    ledger["panel_rows"] = int(len(panel))
    return panel, ledger


def _dec(am):
    am = float(am)
    return am / 100 + 1 if am > 0 else 100 / abs(am) + 1


def _imp(am):
    d = _dec(am)
    return 1.0 / d


def _price_band(am):
    am = float(am)
    if am < -150:
        return "<-150"
    if am <= -105:
        return "-150..-105"
    if am <= 175:
        return "+100..+175"
    return ">+175"
