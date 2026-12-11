"""Diagnostics: per-book two-way open availability + fit_weights debug (rebounds)."""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, "/home/hatch/workspace/beezy/prop-witness-weights")

from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.library_io import load_series
from study import DEDUP, two_way

cols = ["date", "event_id", "scheduled", "season_type", "player_id", "line", "side",
        "book_id", "book", "book_kind", "odds", "is_open", "updated"]
raw = load_series("nba/props/rebounds", columns=cols)
raw = raw[raw["season_type"].astype(str).str.upper() == "REG"].copy()
raw["odds"] = pd.to_numeric(raw["odds"], errors="coerce")
raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
raw = raw[raw["odds"].notna() & raw["line"].notna() & (raw["odds"].abs() >= 100)]
raw = apply_parent_book_map(raw, DEDUP)
raw["upd_utc"] = pd.to_datetime(raw["updated"], utc=True, errors="coerce", format="mixed")
raw["is_open"] = raw["is_open"].fillna(False).astype(bool)

print("raw rows by parent book / kind:")
print(raw.groupby(["parent_book_name", "book_kind"]).size().unstack(fill_value=0).to_string())

op = raw[raw["is_open"]]
print("\nis_open rows by book:")
print(op.groupby("parent_book_name").size().sort_values(ascending=False).to_string())
print("\nis_open sides by book (over/under counts):")
print(op.assign(side=op["side"].astype(str).str.lower()).groupby(["parent_book_name", "side"]).size().unstack(fill_value=0).to_string())

tw = two_way(op, "first")
print("\ntwo-way opens (any line) by book:")
print(tw.groupby("parent_book_name").size().sort_values(ascending=False).to_string())
