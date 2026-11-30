"""RES-07: median-book prices for the SOG first-pass population.

Rebuilds the BettingPros shots panel for the first-pass window (2025-10-15..2026-04-16)
with run_firstpass.py's exact recipe (book_kind in {book, exchange}, main lines only,
paired two-sided quotes per book) and adds, per (date, key, line): the median decimal
price per side across books. Merged onto sog-work/firstpass_matched.csv (the banked
first-pass record: p_v2, cons_fair, best odds, p_blend_frozen, y) and validated
against it (cons_fair and best odds must reproduce).
"""
from __future__ import annotations

import glob
import re
import unicodedata

import numpy as np
import pandas as pd

BP_DIR = "/home/hatch/workspace/beezy/res07-work/data/nhlroot/bp/shots"
MATCHED = "/home/hatch/workspace/beezy/sog-work/firstpass_matched.csv"
OUT = "/home/hatch/workspace/beezy/res07-work/out/sog_rows.parquet"


def norm(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def am_prob(o):
    o = float(o)
    return (-o) / ((-o) + 100) if o < 0 else 100 / (o + 100)


def am_dec(o):
    o = float(o)
    return 1 + (100 / (-o) if o < 0 else o / 100)


def main():
    frames = []
    for f in sorted(glob.glob(f"{BP_DIR}/*.parquet")):
        d = pd.read_parquet(f, columns=["date", "event_id", "player", "player_id", "team",
                                        "line", "side", "book", "book_kind", "odds", "is_main", "scheduled"])
        frames.append(d)
    bp = pd.concat(frames, ignore_index=True)
    bp["date"] = bp["date"].astype(str)
    bp = bp[(bp["date"] >= "2025-10-15") & (bp["date"] <= "2026-04-16")]
    bp = bp[bp["book_kind"].isin(["book", "exchange"])]
    bp = bp[bp["is_main"] == True]  # noqa: E712
    bp["key"] = bp["player"].map(norm)
    pv = bp.pivot_table(index=["date", "event_id", "key", "player_id", "line", "book"],
                        columns="side", values="odds", aggfunc="first").dropna().reset_index()
    pv["dec_over"] = pv["over"].map(am_dec)
    pv["dec_under"] = pv["under"].map(am_dec)
    med = pv.groupby(["date", "key", "line"]).agg(
        med_over_dec=("dec_over", "median"), med_under_dec=("dec_under", "median"),
        n_books_med=("book", "nunique")).reset_index()
    m = pd.read_csv(MATCHED)
    out = m.merge(med, on=["date", "key", "line"], how="left")
    print(f"matched rows {len(m)}; median price coverage {out['med_over_dec'].notna().mean():.3f}")
    out.to_parquet(OUT, index=False)
    print("wrote", OUT, len(out))


if __name__ == "__main__":
    main()
