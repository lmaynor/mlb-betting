#!/usr/bin/env python3
"""NBA player ID bridge: ESPN athlete id <-> NBA official person_id <-> BettingPros player_id.

Method (deterministic evidence only, no fuzzy matching):
  1. Bridge GAMES first. ESPN summary games (from the nba-pbp-2026-27 bank)
     are matched to trunk-extension games (tg_ext/pg_ext, NBA game ids) on
     home/away abbreviation + final scores, with the game date allowed to
     differ by at most 1 day (trunk convention: source dates are never
     trusted, scores are the validator). BettingPros events are matched to
     the same bridged games on scheduled date (+/- 1 day) + home/away.
  2. Within a bridged game, a player pair is EVIDENCE when the normalized
     name is unique on both sides of that game (for ESPN/NBA the scope is
     team + name; for BettingPros pairs the scope is name within the event,
     because the BP `team` column is the player's current team, not his
     game-date team, and is never used).
  3. A pair is ACCEPTED when it has >= 1 evidence game and neither id ever
     collects unique evidence for a different partner in any game.
     Conflicts go to the unresolved/ambiguous list with the reason. Nothing
     is resolved by fuzzy or league-wide name matching.
  4. Baseline audit: the historical name+date method (league-wide, same
     normalized name, same date) is replayed against the accepted bridge
     to measure how often it would have been ambiguous or wrong.

Name normalization classes are logged (counts + examples):
  suffix_stripped, diacritics_folded, punctuation_removed, hyphen_split,
  whitespace_case (baseline, applied to every name).

NBA person_id values >= 9,000,000 in pg_ext are trunk-extension SYNTHETIC
ids (genuinely new players with no official id yet), flagged as such.

Rerunnable: reads whatever ESPN raw files exist at run time.
Outputs in this folder: crosswalk.parquet/csv, nba_bp_pairs.csv,
unresolved.csv, game_bridge.csv, stats.json.
"""
import json
import os
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
B = Path("/home/hatch/workspace/beezy")
PBP = B / "nba-pbp-2026-27" / "raw"
TRUNK = B / "trunk-forward-extension" / "work"
BP_LIB = B / "bettingpros-library-v1"
os.environ.setdefault(
    "GOOGLE_APPLICATION_CREDENTIALS",
    str(Path.home() / ".config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"),
)

SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}
ABBR_FIX = {"SA": "SAS", "NO": "NOP", "GS": "GSW", "NY": "NYK",
            "PHO": "PHX", "UTAH": "UTA", "WSH": "WAS"}
NBA_TEAM_ABBR = {
    1610612737: "ATL", 1610612738: "BOS", 1610612751: "BKN", 1610612766: "CHA",
    1610612741: "CHI", 1610612739: "CLE", 1610612742: "DAL", 1610612743: "DEN",
    1610612765: "DET", 1610612744: "GSW", 1610612745: "HOU", 1610612754: "IND",
    1610612746: "LAC", 1610612747: "LAL", 1610612763: "MEM", 1610612748: "MIA",
    1610612749: "MIL", 1610612750: "MIN", 1610612740: "NOP", 1610612752: "NYK",
    1610612760: "OKC", 1610612753: "ORL", 1610612755: "PHI", 1610612756: "PHX",
    1610612757: "POR", 1610612758: "SAC", 1610612759: "SAS", 1610612761: "TOR",
    1610612762: "UTA", 1610612764: "WAS",
}

norm_classes = defaultdict(lambda: {"count": 0, "examples": []})


def _log_class(cls, raw, normed):
    c = norm_classes[cls]
    c["count"] += 1
    if len(c["examples"]) < 5 and raw != normed:
        c["examples"].append(f"{raw!r} -> {normed!r}")


def norm_name(full):
    raw = str(full)
    s = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode()
    if s != raw:
        _log_class("diacritics_folded", raw, s)
    s2 = s.replace("-", " ")
    if s2 != s:
        _log_class("hyphen_split", raw, s2)
    s = s2
    s2 = s.replace(".", "").replace("'", "").replace("’", "")
    if s2 != s:
        _log_class("punctuation_removed", raw, s2)
    s = s2
    s2 = " ".join(s.lower().split())
    if s2 != s:
        _log_class("whitespace_case", raw, s2)
    s = s2
    toks = s.split()
    kept = [t for t in toks if t not in SUFFIX]
    if len(kept) != len(toks):
        _log_class("suffix_stripped", raw, " ".join(kept))
    return " ".join(kept)


