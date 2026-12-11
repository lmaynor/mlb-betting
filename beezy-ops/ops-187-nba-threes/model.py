"""OPS-187 threes distribution.

Primary (agy Q1): two-stream. 3PA volume conditional on minutes is Negative
Binomial; made threes are exact Binomial thinning by a three-level shrunk
make-rate (Q2). Minutes are a discrete distribution (Q4): causal DNP mass at
0 plus a 7-node truncated-Normal quantile grid, convolved node by node.
Served distribution = mixture PMF with a single dev-fit LOG-RATE shift (Q3)
applied to the volume mean. Fork (dev only): direct NB on 3PM.
No market price appears in any feature, fit, or prediction here.
"""
from __future__ import annotations
import numpy as np
from scipy.stats import norm, nbinom
from scipy.special import gammaln

MAXK = 20
GRID = np.arange(MAXK + 2)          # 0..21, last cell = tail bucket
NODES = np.linspace(0.05, 0.95, 7)
LEAGUE_PCT = 0.358

def shrunk_make_rate(career_makes, career_att, make_ewm,
                     stratum_pct=LEAGUE_PCT, m_career=250.0, m_recent=375.0):
    """Q2 three-level shrinkage: stratum -> career anchor -> slow EWM form."""
    p_career = (career_makes + m_career * stratum_pct) / (career_att + m_career) \
        if career_att + m_career > 0 else stratum_pct
    if make_ewm is None or np.isnan(make_ewm):
        return float(p_career)
    # EWM form treated as m_recent pseudo-attempts at the EWM rate
    return float((m_recent * make_ewm + m_recent * p_career) / (2 * m_recent))

def _nb_pmf(mu, size, kmax=40):
    p = size / (size + mu)
    return nbinom.pmf(np.arange(kmax + 1), size, p)

def _thin(att_pmf, p_make):
    """Exact Binomial thinning of an attempt-count PMF."""
    a = np.arange(len(att_pmf))
    out = np.zeros(MAXK + 2)
    for k in range(MAXK + 1):
        m = a[a >= k]
        logc = gammaln(m + 1) - gammaln(k + 1) - gammaln(m - k + 1)
        out[k] = np.sum(att_pmf[a >= k] * np.exp(logc) * p_make**k * (1 - p_make)**(m - k))
    out[MAXK + 1] = max(0.0, 1.0 - out[:MAXK + 1].sum())
    return out / out.sum()

def minutes_nodes(min_mean, min_sd, dnp_rate):
    sd = max(float(min_sd), 1.0)
    qs = norm.ppf(NODES, loc=min_mean, scale=sd)
    qs = np.clip(qs, 1.0, 48.0)
    w = np.full(len(NODES), (1.0 - dnp_rate) / len(NODES))
    return qs, w, float(np.clip(dnp_rate, 0.0, 0.6))

def threes_pmf(row, params, log_shift=0.0):
    """row: feature dict. params: fit dict (pa3_size, adj coefs, make priors)."""
    p_make = shrunk_make_rate(row.get("career_makes", 0.0), row.get("career_att", 0.0),
                              row.get("make_ewm", np.nan),
                              params.get("stratum_pct", LEAGUE_PCT),
                              params.get("m_career", 250.0), params.get("m_recent", 375.0))
    adj = (params.get("b_pace", 0.0) * (row.get("pace", 100.0) - 100.0) / 100.0
           + params.get("b_conc", 0.0) * (row.get("opp_pa3_conc", 30.0) - 30.0) / 30.0)
    p_make = float(np.clip(p_make * np.exp(params.get("b_opppct", 0.0)
                     * ((row.get("opp_pct_allowed", LEAGUE_PCT) or LEAGUE_PCT) - LEAGUE_PCT)), 0.05, 0.60))
    nodes, w, p_dnp = minutes_nodes(row.get("min_mean", 20.0), row.get("min_sd", 5.0),
                                    row.get("dnp_rate", 0.0))
    pmf = np.zeros(MAXK + 2); pmf[0] += p_dnp
    for m, wi in zip(nodes, w):
        mu_a = max(row.get("pa3_per_min", 0.12) * m * np.exp(adj + log_shift), 1e-6)
        pmf += wi * _thin(_nb_pmf(mu_a, params.get("pa3_size", 6.0)), p_make)
    return pmf / pmf.sum()

def direct_nb_pmf(row, params, log_shift=0.0):
    """Dev fork: direct NB on 3PM (OPS-184 mirror)."""
    nodes, w, p_dnp = minutes_nodes(row.get("min_mean", 20.0), row.get("min_sd", 5.0),
                                    row.get("dnp_rate", 0.0))
    pmf = np.zeros(MAXK + 2); pmf[0] += p_dnp
    rate = row.get("pa3_per_min", 0.12) * row.get("make_rate_naive", LEAGUE_PCT)
    for m, wi in zip(nodes, w):
        mu = max(rate * m * np.exp(log_shift), 1e-6)
        full = _nb_pmf(mu, params.get("direct_size", 4.0), kmax=MAXK + 1)
        pmf += wi * full[:MAXK + 2]
    return pmf / pmf.sum()

def p_over(pmf, rung):
    """P(3PM > rung) for a half-point rung; pushes impossible by construction."""
    k = int(np.floor(rung)) + 1
    return float(pmf[k:].sum())

def active_conditional(pmf, p_dnp):
    """Q4: PMF conditional on playing, for void-on-DNP books."""
    out = pmf.copy()
    out[0] = max(out[0] - p_dnp, 0.0)
    s = out.sum()
    return out / s if s > 0 else pmf

# --- Paired arms (grade.py uses these; they live here so the fit is one place) ---
def incumbent_pmf(row, params):
    """[reconstructed incumbent] Shared-engine Tier-1 threes component:
    causal EWM 3PM/min x EWM minutes, Poisson. Pinned logic, zero tuning
    on dev/holdout (agy Q6)."""
    mu = max(row.get("pm3_per_min", 0.045) * row.get("min_mean", 20.0), 1e-6)
    from scipy.stats import poisson
    full = poisson.pmf(np.arange(MAXK + 2), mu)
    return full / full.sum()

def naive_poisson_pmf(row, params):
    return incumbent_pmf(row, params)  # Naive-1 is the same closed form, reported separately

def naive_nb_pmf(row, params):
    r = dict(row); r["make_rate_naive"] = row.get("pm3_per_min", 0.045) / max(row.get("pa3_per_min", 0.12), 1e-6)
    return direct_nb_pmf(r, {"direct_size": params.get("pooled_size", 3.0)})
