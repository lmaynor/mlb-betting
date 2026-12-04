"""Build graded panel-line datasets for PTS and PRA from the BettingPros
historical archive (nba05-work/bp). One row per (game, player, market):
the consensus main line, the POWER-devigged panel probability of OVER,
and the realized outcome from DUCK-02 player_game (the only outcome source).

Panel rule: Consensus book row (book_kind == 'consensus', is_main) at its
line; fallback = modal main line across real books, multiplicative devig
per book, averaged. POWER devig: find k>0 with q_over^k + q_under^k = 1.
"""
import glob, os, re, unicodedata
import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = os.path.expanduser("~/workspace/beezy")
BP = os.path.join(ROOT, "nba05-work", "bp")
OUT = os.path.join(ROOT, "mod03e", "data")
os.makedirs(OUT, exist_ok=True)

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()

def implied(odds):
    odds = float(odds)
    return (-odds) / (-odds + 100.0) if odds < 0 else 100.0 / (odds + 100.0)

def power_devig(qo, qu):
    if qo <= 0 or qu <= 0:
        return np.nan
    f = lambda k: qo ** k + qu ** k - 1.0
    try:
        k = brentq(f, 0.05, 50.0, xtol=1e-10)
    except ValueError:
        return qo / (qo + qu)
    return qo ** k

def mult_devig(qo, qu):
    return qo / (qo + qu)

team_map = pd.read_parquet(os.path.join(OUT, "team_map.parquet"))
tri2id = dict(zip(team_map.tricode, team_map.team_id))
# BettingPros tricode aliases that differ from NBA Stats tricodes
for alias, canon in [("NOR", "NOP"), ("PHO", "PHX"), ("UTH", "UTA")]:
    tri2id[alias] = tri2id[canon]
person_map = pd.read_parquet(os.path.join(OUT, "person_map.parquet"))
name2id = dict(zip(person_map.norm_name, person_map.person_id))

tg = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables", "team_game.parquet"),
                     columns=["game_id", "team_id", "is_home", "season", "season_type", "game_date", "home_team_id"])
home = tg[tg.is_home][["game_id", "game_date", "home_team_id", "season", "season_type"]].copy()
home["gdate"] = pd.to_datetime(home.game_date).dt.date
game_lookup = {(r.gdate, int(r.home_team_id)): (int(r.game_id), r.season)
               for r in home.itertuples(index=False)}

pg = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02", "player_game_repaired.parquet"),
                     columns=["game_id", "person_id", "pts", "reb", "ast", "season", "season_type"])
pg = pg[(pg.season_type == "regular_season")]
outcome = {(int(r.game_id), int(r.person_id)): (float(r.pts), float(r.pts + r.reb + r.ast))
           for r in pg.itertuples(index=False)}

SEASONS = {"2022-23": ("2022-10-01", "2023-06-30"), "2023-24": ("2023-10-01", "2024-06-30"),
           "2024-25": ("2024-10-01", "2025-06-30")}

def season_of(date_str):
    for s, (lo, hi) in SEASONS.items():
        if lo <= date_str <= hi:
            return s
    return None

def build(market_dir, market_name, out_name):
    files = sorted(glob.glob(os.path.join(BP, market_dir, "*.parquet")))
    rows, stats = [], {"files": 0, "no_consensus_fallback": 0, "unmapped_game": 0,
                       "unmapped_player": 0, "no_outcome": 0}
    for f in files:
        date_str = os.path.basename(f)[:10]
        season = season_of(date_str)
        if season is None:
            continue
        df = pd.read_parquet(f)
        if len(df) == 0:
            continue
        df = df[(df.season_type == "REG") & (df.event_status == "closed")]
        if len(df) == 0:
            continue
        stats["files"] += 1
        df["is_main"] = df["is_main"].fillna(False).astype(bool)
        # consensus main rows first
        cons = df[(df.book_kind == "consensus") & (df.is_main)].copy()
        cons["updated"] = pd.to_datetime(cons["updated"])
        cons = cons.sort_values("updated").drop_duplicates(
            ["event_id", "player", "line", "side"], keep="last")
        cand = {}
        for (ev, pid_name, line), g in cons.groupby(["event_id", "player", "line"]):
            sides = g.set_index("side")["odds"]
            if "over" in sides and "under" in sides:
                cand[(ev, pid_name)] = (float(line), implied(sides["over"]), implied(sides["under"]), "consensus")
        if not cand:
            books = df[(df.book_kind == "book") & (df.is_main)]
            for (ev, pid_name), g in books.groupby(["event_id", "player"]):
                modal_line = g[g.side == "over"]["line"].mode()
                if len(modal_line) == 0:
                    continue
                line = float(modal_line.iloc[0])
                ps = []
                gb_all = g[g.line == line].copy()
                gb_all["updated"] = pd.to_datetime(gb_all["updated"])
                gb_all = gb_all.sort_values("updated").drop_duplicates(
                    ["book_id", "side"], keep="last")
                for bk, gb in gb_all.groupby("book_id"):
                    sides = gb.set_index("side")["odds"]
                    if "over" in sides and "under" in sides:
                        ps.append(mult_devig(implied(sides["over"]), implied(sides["under"])))
                if ps:
                    cand[(ev, pid_name)] = (line, float(np.mean(ps)), None, "books_mult")
                    stats["no_consensus_fallback"] += 1
        meta = df.drop_duplicates("event_id").set_index("event_id")[["scheduled", "home", "away"]]
        for (ev, pname), (line, qo, qu, src) in cand.items():
            m = meta.loc[ev]
            # BP 'scheduled' is UTC; NBA game_date is the ET calendar date.
            gdate = (pd.to_datetime(m["scheduled"], utc=True)
                     .tz_convert("America/New_York").date())
            hid = tri2id.get(m["home"])
            key = (gdate, hid) if hid is not None else None
            if key is None or key not in game_lookup:
                stats["unmapped_game"] += 1
                continue
            game_id, gseason = game_lookup[key]
            pid = name2id.get(norm(pname))
            if pid is None:
                stats["unmapped_player"] += 1
                continue
            oc = outcome.get((game_id, int(pid)))
            if oc is None:
                stats["no_outcome"] += 1
                continue
            p_panel = power_devig(qo, qu) if qu is not None else qo
            val = oc[0] if market_name == "pts" else oc[1]
            rows.append({"game_id": game_id, "person_id": int(pid), "player": pname,
                         "season": gseason, "market": market_name, "line": line,
                         "p_panel": p_panel, "panel_source": src,
                         "actual": val, "y_over": int(val > line)})
    out = pd.DataFrame(rows).drop_duplicates(["game_id", "person_id", "market"])
    out.to_parquet(os.path.join(OUT, out_name), index=False)
    print(market_name, out.shape, stats)
    print(out.groupby("season").size())
    print("panel prob range", out.p_panel.min(), out.p_panel.max(), "nan", out.p_panel.isna().sum())

build("points", "pts", "panel_lines_points.parquet")
build("points-assists-rebounds", "pra", "panel_lines_pra.parquet")
