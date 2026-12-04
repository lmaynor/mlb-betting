"""Stage E: reprice the banked RFQ tape with fundamental joints and grade the taking rules.
Fairs per executed combo:
  old fair   = 1 - p_yes_cons (the previous quoter's copula joint, as banked)
  creator    = exec prices on tape (exec_no; implied YES joint = 1 - exec_no)
  model fair = game-line combos: empirical (margin,total) residual bootstrap (Stage B)
               NBA prop combos: Gaussian copula, consensus marginals, latent correlations
               measured from PBP co-occurrence (Stage D classes)
Settlements: NBA games on 2026-11-28 from Stage 1 (finals + player stats).
Fee model: Kalshi taker fee 0.07 * P * (1-P) per contract on the side taken.
Outputs repricing_output.csv + repricing_summary.json.
"""
import glob, json, re
import numpy as np
import pandas as pd
from scipy.stats import norm

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/sgp-joint-study"
rng = np.random.default_rng(20261130)
NDRAW = 20000

diag = []
for fn in ["diag_rows_clean.json", "diag_rows_overnight.json"]:
    diag += json.load(open(f"{B}/tape-join-work/{fn}"))
all_fires = diag
_seen = set()
executed = []
for r in diag:
    if r.get("executed") and r.get("exec_no") is not None and r["rfq_id"] not in _seen:
        _seen.add(r["rfq_id"])
        executed.append(r)
print("executed combos (deduped):", len(executed))

# ---------- join raw tape for leg tickers (team attribution on game-line legs)
want = {r["rfq_id"] for r in executed}
CACHE = f"{OUT}/leg_tickers_cache.json"
try:
    leg_tickers = json.load(open(CACHE))
    leg_tickers = {k: v for k, v in leg_tickers.items() if k in want}
    print("leg tickers from cache:", len(leg_tickers))
except FileNotFoundError:
    leg_tickers = {}
    for base in ["tape", "tape2"]:
        for d in ["2026-11-27", "2026-11-28", "2026-11-29"]:
            for f in glob.glob(f"{B}/tape-join-work/{base}/{d}/*.jsonl"):
                for line in open(f):
                    if "mve_selected_legs" not in line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    rid = rec.get("rfq", {}).get("id")
                    if rid in want and rid not in leg_tickers:
                        leg_tickers[rid] = rec["rfq"]["mve_selected_legs"]
        print(f"after {base}: {len(leg_tickers)}", flush=True)
    json.dump(leg_tickers, open(CACHE, "w"))
print("raw leg-ticker join: %d / %d" % (len(leg_tickers), len(want)))

MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
          "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
def event_code_to_game_key(ev):
    # KXNBAGAME-26NOV28BKNCHA -> nba:2026-11-28:BKN@CHA (last 3 = home, prior 3 = away)
    code = ev.rsplit("-", 1)[-1]
    yy = 2000 + int(code[:2]); mon = MONTHS[code[2:5]]; dd = int(code[5:7])
    teams = code[7:]
    return f"nba:{yy:04d}-{mon:02d}-{dd:02d}:{teams[:3]}@{teams[3:]}"

# ---------- Stage B draws per game
gm = json.load(open(f"{OUT}/gameline_model.json"))
resid = np.load(f"{OUT}/residual_pairs.npy")
game_draws = {}
for key, m in gm["mus"].items():
    if m is None:
        continue
    idx = rng.integers(0, len(resid), size=NDRAW)
    margin = m["mu_margin"] + resid[idx, 0]
    total = m["mu_total"] + resid[idx, 1]
    game_draws[key] = (margin, total)

def parse_game_key(gk):
    # nba:2026-11-28:PHI@HOU -> (date, away, home)
    parts = gk.split(":")
    away, home = parts[2].split("@")
    return parts[1], away, home

def gl_leg_hit_prob(leg, tick):
    """Model P(leg hits as sided) for a game-line leg, or None if unpriceable."""
    gk = leg["game_key"]
    if gk not in game_draws:
        return None
    margin, total = game_draws[gk]  # margin = home - away
    date, away, home = parse_game_key(gk)
    stat = leg["stat"]
    if stat == "total":
        over = total > leg["strike"]
        return float(over.mean() if leg["side"] == "yes" else (~over).mean())
    # team from ticker suffix: KXNBAGAME-...-BKN or KXNBASPREAD-...-BOS10
    team = None
    if tick:
        suf = tick["market_ticker"].rsplit("-", 1)[-1]
        team = re.match(r"([A-Z]+)", suf).group(1)
    if stat == "ml":
        if team is None:
            return None
        win = margin > 0 if team == home else margin < 0
        return float(win.mean() if leg["side"] == "yes" else (~win).mean())
    if stat == "spread":
        if team is None:
            return None
        tm = margin if team == home else -margin
        cover = tm > leg["strike"]
        return float(cover.mean() if leg["side"] == "yes" else (~cover).mean())
    return None

