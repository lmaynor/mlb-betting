"""OPS-102 point-in-time feature pass (first_basket_v1).

One chronological pass over all games (playoffs ingest state but emit no rows;
regular-season games emit rows BEFORE their results are ingested). State carries
current-season counts plus decayed prior counts (factor LAM applied at season
boundaries), so every emitted feature is computable strictly before tip.

The Assembler class keeps its end state so the live runner can emit feature rows
for a proposed lineup (scenario marginalization) without any result ingestion:
emit_live() is a pure function of the state and the proposed starters.

Outputs (build):
  game_features.parquet  one row per regular-season game (tip + stage-2 inputs, labels)
  player_features.parquet one row per starter per game + one BENCH_OTHER row per team
"""
import math
import re
from collections import defaultdict, deque

import numpy as np
import pandas as pd

LAM = 0.8            # season-boundary decay on accumulated counts (dev-tuned knob)
M_EARLY = 75.0       # early-share shrink (early possessions)
M_FIRST = 35.0       # first-attempt share shrink (starts)
M_FG = 180.0         # FG% shrink (FGA)
M_FTR = 150.0        # FTr shrink (FGA)
M_FT = 100.0         # FT% shrink (FTA)
M_VOL = 300.0       # per-36 volume shrink (minutes)
M_TFB = 50.0         # direct team-first rate shrink (starts)
M_STINT = 20.0       # Q1 stint survival shrink (starts)
M_POSS = 400.0       # team possession-rate shrink (possessions)
M_OPEN = 35.0        # opening-possession conversion shrink (games)
M_CONCEDE = 70.0     # opponent concession shrink (games)
M_PAINT = 150.0      # paint FG% allowed shrink (paint attempts faced)
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
BUCKET = {"PG": "G", "SG": "G", "SF": "W", "PF": "W", "C": "B",
          "G": "G", "F": "W", "": None}


def norm(name):
    if not isinstance(name, str):
        return ""
    toks = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    return " ".join(t for t in toks if t not in SUFFIXES)


def shrunk(num, den, prior, m):
    return (num + m * prior) / (den + m) if den + m > 0 else prior


class PlayerState:
    __slots__ = ("starts", "early", "first_ev", "tfb_pt", "tfb_fg", "minutes",
                 "fga", "fgm", "fta", "ftm", "pts", "tov", "team_fga", "team_fta",
                 "paint_att", "paint_made", "stint_surv", "jumps_dec", "jumps_career",
                 "tips_won", "pos", "height", "team")

    def __init__(self):
        for k in self.__slots__:
            setattr(self, k, 0.0 if k not in ("pos", "team") else None)
        self.height = np.nan

    def decay(self):
        for k in ("starts", "early", "first_ev", "tfb_pt", "tfb_fg", "minutes",
                  "fga", "fgm", "fta", "ftm", "pts", "tov", "team_fga", "team_fta",
                  "paint_att", "paint_made", "stint_surv", "jumps_career", "tips_won"):
            setattr(self, k, getattr(self, k) * LAM)
        self.jumps_dec *= LAM


class TeamState:
    __slots__ = ("games", "poss", "spt", "sfg", "poss_faced", "spt_allowed",
                 "sfg_allowed", "first_poss_pt", "first_poss_fg", "first3_pt",
                 "bench_early", "team_early", "bench_tfb_pt", "bench_tfb_fg",
                 "conc_fg_G", "conc_fg_W", "conc_fg_B", "conc_poss",
                 "paint_att_against", "paint_made_against", "fga", "fta")

    def __init__(self):
        for k in self.__slots__:
            setattr(self, k, 0.0)

    def decay(self):
        for k in self.__slots__:
            setattr(self, k, getattr(self, k) * LAM)


class _Row:
    """Tiny attribute bag standing in for a box-score row tuple."""
    def __init__(self, player, pos):
        self.player = player
        self.pos = pos


def _recent_deque():
    return deque(maxlen=15)


