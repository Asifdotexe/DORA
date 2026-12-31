"""
Lightweight, pure-NumPy linear regression assumption diagnostics with student-friendly explanations.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

_MAX_SAMPLE_ROWS = 2_500


@dataclass(frozen=True)
class AssumptionResult:
    """Single regression assumption check with numeric evidence and plain-English explanation."""

    name: str
    status: str  # "Pass" | "Warn"
    metric: str
    evidence: str
    explanation: str


def check_linear_regression_assumptions(df: pd.DataFrame, target_column: str) -> list[AssumptionResult]:
    """
    Run fast OLS-based linear regression assumption checks for a numeric target.
    Returns an empty list if target is missing, non-numeric, or has insufficient data.
    """
    if df.empty or target_column not in df.columns:
        return []
    target_series = df[target_column]
    if (
        not pd.api.types.is_numeric_dtype(target_series)
        or pd.api.types.is_bool_dtype(target_series)
        or target_series.nunique(dropna=True) <= 2
    ):
        return []

    sample = df.iloc[:: max(1, len(df) // _MAX_SAMPLE_ROWS)].iloc[:_MAX_SAMPLE_ROWS] if len(df) > _MAX_SAMPLE_ROWS else df
    num_cols = [
        c
        for c in sample.select_dtypes(include=["number"]).columns
        if c != target_column and not pd.api.types.is_bool_dtype(sample[c]) and sample[c].nunique(dropna=True) > 1
    ]
    cat_cols = [
        c
        for c in sample.select_dtypes(include=["object", "category", "string", "bool"]).columns
        if c != target_column and 2 <= sample[c].nunique(dropna=True) <= 10
    ]

    if not num_cols and not cat_cols:
        return []

    parts = [sample[num_cols].copy()] if num_cols else []
    if cat_cols:
        parts.append(pd.get_dummies(sample[cat_cols], drop_first=True, dtype=float))

    x_df = pd.concat(parts, axis=1)
    combined = pd.concat([x_df, sample[[target_column]]], axis=1).dropna()
    if len(combined) < 20 or combined.shape[1] < 2:
        return []

    y = combined[target_column].to_numpy(dtype=float)
    x_raw = combined.drop(columns=[target_column]).to_numpy(dtype=float)
    x_design = np.column_stack([np.ones(len(y)), x_raw])

    beta, _, _, _ = np.linalg.lstsq(x_design, y, rcond=None)
    y_hat = x_design @ beta
    resid = y - y_hat

    ss_res = float(np.sum(resid**2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 0.0

    # 1. Linearity check: does adding y_hat^2 improve R^2 noticeably?
    y_hat_std = (y_hat - np.mean(y_hat)) / (np.std(y_hat) + 1e-12)
    x_quad = np.column_stack([x_design, y_hat_std**2])
    beta_q, _, _, _ = np.linalg.lstsq(x_quad, y, rcond=None)
    ss_res_q = float(np.sum((y - x_quad @ beta_q) ** 2))
    r2_q = 1.0 - (ss_res_q / ss_tot) if ss_tot > 1e-12 else 0.0
    delta_r2 = max(0.0, r2_q - r2)
    lin_status = "Pass" if delta_r2 < 0.05 else "Warn"
    lin_ev = f"OLS R²={r2:.2f}, quadratic ΔR²={delta_r2:.3f}"
    lin_exp = (
        "The features and target follow a straight line."
        if lin_status == "Pass"
        else f"The relationship curves instead of staying straight (adding a curve raised R² by {delta_r2:.3f}). Try polynomial features or a tree model."
    )

    # 2. Homoscedasticity: correlation between |residuals| and fitted values
    abs_resid = np.abs(resid)
    if np.std(abs_resid) > 1e-12 and np.std(y_hat) > 1e-12:
        het_r = abs(float(np.corrcoef(abs_resid, y_hat)[0, 1]))
    else:
        het_r = 0.0
    het_status = "Pass" if het_r < 0.25 else "Warn"
    het_ev = f"|r(|resid|, fitted)|={het_r:.2f}"
    het_exp = (
        "Prediction errors stay roughly the same size across both small and large target values."
        if het_status == "Pass"
        else f"Prediction errors grow larger as the predicted value increases (|r|={het_r:.2f}). Confidence intervals and p-values will be unreliable; try transforming the target (like log1p)."
    )

    # 3. Residual normality: skewness & excess kurtosis
    r_std = np.std(resid)
    if r_std > 1e-12:
        z = (resid - np.mean(resid)) / r_std
        skew = float(np.mean(z**3))
        kurt = float(np.mean(z**4) - 3.0)
    else:
        skew, kurt = 0.0, 0.0
    norm_status = "Pass" if abs(skew) < 1.0 and abs(kurt) < 3.0 else "Warn"
    norm_ev = f"skew={skew:.2f}, excess kurtosis={kurt:.2f}"
    norm_exp = (
        "The leftover errors look roughly bell shaped with no extreme outliers."
        if norm_status == "Pass"
        else f"The leftover errors are lopsided or heavy tailed (skew={skew:.2f}, kurtosis={kurt:.2f}). Skewed targets like prices or charges can pull the line off; try log1p({target_column})."
    )

    # 4. Multicollinearity: max VIF across numeric predictors
    max_vif = 1.0
    if len(num_cols) >= 2:
        corr = combined[num_cols].corr().to_numpy(dtype=float)
        try:
            inv_corr = np.linalg.pinv(corr)
            max_vif = float(np.max(np.diag(inv_corr)))
        except np.linalg.LinAlgError:
            max_vif = 1.0
    vif_status = "Pass" if max_vif < 5.0 else "Warn"
    vif_ev = f"max VIF={max_vif:.2f}"
    vif_exp = (
        "Your numeric input columns are independent enough that each feature's effect is clear."
        if vif_status == "Pass"
        else f"Some numeric input columns are strongly correlated with each other (max VIF={max_vif:.2f}), making it hard to tell which feature actually drives the prediction."
    )

    return [
        AssumptionResult("Linearity", lin_status, f"R² {r2:.2f}", lin_ev, lin_exp),
        AssumptionResult("Homoscedasticity", het_status, f"|r| {het_r:.2f}", het_ev, het_exp),
        AssumptionResult("Residual normality", norm_status, f"skew {skew:.2f}", norm_ev, norm_exp),
        AssumptionResult("Multicollinearity", vif_status, f"VIF {max_vif:.2f}", vif_ev, vif_exp),
    ]
