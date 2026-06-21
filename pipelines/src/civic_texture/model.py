"""Mismatch model: ridge-regularized OLS of law texture on real demographics + politics.

Mismatch = actual law_texture_score − model-predicted law_texture_score (a regression residual,
in 0–100 score points). Replaces the earlier heuristic percentile-proxy. Pure Python — no numpy.
"""
from __future__ import annotations

import math

# (name, extractor) — real ACS demographics + 2024 vote. Chosen to be informative and not
# badly collinear (homeowner_share dropped as 1 − renter_share, etc.).
MISMATCH_FEATURES: list[tuple[str, str]] = [
    ("log_population", "population"),
    ("median_income", "median_income"),
    ("median_home_value", "median_home_value"),
    ("college_attainment_rate", "college_attainment_rate"),
    ("renter_share", "renter_share"),
    ("poverty_rate", "poverty_rate"),
    ("foreign_born_share", "foreign_born_share"),
    ("over_65_share", "over_65_share"),
    ("hispanic_share", "hispanic_share"),
    ("black_share", "black_share"),
    ("dem_margin_2024", "dem_margin_2024"),
    ("turnout_rate", "turnout_rate"),
]


def _feature(name: str, key: str, rec: dict) -> float | None:
    v = rec.get(key)
    if v is None:
        return None
    if name == "log_population":
        return math.log10(max(1.0, float(v)))
    return float(v)


def _solve(A: list[list[float]], b: list[float]) -> list[float]:
    """Solve A x = b by Gauss-Jordan with partial pivoting (A is p×p, small)."""
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        if abs(M[c][c]) < 1e-12:
            continue
        inv = 1.0 / M[c][c]
        for j in range(c, n + 1):
            M[c][j] *= inv
        for r in range(n):
            if r != c and M[r][c]:
                f = M[r][c]
                for j in range(c, n + 1):
                    M[r][j] -= f * M[c][j]
    return [M[i][n] for i in range(n)]


def compute_mismatch(records: list[dict], ridge: float = 1.0) -> dict:
    """Fit the model, write mismatch_score / expected_law_texture_score / label onto each record.

    Returns model info (R², coefficients on standardized features) for metadata.
    """
    n = len(records)
    p = len(MISMATCH_FEATURES)
    if n < p + 2:  # too few rows to fit; leave a neutral residual
        for r in records:
            r["expected_law_texture_score"] = r.get("law_texture_score")
            r["mismatch_score"] = 0.0
            r["mismatch_label"] = "in_line_with_peers"
        return {"r2": None, "n": n, "note": "insufficient rows to fit"}

    raw = [[_feature(name, key, r) for name, key in MISMATCH_FEATURES] for r in records]
    y = [float(r["law_texture_score"]) for r in records]

    # Standardize each feature (impute missing → column mean → 0 after centering).
    means, stds = [], []
    for j in range(p):
        vals = [raw[i][j] for i in range(n) if raw[i][j] is not None]
        mu = sum(vals) / len(vals) if vals else 0.0
        var = sum((v - mu) ** 2 for v in vals) / len(vals) if vals else 0.0
        means.append(mu)
        stds.append(math.sqrt(var) or 1.0)
    X = [[((raw[i][j] if raw[i][j] is not None else means[j]) - means[j]) / stds[j]
          for j in range(p)] for i in range(n)]

    ybar = sum(y) / n
    yc = [v - ybar for v in y]

    # Ridge normal equations: (X'X + λI) β = X'yc  (intercept = ybar, unpenalized).
    A = [[sum(X[i][j] * X[i][k] for i in range(n)) for k in range(p)] for j in range(p)]
    for j in range(p):
        A[j][j] += ridge
    b = [sum(X[i][j] * yc[i] for i in range(n)) for j in range(p)]
    beta = _solve(A, b)

    ss_res = ss_tot = 0.0
    for i in range(n):
        pred = ybar + sum(X[i][j] * beta[j] for j in range(p))
        resid = y[i] - pred
        records[i]["expected_law_texture_score"] = round(pred, 1)
        mm = round(resid, 1)
        records[i]["mismatch_score"] = mm
        records[i]["mismatch_label"] = (
            "more_texture_than_peers" if mm >= 10 else
            "less_texture_than_peers" if mm <= -10 else "in_line_with_peers"
        )
        ss_res += resid * resid
        ss_tot += (y[i] - ybar) ** 2

    return {
        "r2": round(1 - ss_res / ss_tot, 3) if ss_tot else None,
        "rmse": round(math.sqrt(ss_res / n), 2),
        "n": n,
        "ridge": ridge,
        "features": [name for name, _ in MISMATCH_FEATURES],
        "coefficients": {MISMATCH_FEATURES[j][0]: round(beta[j], 2) for j in range(p)},
    }
