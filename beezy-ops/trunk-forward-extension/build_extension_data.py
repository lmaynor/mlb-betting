#!/usr/bin/env python3
"""Build the 2026-27 extension frames (player_game + team_game) in the
DUCK-02 / ENGINE-01 conventions, from the box-master artifact bridged
the DUCK-02 way.

Spine: the box-master CSV (the existing box pipeline's own source; the
freshest copy on this VM is chosen among the known locations and the
choice is logged). Discipline, mirroring DUCK-02:
  * games bridged on (home abbr, away abbr, date within 1 day) and
    VALIDATED on final scores (master player-points sums must equal the
    truth finals for both teams); the master's dates are never trusted
    (they run one day behind the archive's for ~76% of games);
  * truth game set = WalrusQuant nba_games_2027 completed games
    (ESPN finals), cross-checked against games.parquet finals and the
    ESPN scoreboard linescores fetched by fetch_espn_q3.py;
  * players bridged by master UUID harvested from DUCK-02-era games
    (where pg's minutes_official/ast_official came from the master
    itself), then by normalized full name against the impact-priors
    name table, then synthetic ids (9,000,001+) recorded in
    synthetic_person_ids.json for genuinely new players;
  * any game that cannot be validated goes to the quarantine frame
    with its reason, never silently dropped or forced.

Possessions for team_game are the standard box formula
(FGA + 0.44*FTA - ORB + TOV), validated against games.parquet's
PBP-counted possessions on the overlap. On-floor PBP columns of
player_game (poss_on_floor etc.) are not derivable from box scores and
are banked as NaN; no trunk consumer reads them.

Outputs (work/): pg_ext.parquet, tg_ext.parquet,
quarantine_ext.parquet, person_bridge.parquet, bridge_report.json
"""
import json
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
B = Path("/home/hatch/workspace/beezy")
SEASON = "2026-27"
SYNTH_BASE = 9_000_001

MASTER_CANDIDATES = [
    B / "nba05-work/player_boxscores_master.csv",
    Path("/home/hatch/workspace/mod04d-data/player_boxscores_master.csv"),
    Path("/home/hatch/workspace/mod04b-data/NBA/player_boxscores_master.csv"),
    Path("/home/hatch/workspace/mod03-combo-work/player_boxscores_master.csv"),
    Path("/home/hatch/workspace/p4-work/data/player_boxscores_master.csv"),
    Path("/home/hatch/workspace/alt-rung-work/dl/player_boxscores_master.csv"),
]

ABBR_FIX = {"SA": "SAS", "NO": "NOP", "GS": "GSW", "NY": "NYK",
            "PHO": "PHX", "UTAH": "UTA", "WSH": "WAS"}
SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm_abbr(a: str) -> str:
    a = str(a).strip().upper()
    return ABBR_FIX.get(a, a)


def norm_name(full: str) -> str:
    s = unicodedata.normalize("NFKD", str(full)).encode("ascii", "ignore").decode()
    s = " ".join(s.lower().replace(".", "").replace("'", "").split())
    toks = [t for t in s.split() if t not in SUFFIX]
    return " ".join(toks)


def surname(full: str) -> str:
    toks = norm_name(full).split()
    return toks[-1] if toks else ""


def parse_minutes(x) -> float:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return 0.0
    s = str(x).strip()
    if ":" in s:
        mm, sec = s.split(":", 1)
        return (float(mm) * 60 + float(sec)) / 60.0
    return float(s)


def as_bool(s: pd.Series) -> pd.Series:
    if s.dtype == bool:
        return s
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "t", "yes"])


def game_sums(df: pd.DataFrame) -> pd.DataFrame:
    """Per master game: home/away abbrs, points sums, first date."""
    home = (df[df["is_home"]].drop_duplicates("game_id")
            .set_index("game_id")["team_abbr_n"])
    away = (df[~df["is_home"]].drop_duplicates("game_id")
            .set_index("game_id")["team_abbr_n"])
    sums = (df.assign(hp=df["points"].where(df["is_home"]),
                      ap=df["points"].where(~df["is_home"]))
            .groupby("game_id")
            .agg(home_pts=("hp", "sum"), away_pts=("ap", "sum"),
                 bx_date=("date", "first"),
                 season_type=("season_type", "first"))
            .reset_index())
    sums["home_abbr"] = sums["game_id"].map(home)
    sums["away_abbr"] = sums["game_id"].map(away)
    return sums


