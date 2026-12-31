"""
This module is responsible for generating visualisations for bivariate analysis.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .styling import ACCENT_AQUA, ACCENT_NAVY, PRIMARY_BLUE, create_styled_figure, save_figure
from .univariate import _bxp_stats_1d
from .utils import handle_high_cardinality

logger = logging.getLogger(__name__)

_MAX_SCATTER_POINTS = 10_000


def _plot_num_vs_num(x: np.ndarray, y: np.ndarray, feature: str, target: str, path: Path) -> str:
    """Scatter plot between a numeric feature and numeric target, deterministically subsampled if large."""
    fig, ax = create_styled_figure((10, 6))
    if x.size > _MAX_SCATTER_POINTS:
        rng = np.random.default_rng(42)
        idx = rng.choice(x.size, size=_MAX_SCATTER_POINTS, replace=False)
        x_plot, y_plot = x[idx], y[idx]
    else:
        x_plot, y_plot = x, y

    if x_plot.size > 0:
        ax.scatter(x_plot, y_plot, alpha=0.55, color=PRIMARY_BLUE, s=16, edgecolors="none", rasterized=True)

    feat_lbl = feature.replace("_", " ").title()
    tgt_lbl = target.replace("_", " ").title()
    ax.set_title(f"{tgt_lbl} vs. {feat_lbl}", loc="left", fontsize=16, fontweight="bold", pad=18)
    ax.set_xlabel(feat_lbl, labelpad=10)
    ax.set_ylabel(tgt_lbl, labelpad=10)
    save_figure(fig, path)
    logger.info("Generated bivariate plot for %s vs %s", feature, target)
    return path.name


def _plot_cat_vs_num(cat_series: pd.Series, num_series: pd.Series, cat_name: str, num_name: str, max_cats: int, path: Path, feature: str, target: str) -> str:
    """Horizontal boxplot of a numeric variable grouped by a categorical variable."""
    raw_cat = cat_series if pd.api.types.is_string_dtype(cat_series) or isinstance(cat_series.dtype, pd.CategoricalDtype) else cat_series.astype(str)
    plot_cat, truncated = handle_high_cardinality(raw_cat, max_cats)
    tmp = pd.DataFrame({"cat": plot_cat, "num": num_series}).dropna(subset=["num"])
    order = tmp["cat"].value_counts().index.tolist()[::-1]
    bxp_stats = [
        _bxp_stats_1d(vals, label=str(c))
        for c in order
        if (vals := tmp.loc[tmp["cat"] == c, "num"].to_numpy(dtype=float)).size > 0
    ]

    fig, ax = create_styled_figure((10, 6))
    if bxp_stats:
        ax.bxp(
            bxp_stats,
            orientation="horizontal",
            patch_artist=True,
            boxprops={"facecolor": PRIMARY_BLUE, "edgecolor": PRIMARY_BLUE, "alpha": 0.85},
            medianprops={"color": "white", "linewidth": 1.5},
            whiskerprops={"color": PRIMARY_BLUE},
            capprops={"color": PRIMARY_BLUE},
            flierprops={"marker": "o", "markersize": 3, "markerfacecolor": PRIMARY_BLUE, "alpha": 0.45},
        )

    cat_lbl = cat_name.replace("_", " ").title()
    num_lbl = num_name.replace("_", " ").title()
    title_text = f"Distribution of {num_lbl} by {cat_lbl}"
    if truncated:
        title_text += f"\n(Top {max_cats} categories)"

    ax.set_title(title_text, loc="left", fontsize=16, fontweight="bold", pad=18)
    ax.set_xlabel(num_lbl, labelpad=10)
    ax.set_ylabel(cat_lbl, labelpad=10)
    save_figure(fig, path)
    logger.info("Generated bivariate plot for %s vs %s", feature, target)
    return path.name


def _plot_cat_vs_cat(feat_series: pd.Series, tgt_series: pd.Series, feature: str, target: str, max_cats: int, path: Path) -> str:
    """Stacked horizontal bar chart for categorical feature vs categorical target."""
    plot_feat, feat_trunc = handle_high_cardinality(feat_series.astype(str), max_cats)
    plot_tgt, _ = handle_high_cardinality(tgt_series.astype(str), min(max_cats, 8))
    ct = pd.crosstab(plot_feat, plot_tgt)
    ct = ct.loc[ct.sum(axis=1).sort_values(ascending=True).index]

    fig, ax = create_styled_figure((10, 6))
    palette = [PRIMARY_BLUE, ACCENT_AQUA, ACCENT_NAVY, "#6c757d", "#e76f51", "#f4a261", "#2a9d8f", "#264653"]
    left = np.zeros(len(ct), dtype=float)
    y_labels = ct.index.astype(str)

    for idx, col in enumerate(ct.columns):
        vals = ct[col].to_numpy(dtype=float)
        ax.barh(y_labels, vals, left=left, label=str(col), color=palette[idx % len(palette)])
        left += vals

    feat_lbl = feature.replace("_", " ").title()
    tgt_lbl = target.replace("_", " ").title()
    title_text = f"{feat_lbl} by {tgt_lbl}"
    if feat_trunc:
        title_text += f"\n(Top {max_cats} categories)"

    ax.set_title(title_text, loc="left", fontsize=16, fontweight="bold", pad=18)
    ax.set_xlabel("Count", labelpad=10)
    ax.set_ylabel(feat_lbl, labelpad=10)
    ax.legend(title=tgt_lbl, bbox_to_anchor=(1.02, 1), loc="upper left", frameon=False)
    save_figure(fig, path)
    logger.info("Generated bivariate plot for %s vs %s", feature, target)
    return path.name


def generate_plots(
    df: pd.DataFrame,
    target_column: str,
    charts_dir: str | Path,
    config_params: dict[str, Any],
) -> list[str]:
    """
    Generates and saves target-centric bivariate plots.

    :param df: Pandas dataframe containing the data to plot.
    :param target_column: Name of the target column.
    :param charts_dir: Path to the directory you want to save the chart.
    :param config_params: Parameters defined by the user in the configuration file.
    :returns: A list of filenames pointing towards the plots.
    """
    if not config_params.get("target_centric"):
        logger.info("Skipping the bivariate analysis as `target centric` is not enabled")
        return []

    if target_column not in df.columns:
        logger.warning("Target column '%s' not found in dataframe. Skipping bivariate analysis.", target_column)
        return []

    charts_dir_path = Path(charts_dir)
    charts_dir_path.mkdir(parents=True, exist_ok=True)
    max_cats = config_params.get("max_categories", 20)

    features = [column for column in df.columns if column != target_column]
    target_is_numeric = pd.api.types.is_numeric_dtype(df[target_column]) and not pd.api.types.is_bool_dtype(
        df[target_column]
    )

    tasks: list[tuple[Any, ...]] = []
    for feature in features:
        feature_is_numeric = pd.api.types.is_numeric_dtype(df[feature]) and not pd.api.types.is_bool_dtype(df[feature])
        path = charts_dir_path / f"bivariate_{feature}_vs_{target_column}.png"

        if feature_is_numeric and target_is_numeric:
            pair = df[[feature, target_column]].dropna()
            x = pair[feature].to_numpy(dtype=float, copy=False)
            y = pair[target_column].to_numpy(dtype=float, copy=False)
            tasks.append((_plot_num_vs_num, x, y, feature, target_column, path))
        elif not feature_is_numeric and target_is_numeric:
            tasks.append(
                (_plot_cat_vs_num, pd.Series(df[feature]), pd.Series(df[target_column]), feature, target_column, max_cats, path, feature, target_column)
            )
        elif feature_is_numeric and not target_is_numeric:
            tasks.append(
                (_plot_cat_vs_num, pd.Series(df[target_column]), pd.Series(df[feature]), target_column, feature, max_cats, path, feature, target_column)
            )
        else:
            tasks.append(
                (_plot_cat_vs_cat, pd.Series(df[feature]), pd.Series(df[target_column]), feature, target_column, max_cats, path)
            )

    if not tasks:
        return []

    if len(tasks) == 1:
        fn, *args = tasks[0]
        return [fn(*args)]

    with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as pool:
        futures = [pool.submit(fn, *args) for fn, *args in tasks]
        return [f.result() for f in futures]
