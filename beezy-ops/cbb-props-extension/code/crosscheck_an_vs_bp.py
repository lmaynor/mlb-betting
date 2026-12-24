"""Cross-check the Action Network NCAAB consensus close against the BettingPros library consensus close
on POINTS (the one market both sources carry for 2024-11 onward). Descriptive only.
Env: CBBEXT_BPPTS (dir of BP ncaab points day parquet), CBBEXT_WORK (work dir with outcomes + an_panel_pts)."""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("CBBEXT_RAW", "."); os.environ.setdefault("CBBEXT_AN", ".")
from build_data import norm_name, power_devig, imp  # noqa: E402

WORK = os.environ["CBBEXT_WORK"]
bp = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.environ["CBBEXT_BPPTS"] + "/*.parquet"))], ignore_index=True)
bp = bp[(bp.book == "Consensus") & (bp.is_open == False)].copy()  # noqa: E712
bp["p"] = imp(bp.odds)
piv = bp.pivot_table(index=["date", "event_id", "player", "line"], columns="side", values="p", aggfunc="first").reset_index().dropna(subset=["over", "under"])
piv["bp_p"] = power_devig(piv.over, piv.under)
piv["nk"] = piv.player.map(norm_name)
piv["gd"] = pd.to_datetime(piv.date)
out = pd.read_parquet(f"{WORK}/outcomes.parquet", columns=["athlete_id", "name", "game_id", "game_date"])
out["nk"] = out.name.map(norm_name)
an = pd.read_parquet(f"{WORK}/an_panel_pts.parquet")
an = an[an.snapshot == "close"].merge(out[["game_id", "athlete_id", "nk"]], on=["game_id", "athlete_id"])
m = an.merge(piv[["gd", "nk", "line", "bp_p"]].rename(columns={"line": "bp_line"}), left_on=["game_date", "nk"], right_on=["gd", "nk"], how="inner")
m = m.drop_duplicates(["game_id", "athlete_id", "bp_line"])
res = {"an_close_pts": int(len(an)), "joined_to_bp_consensus_close": int(m.groupby(["game_id", "athlete_id"]).ngroups)}
# restrict to BP row with same line, else nearest
same = m[np.isclose(m.line, m.bp_line)]
res["same_line_rows"] = int(len(same))
pl = m.groupby(["game_id", "athlete_id"]).ngroups
res["share_player_games_with_identical_line"] = float(same.groupby(["game_id", "athlete_id"]).ngroups / max(pl, 1))
d = (same.p_over_fair - same.bp_p)
res["same_line_dp_over_mean"] = float(d.mean()); res["same_line_dp_over_mae"] = float(d.abs().mean())
res["same_line_dp_over_p95_abs"] = float(d.abs().quantile(0.95)); res["corr_p"] = float(np.corrcoef(same.p_over_fair, same.bp_p)[0, 1])
res["an_close_mean_hold"] = float(an.hold.mean())
json.dump(res, open(f"{WORK}/crosscheck_an_vs_bp_points.json", "w"), indent=1)
print(json.dumps(res, indent=1))
