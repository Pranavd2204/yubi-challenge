# VoiceGuard AI — Mathematical Risk Scoring Formulation

VoiceGuard AI computes an explicit, non-probabilistic **Weighted Severity Risk Index** in `[0.0, 100.0]` (`src/evaluation/risk.py`).

> **Disclaimer:** `risk_score` is a deterministic compliance severity index, **not** a calibrated probability of regulatory breach.

## 1. Severity Weights

| Severity | Base Weight $W_s$ |
|---|---|
| `NONE` | `0.0` |
| `INFORMATIONAL` | `5.0` |
| `LOW` | `15.0` |
| `MEDIUM` | `35.0` |
| `HIGH` | `65.0` |
| `CRITICAL` | `90.0` |

## 2. Per-Finding & Aggregate Formula

For each active finding $i$ (excluding findings dismissed as `DISMISSED_FALSE_POSITIVE`):

$$s_i = W_{\text{sev}(i)} \times (0.70 + 0.30 \cdot c_i) \times u_i$$

where $c_i \in [0, 1]$ is the confidence score (`1.0` for deterministic rules) and $u_i = 0.80$ if `finding_status == UNCERTAIN` else `1.0`.

Aggregate score across $n$ active findings:

$$R_{\text{raw}} = \min\left(100.0,\; \max_i(s_i) + 4.0 \cdot \min(n - 1,\, 5)\right)$$

## 3. Critical Floor Invariant (Invariant 8)

If any active finding has `severity == CRITICAL` and `finding_status == CONFIRMED`:

$$R_{\text{final}} = \max(R_{\text{raw}},\, T_{\text{critical}})$$

where $T_{\text{critical}} = 85.0$ (`CRITICAL_RISK_THRESHOLD`). This guarantees a low average or multiple low-severity findings can never mask a critical safety breach.