def norm_abbr(a):
    a = str(a).strip().upper()
    return ABBR_FIX.get(a, a)


# ---------------------------------------------------------------- ESPN side
def load_espn():
    games = {}          # espn_game_id -> dict
    players = []        # per game-player rows
    files = sorted(PBP.glob("*/*.json"))
    for f in files:
        d = json.loads(f.read_text())
        hdr = d.get("header", {})
        gid = str(hdr.get("id") or f.stem)
        comp = (hdr.get("competitions") or [{}])[0]
        teams = {}
        for c in comp.get("competitors", []):
            ab = norm_abbr(c.get("team", {}).get("abbreviation", ""))
            teams[c.get("homeAway")] = {"abbr": ab, "score": int(c.get("score") or 0)}
        if "home" not in teams or "away" not in teams:
            continue
        games[gid] = {
            "espn_game_id": gid, "bank_date": f.parent.name,
            "home_abbr": teams["home"]["abbr"], "away_abbr": teams["away"]["abbr"],
            "home_score": teams["home"]["score"], "away_score": teams["away"]["score"],
        }
        for tp in d.get("boxscore", {}).get("players", []):
            ab = norm_abbr(tp.get("team", {}).get("abbreviation", ""))
            for st in tp.get("statistics", []):
                labels = st.get("labels") or st.get("names") or []
                pts_i = labels.index("PTS") if "PTS" in labels else None
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    stats = a.get("stats") or []
                    players.append({
                        "espn_game_id": gid, "team_abbr": ab,
                        "espn_id": str(ath.get("id")),
                        "espn_name": ath.get("displayName", ""),
                        "pts": (float(stats[pts_i]) if pts_i is not None and len(stats) > pts_i and stats[pts_i] not in ("", "--") else None),
                    })
    return games, pd.DataFrame(players)


# ----------------------------------------------------------------- NBA side
def load_nba():
    tg = pd.read_parquet(TRUNK / "tg_ext.parquet")
    pg = pd.read_parquet(TRUNK / "pg_ext.parquet")
    games = {}
    for gid, g in tg.groupby("game_id"):
        home = g[g["is_home"]].iloc[0]
        away = g[~g["is_home"]].iloc[0]
        games[int(gid)] = {
            "nba_game_id": int(gid), "date": str(home["game_date"])[:10],
            "home_abbr": NBA_TEAM_ABBR[int(home["home_team_id"])],
            "away_abbr": NBA_TEAM_ABBR[int(away["team_id"])],
            "home_score": int(home["pts"]), "away_score": int(away["pts"]),
            "quarantine": bool(g["in_quarantine"].any()),
        }
    pg = pg.copy()
    pg["team_abbr"] = pg["team_id"].map(NBA_TEAM_ABBR)
    return games, pg


# ------------------------------------------------------------------ BP side
def load_bp(date_lo, date_hi):
    sys.path.insert(0, str(BP_LIB))
    from reader import load
    frames = []
    for mkt in ("points", "rebounds", "assists", "threes"):
        df = load(f"nba/props/{mkt}", date_lo, date_hi)
        frames.append(df[["date", "scheduled", "event_id", "away", "home",
                          "player_id", "player"]])
    bp = pd.concat(frames, ignore_index=True)
    bp = bp.drop_duplicates(["event_id", "player_id"])
    bp["sched_date"] = pd.to_datetime(bp["scheduled"]).dt.strftime("%Y-%m-%d")
    bp["home_abbr"] = bp["home"].map(norm_abbr)
    bp["away_abbr"] = bp["away"].map(norm_abbr)
    return bp


