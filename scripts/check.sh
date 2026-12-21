#!/bin/bash
# Repo one-command gate.
# The same command runs locally and in CI (the CI "check" job calls it).
#
# Usage:
#   bash scripts/check.sh
#
# Environment variables:
#   PYTHON              Python interpreter to use (default: python3)
#   CHECK_AUDIT_STRICT  Set to 1 to gate on local text-audit failures (default: unset)

set -u

FAILED=()

run_step() {
    local name="$1"
    shift
    if "$@"; then
        return 0
    else
        local rc=$?
        FAILED+=("$name")
        echo "FAILED: $name (exit $rc)"
        return "$rc"
    fi
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT" || { echo "FAILED: cd to repo root ($REPO_ROOT)"; exit 1; }

PY="${PYTHON:-python3}"

echo "==> deps"
if ! "$PY" -c "import pytest" >/dev/null 2>&1; then
    if ! "$PY" -m pip install -e .; then
        FAILED+=("deps")
        echo "FAILED: deps (pip install -e . failed)"
    fi
    if ! "$PY" -m pip install "pytest==9.1.1"; then
        FAILED+=("deps")
        echo "FAILED: deps (pip install pytest failed)"
    fi
    if ! "$PY" -c "import pytest" >/dev/null 2>&1; then
        FAILED+=("deps")
        echo "FAILED: deps (pytest is still not importable)"
    fi
fi

echo "==> compileall"
run_step "compileall" "$PY" -m compileall -q mlb_core/ mlb/ nba/ main.py

run_pytest() {
    local tmpfile
    tmpfile="$(mktemp)" || return 1
    "$PY" -m pytest tests/ -q >"$tmpfile" 2>&1
    local rc=$?
    if [ "$rc" -ne 0 ]; then
        tail -n 30 "$tmpfile"
    fi
    rm -f "$tmpfile"
    return "$rc"
}

echo "==> pytest"
run_step "pytest" run_pytest

echo "==> text-audit (local-only)"
AUDIT_DIR="$HOME/workspace/beezy/text-audit/checks"
if [ ! -d "$AUDIT_DIR" ]; then
    echo "text-audit checks: skipped (workspace checkers not present on this machine; CI never depends on them)"
else
    "$PY" - "$AUDIT_DIR" "$PWD" <<'PYEOF'
import sys

audit_dir = sys.argv[1]
root = sys.argv[2]
sys.path.insert(0, audit_dir)

import check_secrets
import check_gsutil
import check_user_agent
import check_pgrep

results = [
    check_gsutil.run({"roots": [root]}),
    check_secrets.run({"roots": [root]}),
    check_user_agent.run({"roots": [root], "files": []}),
    check_pgrep.run({"sh_roots": [root], "cron_roots": []}),
]

failed = False
for res in results:
    name = res["name"]
    status = res["status"]
    violations = len(res["violations"])
    warnings = len(res["warnings"])
    print(f"{name}: {status} ({violations} violation(s), {warnings} warning(s))")
    if status == "FAIL":
        failed = True

sys.exit(1 if failed else 0)
PYEOF
    AUDIT_RC=$?
    if [ "${CHECK_AUDIT_STRICT:-}" = "1" ] && [ "$AUDIT_RC" -ne 0 ]; then
        FAILED+=("text-audit (strict)")
        echo "text-audit strict mode is on: gating on audit failure (exit $AUDIT_RC)"
    else
        echo "text-audit section is advisory (pre-existing findings on main are reported, not gated; set CHECK_AUDIT_STRICT=1 to gate on them)"
    fi
fi

if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "check.sh FAILED:"
    for step in "${FAILED[@]}"; do
        echo "  - $step"
    done
    exit 1
fi

echo "check.sh: PASS"
exit 0
