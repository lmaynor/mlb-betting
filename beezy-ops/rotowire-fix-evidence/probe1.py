"""Route-discovery probes, round 1. Anonymized headers exactly as the merged module sends."""
import time, json, os
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA}
OUT = os.path.expanduser("~/workspace/beezy/rotowire-fix-evidence")
s = requests.Session()

probes = [
    ("player_page_embiid", "https://www.rotowire.com/basketball/player/joel-embiid-3572", None),
    ("sitemap", "https://www.rotowire.com/sitemap.xml", None),
    ("search_php", "https://www.rotowire.com/search.php", {"query": "Joel Embiid"}),
    ("players_php", "https://www.rotowire.com/basketball/players.php", None),
]
results = []
for i, (name, url, params) in enumerate(probes):
    if i:
        time.sleep(2.5)
    try:
        r = s.get(url, params=params, headers=HEADERS, timeout=30)
        body = r.text or ""
        path = os.path.join(OUT, f"probe1_{name}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        results.append({"name": name, "url": r.url, "status": r.status_code,
                        "bytes": len(body), "ctype": r.headers.get("Content-Type"),
                        "player_links": body.count("/basketball/player/"),
                        "saved": path})
    except Exception as e:
        results.append({"name": name, "url": url, "error": f"{type(e).__name__}: {e}"})
print(json.dumps(results, indent=1))
