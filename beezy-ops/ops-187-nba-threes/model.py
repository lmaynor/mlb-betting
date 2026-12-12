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

# --- Exact mini-batched PMF convolution (MOD-42..47 Neon fix program, ITEM 2) ---
# The unbatched path above prices one row at a time (small allocations, but a
# fully vectorized all-rows convolution would need an
# (n_rows, n_nodes, n_attempts, n_makes) array: for the dev panel that is
# 10,271 x 7 x 41 x 21 x 8 bytes ~= 495 MB before copies, which is what pushed
# the grade into the 1,536 MB memory gate). The batched path below computes
# the IDENTICAL discrete mixture in mini-batches of BATCH_SIZE rows: the
# per-batch kernel is 256 x 41 x 21 x 8 bytes ~= 6.9 MB (plus the NB attempt
# PMF and thinned output, ~30 MB total working set per batch). No Monte Carlo,
# no approximation: same NB attempt PMF, same exact Binomial thinning, same
# minutes-node mixture, same DNP mass at 0, same row normalization.
BATCH_SIZE = 256
_ATT_KMAX = 40                       # attempt-PMF support, mirrors _nb_pmf default
_LOGC = None                         # (attempts x makes) log binomial coefficients

def _log_binom_table():
    global _LOGC
    if _LOGC is None:
        a = np.arange(_ATT_KMAX + 1)[:, None]
        k = np.arange(MAXK + 1)[None, :]
        with np.errstate(invalid="ignore"):
            lc = gammaln(a + 1) - gammaln(k + 1) - gammaln(a - k + 1)
        _LOGC = np.where(a >= k, lc, -np.inf)
    return _LOGC

def _nb_pmf_batch(mu, size, kmax=_ATT_KMAX):
    """(B,) means -> (B, kmax+1) NB PMF; identical formula to _nb_pmf."""
    mu = np.asarray(mu, dtype=float)
    p = size / (size + mu)
    return nbinom.pmf(np.arange(kmax + 1)[None, :], size, p[:, None])

def _thin_batch(att_pmf, p_make):
    """Exact Binomial thinning, batched: (B, A) attempt PMF x (B,) make rate
    -> (B, MAXK+2) made-threes PMF. Same math as _thin, vectorized."""
    att = np.asarray(att_pmf, dtype=float)
    pm = np.clip(np.asarray(p_make, dtype=float), 1e-9, 1 - 1e-9)
    logc = _log_binom_table()                                   # (A, K)
    a = np.arange(att.shape[1])[None, :, None]
    k = np.arange(MAXK + 1)[None, None, :]
    kern = np.exp(logc[None, :, :] + k * np.log(pm)[:, None, None]
                  + (a - k) * np.log1p(-pm)[:, None, None])     # (B, A, K)
    out = np.zeros((att.shape[0], MAXK + 2))
    out[:, :MAXK + 1] = np.einsum("ba,bak->bk", att, kern)
    out[:, MAXK + 1] = np.maximum(0.0, 1.0 - out[:, :MAXK + 1].sum(axis=1))
    return out / out.sum(axis=1, keepdims=True)

def _col(rows, key, default):
    """Column extraction with EXACTLY the per-row dict.get semantics: a
    missing key or a None value falls back to the default; a stored NaN is
    preserved (the unbatched path propagates it, and parity requires the
    batched path to propagate it identically)."""
    out = []
    for r in rows:
        v = r.get(key, default)
        out.append(float(default) if v is None else float(v))
    return np.array(out, dtype=float)

def _make_rate_vec(rows, params):
    cm = _col(rows, "career_makes", 0.0)
    ca = _col(rows, "career_att", 0.0)
    stratum = params.get("stratum_pct", LEAGUE_PCT)
    m_c = params.get("m_career", 250.0); m_r = params.get("m_recent", 375.0)
    p_career = (cm + m_c * stratum) / (ca + m_c)
    ewm_raw = [r.get("make_ewm", np.nan) for r in rows]
    ewm = np.array([np.nan if v is None else float(v) for v in ewm_raw], dtype=float)
    p_recent = (m_r * ewm + m_r * p_career) / (2 * m_r)
    return np.where(np.isnan(ewm), p_career, p_recent)

def _nodes_batch(rows):
    mean = _col(rows, "min_mean", 20.0)
    sd = np.maximum(_col(rows, "min_sd", 5.0), 1.0)
    dnp = np.clip(_col(rows, "dnp_rate", 0.0), 0.0, 0.6)
    qs = np.clip(norm.ppf(NODES[None, :], loc=mean[:, None], scale=sd[:, None]), 1.0, 48.0)
    w = np.full(qs.shape, 1.0 / len(NODES)) * (1.0 - dnp)[:, None]
    return qs, w, dnp

