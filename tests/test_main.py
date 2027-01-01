"""Tests for CLI entrypoint in src/dora/main.py."""

from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from dora.main import app


def test_cli_run_prints_gui_callout(tmp_path: Path):
    csv_path = tmp_path / "sample.csv"
    pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]}).to_csv(csv_path, index=False)

    out_dir = tmp_path / "out"
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        f"input_file: {csv_path.as_posix()}\noutput_dir: {out_dir.as_posix()}\n"
        "univariate_enabled: false\nbivariate_enabled: false\nmultivariate_enabled: false\n",
        encoding="utf-8",
    )

    runner = CliRunner()
    result = runner.invoke(app, ["--config", str(cfg_path)])
    assert result.exit_code == 0, result.output
    assert "dora-eda[gui]" in result.output
    assert (out_dir / "eda_report.html").exists()
