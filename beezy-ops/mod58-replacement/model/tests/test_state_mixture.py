import numpy as np
import pytest

from model.state_mixture import (
    make_edge_fn,
    predict_with_state_mixture,
    should_abstain,
)


def _toy_model(h):
    return h["p"]


def test_mixture_equal_weights_default():
    out = predict_with_state_mixture(_toy_model, [{"p": 0.4}, {"p": 0.6}])
    assert out["p"] == pytest.approx(0.5)
    assert out["p_min"] == pytest.approx(0.4)
    assert out["p_max"] == pytest.approx(0.6)
    assert out["range"] == pytest.approx(0.2)
    assert out["weights"] == pytest.approx(np.array([0.5, 0.5]))


def test_mixture_explicit_weights_normalized():
    out = predict_with_state_mixture(
        _toy_model, [{"p": 0.4}, {"p": 0.6}], weights=[3.0, 1.0]
    )
    assert out["p"] == pytest.approx(0.45)
    # Range is weight-independent: it spans the plausible states.
    assert out["range"] == pytest.approx(0.2)


def test_mixture_single_hypothesis_has_zero_range():
    out = predict_with_state_mixture(_toy_model, [{"p": 0.7}])
    assert out["p"] == pytest.approx(0.7)
    assert out["range"] == 0.0


def test_mixture_rejects_bad_weights_and_empty():
    with pytest.raises(ValueError):
        predict_with_state_mixture(_toy_model, [])
    with pytest.raises(ValueError):
        predict_with_state_mixture(_toy_model, [{"p": 0.5}], weights=[-1.0])


def test_abstain_when_worst_state_fails_edge():
    ps = np.array([0.62, 0.51])  # mixture clears, flipped-possession state does not
    edge = make_edge_fn(ask=0.55, fee=0.01)  # requires p > 0.56
    assert should_abstain(0.565, ps, edge) is True


def test_no_abstain_when_all_states_clear_edge():
    ps = np.array([0.62, 0.59])
    edge = make_edge_fn(ask=0.55, fee=0.01)
    assert should_abstain(0.605, ps, edge) is False


def test_abstain_with_custom_edge_fn():
    ps = np.array([0.5, 0.5])
    assert should_abstain(0.5, ps, lambda q: q - 0.5) is True   # edge exactly 0 fails
    assert should_abstain(0.5, ps, lambda q: q - 0.49) is False
    assert should_abstain(0.5, [], lambda q: 1.0) is True       # no states -> abstain