def threes_pmf_batch(rows, params, log_shift=0.0, batch_size=BATCH_SIZE):
    """Batched twin of threes_pmf: list of feature dicts -> (n, MAXK+2) PMFs.
    Processes rows in mini-batches of `batch_size`; results are independent
    of batch_size (verified to <1e-12 against the unbatched path in tests)."""
    rows = list(rows)
    out = np.zeros((len(rows), MAXK + 2))
    for s in range(0, len(rows), batch_size):
        chunk = rows[s:s + batch_size]
        p_make = _make_rate_vec(chunk, params)
        adj = (params.get("b_pace", 0.0) * (_col(chunk, "pace", 100.0) - 100.0) / 100.0
               + params.get("b_conc", 0.0) * (_col(chunk, "opp_pa3_conc", 30.0) - 30.0) / 30.0)
        opp_pct = np.array([float(r.get("opp_pct_allowed") or LEAGUE_PCT) for r in chunk])
        p_make = np.clip(p_make * np.exp(params.get("b_opppct", 0.0)
                         * (opp_pct - LEAGUE_PCT)), 0.05, 0.60)
        nodes, w, p_dnp = _nodes_batch(chunk)
        pa3 = _col(chunk, "pa3_per_min", 0.12)
        pmf = np.zeros((len(chunk), MAXK + 2)); pmf[:, 0] += p_dnp
        for j in range(nodes.shape[1]):
            mu_a = np.maximum(pa3 * nodes[:, j] * np.exp(adj + log_shift), 1e-6)
            pmf += w[:, j][:, None] * _thin_batch(
                _nb_pmf_batch(mu_a, params.get("pa3_size", 6.0)), p_make)
        out[s:s + len(chunk)] = pmf / pmf.sum(axis=1, keepdims=True)
    return out

def direct_nb_pmf_batch(rows, params, log_shift=0.0, batch_size=BATCH_SIZE):
    """Batched twin of direct_nb_pmf."""
    rows = list(rows)
    out = np.zeros((len(rows), MAXK + 2))
    for s in range(0, len(rows), batch_size):
        chunk = rows[s:s + batch_size]
        nodes, w, p_dnp = _nodes_batch(chunk)
        rate = _col(chunk, "pa3_per_min", 0.12) * _col(chunk, "make_rate_naive", LEAGUE_PCT)
        pmf = np.zeros((len(chunk), MAXK + 2)); pmf[:, 0] += p_dnp
        for j in range(nodes.shape[1]):
            mu = np.maximum(rate * nodes[:, j] * np.exp(log_shift), 1e-6)
            full = _nb_pmf_batch(mu, params.get("direct_size", 4.0), kmax=MAXK + 1)
            pmf += w[:, j][:, None] * full[:, :MAXK + 2]
        out[s:s + len(chunk)] = pmf / pmf.sum(axis=1, keepdims=True)
    return out

def incumbent_pmf_batch(rows, params, log_shift=0.0, batch_size=BATCH_SIZE):
    """Batched twin of incumbent_pmf (log_shift accepted for a uniform API)."""
    from scipy.stats import poisson
    rows = list(rows)
    mu = np.maximum(_col(rows, "pm3_per_min", 0.045) * _col(rows, "min_mean", 20.0), 1e-6)
    full = poisson.pmf(np.arange(MAXK + 2)[None, :], mu[:, None])
    return full / full.sum(axis=1, keepdims=True)

_BATCHED = None

def pmf_batch(rows, params, fn, log_shift=0.0, batch_size=BATCH_SIZE):
    """Dispatch to the batched twin of a per-row PMF function."""
    global _BATCHED
    if _BATCHED is None:
        _BATCHED = {threes_pmf: threes_pmf_batch, direct_nb_pmf: direct_nb_pmf_batch,
                    incumbent_pmf: incumbent_pmf_batch}
    if fn not in _BATCHED:
        raise ValueError(f"no batched twin for {fn!r}; refusing the unbatched grade path")
    return _BATCHED[fn](rows, params, log_shift, batch_size)

def p_over_batch(pmfs, rungs):
    """Vectorized p_over over a (n, MAXK+2) PMF matrix and per-row rungs."""
    pmfs = np.asarray(pmfs, dtype=float)
    rungs = np.asarray(rungs, dtype=float)
    k = (np.floor(rungs) + 1).astype(int)          # first made-count above the rung
    cdf = np.cumsum(pmfs, axis=1)
    idx = np.arange(len(pmfs))
    return 1.0 - cdf[idx, k - 1]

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
