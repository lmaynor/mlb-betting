"""Grading panel from the raw BettingPros threes library (PREREG rules):
book_kind == 'book' only, main lines, closest-to-even per player-game-book,
skins deduped, >= 2 independent books, two-side de-vig, player_id + date
join only, priced DNPs kept (actual joined from hoopR; DNP = actual 0)."""
from __future__ import annotations
import numpy as np
import pandas as pd

SKIN_PARENTS = {"draftkings": "draftkings", "fanduel": "fanduel", "betmgm": "betmgm",
                "caesars": "caesars", "fanatics": "fanatics", "hard rock": "hardrock"}

def _parent(book: str) -> str:
    b = str(book).lower()
    for k, v in SKIN_PARENTS.items():
        if k in b:
            return v
    return b

def build_panel(bp: pd.DataFrame, outcomes: pd.DataFrame) -> pd.DataFrame:
    df = bp[(bp["book_kind"] == "book") & (bp["is_main"])].copy()
    df["parent"] = df["book"].map(_parent)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    # closest-to-even line per player-game-book-parent: odds nearest -110 both sides
    df["dist_even"] = (df["odds"].astype(float) + 110).abs()
    df = df.sort_values("dist_even")
    # keep over+under rows of the modal line per key
    keys = ["player_id", "date", "parent"]
    modal = (df.groupby(keys + ["line"]).size().rename("n").reset_index()
               .sort_values("n", ascending=False).drop_duplicates(keys))
    df = df.merge(modal[keys + ["line"]], on=keys + ["line"])
    df = df.drop_duplicates(keys + ["side"], keep="first")
    piv = df.pivot_table(index=["player_id", "date"], columns="side",
                         values="odds", aggfunc="first")
    books = df.groupby(["player_id", "date"])["parent"].nunique().rename("n_books")
    line = df.groupby(["player_id", "date"])["line"].agg(lambda s: s.mode().iloc[0]).rename("line")
    panel = pd.concat([piv, books, line], axis=1).reset_index()
    panel = panel.dropna(subset=["over", "under"])
    panel = panel[panel["n_books"] >= 2]
    io = 1.0 / (1.0 + 100.0 / np.where(panel["over"] < 0, -panel["over"], 1)) \
        if False else np.where(panel["over"] > 0, 100.0 / (panel["over"] + 100.0),
                               -panel["over"] / (-panel["over"] + 100.0))
    iu = np.where(panel["under"] > 0, 100.0 / (panel["under"] + 100.0),
                  -panel["under"] / (-panel["under"] + 100.0))
    panel["p_open"] = io / (io + iu)          # two-side normalization de-vig
    out = panel.merge(outcomes, on=["player_id", "date"], how="inner")  # player_id + date ONLY
    out["y_open"] = (out["actual_3pm"] > out["line"]).astype(int)
    return out