def gl_joint(legs, ticks):
    """Joint over game-line legs: shared draws within a game, independent across games."""
    by_game = {}
    for i, leg in enumerate(legs):
        by_game.setdefault(leg["game_key"], []).append(i)
    hit_share = np.ones(NDRAW)
    for gk, idxs in by_game.items():
        if gk not in game_draws:
            return None
        margin, total = game_draws[gk]
        date, away, home = parse_game_key(gk)
        ok = np.ones(NDRAW, dtype=bool)
        for i in idxs:
            leg = legs[i]
            tick = ticks[i] if ticks else None
            team = None
            if tick:
                team = re.match(r"([A-Z]+)", tick["market_ticker"].rsplit("-", 1)[-1]).group(1)
            if leg["stat"] == "total":
                h = total > leg["strike"]
            elif leg["stat"] == "ml":
                if team is None:
                    return None
                h = margin > 0 if team == home else margin < 0
            elif leg["stat"] == "spread":
                if team is None:
                    return None
                tm = margin if team == home else -margin
                h = tm > leg["strike"]
            else:
                return None
            if leg["side"] == "no":
                h = ~h
            ok &= h
        hit_share *= ok
    return float(hit_share.mean())

# ---------- Stage D copula for prop combos
corr = json.load(open(f"{OUT}/corr_classes.json"))
def rho_of(cls, default=0.0):
    return corr.get(cls, {}).get("rho", default)
STATMAP = {"points": "pts", "assists": "ast", "rebounds": "reb", "threes": "tpm"}
def leg_latent_key(leg):
    parts = leg["settle_key"].split("|")
    player, team, stat = parts[2], parts[3], parts[4]
    return (player, team, STATMAP.get(stat, stat))

def pair_rho(l1, l2):
    p1, t1, s1 = leg_latent_key(l1)
    p2, t2, s2 = leg_latent_key(l2)
    if l1["game_key"] != l2["game_key"]:
        return 0.0
    if p1 == p2:
        if s1 == s2:
            return 1.0
        a, b = sorted([s1, s2])
        return rho_of(f"same_player_{a}_{b}", 0.10)
    same_team = t1 == t2
    if s1 == s2:
        return rho_of(f"same_team_same_{s1}" if same_team else f"opp_same_{s1}", 0.0)
    a, b = sorted([s1, s2])
    return rho_of(f"same_team_{a}_{b}" if same_team else f"opp_{a}_{b}", 0.0)

def copula_joint(legs):
    k = len(legs)
    R = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            R[i, j] = R[j, i] = pair_rho(legs[i], legs[j])
    # nearest-PSD-lite: eigenvalue clip then rescale to unit diagonal
    w, V = np.linalg.eigh(R)
    w = np.clip(w, 0.02, None)
    R2 = (V * w) @ V.T
    d = np.sqrt(np.diag(R2))
    R2 = R2 / np.outer(d, d)
    L = np.linalg.cholesky(R2)
    z = rng.standard_normal((NDRAW, k)) @ L.T
    hit = np.ones(NDRAW, dtype=bool)
    for i, leg in enumerate(legs):
        t = norm.ppf(1 - leg["p_cons_yes"])
        h = z[:, i] > t
        if leg["side"] == "no":
            h = ~h
        hit &= h
    return float(hit.mean())

# ---------- settlements
settle = json.load(open(f"{OUT}/settlements_nov28.json"))
def norm_name(n):
    n = n.lower().replace("-", " ").replace(".", "").strip()
    for suf in [" jr", " sr", " ii", " iii", " iv"]:
        if n.endswith(suf):
            n = n[: -len(suf)]
    return n

