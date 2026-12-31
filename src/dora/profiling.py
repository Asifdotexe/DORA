"""
This module is responsible for performing detailed, column-by-column data profiling.
It generates summary statistics and lightweight inline SVG sparkline plots.
"""

import base64
from typing import Any

import numpy as np
import pandas as pd

from .plots.styling import PRIMARY_BLUE


def _format_bytes(num_bytes: int) -> str:
    """Format byte count as a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} GB"


def _create_sparkline(values: np.ndarray, bins: int = 24) -> str | None:
    """
    Generates a minimalist SVG histogram sparkline for a numerical array
    and returns it as a Base64-encoded SVG string.
    """
    clean = values[~np.isnan(values)]
    if clean.size == 0:
        return None

    width, height = 240, 45
    if np.ptp(clean) == 0:
        counts = np.array([clean.size])
    else:
        counts, _ = np.histogram(clean, bins=min(bins, max(1, clean.size)))

    max_count = int(counts.max())
    if max_count == 0:
        return None

    n_bars = len(counts)
    bar_w = width / n_bars
    gap = min(1.0, bar_w * 0.15)
    rects = []
    for i, c in enumerate(counts):
        if c == 0:
            continue
        bar_h = max(1.5, (c / max_count) * (height - 4))
        x = i * bar_w
        y = height - bar_h
        rects.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(1.0, bar_w - gap):.2f}" '
            f'height="{bar_h:.2f}" fill="{PRIMARY_BLUE}" rx="1"/>'
        )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" preserveAspectRatio="none">'
        + "".join(rects)
        + "</svg>"
    )
    return base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _safe_float(val: Any) -> float | None:
    """Convert scalar to finite Python float or None."""
    if val is None or pd.isna(val):
        return None
    return float(val)


def generate_profile(df: pd.DataFrame, max_sparklines: int = 100) -> dict[str, Any]:
    """
    Performs data profiling on a given dataframe, generating stats and sparklines for each column.

    :param df: Pandas dataframe containing data.
    :param max_sparklines: Maximum number of sparklines to generate (default: 100).
    :returns: Dictionary containing detailed profiling information for each column.
    """
    column_profiles: list[dict[str, Any]] = []
    numeric_cols_count = 0

    num_cols = df.select_dtypes(include=["number"]).columns
    if len(num_cols) > 0 and not df.empty:
        num_df = df[num_cols]
        means = num_df.mean()
        medians = num_df.median()
        stds = num_df.std()
        mins = num_df.min()
        maxs = num_df.max()
    else:
        means = medians = stds = mins = maxs = pd.Series(dtype=float)

    num_col_set = set(num_cols)

    for column in df.columns:
        col_series = df[column]
        profile_data: dict[str, Any] = {"name": column}

        if column in num_col_set:
            stats = {
                "mean": _safe_float(means.get(column)),
                "median": _safe_float(medians.get(column)),
                "std": _safe_float(stds.get(column)),
                "min": _safe_float(mins.get(column)),
                "max": _safe_float(maxs.get(column)),
            }
            profile_data["type"] = "Numerical"
            profile_data["stats"] = stats

            if numeric_cols_count < max_sparklines:
                profile_data["sparkline_base64"] = _create_sparkline(col_series.to_numpy(dtype=float, copy=False))
                numeric_cols_count += 1
            else:
                profile_data["sparkline_base64"] = None
        else:
            vc = col_series.value_counts(dropna=True)
            top_value = vc.index[0] if not vc.empty else "N/A"
            top_5 = vc.iloc[:5]
            stats = {
                "unique_values": len(vc),
                "top_value": top_value,
                "top_5_counts": top_5.to_dict(),
                "top_5_max_count": int(top_5.max()) if not top_5.empty else 0,
            }
            profile_data["type"] = "Categorical"
            profile_data["stats"] = stats

        column_profiles.append(profile_data)

    missing_counts = df.isnull().sum()
    missing_nonzero = missing_counts[missing_counts > 0]
    if not missing_nonzero.empty:
        missing_df = pd.DataFrame(
            {
                "missing_count": missing_nonzero,
                "missing_pct": (missing_nonzero / max(len(df), 1) * 100).round(2),
            }
        )
        missing_values_html = missing_df.to_html(classes="table", border=0, index=True)
    else:
        missing_values_html = None

    return {
        "dataset_shape": df.shape,
        "duplicates": int(df.duplicated().sum()) if not df.empty else 0,
        "memory_usage": _format_bytes(int(df.memory_usage(deep=False).sum())),
        "column_profiles": column_profiles,
        "missing_values_html": missing_values_html,
    }
