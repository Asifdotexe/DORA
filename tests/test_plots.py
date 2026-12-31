"""Unit tests for univariate, bivariate, and multivariate plot generation."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from dora.plots import bivariate, multivariate, univariate


def test_univariate_includes_bool_and_string(tmp_path: Path):
    df = pd.DataFrame(
        {
            "num": [1, 2, 3, 4, 5],
            "flag": [True, False, True, True, False],
            "label": pd.Series(["a", "b", "a", "c", "a"], dtype="string"),
        }
    )
    plots = univariate.generate_plots(
        df,
        tmp_path,
        {"plot_types": {"numerical": ["histogram", "boxplot"], "categorical": ["barplot"]}, "max_categories": 10},
    )
    assert "univariate_num_histogram.png" in plots
    assert "univariate_num_boxplot.png" in plots
    assert "univariate_flag_barplot.png" in plots
    assert "univariate_label_barplot.png" in plots
    for name in plots:
        assert (tmp_path / name).exists()
    assert plt.get_fignums() == []


def test_bivariate_numeric_and_categorical_targets_no_leak(tmp_path: Path):
    df = pd.DataFrame(
        {
            "age": [20, 30, 40, 50, 60],
            "income": [30000, 45000, 60000, 80000, 95000],
            "segment": ["A", "B", "A", "B", "A"],
            "churn": ["yes", "no", "no", "yes", "no"],
        }
    )
    num_dir = tmp_path / "num_target"
    num_plots = bivariate.generate_plots(df, "income", num_dir, {"target_centric": True, "max_categories": 10})
    assert len(num_plots) == 3

    cat_dir = tmp_path / "cat_target"
    cat_plots = bivariate.generate_plots(df, "churn", cat_dir, {"target_centric": True, "max_categories": 10})
    assert len(cat_plots) == 3
    for name in cat_plots:
        assert (cat_dir / name).exists()

    # Disabled / missing target should return [] and leak zero figures
    assert bivariate.generate_plots(df, "churn", tmp_path, {"target_centric": False}) == []
    assert bivariate.generate_plots(df, "missing_col", tmp_path, {"target_centric": True}) == []
    assert plt.get_fignums() == []


def test_multivariate_validates_columns(tmp_path: Path):
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0], "c": ["x", "y", "z"]})
    # Unknown & non-numeric columns should not crash; <2 numeric cols returns []
    assert multivariate.generate_plots(df, tmp_path, {"correlation_cols": ["a", "c", "missing"]}) == []
    plots = multivariate.generate_plots(df, tmp_path, {"correlation_cols": ["a", "b", "c"]})
    assert plots == ["multivariate_correlation_matrix.png"]
    assert (tmp_path / plots[0]).exists()
    assert plt.get_fignums() == []
