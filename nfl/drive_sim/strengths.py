"""Day 1b: causal team strengths, strictly before game_date (RUL-20261203-C sec. 1C).

One chronological pass over all drives. Before each game we snapshot, from
state built ONLY out of earlier games:

  * O / DefStr per team: opponent-adjusted ridge on drive net points
    (y = pts_for - pts_against for the possessing team; model y = mu + O_i +
    A_j with A_j the defence's points-conceded tendency; DefStr = -A).
    Exponential decay, half-life 9 team-games (~63 days); ridge prior of
    ~6 games-equivalent toward league mean on O/A.
  * turnover rates (offence give rate; defence forced rate shrunk 75%
    toward league mean, as ruled).
  * red-zone conversion (TD rate on drives reaching the opponent 25) and
    the same allowed, both shrunk toward league with a 30-drive prior.
  * pace (offensive drives per game, decayed).

Offseason carry: at a season change, ratings and aggregate information are
regressed 45% toward league mean. QB discontinuity is flagged per game
(starter differs from the team's previous game); the 75% offensive
regression itself is applied when game parameters are assembled, not here.

Outputs (lane data dir): game_strengths.parquet (one row per game) and
drive_features.parquet (per-drive causal features for the outcome model).
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger("nfl.drive_sim.strengths")
DATA = Path.home() / "workspace" / "beezy" / "nfl-drive-sim" / "data"
HALF_LIFE_DAYS = 63.0
RIDGE_LAMBDA = 50.0
OFFSEASON_KEEP = 0.55          # regress 45% toward league mean
RZ_PRIOR_DRIVES = 30.0
TOV_PRIOR_DRIVES = 100.0


class StrengthState:
    def __init__(self, teams: list[str]):
        self.teams = teams
        self.tidx = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        self.dim = 2 * n + 1                     # O block, A block, mu
        self.XtX = np.zeros((self.dim, self.dim))
        self.Xty = np.zeros(self.dim)
        self.last_date: pd.Timestamp | None = None
        self.season: int | None = None
        # decayed aggregate counts per team
        self.agg = {t: dict(off_drives=0.0, off_tov=0.0, def_drives=0.0,
                            def_tov=0.0, rz_drives=0.0, rz_td=0.0,
                            rz_faced=0.0, rz_td_allowed=0.0,
                            pace_drives=0.0, pace_games=0.0) for t in teams}
        self.prev_qb: dict[str, str] = {}

    def _decay_to(self, date: pd.Timestamp, season: int) -> None:
        if self.last_date is not None:
            # Cap the decay gap at 21 days: the half-life weights in-season
            # recency. The ~8-month offseason gap would otherwise erase team
            # identity almost entirely (0.5^(240/63) ~ 0.07) and double-count
            # the offseason regression, which the OFFSEASON_KEEP carry below
            # applies once, as the ruling specifies.
            days = min(max((date - self.last_date).days, 0), 21)
            f = 0.5 ** (days / HALF_LIFE_DAYS)
            if f < 0.999:
                self.XtX *= f
                self.Xty *= f
                for a in self.agg.values():
                    for k in a:
                        a[k] *= f
        if self.season is not None and season != self.season:
            # offseason carry: regress toward league mean (information shrink)
            self.XtX *= OFFSEASON_KEEP
            self.Xty *= OFFSEASON_KEEP
            for a in self.agg.values():
                for k in a:
                    a[k] *= OFFSEASON_KEEP
        self.last_date = date
        self.season = season

    def solve(self) -> tuple[np.ndarray, np.ndarray, float]:
        n = len(self.teams)
        A = self.XtX.copy()
        idx = np.arange(2 * n)
        A[idx, idx] += RIDGE_LAMBDA
        A[2 * n, 2 * n] += 1.0  # weak prior on the intercept (net drive pts ~ 0)
        theta = np.linalg.solve(A, self.Xty)
        return theta[:n], -theta[n:2 * n], theta[2 * n]

    def snapshot(self, game: pd.Series) -> dict:
        O, DefStr, mu = self.solve()
        out: dict = {"game_id": game["game_id"], "mu": mu}
        league_tov = self._league_tov_rate()
        league_rz = self._league_rz_rate()
        for side, team in (("home", game["home_team"]), ("away", game["away_team"])):
            i = self.tidx[team]
            a = self.agg[team]
            off_rate = ((a["off_tov"] + TOV_PRIOR_DRIVES * league_tov)
                        / (a["off_drives"] + TOV_PRIOR_DRIVES))
            forced_raw = ((a["def_tov"] + TOV_PRIOR_DRIVES * league_tov)
                          / (a["def_drives"] + TOV_PRIOR_DRIVES))
            forced_shrunk = league_tov + 0.25 * (forced_raw - league_tov)
            rz = ((a["rz_td"] + RZ_PRIOR_DRIVES * league_rz)
                  / (a["rz_drives"] + RZ_PRIOR_DRIVES))
            rz_allowed = ((a["rz_td_allowed"] + RZ_PRIOR_DRIVES * league_rz)
                          / (a["rz_faced"] + RZ_PRIOR_DRIVES))
            pace = a["pace_drives"] / a["pace_games"] if a["pace_games"] > 0.5 else 11.0
            qb = game[f"{side}_qb_id"]
            out[f"{side}_O"] = float(O[i])
            out[f"{side}_DefStr"] = float(DefStr[i])
            out[f"{side}_tov_off"] = float(off_rate)
            out[f"{side}_tov_forced"] = float(forced_shrunk)
            out[f"{side}_rz"] = float(rz)
            out[f"{side}_rz_allowed"] = float(rz_allowed)
            out[f"{side}_pace"] = float(pace)
            out[f"{side}_qb_change"] = bool(team in self.prev_qb and pd.notna(qb)
                                            and self.prev_qb[team] != qb)
        return out

    def _league_tov_rate(self) -> float:
        num = sum(a["off_tov"] for a in self.agg.values())
        den = sum(a["off_drives"] for a in self.agg.values())
        return num / den if den > 200 else 0.115

    def _league_rz_rate(self) -> float:
        num = sum(a["rz_td"] for a in self.agg.values())
        den = sum(a["rz_drives"] for a in self.agg.values())
        return num / den if den > 200 else 0.52

    def update_game(self, game: pd.Series, gdrives: pd.DataFrame) -> None:
        n = len(self.teams)
        for d in gdrives.itertuples(index=False):
            if d.outcome == "END_HALF" and d.n_plays <= 1 and d.duration_s <= 1:
                pass  # still a real (kneel) drive in the data; keep it
            i, j = self.tidx[d.posteam], self.tidx[d.defteam]
            x = np.zeros(self.dim)
            x[i] = 1.0
            x[n + j] = 1.0
            x[2 * n] = 1.0
            y = d.pts_for - d.pts_against
            garbage = (pd.notna(d.wp_start) and (d.wp_start < 0.03 or d.wp_start > 0.97))
            if not garbage:
                self.XtX += np.outer(x, x)
                self.Xty += x * y
            a, b = self.agg[d.posteam], self.agg[d.defteam]
            a["off_drives"] += 1
            b["def_drives"] += 1
            if d.outcome == "TURNOVER":
                a["off_tov"] += 1
                b["def_tov"] += 1
            if d.min_yardline_100 <= 25:
                a["rz_drives"] += 1
                b["rz_faced"] += 1
                if d.outcome == "TD_OFF":
                    a["rz_td"] += 1
                    b["rz_td_allowed"] += 1
        for side, team in (("home", game["home_team"]), ("away", game["away_team"])):
            self.agg[team]["pace_drives"] += float((gdrives["posteam"] == team).sum())
            self.agg[team]["pace_games"] += 1
            qb = game[f"{side}_qb_id"]
            if pd.notna(qb):
                self.prev_qb[team] = qb


def main() -> None:
    drives = pd.read_parquet(DATA / "drives.parquet")
    games = pd.read_parquet(DATA / "games.parquet")
    games["gameday"] = pd.to_datetime(games["gameday"])
    drives["gameday"] = pd.to_datetime(drives["gameday"])
    teams = sorted(set(games["home_team"]) | set(games["away_team"]))
    st = StrengthState(teams)
    by_game = {gid: g for gid, g in drives.groupby("game_id")}
    snaps, feats = [], []
    for game in games.sort_values(["gameday", "game_id"]).itertuples(index=False):
        g = pd.Series(game._asdict())
        st._decay_to(pd.Timestamp(game.gameday), int(game.season))
        snap = st.snapshot(g)
        snaps.append(snap)
        gd = by_game.get(game.game_id)
        if gd is not None:
            for d in gd.itertuples(index=False):
                poss_is_home = d.posteam == game.home_team
                so, sd_ = ("home", "away") if poss_is_home else ("away", "home")
                trailing = (d.home_diff_start < 0) if poss_is_home else (d.home_diff_start > 0)
                leading = (d.home_diff_start >= 9) if poss_is_home else (d.home_diff_start <= -9)
                feats.append({
                    "game_id": d.game_id, "season": d.season,
                    "fixed_drive": d.fixed_drive, "posteam": d.posteam,
                    "start_yardline_100": d.start_yardline_100,
                    "start_half_sec": d.start_half_sec, "half": d.half,
                    "poss_diff": float(d.home_diff_start) if poss_is_home
                                 else -float(d.home_diff_start),
                    "outcome": d.outcome,
                    "eff_diff": snap[f"{so}_O"] - snap[f"{sd_}_DefStr"],
                    "tov_diff": snap[f"{so}_tov_off"] - snap[f"{sd_}_tov_forced"],
                    "rz_diff": snap[f"{so}_rz"] - snap[f"{sd_}_rz_allowed"],
                    "pace_diff": snap[f"{so}_pace"] - snap[f"{sd_}_pace"],
                    "pace_sum": snap[f"{so}_pace"] + snap[f"{sd_}_pace"],
                    "is_home": poss_is_home,
                    "is_dome": str(game.roof).lower() in ("dome", "closed"),
                    "trailing_hurryup": bool(trailing and d.start_half_sec <= 180),
                    "late_close": bool(abs(d.home_diff_start) <= 8
                                       and d.start_half_sec <= 300),
                    "leading_protect": bool(d.half == 2 and leading and d.start_half_sec <= 300),
                })
            st.update_game(g, gd)
    gs = pd.DataFrame(snaps)
    gs.to_parquet(DATA / "game_strengths.parquet", index=False)
    pd.DataFrame(feats).to_parquet(DATA / "drive_features.parquet", index=False)
    print(f"snapshots={len(gs)} drive_features={len(feats)}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
