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

#### Step 6: Streamlit Cloud Deployment Fix (`kagglehub` & `sys.path`)
- **Moved `kagglehub==0.3.13` to core `dependencies` in `pyproject.toml`.**
  - *Why:* Streamlit Cloud installs base `dependencies` from `pyproject.toml` without `[ui]` extras, causing `ModuleNotFoundError: No module named 'kagglehub'` on import.
- **Added `src/` to `sys.path` at the top of `app.py`.**
  - *Why:* Ensures `from dora.*` imports work both when `dora-eda` is installed as a package and when Streamlit Cloud runs `app.py` directly from a raw repo checkout.

#### Step 7: Minimal, Editorial Streamlit UI Redesign (`app.py` + `.streamlit/config.toml`)
- **Aligned `.streamlit/config.toml` and `app.py` with `report_template.html`'s design system.**
  - *Why:* Switched from low-contrast `#4ecdc4` on mint `#F7FDFA` with gradient headings to `#1a535c` deep teal & `#0f172a` slate ink on `#ffffff` / `#f8fafc` surfaces, with `Inter` + `JetBrains Mono` typography.
- **Removed >50% of visual clutter and click friction.**
  - *Why:* Deleted all 4 `st.info` boilerplate banners, emoji prefixes, raw `st.json()` stat dumps, and the redundant `Load Local Data` button (local uploads now auto-load on file selection via `file_id` tracking).
- **Replaced `st.expander` + `st.json()` in Profile tab with a 3-column HTML/CSS stat card grid.**
  - *Why:* Numerical cards now show aligned tabular stats + inline SVG sparklines, and categorical cards show top-5 horizontal mini-bars—matching the exported HTML report and escaping all user strings with `html.escape()`.
- **Fixed header clipping in `app.py` (`.block-container` `padding-top: 2rem` → `4.5rem`).**
  - *Why:* Streamlit's fixed top toolbar (`stHeader`) is ~3.75rem tall; `2rem` top padding pushed the `DORA` wordmark underneath it.
- **Applied anti-AI-slop, whitespace, border-reduction, contrast, and microinteraction rules to `app.py`.**
  - *Why:* Replaced 4 equal-weight bordered KPI boxes with a borderless 1-hero (`Observations` 28px + numeric/categorical breakdown) + 3-secondary KPI layout on `#ffffff` over `#f4f6f8` canvas; removed all card/row/header borders; enforced a strict 4-step type scale (`12/14/18/28px`) and 4-step spacing scale (`6/12/24/48px`); made tables horizontal-only (`rgba(15, 23, 42, 0.07)`); added contextual dataset subtitle and subtle `doraFadeUp` transitions.
- **Added DORA logo to the sidebar via `st.logo()` in `app.py`.**
  - *Why:* Keeps the brand mark anchored cleanly at the top of the sidebar across all app states without crowding the main canvas.
- **Added minimal 3-step onboarding and 1-click sample dataset loaders (`insurance.csv`, `titantic.csv`) to `app.py` empty state.**
  - *Why:* Gives first-time visitors immediate context on what DORA does and lets them test regression or classification EDA in a single click without uploading a file first.
- **Humanized all UI copy in `app.py` (removed AI-isms, em dashes, and jargon).**
  - *Why:* Replaced phrases like "tabular dataset", "01 · Ingest", "target-centric", "self-contained report archive in one click", "Observations", "In-memory buffer", and "Reset workspace" with plain, direct human wording ("Upload or link a file", "Rows", "RAM used", "Start over", "Try Insurance data").
- **Placed file upload and Kaggle URL input on the same view with an `or` divider in `app.py`.**
  - *Why:* Eliminates the `Upload file` / `Kaggle dataset` tab switch so both input paths are immediately visible and scannable.
- **Added a minimal ghost SVG empty-state card to the sidebar in `app.py`.**
  - *Why:* Replaces the bare caption in the unpopulated sidebar with a centered monochrome ghost icon and clear microcopy (`Nothing loaded yet`).
- **Moved sample dataset buttons (`Insurance`, `Titanic`) into the ingestion block above the Step 1–3 cards in `app.py`.**
  - *Why:* Groups all three data input paths (file upload, Kaggle URL, sample datasets) together before the explanatory Step 1–3 overview.
- **Added DORA's brand aqua accent (`#4ecdc4`) to `app.py` alongside primary `#1a535c` and neutral `#0f172a`/`#f4f6f8`.**
  - *Why:* Matches `ACCENT_AQUA` in `src/dora/plots/styling.py` and `report_template.html`; applied sparingly to the hero KPI top rule, categorical mini-bar fills, Step 1–3 markers, and wordmark dot while keeping primary buttons high-contrast `#1a535c`.
