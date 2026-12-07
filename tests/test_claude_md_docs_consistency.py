"""CLAUDE.md docs-vs-code consistency pins (text audit, Phase 2).

CLAUDE.md restates a handful of numeric constants and named values that the
code already owns. Those restatements are the (a) RESTATES-CODE claims in
~/workspace/beezy/text-audit/inventory-docs.md (CLAUDE.md table). This test
pins them so the prose in CLAUDE.md can be deleted without losing the check:
if anyone changes the code constant, this test fails and the change has to be
a deliberate one.

Design rule: the CODE side is always read live -- imported (GateConfig, the
kill-switch functions, mlb_core.storage) or parsed out of the source files
(AST for the kill-switch token tuples, text for cloudbuild.yaml and the
deploy scripts). The DOCUMENTED side lives in the DOC_* constants below,
transcribed once from CLAUDE.md (line numbers cited per constant). Nothing on
the code side is a second hardcoded copy of the number.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Documented values, transcribed from CLAUDE.md -------------------------
# CLAUDE.md line 83: "Novig: n >= 250 settled bets, positive mean, CI lower
# bound above zero" -- the two "above zero" thresholds are both 0.
DOC_NOVIG_MIN_N = 250
DOC_NOVIG_MEAN_GT = 0
DOC_NOVIG_CI_LOWER_GT = 0
# CLAUDE.md line 82: "A kill switch must accept `0`, `false`, `off` and `no`".
DOC_KILL_SWITCH_OFF_TOKENS = {"0", "false", "off", "no"}
# CLAUDE.md line 64: job images are built with
# `--substitutions=_IMAGE=<feeds image>` and `_TAG` is used "to avoid moving
# `:latest`" -- i.e. the substitution names are _IMAGE/_TAG and _TAG defaults
# to latest.
DOC_IMAGE_SUBSTITUTION = "_IMAGE"
DOC_TAG_SUBSTITUTION = "_TAG"
DOC_TAG_DEFAULT = "latest"
DOC_FEEDS_IMAGE_SUFFIX = "mlb-betting-feeds"
# CLAUDE.md line 57: "For Cloud Run changes, the deploy script runs them:
# ./deploy/deploy_service.sh" (about running the tests).
DOC_DEPLOY_TEST_COMMAND = "pytest tests/"
# CLAUDE.md line 90: "Use `mlb_core.storage` for GCS and file IO".
DOC_STORAGE_MODULE = "mlb_core.storage"


# --- Novig forward-CLV gate (ev/novig/clv_gate.py) --------------------------

def test_novig_clv_gate_constants_match_claude_md():
    from ev.novig.clv_gate import GateConfig, compute_verdicts

    cfg = GateConfig()  # code side: the dataclass defaults, read live
    assert cfg.min_n == DOC_NOVIG_MIN_N

    # The mean > 0 and CI-lower-bound > 0 halves of the gate are not config
    # fields; they are the rule dict compute_verdicts stamps on every verdict.
    rule = compute_verdicts([], None, None, cfg)["rule"]
    assert rule["min_n"] == DOC_NOVIG_MIN_N
    assert rule["mean_clv_gt"] == DOC_NOVIG_MEAN_GT
    assert rule["lower_ci_gt"] == DOC_NOVIG_CI_LOWER_GT


# --- Kill-switch token set ---------------------------------------------------
# Code side, parsed: the `... not in ("0", "false", "no", "off", "")` tuple
# inside each kill-switch function. The code set is the documented set plus
# the empty string (an unset/blank value is also off); CLAUDE.md does not
# mention the empty string, so it is allowed as the one extra member.

def _off_token_tuple(path: Path, func_name: str) -> set:
    tree = ast.parse(path.read_text(encoding="ascii"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Compare) and any(
                        isinstance(op, ast.NotIn) for op in sub.ops):
                    for comp in sub.comparators:
                        if isinstance(comp, ast.Tuple):
                            values = {elt.value for elt in comp.elts
                                      if isinstance(elt, ast.Constant)
                                      and isinstance(elt.value, str)}
                            if "false" in values and "off" in values:
                                return values
    raise AssertionError(f"no off-token tuple found in {path.name}:{func_name}")


def test_kill_switch_token_sets_match_claude_md():
    expected = DOC_KILL_SWITCH_OFF_TOKENS | {""}
    sweep = _off_token_tuple(ROOT / "ev" / "sweep_nfl_props.py",
                             "pooled_fallback_enabled")
    daily = _off_token_tuple(ROOT / "ev" / "daily_projections.py",
                             "nba_skewed_points_enabled")
    assert sweep == expected
    assert daily == expected


def test_kill_switch_functions_actually_switch(monkeypatch):
    """Functional half: every documented token disables, "1" enables."""
    from ev.daily_projections import nba_skewed_points_enabled
    from ev.sweep_nfl_props import pooled_fallback_enabled

    for token in sorted(DOC_KILL_SWITCH_OFF_TOKENS):
        assert pooled_fallback_enabled(
            env={"KEXEC_ALLOW_POOLED_FALLBACK": token}) is False, token
        monkeypatch.setenv("NBA_SKEWED_POINTS", token)
        assert nba_skewed_points_enabled() is False, token
    assert pooled_fallback_enabled(
        env={"KEXEC_ALLOW_POOLED_FALLBACK": "1"}) is True
    monkeypatch.setenv("NBA_SKEWED_POINTS", "1")
    assert nba_skewed_points_enabled() is True


# --- Job image build scheme (cloudbuild.yaml + deploy/setup_*.sh) -----------

def test_cloudbuild_substitutions_match_claude_md():
    text = (ROOT / "cloudbuild.yaml").read_text(encoding="ascii")
    subs = text.split("substitutions:", 1)[1]
    keys = set(re.findall(r"^\s{2}(_[A-Z]+):", subs, flags=re.M))
    assert DOC_IMAGE_SUBSTITUTION in keys
    assert DOC_TAG_SUBSTITUTION in keys
    m = re.search(r"_TAG:\s*'([^']+)'", subs)
    assert m is not None and m.group(1) == DOC_TAG_DEFAULT


def test_a_setup_script_builds_the_feeds_image():
    hits = [p.name for p in (ROOT / "deploy").glob("setup_*.sh")
            if f"_IMAGE=gcr.io/$PROJECT_ID/{DOC_FEEDS_IMAGE_SUFFIX}"
            in p.read_text(encoding="ascii", errors="replace")]
    assert hits, "no deploy/setup_*.sh builds the FEEDS image via _IMAGE"


# --- Deploy script runs the tests; storage module ----------------------------

def test_deploy_service_script_runs_the_test_suite():
    text = (ROOT / "deploy" / "deploy_service.sh").read_text(
        encoding="ascii", errors="replace")
    assert DOC_DEPLOY_TEST_COMMAND in text


def test_storage_module_named_in_claude_md_exists():
    import importlib

    module = importlib.import_module(DOC_STORAGE_MODULE)
    assert Path(module.__file__).name == "storage.py"