# ------------------------------------------------------------ master pick
def pick_master() -> Path:
    best, best_key = None, None
    for p in MASTER_CANDIDATES:
        if not p.exists():
            continue
        head = pd.read_csv(p, usecols=["season_year", "date"], low_memory=False)
        cur = head[head["season_year"] == 2026]
        key = (str(cur["date"].max()), len(cur))
        print(f"master candidate {p}: 2026 rows {len(cur)}, max date {key[0]}")
        if best_key is None or key > best_key:
            best, best_key = p, key
    print("master chosen:", best)
    return best


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    report = {}

    # ------------------------------------------------ truth games (WQ)
    wg = pd.read_parquet(B / "dataset-hunt/sportsleader/nba_games_2027.parquet")
    wg = wg[wg["completed"] == True].copy()  # noqa: E712
    wg["game_date"] = pd.to_datetime(wg["game_date"]).dt.normalize()
    truth = pd.DataFrame({
        "game_date": wg["game_date"],
        "home_abbr": wg["home_team_abbr"].map(norm_abbr),
        "away_abbr": wg["away_team_abbr"].map(norm_abbr),
        "final_home": wg["home_score"].astype(float),
        "final_away": wg["away_score"].astype(float),
        "espn_game_id": wg["game_id"].astype(int),
    })
    report["truth_games"] = len(truth)
    report["truth_max_date"] = str(truth["game_date"].max().date())

    # ------------------------------------------------ games.parquet join
    g = pd.read_parquet(B / "live-sniper-signals/nba/data/games.parquet")
    tri2id = (g.dropna(subset=["home_tricode", "home_team_id"])
              .drop_duplicates("home_tricode")
              .set_index("home_tricode")["home_team_id"].astype(int).to_dict())
    abbr2id = {norm_abbr(k): v for k, v in tri2id.items()}
    g27 = g[g["season"] == SEASON].copy()
    g27["game_date"] = pd.to_datetime(g27["game_date"]).dt.normalize()
    truth = truth.merge(
        g27[["game_id", "game_date", "home_tricode", "away_tricode",
             "final_home", "final_away", "home_possessions",
             "away_possessions", "n_periods"]].rename(columns={
                 "game_id": "gp_game_id", "final_home": "gp_final_home",
                 "final_away": "gp_final_away", "n_periods": "gp_n_periods"}),
        left_on=["game_date", "home_abbr", "away_abbr"],
        right_on=["game_date", "home_tricode", "away_tricode"],
        how="left").drop(columns=["home_tricode", "away_tricode"])
    both = truth.dropna(subset=["gp_game_id"])
    report["games_parquet_matched"] = len(both)
    report["games_parquet_final_mismatch"] = int(
        ((both["gp_final_home"] != both["final_home"])
         | (both["gp_final_away"] != both["final_away"])).sum())

    # ------------------------------------------------ ESPN Q3 join
    q3 = pd.read_parquet(WORK / "espn_q3.parquet")
    q3["game_date"] = pd.to_datetime(q3["game_date"]).dt.normalize()
    q3["home_abbr"] = q3["home_abbr"].map(norm_abbr)
    q3["away_abbr"] = q3["away_abbr"].map(norm_abbr)
    truth = truth.merge(
        q3[["game_date", "home_abbr", "away_abbr", "q3_home", "q3_away",
            "n_periods", "final_home", "final_away"]].rename(columns={
                "n_periods": "espn_n_periods", "final_home": "espn_final_home",
                "final_away": "espn_final_away"}),
        on=["game_date", "home_abbr", "away_abbr"], how="left")
    report["espn_matched"] = int(truth["q3_home"].notna().sum())
    em = truth.dropna(subset=["espn_final_home"])
    report["espn_final_mismatch"] = int(
        ((em["espn_final_home"] != em["final_home"])
         | (em["espn_final_away"] != em["final_away"])).sum())
    truth["n_periods"] = truth["espn_n_periods"].fillna(truth["gp_n_periods"])
    report["n_periods_missing"] = int(truth["n_periods"].isna().sum())

    # ------------------------------------------------ master load
    master_path = pick_master()
    report["master_path"] = str(master_path)
    mcols = ["game_id", "season_year", "season_type", "date", "team_abbr",
             "is_home", "player_id", "name", "position", "starter", "played",
             "points", "minutes", "field_goals_made", "field_goals_attempted",
             "two_points_made", "two_points_attempted", "three_points_made",
             "three_points_attempted", "free_throws_made",
             "free_throws_attempted", "rebounds", "rebounds_offensive",
             "rebounds_defensive", "assists", "steals", "blocks",
             "turnovers", "fouls"]
    m = pd.read_csv(master_path, usecols=mcols, low_memory=False)
    m["date"] = pd.to_datetime(m["date"]).dt.normalize()
    m["team_abbr_n"] = m["team_abbr"].map(norm_abbr)
    m["minutes_num"] = m["minutes"].map(parse_minutes)
    m["name_t"] = m["name"].astype(str).str.strip()
    for c in ["points", "assists"]:
        m[c] = m[c].astype(float)
    for c in ["is_home", "starter", "played"]:
        m[c] = as_bool(m[c])

    # --------------------------------------- harvest UUID -> person_id
    # From DUCK-02-era games: pg.minutes_official / ast_official were
    # taken from this master, so (game, team, minutes, ast, pts) is a
    # near-perfect key between a master row and its pg row.
    # Read the PRISTINE archive table: once extend_trunk.py has installed
    # an extension, the live file contains extension rows, and harvesting
    # or last-team lookups from it would feed the extension back into
    # itself (the Baba Miller collision self-perpetuated this way).
    backup_pg = HERE / "backup" / "player_game_repaired.parquet"
    pg = pd.read_parquet(backup_pg if backup_pg.exists()
                         else B / "refit-program/duck02/player_game_repaired.parquet")
    pg_cols = list(pg.columns)
    gall = pd.read_parquet(B / "live-sniper-signals/nba/data/games.parquet")
    gall["game_date"] = pd.to_datetime(gall["game_date"]).dt.normalize()
    gall = gall[gall["split"].isin(["train", "oos"])]
    id2tri = {v: norm_abbr(k) for k, v in tri2id.items()}
    pgd = pg.merge(gall[["game_id", "game_date"]], on="game_id", how="left")
    pgd = pgd[pgd["season"] != SEASON].copy()  # archive rows only
    pgd["tri"] = pgd["team_id"].map(id2tri)
    pgd["min_key"] = pgd["minutes_official"].round(6)
    pgd["ast_key"] = pgd["ast_official"].astype(float)
    pgd["pts_key"] = pgd["pts"].astype(float)

    m_old = m[(m["season_type"].isin(["Regular Season", "Playoffs"]))
              & (m["season_year"] <= 2025)].copy()
    gsum = game_sums(m_old)
    cand = gsum.merge(
        gall[["game_id", "game_date", "home_tricode", "away_tricode",
              "final_home_score", "final_away_score"]],
        left_on=["home_abbr", "away_abbr"],
        right_on=["home_tricode", "away_tricode"], how="inner",
        suffixes=("_bx", ""))
    cand = cand[(cand["home_pts"] == cand["final_home_score"])
                & (cand["away_pts"] == cand["final_away_score"])
                & ((cand["game_date"] - cand["bx_date"]).abs()
                   <= pd.Timedelta(days=1))]
    cand["dd"] = (cand["game_date"] - cand["bx_date"]).abs()
    cand = cand.sort_values("dd")
    cand = cand.drop_duplicates("game_id_bx", keep="first")
    cand = cand.drop_duplicates("game_id", keep="first")
    bx2our = dict(zip(cand["game_id_bx"], cand["game_id"]))
    report["harvest_games_bridged"] = len(bx2our)

    m_old["our_game"] = m_old["game_id"].map(bx2our)
    mo = m_old.dropna(subset=["our_game"]).copy()
    mo["min_key"] = mo["minutes_num"].round(6)
    mo["ast_key"] = mo["assists"].astype(float)
    mo["pts_key"] = mo["points"].astype(float)
    mo["tri"] = mo["team_abbr_n"]
    j = mo.merge(pgd[["game_id", "tri", "min_key", "ast_key", "pts_key",
                      "person_id", "player_name"]],
                 left_on=["our_game", "tri", "min_key", "ast_key", "pts_key"],
                 right_on=["game_id", "tri", "min_key", "ast_key", "pts_key"],
                 how="inner")
    j = j[j.apply(lambda r: surname(r["name_t"]) == surname(r["player_name"]),
                  axis=1)]
    uuid2person_sets = {}
    for uuid, pid in zip(j["player_id"], j["person_id"]):
        uuid2person_sets.setdefault(uuid, set()).add(int(pid))
    amb = {k: v for k, v in uuid2person_sets.items() if len(v) > 1}
    uuid2person = {k: next(iter(v)) for k, v in uuid2person_sets.items()
                   if len(v) == 1}
    report["uuid_harvest_unique"] = len(uuid2person)
    report["uuid_harvest_ambiguous"] = len(amb)

    # name fallback tables
    pri = pd.read_parquet(B / "live-sniper-signals/nba/data/player_impact_priors.parquet")
    pri_names = (pri.dropna(subset=["player_name"])
                 .groupby(pri["player_name"].map(norm_name))["player_id"]
                 .agg(lambda s: sorted(set(int(x) for x in s))).to_dict())
    last_team = (pgd.sort_values("game_date").groupby("person_id")["team_id"]
                 .last().to_dict())

    synth_path = HERE / "synthetic_person_ids.json"
    synth = json.loads(synth_path.read_text()) if synth_path.exists() else {}
    next_synth = max([SYNTH_BASE - 1] + [int(v) for v in synth.values()]) + 1

    def resolve_person(uuid, full_name, team_id):
        nonlocal next_synth
        if uuid in uuid2person:
            return uuid2person[uuid], "uuid_bridge"
        nn = norm_name(full_name)
        cands = pri_names.get(nn, [])
        if len(cands) == 1:
            return cands[0], "name_priors"
        if len(cands) > 1:
            on_team = [c for c in cands if last_team.get(c) == team_id]
            if len(on_team) == 1:
                return on_team[0], "name_priors_team"
        sn = surname(full_name)
        toks = nn.split()
        first = toks[0] if toks else ""
        cand2 = []
        for nrm, ids in pri_names.items():
            t2 = nrm.split()
            if t2 and t2[-1] == sn and t2[0][:1] == first[:1]:
                cand2.extend(ids)
        cand2 = sorted(set(cand2))
        # surname+initial is a weak key (Baba Miller vs Brandon Miller,
        # different teams, collided 2026-12-02): accept only when the
        # candidate's last archive team is this row's team, else treat
        # the player as new rather than merging two players' states.
        if len(cand2) == 1 and last_team.get(cand2[0]) == team_id:
            return cand2[0], "name_surname_initial"
        if nn in synth:
            return synth[nn], "synthetic_reuse"
        synth[nn] = next_synth
        next_synth += 1
        return synth[nn], "synthetic_new"

    # ------------------------------------------------ bridge 2026-27 games
    m27 = m[(m["season_year"] == 2026)
            & (m["season_type"] == "Regular Season")].copy()
    gs27 = game_sums(m27)
    cand = gs27.merge(truth, on=["home_abbr", "away_abbr"], how="inner")
    cand = cand[(cand["home_pts"] == cand["final_home"])
                & (cand["away_pts"] == cand["final_away"])
                & ((cand["game_date"] - cand["bx_date"]).abs()
                   <= pd.Timedelta(days=1))]
    cand["dd"] = (cand["game_date"] - cand["bx_date"]).abs()
    cand = cand.sort_values("dd")
    cand = cand.drop_duplicates("game_id", keep="first")       # master uuid
    cand = cand.drop_duplicates("espn_game_id", keep="first")  # truth game
    bx2truth = {row.game_id: row.espn_game_id for row in cand.itertuples()}
    truth_by_espn = truth.set_index("espn_game_id")
    report["games_bridged"] = len(bx2truth)
    report["truth_games_unbridged"] = len(truth) - len(bx2truth)
    report["master_games_unbridged"] = int(gs27["game_id"].nunique()
                                           - len(bx2truth))

    # synthetic NBA game ids for truth games not in games.parquet
    game_id_of = {}
    synth_game = {}
    sg_next = 926_000_001
    for espn_id, trow in truth_by_espn.iterrows():
        if pd.notna(trow["gp_game_id"]):
            game_id_of[int(espn_id)] = int(trow["gp_game_id"])
        else:
            game_id_of[int(espn_id)] = sg_next
            synth_game[int(espn_id)] = sg_next
            sg_next += 1
    report["synthetic_game_ids"] = len(synth_game)

    # ------------------------------------------------ build pg rows
    m27["espn_game_id"] = m27["game_id"].map(bx2truth)
    m27b = m27.dropna(subset=["espn_game_id"]).copy()
    m27b["espn_game_id"] = m27b["espn_game_id"].astype(int)
    m27b["game_id"] = m27b["espn_game_id"].map(game_id_of)
    m27b["team_id"] = m27b["team_abbr_n"].map(abbr2id)
    m27b = (m27b.sort_values(["played", "minutes_num"], ascending=False)
            .drop_duplicates(["game_id", "player_id"], keep="first"))
    report["master_rows_bridged"] = len(m27b)
    report["master_rows_played"] = int((m27b["played"] == True).sum())  # noqa: E712

    home_of = truth_by_espn["home_abbr"].to_dict()
    rows = []
    bridge_rows = []
    for r in m27b.itertuples(index=False):
        if not r.played:
            continue
        tid = int(r.team_id)
        is_home = home_of[r.espn_game_id] == r.team_abbr_n
        pid, rule = resolve_person(r.player_id, r.name_t, tid)
        bridge_rows.append({"master_player_uuid": r.player_id,
                            "person_id": pid, "rule": rule,
                            "name": r.name_t})
        trow = truth_by_espn.loc[r.espn_game_id]
        opp_abbr = trow["away_abbr"] if is_home else trow["home_abbr"]
        rows.append({
            "game_id": int(r.game_id), "season": SEASON,
            "season_type": "regular_season", "split": "holdout",
            "person_id": int(pid), "player_name": r.name_t,
            "team_id": tid, "opp_team_id": int(abbr2id[opp_abbr]),
            "is_home": bool(is_home), "started": bool(r.starter),
            "pts": float(r.points), "fgm2": float(r.two_points_made),
            "fga2": float(r.two_points_attempted),
            "fgm3": float(r.three_points_made),
            "fga3": float(r.three_points_attempted),
            "fgm": float(r.field_goals_made),
            "fga": float(r.field_goals_attempted),
            "ftm": float(r.free_throws_made),
            "fta": float(r.free_throws_attempted),
            "fta_nontech": float(r.free_throws_attempted),
            "oreb": float(r.rebounds_offensive),
            "dreb": float(r.rebounds_defensive),
            "reb": float(r.rebounds), "ast": float(r.assists),
            "stl": float(r.steals), "blk": float(r.blocks),
            "tov": float(r.turnovers), "pf": float(r.fouls),
            "seconds_on_floor": float(r.minutes_num) * 60.0,
            "minutes": float(r.minutes_num),
            "poss_on_floor": np.nan, "team_poss_on_floor": np.nan,
            "opp_poss_on_floor": np.nan, "team_pts_on_floor": np.nan,
            "opp_pts_on_floor": np.nan,
            "seconds_on_floor_orig": float(r.minutes_num) * 60.0,
            "game_scale_factor": 1.0, "repair_route": "EXT_box_master",
            "minutes_official": float(r.minutes_num),
            "ast_official": float(r.assists), "played_official": True,
            "box_match_rule": rule, "exposure_source": "official_box",
            "_source": "master",
        })
    pg_ext = pd.DataFrame(rows)
    synth_path.write_text(json.dumps(synth, indent=1, sort_keys=True))
    report["pg_rows"] = len(pg_ext)
    report["pg_games"] = int(pg_ext["game_id"].nunique())
    report["person_rules"] = (pd.Series([b["rule"] for b in bridge_rows])
                              .value_counts().to_dict())
    report["synthetic_persons_total"] = len(synth)
    pd.DataFrame(bridge_rows).drop_duplicates().to_parquet(
        WORK / "person_bridge.parquet", index=False)

    # team completeness gate: minutes sum per team-game
    nper = {game_id_of[e]: truth_by_espn.loc[e, "n_periods"]
            for e in truth_by_espn.index}
    mins = pg_ext.groupby(["game_id", "team_id"])["minutes_official"].sum()
    bad_games = {}
    for (gid, tid), tot in mins.items():
        want = 240.0 + 25.0 * (float(nper[gid]) - 4.0)
        if abs(tot - want) > 1.0:
            bad_games.setdefault(int(gid), []).append(
                (int(tid), float(tot), want))
    report["games_failing_minutes_gate"] = len(bad_games)

    # ------------------------------------- WalrusQuant fallback games
    # The box master is demonstrably partial for the games it did not
    # score-validate (points sums short of the finals, identically in
    # every copy on this VM). Those games, plus master games failing the
    # minutes gate, are banked from the RES-36 WalrusQuant logs instead,
    # still points-validated, against the independent ESPN scoreboard
    # finals. WQ minutes are whole minutes, so their minutes-gate band
    # widens to 7.0 while the points gate stays exact.
    wl_all = pd.read_parquet(
        B / "dataset-hunt/sportsleader/nba_player_game_logs_2027.parquet")
    banked_gids = set(int(g) for g in pg_ext["game_id"].unique())
    wq_target_espn = [e for e, g in game_id_of.items()
                      if g not in banked_gids or g in bad_games]
    wq_rows, wq_games = [], set()
    for espn_id in sorted(wq_target_espn):
        trow = truth_by_espn.loc[espn_id]
        gid = game_id_of[int(espn_id)]
        sub = wl_all[(wl_all["game_id"] == espn_id)
                     & (~wl_all["did_not_play"])]
        if sub.empty:
            continue
        hp = float(sub.loc[sub["is_home"], "points"].sum())
        ap = float(sub.loc[~sub["is_home"], "points"].sum())
        if not (hp == float(trow["espn_final_home"])
                and ap == float(trow["espn_final_away"])):
            continue
        home_id = int(abbr2id[trow["home_abbr"]])
        away_id = int(abbr2id[trow["away_abbr"]])
        for r in sub.itertuples(index=False):
            team_id = int(abbr2id[norm_abbr(r.team_abbr)])
            pid, rule = resolve_person(None, r.player_name, team_id)
            fgm, fga = float(r.fg_made), float(r.fg_att)
            fg3m, fg3a = float(r.fg3_made), float(r.fg3_att)
            mins = float(r.minutes)
            wq_rows.append({
                "game_id": gid, "date": trow["game_date"], "season": SEASON,
                "team_id": team_id,
                "opp_team_id": away_id if team_id == home_id else home_id,
                "is_home": bool(r.is_home), "person_id": pid,
                "player_name": str(r.player_name),
                "fgm": fgm, "fga": fga, "fgm2": fgm - fg3m,
                "fga2": fga - fg3a, "fgm3": fg3m, "fga3": fg3a,
                "ftm": float(r.ft_made), "fta": float(r.ft_att),
                "fta_nontech": float(r.ft_att),
                "oreb": float(r.off_rebounds),
                "dreb": float(r.def_rebounds),
                "reb": float(r.rebounds), "ast": float(r.assists),
                "stl": float(r.steals), "blk": float(r.blocks),
                "tov": float(r.turnovers), "pf": float(r.fouls),
                "pts": float(r.points),
                "seconds_on_floor": mins * 60.0, "minutes": mins,
                "poss_on_floor": np.nan, "team_poss_on_floor": np.nan,
                "opp_poss_on_floor": np.nan, "team_pts_on_floor": np.nan,
                "opp_pts_on_floor": np.nan,
                "seconds_on_floor_orig": mins * 60.0,
                "game_scale_factor": 1.0, "repair_route": "EXT_wq_fallback",
                "minutes_official": mins, "ast_official": float(r.assists),
                "played_official": True, "starter_official": bool(r.starter),
                "box_match_rule": rule, "exposure_source": "official_box",
                "_source": "wq",
            })
        wq_games.add(gid)
    if wq_rows:
        pg_ext = pg_ext[~pg_ext["game_id"].isin(
            [g for g in bad_games if g in wq_games])]
        pg_ext = pd.concat([pg_ext, pd.DataFrame(wq_rows)],
                           ignore_index=True)
        synth_path.write_text(json.dumps(synth, indent=1, sort_keys=True))
    report["wq_fallback_games"] = len(wq_games)
    report["wq_fallback_rows"] = len(wq_rows)
    # recompute the minutes gate with per-source bands and a player floor
    agg = (pg_ext.groupby(["game_id", "team_id"])
           .agg(tot=("minutes_official", "sum"),
                npl=("person_id", "count"),
                src=("_source", "first")).reset_index())
    bad_games = {}
    for r in agg.itertuples(index=False):
        want = 240.0 + 25.0 * (float(nper[int(r.game_id)]) - 4.0)
        band = 7.0 if r.src == "wq" else 1.0
        if abs(r.tot - want) > band or r.npl < 8:
            bad_games.setdefault(int(r.game_id), []).append(
                (int(r.team_id), float(r.tot), want))
    report["games_failing_minutes_gate"] = len(bad_games)

    # ------------------------------------------------ team_game rows
    tsum = (pg_ext.groupby(["game_id", "team_id"])
            .agg(pts=("pts", "sum"), n_players=("person_id", "count"),
                 fga=("fga", "sum"), fta=("fta", "sum"), oreb=("oreb", "sum"),
                 tov=("tov", "sum"), is_home=("is_home", "first"))
            .reset_index())
    tsum["poss"] = tsum["fga"] + 0.44 * tsum["fta"] - tsum["oreb"] + tsum["tov"]
    espn_of_game = {v: k for k, v in game_id_of.items()}
    tg_rows = []
    for r in tsum.itertuples(index=False):
        opp = tsum[(tsum["game_id"] == r.game_id)
                   & (tsum["team_id"] != r.team_id)].iloc[0]
        trow = truth_by_espn.loc[espn_of_game[r.game_id]]
        n_periods = int(trow["n_periods"])
        off_sec = 2880 + 300 * (n_periods - 4)
        q3_h, q3_a = float(trow["q3_home"]), float(trow["q3_away"])
        tg_rows.append({
            "game_id": int(r.game_id), "team_id": int(r.team_id),
            "is_home": bool(r.is_home), "season": SEASON,
            "season_type": "regular_season", "split": "holdout",
            "pts": float(r.pts), "n_players": int(r.n_players),
            "opp_pts": float(opp["pts"]), "poss": float(r.poss),
            "opp_poss": float(opp["poss"]),
            "q3_pts": q3_h if r.is_home else q3_a,
            "q3_opp_pts": q3_a if r.is_home else q3_h,
            "n_stints_straddling_q3": np.nan, "n_periods": n_periods,
            "official_seconds": off_sec,
            "game_date": trow["game_date"],
            "home_team_id": int(abbr2id[trow["home_abbr"]]),
            "final_check": float(trow["final_home"] if r.is_home
                                 else trow["final_away"]),
            "margin": float(r.pts - opp["pts"]),
            "q3_margin": (q3_h - q3_a) if r.is_home else (q3_a - q3_h),
            "game_total": float(r.pts + opp["pts"]),
            "poss48": float(r.poss) * 2880.0 / off_sec,
            "in_quarantine": False,
        })
    tg_ext = pd.DataFrame(tg_rows)

    # drop games failing the minutes gate -> quarantine
    if bad_games:
        pg_ext = pg_ext[~pg_ext["game_id"].isin(bad_games)]
        tg_ext = tg_ext[~tg_ext["game_id"].isin(bad_games)]
        report["pg_rows_after_gate"] = len(pg_ext)

    # formula poss validation vs games.parquet counted poss
    chk = tg_ext.merge(
        truth[["gp_game_id", "home_possessions", "away_possessions"]]
        .rename(columns={"gp_game_id": "game_id"}),
        on="game_id", how="inner")
    chk["counted"] = np.where(chk["is_home"], chk["home_possessions"],
                              chk["away_possessions"])
    if len(chk):
        report["poss_formula_vs_counted_mae"] = float(
            (chk["poss"] - chk["counted"]).abs().mean())
        report["poss_formula_vs_counted_max"] = float(
            (chk["poss"] - chk["counted"]).abs().max())
        report["poss_check_team_games"] = len(chk)

    # --------------------------------------- WalrusQuant cross-check
    wl = pd.read_parquet(B / "dataset-hunt/sportsleader/nba_player_game_logs_2027.parquet")
    pgk = pg_ext.copy()
    pgk["espn_game_id"] = pgk["game_id"].map(espn_of_game)
    pgk["nname"] = pgk["player_name"].map(norm_name)
    wl["nname"] = wl["player_name"].map(norm_name)
    cx = pgk.merge(wl[["game_id", "nname", "points", "rebounds", "assists",
                       "minutes"]],
                   left_on=["espn_game_id", "nname"],
                   right_on=["game_id", "nname"], how="inner",
                   suffixes=("", "_wq"))
    report["wq_crosscheck_rows"] = len(cx)
    if len(cx):
        report["wq_pts_agree"] = float((cx["pts"] == cx["points"]).mean())
        report["wq_reb_agree"] = float((cx["reb"] == cx["rebounds"]).mean())
        report["wq_ast_agree"] = float((cx["ast"] == cx["assists"]).mean())
        report["wq_min_within_1"] = float(
            ((cx["minutes_official"] - cx["minutes"]).abs() <= 1.0).mean())

    # ------------------------------------------------ quarantine frame
    quar = []
    banked_espn = {espn_of_game[int(g)]
                   for g in pg_ext["game_id"].unique()}
    for espn_id, trow in truth_by_espn.iterrows():
        if int(espn_id) not in banked_espn:
            quar.append({"game_id": game_id_of[int(espn_id)],
                         "game_date": trow["game_date"],
                         "home_abbr": trow["home_abbr"],
                         "away_abbr": trow["away_abbr"],
                         "reason": "no_score_validated_box_source"})
    date_of_game = {game_id_of[e]: truth_by_espn.loc[e, "game_date"]
                    for e in truth_by_espn.index}
    for gid, lst in bad_games.items():
        quar.append({"game_id": int(gid),
                     "game_date": date_of_game.get(int(gid)),
                     "home_abbr": None, "away_abbr": None,
                     "reason": f"team_minutes_gate_failed {lst}"})
    quar_df = pd.DataFrame(quar)
    report["quarantine_rows"] = len(quar_df)
    report["quarantine_games"] = int(quar_df["game_id"].nunique())

    # a (game, person) pair must be unique or the trunk joins break
    dupmask = pg_ext.duplicated(["game_id", "person_id"], keep=False)
    if dupmask.any():
        print(pg_ext.loc[dupmask, ["game_id", "person_id", "player_name",
                                   "team_id", "box_match_rule",
                                   "repair_route"]].to_string())
        raise AssertionError("duplicate (game_id, person_id) in ext rows")

    # align pg columns to the archive table and write
    pg_ext = pg_ext.reindex(columns=pg_cols)
    pg_ext.to_parquet(WORK / "pg_ext.parquet", index=False)
    tg_ext.to_parquet(WORK / "tg_ext.parquet", index=False)
    quar_df.to_parquet(WORK / "quarantine_ext.parquet", index=False)
    (WORK / "bridge_report.json").write_text(json.dumps(report, indent=1,
                                                        default=str))
    print(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
