#!/usr/bin/env python3
"""Run every text-audit check against the real tree and print a summary.

Usage: python3 run_checks.py [--verbose]
Exit code: 1 if any check FAILs, else 0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_emdash
import check_secrets
import check_user_agent
import check_pgrep
import check_gsutil
import check_registry
import check_framework
import check_simplicity_ratchet
from common import print_result

CHECKS = [check_emdash, check_secrets, check_user_agent,
          check_pgrep, check_gsutil, check_registry, check_framework,
          check_simplicity_ratchet]


def main():
    verbose = '--verbose' in sys.argv
    results = []
    for mod in CHECKS:
        res = mod.run()
        results.append(res)
        if verbose:
            print_result(res)
            print()
    print(f"{'check':<14} {'status':<6} {'violations':>10} {'warnings':>9} {'scanned':>8}")
    print('-' * 52)
    worst = 0
    for r in results:
        print(f"{r['name']:<14} {r['status']:<6} {len(r['violations']):>10} "
              f"{len(r['warnings']):>9} {r['scanned']:>8}")
        if r['status'] == 'FAIL':
            worst = 1
    print('-' * 52)
    overall = 'FAIL' if worst else ('WARN' if any(r['status'] == 'WARN' for r in results) else 'PASS')
    print(f"overall: {overall}")
    return worst


if __name__ == '__main__':
    sys.exit(main())
