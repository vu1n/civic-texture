"""Per-dimension mismatch models: ridge OLS predicting each texture from exogenous features.

For each texture dimension we fit `texture ~ demographics + geography + migration + industry +
politics + policy`, and mismatch = actual − predicted (residual, in score points). Features are
all non-law (no leakage). Reports in-sample, k-fold, and leave-one-state-out R² so we score the
model honestly. Pure Python — no numpy.
"""
from __future__ import annotations

import math

# Exogenous feature pool (record keys). Curate freely — this is the FE surface.
FEATURES: list[str] = [
    # geography / scale
    "log_density", "log_population", "latitude", "land_area_sqmi",
    # economy / housing market
    "median_home_value", "median_income", "rent_burden", "poverty_rate",
    "college_attainment_rate", "renter_share", "gini_index",
    # composition
    "foreign_born_share", "over_65_share", "diversity_index", "hispanic_share", "black_share",
    # rootedness / churn
    "born_in_state_share", "mover_rate", "inmig_diff_state_share", "edu_sorting",
    # industry
    "ind_public_admin_share", "ind_tourism_share", "ind_ag_mining_share",
    "ind_fire_share", "ind_manufacturing_share",
    # built form
    "single_family_share", "multifamily_share",
    # politics
    "dem_margin_2024", "dem_margin_change_2012_2024", "vote_volatility", "lean_vs_state",
    # institutional / policy / region
    "control_state", "cannabis_rec", "region_south", "region_west", "region_midwest",
]

# (target_score, mismatch_field, expected_field)
TARGETS = [
    ("law_texture_score", "mismatch_score", "expected_law_texture_score"),
    ("housing_texture_score", "housing_mismatch", "expected_housing_texture"),
    ("enforcement_texture_score", "enforcement_mismatch", "expected_enforcement_texture"),
    ("morality_texture_score", "morality_mismatch", "expected_morality_texture"),
]

# Tuned by 5-fold + leave-one-state-out CV. At n≈2,000 counties the fit is insensitive to ridge
# over 10–100 (avg per-dimension cv5 ≈ 0.15; morality best ≈0.21, law composite weakest ≈0.09,
# cross-state transfer ≈0). Mid value chosen.
RIDGE = 30.0


def _feat(rec: dict, key: str) -> float | None:
    v = rec.get(key)
    if v is None:
        return None
    if key == "land_area_sqmi" and v > 0:
        return math.log10(v)  # heavy-tailed → log
    return float(v)


def _solve(A: list[list[float]], b: list[float]) -> list[float]:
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


def _design(records: list[dict]) -> list[list[float]]:
    """Standardized feature matrix (impute missing → column mean → 0), full-data scaling."""
    n, p = len(records), len(FEATURES)
    raw = [[_feat(r, k) for k in FEATURES] for r in records]
    means, stds = [], []
    for j in range(p):
        vals = [raw[i][j] for i in range(n) if raw[i][j] is not None]
        mu = sum(vals) / len(vals) if vals else 0.0
        var = sum((v - mu) ** 2 for v in vals) / len(vals) if vals else 0.0
        means.append(mu)
        stds.append(math.sqrt(var) or 1.0)
    return [[((raw[i][j] if raw[i][j] is not None else means[j]) - means[j]) / stds[j]
             for j in range(p)] for i in range(n)]


def _fit(X: list[list[float]], y: list[float], idx: list[int], ridge: float):
    p = len(FEATURES)
    ybar = sum(y[i] for i in idx) / len(idx)
    A = [[0.0] * p for _ in range(p)]
    b = [0.0] * p
    for i in idx:
        xi, yc = X[i], y[i] - ybar
        for j in range(p):
            xij = xi[j]
            row = A[j]
            for k in range(p):
                row[k] += xij * xi[k]
            b[j] += xij * yc
    for j in range(p):
        A[j][j] += ridge
    return _solve(A, b), ybar


def _predict(X: list[list[float]], beta: list[float], ybar: float, i: int) -> float:
    return ybar + sum(X[i][j] * beta[j] for j in range(len(beta)))


def _r2(pairs: list[tuple[float, float]]) -> float | None:
    if not pairs:
        return None
    ybar = sum(a for a, _ in pairs) / len(pairs)
    ss_tot = sum((a - ybar) ** 2 for a, _ in pairs)
    ss_res = sum((a - p) ** 2 for a, p in pairs)
    return round(1 - ss_res / ss_tot, 3) if ss_tot else None


def _fit_target(records, X, target, mismatch_field, expected_field, ridge):
    n = len(records)
    y = [float(r[target]) for r in records]
    allidx = list(range(n))

    beta, ybar = _fit(X, y, allidx, ridge)               # full fit → residuals
    insample = []
    for i in range(n):
        pred = _predict(X, beta, ybar, i)
        records[i][expected_field] = round(pred, 1)
        records[i][mismatch_field] = round(y[i] - pred, 1)
        insample.append((y[i], pred))

    # 5-fold CV (deterministic by index) and leave-one-state-out CV.
    kfold = []
    for k in range(5):
        test = [i for i in allidx if i % 5 == k]
        train = [i for i in allidx if i % 5 != k]
        bk, yk = _fit(X, y, train, ridge)
        kfold += [(y[i], _predict(X, bk, yk, i)) for i in test]
    states = sorted({r["state"] for r in records})
    loso = []
    for st in states:
        test = [i for i in allidx if records[i]["state"] == st]
        train = [i for i in allidx if records[i]["state"] != st]
        if not train:
            continue
        bs, ys = _fit(X, y, train, ridge)
        loso += [(y[i], _predict(X, bs, ys, i)) for i in test]

    ss_res = sum((a - p) ** 2 for a, p in insample)
    return {
        "r2_insample": _r2(insample),
        "r2_cv5": _r2(kfold),
        "r2_loso": _r2(loso),
        "rmse": round(math.sqrt(ss_res / n), 2),
        "coefficients": {FEATURES[j]: round(beta[j], 2) for j in range(len(FEATURES))},
    }


def compute_mismatch(records: list[dict], ridge: float = RIDGE) -> dict:
    """Fit all dimension models, write mismatch/expected onto records, return per-target info.

    Only counties with real demographics are fit/predicted (others lack exogenous features and
    would be pure imputation); excluded counties get null mismatch/expected.
    """
    fit = [r for r in records if r.get("demographics_real", True)]
    for r in records:  # default: null; fit rows are overwritten below
        for _t, mf, ef in TARGETS:
            r[ef] = None
            r[mf] = None
        r["mismatch_label"] = None
    n = len(fit)
    if n < len(FEATURES) + 5:
        return {"note": "insufficient rows to fit", "n": n}
    records = fit  # the rest of the routine fits + writes only the real-demographics subset

    X = _design(records)
    info: dict = {"n": n, "n_features": len(FEATURES), "ridge": ridge, "features": FEATURES, "targets": {}}
    for target, mf, ef in TARGETS:
        info["targets"][target] = _fit_target(records, X, target, mf, ef, ridge)

    for r in records:
        mm = r["mismatch_score"]
        r["mismatch_label"] = (
            "more_texture_than_peers" if mm >= 10 else
            "less_texture_than_peers" if mm <= -10 else "in_line_with_peers"
        )
    return info
