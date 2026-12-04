import gzip, json, glob, math, os, sys
import numpy as np

def clock_to_ms(s):
    m, sec = s.split(':')
    return (int(m) * 60 + float(sec)) * 1000

def load_shots(stats_path):
    by_action = {}
    with gzip.open(stats_path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            if r.get('event') != 'PlayByPlay#show':
                continue
            md = r['metadata']
            if md.get('eventType') in ('2pt', '3pt') and md.get('subType') not in ('Free Throw',):
                by_action[md['id']] = md
    shots = []
    for md in by_action.values():
                try:
                    shots.append(dict(action=md['id'], period=md['period'],
                                      clock_ms=clock_to_ms(md['gameClock']),
                                      shooter=md['personId'], locx=md['locX'], locy=md['locY'],
                                      made=1 if md['pts'] > 0 else 0, three=1 if md['eventType'] == '3pt' else 0,
                                      subtype=md.get('subType', '')))
                except Exception:
                    pass
    return shots

def load_frames(track_path):
    frames = []  # (period, clock_ms, {pid:(x,y)}, {pid:side})
    with gzip.open(track_path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            if r.get('phase') != 'period' or r.get('game_clock_ms') is None:
                continue
            pos = {}
            for side, key in ((0, 'home_players'), (1, 'away_players')):
                for p in r.get(key) or []:
                    if p.get('on_court') and p.get('xyz'):
                        pos[p['player_id']] = (p['xyz'][0], p['xyz'][1], side)
            frames.append((r['period'], r['game_clock_ms'], pos))
    return frames

def zone_of(locx, locy, three, subtype):
    # legacy coords in tenths of a foot; hoop near (0, ~0) in this system after abs
    d = math.hypot(locx, locy) / 10.0
    if subtype in ('Layup', 'Dunk') or d <= 4: return 'rim'
    if three: return 'three'
    if d <= 14: return 'mid_short'
    return 'mid_long'

def process_game(gdir):
    sp = os.path.join(gdir, 'raw', 'stats.jsonl.gz')
    tp = os.path.join(gdir, 'tracking.jsonl.gz')
    if not (os.path.exists(sp) and os.path.exists(tp)): return [], 0, 0
    shots = load_shots(sp)
    frames = load_frames(tp)
    by_period = {}
    for per, cms, pos in frames:
        by_period.setdefault(per, []).append((cms, pos))
    for per in by_period: by_period[per].sort(key=lambda t: t[0])
    import bisect
    clocks = {per: [c for c, _ in v] for per, v in by_period.items()}
    out, matched = [], 0
    for s in shots:
        cand = by_period.get(s['period'], [])
        best, bd = None, 1e18
        if cand:
            cl = clocks[s['period']]
            i = bisect.bisect_left(cl, s['clock_ms'])
            for j in (i - 1, i):
                if 0 <= j < len(cand):
                    dd = abs(cand[j][0] - s['clock_ms'])
                    if dd < bd: bd, best = dd, cand[j][1]
        s['zone'] = zone_of(s['locx'], s['locy'], s['three'], s['subtype'])
        s['def_dist'] = np.nan
        if best is not None and bd <= 2000 and s['shooter'] in best:
            sx, sy, side = best[s['shooter']]
            opps = [(x, y) for pid, (x, y, sd) in best.items() if sd != side]
            if len(opps) >= 4:
                s['def_dist'] = min(math.hypot(sx - x, sy - y) for x, y in opps)
                matched += 1
        out.append(s)
    return out, len(shots), matched

if __name__ == '__main__':
    gdirs = sorted(glob.glob('extracted/NBA-2025-26-all-Tracking/games/*/*'))
    rows = []
    tot = mt = 0
    for gd in gdirs:
        date, gid = gd.split('/')[-2], gd.split('/')[-1]
        o, t, m = process_game(gd)
        for r in o: r['game'] = gid; r['date'] = date
        rows += o; tot += t; mt += m
        print(gid, date, 'shots', t, 'matched', m, flush=True)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_parquet('shot_features.parquet')
    print('games:', df.game.nunique(), 'shots:', len(df), 'frame-matched:', mt, 'rate:', mt / max(tot, 1))
