#!/usr/bin/env python3
"""MOD-CBB-GL-v2 shared data layer (RUL-20261202-F).

Reuses the v1 data layer exactly (gl-wave3/src/build_cbb.py): same games,
same Torvik priors/crosswalk, same league constants. Adds per-side box scores
(for the V2_2 xPPP target), prior-season conference membership (Torvik conf,
file s-1), prior-season league FT%/3P% (for luck-stripping), the BNK-17
closing-panel construction (copied conventions from gl-wave3/price_grade.py),
and the D3 games-before counter (same construction as the v1 price grade).

Frozen evaluation links (RUL-20261202-F section 3): margin ~ Student-t
nu=7, scale 12.254406513454724; total ~ Normal sigma 17.654232041492687.
Market prices are grading witness only; nothing here feeds a price into a
model input.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BEEZY = Path.home() / "workspace/beezy"
sys.path.insert(0, str(BEEZY / "gl-wave3" / "src"))
sys.path.insert(0, str(BEEZY / "backtest-frame"))
import build_cbb as v1  # noqa: E402
import frame as F  # noqa: E402

DATA = BEEZY / "cbb" / "data"
TORVIK = BEEZY / "cbb" / "torvik"
OUT = BEEZY / "cbb-gl-v2" / "outputs"

NU = 7
SIG_M = 12.254406513454724          # frozen Student-t scale (v1 full-model fit)
SIG_T = 17.654232041492687          # frozen Normal total sigma (v1 fit)
ABL_SIGMA_RESID = 15.065161412336959  # v1 ablation base-config train resid std
ABL_SCALE = ABL_SIGMA_RESID * np.sqrt((NU - 2) / NU)  # t scale for the 0.5339 check

BOX = ["fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "orb", "drb", "tov", "poss"]


# ------------------------------------------------------------------ games
def load_games_x():
    """v1 load_games() plus per-side box-score columns, same filters/order."""
    tg = pd.read_parquet(DATA / "team_game_logs.parquet", engine="pyarrow")
    home = tg[tg.home_away == "home"].copy()
    away = tg[tg.home_away == "away"].copy()
    cols = ["game_id", "season", "game_date", "team_id", "points",
            "neutral_site", "season_type"] + BOX
    g = home[cols].merge(away[cols], on="game_id", suffixes=("_h", "_a"),
                         validate="one_to_one")
    g = g.rename(columns={
        "season_h": "season", "game_date_h": "date", "team_id_h": "home_id",
        "team_id_a": "away_id", "points_h": "home_score", "points_a": "away_score",
        "neutral_site_h": "neutral", "season_type_h": "season_type"})
    g["poss"] = (g["poss_h"] + g["poss_a"]) / 2.0
    g["date"] = pd.to_datetime(g["date"])
    g = g[g.home_score.notna() & g.away_score.notna() & (g.poss > 40)]
    g["margin"] = g.home_score - g.away_score
    g["total"] = g.home_score + g.away_score
    g["home_win"] = (g.margin > 0).astype(int)
    return g.sort_values(["date", "game_id"]).reset_index(drop=True)


def league_constants():
    """Per-season constants from the PRIOR season (v1 rule), plus league
    FT% and 3P% from the prior season for the xPPP luck-stripping."""
    tg = pd.read_parquet(DATA / "team_game_logs.parquet",
                         columns=["season", "points", "poss", "ftm", "fta",
                                  "fg3m", "fg3a"], engine="pyarrow")
    eff = tg.groupby("season").apply(lambda d: d.points.sum() / d.poss.sum() * 100,
                                     include_groups=False)
    pace = tg.groupby("season").apply(lambda d: d.poss.mean(), include_groups=False)
    ftp = tg.groupby("season").apply(lambda d: d.ftm.sum() / d.fta.sum(),
                                     include_groups=False)
    p3 = tg.groupby("season").apply(lambda d: d.fg3m.sum() / d.fg3a.sum(),
                                    include_groups=False)
    tv21 = v1.read_torvik(2021)
    lg = {2022: {"eff": float(tv21.adjoe.mean()), "pace": float(tv21.adjt.mean()),
                 "ft": float(ftp[2021]) if 2021 in ftp.index else 0.715,
                 "p3": float(p3[2021]) if 2021 in p3.index else 0.340}}
    for s in [2023, 2024, 2025, 2026, 2027]:
        lg[s] = {"eff": float(eff[s - 1]), "pace": float(pace[s - 1]),
                 "ft": float(ftp[s - 1]), "p3": float(p3[s - 1])}
    return lg


def conf_map(priors_teams):
    """{file_year: {team_id: conf}} from the Torvik file's conf column, matched
    through the same norm/ALIAS crosswalk v1 uses for the priors."""
    tg = pd.read_parquet(DATA / "team_game_logs.parquet",
                         columns=["team_id", "team_name"], engine="pyarrow")
    espn = tg.drop_duplicates(["team_id", "team_name"]).copy()
    espn["key"] = espn.team_name.map(v1.norm)
    key2id = {}
    for _, r in espn.iterrows():
        key2id.setdefault(r["key"], r["team_id"])
    out = {}
    for y in range(2019, 2027):
        path = TORVIK / f"{y}_team_results.csv"
        named = pd.read_csv(path)
        if "conf" in named.columns and "team" in named.columns:
            pairs = zip(named["team"], named["conf"])
        else:  # 2019-2021 merged-header files: positional team=1, conf=2
            raw = pd.read_csv(path, header=None, skiprows=1)
            pairs = zip(raw.iloc[:, 1], raw.iloc[:, 2])
        d = {}
        for team, conf in pairs:
            k = v1.ALIAS.get(v1.norm(team), v1.norm(team))
            tid = key2id.get(k)
            if tid is not None:
                d[int(tid)] = str(conf)
        out[y] = d
    return out


def add_conf_games(games, confs):
    """conf_game: both teams in the same conference per the PRIOR-season
    Torvik file (pre-season information for season s)."""
    cg = []
    for _, r in games.iterrows():
        cm = confs.get(int(r.season) - 1, {})
        ch, ca = cm.get(int(r.home_id)), cm.get(int(r.away_id))
        cg.append(bool(ch is not None and ch == ca))
    games["conf_game"] = cg
    return games


def graded_mask(games, priors):
    ok = []
    for _, r in games.iterrows():
        prior = priors.get(int(r.season) - 1, {})
        ok.append(int(r.home_id) in prior and int(r.away_id) in prior)
    return np.array(ok)


def add_d3(games):
    """games_before per team-season over ALL games in the frame (v1 price
    grade construction); game value = min over the two teams."""
    melt = pd.concat([
        games[["game_id", "season", "date", "home_id"]].rename(columns={"home_id": "team"}),
        games[["game_id", "season", "date", "away_id"]].rename(columns={"away_id": "team"}),
    ]).sort_values(["season", "team", "date", "game_id"])
    melt["games_before"] = melt.groupby(["season", "team"]).cumcount()
    gb = melt.groupby("game_id")["games_before"].min()
    games["games_before"] = games.game_id.map(gb)
    games["d3"] = games.games_before.map(
        lambda n: "EARLY_NONCONF" if n <= 11 else ("MID_CONF" if n <= 25 else "LATE_TOURNEY"))
    return games


# ------------------------------------------------------------------ links
def wp(mu, scale=SIG_M):
    """P(home win) under the frozen Student-t margin link (v1 continuity form)."""
    return 1 - stats.t.cdf((0.5 - np.asarray(mu, float)) / scale, NU)


def cover_prob(mu, line_home_cover_T, scale=SIG_M):
    """P(home covers) at threshold T (home covers when margin > T), conditional
    on no push — price_grade.py convention."""
    T = np.asarray(line_home_cover_T, float)
    is_int = np.isclose(T, np.round(T))
    p_win = 1 - stats.t.cdf((np.where(is_int, T + 0.5, T) - mu) / scale, NU)
    p_loss = stats.t.cdf((np.where(is_int, T - 0.5, T) - mu) / scale, NU)
    return p_win / (p_win + p_loss)


def over_prob(mu_t, line, scale=SIG_T):
    L = np.asarray(line, float)
    is_int = np.isclose(L, np.round(L))
    p_over = 1 - stats.norm.cdf((np.where(is_int, L + 0.5, L) - mu_t) / scale)
    p_under = stats.norm.cdf((np.where(is_int, L - 0.5, L) - mu_t) / scale)
    return p_over / (p_over + p_under)


def ll_of(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def paired(diff, clusters, B=2000, seed=7):
    """Paired mean diff with game-clustered bootstrap SE (frame machinery)."""
    return F.cluster_boot_mean(np.asarray(clusters).astype(str),
                               np.asarray(diff, float), B, seed)


# ------------------------------------------------------------------ panels
def build_panels():
    """BNK-17 closing panels, conventions copied from gl-wave3/price_grade.py.
    Cached to outputs/panels.parquet."""
    cache = OUT / "panels.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    closes = pd.read_parquet(BEEZY / "cbb-odds-backfill" / "cbb_closing_lines_pilot.parquet")
    books = closes[closes["book"] != "Consensus"].copy()
    cons_row = closes[closes["book"] == "Consensus"].set_index("game_id")
    oc = ["ml_home", "ml_away", "spread_odds_home", "spread_odds_away",
          "total_odds_over", "total_odds_under"]
    for c in oc:
        books[c] = books[c].astype(float)
        cons_row[c] = cons_row[c].astype(float)

    def dec(am):
        return am.map(lambda a: F.american_to_decimal(a)
                      if pd.notna(a) and abs(a) >= 100 else np.nan)

    books["ml_h_dec"] = dec(books["ml_home"]); books["ml_a_dec"] = dec(books["ml_away"])
    books["sp_h_dec"] = dec(books["spread_odds_home"]); books["sp_a_dec"] = dec(books["spread_odds_away"])
    books["to_o_dec"] = dec(books["total_odds_over"]); books["to_u_dec"] = dec(books["total_odds_under"])

    def panel_stats(grp, line_col, ref_line, o_col, u_col):
        if line_col is not None:
            grp = grp[grp[line_col] == ref_line]
        g = grp.dropna(subset=[o_col, u_col])
        if len(g) < 3:
            return {"p": np.nan, "k": int(len(g)), "med_o": np.nan, "med_u": np.nan,
                    "best_o": np.nan, "best_u": np.nan}
        fairs = [F.power_devig(o, u) for o, u in zip(g[o_col], g[u_col])]
        return {"p": float(np.mean(fairs)), "k": int(len(g)),
                "med_o": float(g[o_col].median()), "med_u": float(g[u_col].median()),
                "best_o": float(g[o_col].max()), "best_u": float(g[u_col].max())}

    rows, fb_sp, fb_to = [], 0, 0
    for gid, grp in books.groupby("game_id"):
        if gid not in cons_row.index:
            continue
        cr = cons_row.loc[gid]
        ml = panel_stats(grp, None, np.nan, "ml_h_dec", "ml_a_dec")
        sp = panel_stats(grp, "spread_close", cr["spread_close"], "sp_h_dec", "sp_a_dec")
        if np.isnan(sp["p"]) and pd.notna(cr["spread_odds_home"]) and pd.notna(cr["spread_odds_away"]):
            sp = {"p": F.power_devig(F.american_to_decimal(cr["spread_odds_home"]),
                                     F.american_to_decimal(cr["spread_odds_away"])),
                  "k": 0, "med_o": F.american_to_decimal(cr["spread_odds_home"]),
                  "med_u": F.american_to_decimal(cr["spread_odds_away"]),
                  "best_o": F.american_to_decimal(cr["spread_odds_home"]),
                  "best_u": F.american_to_decimal(cr["spread_odds_away"])}
            fb_sp += 1
        to = panel_stats(grp, "total_close", cr["total_close"], "to_o_dec", "to_u_dec")
        if np.isnan(to["p"]) and pd.notna(cr["total_odds_over"]) and pd.notna(cr["total_odds_under"]):
            to = {"p": F.power_devig(F.american_to_decimal(cr["total_odds_over"]),
                                     F.american_to_decimal(cr["total_odds_under"])),
                  "k": 0, "med_o": F.american_to_decimal(cr["total_odds_over"]),
                  "med_u": F.american_to_decimal(cr["total_odds_under"]),
                  "best_o": F.american_to_decimal(cr["total_odds_over"]),
                  "best_u": F.american_to_decimal(cr["total_odds_under"])}
            fb_to += 1
        rows.append({
            "game_id": gid, "cons_spread": cr["spread_close"], "cons_total": cr["total_close"],
            "p_cons_ml": ml["p"], "k_ml": ml["k"],
            "ml_med_h": ml["med_o"], "ml_med_a": ml["med_u"],
            "ml_best_h": ml["best_o"], "ml_best_a": ml["best_u"],
            "p_cons_sp": sp["p"], "k_sp": sp["k"],
            "sp_med_h": sp["med_o"], "sp_med_a": sp["med_u"],
            "sp_best_h": sp["best_o"], "sp_best_a": sp["best_u"],
            "p_cons_to": to["p"], "k_to": to["k"],
            "to_med_o": to["med_o"], "to_med_u": to["med_u"],
            "to_best_o": to["best_o"], "to_best_u": to["best_u"]})
    panels = pd.DataFrame(rows).set_index("game_id")
    panels.attrs["fallbacks"] = (fb_sp, fb_to)
    panels.to_parquet(cache)
    print(f"panels: {len(panels)} games; fallbacks spread {fb_sp}, total {fb_to}")
    return panels
