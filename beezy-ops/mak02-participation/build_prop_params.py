"""Build prop_model_params.json from the sanctioned offline MOD-REB-v2, MOD-AST-v2, and MOD-3PM-v2 artifacts.

Run with:
    /home/hatch/workspace/.minutes-venv/bin/python build_prop_params.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT_PATH = HERE / "prop_model_params.json"

BEEZY = Path("/home/hatch/workspace/beezy")
REB_SHADOW_DIR = BEEZY / "rebounds-shadow-arms"
REB_BRIDGE_META = BEEZY / "mod-reb-v2/outputs/bridge_meta.json"
REB_METRICS = BEEZY / "mod-reb-v2/outputs/metrics.json"
REB_ROWS_ALL = BEEZY / "mod-reb-v2/outputs/rows_all.parquet"
REB_CHAIN_CACHE = REB_SHADOW_DIR / "reb_chain_fit.json"
TEAM_GAME = BEEZY / "engine-build/tables/team_game.parquet"
AST_FITTED_PARAMS = BEEZY / "mod-ast-3pm-v2/outputs/fitted_params.json"

CROSS_CHECK_TOL = 1e-9


def _assert_close(label: str, a: float, b: float, tol: float = CROSS_CHECK_TOL) -> None:
    diff = abs(float(a) - float(b))
    if diff > tol:
        raise RuntimeError(f"Cross-check failed for {label}: {a!r} vs {b!r} (diff={diff:.3e} > {tol:.1e})")


def _load_reb_chain(lg_pace: float, miss_lg: float) -> tuple[dict[str, Any], str]:
    sys.path.insert(0, str(REB_SHADOW_DIR))
    import reb_row_builder  # type: ignore[import-not-found]

    st = REB_ROWS_ALL.stat()
    cache_source = "fit_chain"
    if REB_CHAIN_CACHE.exists():
        try:
            cached = json.loads(REB_CHAIN_CACHE.read_text())
            key = cached.get("key", {})
            if key.get("rows_all_mtime") == st.st_mtime and key.get("rows_all_size") == st.st_size:
                cache_source = "load_chain(cache)"
        except (json.JSONDecodeError, OSError):
            cache_source = "fit_chain"

    chain = reb_row_builder.load_chain(REB_CHAIN_CACHE, REB_ROWS_ALL, lg_pace, miss_lg, refit=False)
    return chain, cache_source


def _extract_ast3pm_family(src: dict[str, Any]) -> dict[str, Any]:
    return {
        "r_pop": float(src["r_pop"]),
        "s_hat": float(src["s_hat"]),
        "alpha_base": float(src["alpha_base"]),
        "beta_cal": {
            "a": float(src["beta_cal"]["a"]),
            "b": float(src["beta_cal"]["b"]),
        },
        "hinge": {
            "a": float(src["hinge"]["a"]),
            "b": float(src["hinge"]["b"]),
            "c": float(src["hinge"]["c"]),
        },
        "chosen_calibration": str(src["chosen_calibration"]),
    }


def build_params() -> dict[str, Any]:
    # --- MOD-REB-v2 league constants
    bridge_meta = json.loads(REB_BRIDGE_META.read_text())
    miss_lg = float(bridge_meta["miss_per_poss_lg"])

    # Note: lg_pace is not stored in bridge_meta.json; fit_grade.py and
    # reb_row_builder.py compute it from team_game.parquet (2022-23 burn-in).
    tg = pd.read_parquet(TEAM_GAME, columns=["game_date", "poss"])
    tg["game_date"] = pd.to_datetime(tg["game_date"])
    lg_pace = float(tg[tg["game_date"] < "2023-10-01"]["poss"].mean())

    # --- MOD-REB-v2 walk-forward links
    reb_metrics = json.loads(REB_METRICS.read_text())
    fr = reb_metrics["fit_record"]
    chain, chain_source = _load_reb_chain(lg_pace, miss_lg)
    chain_links = chain["links"]

    # Cross-check chain links against metrics.json fit_record.
    _assert_close("2024-25 alpha vs alpha_F1", chain_links["2024-25"]["alpha"], fr["alpha_F1"])
    _assert_close("2024-25 platt[0] vs platt_F1[0]", chain_links["2024-25"]["platt"][0], fr["platt_F1"][0])
    _assert_close("2024-25 platt[1] vs platt_F1[1]", chain_links["2024-25"]["platt"][1], fr["platt_F1"][1])

    _assert_close("2025-26 alpha vs alpha_S1", chain_links["2025-26"]["alpha"], fr["alpha_S1"])
    _assert_close("2025-26 platt[0] vs platt_S1[0]", chain_links["2025-26"]["platt"][0], fr["platt_S1"][0])
    _assert_close("2025-26 platt[1] vs platt_S1[1]", chain_links["2025-26"]["platt"][1], fr["platt_S1"][1])

    reb_links = {
        "2024-25": {
            "alpha": float(fr["alpha_F1"]),
            "platt": [float(fr["platt_F1"][0]), float(fr["platt_F1"][1])],
            "fit_on": chain_links["2024-25"].get("fit_on", "priced 2023-24"),
            "kappa_fit": float(fr.get("kappa_F1", chain_links["2024-25"]["kappa_fit"])),
        },
        "2025-26": {
            "alpha": float(fr["alpha_S1"]),
            "platt": [float(fr["platt_S1"][0]), float(fr["platt_S1"][1])],
            "fit_on": chain_links["2025-26"].get("fit_on", "priced 2024-25"),
            "kappa_fit": float(fr.get("kappa_S1_at_alpha_S1", chain_links["2025-26"]["kappa_fit"])),
        },
        "2026-27": {
            "alpha": float(chain_links["2026-27"]["alpha"]),
            "platt": [float(chain_links["2026-27"]["platt"][0]), float(chain_links["2026-27"]["platt"][1])],
            "fit_on": chain_links["2026-27"].get("fit_on", "fold2 2025-26"),
            "kappa_fit": float(chain_links["2026-27"]["kappa_fit"]),
        },
    }

    # --- MOD-AST-v2 / MOD-3PM-v2
    fitted = json.loads(AST_FITTED_PARAMS.read_text())
    ast_params = _extract_ast3pm_family(fitted["MOD-AST-v2"])
    tpm_params = _extract_ast3pm_family(fitted["MOD-3PM-v2"])

    return {
        "reb": {
            "lg": {
                "lg_pace": lg_pace,
                "miss_lg": miss_lg,
            },
            "links": reb_links,
        },
        "ast": ast_params,
        "tpm": tpm_params,
        "provenance": {
            "reb_bridge_meta": str(REB_BRIDGE_META),
            "reb_bridge_meta_miss_key": "miss_per_poss_lg",
            "reb_lg_pace_source": f"{TEAM_GAME} (mean poss for game_date < 2023-10-01)",
            "reb_metrics": str(REB_METRICS),
            "reb_rows_all": str(REB_ROWS_ALL),
            "reb_chain_builder": f"{REB_SHADOW_DIR / 'reb_row_builder.py'} ({chain_source})",
            "reb_chain_cache": str(REB_CHAIN_CACHE),
            "reb_platt_eps": 1e-6,
            "ast_tpm_fitted_params": str(AST_FITTED_PARAMS),
            "ast_tpm_reference": str(BEEZY / "mod-ast-3pm-v2/build_refits.py"),
            "ast_anchor_excluded": True,
            "ast_anchor_note": (
                "MOD-AST-v2 anchor in fitted_params.json is intentionally excluded; "
                "it is not part of graded p_raw_new/p_cal_new/p_hinge_new."
            ),
        },
    }


def main() -> int:
    params = build_params()
    text = json.dumps(params, indent=2) + "\n"
    OUT_PATH.write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
