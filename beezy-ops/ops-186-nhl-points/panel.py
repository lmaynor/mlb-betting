"""OPS-186 grading panel from the BettingPros NHL points library.

Rules (PREREG / Q5): book_kind == 'book' only; within (player, game, book)
require a two-sided quote on the same line and select the rung minimizing
|log(dec_over/dec_under)|; across books take the modal selected line after
skin dedupe; >= 2 independent books; per-book two-side de-vig, then the
cross-book median. Join on player_id + game_date only. Light by design:
streams daily files for the requested window only.
"""
import glob
import os

import numpy as np
import pandas as pd

import config


def _skin(book: str) -> str:
    return config.SKIN_FAMILIES.get(str(book).lower().replace(" ", ""), str(book).lower())


def build_panel(start: str, end: str, bp_dir: str) -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(os.path.join(bp_dir, "*.parquet")))
             if start <= os.path.basename(f)[:10] <= end]
    frames = []
    for f in files:
        d = pd.read_parquet(f, columns=["date", "player_id", "player", "line",
                                        "side", "book", "book_kind", "odds"])
        if len(d):
            frames.append(d)
    raw = pd.concat(frames, ignore_index=True)
    raw = raw[raw["book_kind"] == config.BOOK_KIND_REQUIRED].copy()
    raw["dec"] = np.where(raw["odds"] > 0, 1 + raw["odds"] / 100.0,
                          1 + 100.0 / (-raw["odds"]))
    raw["game_date"] = raw["date"].astype(str).str[:10]
    # two-sided pairs within (player, game, book, line)
    piv = raw.pivot_table(index=["game_date", "player_id", "player", "book", "line"],
                          columns="side", values="dec", aggfunc="last").reset_index()
    piv = piv.dropna(subset=["over", "under"])
    piv["skew"] = (np.log(piv["over"] / piv["under"])).abs()
    piv["p_over_devig"] = (1 / piv["over"]) / (1 / piv["over"] + 1 / piv["under"])
    # main-line selector: closest to even within (player, game, book)
    idx = piv.groupby(["game_date", "player_id", "book"])["skew"].idxmin()
    sel = piv.loc[idx].copy()
    sel["skin"] = sel["book"].map(_skin)
    sel = sel.sort_values("skew").drop_duplicates(
        ["game_date", "player_id", "skin"])  # one vote per skin family
    # modal line across independent books
    modal = (sel.groupby(["game_date", "player_id", "line"]).size()
             .rename("votes").reset_index()
             .sort_values(["game_date", "player_id", "votes"],
                          ascending=[True, True, False]))
    modal = modal.drop_duplicates(["game_date", "player_id"])
    sel = sel.merge(modal[["game_date", "player_id", "line"]],
                    on=["game_date", "player_id", "line"])
    panel = (sel.groupby(["game_date", "player_id", "player", "line"])
             .agg(p_mkt=("p_over_devig", "median"),
                  n_books=("skin", "nunique")).reset_index())
    panel = panel[panel["n_books"] >= config.MIN_INDEPENDENT_BOOKS]
    return panel.sort_values(["game_date", "player_id"]).reset_index(drop=True)


if __name__ == "__main__":
    import sys
    start, end, out = sys.argv[1], sys.argv[2], sys.argv[3]
    p = build_panel(start, end, os.path.expanduser(config.BP_POINTS_DIR))
    p.to_parquet(out, index=False)
    print(f"panel rows={len(p)} -> {out}")
    print(p.groupby(p["game_date"] < "2026-02-01").size())
