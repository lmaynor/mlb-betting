"""NHL SOG lineup-change diagnostic (measurement lane, no model ships).

Tests hypothesis (2) from the MOD-NHL-SOG-v4 report: the SOG-v2 probability
bias (pooled -1.78pp, line-1.5 bucket -2.57pp on the 2025-26 outside set)
may live in games where a player's role changed on pregame information
outside the box-score trail (lineup changes, PP unit changes, linemates
newly out). Data: BNK-23 timestamped lineup snapshots (Sep 30, 2026
forward) joined to the 2026-27 BP-library SOG priced population, scored
with SOG-v2 exactly as served (v2 pipeline rebuilt verbatim from
nhl-wave3/sog_build.py; correction/level/alpha fit on all box history
before 2026-09-30).

Control: the same code path first reproduces v2's published 2025-26
outside grades before any 2026-27 number is read.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats, optimize, signal

ROOT = "/home/hatch/workspace/beezy"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = Path(f"{ROOT}/nhl-sog-lineup-diagnostic/outputs")
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, f"{ROOT}/bettingpros-library-v1")
sys.path.insert(0, f"{ROOT}/backtest-frame")
import frame as F  # noqa: E402


def norm(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


# ============================================================ v2 features
# (verbatim from nhl-wave3/sog_build.py through the feature frame)
box = pd.read_csv(f"{NHL}/skater_boxscores_master.csv",
                  usecols=["game_id", "season_year", "game_type", "date", "team_id",
                           "team_abbr", "is_home", "player_id", "position", "toi_sec",
                           "played", "goals", "sog"])
box = box[(box.game_type == 2) & (box.played == True) & (box.position != "G")].copy()
box["date"] = pd.to_datetime(box.date)
box = box[box.season_year >= 2023]

games = pd.read_csv(f"{NHL}/games_master.csv",
                    usecols=["game_id", "season_year", "date", "away_id", "home_id"])
games["date"] = pd.to_datetime(games.date)
opp_map = {}
for r in games.itertuples(index=False):
    opp_map[(r.game_id, r.away_id)] = r.home_id
    opp_map[(r.game_id, r.home_id)] = r.away_id
box["opp_id"] = [opp_map.get((g, t)) for g, t in zip(box.game_id, box.team_id)]
box = box.dropna(subset=["opp_id"])
box["opp_id"] = box.opp_id.astype(int)

shots = []
for yr in (2023, 2024, 2025, 2026):
    s = pd.read_csv(f"{NHL}/shots/shots_{yr}.csv",
                    usecols=["game_id", "event", "team_id", "shooter_id", "shot_type"])
    shots.append(s)
shots = pd.concat(shots, ignore_index=True)
season_map = dict(zip(games.game_id, games.season_year))
shots["season"] = shots.game_id.map(season_map)
shots["on_net"] = shots.event.isin(["sog", "goal"]).astype(int)
shots["is_att"] = 1
pa = shots.groupby(["game_id", "shooter_id"]).agg(att=("is_att", "sum"),
                                                  onnet=("on_net", "sum")).reset_index()
pa = pa.rename(columns={"shooter_id": "player_id"})
box = box.merge(pa, on=["game_id", "player_id"], how="left")
box["att"] = box.att.fillna(0.0)
box["onnet"] = box.onnet.fillna(0.0)

tsa = box.groupby(["game_id", "opp_id"]).sog.sum().rename("sog_against").reset_index()
tsa = tsa.rename(columns={"opp_id": "team_id"})
team_games = box[["game_id", "date", "team_id"]].drop_duplicates().merge(
    tsa, on=["game_id", "team_id"]).sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)


def ew_prior(x, halflife):
    lam = 0.5 ** (1.0 / halflife)
    s = signal.lfilter([1.0], [1.0, -lam], x)
    return np.concatenate([[0.0], s[:-1]])


def add_ew(df, group, cols_halflives):
    df = df.copy()
    for col, hl in cols_halflives.items():
        df[f"ew_{col}"] = df.groupby(group)[col].transform(lambda s: ew_prior(s.values, hl))
    return df


box = box.sort_values(["player_id", "date", "game_id"]).reset_index(drop=True)
box["toi60"] = box.toi_sec / 3600.0
box = add_ew(box, "player_id", {"att": 20, "onnet": 20, "toi60": 20, "toi_sec": 6})
box["ew_gp"] = box.groupby("player_id").cumcount().astype(float)


def eff_mass(n, halflife):
    lam = 0.5 ** (1.0 / halflife)
    return (1 - lam ** np.maximum(n, 0)) / (1 - lam)


box["mass20"] = eff_mass(box.ew_gp.values, 20)
box["mass6"] = eff_mass(box.ew_gp.values, 6)
team_games = add_ew(team_games, "team_id", {"sog_against": 20})
team_games["tg_gp"] = team_games.groupby("team_id").cumcount().astype(float)
team_games["mass20"] = eff_mass(team_games.tg_gp.values, 20)
opp_feat = team_games[["game_id", "team_id", "ew_sog_against", "mass20"]].rename(
    columns={"team_id": "opp_id", "ew_sog_against": "opp_ew_sa", "mass20": "opp_mass20"})
box = box.merge(opp_feat, on=["game_id", "opp_id"], how="left")

pos_of = box.groupby("player_id").position.agg(lambda s: s.mode().iloc[0])
box["pos_group"] = np.where(pos_of[box.player_id].values == "D", "D", "F")
tr = box[box.season_year == 2023]
tr_pg = tr.pos_group
priors = {}
for pg in ("F", "D"):
    d = tr[tr_pg == pg]
    priors[pg] = {"att60": float(d.att.sum() / d.toi60.sum()),
                  "onnet": float(d.onnet.sum() / max(d.att.sum(), 1)),
                  "toi": float(d.toi_sec.mean())}
league_sa_pg = float(team_games[team_games.game_id.isin(set(tr.game_id))].sog_against.mean())

K_ATT, K_ONNET, K_TOI, K_OPP = 5.0, 150.0, 3.0, 10.0
box["att60"] = (box.ew_att + K_ATT * box.pos_group.map(lambda p: priors[p]["att60"])) / \
               (box.ew_toi60 + K_ATT)
box["onnet_sh"] = (box.ew_onnet + K_ONNET * box.pos_group.map(lambda p: priors[p]["onnet"])) / \
                  (box.ew_att + K_ONNET)
box["toi_ew_mean"] = np.where(box.mass6 > 0, box.ew_toi_sec / np.maximum(box.mass6, 1e-9), np.nan)
box["toi_hat"] = np.where(
    box.mass6 > 0,
    (box.mass6 * box.toi_ew_mean + K_TOI * box.pos_group.map(lambda p: priors[p]["toi"])) /
    (box.mass6 + K_TOI),
    box.pos_group.map(lambda p: priors[p]["toi"]))
box["opp_sa_rate"] = (box.opp_ew_sa + K_OPP * league_sa_pg) / (box.opp_mass20 + K_OPP)
box["opp_factor"] = box.opp_sa_rate / league_sa_pg
box["mu_raw"] = box.toi_hat / 3600.0 * box.att60 * box.onnet_sh * box.opp_factor

CORR_FEATS = ["log_mu", "toi_min", "att60", "onnet_sh", "opp_factor", "is_home", "posD", "log_gp"]
box["log_mu"] = np.log(np.maximum(box.mu_raw, 1e-3))
box["toi_min"] = box.toi_hat / 60.0
box["posD"] = (box.pos_group == "D").astype(float)
box["log_gp"] = np.log1p(np.minimum(box.ew_gp, 82))


def fit_corr(trn):
    X = trn[CORR_FEATS].values.astype(float)
    mu0 = np.maximum(trn.mu_raw.values, 1e-3)
    y = trn.sog.values.astype(float)
    ctr, scl = X.mean(0), X.std(0) + 1e-9
    Z = (X - ctr) / scl

    def nll(beta):
        eta = np.log(mu0) + beta[0] + Z @ beta[1:]
        eta = np.clip(eta, -8, 8)
        lam = np.exp(eta)
        return float(np.sum(lam - y * eta) + 1e-3 * np.sum(beta[1:] ** 2))
    r = optimize.minimize(nll, np.zeros(Z.shape[1] + 1), method="L-BFGS-B")
    return {"beta": r.x, "ctr": ctr, "scl": scl}


def apply_corr(model, df):
    X = df[CORR_FEATS].values.astype(float)
    Z = (X - model["ctr"]) / model["scl"]
    eta = model["beta"][0] + Z @ model["beta"][1:]
    return df.mu_raw.values * np.exp(np.clip(eta, -1.5, 1.5))


def nb_alpha_mle(mu, y):
    mu = np.asarray(mu, float); y = np.asarray(y, float)

    def nll(loga):
        a = np.exp(loga); r = 1.0 / a
        return -np.sum(stats.nbinom.logpmf(y, r, r / (r + mu)))
    res = optimize.minimize_scalar(nll, bounds=(-6, 1), method="bounded")
    return float(np.exp(res.x))


def nb_p_over(mu, alpha, line):
    r = 1.0 / alpha
    return 1.0 - stats.nbinom.cdf(int(np.floor(line)), r, r / (r + mu))


def fit_served(cutoff: str):
    pre = box[box.date < cutoff]
    cm = fit_corr(pre)
    pre_mu = apply_corr(cm, pre)
    level = float(pre.sog.sum() / pre_mu.sum())
    alpha = nb_alpha_mle(pre_mu * level, pre.sog.values)
    return cm, level, alpha, int(len(pre))


players = pd.read_csv(f"{NHL}/players_master.csv", usecols=["player_id", "name_norm"])
name2id = dict(zip(players.name_norm, players.player_id))

results = {}

# ============================================================ control: 2025-26
cm25, lev25, alp25, n25 = fit_served("2025-10-01")
sr = pd.read_parquet(f"{ROOT}/res07-work/out/sog_rows.parquet")
sr["date"] = pd.to_datetime(sr.date)
sr["player_id"] = sr.key.map(name2id)
feat = box[["date", "player_id", "mu_raw", "ew_gp"] + CORR_FEATS].drop_duplicates(["date", "player_id"])
m25 = sr.merge(feat, on=["date", "player_id"], how="inner")
m25 = m25[m25.ew_gp >= 1]
m25["mu"] = apply_corr(cm25, m25) * lev25
m25["p_model"] = [nb_p_over(mu, alp25, ln) for mu, ln in zip(m25.mu, m25.line)]
m25["y_over"] = (m25.shots > m25.line).astype(int)
results["control_2025_26"] = {
    "n": int(len(m25)),
    "bias_pp_pooled": float((m25.p_model.mean() - m25.y_over.mean()) * 100),
    "bias_pp_line15": float((m25[m25.line == 1.5].p_model.mean()
                             - m25[m25.line == 1.5].y_over.mean()) * 100),
    "n_line15": int((m25.line == 1.5).sum()),
    "published": {"bias_pp_pooled": -1.78, "bias_pp_line15": -2.57},
}
print("CONTROL", json.dumps(results["control_2025_26"]), flush=True)

# ============================================================ 2026-27 priced population
from reader import load  # noqa: E402  (bettingpros-library-v1)

cm, level, alpha, n_fit = fit_served("2026-09-30")
results["served_fit"] = {"fit_before": "2026-09-30", "n_fit_rows": n_fit,
                         "level": level, "alpha": alpha}
print("SERVED FIT", results["served_fit"], flush=True)

raw = load("nhl/props/shots", start="2026-09-29", end="2026-11-15")
results["library_rows_raw"] = int(len(raw))
raw = raw[(raw.is_open == False)]  # noqa: E712  closing snapshot only
raw = raw[raw.book_kind.isin(["book", "exchange"])]
SKIN_PARENT = {"PartyCasino": "BetMGM", "SugarHouse": "BetRivers"}
raw["book_p"] = raw.book.replace(SKIN_PARENT)
raw = raw[raw.is_main == True]  # noqa: E712  main lines only (RES-07 recipe)
results["library_rows_closing_main"] = int(len(raw))

# paired two-sided quotes per (event, player, book); parent preferred on dupes
raw = raw.sort_values(["book_kind"], ascending=True)
pv = raw.pivot_table(index=["date", "event_id", "player_id", "player", "line", "book_p"],
                     columns="side", values="odds", aggfunc="first").dropna().reset_index()
# one line per (event, player, book): if a book shows 2 main lines, keep the
# one whose pair is complete (pivot already requires both sides); dedupe by
# taking the line with the most books later. First collapse book dupes:
pv = pv.drop_duplicates(["date", "event_id", "player_id", "book_p", "line"])
grp = pv.groupby(["date", "event_id", "player_id", "player"])
pop_rows = []
for (d, ev, bpid, pname), g in grp:
    line_counts = g.line.value_counts()
    top = line_counts.max()
    cands = line_counts[line_counts == top].index
    cons_line = float(np.median(cands)) if len(cands) > 1 else float(cands[0])
    at = g[g.line == cons_line]
    pairs = [(F.american_to_decimal(o), F.american_to_decimal(u))
             for o, u in zip(at.over, at.under)]
    if len(pairs) < 1:
        continue
    # consensus is a witness column here, not a grading frame: average the
    # per-book POWER fairs at any book count and record n_books / k3, rather
    # than dropping thin panels the way frame.consensus_from_panel requires.
    fairs = [F.power_devig(o, u) for o, u in pairs]
    pop_rows.append({"date": d, "event_id": ev, "bp_player_id": bpid,
                     "player_name": pname, "line": cons_line,
                     "p_cons": float(np.mean(fairs)),
                     "n_books": len(pairs), "k3": len(pairs) >= 3})
pop = pd.DataFrame(pop_rows)
results["priced_rows_pre_join"] = int(len(pop))
pop["date"] = pd.to_datetime(pop.date)
pop["key"] = pop.player_name.map(norm)
pop["player_id"] = pop.key.map(name2id)
results["priced_rows_unmapped_names"] = int(pop.player_id.isna().sum())
pop = pop.dropna(subset=["player_id"])
pop["player_id"] = pop.player_id.astype(int)

feat27 = box[box.season_year == 2026][
    ["date", "game_id", "player_id", "team_id", "team_abbr", "pos_group",
     "sog", "mu_raw", "ew_gp"] + CORR_FEATS].drop_duplicates(["date", "player_id"])
g = pop.merge(feat27, on=["date", "player_id"], how="inner")
results["priced_rows_joined_box"] = int(len(g))
g = g[g.ew_gp >= 1].copy()
results["priced_rows_graded_population"] = int(len(g))
g["mu"] = apply_corr(cm, g) * level
g["p_model"] = [nb_p_over(mu, alpha, ln) for mu, ln in zip(g.mu, g.line)]
g["y_over"] = (g.sog > g.line).astype(int)
g["month"] = g.date.dt.strftime("%Y-%m")
print("POPULATION", {k: results[k] for k in list(results)[-6:]}, flush=True)

# ============================================================ lineup state (BNK-23)
BANK = f"{ROOT}/nhl-goalie-archive/bank"
ll = pd.read_csv(f"{BANK}/lineup_lines.csv")
inj = pd.read_csv(f"{BANK}/lineup_injuries.csv")
gb = pd.read_csv(f"{BANK}/goalie_board.csv", usecols=["date", "team", "start_utc"])
start_map = gb.groupby(["date", "team"]).start_utc.min().to_dict()
ll["captured_utc"] = pd.to_datetime(ll.captured_utc, utc=True)
inj["captured_utc"] = pd.to_datetime(inj.captured_utc, utc=True)


def unit_no(section, unit):
    if section == "F":
        return int(str(unit).split()[-1])
    if section == "D":
        return int(str(unit).split()[-1])
    if section == "PP":
        return 1 if "1st" in str(unit) else 2
    return None


ll["pid"] = ll.player.map(norm).map(name2id)
inj["pid"] = inj.player.map(norm).map(name2id)
results["lineup_rows_unmapped_names"] = int(ll.pid.isna().sum())

# final pregame snapshot per (date, team): last capture strictly before puck drop
snap_final = {}   # (date_str, team) -> stamp
for (d, t), sset in ll.groupby(["date", "team"]):
    st = start_map.get((d, t))
    if st is None:
        continue
    st = pd.to_datetime(st, utc=True)
    pre = sset[sset.captured_utc < st]
    if len(pre):
        snap_final[(d, t)] = pre.snapshot_stamp.max()

assign = {}       # (date_str, team, stamp) -> {pid: dict(line, pp, mates:set)}
for (d, t, stamp), sset in ll.groupby(["date", "team", "snapshot_stamp"]):
    a = {}
    groups = {}
    for r in sset.itertuples(index=False):
        if pd.isna(r.pid):
            continue
        pid = int(r.pid)
        e = a.setdefault(pid, {"line": None, "pp": 0})
        if r.section in ("F", "D"):
            e["line"] = unit_no(r.section, r.unit)
            e["sec"] = r.section
            groups.setdefault((r.section, r.unit), set()).add(pid)
        elif r.section == "PP":
            e["pp"] = unit_no("PP", r.unit)
            groups.setdefault(("PP", r.unit), set()).add(pid)
    for pid, e in a.items():
        mates = set()
        for (sec, un), members in groups.items():
            if pid in members:
                mates |= members
        e["mates"] = mates - {pid}
    assign[(d, t, stamp)] = a

inj_final = {}    # (date_str, team, stamp) -> {pid: status}
for (d, t, stamp), sset in inj.groupby(["date", "team", "snapshot_stamp"]):
    inj_final[(d, t, stamp)] = {int(r.pid): r.status for r in sset.itertuples(index=False)
                                if not pd.isna(r.pid)}

# team game sequence (regular season, box master)
tg = box[box.season_year == 2026][["game_id", "date", "team_id", "team_abbr"]] \
    .drop_duplicates().sort_values(["team_abbr", "date", "game_id"])
team_seq = {t: list(zip(s.date.dt.strftime("%Y-%m-%d"), s.game_id))
            for t, s in tg.groupby("team_abbr")}
prev_game = {}
for t, seq in team_seq.items():
    for i, (dstr, gid) in enumerate(seq):
        prev_game[(t, gid)] = seq[i - 1] if i > 0 else None

g["date_str"] = g.date.dt.strftime("%Y-%m-%d")


def final_assign(date_str, team):
    stamp = snap_final.get((date_str, team))
    if stamp is None:
        return None, None, None
    return assign.get((date_str, team, stamp)), inj_final.get((date_str, team, stamp), {}), stamp


rows_state = []
for r in g.itertuples(index=False):
    team, dstr, gid, pid = r.team_abbr, r.date_str, r.game_id, r.player_id
    cur, cur_inj, _ = final_assign(dstr, team)
    state = {"line_change": None, "pp_change": None, "mate_out": None,
             "mate_out_strict": None, "lineup_state": None,
             "change_age_games": None, "days_since_change": None, "age_censored": None}
    if cur is None:
        state["lineup_state"] = "NO_SNAPSHOT"
        rows_state.append(state)
        continue
    if pid not in cur:
        state["lineup_state"] = "NOT_IN_SNAPSHOT"
        rows_state.append(state)
        continue
    pg = prev_game.get((team, gid))
    if pg is None:
        state["lineup_state"] = "NO_PRIOR_GAME"
        rows_state.append(state)
        continue
    prev, prev_inj, _ = final_assign(pg[0], team)
    if prev is None:
        state["lineup_state"] = "NO_PRIOR_SNAPSHOT"
        rows_state.append(state)
        continue
    if pid not in prev:
        state["lineup_state"] = "NEW_TO_LINEUP"
        rows_state.append(state)
        continue
    ce, pe = cur[pid], prev[pid]
    state["line_change"] = bool(ce.get("line") != pe.get("line"))
    state["pp_change"] = bool(ce.get("pp", 0) != pe.get("pp", 0))
    new_outs = {p for p, s in cur_inj.items() if p not in prev_inj}
    state["mate_out"] = bool(pe.get("mates", set()) & new_outs)
    strict_outs = {p for p in new_outs
                   if cur_inj.get(p) in ("OUT", "IR") and p not in cur}
    state["mate_out_strict"] = bool(pe.get("mates", set()) & strict_outs)
    state["lineup_state"] = "GRADED"
    # change age: walk back while the (line, pp) key equals current key
    key_cur = (ce.get("line"), ce.get("pp", 0))
    seq = team_seq[team]
    idx = [i for i, (_, gg) in enumerate(seq) if gg == gid][0]
    age, censored, change_date = 0, False, None
    j = idx - 1
    while j >= 0:
        pd_str = seq[j][0]
        pa_, _, _ = final_assign(pd_str, team)
        if pa_ is None or pid not in pa_:
            censored = True
            break
        pe_j = pa_[pid]
        if (pe_j.get("line"), pe_j.get("pp", 0)) != key_cur:
            change_date = seq[j + 1][0]
            break
        age += 1
        j -= 1
    if change_date is None and not censored:
        censored = True  # stable back to window start
        change_date = seq[max(j + 1, 0)][0]
    state["change_age_games"] = int(age)
    if change_date is not None:
        state["days_since_change"] = int(
            (pd.Timestamp(dstr) - pd.Timestamp(change_date)).days)
    state["age_censored"] = bool(censored)
    rows_state.append(state)

st = pd.DataFrame(rows_state)
g = pd.concat([g.reset_index(drop=True), st], axis=1)
g["any_change"] = (g.line_change.fillna(False) | g.pp_change.fillna(False)
                   | g.mate_out.fillna(False))
g["control"] = (g.lineup_state == "GRADED") & (~g.any_change)
g.to_parquet(OUT / "graded_rows.parquet", index=False)
results["lineup_state_counts"] = g.lineup_state.value_counts().to_dict()
print("LINEUP STATES", results["lineup_state_counts"], flush=True)

# ============================================================ slices + bootstrap
def slice_stats(df, mask, seed=11):
    d = df[mask]
    if len(d) == 0:
        return {"n": 0, "n_games": 0}
    dm = (d.p_model - d.y_over).values * 100.0
    dc = (d.p_cons - d.y_over).values * 100.0
    cl = d.game_id.values
    bm = F.cluster_boot_mean(cl, dm, reps=2000, seed=seed)
    bc = F.cluster_boot_mean(cl, dc, reps=2000, seed=seed + 1)
    return {"n": int(len(d)), "n_games": int(d.game_id.nunique()),
            "bias_pp": bm[0], "bias_se": bm[1], "bias_ci": [bm[2], bm[3]],
            "cons_bias_pp": bc[0], "cons_bias_ci": [bc[2], bc[3]],
            "mean_p": float(d.p_model.mean()), "hit_rate": float(d.y_over.mean())}


def contrast(df, mask_a, mask_b, seed=23, reps=2000):
    """Game-cluster bootstrap of bias(A) - bias(B), joint resample."""
    d = df[mask_a | mask_b].copy()
    d["grp"] = np.where(mask_a[mask_a | mask_b], "A", "B")
    dm = (d.p_model - d.y_over).values * 100.0
    per = pd.DataFrame({"game": d.game_id.values, "grp": d.grp.values, "dm": dm})
    sums = per.groupby(["game", "grp"]).dm.agg(["sum", "count"]).reset_index()
    games = sums.game.unique()
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(reps):
        pick = rng.choice(games, size=len(games), replace=True)
        cnt = pd.Series(pick).value_counts()
        s = sums.copy()
        s["w"] = s.game.map(cnt).fillna(0).astype(int)
        s = s[s.w > 0]
        means = {}
        for grp_name, gg in s.groupby("grp"):
            means[grp_name] = (gg["sum"] * gg.w).sum() / (gg["count"] * gg.w).sum()
        if "A" in means and "B" in means:
            boots.append(means["A"] - means["B"])
    a = slice_stats(df, mask_a); b = slice_stats(df, mask_b)
    return {"bias_a_pp": a["bias_pp"], "bias_b_pp": b["bias_pp"],
            "diff_pp": a["bias_pp"] - b["bias_pp"],
            "diff_ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "n_a": a["n"], "n_b": b["n"]}


S = {}
gr = g.lineup_state == "GRADED"
S["pooled_all_rows"] = slice_stats(g, pd.Series(True, index=g.index))
S["pooled_graded"] = slice_stats(g, gr)
S["line15_graded"] = slice_stats(g, gr & (g.line == 1.5))
S["control_pooled"] = slice_stats(g, g.control)
S["control_line15"] = slice_stats(g, g.control & (g.line == 1.5))
S["any_change_pooled"] = slice_stats(g, gr & g.any_change)
S["any_change_line15"] = slice_stats(g, gr & g.any_change & (g.line == 1.5))
for flag in ("line_change", "pp_change", "mate_out", "mate_out_strict"):
    S[f"{flag}_pooled"] = slice_stats(g, gr & (g[flag] == True))  # noqa: E712
    S[f"{flag}_line15"] = slice_stats(g, gr & (g[flag] == True) & (g.line == 1.5))  # noqa: E712
S["new_to_lineup"] = slice_stats(g, g.lineup_state == "NEW_TO_LINEUP")
for pos in ("F", "D"):
    S[f"line15_{pos}"] = slice_stats(g, gr & (g.line == 1.5) & (g.pos_group == pos))
    S[f"line15_{pos}_change"] = slice_stats(
        g, gr & (g.line == 1.5) & (g.pos_group == pos) & g.any_change)
    S[f"line15_{pos}_control"] = slice_stats(
        g, g.control & (g.line == 1.5) & (g.pos_group == pos))
    S[f"pooled_{pos}_change"] = slice_stats(g, gr & (g.pos_group == pos) & g.any_change)
    S[f"pooled_{pos}_control"] = slice_stats(g, g.control & (g.pos_group == pos))
for age_lab, age_mask in (("age0", g.change_age_games == 0),
                          ("age1", g.change_age_games == 1),
                          ("age2plus", g.change_age_games >= 2)):
    S[f"change_{age_lab}"] = slice_stats(g, gr & age_mask)
    S[f"change_{age_lab}_line15"] = slice_stats(g, gr & age_mask & (g.line == 1.5))
for mo in sorted(g.month.unique()):
    S[f"month_{mo}"] = slice_stats(g, gr & (g.month == mo))
S["contrast_any_vs_control_pooled"] = contrast(g, gr & g.any_change, g.control)
S["contrast_any_vs_control_line15"] = contrast(
    g, gr & g.any_change & (g.line == 1.5), g.control & (g.line == 1.5))
results["slices"] = S
with open(OUT / "diagnostic_results.json", "w") as f:
    json.dump(results, f, indent=1, default=str)
print(json.dumps(S, indent=1, default=str))
print("DONE")
