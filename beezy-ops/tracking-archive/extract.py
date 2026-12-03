import json, re, struct, subprocess, os, sys
from concurrent.futures import ThreadPoolExecutor

URL = "https://downloads.neilball.org/NBA-2025-26-Available-Tracking.zip"
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
names = json.load(open('zip_directory.json'))
by_name = {n[0]: n for n in names}

want = []
for top in ['availability.json','catalog.sqlite3','manifest.json','README.md','SHA256SUMS.json','run_results.json','selection.json']:
    k = 'NBA-2025-26-all-Tracking/' + top
    if k in by_name: want.append(by_name[k])

games = {}
for n, csz, usz, lho, meth in names:
    m = re.match(r'NBA-2025-26-all-Tracking/games/(\d{4}-\d{2}-\d{2})/(\d+)/(.+)$', n)
    if m: games.setdefault((m.group(1), m.group(2)), {})[m.group(3)] = (n, csz, usz, lho, meth)
gkeys = sorted(games)
# every 7th game -> ~97 games spread across the season
sample = gkeys[::7]
print('sample games:', len(sample))
for gk in sample:
    for member in ['tracking.jsonl.gz','raw/companion.jsonl.gz','raw/stats.jsonl.gz','coverage.json','metadata.json']:
        if member in games[gk]: want.append(games[gk][member])

def fetch(item):
    name, csz, usz, lho, meth = item
    out = os.path.join('extracted', name)
    if os.path.exists(out) and os.path.getsize(out) == usz: return (name, 'cached')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # local header max ~ 30 + 512 name + 256 extra slack beyond data
    end = lho + 30 + len(name.encode()) + 512 + csz
    raw = subprocess.run(['curl','-sL','-A',UA,'-r',f'{lho}-{end}',URL], capture_output=True).stdout
    if len(raw) < 30: return (name, 'SHORT')
    sig, ver, fl, m2, mt, md, crc, c2, u2, nl, el = struct.unpack('<IHHHHHIIIHH', raw[:30])
    start = 30 + nl + el
    payload = raw[start:start+csz]
    if len(payload) < csz: return (name, f'TRUNC {len(payload)}/{csz}')
    if meth == 8:
        import zlib
        payload = zlib.decompress(payload, -15)
    open(out,'wb').write(payload)
    return (name, 'ok' if len(payload)==usz else f'SIZE {len(payload)}!={usz}')

with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(fetch, want))
bad = [r for r in res if r[1] not in ('ok','cached')]
print('fetched:', len(res), 'problems:', len(bad))
for b in bad[:10]: print(b)
json.dump([list(s) for s in sample], open('sample_games.json','w'))