def main():
    stats = {}
    espn_games, espn_players = load_espn()
    nba_games, pg = load_nba()
    stats["espn_games_banked"] = len(espn_games)
    stats["espn_player_game_rows"] = len(espn_players)
    stats["espn_distinct_players"] = int(espn_players["espn_id"].nunique())
    stats["nba_games_in_trunk_ext"] = len(nba_games)
    stats["nba_distinct_players"] = int(pg["person_id"].nunique())

    # ---- game bridge: ESPN <-> NBA on abbrs + scores, date within 1 day
    nba_by_key = defaultdict(list)
    for g in nba_games.values():
        nba_by_key[(g["home_abbr"], g["away_abbr"], g["home_score"], g["away_score"])].append(g)
    game_rows, espn2nba = [], {}
    for eg in espn_games.values():
        cands = nba_by_key.get((eg["home_abbr"], eg["away_abbr"], eg["home_score"], eg["away_score"]), [])
        bank_d = pd.Timestamp(eg["bank_date"][:4] + "-" + eg["bank_date"][4:6] + "-" + eg["bank_date"][6:])
        cands = [c for c in cands if abs((pd.Timestamp(c["date"]) - bank_d).days) <= 1]
        row = dict(eg, nba_game_id=None, game_status="unmatched")
        if len(cands) == 1:
            row["nba_game_id"] = cands[0]["nba_game_id"]
            row["game_status"] = "bridged_score_validated"
            espn2nba[eg["espn_game_id"]] = cands[0]["nba_game_id"]
        elif len(cands) > 1:
            row["game_status"] = "ambiguous_multiple_score_matches"
        game_rows.append(row)
    stats["games_bridged_espn_nba"] = len(espn2nba)

    # ---- BP events -> bridged games
    dates = sorted(espn_games[g]["bank_date"] for g in espn_games)
    lo = (pd.Timestamp(dates[0][:4] + "-" + dates[0][4:6] + "-" + dates[0][6:]) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    hi = (pd.Timestamp(dates[-1][:4] + "-" + dates[-1][4:6] + "-" + dates[-1][6:]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    bp = load_bp(lo, hi)
    stats["bp_player_events_in_window"] = len(bp)
    stats["bp_distinct_players_in_window"] = int(bp["player_id"].nunique())
    game_by_ha = {}
    for r in game_rows:
        if r["nba_game_id"] is not None:
            gd = nba_games[r["nba_game_id"]]["date"]
            game_by_ha[(r["home_abbr"], r["away_abbr"], gd)] = r
    bp["espn_game_id"] = None
    for idx, r in bp.iterrows():
        for dd in (-1, 0, 1):
            d = (pd.Timestamp(r["sched_date"]) + pd.Timedelta(days=dd)).strftime("%Y-%m-%d")
            g = game_by_ha.get((r["home_abbr"], r["away_abbr"], d))
            if g is not None:
                bp.at[idx, "espn_game_id"] = g["espn_game_id"]
                break
    bp_in = bp[bp["espn_game_id"].notna()].copy()
    stats["bp_player_events_in_bridged_games"] = len(bp_in)
    stats["bp_distinct_players_in_bridged_games"] = int(bp_in["player_id"].nunique())
    for r in game_rows:
        ev = bp_in[bp_in["espn_game_id"] == r["espn_game_id"]]["event_id"].unique()
        r["bp_event_id"] = int(ev[0]) if len(ev) == 1 else None
    pd.DataFrame(game_rows).to_csv(HERE / "game_bridge.csv", index=False)

    # ---- per-game player lists
    espn_players["norm"] = espn_players["espn_name"].map(norm_name)
    pg = pg.copy()
    pg["norm"] = pg["player_name"].map(norm_name)
    pg["espn_game_id"] = pg["game_id"].map({v: k for k, v in espn2nba.items()})
    pg_in = pg[pg["espn_game_id"].notna()].copy()
    bp_in["norm"] = bp_in["player"].map(norm_name)
    stats["nba_player_rows_in_bridged_games"] = len(pg_in)
    stats["nba_distinct_players_in_bridged_games"] = int(pg_in["person_id"].nunique())

    # ---- evidence collection
    # pair evidence: (id_a, id_b) -> set of espn_game_ids, per pair type
    ev = {"espn_nba": defaultdict(set), "espn_bp": defaultdict(set), "nba_bp": defaultdict(set)}

    def collect(df_a, id_a, df_b, id_b, key, scoped_team):
        for gid, ga in df_a.groupby("espn_game_id"):
            gb = df_b[df_b["espn_game_id"] == gid]
            if gb.empty:
                continue
            if scoped_team:
                ka = ga.groupby(["team_abbr", "norm"])[id_a].apply(lambda s: set(s))
                kb = gb.groupby(["team_abbr", "norm"])[id_b].apply(lambda s: set(s))
            else:
                ka = ga.groupby("norm")[id_a].apply(lambda s: set(s))
                kb = gb.groupby("norm")[id_b].apply(lambda s: set(s))
            for k in ka.index:
                if k in kb.index and len(ka[k]) == 1 and len(kb[k]) == 1:
                    ev[key][(next(iter(ka[k])), next(iter(kb[k])))].add(gid)

    collect(espn_players, "espn_id", pg_in, "person_id", "espn_nba", True)
    collect(espn_players, "espn_id", bp_in, "player_id", "espn_bp", False)
    collect(pg_in, "person_id", bp_in, "player_id", "nba_bp", False)

    def accept(evmap):
        """Accepted pairs + conflict map. A pair is accepted iff neither side
        has unique evidence for any other partner."""
        partners_a, partners_b = defaultdict(set), defaultdict(set)
        for (a, b) in evmap:
            partners_a[a].add(b)
            partners_b[b].add(a)
        acc, conflicts = {}, {}
        for (a, b), gs in evmap.items():
            if len(partners_a[a]) == 1 and len(partners_b[b]) == 1:
                acc[(a, b)] = gs
            else:
                conflicts[(a, b)] = gs
        return acc, conflicts, partners_a, partners_b

    acc_en, conf_en, pa_en, pb_en = accept(ev["espn_nba"])
    acc_eb, conf_eb, pa_eb, pb_eb = accept(ev["espn_bp"])
    acc_nb, conf_nb, pa_nb, pb_nb = accept(ev["nba_bp"])

    # ---- names for display
    espn_name = espn_players.drop_duplicates("espn_id").set_index("espn_id")["espn_name"].to_dict()
    nba_name = pg.drop_duplicates("person_id").set_index("person_id")["player_name"].to_dict()
    bp_name = bp.drop_duplicates("player_id").set_index("player_id")["player"].to_dict()

    # ---- crosswalk keyed on espn_id
    en_by_espn = {a: b for (a, b) in acc_en}
    eb_by_espn = {a: b for (a, b) in acc_eb}
    rows = []
    for eid in sorted(espn_players["espn_id"].unique(), key=lambda x: int(x)):
        nid = en_by_espn.get(eid)
        bid = eb_by_espn.get(eid)
        etypes = []
        if nid is not None:
            etypes.append("espn_nba:same_game_team_name_unique")
        if bid is not None:
            etypes.append("espn_bp:same_game_name_unique")
        rows.append({
            "espn_id": int(eid), "nba_id": (int(nid) if nid is not None else None),
            "bp_id": (int(bid) if bid is not None else None),
            "display_name": espn_name.get(eid, ""),
            "nba_id_is_synthetic": (bool(nid is not None and int(nid) >= 9_000_000)),
            "evidence_type": ";".join(etypes) if etypes else "none",
            "espn_nba_games": (len(acc_en[(eid, nid)]) if nid is not None else 0),
            "espn_bp_games": (len(acc_eb[(eid, bid)]) if bid is not None else 0),
            "nba_bp_games": (len(acc_nb[(nid, bid)]) if (nid, bid) in acc_nb else 0),
        })
    cw = pd.DataFrame(rows)
    cw.to_parquet(HERE / "crosswalk.parquet", index=False)
    cw.to_csv(HERE / "crosswalk.csv", index=False)

    nb_rows = [{"nba_id": int(a), "bp_id": int(b), "nba_name": nba_name.get(a, ""),
                "bp_name": bp_name.get(b, ""), "games_of_evidence": len(gs),
                "evidence_type": "nba_bp:same_game_name_unique"}
               for (a, b), gs in sorted(acc_nb.items())]
    pd.DataFrame(nb_rows).to_csv(HERE / "nba_bp_pairs.csv", index=False)

    # ---- validation: points agreement on accepted ESPN-NBA pairs
    espn_pts = espn_players.set_index(["espn_game_id", "espn_id"])["pts"].to_dict()
    agree = tot = 0
    for (eid, nid), gs in acc_en.items():
        for g in gs:
            ep = espn_pts.get((g, eid))
            nr = pg_in[(pg_in["espn_game_id"] == g) & (pg_in["person_id"] == nid)]
            if ep is not None and len(nr) == 1 and pd.notna(nr.iloc[0]["pts"]):
                tot += 1
                if float(nr.iloc[0]["pts"]) == ep:
                    agree += 1
    stats["pts_check_pairs_games"] = tot
    stats["pts_agree"] = agree

    # ---- unresolved / ambiguous
    un = []
    espn_games_by_id = espn_players.groupby("espn_id")["espn_game_id"].nunique().to_dict()
    nba_games_by_id = pg_in.groupby("person_id")["espn_game_id"].nunique().to_dict()
    bp_games_by_id = bp_in.groupby("player_id")["espn_game_id"].nunique().to_dict()
    conf_en_espn = {a for (a, b) in conf_en}
    conf_en_nba = {b for (a, b) in conf_en}
    conf_eb_bp = {b for (a, b) in conf_eb}
    conf_nb_nba = {a for (a, b) in conf_nb}
    conf_nb_bp = {b for (a, b) in conf_nb}
    nba_ids_with_bp = {a for (a, b) in acc_nb}
    bp_ids_matched = {b for (a, b) in acc_nb} | set(eb_by_espn.values())

    def link_reason(has_link, in_conflict, in_any_evidence, n_games):
        if has_link:
            return None
        if in_conflict:
            return "name_collision_conflicting_evidence"
        if n_games == 0:
            return "no_same_game_overlap"
        if not in_any_evidence:
            return "name_not_matched_in_shared_games"
        return "name_collision_conflicting_evidence"

    for eid in espn_players["espn_id"].unique():
        miss_nba = eid not in en_by_espn
        miss_bp = eid not in eb_by_espn
        if not miss_nba and not miss_bp:
            continue
        reasons = []
        if miss_nba:
            reasons.append("nba:" + str(link_reason(False, eid in conf_en_espn,
                                                    eid in pa_en, espn_games_by_id.get(eid, 0))))
        if miss_bp:
            reasons.append("bp:" + str(link_reason(False, eid in conf_eb_bp and False,
                                                   eid in pa_eb, espn_games_by_id.get(eid, 0))))
        un.append({"source": "espn", "id": int(eid), "name": espn_name.get(eid, ""),
                   "missing_link": ("nba" if miss_nba else "") + ("+bp" if miss_bp else ""),
                   "reason": ";".join(reasons),
                   "detail": f"espn box-score rows in {espn_games_by_id.get(eid, 0)} bridged games; "
                             f"evidence partners espn_nba={sorted(str(x) for x in pa_en.get(eid, []))}, "
                             f"espn_bp={sorted(str(x) for x in pa_eb.get(eid, []))}"})
    for nid in pg_in["person_id"].unique():
        nid = int(nid)
        miss_espn = nid not in set(en_by_espn.values())
        miss_bp = nid not in nba_ids_with_bp
        if not miss_espn and not miss_bp:
            continue
        reasons = []
        if miss_espn:
            reasons.append("espn:" + str(link_reason(False, nid in conf_en_nba,
                                                     nid in pb_en, nba_games_by_id.get(nid, 0))))
        if miss_bp:
            reasons.append("bp:" + str(link_reason(False, nid in conf_nb_nba,
                                                   nid in pa_nb, nba_games_by_id.get(nid, 0))))
        un.append({"source": "nba", "id": nid, "name": nba_name.get(nid, ""),
                   "missing_link": ("espn" if miss_espn else "") + ("+bp" if miss_bp else ""),
                   "reason": ";".join(reasons),
                   "detail": f"rows in {nba_games_by_id.get(nid, 0)} bridged games; synthetic={nid >= 9_000_000}"})
    for bid in bp_in["player_id"].unique():
        bid = int(bid)
        if bid in bp_ids_matched:
            continue
        in_conf = bid in conf_eb_bp or bid in conf_nb_bp
        in_ev = bid in pb_eb or bid in pb_nb
        reason = ("name_collision_conflicting_evidence" if in_conf or in_ev
                  else "name_not_matched_in_shared_games")
        un.append({"source": "bettingpros", "id": bid, "name": bp_name.get(bid, ""),
                   "missing_link": "espn+nba", "reason": reason,
                   "detail": f"present in {bp_games_by_id.get(bid, 0)} bridged-game events"})
    pd.DataFrame(un).to_csv(HERE / "unresolved.csv", index=False)

    # ---- baseline audit: name+date league-wide (the historical method)
    def baseline(df_src, id_src, date_map_src, df_dst, id_dst):
        """For each source player-game, league-wide same-norm-name players on
        the same date in dst. Classify vs the accepted bridge."""
        dst_by_date_name = defaultdict(set)
        for _, r in df_dst.iterrows():
            dst_by_date_name[(r["date_key"], r["norm"])].add(r[id_dst])
        out = {"unique_agree": 0, "unique_wrong": 0, "ambiguous": 0, "none": 0, "no_bridge_verdict": 0}
        for _, r in df_src.iterrows():
            cands = dst_by_date_name.get((r["date_key"], r["norm"]), set())
            verdict = r["verdict"]
            if len(cands) == 0:
                out["none"] += 1
            elif len(cands) > 1:
                out["ambiguous"] += 1
            else:
                c = next(iter(cands))
                if verdict is None:
                    out["no_bridge_verdict"] += 1
                elif c == verdict:
                    out["unique_agree"] += 1
                else:
                    out["unique_wrong"] += 1
        return out

    espn_pg_rows = espn_players.copy()
    espn_pg_rows["date_key"] = espn_pg_rows["espn_game_id"].map(
        {g: nba_games[espn2nba[g]]["date"] for g in espn2nba})
    espn_pg_rows = espn_pg_rows[espn_pg_rows["date_key"].notna()]
    espn_pg_rows["verdict"] = espn_pg_rows["espn_id"].map(en_by_espn)
    nba_rows = pg_in.copy()
    nba_rows["date_key"] = nba_rows["espn_game_id"].map(
        {g: nba_games[espn2nba[g]]["date"] for g in espn2nba})
    stats["baseline_espn_to_nba_name_date"] = baseline(
        espn_pg_rows, "espn_id", None, nba_rows.rename(columns={"person_id": "person_id"}), "person_id")

    bp_rows = bp_in.copy()
    bp_rows["date_key"] = bp_rows["espn_game_id"].map(
        {g: nba_games[espn2nba[g]]["date"] for g in espn2nba})
    nb_by_bp = {b: a for (a, b) in acc_nb}
    eb_rev = {b: a for (a, b) in acc_eb}
    bp_rows["verdict"] = bp_rows["player_id"].map(nb_by_bp)
    stats["baseline_bp_to_nba_name_date"] = baseline(bp_rows, "player_id", None, nba_rows, "person_id")

    # ---- headline stats
    stats["crosswalk_rows"] = len(cw)
    stats["espn_with_nba"] = int(cw["nba_id"].notna().sum())
    stats["espn_with_bp"] = int(cw["bp_id"].notna().sum())
    stats["espn_with_both"] = int((cw["nba_id"].notna() & cw["bp_id"].notna()).sum())
    stats["espn_with_synthetic_nba"] = int(cw["nba_id_is_synthetic"].sum())
    stats["nba_bp_pairs_accepted"] = len(acc_nb)
    stats["conflict_pairs_espn_nba"] = len(conf_en)
    stats["conflict_pair_examples_espn_nba"] = [
        {"espn_id": a, "espn_name": espn_name.get(a, ""), "nba_id": int(b),
         "nba_name": nba_name.get(b, ""), "games": len(gs)}
        for (a, b), gs in conf_en.items()]
    stats["conflict_pairs_espn_bp"] = len(conf_eb)
    stats["conflict_pairs_nba_bp"] = len(conf_nb)
    stats["unresolved_rows"] = len(un)
    stats["norm_classes"] = {k: v for k, v in norm_classes.items()}
    stats["bp_window_loaded"] = [lo, hi]
    (HERE / "stats.json").write_text(json.dumps(stats, indent=1, default=str))
    print(json.dumps(stats, indent=1, default=str))


if __name__ == "__main__":
    main()