class Assembler:
    def __init__(self, tables):
        self.tables = tables
        self.hmap = tables["hmap"]
        self.P = defaultdict(PlayerState)
        self.T = defaultdict(TeamState)
        self.recent_starters = defaultdict(_recent_deque)
        self.league = {"poss": 0.0, "spt": 0.0, "sfg": 0.0, "tfb_pt": 0.0,
                       "tfb_fg": 0.0, "early": 0.0, "conc_G": 0.0, "conc_W": 0.0,
                       "conc_B": 0.0, "conc_n": 0.0, "paint_att": 0.0,
                       "paint_made": 0.0, "stint": 0.0, "starts": 0.0}
        self.cur_season = None
        self._build_lookups()

    def _build_lookups(self):
        t = self.tables
        self.tip_by_game = {r.game_id: r for r in t["tips"].itertuples()}
        self.early_by = {}
        for r in t["early"].itertuples():
            self.early_by.setdefault((r.game_id, r.team), []).append(r)
        self.shot_by = {(r.game_id, r.team, r.seq): r for r in t["earlyshot"].itertuples()}
        self.poss_by = {(r.game_id, r.team): r for r in t["poss"].itertuples()}
        self.poss5_by = {}
        for r in t["earlyposs"].itertuples():
            self.poss5_by.setdefault((r.game_id, r.team), []).append(r)
        self.stint_by = {(r.game_id, r.player): r for r in t["stints"].itertuples()}
        self.pg_by_game = {str(gid): g for gid, g in t["pgame"].groupby("game_id")}
        self.out_by_game = {r.game_id: r for r in t["outcomes"].itertuples()}

    def __getstate__(self):
        # itertuples row objects are unpicklable; the lookups are rebuilt from
        # self.tables by add_games() before any post-load ingest. The durable
        # state is P / T / league / recent_starters / cur_season / tables.
        state = self.__dict__.copy()
        for k in ("tip_by_game", "early_by", "shot_by", "poss_by", "poss5_by",
                  "stint_by", "pg_by_game", "out_by_game"):
            state[k] = {}
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)

    # ---------------- emit (pure in state) ----------------
    def _pick_jumper(self, starters_ab):
        best, best_key = None, None
        for r in starters_ab:
            st = self.P[norm(r.player)]
            key = (st.jumps_dec, 1 if BUCKET.get(r.pos or "") == "B" else 0,
                   st.jumps_career)
            if best_key is None or key > best_key:
                best, best_key = r, key
        return best

    def _team_feats(self, ab, opp):
        T, league = self.T, self.league
        ts, os_ = T[ab], T[opp]
        lg_spt = league["spt"] / league["poss"] if league["poss"] else 0.492
        lg_sfg = league["sfg"] / league["poss"] if league["poss"] else 0.440
        off_pt = shrunk(ts.spt, ts.poss, lg_spt, M_POSS)
        off_fg = shrunk(ts.sfg, ts.poss, lg_sfg, M_POSS)
        def_pt = shrunk(os_.spt_allowed, os_.poss_faced, lg_spt, M_POSS)
        def_fg = shrunk(os_.sfg_allowed, os_.poss_faced, lg_sfg, M_POSS)
        s_pt = math.sqrt(max(off_pt * def_pt, 1e-6) / lg_spt) if lg_spt else off_pt
        s_fg = math.sqrt(max(off_fg * def_fg, 1e-6) / lg_sfg) if lg_sfg else off_fg
        return {
            "s_pt": min(max(s_pt, 0.05), 0.95), "s_fg": min(max(s_fg, 0.05), 0.95),
            "first_poss_pt": shrunk(ts.first_poss_pt, ts.games, lg_spt, M_OPEN),
            "first_poss_fg": shrunk(ts.first_poss_fg, ts.games, lg_sfg, M_OPEN),
            "team_ftr": shrunk(ts.fta, ts.fga, 0.26, M_FG),
        }

    def emit_game(self, gid, season, game_date, home_team, away_team, starters,
                  tip=None, outc=None):
        """starters: {team_abbrev: [_Row(player display name, pos), ...]}.
        Returns (game_row, player_rows). Labels are filled only when outc given."""
        P, T, league = self.P, self.T, self.league
        hj = self._pick_jumper(starters[home_team])
        aj = self._pick_jumper(starters[away_team])

        def eff(ab):
            num_ts = den_ts = num_tv = den_tv = 0.0
            for r in starters[ab]:
                st = P[norm(r.player)]
                if st.fga + st.fta <= 0:
                    continue
                w = st.fga + 0.44 * st.fta
                ts_pct = st.pts / (2 * (st.fga + 0.44 * st.fta)) if w > 0 else 0.55
                tv = st.tov / (st.fga + 0.44 * st.fta + st.tov) if w > 0 else 0.12
                num_ts += w * ts_pct; den_ts += w
                num_tv += w * tv; den_tv += w
            return (num_ts / den_ts if den_ts else 0.55,
                    num_tv / den_tv if den_tv else 0.12)

        tf_home = self._team_feats(home_team, away_team)
        tf_away = self._team_feats(away_team, home_team)
        eh, ea = eff(home_team), eff(away_team)
        grow = {
            "game_id": gid, "season": season, "game_date": game_date,
            "home_team": home_team, "away_team": away_team,
            "rule_home_jumper": norm(hj.player) if hj is not None else None,
            "rule_away_jumper": norm(aj.player) if aj is not None else None,
            "actual_home_jumper": norm(tip.home_jumper) if tip is not None else None,
            "actual_away_jumper": norm(tip.away_jumper) if tip is not None else None,
            "tip_winner_side": tip.winner_side if tip is not None else None,
            "home_s_pt": tf_home["s_pt"], "away_s_pt": tf_away["s_pt"],
            "home_s_fg": tf_home["s_fg"], "away_s_fg": tf_away["s_fg"],
            "home_first_poss_pt": tf_home["first_poss_pt"],
            "away_first_poss_pt": tf_away["first_poss_pt"],
            "home_first_poss_fg": tf_home["first_poss_fg"],
            "away_first_poss_fg": tf_away["first_poss_fg"],
            "home_team_ftr": tf_home["team_ftr"], "away_team_ftr": tf_away["team_ftr"],
            "home_eff_ts": eh[0], "away_eff_ts": ea[0],
            "home_eff_tov": eh[1], "away_eff_tov": ea[1],
            "label_team_first_pt": None, "label_team_first_fg": None,
            "label_game_first_pt": None, "label_game_first_fg": None,
        }
        if outc is not None:
            grow["label_team_first_pt"] = ("home" if outc.first_point_team == home_team
                                           else "away" if outc.first_point_team == away_team else None)
            grow["label_team_first_fg"] = ("home" if outc.first_fg_team == home_team
                                           else "away" if outc.first_fg_team == away_team else None)
            grow["label_game_first_pt"] = norm(outc.first_point_player)
            grow["label_game_first_fg"] = norm(outc.first_fg_player)

        lg_conv_pt = (league["tfb_pt"] / league["early"]) if league["early"] else 0.2
        lg_conv_fg = (league["tfb_fg"] / league["early"]) if league["early"] else 0.2
        lg_paint = league["paint_made"] / league["paint_att"] if league["paint_att"] else 0.55
        lg_stint = league["stint"] / league["starts"] if league["starts"] else 0.8
        player_rows = []
        for ab, opp in ((home_team, away_team), (away_team, home_team)):
            os_ = T[opp]
            paint_allowed = shrunk(os_.paint_made_against, os_.paint_att_against,
                                   lg_paint, M_PAINT)
            paint_z = (paint_allowed - lg_paint) / 0.05
            jumper_key = norm((hj if ab == home_team else aj).player)
            recent = self.recent_starters[ab]
            for r in starters[ab]:
                pk = norm(r.player)
                st = P[pk]
                usage = ((st.fga + 0.44 * st.fta) / (st.team_fga + 0.44 * st.team_fta)
                         if st.team_fga + st.team_fta > 0 else 0.2)
                early_share = shrunk(st.early, 5.0 * st.starts, usage, M_EARLY)
                first_share = shrunk(st.first_ev, st.starts, early_share, M_FIRST)
                pos_b = BUCKET.get(r.pos or "")
                pos_prior_fg = {"G": 0.44, "W": 0.46, "B": 0.55}.get(pos_b, 0.46)
                fg_pct = shrunk(st.fgm, st.fga, pos_prior_fg, M_FG)
                ftr = shrunk(st.fta, st.fga, 0.28, M_FTR)
                ft_pct = shrunk(st.ftm, st.fta, 0.78, M_FT)
                fga36 = shrunk(st.fga * 36.0, st.minutes, 12.0, M_VOL)
                pts36 = shrunk(st.pts * 36.0, st.minutes, 14.0, M_VOL)
                tfb_pt = shrunk(st.tfb_pt, st.starts, early_share * lg_conv_pt, M_TFB)
                tfb_fg = shrunk(st.tfb_fg, st.starts, early_share * lg_conv_fg, M_TFB)
                paint_share = shrunk(st.paint_att, max(st.early, 1.0), 0.37, 30.0)
                conc_b = {"G": os_.conc_fg_G, "W": os_.conc_fg_W,
                          "B": os_.conc_fg_B}.get(pos_b, 0.0)
                lg_b = {"G": league["conc_G"], "W": league["conc_W"],
                        "B": league["conc_B"]}.get(pos_b, 0.0)
                lg_b_rate = lg_b / league["conc_n"] if league["conc_n"] else 0.33
                conc_rate = shrunk(conc_b, os_.conc_poss, lg_b_rate, M_CONCEDE)
                spot = 0.0
                if len(recent) >= 10:
                    spot = 1.0 if sum(1 for s in recent if pk in s) / len(recent) < 0.25 else 0.0
                player_rows.append({
                    "game_id": gid, "season": season, "game_date": game_date,
                    "team": ab, "opp": opp, "player": pk, "is_bench": 0,
                    "pos_bucket": pos_b, "height_in": self.hmap.get(pk, np.nan),
                    "jumps_dec": st.jumps_dec, "jumps_career": st.jumps_career,
                    "log_early_share": math.log(max(early_share, 1e-4)),
                    "log_first_share": math.log(max(first_share, 1e-4)),
                    "log_fg_pct": math.log(max(fg_pct, 1e-3)),
                    "log_ftr": math.log(max(ftr, 1e-3)),
                    "log_ft_pct": math.log(max(ft_pct, 1e-3)),
                    "log_fga36": math.log(max(fga36, 0.5)),
                    "log_pts36": math.log(max(pts36, 0.5)),
                    "log_tfb_pt": math.log(max(tfb_pt, 1e-4)),
                    "log_tfb_fg": math.log(max(tfb_fg, 1e-4)),
                    "stint_rate": shrunk(st.stint_surv, st.starts, lg_stint, M_STINT),
                    "log_conc": math.log(max(conc_rate, 1e-4)) - math.log(max(lg_b_rate, 1e-4)),
                    "paint_x": paint_share * paint_z,
                    "is_jumper": 1.0 if pk == jumper_key else 0.0,
                    "is_spot": spot,
                    "label_team_first_pt": int(outc is not None and norm(
                        outc.first_team_point_home_player if ab == home_team
                        else outc.first_team_point_away_player) == pk),
                    "label_team_first_fg": int(outc is not None and norm(
                        outc.first_team_fg_home_player if ab == home_team
                        else outc.first_team_fg_away_player) == pk),
                })
            ts = T[ab]
            bench_share = shrunk(ts.bench_early, max(ts.team_early, 1.0), 0.04, 50.0)
            player_rows.append({
                "game_id": gid, "season": season, "game_date": game_date,
                "team": ab, "opp": opp, "player": "bench_other", "is_bench": 1,
                "pos_bucket": None, "height_in": np.nan, "jumps_dec": 0.0,
                "jumps_career": 0.0,
                "log_early_share": math.log(max(bench_share, 1e-4)),
                "log_first_share": math.log(max(bench_share, 1e-4)),
                "log_fg_pct": 0.0, "log_ftr": 0.0, "log_ft_pct": 0.0,
                "log_fga36": 0.0, "log_pts36": 0.0,
                "log_tfb_pt": math.log(max(shrunk(ts.bench_tfb_pt, ts.games, 0.01, M_TFB), 1e-4)),
                "log_tfb_fg": math.log(max(shrunk(ts.bench_tfb_fg, ts.games, 0.01, M_TFB), 1e-4)),
                "stint_rate": 0.0, "log_conc": 0.0, "paint_x": 0.0,
                "is_jumper": 0.0, "is_spot": 0.0,
                "label_team_first_pt": int(outc is not None and norm(
                    outc.first_team_point_home_player if ab == home_team
                    else outc.first_team_point_away_player) not in
                    {norm(r.player) for r in starters[ab]}),
                "label_team_first_fg": int(outc is not None and norm(
                    outc.first_team_fg_home_player if ab == home_team
                    else outc.first_team_fg_away_player) not in
                    {norm(r.player) for r in starters[ab]}),
            })
        return grow, player_rows

    # ---------------- ingest ----------------
    def _maybe_decay(self, season):
        if self.cur_season is None:
            self.cur_season = season
        elif season != self.cur_season:
            for st in self.P.values():
                st.decay()
            for st in self.T.values():
                st.decay()
            for k in self.league:
                self.league[k] *= LAM
            self.cur_season = season

    def ingest_game(self, g, box, starters):
        P, T, league = self.P, self.T, self.league
        gid = str(g.game_id)
        tip = self.tip_by_game.get(gid)
        outc = self.out_by_game.get(gid)
        for ab in (g.home_team, g.away_team):
            opp = g.away_team if ab == g.home_team else g.home_team
            ts, os_ = T[ab], T[opp]
            pv = self.poss_by.get((gid, ab))
            if pv is not None:
                ts.poss += pv.poss; ts.spt += pv.spt; ts.sfg += pv.sfg
                ts.games += 1
                ts.first_poss_pt += float(pv.first_poss_scored) if pd.notna(pv.first_poss_scored) else 0.0
                os_.poss_faced += pv.poss; os_.spt_allowed += pv.spt; os_.sfg_allowed += pv.sfg
                league["poss"] += pv.poss; league["spt"] += pv.spt; league["sfg"] += pv.sfg
            ts.fga += float(box.loc[box.team == ab, "fga"].sum())
            ts.fta += float(box.loc[box.team == ab, "fta"].sum())
            evs = self.early_by.get((gid, ab), [])
            starter_keys = {norm(r.player) for r in starters[ab]}
            for e in evs:
                pk = norm(e.player)
                st = P[pk]
                ts.team_early += 1
                league["early"] += 1
                if pk in starter_keys:
                    st.early += 1
                    if e.seq == 1:
                        st.first_ev += 1
                    sr = self.shot_by.get((gid, ab, e.seq))
                    if sr is not None and e.kind == "fga":
                        st.paint_att += 1 if sr.paint else 0
                        st.paint_made += 1 if (sr.paint and sr.made) else 0
                        os_.paint_att_against += 1 if sr.paint else 0
                        os_.paint_made_against += 1 if (sr.paint and sr.made) else 0
                        league["paint_att"] += 1 if sr.paint else 0
                        league["paint_made"] += 1 if (sr.paint and sr.made) else 0
                else:
                    ts.bench_early += 1
            for pr in self.poss5_by.get((gid, ab), []):
                os_.conc_poss += 1
                if pr.fg_scorer is not None and isinstance(pr.fg_scorer, str):
                    b = pr.fg_bucket
                    if b in ("G", "W", "B"):
                        setattr(os_, f"conc_fg_{b}", getattr(os_, f"conc_fg_{b}") + 1)
                        league[f"conc_{b}"] += 1
                        league["conc_n"] += 1
            if outc is not None:
                for variant, col in (("pt", "first_team_point"), ("fg", "first_team_fg")):
                    scorer = norm(getattr(outc, f"{col}_home_player") if ab == g.home_team
                                  else getattr(outc, f"{col}_away_player"))
                    if scorer in starter_keys:
                        P[scorer].__setattr__(f"tfb_{variant}",
                                              getattr(P[scorer], f"tfb_{variant}") + 1)
                        league[f"tfb_{variant}"] += 1
                    elif scorer:
                        ts.__setattr__(f"bench_tfb_{variant}",
                                       getattr(ts, f"bench_tfb_{variant}") + 1)
                        league[f"tfb_{variant}"] += 1
            self.recent_starters[ab].append(starter_keys)
            for r in box[box.team == ab].itertuples():
                st = P[norm(r.player)]
                st.team = ab
                st.pos = r.pos
                st.height = self.hmap.get(norm(r.player), np.nan)
                if not r.dnp:
                    st.minutes += float(r.minutes or 0); st.fga += float(r.fga)
                    st.fgm += float(r.fgm); st.fta += float(r.fta); st.ftm += float(r.ftm)
                    st.pts += float(r.pts); st.tov += float(r.tov)
                    ts_game_fga = float(box.loc[box.team == ab, "fga"].sum())
                    ts_game_fta = float(box.loc[box.team == ab, "fta"].sum())
                    st.team_fga += ts_game_fga; st.team_fta += ts_game_fta
                if r.starter:
                    st.starts += 1
                    srow = self.stint_by.get((gid, r.player))
                    if srow is not None:
                        st.stint_surv += float(srow.survival6)
                        league["stint"] += float(srow.survival6)
                        league["starts"] += 1
        if tip is not None and tip.winner_side in ("home", "away"):
            for side, ab in (("home", g.home_team), ("away", g.away_team)):
                jk = norm(tip.home_jumper) if side == "home" else norm(tip.away_jumper)
                st = P[jk]
                st.jumps_dec = st.jumps_dec * 0.95 + 1.0
                st.jumps_career += 1
                if tip.winner_side == side:
                    st.tips_won += 1

    # ---------------- full pass ----------------
    def run(self):
        games = self.tables["games"].sort_values(["game_date", "game_id"],
                                                 kind="mergesort")
        game_rows, player_rows = [], []
        for g in games.itertuples():
            gid = str(g.game_id)
            self._maybe_decay(g.season)
            box = self.pg_by_game.get(gid)
            if box is None:
                continue
            starters = {}
            for ab in (g.home_team, g.away_team):
                rows = box[(box.team == ab) & (box.starter)]
                starters[ab] = [_Row(r.player, r.pos) for r in rows.itertuples()]
            if g.season_type == 2:
                grow, prows = self.emit_game(
                    gid, g.season, g.game_date, g.home_team, g.away_team, starters,
                    tip=self.tip_by_game.get(gid), outc=self.out_by_game.get(gid))
                game_rows.append(grow)
                player_rows.extend(prows)
            self.ingest_game(g, box, starters)
        return pd.DataFrame(game_rows), pd.DataFrame(player_rows)

    def add_games(self, extra):
        """Merge extra tables (ESPN backfill) and ingest their games into state,
        in chronological order. Returns the list of newly ingested game ids.
        Existing games are never re-ingested (mirror bank wins collisions)."""
        merged = merge_tables(self.tables, extra)
        old_ids = set(self.tables["games"].game_id.astype(str))
        self.tables = merged
        t = merged
        self._build_lookups()
        new_games = t["games"][~t["games"].game_id.astype(str).isin(old_ids)]
        done = []
        for g in new_games.sort_values(["game_date", "game_id"],
                                       kind="mergesort").itertuples():
            gid = str(g.game_id)
            self._maybe_decay(g.season)
            box = self.pg_by_game.get(gid)
            if box is None:
                continue
            starters = {}
            for ab in (g.home_team, g.away_team):
                rows = box[(box.team == ab) & (box.starter)]
                starters[ab] = [_Row(r.player, r.pos) for r in rows.itertuples()]
            self.ingest_game(g, box, starters)
            done.append(gid)
        return done

    # ---------------- live emit ----------------
    def emit_live(self, gid, season, game_date, home_team, away_team, starters):
        """starters: {team: [(display_name, pos_or_None), ...]} proposed lineups.
        pos falls back to the player's last observed position in state."""
        rows = {}
        for ab, lst in starters.items():
            rows[ab] = [_Row(name, pos if pos else (self.P[norm(name)].pos or ""))
                        for name, pos in lst]
        return self.emit_game(gid, season, game_date, home_team, away_team, rows)


