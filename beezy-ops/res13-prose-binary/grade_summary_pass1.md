# RES-13 Prose Binary Availability Test — Grade Summary

- **Evaluated at:** `2026-11-19T03:22:21.288912+00:00`
- **Primary Cases:** 8441 | **Abstentions:** 3 (0.04%)

## Overall Verdicts

| Claim | Bar / Prong | Result / n | Verdict |
|---|---|---|---|
| **Claim (a) — Binary Accuracy** | Precision ≥ base+0.15, Recall ≥ 0.25, Gain ≥ 0.010 nats (p<0.05) | n=8438, Gain=0.1203 nats, p=0.0000 | **PASS** |
| **Claim (b) — Lead Time** | Median ≥ 1 day, Share(≥1) ≥ 50% | n=479, Median=1.0, Share(≥1)=54.07% | **PASS** |
| **Claim (c) — Absorber Effect** | Δmin ≥ +2.0 (CI>0), Δpts > 0 (CI>0) | n=750, Δmin=+0.28 [-0.53, +1.09], Δpts=+0.73 [+0.04, +1.42] | **FAIL** |
| Claim (b) — Market Move | Secondary OddsAccum window | Not attempted in this pass | UNMEASURABLE |
| Claim (c) — Price Capture | Secondary OddsAccum window | Not attempted in this pass | UNMEASURABLE |

