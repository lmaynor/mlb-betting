"""Concatenate Action Network NCAAB prop day files (fetch_inputs.sh) into one parquet per market."""
import glob, sys
import pandas as pd
s = sys.argv[1]
for m in ["assists", "threes", "points", "rebounds"]:
    fs = sorted(glob.glob(f"{s}/an/{m}/*.parquet"))
    d = pd.concat([pd.read_parquet(f) for f in fs if pd.read_parquet(f).shape[0] > 0], ignore_index=True)
    d.to_parquet(f"{s}/an_{m}.parquet", index=False)
    print(m, len(fs), len(d), d.date.min(), d.date.max())
