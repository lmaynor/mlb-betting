#!/usr/bin/env python3
"""Pull Torvik's published team-results tables for seasons ending 2019..2027.

Source discovery (Dec 2, 2026): barttorvik.com serves exactly one plain-HTTP
table family, https://barttorvik.com/{year}_team_results.csv (adjusted
offense/defense, tempo, barthag, SOS, WAB). Every other candidate CSV name
302-redirects, and the HTML pages (team pages with shot splits, factor
tables) sit behind a JavaScript browser-verification page that we do not
bypass. The 2019..2026 files pulled here are byte-identical to the copies
banked earlier under ~/workspace/beezy/cbb/torvik/ (md5-verified for 2025);
2027 is the current partial season and is new.

Writes torvik/{year}_team_results.csv + torvik/manifest.json (sha256).
Declared UA per workspace convention.
"""
import hashlib
import json
import urllib.request
from pathlib import Path

UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
OUT = Path(__file__).resolve().parent.parent / "torvik"
YEARS = list(range(2019, 2028))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for y in YEARS:
        url = f"https://barttorvik.com/{y}_team_results.csv"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        path = OUT / f"{y}_team_results.csv"
        path.write_bytes(data)
        manifest[str(y)] = {
            "url": url,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "rows": data.decode("utf-8").count("\n") - 1,
        }
        print(y, manifest[str(y)]["bytes"], manifest[str(y)]["rows"])
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print("wrote", OUT / "manifest.json")


if __name__ == "__main__":
    main()