- **Improved visual hierarchy of `.dora-context-strip` in `app.py`.**
  - *Why:* Replaced flat inline text (`Source ... Shape ... Types ...`) with a 3-column stacked label-over-value grid (`12px` uppercase labels over `18px` dataset/shape and `14px` column split) accented with a `3px` aqua left rule.
- **Added a sidebar warning when `Target variable` is `None` in `app.py`.**
  - *Why:* Makes it immediately clear before running that bivariate analysis is skipped without a target column.

#### Step 8: Mathematical Target Inference Engine (`src/dora/target_suggester.py` + `app.py`)
- **Built `suggest_targets()` using $R^2$, ANOVA $\eta^2$, and Cramér's $V^2$ with zero new dependencies.**
  - *Why:* Filters out IDs, constants, and high-missingness columns, then ranks remaining candidates by how strongly the rest of the table explains them—subsampled via zero-copy strided slicing (`<=2,500` rows) for sub-50ms latency on 100k × 30 frames.
  - *Prior:* Added a light tie-breaker for `{0, 1}` numeric/boolean binary labels and last-column position so `titantic.csv` ranks `Survived` #1 (above `Fare`, which correlates tightly with `Pclass`) and `insurance.csv` ranks `charges` #1.
- **Wired cached 1-click `"Use suggested: <col>"` button into `app.py` sidebar.**
  - *Why:* Surfaces the top candidate and its statistical reason when `Target variable` is `None`, without silently forcing a choice.
- **Changed `Use suggested` to a borderless `tertiary` link button in `app.py` and added `src/dora/regression_checks.py`.**
  - *Why:* Eliminates the look of two identical stacked boxes in the sidebar; adds pure-NumPy OLS assumption checks (Linearity $\Delta R^2$, Homoscedasticity $|r|$, Residual Skew/Kurtosis, Max VIF) with numeric evidence in the Bivariate tab for numeric targets.
- **Made sidebar target suggestion non-clickable text and promoted Linear Regression Assumptions to a dedicated `Regression Check` tab with plain-English student explanations.**
  - *Why:* Avoids a second clickable control under the selectbox, gives an explicit Pass/Warn verdict for the dataset, and explains *why* each failed assumption matters (e.g., skewed targets like `charges` pulling the line, heteroscedastic errors) in clear, non-jargon English.
- **Moved `Run analysis` into the sidebar above a custom React-Bits-style red `HoldButton` (`src/dora/components/hold_button/index.html`) for `Hold to start over`.**
  - *Why:* Keeps execution and reset together in the sidebar; the 1.2s liquid-wave fill (`#dc3745`) prevents accidental workspace wipes, implemented as a zero-build Streamlit component.
- **Excluded binary `{0, 1}` targets (like `Survived`) from `check_linear_regression_assumptions()` and guarded `getattr(item, "explanation", "")`.**
  - *Why:* Linear regression assumptions do not apply to binary classification targets, and `getattr` prevents `AttributeError` across Streamlit hot-reloads.
- **Replaced all 4 section checkboxes in `app.py` with a zero-build `SectionToggle` Streamlit component (`src/dora/components/section_toggle/index.html`) ported from React Bits' `BellToggle`.**
  - *Why:* Implements the damped pendulum swing (`ringKeyframes`), radiating rim waves, blur-crossfade labels (`Enable <section>` / `Disable <section>`), and `0.97` press scale in vanilla JS + Web Animations API with zero React/npm dependencies.
- **Replaced the bell icon in `SectionToggle` with domain-specific EDA chart icons (`profile`, `univariate`, `bivariate`, `multivariate`).**
  - *Why:* A notification bell didn't fit data analysis sections; each toggle now shows a crisp table/histogram/scatter/matrix icon with a subtle pop transition on click.
- **Replaced `SectionToggle` with a zero-build `SquishSwitch` component (`src/dora/components/squish_switch/index.html`) + section tooltips, and auto-selected the suggested target by default in `app.py`.**
  - *Why:* Implements spring-physics thumb travel, pointer drag-past-midpoint, velocity-coupled `scaleX`/`scaleY` squish, and hover swell in vanilla JS; adds plain-English tooltips for every section and auto-selects the top `suggest_targets()` column with its statistical reason in both the caption and `Target variable` tooltip.
- **Aligned font family (`Inter`), height (`40px`), and full-width horizontal alignment between `Run analysis` and `Hold to start over`.**
  - *Why:* Custom component iframes didn't import `Inter` and had `2px` horizontal body padding, causing a subtle font, height, and width mismatch with Streamlit's `st.button`.