def settle_leg(leg, tick):
    """True/False if settleable, else None."""
    gk = leg["game_key"]
    if gk not in settle:
        return None
    S = settle[gk]
    margin = S["final_home"] - S["final_away"]
    total = S["final_home"] + S["final_away"]
    date, away, home = parse_game_key(gk)
    if leg["family"] == "GAME_LINE":
        if leg["stat"] == "total":
            h = total > leg["strike"]
        else:
            team = None
            if tick:
                team = re.match(r"([A-Z]+)", tick["market_ticker"].rsplit("-", 1)[-1]).group(1)
            if team is None:
                return None
            if leg["stat"] == "ml":
                h = margin > 0 if team == home else margin < 0
            elif leg["stat"] == "spread":
                tm = margin if team == home else -margin
                h = tm > leg["strike"]
            else:
                return None
        return bool(h if leg["side"] == "yes" else not h)
    # prop leg
    parts = leg["settle_key"].split("|")
    player = norm_name(parts[2])
    stat = parts[4]
    pl = None
    for name, s in S["players"].items():
        if norm_name(name) == player:
            pl = s; break
    if pl is None:
        return None
    val = pl.get({"points": "pts", "rebounds": "reb", "assists": "ast",
                  "threes": "tpm", "steals": "stl", "pra": "pra"}.get(stat, ""))
    if val is None:
        return None
    h = val > leg["strike"]
    return bool(h if leg["side"] == "yes" else not h)

def fee(p):
    return 0.07 * p * (1 - p)

rows = []
for r in executed:
    legs = r["legs"]
    ticks = leg_tickers.get(r["rfq_id"])
    # align ticks to legs by (series, event game) -- order within a series group is NOT
    # guaranteed to match between the diag legs and mve_selected_legs
    tick_by_key = {}
    if ticks:
        for t in ticks:
            series = t["market_ticker"].split("-")[0]
            try:
                gk = event_code_to_game_key(t["event_ticker"])
            except Exception:
                gk = None
            tick_by_key.setdefault((series, gk), []).append(t)
    leg_ticks = []
    used = {}
    for leg in legs:
        key = (leg["series"], leg["game_key"])
        cand = tick_by_key.get(key, [])
        i = used.get(key, 0)
        leg_ticks.append(cand[i] if i < len(cand) else None)
        used[key] = i + 1
    sports = {l["sport"] for l in legs}
    fams = {l["family"] for l in legs}
    cls = "OTHER"
    if sports == {"nba"}:
        if fams == {"GAME_LINE"}:
            cls = "GL"
        elif fams == {"NBA_PROP"}:
            cls = "PROP"
        else:
            cls = "MIXED"
    model_yes = None
    if cls == "GL" and r["n_unpriced"] == 0:
        model_yes = gl_joint(legs, leg_ticks)
    elif cls == "PROP" and r["n_unpriced"] == 0:
        model_yes = copula_joint(legs)
    settled = None
    if sports == {"nba"}:
        leg_hits = [settle_leg(l, t) for l, t in zip(legs, leg_ticks)]
        if all(h is not None for h in leg_hits) and len(leg_hits) == r["n_legs_total"]:
            settled = bool(all(leg_hits))
    exec_no = r["exec_no"]
    exec_yes = 1 - exec_no
    old_fair_no = 1 - r["p_yes_cons"]
    out = {"rfq_id": r["rfq_id"], "cls": cls, "same_game": r["same_game"],
           "n_legs": r["n_legs_total"], "n_games": len({l["game_key"] for l in legs}),
           "n_unpriced": r["n_unpriced"], "exec_no": exec_no, "exec_yes": exec_yes,
           "cons_yes": r["p_yes_cons"], "old_fair_no": old_fair_no,
           "bar_no": r["no_bid"], "model_yes": model_yes,
           "model_fair_no": (1 - model_yes) if model_yes is not None else None,
           "settled_hit": settled}
    for tag, fair_no in [("model", out["model_fair_no"]), ("old", old_fair_no)]:
        if fair_no is not None and settled is not None:
            f_no = fee(exec_no)
            fire_no = (fair_no - exec_no) > f_no + 0.02
            out[f"{tag}_no_fire"] = bool(fire_no)
            out[f"{tag}_no_pnl"] = ((1 - settled) - exec_no - f_no) if fire_no else 0.0
            f_yes = fee(exec_yes)
            fire_yes = ((1 - fair_no) - exec_yes) > f_yes + 0.02
            out[f"{tag}_yes_fire"] = bool(fire_yes)
            out[f"{tag}_yes_pnl"] = ((settled) - exec_yes - f_yes) if fire_yes else 0.0
    rows.append(out)

df = pd.DataFrame(rows)
df.to_csv(f"{OUT}/repricing_output.csv", index=False)
print(df.cls.value_counts().to_string())
print("priced (model fair):", df.model_fair_no.notna().sum(), "| settled:", df.settled_hit.notna().sum())
print("priced+settled:", (df.model_fair_no.notna() & df.settled_hit.notna()).sum())
json.dump({"n_executed": len(df)}, open(f"{OUT}/repricing_summary.json", "w"))