def load_tables(data_dir):
    games = pd.read_parquet(f"{data_dir}/games.parquet")
    tips = pd.read_parquet(f"{data_dir}/tips.parquet")
    early = pd.read_parquet(f"{data_dir}/early.parquet")
    earlyshot = pd.read_parquet(f"{data_dir}/earlyshot.parquet")
    earlyposs = pd.read_parquet(f"{data_dir}/earlyposs.parquet")
    poss = pd.read_parquet(f"{data_dir}/poss.parquet")
    stints = pd.read_parquet(f"{data_dir}/stints.parquet")
    pgame = pd.read_parquet(f"{data_dir}/pgame.parquet")
    heights = pd.read_csv(f"{data_dir}/bref_player_heights.csv")
    hmap = {norm(r.name): r.height_in for r in heights.itertuples()}
    outcomes = []
    for s in range(2019, 2028):
        try:
            outcomes.append(pd.read_parquet(f"{data_dir}/first_basket_{s}.parquet"))
        except Exception:
            pass
    outcomes = pd.concat(outcomes, ignore_index=True)
    outcomes["game_id"] = outcomes["game_id"].astype(str)
    for df in (games, tips, early, earlyshot, earlyposs, poss, stints, pgame):
        df["game_id"] = df["game_id"].astype(str)
    return {"games": games, "tips": tips, "early": early, "earlyshot": earlyshot,
            "earlyposs": earlyposs, "poss": poss, "stints": stints,
            "pgame": pgame, "hmap": hmap, "outcomes": outcomes}


