"""Unit tests for linear regression assumption checks."""

from pathlib import Path

import numpy as np
import pandas as pd

from dora.regression_checks import check_linear_regression_assumptions


def test_clean_linear_data_passes_all_assumptions():
    rng = np.random.default_rng(42)
    n = 500
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    y = 2.5 * x1 - 1.5 * x2 + rng.normal(scale=0.5, size=n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "y": y})

    results = check_linear_regression_assumptions(df, "y")
    assert len(results) == 4
    assert all(r.status == "Pass" for r in results)


def test_insurance_charges_flags_skew_and_heteroscedasticity():
    df = pd.read_csv(Path("data/raw/insurance.csv"))
    results = check_linear_regression_assumptions(df, "charges")
    by_name = {r.name: r for r in results}

    assert by_name["Residual normality"].status == "Warn"
    assert by_name["Homoscedasticity"].status == "Warn"
    assert by_name["Multicollinearity"].status == "Pass"


def test_non_numeric_target_returns_empty():
    df = pd.DataFrame({"x": [1, 2, 3], "y": ["a", "b", "a"]})
    assert check_linear_regression_assumptions(df, "y") == []
