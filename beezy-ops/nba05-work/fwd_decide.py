"""NBA-05 forward decision/closing extraction (vectorized).

Per (event, player, stat): decision snapshot = FIRST pre-tip snapshot whose modal line is
consensus-eligible (>=3 non-DFS books two-sided at the line); closing snapshot = LAST pre-tip
snapshot quoting the DECISION line with >=2 books. Mirrors the production consensus rule
(de-vigged median fair, modal line) and book classes (ev/props.py DFS_BOOKS / OFFSHORE_BOOKS).
Output: work_fwd/decision.parquet
"""
import json
import numpy as np
import pandas as pd

B = "/home/hatch/workspace/beezy/nba05-work"
DFS = {"sleeper", "underdog", "prizepicks", "dabble", "betr", "fliff"}

def dec(am):
    am = np.asarray(am, dtype=float)
    return 1.0 + np.where(am > 0, am / 100.0, 100.0 / np.abs(am))

q = pd.read_parquet(f"{B}/work_fwd/quotes_long.parquet")
q = q[~q["book"].isin(DFS)].copy()
io, iu = 1.0 / dec(q.over_am), 1.0 / dec(q.under_am)
q["fair"] = io / (io + iu)
q = q[q.ts < q.commence].reset_index(drop=True)
print("pre-tip non-DFS rows:", len(q), flush=True)
G = ["event_id", "player", "stat"]

cnt = (q.groupby(G + ["ts", "line"], as_index=False)
         .agg(n_books=("book", "nunique"), med_fair=("fair", "median")))
cnt["tiebreak"] = (cnt.med_fair - 0.5).abs()
cnt = cnt.sort_values(G + ["ts", "n_books", "tiebreak", "line"],
                      ascending=[True] * 4 + [False, True, True], kind="mergesort")
modal = cnt.drop_duplicates(subset=G + ["ts"], keep="first")[G + ["ts", "line", "n_books"]]
modal = modal.rename(columns={"line": "modal_line", "n_books": "modal_books"})
print("group-snapshots:", len(modal), flush=True)

elig = modal[modal.modal_books >= 3]
first = elig.groupby(G, as_index=False).ts.min().rename(columns={"ts": "dec_ts"})
decis = first.merge(modal, left_on=G + ["dec_ts"], right_on=G + ["ts"], how="left").drop(columns=["ts"])
decis = decis.rename(columns={"modal_line": "line", "modal_books": "n_books"})
print("decision groups:", len(decis), flush=True)

dq = q.merge(decis[G + ["dec_ts", "line"]], on=G, how="inner")
dq = dq[dq.ts == dq.dec_ts].drop_duplicates(subset=G + ["book"])
dq["bq"] = [{"book": b, "over_am": int(o), "under_am": int(u), "fair": float(f)}
            for b, o, u, f in zip(dq.book, dq.over_am, dq.under_am, dq.fair)]
dec_agg = dq.groupby(G, as_index=False).agg(
    book_quotes=("bq", lambda s: json.dumps(list(s))),
    p_mkt=("fair", "median"))

qc = q.merge(decis[G + ["line"]].rename(columns={"line": "dec_line"}), on=G, how="inner")
qc = qc[qc.line == qc.dec_line]
cb = qc.groupby(G + ["ts"], as_index=False).agg(nb=("book", "nunique"))
cb = cb[cb.nb >= 2]
last = cb.groupby(G, as_index=False).ts.max().rename(columns={"ts": "close_ts"})
cq = qc.merge(last, on=G, how="inner")
cq = cq[cq.ts == cq.close_ts].drop_duplicates(subset=G + ["book"])
cq["bq"] = [{"book": b, "over_am": int(o), "under_am": int(u), "fair": float(f)}
            for b, o, u, f in zip(cq.book, cq.over_am, cq.under_am, cq.fair)]
close_agg = cq.groupby(G, as_index=False).agg(
    close_quotes=("bq", lambda s: json.dumps(list(s))))

meta = q.groupby(G, as_index=False).agg(commence=("commence", "first"), home=("home", "first"),
                                        away=("away", "first"), n_snapshots=("ts", "nunique"))
d = (decis.merge(dec_agg, on=G, how="left")
          .merge(close_agg, on=G, how="left")
          .merge(meta, on=G, how="left"))
d["game_date_utc"] = d.commence.dt.strftime("%Y-%m-%d")
d = d.merge(last, on=G, how="left")
d.to_parquet(f"{B}/work_fwd/decision.parquet", index=False)
print("decision rows:", len(d), "| with closing:", int(d.close_quotes.notna().sum()))
print("by stat:", d.stat.value_counts().to_dict())
print("game days:", d.game_date_utc.nunique(), d.game_date_utc.min(), "->", d.game_date_utc.max())
