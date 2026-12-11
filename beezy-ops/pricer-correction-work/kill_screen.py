#!/usr/bin/env python3
"""Gate 2 KILL SCREEN on today's tape (SCREEN ONLY, not validation).

Population: the 1,043 executed admitted fires from the clean 24h window,
filtered by the RUL-20261129 hard scope ceiling (2-4 legs, 0 unpriced legs,
bar NO <= 88c). Fair = the pricer's own copula fair (1 - p_yes_cons), NOT
fitted to tape prints. Leg calibration against closing panels / realized
outcomes was not joinable on this data (see memo), so the fair used here is
the uncorrected leg-book fair and the screen grades exactly that.

Screen bars (Neon Gate 2):
  A. Simulated win rate >= 20%, where a win = the Gate-2-form quote
     (fair NO - fee - 1.0c) is at or below the executed NO print
     (print-compatible; an upper bound on fills, not a fill probability).
  B. Median (fair NO - exec NO) inside +1.5c to +3.0c.
Fee per row is recovered from pricer accounting: fair - bar - demanded edge,
with the demanded edge = min(6c, max(3.5c, 1.5c * n_priced)) (the schedule
verified against the tape: fair - bar median +6.65c at the 6c cap).
Gate 3 (closing markout on won fills) is ungradeable on this data: no
timestamped closing leg panel or leg settlement join exists locally.
"""
import json, statistics, collections, os
import corrected_pricer as cp

HERE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(HERE, 'executions.jsonl'))]

def fee_of(r):
    edge = min(0.06, max(0.035, 0.015 * (r['n_priced'] or 0)))
    f = (1.0 - r['p_yes_cons']) - r['no_bid'] - edge
    return min(max(f, 0.0), 0.02)

def screen(pop, label):
    if not pop:
        print(f'{label}: n=0'); return None
    fees = [fee_of(r) for r in pop]
    wins = 0; diffs = []; breaker = 0
    for r in pop:
        fair = cp.fair_no_from_cons(r['p_yes_cons'])
        q = cp.screen_quote(fair, fee_of(r))
        if q is not None and q <= r['exec_no'] + 1e-9:
            wins += 1
        diffs.append((fair - r['exec_no']) * 100.0)
        if cp.breaker_refuses(fair, r['exec_no']):
            breaker += 1
    wr = wins / len(pop) * 100
    med = statistics.median(diffs)
    bar_a = wr >= 20.0
    bar_b = 1.5 <= med <= 3.0
    print(f"{label}: n={len(pop)} win {wins} = {wr:.1f}% (bar >=20%: {'PASS' if bar_a else 'FAIL'}) | "
          f"median fair-exec {med:+.2f}c (bar +1.5..+3.0c: {'PASS' if bar_b else 'FAIL'}) | "
          f"mean {statistics.mean(diffs):+.2f}c | breaker would refuse {breaker} ({breaker/len(pop)*100:.0f}%) | "
          f"median fee {statistics.median(fees)*100:.2f}c")
    return {'n': len(pop), 'wins': wins, 'win_rate_pct': wr, 'median_diff_c': med,
            'mean_diff_c': statistics.mean(diffs), 'bar_a_pass': bar_a, 'bar_b_pass': bar_b,
            'breaker_refusals': breaker}

print('scope funnel: total executed', len(rows))
s1 = [r for r in rows if 2 <= r['n_legs'] <= 4]
print('  2-4 legs:', len(s1))
s2 = [r for r in s1 if (r['n_unpriced'] or 0) == 0]
print('  + 0 unpriced legs:', len(s2))
ins = [r for r in s2 if r['no_bid'] <= 0.88]
print('  + bar NO <= 88c (IN SCOPE):', len(ins))

out = {}
out['all_in_scope'] = screen(ins, 'IN-SCOPE ALL')
out['cross_game'] = screen([r for r in ins if not r['same_game']], 'IN-SCOPE cross-game')
out['same_game'] = screen([r for r in ins if r['same_game']], 'IN-SCOPE same-game (SGP)')
out['tierA_only'] = screen([r for r in ins if r['tier'] == 'A'], 'IN-SCOPE Tier A')
# context: what the ceiling removes
out['out_of_scope'] = screen([r for r in rows if r not in ins], 'OUT-OF-SCOPE (context only)')
json.dump(out, open(os.path.join(HERE, 'kill_screen_results.json'), 'w'), indent=2, default=str)
print('\nwrote kill_screen_results.json')
