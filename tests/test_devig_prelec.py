"""
tests/test_devig_prelec.py -- RES-06: Prelec inverse-weighting de-vig (Snowberg & Wolfers).

Known-value anchors (computed independently of the implementation):
  * alpha == 1 is the identity weighting, so prelec == proportional EXACTLY.
  * (q_fav, q_dog) = (0.85, 0.20): alpha 0.8 -> (0.8467820797, 0.1532179203);
    alpha 0.65 -> (0.8827166825, 0.1172833175). The longshot's fair share FALLS as
    alpha drops below 1 (the favorite-longshot correction direction).
  * 10-outcome book [0.30 ... 0.03], alpha 0.8 -> the vector asserted below.

Like tests/test_devig.py, utils is loaded by file path to avoid the package __init__.
The ev.props plumbing test imports normally (same as tests/test_ev_props.py).
"""
import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "_odds_utils_prelec", str(Path(__file__).resolve().parents[1] / "mlb_core" / "odds" / "utils.py")
)
u = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(u)

_spec_lp = importlib.util.spec_from_file_location(
    "_leg_product", str(Path(__file__).resolve().parents[1] / "mlb_core" / "odds" / "leg_product.py")
)
lp = importlib.util.module_from_spec(_spec_lp)
_spec_lp.loader.exec_module(lp)


class TestKnownValues:
    def test_alpha_one_is_proportional_two_way(self):
        for qa, qb in [(0.85, 0.20), (0.55, 0.52), (0.97, 0.06), (0.40, 0.68)]:
            fa, fb = u.devig_two_way(qa, qb, "prelec", alpha=1.0)
            pa, pb = u.remove_vig(qa, qb)
            assert fa == pytest.approx(pa, abs=1e-12)
            assert fb == pytest.approx(pb, abs=1e-12)

    def test_alpha_one_is_proportional_n_way(self):
        probs = [0.30, 0.22, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05, 0.04, 0.03]
        out = u.devig_prelec(probs, 1.0)
        s = sum(probs)
        assert out == pytest.approx([p / s for p in probs], abs=1e-12)

    def test_known_value_alpha_08(self):
        fa, fb = u.devig_two_way(0.85, 0.20, "prelec", alpha=0.8)
        assert fa == pytest.approx(0.8467820797, abs=1e-9)
        assert fb == pytest.approx(0.1532179203, abs=1e-9)

    def test_known_value_alpha_065(self):
        fa, fb = u.devig_two_way(0.85, 0.20, "prelec", alpha=0.65)
        assert fa == pytest.approx(0.8827166825, abs=1e-9)
        assert fb == pytest.approx(0.1172833175, abs=1e-9)

    def test_known_value_n_way(self):
        probs = [0.30, 0.22, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05, 0.04, 0.03]
        out = u.devig_prelec(probs, 0.8)
        assert out == pytest.approx(
            [0.344513, 0.226718, 0.131212, 0.094140, 0.071299,
             0.050361, 0.031804, 0.023620, 0.016310, 0.010023], abs=1e-6)


