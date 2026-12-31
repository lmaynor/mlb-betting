#!/usr/bin/env python3
"""SIMPLICITY RATCHET check: the extreme-simplicity gate (AGENTS.md,
2026-12-31) may only move one way.

The baseline (simplicity_baseline.json, beside this file) records the
measured violation counts from the Dec 31, 2026 simplicity audit
(~/workspace/beezy/SIMPLICITY-AUDIT-2026-12-31.md). This check recomputes
the enforced-scope metrics with the same method the audit used (stdlib
AST: branches = If/For/While/IfExp + match cases + extra BoolOp operands
+ comprehension ifs; a function is untyped when its return or any
argument lacks an annotation; complexity = 1 + in-function branches +
except handlers) over the enforced scope dirs named in the baseline,
plus a ruff run with the gate config when a ruff binary is available.

Any metric ABOVE its baseline is a violation. A metric below baseline is
reported as a warning naming the new value: lower the baseline in the
same change, or the improvement is invisible to the ratchet. Raising a
baseline number is itself the violation this check exists to catch; it
cannot be done silently because the baseline ships in the same commit
as the code it judges.

Estate-wide counts in the baseline are reference values from the audit,
not enforced here: the enforced scope grows package by package as each
package's cuts land, and each expansion is a baseline edit Luc's lane
reviews like any other.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HOME, WORKSPACE, result, print_result

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'simplicity_baseline.json')
GATE_CONFIG = os.path.join(HOME, 'workspace', 'beezy', 'simplicity-gate',
                           'pyproject.toml')
BRANCH_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp)
ANY_RX = re.compile(r'\bAny\b')
DICT_RX = re.compile(r'\bdict\s*\[|\bDict\s*\[')


def default_config():
    return {'baseline': BASELINE, 'gate_config': GATE_CONFIG}


def _ast_metrics(roots):
    m = {'files': 0, 'loc': 0, 'branches': 0, 'functions': 0,
         'untyped_functions': 0, 'any_mentions': 0, 'dict_boundaries': 0,
         'functions_over_complexity_10': 0}
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != '__pycache__']
            for fn in filenames:
                if not fn.endswith('.py'):
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    text = open(path, encoding='utf-8',
                                errors='replace').read()
                except OSError:
                    continue
                m['files'] += 1
                m['loc'] += sum(1 for ln in text.splitlines() if ln.strip())
                m['any_mentions'] += len(ANY_RX.findall(text))
                m['dict_boundaries'] += len(DICT_RX.findall(text))
                try:
                    tree = ast.parse(text)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, BRANCH_NODES):
                        m['branches'] += 1
                    elif isinstance(node, ast.Match):
                        m['branches'] += len(node.cases)
                    elif isinstance(node, ast.BoolOp):
                        m['branches'] += len(node.values) - 1
                    elif isinstance(node, ast.comprehension):
                        m['branches'] += len(node.ifs)
                for node in ast.walk(tree):
                    if not isinstance(node, (ast.FunctionDef,
                                             ast.AsyncFunctionDef)):
                        continue
                    m['functions'] += 1
                    args = (list(node.args.posonlyargs) + list(node.args.args)
                            + list(node.args.kwonlyargs))
                    if node.args.vararg:
                        args.append(node.args.vararg)
                    if node.args.kwarg:
                        args.append(node.args.kwarg)
                    annotated = sum(1 for a in args
                                    if a.annotation is not None)
                    if node.returns is None or (args and annotated < len(args)):
                        m['untyped_functions'] += 1
                    cx = 1
                    for sub in ast.walk(node):
                        if isinstance(sub, BRANCH_NODES):
                            cx += 1
                        elif isinstance(sub, ast.Match):
                            cx += len(sub.cases)
                        elif isinstance(sub, ast.BoolOp):
                            cx += len(sub.values) - 1
                        elif isinstance(sub, ast.comprehension):
                            cx += len(sub.ifs)
                        elif isinstance(sub, ast.ExceptHandler):
                            cx += 1
                    if cx > 10:
                        m['functions_over_complexity_10'] += 1
    return m


def _ruff_total(config_path, roots):
    ruff = shutil.which('ruff')
    if ruff is None:
        for cand in (os.path.join(HOME, 'workspace', 'beezy',
                                  'simplicity-audit-work', 'gate-venv',
                                  'bin', 'ruff'),):
            if os.path.exists(cand):
                ruff = cand
                break
    if ruff is None:
        return None
    files = []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != '__pycache__']
            files.extend(os.path.join(dirpath, f) for f in filenames
                         if f.endswith('.py'))
    proc = subprocess.run([ruff, 'check', '--config', config_path,
                           '--output-format', 'json', '--exit-zero'] + files,
                          capture_output=True, text=True, timeout=600)
    return len(json.loads(proc.stdout))


def run(config=None):
    cfg = default_config()
    if config:
        cfg.update(config)
    with open(cfg['baseline']) as f:
        baseline = json.load(f)
    scope = baseline['enforced_scope']
    roots = [os.path.join(WORKSPACE, d) for d in scope['dirs']]
    violations, warnings = [], []
    current = _ast_metrics(roots)
    for key, base_val in sorted(scope['ast'].items()):
        val = current[key]
        if val > base_val:
            violations.append((cfg['baseline'], 0,
                               f'{key} rose: {val} > baseline {base_val}'))
        elif val < base_val:
            warnings.append((cfg['baseline'], 0,
                             f'{key} fell to {val} (baseline {base_val}): '
                             'lower the baseline in this change'))
    ruff_total = _ruff_total(cfg['gate_config'], roots)
    if ruff_total is None:
        warnings.append((cfg['baseline'], 0,
                         'ruff binary not found: ruff_total not verified'))
    elif ruff_total > scope['ruff_total']:
        violations.append((cfg['baseline'], 0,
                           f'ruff_total rose: {ruff_total} > baseline '
                           f"{scope['ruff_total']}"))
    elif ruff_total < scope['ruff_total']:
        warnings.append((cfg['baseline'], 0,
                         f'ruff_total fell to {ruff_total} (baseline '
                         f"{scope['ruff_total']}): lower the baseline"))
    return result('SIMPLICITY', violations, warnings, current['files'])


if __name__ == '__main__':
    sys.exit(print_result(run()))
