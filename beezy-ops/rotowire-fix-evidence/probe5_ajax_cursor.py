"""Diagnostic probes (2 requests, paced): does the archive AJAX work when the initial
cursor is seeded from the player page's data-last-update-time attribute, the way the
Nov 11 historic-prose check paged Embiid's archive? Uses the cursor banked in
raw/5700/page.html (no new page fetch) and the module's HEADERS."""
import json
import re
import time

import requests

HEADERS = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")}
AJAX = "https://www.rotowire.com/basketball/ajax/get-more-updates.php"
page = open("/tmp/rw_page.html", encoding="utf-8", errors="replace").read()
cursor = re.search(r'data-last-update-time="([^"]+)"', page).group(1)
num = re.search(r'data-num-updates="([^"]+)"', page).group(1)
print("page cursor:", cursor, "| page data-num-updates:", num)

s = requests.Session()
out = {"initial_cursor_from_page": cursor}
for step in (1, 2):
    r = s.get(AJAX, params={"type": "player", "itemID": 5700,
                            "lastUpdateTime": cursor, "numUpdates": 100},
              headers=HEADERS, timeout=30)
    payload = r.json()
    html = payload.get("updatesHTML") or ""
    rec = {"step": step, "status": r.status_code, "bytes": len(r.content),
           "keys": sorted(payload.keys()), "error": payload.get("error"),
           "news_update_blocks": html.count('class="news-update'),
           "newLastUpdateTime": payload.get("newLastUpdateTime"),
           "noMoreUpdates": payload.get("noMoreUpdates")}
    out[f"call{step}"] = rec
    print(rec)
    with open(f"/home/hatch/workspace/beezy/rotowire-fix-evidence/probe5_ajax_step{step}.json", "w") as fh:
        fh.write(r.text)
    cursor = payload.get("newLastUpdateTime")
    if not cursor or payload.get("noMoreUpdates"):
        break
    time.sleep(3.0)
with open("/home/hatch/workspace/beezy/rotowire-fix-evidence/probe5_summary.json", "w") as fh:
    json.dump(out, fh, indent=1)
