"""Unit tests for data_loader module."""

from pathlib import Path

import pandas as pd
import pytest

from dora.data_loader import read_data


def test_read_data_formats(tmp_path: Path):
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})

    csv_p = tmp_path / "data.csv"
    df.to_csv(csv_p, index=False)
    pd.testing.assert_frame_equal(read_data(csv_p), df)

    json_p = tmp_path / "data.json"
    df.to_json(json_p)
    pd.testing.assert_frame_equal(read_data(json_p), df)

    pq_p = tmp_path / "data.parquet"
    df.to_parquet(pq_p, index=False)
    pd.testing.assert_frame_equal(read_data(pq_p), df)

    xlsx_p = tmp_path / "data.xlsx"
    df.to_excel(xlsx_p, index=False)
    pd.testing.assert_frame_equal(read_data(xlsx_p), df)


def test_read_data_unsupported_extension(tmp_path: Path):
    bad_p = tmp_path / "data.txt"
    bad_p.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file extension"):
        read_data(bad_p)
