"""ITEM 7: reclassify the 41 rows dropped by the old realized-minutes screen
under the new pre-game status rules, and re-run the dependence check with
pre-game conditioning (exp_minutes instead of realized_minutes).

Reads the banked fit frame (fit.build_fit_frame) plus the T2 mixture bank's
pre-game flags (in_quarantine, reject_reason), which build_fit_frame does
not carry. Writes outputs/item7_screen_reclassification.json.
"""
import json
import os

import pandas as pd

import config
import dependence_check
import fit
import pregame_status

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs",
                   "item7_screen_reclassification.json")
OLD_DEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs",
                       "dependence_check.json")


def main() -> None:
    with open(OLD_DEP) as fh:
        old = json.load(fh)
    old_ids = old["nonfinite_screen"]["dropped_row_ids"]
    old_keys = {(int(r["game_id"]), int(r["person_id"])) for r in old_ids}

    df = fit.build_fit_frame()
    # Join the T2 bank's pre-game flags (not carried by build_fit_frame).
    t2 = pd.read_parquet(config.T2_MIXTURE_PATH,
                         columns=["game_id", "person_id", "in_quarantine",
                                  "reject_reason"])
    df = df.merge(t2, on=["game_id", "person_id"], how="left",
                  suffixes=("", "_t2"))
    for c in ("in_quarantine_t2",):
        if c in df.columns:
            df["in_quarantine"] = df[c]
            df = df.drop(columns=[c])
    if "reject_reason_t2" in df.columns:
        df["reject_reason"] = df["reject_reason_t2"]
        df = df.drop(columns=["reject_reason_t2"])

    # Join the banked pre-game injury/status (official reports, operative
    # report = newest at or before tip - 30 min; MOD-34 bank rule).
    df = pregame_status.attach_pregame_status(
        df, config.TEAM_GAME_PATH, config.TEAM_MAP_PATH, config.PERSON_MAP_PATH)
    status_by_key = {(int(g), int(p)): s for g, p, s in
                     zip(df["game_id"], df["person_id"], df["pregame_status"])}
    kept, report = dependence_check.pregame_status_screen(df)
    kept_keys = {(int(g), int(p)) for g, p in zip(kept["game_id"], kept["person_id"])}

    restored = sorted(old_keys & kept_keys)
    excluded = sorted(old_keys - kept_keys)
    payload = {
        "item": "ITEM 7 screen reclassification (MOD-47)",
        "old_screen": {"n_rows_in": old["nonfinite_screen"]["n_rows_in"],
                       "n_dropped": old["nonfinite_screen"]["n_rows_dropped"],
                       "reason_field": "realized_minutes (post-outcome)"},
        "new_screen_on_fit_frame": report,
        "reclassification_of_the_41": {
            "n_previously_dropped": len(old_keys),
            "n_restored_to_evaluation_set": len(restored),
            "n_excluded_on_pregame_grounds": len(excluded),
            "excluded_keys": [{"game_id": g, "person_id": p,
                               "pregame_status": status_by_key.get((g, p))}
                              for g, p in excluded],
            "pregame_status_of_the_41": {
                f"{g}|{p}": status_by_key.get((g, p))
                for g, p in sorted(old_keys)},
            "note": ("Statuses are from the banked official injury reports "
                     "(pregame_status.attach_pregame_status; operative "
                     "report = newest at or before tip - 30 min). Rows "
                     "listed Out are excluded under R1; Questionable / "
                     "Available / not-listed rows are restored. All 41 "
                     "also carry finite pre-game inputs, in_quarantine="
                     "False and no T2 reject_reason."),
        },
    }

    # Dependence check re-run under the new screen + pre-game conditioning.
    dep = dependence_check.run_dependence_check(df)
    payload["dependence_check_pregame_conditioning"] = dep
    payload["dependence_check_old_conditioning_for_comparison"] = {
        "n": old["n"], "raw_corr": old["raw_corr"],
        "cond_corr": old["cond_corr"],
        "variance_ratio_overall": old["variance_ratio_overall"],
        "conditioning": ["realized_minutes", "t1_pace", "t1_pts"],
    }
    with open(OUT, "w") as fh:
        json.dump(payload, fh, indent=2)
    print(json.dumps({k: payload[k] for k in
                      ("reclassification_of_the_41",)}, indent=2)[:800])
    print("new screen:", report["n_rows_in"], "in,", report["n_rows_dropped"],
          "dropped, per-rule", report["per_rule_counts"])
    print("dep (pregame cond): n=%d raw=%.4f cond=%.4f vr=%.4f" %
          (dep["n"], dep["raw_corr"], dep["cond_corr"], dep["variance_ratio_overall"]))


if __name__ == "__main__":
    main()
