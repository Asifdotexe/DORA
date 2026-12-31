"""
This module is responsible for generating visualisations for univariate analysis.
"""

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .styling import PRIMARY_BLUE, create_styled_figure, save_figure
from .utils import handle_high_cardinality

logger = logging.getLogger(__name__)


def _bxp_stats_1d(values: np.ndarray, label: str = "") -> dict[str, Any]:
    """Compute boxplot summary stats in NumPy without scanning fliers in Python."""
    q1, med, q3 = np.percentile(values, [25, 50, 75])
    iqr = q3 - q1
    lo_bound = q1 - 1.5 * iqr
    hi_bound = q3 + 1.5 * iqr
    in_bounds = values[(values >= lo_bound) & (values <= hi_bound)]
    whislo = float(in_bounds.min()) if in_bounds.size > 0 else float(q1)
    whishi = float(in_bounds.max()) if in_bounds.size > 0 else float(q3)
    fliers = values[(values < lo_bound) | (values > hi_bound)]
    if fliers.size > 200:
        fliers = fliers[:200]
    return {
        "label": label,
        "med": float(med),
        "q1": float(q1),
        "q3": float(q3),
        "whislo": whislo,
        "whishi": whishi,
        "fliers": fliers,
    }


def _plot_numerical(values: np.ndarray, column: str, plot_type: str, path: Path) -> str:
    """Render and save a single numerical univariate plot."""
    fig, ax = create_styled_figure((10, 6))
    label = column.replace("_", " ").title()

    if plot_type == "histogram":
        if values.size > 0:
            bins = min(50, max(10, int(np.sqrt(values.size))))
            counts, edges = np.histogram(values, bins=bins)
            ax.stairs(counts, edges, fill=True, color=PRIMARY_BLUE, edgecolor="white", linewidth=0.5)
        ax.set_title(f"Distribution of {label}", loc="left", fontsize=16, fontweight="bold", pad=18)
        ax.set_xlabel(label, labelpad=10)
        ax.set_ylabel("Frequency", labelpad=10)

    elif plot_type == "boxplot":
        if values.size > 0:
            stats = _bxp_stats_1d(values)
            ax.bxp(
                [stats],
                orientation="horizontal",
                patch_artist=True,
                boxprops={"facecolor": PRIMARY_BLUE, "edgecolor": PRIMARY_BLUE, "alpha": 0.85},
                medianprops={"color": "white", "linewidth": 1.5},
                whiskerprops={"color": PRIMARY_BLUE},
                capprops={"color": PRIMARY_BLUE},
                flierprops={"marker": "o", "markersize": 3, "markerfacecolor": PRIMARY_BLUE, "alpha": 0.5},
            )
        ax.set_yticks([])
        ax.set_title(f"Box Plot for {label}", loc="left", fontsize=16, fontweight="bold", pad=18)
        ax.set_xlabel(label, labelpad=10)

    save_figure(fig, path)
    logger.info("Generated %s for %s", plot_type, column)
    return path.name


def _plot_categorical(series: pd.Series, column: str, max_cats: int, path: Path) -> str:
    """Render and save a single categorical horizontal bar plot from aggregated counts."""
    raw = series if pd.api.types.is_string_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype) else series.astype(str)
    plot_series, truncated = handle_high_cardinality(raw, max_cats)
    counts = plot_series.value_counts()

    fig, ax = create_styled_figure((10, 6))
    if not counts.empty:
        labels = counts.index.astype(str)[::-1]
        vals = counts.to_numpy()[::-1]
        bars = ax.barh(labels, vals, color=PRIMARY_BLUE)
        ax.bar_label(bars, padding=5, fontsize=9)
        ax.set_xlim(right=vals.max() * 1.12)

    title_text = f"Frequency of {column.replace('_', ' ').title()}"
    if truncated:
        title_text += f"\n(Top {max_cats} categories)"

    ax.set_title(title_text, loc="left", fontsize=16, fontweight="bold", pad=18)
    ax.set_ylabel("")
    ax.set_xlabel("Count", labelpad=10)
    save_figure(fig, path)
    logger.info("Generated barplot for %s", column)
    return path.name


def generate_plots(df: pd.DataFrame, charts_dir: str | Path, config_params: dict[str, Any]) -> list[str]:
    """
    Generates and saves univariate plots.

    :param df: Pandas dataframe containing the data to plot.
    :param charts_dir: Path to the directory you want to save the chart.
    :param config_params: Parameters defined by the user in the configuration file
    :returns: A list of filenames pointing towards the plots
    """
    charts_dir_path = Path(charts_dir)
    charts_dir_path.mkdir(parents=True, exist_ok=True)

    numerical_columns = df.select_dtypes(include=["number"]).columns
    categorical_columns = df.select_dtypes(include=["object", "category", "string", "bool"]).columns

    num_plot_types = [
        pt for pt in config_params.get("plot_types", {}).get("numerical", []) if pt in {"histogram", "boxplot"}
    ]
    cat_enabled = "barplot" in config_params.get("plot_types", {}).get("categorical", [])
    max_cats = config_params.get("max_categories", 20)

    plot_paths: list[str] = []
    for column in numerical_columns:
        clean_vals = df[column].dropna().to_numpy(dtype=float, copy=False)
        for plot_type in num_plot_types:
            path = charts_dir_path / f"univariate_{column}_{plot_type}.png"
            plot_paths.append(_plot_numerical(clean_vals, column, plot_type, path))

    if cat_enabled:
        for column in categorical_columns:
            path = charts_dir_path / f"univariate_{column}_barplot.png"
            plot_paths.append(_plot_categorical(pd.Series(df[column]), column, max_cats, path))

    return plot_paths
