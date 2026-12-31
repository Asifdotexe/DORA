"""Unit tests for profiling module and edge cases."""

import base64

import numpy as np
import pandas as pd

from dora.profiling import generate_profile


def test_generate_profile_mixed_and_duplicates():
    df = pd.DataFrame(
        {
            "num": [1.0, 2.0, 2.0, np.nan],
            "const": [5.0, 5.0, 5.0, 5.0],
            "all_nan": [np.nan, np.nan, np.nan, np.nan],
            "cat": ["a", "b", "b", None],
        }
    )
    # Add exact duplicate row
    df = pd.concat([df, df.iloc[[1]]], ignore_index=True)

    profile = generate_profile(df)
    assert profile["dataset_shape"] == (5, 4)
    assert profile["duplicates"] == 2
    assert isinstance(profile["memory_usage"], str)
    assert profile["missing_values_html"] is not None
    assert "missing_pct" in profile["missing_values_html"]

    by_name = {c["name"]: c for c in profile["column_profiles"]}
    assert by_name["num"]["type"] == "Numerical"
    assert by_name["num"]["stats"]["mean"] is not None

    # SVG sparkline decodes cleanly
    svg_b64 = by_name["num"]["sparkline_base64"]
    assert svg_b64 is not None
    svg_bytes = base64.b64decode(svg_b64)
    assert b"<svg" in svg_bytes

    # Constant column has valid sparkline; all-NaN column has None stats & None sparkline
    assert by_name["const"]["sparkline_base64"] is not None
    assert by_name["all_nan"]["stats"]["mean"] is None
    assert by_name["all_nan"]["sparkline_base64"] is None

    assert by_name["cat"]["type"] == "Categorical"
    assert by_name["cat"]["stats"]["top_value"] == "b"


def test_generate_profile_empty_and_sparkline_cap():
    empty_df = pd.DataFrame({"a": pd.Series(dtype=float), "b": pd.Series(dtype=str)})
    empty_prof = generate_profile(empty_df)
    assert empty_prof["dataset_shape"] == (0, 2)
    assert empty_prof["duplicates"] == 0

    wide_df = pd.DataFrame({f"c_{i}": [1.0, 2.0, 3.0] for i in range(5)})
    capped = generate_profile(wide_df, max_sparklines=2)
    sparklines = [c["sparkline_base64"] for c in capped["column_profiles"] if c["sparkline_base64"] is not None]
    assert len(sparklines) == 2
