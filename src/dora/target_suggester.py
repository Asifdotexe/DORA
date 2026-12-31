"""
Mathematical target-variable inference engine for tabular datasets.

Filters out unsuitable columns (IDs, constants, high missingness, high-cardinality text)
and ranks remaining candidates by how strongly the rest of the dataset explains them
using R^2, Eta-squared, and Cramer's V^2.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

_MAX_SAMPLE_ROWS = 2_500
_MAX_CLASS_CARDINALITY = 20
_MAX_MISSING_RATIO = 0.40


@dataclass(frozen=True)
class TargetCandidate:
    """Ranked candidate target column with explainability score and human-readable reason."""

    column: str
    score: float
    task_type: str
    reason: str


def _is_id_like(series: pd.Series) -> bool:
    """Return True if series looks like a unique identifier or monotonic index."""
    non_null = series.dropna()
    n = len(non_null)
    if n == 0:
        return True
    nunique = int(non_null.nunique())
    if nunique <= 1:
        return True
    ratio = nunique / n
    if ratio > 0.90 and nunique > _MAX_CLASS_CARDINALITY:
        if pd.api.types.is_string_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype) or series.dtype == object:
            return True
        if pd.api.types.is_integer_dtype(series) and non_null.is_monotonic_increasing:
            return True
    return False


def _eta_squared(cat_codes: np.ndarray, num_vals: np.ndarray) -> float:
    """Compute ANOVA Eta-squared (between-group SS / total SS) in NumPy."""
    mask = (cat_codes >= 0) & ~np.isnan(num_vals)
    if mask.sum() < 4:
        return 0.0
    c = cat_codes[mask]
    y = num_vals[mask]
    total_var = float(np.var(y))
    if total_var <= 1e-12:
        return 0.0
    n_total = y.size
    overall_mean = float(np.mean(y))
    n_groups = int(c.max()) + 1
    counts = np.bincount(c, minlength=n_groups)
    sums = np.bincount(c, weights=y, minlength=n_groups)
    valid = counts > 0
    means = np.zeros(n_groups, dtype=float)
    means[valid] = sums[valid] / counts[valid]
    ss_between = float(np.sum(counts[valid] * (means[valid] - overall_mean) ** 2))
    ss_total = total_var * n_total
    return min(1.0, max(0.0, ss_between / ss_total)) if ss_total > 0 else 0.0


def _cramers_v_sq(codes_a: np.ndarray, codes_b: np.ndarray) -> float:
    """Compute bias-unadjusted Cramer's V^2 between two integer-encoded categorical arrays."""
    mask = (codes_a >= 0) & (codes_b >= 0)
    n = int(mask.sum())
    if n < 4:
        return 0.0
    a = codes_a[mask]
    b = codes_b[mask]
    ka = int(a.max()) + 1
    kb = int(b.max()) + 1
    if ka < 2 or kb < 2:
        return 0.0

    obs = np.bincount(a * kb + b, minlength=ka * kb).reshape(ka, kb).astype(float)
    row_sums = obs.sum(axis=1, keepdims=True)
    col_sums = obs.sum(axis=0, keepdims=True)
    expected = (row_sums @ col_sums) / n
    valid = expected > 0
    chi2 = float(np.sum(((obs[valid] - expected[valid]) ** 2) / expected[valid]))
    denom = n * min(ka - 1, kb - 1)
    return min(1.0, max(0.0, chi2 / denom)) if denom > 0 else 0.0


def _aggregate_top(scores: list[float]) -> float:
    """Combine max and top-3 mean so targets explained by multiple features rank higher."""
    if not scores:
        return 0.0
    top = sorted(scores, reverse=True)[:3]
    return 0.4 * top[0] + 0.6 * (sum(top) / len(top))