class TestShape:
    def test_sums_to_one_and_bounds(self):
        for alpha in (0.5, 0.65, 0.8, 0.95, 1.0, 1.15):
            fa, fb = u.devig_two_way(0.85, 0.20, "prelec", alpha=alpha)
            assert abs(fa + fb - 1.0) < 1e-12
            assert 0.0 < fa < 1.0 and 0.0 < fb < 1.0

    def test_longshot_share_monotone_in_alpha(self):
        # Smaller alpha (below 1) => stronger FLB correction => smaller longshot fair.
        shares = [u.devig_two_way(0.85, 0.20, "prelec", alpha=a)[1]
                  for a in (0.55, 0.7, 0.85, 1.0, 1.15)]
        assert shares == sorted(shares)
        assert shares[0] < shares[-1]

    def test_alpha_below_one_shades_longshot_vs_proportional(self):
        _, pb = u.remove_vig(0.85, 0.20)
        _, fb = u.devig_two_way(0.85, 0.20, "prelec", alpha=0.8)
        assert fb < pb

    def test_ordering_preserved(self):
        probs = [0.05, 0.30, 0.12, 0.45, 0.20]
        out = u.devig_prelec(probs, 0.75)
        assert [probs.index(p) for p in sorted(probs)] == [out.index(v) for v in sorted(out)]

    def test_no_vig_book_only_normalizes(self):
        # sum <= 1: no over-round to redistribute; prelec must agree with proportional.
        fa, fb = u.devig_two_way(0.40, 0.50, "prelec", alpha=0.7)
        pa, pb = u.remove_vig(0.40, 0.50)
        assert fa == pytest.approx(pa, abs=1e-12) and fb == pytest.approx(pb, abs=1e-12)

    def test_three_way_prelec(self):
        out = u.devig_three_way(0.55, 0.30, 0.28, method="prelec", alpha=1.0)
        s = 0.55 + 0.30 + 0.28
        assert out == pytest.approx((0.55 / s, 0.30 / s, 0.28 / s), abs=1e-12)
        out8 = u.devig_three_way(0.55, 0.30, 0.28, method="prelec", alpha=0.8)
        assert abs(sum(out8) - 1.0) < 1e-9
        assert out8[2] < 0.28 / s  # the longshot leg is shaded down vs proportional


class TestValidation:
    def test_bad_alpha_raises(self):
        with pytest.raises(ValueError):
            u.devig_two_way(0.85, 0.20, "prelec", alpha=0.0)
        with pytest.raises(ValueError):
            u.prelec_inverse(0.5, -0.5)

    def test_prob_out_of_range_raises(self):
        with pytest.raises(ValueError):
            u.prelec_inverse(1.02, 0.8)
        with pytest.raises(ValueError):
            u.prelec_inverse(0.0, 0.8)

    def test_default_method_unchanged(self):
        # The production default path must be byte-identical to before RES-06.
        assert u.devig_two_way(0.85, 0.20) == u.remove_vig(0.85, 0.20)
        assert u.devig_two_way(0.85, 0.20, "proportional", alpha=0.6) == u.remove_vig(0.85, 0.20)


class TestPropsPlumbing:
    def test_build_consensus_prelec_selectable(self):
        from ev.props import Quote, build_consensus
        # Two books, same (player, stat, point); book A hangs a lopsided price.
        def q(book, over, under):
            return Quote(book, "rec_yds", False, "Some Player", "some player", None, 100.5,
                         over, under, None, None, None, None, None)
        quotes = [q("booka", 400, -600), q("bookb", 350, -500)]
        base = build_consensus(quotes)
        pre = build_consensus(quotes, devig_method="prelec", devig_alpha=0.8)
        ident = build_consensus(quotes, devig_method="prelec", devig_alpha=1.0)
        key = ("some player", "rec_yds", 100.5)
        assert ident[key].p_over == pytest.approx(base[key].p_over, abs=1e-9)
        # Longshot over side: prelec fair must sit BELOW the proportional fair.
        assert pre[key].p_over < base[key].p_over


class TestLegProduct:
    def test_product(self):
        assert lp.leg_product_baseline([0.5, 0.5, 0.8]) == pytest.approx(0.2)

    def test_record_shape(self):
        rec = lp.leg_product_record([("leg a", 0.6), ("leg b", 0.5)], reduced_prob=0.27,
                                    context={"event": "x"}, ts="2026-11-14T00:00:00+00:00")
        assert rec["leg_product"] == pytest.approx(0.3)
        assert rec["reduction_ratio"] == pytest.approx(0.9)
        assert rec["n_legs"] == 2 and rec["legs"][0]["label"] == "leg a"

    def test_bad_leg_raises(self):
        with pytest.raises(ValueError):
            lp.leg_product_baseline([0.5, 1.0])
        with pytest.raises(ValueError):
            lp.leg_product_baseline([])