- **Ran a full `/humanizer` pass across `app.py` and `src/dora/regression_checks.py`.**
  - *Why:* Removed remaining em dashes (`—`), predicate-position hyphens (`bell-shaped`, `tree-based`, `straight-line`, `one-column-at-a-time`), and stiff phrasing in tooltips, warnings, and regression explanations.
- **Fixed all Impeccable audit findings and added a state-aware user-flow directive in `app.py` and `src/dora/target_suggester.py`.**
  - *Why:* Removed border accents on rounded cards (`.dora-kpi-hero`, `.dora-context-strip`, `.dora-onboard-step`), raised `--muted` to `#475569` (>= 6.9:1) and alert text to `#713f12` (>= 8:1), aligned `img[data-testid="stLogo"]` `-1px` left, shortened the `Auto-selected` reason string with `text-wrap: balance` to prevent orphan wrapping, and made the header subtitle a clear 3-step directive across empty, loaded, and completed states.
- **Upgraded empty-state onboarding in `app.py` to a visual "What you get in one click" preview.**
  - *Why:* Replaced generic `Step 1 / 2 / 3` text cards with a 1-sentence value prop, purpose-labeled sample buttons (`Insurance (numeric target)`, `Titanic (yes/no target)`), and miniature SVG/pill previews of Profile, Charts, and Regression Check so new users immediately see what DORA produces and how to interact.
- **Re-architected the empty-state layout in `app.py` to fit above the fold on a single laptop screen.**
  - *Why:* Moved file upload and Kaggle URL + sample buttons side-by-side in a 2-column row and tightened header/card margins (`24px` header bottom, `16px` card padding) so the entire landing experience is visible without scrolling.
- **Redesigned `docs/index.html` and `docs/style.css` to eliminate all 12 Impeccable audit findings.**
  - *Why:* Replaced `Inter` with `Space Grotesk` + `DM Sans` + `JetBrains Mono`, removed gradient `h1` text and cyan gradient `.btn-primary` (`2.1:1`), switched primary actions and `#install` card to `#1a535c` (`8.7:1` with white), darkened muted text to `#475569` (`>= 6.9:1`), removed static card borders in favor of `#ffffff` over `#f4f6f8` surfaces, and rewrote landing copy to match DORA's actual capabilities without AI-isms.
- **Added above-the-fold `uvx` quick-trial command and 3 use-case workflow cards (`uvx`, `pip`, `web app`) to `docs/index.html` and `docs/style.css`.**
  - *Why:* Gives visitors a zero-commitment `uvx --from "dora-eda[all]" dora` command right in the hero, clearly separates ephemeral trial (`uvx`), permanent CLI/CI (`pip`), and zero-setup browser (`web app`) paths, and updates `docs/script.js` copied state to `#1a535c` (8.62:1 contrast).
- **Made the copyright year dynamic in `docs/index.html` + `docs/script.js` and added `.github/workflows/update-docs-year.yml`.**
  - *Why:* `new Date().getFullYear()` keeps the footer year accurate in the browser immediately, while the GitHub Action updates the static HTML fallback year on `push` to `main` whenever the UTC year rolls over (`[skip ci]` prevents workflow loops).
- **Redesigned `src/dora/reporting/templates/report_template.html` and wired `regression_checks` into `src/dora/analyzer.py`.**
  - *Why:* Brought exported `eda_report.html` into full visual and feature parity with `app.py` and `docs/index.html` (`Space Grotesk` + `DM Sans` + `JetBrains Mono`, `#ffffff` borderless/shadowless cards over `#f4f6f8`, `--muted: #475569`, horizontal-only 7% opacity table dividers, Hero + 3 Secondary KPIs, sticky anchor nav, and plain-English Regression Check diagnostics).
- **Regenerated `uv.lock` after moving `matplotlib`, `seaborn`, and `kagglehub` into core `dependencies`.**
  - *Why:* Streamlit Cloud runs `uv sync` against `uv.lock` without `--all-extras`; an out-of-sync `uv.lock` still marked `matplotlib` as an optional `[ui]` extra, causing `ModuleNotFoundError` on deploy.

## Date: 2027-01-01
- **Removed the static screenshot gallery (`hero-gallery`) from `docs/index.html`, `docs/style.css`, and `docs/script.js`.**
  - *Why:* Static screenshots drift and go stale whenever the TUI, Streamlit UI, or HTML report changes; removing them eliminates maintenance overhead and keeps the landing page focused on the `uvx` quick-trial command and hosted web app.
