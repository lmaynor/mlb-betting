"""Test 2: regrade Mani's NBA picks at BettingPros cross-book median (consensus) prices.

Match key: slate date (parquet file date) + normalized player + exact line + side.
Consensus price: median American odds across book_kind == 'book' rows at that exact
player/line/side (dedupe per book, last update wins). His published result (W/L/P/V)
is carried over unchanged -- same line, so the outcome is identical; only price changes.
Pushes/voids grade 0u and are excluded from risked, matching his convention.
"""
import re, unicodedata
import numpy as np
import pandas as pd

LOG = pd.read_csv('/home/hatch/workspace/beezy/projexions-nba-log-2026-11-27.csv')
DATA = '/home/hatch/workspace/beezy/projexions-test-data'
FAM = {'AST': 'assists', '3PM': 'threes'}

def norm(name):
    s = unicodedata.normalize('NFKD', str(name)).encode('ascii', 'ignore').decode()
    s = s.lower().replace('.', ' ').replace("'", '').replace('-', ' ')
    toks = [t for t in s.split() if t not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return ' '.join(toks)

def dec(o):
    return 1 + o / 100 if o > 0 else 1 + 100 / abs(o)

def payout(odds, result):
    if result == 'W':
        return dec(odds) - 1
    if result == 'L':
        return -1.0
    return 0.0

LOG['pkey'] = LOG.player.map(norm)
LOG['side_l'] = LOG.side.str.lower()

rows = []
for (date, fam), g in LOG.groupby(['date', 'market']):
    bp = pd.read_parquet(f"{DATA}/{FAM[fam]}/{date}.parquet")
    bp = bp[bp.book_kind == 'book'].copy()
    bp['pkey'] = bp.player.map(norm)
    bp['updated'] = pd.to_datetime(bp.updated)
    # last update per (player, line, side, book)
    bp = bp.sort_values('updated').drop_duplicates(['pkey', 'line', 'side', 'book'], keep='last')
    # Median in DECIMAL space: averaging American odds across the -100/+100 break
    # is meaningless (e.g. median of -103 and +100 would be "-1.5", not a price).
    bp['dec'] = [dec(o) for o in bp.odds]
    med = (bp.groupby(['pkey', 'line', 'side']).dec.median().reset_index()
             .rename(columns={'dec': 'cons_dec', 'side': 'bp_side'}))
    nbooks = (bp.groupby(['pkey', 'line', 'side']).book.nunique().reset_index()
                .rename(columns={'book': 'n_books', 'side': 'bp_side'}))
    m = g.merge(med, left_on=['pkey', 'line', 'side_l'], right_on=['pkey', 'line', 'bp_side'],
                how='left').merge(nbooks, left_on=['pkey', 'line', 'side_l'],
                                  right_on=['pkey', 'line', 'bp_side'], how='left')
    rows.append(m)
out = pd.concat(rows, ignore_index=True)
out['matched'] = out.cons_dec.notna()
assert out.loc[out.matched, 'cons_dec'].between(1.01, 30).all(), "consensus decimal out of range"
out['his_units'] = [payout(o, r) for o, r in zip(out.odds, out.result)]
out['cons_units'] = [(d - 1) if r == 'W' else (-1.0 if r == 'L' else 0.0) if m else np.nan
                     for d, r, m in zip(out.cons_dec, out.result, out.matched)]
# consensus price back in American terms for reporting
out['cons_odds'] = [round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1)) if m else np.nan
                    for d, m in zip(out.cons_dec, out.matched)]

def summ(g):
    n = len(g); w = (g.result == 'W').sum(); l = (g.result == 'L').sum()
    risked = w + l
    hu = g.his_units.sum()
    r = dict(n=n, rec=f"{w}-{l}-{n-w-l}", risked=int(risked), his_units=round(hu, 2),
             his_roi=round(100 * hu / risked, 2) if risked else None)
    gm = g[g.matched]
    if len(gm):
        wm = (gm.result == 'W').sum(); lm = (gm.result == 'L').sum(); rm = wm + lm
        hum = gm.his_units.sum(); cum = gm.cons_units.sum()
        r.update(matched=len(gm), share=round(100 * len(gm) / n, 1),
                 his_units_on_matched=round(hum, 2),
                 his_roi_on_matched=round(100 * hum / rm, 2) if rm else None,
                 cons_units=round(cum, 2),
                 cons_roi=round(100 * cum / rm, 2) if rm else None,
                 premium_pp=round(100 * hum / rm - 100 * cum / rm, 2) if rm else None,
                 median_books=float(gm.n_books.median()))
    return r

print("POOLED      :", summ(out))
for mk in ['AST', '3PM']:
    print(f"{mk} ALL     :", summ(out[out.market == mk]))
EXCH = {'Polymarket', 'Novig', 'Prophet X'}
out['vgroup'] = np.where(out.venue.isin(EXCH), 'Exchanges', 'Sportsbooks')
for mk in ['AST', '3PM']:
    for vg in ['Exchanges', 'Sportsbooks']:
        print(f"{mk} {vg:11s}:", summ(out[(out.market == mk) & (out.vgroup == vg)]))

un = out[~out.matched]
print("\nUnmatched:", len(un), "of", len(out))
print(un.groupby(['market']).size())
print(un[['date', 'market', 'player', 'side', 'line', 'odds', 'result', 'venue']].to_string())
out.to_csv('/home/hatch/workspace/beezy/projexions-nba-regrade-2026-11-27.csv', index=False)
