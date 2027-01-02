<div align="center">
  <img src="data/assets/dora-updated-concept.png" alt="DORA Logo" width="160" />
  <h1>DORA</h1>
  <p>Data Overview and Report Automator. Point it at a CSV, Excel, JSON, Parquet, or Kaggle dataset and get an EDA report in seconds.</p>

  <p>
    <a href="https://pypi.org/project/dora-eda/"><img src="https://img.shields.io/pypi/v/dora-eda?color=1a535c" alt="PyPI version" /></a>
    <a href="https://pypi.org/project/dora-eda/"><img src="https://img.shields.io/pypi/pyversions/dora-eda?color=1a535c" alt="Python versions" /></a>
    <a href="https://github.com/Asifdotexe/DORA/actions/workflows/ci.yaml"><img src="https://github.com/Asifdotexe/DORA/actions/workflows/ci.yaml/badge.svg" alt="CI" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-4ecdc4" alt="MIT License" /></a>
  </p>
  <p>
    <a href="https://dora-eda.streamlit.app/"><img src="https://static.streamlit.io/badges/streamlit_badge_black_white.svg" alt="Open in Streamlit" /></a>
    <a href="https://asifdotexe.github.io/DORA/"><img src="https://img.shields.io/badge/docs-website-1a535c" alt="Docs Website" /></a>
  </p>
</div>

---

## Quickstart

Run once without installing anything:

```bash
uvx --from dora-eda dora
```

Install the terminal tool locally:

```bash
pip install dora-eda
dora                      # interactive TUI
dora --config config.yaml # automated YAML run
```

Run the web interface locally (or open the [hosted app](https://dora-eda.streamlit.app/)):

```bash
pip install "dora-eda[gui]"
streamlit run app.py
```

---

## What it builds

DORA reads `.csv`, `.xlsx`, `.json`, `.parquet`, and Kaggle dataset URLs (`owner/dataset`), then writes `eda_report.html` and `charts/*.png` to your output folder.

- Column stats, duplicate and memory counts, missingness tables, and inline SVG sparklines
- Univariate distributions, bivariate plots against a chosen target column, and correlation heatmaps
- Automatic target column ranking and plain-English linear regression assumption checks

---

## Links

- [Web App](https://dora-eda.streamlit.app/)
- [Website & Docs](https://asifdotexe.github.io/DORA/)
- [PyPI Package](https://pypi.org/project/dora-eda/)
- [Contributing](CONTRIBUTION.md)
- [Issues](https://github.com/Asifdotexe/DORA/issues)
- [License (MIT)](LICENSE)
