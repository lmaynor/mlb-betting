"""tests/test_cr1.py: Unit tests for CR1 cluster-robust inference.
"""

import pytest
from grade import cr1_mean_ci, cr1_paired_t_test


def test_cr1_paired_t_test_hand_calculated_case():
    """SPEC requirement: CR1 paired t hand-computed small case with 3 clusters.

    Hand calculation derivation:
    -----------------------------
    We construct 3 clusters (G = 3) with paired diffs:
      Cluster 1 (c1): n_1 = 2 diffs: [1.0, 3.0]
        S_1 = 1.0 + 3.0 = 4.0
      Cluster 2 (c2): n_2 = 1 diff:   [2.0]
        S_2 = 2.0
      Cluster 3 (c3): n_3 = 2 diffs: [3.0, 5.0]
        S_3 = 3.0 + 5.0 = 8.0

    Total observations:
      N = 2 + 1 + 2 = 5
    Total sum of diffs:
      S_total = 4.0 + 2.0 + 8.0 = 14.0
    Sample mean difference:
      mean = 14.0 / 5 = 2.800

    Cluster deviation u_g = S_g - mean * n_g:
      Cluster 1: u_1 = 4.0 - 2.8 * 2 = 4.0 - 5.6 = -1.6
                 u_1^2 = 2.56
      Cluster 2: u_2 = 2.0 - 2.8 * 1 = 2.0 - 2.8 = -0.8
                 u_2^2 = 0.64
      Cluster 3: u_3 = 8.0 - 2.8 * 2 = 8.0 - 5.6 = +2.4
                 u_3^2 = 5.76

    Sum of squared cluster deviations:
      sum(u_g^2) = 2.56 + 0.64 + 5.76 = 8.96

    Degrees of freedom:
      df = G - 1 = 3 - 1 = 2

    Cluster-robust (CR1) variance of sum:
      Var(sum) = (G / (G - 1)) * sum(u_g^2)
               = (3 / 2) * 8.96
               = 1.5 * 8.96
               = 13.440

    Cluster-robust variance of the mean:
      Var(mean) = Var(sum) / (N^2)
                = 13.440 / 25
                = 0.53760

    Cluster-robust standard error of the mean:
      SE(mean) = sqrt(0.53760)
               ≈ 0.733212111

    t-statistic:
      t = mean / SE(mean)
        = 2.800 / 0.733212111
        ≈ 3.81881...
      t to 3 decimals: 3.819 (or 3.81881)

    One-sided p-value:
      With df = 2, upper-tail survival function:
      P(T_2 > 3.81881) ≈ 0.03112
    """
    diffs = [1.0, 3.0, 2.0, 3.0, 5.0]
    clusters = ["c1", "c1", "c2", "c3", "c3"]

    result = cr1_paired_t_test(diffs, clusters)

    assert result["mean_diff"] == pytest.approx(2.8, abs=1e-5)
    assert result["se"] == pytest.approx(0.733212, abs=1e-4)
    # Assert t-statistic to 3 decimals: 3.819
    assert round(result["t_stat"], 3) == 3.819
    assert result["df"] == 2
    assert result["p_value"] == pytest.approx(0.03112, abs=1e-4)


def test_cr1_mean_ci():
    """Verify CR1 confidence interval calculation."""
    values = [10.0, 12.0, 15.0, 13.0]
    clusters = ["g1", "g1", "g2", "g2"]
    ci = cr1_mean_ci(values, clusters)
    assert ci["mean"] == pytest.approx(12.5, abs=1e-5)
    assert ci["df"] == 1
    assert ci["ci_lower"] < 12.5 < ci["ci_upper"]
