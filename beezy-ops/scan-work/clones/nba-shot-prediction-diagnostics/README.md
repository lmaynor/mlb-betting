# NBA Shot Prediction — Calibration & Residual Diagnostics

A rigorous framework for **diagnosing probabilistic model failures** in binary classification, illustrated through NBA shot prediction. Goes beyond accuracy to ask: *where* does the model fail, *at what prediction levels*, and *how do we fix it?*

---

## Overview

Most ML pipelines stop at accuracy or AUC. This project builds a **systematic diagnostic toolkit** to answer richer questions about probabilistic classifiers:

| Diagnostic | Question Answered |
|---|---|
| **Residual vs. Feature** | *Where in feature space* is the model biased? |
| **Calibration Plot** | *At what prediction levels* is confidence miscalibrated? |
| **ECE / MCE** | How large is the miscalibration, in one number? |
| **Brier Decomposition** | Is error from uncertainty, poor resolution, or miscalibration? |
| **Covariate Shift Test** | Has the data distribution changed at deployment? |
| **Recalibration Comparison** | Which post-hoc fix (Platt, Isotonic, Temperature) works best? |

The four model archetypes studied:

| Model | Failure Mode | Key Signal |
|---|---|---|
| `p_good` | None (baseline) | Flat residuals, calibration follows 45° |
| `p_overfit` | High variance / overconfidence | S-curve in calibration, extreme predicted probs |
| `p_underfit` | High bias / missing features | Systematic residual drift vs. features |
| `p_good` on playoff data | Covariate shift | Residual drift + distribution mismatch |

---

## Project Structure

```
nba-shot-prediction-diagnostics/
├── src/
│   └── shot_prediction/
│       ├── __init__.py
│       ├── diagnostics.py
│       ├── recalibration.py
│       ├── shift_detection.py
│       ├── models.py
│       └── visualization.py
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_model_diagnostics.ipynb
│   ├── 03_covariate_shift.ipynb
│   └── 04_recalibration.ipynb
├── data/
├── reports/
│   └── figures/
├── tests/
│   ├── test_diagnostics.py
│   └── test_recalibration.py
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Key Analyses

### 1. Pearson Residual Diagnostics
$$r_i = \frac{y_i - \hat{p}(x_i)}{\sqrt{\hat{p}(x_i)(1 - \hat{p}(x_i))}}$$

Under a correctly specified model, $E[r_i] = 0$ and $\text{Var}[r_i] = 1$. A LOWESS smoother overlaid on residual scatter plots reveals nonlinear bias patterns invisible to global metrics.

### 2. Calibration & ECE
Expected Calibration Error quantifies the gap between predicted confidence and empirical accuracy:
$$\text{ECE} = \sum_{m=1}^{M} \frac{|B_m|}{n} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$$

### 3. Brier Score Decomposition (Murphy 1973)
$$\text{BS} = \underbrace{\overline{p(1-p)}}_{\text{Uncertainty}} - \underbrace{\sum_k n_k(\bar{y}_k - \bar{y})^2/n}_{\text{Resolution}} + \underbrace{\sum_k n_k(\bar{y}_k - \bar{p}_k)^2/n}_{\text{Reliability}}$$

Lower reliability = better calibration. Higher resolution = more discriminative power.

### 4. Covariate Shift Detection
Kolmogorov–Smirnov tests compare each feature's marginal distribution between training and test populations. Significant shift triggers a domain adaptation strategy.

---

## Calibration Methods Compared

| Method | Assumption | Best When |
|---|---|---|
| **Platt Scaling** | Logistic sigmoid correction | Overfit models, small calibration sets |
| **Isotonic Regression** | Monotone non-parametric | Larger calibration sets, non-sigmoid miscalibration |
| **Temperature Scaling** | Single-param softmax rescaling | Overconfident deep models |
| **Beta Calibration** | Beta CDF mapping | Flexible, avoids boundary effects |
| **Pooled Refit** | Full model retraining | Covariate shift with new labeled data |

---

## Quickstart

### Installation

```bash

# Create a virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
```

### Run the Full Diagnostic Pipeline

```bash
python main.py
```

This runs all four stages in sequence: model diagnostics → covariate shift detection → recalibration comparison → final predictions on `eval2`.

### Run Notebooks

```bash
jupyter lab notebooks/
```

---

## Results Summary

### Calibration Metrics on test1

| Model | Log-Loss | Brier Score | ECE | Reliability |
|---|---|---|---|---|
| Good | ~0.63 | ~0.21 | Low | Low |
| Overfit | Higher | Higher | S-curve | High |
| Underfit | Highest | Highest | Moderate | Moderate |

### Playoff Data (test2) — Before vs. After Recalibration

| Approach | Log-Loss | Notes |
|---|---|---|
| Original good model | Degraded | Covariate shift |
| Platt scaling | Improved | Simple, robust |
| Isotonic regression | Best on test2 | Flexible but can overfit calibration set |
| Pooled logistic refit | Competitive | Full retraining with playoff data |

---

## Methodology

### Why Pearson Residuals?

Standard residuals $y_i - \hat{p}_i$ are heteroscedastic for binary outcomes, larger variance near $\hat{p} = 0.5$. Pearson residuals normalize this, so a flat smoother at zero genuinely means no systematic bias rather than masked variance.

### Why Brier Decomposition Over Just Log-Loss?

Log-loss penalizes confident wrong predictions heavily (useful!), but doesn't separate *why* a model is wrong. The Murphy decomposition tells you whether you should focus on better features (resolution), better fitting (reliability), or whether the task is just inherently hard (uncertainty).

### Covariate Shift vs. Model Failure

The key insight from the playoff analysis: the `p_good` model isn't broken — it's being evaluated on a different population. Shot distance distribution shifts dramatically (mean +3 feet), defenders are closer, and shooter skill is higher. Residual drift + KS test confirmation diagnoses *distribution shift*, not *model misspecification*.

---

## Extending This Work

- **Conformal prediction**: Replace point probabilities with valid prediction sets
- **SHAP-based residual attribution**: Attribute residual variance to individual features
- **Online recalibration**: Update calibration in real time as new shots come in
- **Multiclass generalization**: Extend to shot type classification (2pt, 3pt, foul)
- **Temporal shift analysis**: Track calibration drift across seasons
