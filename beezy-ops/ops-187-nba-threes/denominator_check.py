"""Independent DNP-denominator verification (ITEM 2, Dec 11, 2026).

Proves the crosswalk/grader join does not drop lined DNP or 0-minute
players from the denominator:
  1. lined-n on the augmented panel alone, dev and frozen-holdout windows;
  2. lined-n after fit_grade._load() (crosswalk + features inner merge);
  3. a left join of every panel row onto the crosswalk (0 rows unmatched);
  4. direct survival evidence: merged rows whose own-game box-score flag
     is_dnp is True (priced players who did not play that game), and the
     crosswalk rows matched via the registry + joined-panel route (no
     box-score appearance), with their panel rows traced into the merge.
Writes outputs/denominator_check.json and prints it.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import config, fit_grade

OUT = Path(__file__).parent / "outputs"

def main():
    panel = pd.read_parquet(fit_grade.AUG_PANEL)
    panel["date"] = pd.to_datetime(panel["date"]).dt.date
    dev_m = (panel["date"] >= config.DEV_START) & (panel["date"] <= config.DEV_END)
    hold_m = (panel["date"] >= config.HOLDOUT_START) & (panel["date"] <= config.HOLDOUT_END)
    res = {"panel_total": int(len(panel)),
           "panel_dev_lined_n": int(dev_m.sum()),
           "panel_holdout_lined_n": int(hold_m.sum())}
    xw = pd.read_parquet(fit_grade.XWALK)
    res["crosswalk_bp_ids"] = int(xw["bp_player_id"].nunique())
    res["crosswalk_matched"] = int((xw["status"] == "matched").sum())
    left = panel.merge(xw.loc[xw["status"] == "matched", ["bp_player_id", "espn_athlete_id"]],
                       left_on="player_id", right_on="bp_player_id", how="left")
    res["panel_rows_unmatched_by_crosswalk"] = int(left["espn_athlete_id"].isna().sum())
    res["crosswalk_match_basis_counts"] = {
        str(k): int(v) for k, v in xw["match_basis"].value_counts(dropna=False).items()}
    merged = fit_grade._load()
    mdev = merged[(merged["date"] >= config.DEV_START) & (merged["date"] <= config.DEV_END)]
    mhold = merged[(merged["date"] >= config.HOLDOUT_START) & (merged["date"] <= config.HOLDOUT_END)]
    res["merged_total"] = int(len(merged))
    res["merged_dev_lined_n"] = int(len(mdev))
    res["merged_holdout_lined_n"] = int(len(mhold))
    if "is_dnp" in merged.columns:
        res["merged_dev_is_dnp_rows"] = int(mdev["is_dnp"].sum())
        res["merged_holdout_is_dnp_rows"] = int(mhold["is_dnp"].sum())
        res["merged_total_is_dnp_rows"] = int(merged["is_dnp"].sum())
    # players matched with NO box-score appearance on panel games: their
    # panel rows must still be in the merged frame via the features route
    nb = xw[xw["match_basis"] == "registry_plus_joined_panel"]
    res["no_box_appearance_players"] = [
        {"bp_player_id": int(r.bp_player_id), "espn_athlete_id": int(r.espn_athlete_id),
         "panel_rows": int((panel["player_id"] == r.bp_player_id).sum()),
         "merged_rows": int((merged["player_id"] == r.bp_player_id).sum())}
        for r in nb.itertuples()]
    res["shard_columns_present"] = bool(any(c.startswith("shard_") for c in merged.columns))
    # Raw box-score truth, independent of the features frame: for every
    # panel row, look up (game_id, ESPN athlete) in the hoopR box scores.
    import glob, os
    import crosswalk as _xw
    bp2espn = _xw.load_mapping(str(fit_grade.XWALK))
    box = pd.concat([pd.read_parquet(f, columns=["game_id", "athlete_id",
                                                 "minutes", "did_not_play"])
                     for f in sorted(glob.glob(os.path.expanduser(
                         config.BOX_DIR) + "/*.parquet"))], ignore_index=True)
    box = box.drop_duplicates(["game_id", "athlete_id"]).set_index(
        ["game_id", "athlete_id"])
    espn = panel["player_id"].map(bp2espn)
    keys = list(zip(panel["game_id"].astype(int), espn.astype(int)))
    hit = box.reindex(keys)
    dnp_mask = (hit["did_not_play"] == True) | (hit["minutes"].fillna(0) == 0)  # noqa: E712
    res["panel_rows_boxscore_dnp_or_zero_min"] = int(dnp_mask.sum())
    res["panel_rows_no_boxscore_entry"] = int(hit["minutes"].isna().sum())
    keep_keys = set(zip(merged["player_id"], merged["date"]))
    all_dnp = panel[dnp_mask.values]
    res["merged_total_dnp_or_zero_min_rows_survived"] = int(sum(
        (int(r.player_id), r.date) in keep_keys for r in all_dnp.itertuples()))
    for nm, m in (("dev", dev_m), ("holdout", hold_m)):
        sub_dnp = panel[m & dnp_mask.values]
        survived = sum((int(r.player_id), r.date) in keep_keys for r in sub_dnp.itertuples())
        res[f"panel_{nm}_dnp_or_zero_min_rows"] = int(len(sub_dnp))
        res[f"merged_{nm}_dnp_or_zero_min_rows_survived"] = int(survived)
    (OUT / "denominator_check.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=2, default=str))
    return 0

if __name__ == "__main__":
    sys.exit(main())