def suggest_targets(df: pd.DataFrame, top_k: int = 3) -> list[TargetCandidate]:
    """
    Rank candidate target columns by how strongly the rest of the dataset explains them.

    :param df: Input DataFrame.
    :param top_k: Maximum number of candidates to return.
    :returns: Ranked list of TargetCandidate objects.
    """
    if df.empty or df.shape[1] < 2:
        return []

    if len(df) > _MAX_SAMPLE_ROWS:
        stride = max(1, len(df) // _MAX_SAMPLE_ROWS)
        sample = df.iloc[::stride].iloc[:_MAX_SAMPLE_ROWS]
    else:
        sample = df
    n_rows = len(sample)

    numeric_arrays: dict[str, np.ndarray] = {}
    cat_codes: dict[str, np.ndarray] = {}
    candidate_types: dict[str, str] = {}
    is_numeric_binary: set[str] = set()

    for col in sample.columns:
        s = sample[col]
        if s.isna().sum() / n_rows > _MAX_MISSING_RATIO:
            continue
        nunique = int(s.nunique(dropna=True))
        if nunique <= 1 or _is_id_like(s):
            continue

        is_bool = pd.api.types.is_bool_dtype(s)
        is_num = pd.api.types.is_numeric_dtype(s) and not is_bool

        if is_num and nunique > 10:
            numeric_arrays[col] = s.to_numpy(dtype=float, copy=False)
            candidate_types[col] = "regression"
        elif nunique <= _MAX_CLASS_CARDINALITY:
            codes, _ = pd.factorize(s, sort=False)
            cat_codes[col] = codes
            if is_num:
                numeric_arrays[col] = s.to_numpy(dtype=float, copy=False)
                if nunique == 2:
                    is_numeric_binary.add(col)
            elif is_bool:
                is_numeric_binary.add(col)
            candidate_types[col] = "binary" if nunique == 2 else "multiclass"

    if not candidate_types:
        return []

    # Precompute R^2 matrix for all numeric columns in one vectorized call
    num_cols = list(numeric_arrays.keys())
    r2_matrix: pd.DataFrame | None = None
    if len(num_cols) >= 2:
        corr = pd.DataFrame(numeric_arrays).corr()
        r2_matrix = (corr * corr).fillna(0.0)

    cols_list = list(sample.columns)
    last_col = cols_list[-1]
    v2_cache: dict[tuple[str, str], float] = {}
    results: list[TargetCandidate] = []

    for col, task_type in candidate_types.items():
        pair_scores: list[float] = []
        best_metric = "R²"
        best_val = 0.0

        if task_type == "regression":
            if r2_matrix is not None and col in r2_matrix.columns:
                for other in num_cols:
                    if other != col:
                        val = float(r2_matrix.at[col, other])
                        pair_scores.append(val)
                        if val > best_val:
                            best_val, best_metric = val, "R²"
            y_arr = numeric_arrays[col]
            for other, codes in cat_codes.items():
                if other != col:
                    val = _eta_squared(codes, y_arr)
                    pair_scores.append(val)
                    if val > best_val:
                        best_val, best_metric = val, "η²"
        else:
            y_codes = cat_codes[col]
            for other, arr in numeric_arrays.items():
                if other != col:
                    val = _eta_squared(y_codes, arr)
                    pair_scores.append(val)
                    if val > best_val:
                        best_val, best_metric = val, "η²"
            for other, codes in cat_codes.items():
                if other != col:
                    key = (col, other) if col < other else (other, col)
                    val = v2_cache.get(key)
                    if val is None:
                        val = _cramers_v_sq(y_codes, codes)
                        v2_cache[key] = val
                    pair_scores.append(val)
                    if val > best_val:
                        best_val, best_metric = val, "V²"

        base_score = _aggregate_top(pair_scores)
        if base_score <= 0.0:
            continue

        # Priors: last column convention + numeric/bool {0,1} binary label convention
        tie_bonus = (
            (0.03 if col == last_col else 0.0)
            + (0.015 if task_type in {"binary", "regression"} else 0.0)
            + (0.07 if col in is_numeric_binary else 0.0)
        )
        final_score = round(base_score + tie_bonus, 4)

        n_predictors = sum(1 for v in pair_scores if v >= 0.05)
        reason = f"{task_type.capitalize()}, {best_metric}={best_val:.2f}, {n_predictors} links"
        results.append(TargetCandidate(column=col, score=final_score, task_type=task_type, reason=reason))

    results.sort(key=lambda c: c.score, reverse=True)
    return results[:top_k]
