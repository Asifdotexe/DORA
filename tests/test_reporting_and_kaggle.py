"""Unit tests for HTML report generation and Kaggle helpers."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from dora.kaggle import download_files, extract_dataset_id, is_kaggle_url
from dora.profiling import generate_profile
from dora.regression_checks import check_linear_regression_assumptions
from dora.reporting.generator import create_report


def test_create_report_handles_all_nan_and_escapes_html(tmp_path: Path):
    df = pd.DataFrame(
        {
            "<script>alert(1)</script>": [np.nan, np.nan],
            "ok": [1.0, 2.0],
        }
    )
    profile = generate_profile(df)
    create_report({"title": "<b>Test</b>", "profile": profile}, tmp_path)

    html = (tmp_path / "eda_report.html").read_text(encoding="utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&lt;b&gt;Test&lt;/b&gt;" in html
    assert "data:image/svg+xml;base64," in html
    assert "Duplicates" in html
    assert "Memory" in html


def test_create_report_renders_regression_checks(tmp_path: Path):
    rng = np.random.default_rng(7)
    x = rng.normal(size=100)
    df = pd.DataFrame({"x": x, "y": 2.0 * x + rng.normal(scale=0.2, size=100)})
    profile = generate_profile(df)
    diag = check_linear_regression_assumptions(df, "y")
    create_report(
        {"title": "Reg Report", "profile": profile, "regression_checks": diag, "target_variable": "y"},
        tmp_path,
    )
    html = (tmp_path / "eda_report.html").read_text(encoding="utf-8")
    assert "Linear regression check" in html
    assert "passes all 4 linear regression checks" in html


def test_kaggle_url_helpers_and_mocked_download(tmp_path: Path):
    assert is_kaggle_url("https://www.kaggle.com/datasets/owner/my-dataset") is True
    assert is_kaggle_url("owner/my-dataset") is True
    assert extract_dataset_id("https://www.kaggle.com/datasets/owner/my-dataset?select=train.csv") == "owner/my-dataset"

    (tmp_path / "train.csv").write_text("a\n1\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignore", encoding="utf-8")

    with patch("dora.kaggle.kagglehub.dataset_download", return_value=str(tmp_path)):
        files = download_files("owner/my-dataset")
    assert len(files) == 1
    assert files[0].name == "train.csv"
