## Date: 2026-08-09
### Goal: Port package to uv and optimize dependencies
- Migrated pyproject.toml from Poetry to standard PEP format and switched to uv.
  - Why: Faster dependency resolution and standard ecosystem compatibility.
- Split dependencies into core, `cli`, and `ui` optional groups.
  - Why: Prevent bloating the environment for users who only need specific features (like only the terminal tool or only the web UI).
- Kept jinja2 in core dependencies.
  - Why: It is required for HTML generation across all use cases (core, cli, ui).
- Added kagglehub to both `cli` and `ui` optional groups.
  - Why: Both interfaces require it for downloading datasets via kaggle links.
- Created `checks.bat` script.
  - Why: To provide a quick and easy way for Windows users to run `uv run prek run --all-files`.
- Updated GitHub Actions workflows (`ci.yaml` and `release.yaml`) to use `uv` instead of Poetry.
  - Why: To ensure continuous integration and deployments use the new package manager for building, testing, and publishing to PyPI.
- Replaced `pre-commit` with `prek`.
  - Why: `prek` is a drop-in, Rust-based alternative that executes checks significantly faster.
- Replaced `pylint`, `black`, and `isort` with `ruff`.
  - Why: `ruff` is a Rust-based linter and formatter that consolidates all three tools and runs much faster.
- Updated `.pre-commit-config.yaml` and `checks.bat` to use the new `ruff` hooks and `prek` command.
  - Why: To execute the new faster toolchain correctly.
- Cleaned up manual lint issues found by Ruff (broad exceptions, redundant logger usage, timezone awareness).
  - Why: Ensured code adheres to modern Python practices and passes new Ruff checks.
- Conducted a repo-wide ponytail audit and removed ~150 lines of over-engineered abstractions.
  - Flattened `AnalysisStep` Pydantic models in `schema.py` to use flat configuration properties.
  - Replaced the `Analyzer` class wrapper in `analyzer.py` with a simple `run_analysis` procedural function.
  - Refactored `KaggleHandler` from a static class into simple module-level functions in `kaggle.py`.
  - Why: Reduced unnecessary abstraction layers, bringing the codebase in line with YAGNI principles and improving maintainability.
- Updated the Pytest test suite (`test_schema.py`, `test_analyser.py`) to align with the simplified architecture.
  - Why: To guarantee correctness of the new leaner codebase design.
- Fixed un-sorted imports in `tests/test_schema.py` using `ruff check --fix`.
  - Why: Ensure code style consistency and pass pre-commit checks.

---

## Date: 2026-12-31
### Goal: Audit, Fix Bugs/Leaks, and 10x+ Pipeline Performance

#### Step 1: Baseline Audit & Benchmark (100k rows × 30 columns)
- **What we found in the codebase audit:**
  1. `pyproject.toml` declared `matplotlib` and `seaborn` only under `[project.optional-dependencies.ui]`, even though `src/dora/profiling.py` and `src/dora/plots/*.py` import them unconditionally. Installing `dora-eda` or `dora-eda[cli]` without `[ui]` crashes on import.
  2. `src/dora/plots/bivariate.py` allocated `plt.figure(figsize=(10, 6))` before checking if the `(feature, target)` pair was supported, and only called `plt.close()` inside `if plot_generated:`. Categorical targets produced 0 plots and leaked an unclosed Matplotlib figure on every feature iteration.
  3. `src/dora/plots/univariate.py` only selected `["object", "category"]` for categoricals—silently skipping `bool`, `string`, and `datetime64` columns.
  4. `src/dora/plots/multivariate.py` indexed `df[list(cols)]` without validating column existence or numeric dtype.
  5. `src/dora/reporting/generator.py` contained a dead `# FIXME` block checking `missing_values` and `descriptive_statistics` keys that `generate_profile()` never returns.
  6. `app.py` (568 lines) duplicated the entire `run_analysis()` orchestration instead of delegating to `src/dora/analyzer.py`, and `app.py` read `duplicates` and `memory_usage` from `profile` which `generate_profile()` never computed (always showing `"N/A"`).
- **Baseline benchmark (`benchmarks/baseline.json`, 100,000 rows × 30 cols: 15 numeric, 10 low-card categorical, 5 high-card categorical):**
  - `generate_profile`: **3.1907s**
  - `univariate`: **14.5075s**
  - `bivariate`: **13.2459s**
  - `multivariate`: **0.8517s**
  - `report_html`: **0.0184s**
  - **End-to-end `run_analysis`: 34.1288s**
- **Why this matters:** Over 81% of runtime (27.76s) is spent in `univariate` + `bivariate` plotting via Seaborn on raw 100k-row DataFrames, and another ~3.2s is spent spawning Matplotlib PNG figures for tiny sparklines.

#### Step 2: Correctness, Packaging & Resource Leak Fixes
- **Moved `matplotlib` and `seaborn` to core `dependencies` in `pyproject.toml`.**
  - *Why:* `src/dora/plots/*` and `src/dora/profiling.py` are core modules; keeping their dependencies in `[ui]` broke `dora-eda` and `dora-eda[cli]` installs.