def merge_tables(base, extra):
    """Append extra (ESPN-backfill) tables to base tables; base wins on game_id
    collisions (mirror bank stays authoritative, per OPS-94 convention)."""
    out = dict(base)
    for k in ("games", "tips", "early", "earlyshot", "earlyposs", "poss",
              "stints", "pgame"):
        b, e = base[k].copy(), extra[k].copy()
        e["game_id"] = e["game_id"].astype(str)
        keep = ~e.game_id.isin(set(b.game_id.astype(str)))
        out[k] = pd.concat([b, e[keep]], ignore_index=True)
    return out


def build(data_dir="data", out_dir="data", extra_dir=None):
    tables = load_tables(data_dir)
    if extra_dir:
        tables = merge_tables(tables, load_tables(extra_dir))
    asm = Assembler(tables)
    gf, pf = asm.run()
    gf.to_parquet(f"{out_dir}/game_features.parquet", index=False)
    pf.to_parquet(f"{out_dir}/player_features.parquet", index=False)
    print(f"games {len(gf)}  player rows {len(pf)}")
    print("tip label coverage:", gf.tip_winner_side.notna().mean(),
          "| team-first label coverage:", gf.label_team_first_fg.notna().mean())
    return gf, pf


if __name__ == "__main__":
    build()
