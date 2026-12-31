"""
This module is responsible for generating visualisations for multivariate analysis.
"""

import logging
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import seaborn as sns

from .styling import create_styled_figure, save_figure

logger = logging.getLogger(__name__)


def generate_plots(df: pd.DataFrame, charts_dir: str | Path, config_params: dict[str, Any]) -> list[str]:
    """
    Generates and saves a correlation heatmap.

    :param df: Pandas dataframe containing the data to plot.
    :param charts_dir: Path to the directory you want to save the chart.
    :param config_params: Parameters defined by the user in the configuration file.
    :returns: A list of filenames pointing towards the plots.
    """
    charts_dir_path = Path(charts_dir)
    charts_dir_path.mkdir(parents=True, exist_ok=True)
    cols = config_params.get("correlation_cols")

    if not cols:
        df_numeric = cast(pd.DataFrame, df.select_dtypes(include=["number"]))
    else:
        valid_cols = [c for c in cols if c in df.columns]
        missing = [c for c in cols if c not in df.columns]
        if missing:
            logger.warning("Ignoring unknown correlation_cols: %s", missing)
        df_numeric = cast(pd.DataFrame, df[valid_cols].select_dtypes(include=["number"]))

    if df_numeric.shape[1] < 2:
        logger.warning("Not enough numeric columns for a correlation matrix. Skipping.")
        return []

    fig, ax = create_styled_figure((12, 10))
    corr = df_numeric.corr()
    mask = np.triu(np.ones_like(corr, dtype=bool))
    cmap = sns.diverging_palette(230, 20, as_cmap=True)
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap=cmap, linewidths=0.5, ax=ax)
    ax.set_title("Correlation Matrix of Numerical Features", loc="left", fontsize=16, fontweight="bold", pad=18)

    path = charts_dir_path / "multivariate_correlation_matrix.png"
    save_figure(fig, path)
    logger.info("Generated correlation matrix.")

    return [path.name]