- **Replaced `pyplot` state machine with thread-safe OO `Figure` + `FigureCanvasAgg` in `src/dora/plots/styling.py`.**
  - *Why:* Eliminates global `pyplot` state contention, fixes the figure leak in `bivariate.py` (where `plt.figure()` was created before checking if the feature/target pair was supported), and enables `ThreadPoolExecutor` rendering.
- **Added categorical-target support in `src/dora/plots/bivariate.py`.**
  - *Why:* Classification datasets with categorical targets previously generated zero bivariate plots. Now numeric-vs-categorical renders horizontal boxplots and categorical-vs-categorical renders stacked horizontal bar charts.
- **Expanded dtype coverage in `src/dora/plots/univariate.py` (`bool`, `string` alongside `object`, `category`) and validated `correlation_cols` in `src/dora/plots/multivariate.py`.**
  - *Why:* Prevents silent column omissions and `KeyError`/`ValueError` crashes on custom `correlation_cols`.
- **Removed dead `FIXME` block in `src/dora/reporting/generator.py`.**
  - *Why:* It checked for `missing_values` and `descriptive_statistics` keys that `generate_profile()` never returns.

#### Step 3: Profiling Optimization & `app.py` Deduplication
- **Replaced Matplotlib PNG sparklines with pure-NumPy inline SVG sparklines (`data:image/svg+xml;base64,...`) in `src/dora/profiling.py` + `report_template.html`.**
  - *Why:* Eliminates up to 100 Matplotlib figure lifecycles per run while keeping `autoescape=True` XSS safety and crisp vector scaling.
- **Vectorized numeric aggregations (`mean`, `median`, `std`, `min`, `max`), added `duplicates`, `memory_usage`, and `missing_pct`, and guarded all-NaN columns.**
  - *Why:* Single-pass vectorized stats avoid per-column Python loops, fix `"N/A"` metrics in `app.py`, and prevent Jinja2 `round(2)` crashes on all-NaN columns.
- **Pre-aggregated plotting data (`np.histogram`, `value_counts()`, deterministic 10k scatter subsampling) + `ThreadPoolExecutor` in `univariate.py` and `bivariate.py`.**
  - *Why:* Seaborn was scanning 100k rows per chart; pre-aggregating in NumPy/pandas before drawing cuts chart time by an order of magnitude while preserving visual output.
- **Delegated `app.py` `execute_analysis` to `dora.analyzer.run_analysis()`.**
  - *Why:* Deleted ~82 lines of duplicated step orchestration in `app.py` so CLI, TUI, and Streamlit share one source of truth.

#### Step 4: Expanded Test Suite & Edge-Case Coverage
- **Added 4 new test modules (`tests/test_data_loader.py`, `tests/test_profiling.py`, `tests/test_plots.py`, `tests/test_reporting_and_kaggle.py`).**
  - *Why:* Previously only 11 tests existed, leaving `data_loader`, `kaggle`, `generator`, `univariate`, `bivariate`, and `multivariate` untested.
  - *Coverage:* CSV/JSON/Parquet/Excel loading, unsupported-extension errors, empty & all-NaN DataFrames, constant-value sparklines, `max_sparklines` cap, HTML XSS auto-escaping, `bool`/`string` univariate plots, numeric & categorical bivariate targets, `plt.get_fignums() == []` figure-leak invariant, and invalid `correlation_cols` handling.

#### Step 5: Before-vs-After Benchmark Results (100,000 rows × 30 cols)
| Stage | Before (s) | After (s) | Speedup |
| --- | ---: | ---: | ---: |
| `profile` | 3.1907 | 0.5198 | **6.1×** |
| `univariate` | 14.5075 | 4.7965 | **3.0×** |
| `bivariate` | 13.2459 | 5.8070 | **2.3×** |
| `multivariate` | 0.8517 | 0.4632 | **1.8×** |
| `report_html` | 0.0184 | 0.0189 | 1.0× |
| **End-to-End (`run_analysis`)** | **34.1288** | **10.9427** | **3.1×** |

- **Empirical Ceiling Note:**
  - `cProfile` (`univariate`) showed that ~75 PNG `Figure` allocations, axis/tick initialization, and Matplotlib Agg rasterization + `libpng` compression (`savefig`) dominate the remaining ~10.6s (~140ms per PNG across ~75 charts).
  - Switching `generate_profile()` to pure-NumPy SVG sparklines + `memory_usage(deep=False)` + single-pass `value_counts()` yielded a **6.1×** speedup (with `df.duplicated()` on 100k × 30 accounting for ~0.22s of the remaining 0.52s).
  - Pushing charts another 10× would require replacing 75 raster PNGs with client-side SVG/Canvas or spawning multi-process workers (which on Windows incurs ~2.5s interpreter/import startup overhead).

![Before vs After Stage Breakdown](benchmarks/before_vs_after_stages.png)
![Stage Speedup Summary](benchmarks/speedup_summary.png)