- **Replaced `.code-block` boxes with `CommandCopy` pills in `docs/index.html`, `docs/style.css`, and `docs/script.js`.**
  - *Why:* Modeled on React Bits' `KeyReveal` (without key masking or hide/show toggles) so commands stay always visible with a `>_` prompt, `36×36` Copy → `#4ecdc4` Tick morphing icon button, and floating `"Copied"` feedback bubble, while fixing 3-column `.usecase-grid` alignment.
- **Decoupled `pyproject.toml` around `tui` (default), `gui`, and `docs` workflows, with identical `test` and `dev` dependency groups.**
  - *Why:* `pip install dora-eda` and `uvx --from dora-eda dora` now include `textual` and `tqdm` by default so the TUI works out of the box, while `streamlit` is isolated to `[gui]`. Added `requirements.txt` (`dora-eda[gui]` via `.[gui]`) for Streamlit Cloud, added a TUI-to-GUI callout at the end of `dora` runs in `src/dora/main.py`, and updated `docs/index.html`, `README.md`, and `tests/test_main.py`.
- **Removed `typer` and `tqdm` from `pyproject.toml`/`uv.lock` and revamped `DoraTUI` (`src/dora/tui.py`).**
  - *Why:* Replaced `typer` in `src/dora/main.py` with stdlib `argparse` and `rich.prompt.Confirm` (eliminating `typer`, `click`, `shellingham`, and `tqdm` plus the `TyperDeprecationWarning`). Restyled `DoraTUI` in DORA's `#4ecdc4` / `#1a535c` / `#0f172a` palette, replaced the target `Input` with a `Select` dropdown auto-populated via `suggest_targets()`, switched `Checkbox`es to `Switch`es, added quick sample buttons, and added headless Textual `run_test()` coverage in `tests/test_tui.py`.
- **Upgraded `DoraTUI` (`src/dora/tui.py`) to an OpenCode-inspired dark-slate frame with trap-free arrow navigation and a live keybind bar.**
  - *Why:* `Up`/`Down` now always move between form rows unless `Select` is explicitly expanded (fixing the focus trap on `target_variable`), `Left`/`Right` navigate sample buttons, 2×2 `Switch` pairs, and cycle `Target` options directly when collapsed, and a dynamic `#keybind-bar` documents non-obvious shortcuts.
- **Converted `DoraTUI` to full-terminal mode (`tui.run()`) with docked header/footer and fluid `80×24` OpenCode layout.**
  - *Why:* `inline=True` clipped `Run Analysis` on standard terminals; docking `#topbar` (`DORA.` + live status) and `#footer` (`Run Analysis` + `#keybind-bar`) guarantees `Run Analysis` is always visible and clickable at `80×24` while keeping fluid `1fr` spacing and clear `DATASET` → `CONFIGURATION` → `SECTIONS` hierarchy.
- **Updated `DoraTUI` topbar to show full name (`DORA. Data-Oriented Report Automator`) and added GitHub star callout on exit/completion in `src/dora/main.py`.**
  - *Why:* Makes the tool's full name immediately clear in the TUI header and surfaces `https://github.com/Asifdotexe/DORA` when users close or finish a run.
- **Fixed blank `#topbar` in `src/dora/tui.py` (`height: 3` → `height: auto; min-height: 3`).**
  - *Why:* `padding: 1 3` (2 vertical rows) + `border-bottom` (1 row) consumed all 3 rows of `height: 3`, leaving 0 rows for the `DORA.` brand text.
- **Rewrote `README.md` for minimal, clutter-free scannability.**
  - *Why:* Centered the logo, title, and PyPI/Python/CI/MIT/Streamlit/Docs badges; removed stale `demo-snippet.png` and `cli-demo.png` screenshots; and organized Quickstart around the 3 workflows (`uvx` trial, `pip install dora-eda` TUI/CLI, and `dora-eda[gui]` / hosted Streamlit).
- **Bumped `dora-eda` version from `4.0.2` to `4.1.2` in `pyproject.toml` and `uv.lock`.**
  - *Why:* Reflects the new TUI/GUI/Docs redesigns, `target_suggester`, `regression_checks`, performance optimizations, and decoupled dependency structure.
- **Ran `/humanizer` on `README.md`.**
  - *Why:* Removed inline-header bold bullets (`**Label**: ...`), bolded Quickstart lead-ins, and jargon like `target-centric` in favor of plain, direct phrasing.
- **Fixed duplicate `load_columns` race on sample button click in `src/dora/tui.py`.**
  - *Why:* Assigning `Input.value` inside `on_button_pressed` emitted `Input.Changed` asynchronously, scheduling a second `load_columns()` 0.4s later that reset `Select.value` back to the suggested target mid-interaction on CI. Wrapping `inp.value = sample_path` in `with inp.prevent(Input.Changed):` eliminates the duplicate worker.
