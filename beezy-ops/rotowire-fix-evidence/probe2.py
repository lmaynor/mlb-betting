"""Route-discovery probes, round 2: fetch the nav + player-panel JS and save for endpoint mining."""
import time, json, os
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA}
OUT = os.path.expanduser("~/workspace/beezy/rotowire-fix-evidence")
s = requests.Session()

probes = [
    ("nav_js", "https://www.rotowire.com/nav/assets/nav.js?v=20260926190735"),
    ("player_panel_js", "https://www.rotowire.com/inc/player-panel/assets/player-panel.js?v=20260925145241"),
]
results = []
for i, (name, url) in enumerate(probes):
    if i:
        time.sleep(2.5)
    try:
        r = s.get(url, headers=HEADERS, timeout=60)
        body = r.text or ""
        path = os.path.join(OUT, f"probe2_{name}.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        results.append({"name": name, "status": r.status_code, "bytes": len(body), "saved": path})
    except Exception as e:
        results.append({"name": name, "error": f"{type(e).__name__}: {e}"})
print(json.dumps(results, indent=1))
