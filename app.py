"""
Streamlit application for DORA (Data-Oriented Report Automator).
"""

import html
import logging
import os
import re
import shutil
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

_HOLD_BUTTON_DIR = Path(__file__).resolve().parent / "src" / "dora" / "components" / "hold_button"
_hold_button = components.declare_component("hold_button", path=str(_HOLD_BUTTON_DIR))
_SQUISH_SWITCH_DIR = Path(__file__).resolve().parent / "src" / "dora" / "components" / "squish_switch"
_squish_switch = components.declare_component("squish_switch", path=str(_SQUISH_SWITCH_DIR))

from dora.analyzer import run_analysis
from dora.data_loader import read_data
from dora.kaggle import download_files, extract_dataset_id, is_kaggle_url
from dora.regression_checks import check_linear_regression_assumptions
from dora.schema import Config
from dora.target_suggester import suggest_targets

logging.basicConfig(level=logging.INFO)

# Strict 4-step type scale (12px, 14px, 18px, 28px), 4-step spacing (6px, 12px, 24px, 48px),
# background-over-background grouping (no card borders), and 7% opacity horizontal-only rules.
_CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    :root {
        --ink: #0f172a;
        --muted: #475569;
        --canvas: #f4f6f8;
        --surface: #ffffff;
        --accent: #1a535c;
        --accent-aqua: #4ecdc4;
        --accent-soft: #e6f4f1;
        --rule: rgba(15, 23, 42, 0.07);
    }

    img[data-testid="stLogo"] {
        margin-left: -1px;
    }

    div[data-testid="stAlert"] p {
        color: #713f12 !important;
    }

    div[data-testid="stCaptionContainer"] p {
        text-wrap: balance;
    }

    @keyframes doraFadeUp {
        from { opacity: 0; transform: translateY(6px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: var(--ink);
        font-size: 14px;
    }

    .stApp {
        background-color: var(--canvas);
    }

    .block-container {
        padding-top: 3.75rem;
        padding-bottom: 2rem;
        max-width: 1120px;
    }

    h1, h2, h3 {
        color: var(--ink) !important;
        font-weight: 600 !important;
        letter-spacing: -0.02em;
    }

    /* Header: whitespace separation, zero border */
    .dora-header {
        margin-bottom: 24px;
        animation: doraFadeUp 220ms cubic-bezier(0.16, 1, 0.3, 1);
    }
    .dora-wordmark {
        font-size: 28px;
        font-weight: 700;
        color: var(--accent);
        letter-spacing: -0.03em;
        line-height: 1.15;
    }
    .dora-subtitle {
        font-size: 14px;
        color: var(--muted);
        margin-top: 6px;
        max-width: 60ch;
        line-height: 1.5;
    }

    /* Buttons: flat single accent, smooth micro-transition */
    .stButton > button, .stDownloadButton > button {
        border-radius: 8px;
        height: 40px;
        min-height: 40px;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 14px;
        font-weight: 500;
        padding: 0 16px;
        border: 1px solid rgba(15, 23, 42, 0.16);
        background-color: var(--surface);
        color: var(--ink);
        transition: background-color 150ms ease, transform 120ms ease, border-color 150ms ease;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: var(--accent);
        color: var(--accent);
        transform: translateY(-1px);
    }
    .stButton > button[kind="primary"] {
        background-color: var(--accent);
        border-color: var(--accent);
        color: #ffffff;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #144148;
        border-color: #144148;
        color: #ffffff;
    }

    .stButton > button[kind="tertiary"] {
        border: none !important;
        background: transparent !important;
        color: var(--accent) !important;
        padding: 2px 0 !important;
        font-size: 13px !important;
        font-weight: 500 !important;
        justify-content: flex-start !important;
    }
    .stButton > button[kind="tertiary"]:hover {
        color: #0f172a !important;
        text-decoration: underline;
        transform: none !important;
    }

    /* Regression diagnostics strip */
    .dora-diag-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 12px;
        margin-bottom: 24px;
    }
    .dora-diag-card {
        background: var(--surface);
        border-radius: 10px;
        padding: 16px;
    }
    .dora-diag-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 12px;
        font-weight: 600;
        color: var(--muted);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .dora-pill-pass {
        color: #0f766e;
        background: #e6f4f1;
        padding: 1px 6px;
        border-radius: 4px;
    }
    .dora-pill-warn {
        color: #b45309;
        background: #fef3c7;
        padding: 1px 6px;
        border-radius: 4px;
    }
    .dora-diag-metric {
        font-family: 'JetBrains Mono', monospace;
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
        margin-top: 6px;
    }
    .dora-diag-ev {
        font-size: 12px;
        color: var(--muted);
        margin-top: 4px;
    }
    @media (max-width: 900px) {
        .dora-diag-grid { grid-template-columns: 1fr 1fr; }
    }

    /* Hero + Secondary KPI Hierarchy (borderless surface over canvas) */
    .dora-kpi-layout {
        display: grid;
        grid-template-columns: 1.6fr 1fr 1fr 1fr;
        gap: 24px;
        margin-bottom: 48px;
        animation: doraFadeUp 260ms cubic-bezier(0.16, 1, 0.3, 1);
    }
    .dora-kpi-hero {
        background: var(--surface);
        border-radius: 12px;
        padding: 24px;
    }
    .dora-kpi-secondary {
        background: var(--surface);
        border-radius: 12px;
        padding: 24px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .dora-kpi-label {
        font-size: 12px;
        font-weight: 500;
        color: var(--muted);
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .dora-kpi-hero-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 28px;
        font-weight: 700;
        color: var(--ink);
        margin-top: 6px;
        line-height: 1.15;
    }
    .dora-kpi-sub {
        font-size: 12px;
        color: var(--muted);
        margin-top: 6px;
    }
    .dora-kpi-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
        margin-top: 6px;
    }

    /* Dataset context strip (before analysis): stacked label/value hierarchy */
    .dora-context-strip {
        background: var(--surface);
        border-radius: 12px;
        padding: 18px 24px;
        display: grid;
        grid-template-columns: 1.4fr 1fr 1.2fr;
        gap: 24px;
        align-items: center;
        margin-top: 24px;
        margin-bottom: 24px;
        animation: doraFadeUp 200ms cubic-bezier(0.16, 1, 0.3, 1);
    }
    .dora-ctx-label {
        font-size: 12px;
        font-weight: 500;
        color: var(--muted);
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .dora-ctx-primary {
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
        margin-top: 4px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .dora-ctx-metric {
        font-family: 'JetBrains Mono', monospace;
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
        margin-top: 4px;
    }
    .dora-ctx-detail {
        font-size: 14px;
        font-weight: 500;
        color: var(--ink);
        margin-top: 4px;
    }
    @media (max-width: 768px) {
        .dora-context-strip { grid-template-columns: 1fr; gap: 12px; }
    }

    /* Editorial Stat Card Grid: 24px outer gap, 12px inner gap, zero borders */
    .dora-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
        gap: 24px;
        margin-bottom: 48px;
        animation: doraFadeUp 300ms cubic-bezier(0.16, 1, 0.3, 1);
    }
    .dora-card {
        background: var(--surface);
        border-radius: 12px;
        padding: 24px;
        display: flex;
        flex-direction: column;
        gap: 12px;
    }
    .dora-card-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
    }
    .dora-col-name {
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .dora-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        color: var(--accent);
        background: var(--accent-soft);
        padding: 2px 8px;
        border-radius: 6px;
        flex-shrink: 0;
    }
    .dora-kv-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 6px 12px;
        font-size: 14px;
    }
    .dora-kv {
        display: flex;
        justify-content: space-between;
        padding: 2px 0;
    }
    .dora-k { color: var(--muted); }
    .dora-v {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 500;
        color: var(--ink);
    }
    .dora-sparkline {
        width: 100%;
        height: 44px;
        margin-top: 6px;
        display: flex;
        align-items: center;
    }
    .dora-sparkline img {
        width: 100%;
        height: 44px;
        object-fit: fill;
    }
    .dora-bars {
        display: flex;
        flex-direction: column;
        gap: 6px;
        margin-top: 6px;
    }
    .dora-bar-row {
        display: flex;
        align-items: center;
        gap: 12px;
        font-size: 12px;
    }
    .dora-bar-lbl {
        width: 96px;
        flex-shrink: 0;
        color: var(--muted);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .dora-bar-track {
        flex-grow: 1;
        background: var(--canvas);
        height: 12px;
        border-radius: 4px;
        overflow: hidden;
    }
    .dora-bar-fill {
        height: 100%;
        background: var(--accent-aqua);
        border-radius: 4px;
    }
    .dora-bar-cnt {
        width: 44px;
        text-align: right;
        font-family: 'JetBrains Mono', monospace;
        color: var(--ink);
        font-size: 12px;
    }

    /* Tables: horizontal-only 7% opacity dividers */
    .dora-table-wrap table {
        width: 100%;
        border-collapse: collapse;
        background: var(--surface);
        border-radius: 12px;
        overflow: hidden;
    }
    .dora-table-wrap th, .dora-table-wrap td {
        border: none !important;
        border-bottom: 1px solid var(--rule) !important;
        padding: 12px 16px;
        text-align: left;
        font-size: 14px;
    }
    .dora-table-wrap thead th {
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--muted);
        font-weight: 600;
    }

    @media (max-width: 900px) {
        .dora-kpi-layout { grid-template-columns: 1fr 1fr; }
    }

    /* Onboarding flow cards (empty state only) */
    .dora-onboard-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 16px;
        margin-top: 12px;
        margin-bottom: 12px;
        animation: doraFadeUp 260ms cubic-bezier(0.16, 1, 0.3, 1);
    }
    .dora-onboard-card {
        background: var(--surface);
        border-radius: 12px;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 4px;
    }
    .dora-onboard-step {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        font-weight: 600;
        color: var(--accent);
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .dora-onboard-title {
        font-size: 18px;
        font-weight: 600;
        color: var(--ink);
    }
    .dora-onboard-desc {
        font-size: 14px;
        color: var(--muted);
        line-height: 1.5;
    }
    .dora-or-divider {
        display: flex;
        align-items: center;
        gap: 12px;
        margin: 12px 0;
        color: var(--muted);
        font-size: 12px;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }
    .dora-or-divider::before,
    .dora-or-divider::after {
        content: "";
        flex: 1;
        height: 1px;
        background: var(--rule);
    }

    @media (max-width: 900px) {
        .dora-onboard-grid { grid-template-columns: 1fr; }
    }
</style>
"""


def init_session_state() -> None:
    """Initialize session state variables."""
    defaults: dict[str, object] = {
        "session_id": str(uuid.uuid4()),
        "df": None,
        "input_source": None,
        "loaded_file_id": None,
        "zip_path": None,
        "analysis_complete": False,
        "report_data": None,
        "selected_target": None,
        "suggested_targets": None,
        "suggested_for_id": None,
        "run_requested": False,
        "last_reset_ts": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    if "output_dir" not in st.session_state:
        base_output = Path("output") / st.session_state.session_id
        base_output.mkdir(parents=True, exist_ok=True)
        st.session_state.output_dir = base_output


def setup_page() -> None:
    """Configure page settings and render contextual editorial header."""
    st.set_page_config(
        page_title="DORA - Exploratory Data Analysis",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)

    logo_path = Path("data/assets/dora-updated-concept.png")
    if logo_path.exists():
        st.logo(str(logo_path))

    df = st.session_state.get("df")
    source = st.session_state.get("input_source")
    if df is not None and source:
        if st.session_state.get("analysis_complete"):
            subtitle = f"Report ready for {html.escape(str(source))}. Explore the tabs below or download the ZIP archive."
        else:
            subtitle = (
                f"{html.escape(str(source))} ({df.shape[0]:,} × {df.shape[1]:,}) is loaded. "
                "Confirm your target and sections in the sidebar, then click Run analysis."
            )
    else:
        subtitle = (
            "Turn any CSV, Excel, JSON, or Parquet file into a data report with column stats, "
            "distribution charts, target comparisons, and regression checks. Add data below to begin."
        )

    st.markdown(
        f"""
        <div class="dora-header">
            <div class="dora-wordmark">DORA<span style="color:var(--accent-aqua);">.</span></div>
            <div class="dora-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def load_local_data(uploaded_file) -> None:
    """Load an uploaded local file into session state."""
    temp_path = st.session_state.output_dir / uploaded_file.name
    try:
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        with st.spinner("Reading dataset..."):
            st.session_state.df = read_data(temp_path)
            st.session_state.input_source = uploaded_file.name
            st.session_state.loaded_file_id = getattr(uploaded_file, "file_id", uploaded_file.name)
            st.session_state.analysis_complete = False
            st.session_state.report_data = None
            st.session_state.zip_path = None
    except (ValueError, TypeError, OSError, KeyError, RuntimeError) as e:
        st.error(f"Could not read file: {e}")


def _load_specific_kaggle_file(file_path: Path, dataset_id: str) -> None:
    """Load a specific file from a downloaded Kaggle dataset."""
    try:
        with st.spinner(f"Loading {file_path.name}..."):
            st.session_state.df = read_data(file_path)
            st.session_state.input_source = f"{dataset_id}/{file_path.name}"
            st.session_state.analysis_complete = False
            st.session_state.report_data = None
            st.session_state.zip_path = None
    except (ValueError, TypeError, OSError, KeyError, RuntimeError) as e:
        st.error(f"Could not load Kaggle file: {e}")


def load_kaggle_data(kaggle_input: str) -> None:
    """Download and load a Kaggle dataset."""
    try:
        with st.spinner("Fetching Kaggle dataset..."):
            dataset_id = extract_dataset_id(kaggle_input) if is_kaggle_url(kaggle_input) else kaggle_input
            files = download_files(dataset_id)
            st.session_state.kaggle_files = files
            st.session_state.kaggle_dataset_id = dataset_id
            if len(files) == 1:
                _load_specific_kaggle_file(files[0], dataset_id)
    except ValueError as e:
        st.error(f"Kaggle error: {e}")


def render_ingestion() -> None:
    """Render local file upload and Kaggle URL + sample loaders side-by-side."""
    col_upload, col_kaggle = st.columns([1, 1.15], gap="large")

    with col_upload:
        uploaded_file = st.file_uploader(
            "Drop a CSV, Excel, JSON, or Parquet file",
            type=["csv", "xlsx", "json", "parquet"],
            label_visibility="collapsed",
        )
        if uploaded_file is not None:
            file_id = getattr(uploaded_file, "file_id", uploaded_file.name)
            if st.session_state.loaded_file_id != file_id:
                load_local_data(uploaded_file)

    with col_kaggle:
        col_in, col_btn = st.columns([3, 1.15], vertical_alignment="bottom")
        with col_in:
            kaggle_input = st.text_input(
                "Kaggle dataset ID or URL",
                placeholder="owner/dataset or Kaggle URL",
                label_visibility="collapsed",
            )
        with col_btn:
            if st.button("Fetch Kaggle", use_container_width=True) and kaggle_input:
                load_kaggle_data(kaggle_input)

        if st.session_state.df is None:
            samples = [
                ("Insurance (numeric)", Path("data/raw/insurance.csv")),
                ("Titanic (yes/no)", Path("data/raw/titantic.csv")),
            ]
            available = [(label, p) for label, p in samples if p.exists()]
            if available:
                c_lbl, c_b1, c_b2 = st.columns([0.9, 1.4, 1.3], vertical_alignment="center")
                with c_lbl:
                    st.markdown('<span style="font-size:12px;color:#475569;">Try sample:</span>', unsafe_allow_html=True)
                for col, (label, path) in zip([c_b1, c_b2], available, strict=False):
                    with col:
                        if st.button(label, key=f"sample_{path.stem}", use_container_width=True):
                            _load_sample_dataset(path)
                            st.rerun()

    files = st.session_state.get("kaggle_files") or []
    if len(files) > 1:
        file_mapping = {str(f): f for f in files}
        col_sel, col_load = st.columns([4, 1], vertical_alignment="bottom")
        with col_sel:
            selected_key = st.selectbox(
                "Select file from dataset",
                options=list(file_mapping.keys()),
                format_func=lambda p: f"{file_mapping[p].parent.name}/{file_mapping[p].name}",
                key="kaggle_file_select",
            )
        with col_load:
            if st.button("Load file", use_container_width=True) and selected_key:
                _load_specific_kaggle_file(file_mapping[selected_key], st.session_state.kaggle_dataset_id)


def _load_sample_dataset(sample_path: Path) -> None:
    """Load a bundled sample dataset for instant onboarding."""
    try:
        with st.spinner(f"Loading {sample_path.name}..."):
            st.session_state.df = read_data(sample_path)
            st.session_state.input_source = sample_path.name
            st.session_state.loaded_file_id = f"sample:{sample_path.name}"
            st.session_state.analysis_complete = False
            st.session_state.report_data = None
            st.session_state.zip_path = None
    except (ValueError, TypeError, OSError, KeyError, RuntimeError) as e:
        st.error(f"Could not load sample: {e}")


def render_onboarding() -> None:
    """Render a visual 'What you'll get' preview when no dataset is loaded."""
    if st.session_state.df is not None:
        return

    st.markdown(
        """
        <div style="margin-top:20px;margin-bottom:8px;font-size:12px;font-weight:600;color:#475569;text-transform:uppercase;letter-spacing:0.05em;">
            What you get in one click
        </div>
        <div class="dora-onboard-grid" style="margin-top:0;">
            <div class="dora-onboard-card">
                <div class="dora-onboard-step">Profile</div>
                <div class="dora-onboard-title">Column stats &amp; sparklines</div>
                <div class="dora-onboard-desc">Mean, median, missing counts, duplicates, and mini distributions for every column.</div>
                <svg viewBox="0 0 200 34" width="100%" height="34" style="margin-top:8px;">
                    <rect x="4" y="18" width="14" height="14" rx="2" fill="#1a535c"/>
                    <rect x="22" y="10" width="14" height="22" rx="2" fill="#1a535c"/>
                    <rect x="40" y="4" width="14" height="28" rx="2" fill="#1a535c"/>
                    <rect x="58" y="8" width="14" height="24" rx="2" fill="#1a535c"/>
                    <rect x="76" y="15" width="14" height="17" rx="2" fill="#1a535c"/>
                    <rect x="94" y="21" width="14" height="11" rx="2" fill="#4ecdc4"/>
                    <rect x="112" y="25" width="14" height="7" rx="2" fill="#4ecdc4"/>
                    <rect x="130" y="27" width="14" height="5" rx="2" fill="#4ecdc4"/>
                </svg>
            </div>
            <div class="dora-onboard-card">
                <div class="dora-onboard-step">Charts</div>
                <div class="dora-onboard-title">Distributions &amp; relationships</div>
                <div class="dora-onboard-desc">Histograms, box plots, target comparisons, and a correlation heatmap exported to HTML.</div>
                <svg viewBox="0 0 200 34" width="100%" height="34" style="margin-top:8px;">
                    <line x1="6" y1="30" x2="194" y2="30" stroke="#cbd5e1" stroke-width="1.5"/>
                    <circle cx="24" cy="24" r="3.5" fill="#1a535c"/>
                    <circle cx="48" cy="20" r="3.5" fill="#1a535c"/>
                    <circle cx="72" cy="17" r="3.5" fill="#1a535c"/>
                    <circle cx="96" cy="13" r="3.5" fill="#4ecdc4"/>
                    <circle cx="122" cy="11" r="3.5" fill="#1a535c"/>
                    <circle cx="148" cy="8" r="3.5" fill="#4ecdc4"/>
                    <circle cx="174" cy="6" r="3.5" fill="#1a535c"/>
                </svg>
            </div>
            <div class="dora-onboard-card">
                <div class="dora-onboard-step">Regression Check</div>
                <div class="dora-onboard-title">Plain-English assumption audit</div>
                <div class="dora-onboard-desc">Checks linearity, spread, normality, and collinearity for numeric targets and explains any issue.</div>
                <div style="display:flex;gap:8px;margin-top:10px;font-size:12px;font-family:'JetBrains Mono',monospace;">
                    <span class="dora-pill-pass">Linearity: Pass</span>
                    <span class="dora-pill-warn">Normality: Warn</span>
                </div>
            </div>
        </div>
        <div style="font-size:13px;color:#475569;margin-top:6px;">
            After loading data, confirm your target and section switches in the left sidebar, then click Run analysis.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_preview() -> None:
    """Render compact dataset summary strip and collapsible preview."""
    df = st.session_state.df
    if df is None:
        return

    if not st.session_state.analysis_complete:
        n_num = len(df.select_dtypes(include=["number"]).columns)
        n_cat = df.shape[1] - n_num
        source = html.escape(str(st.session_state.input_source))
        st.markdown(
            f'<div class="dora-context-strip">'
            f'<div><div class="dora-ctx-label">Dataset</div><div class="dora-ctx-primary" title="{source}">{source}</div></div>'
            f'<div><div class="dora-ctx-label">Shape</div><div class="dora-ctx-metric">{df.shape[0]:,} × {df.shape[1]:,}</div></div>'
            f'<div><div class="dora-ctx-label">Columns</div><div class="dora-ctx-detail">{n_num} numeric · {n_cat} categorical</div></div>'
            f"</div>",
            unsafe_allow_html=True,
        )

    with st.expander("Data preview", expanded=not st.session_state.analysis_complete):
        st.dataframe(df.head(10), use_container_width=True)


def _get_cached_suggestions() -> list:
    """Compute and cache target suggestions once per loaded dataset."""
    df = st.session_state.df
    if df is None:
        return []
    file_id = st.session_state.get("loaded_file_id") or st.session_state.get("input_source")
    if st.session_state.get("suggested_for_id") != file_id:
        st.session_state.suggested_targets = suggest_targets(df, top_k=3)
        st.session_state.suggested_for_id = file_id
    return st.session_state.suggested_targets or []


def render_sidebar() -> dict[str, object] | None:
    """Render minimal configuration sidebar."""
    if st.session_state.df is None:
        st.sidebar.markdown(
            """
            <div style="margin-top:24px;padding:24px 12px;border-radius:12px;background:#f4f6f8;text-align:center;">
                <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none"
                     stroke="#475569" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"
                     style="margin-bottom:8px;opacity:0.85;">
                    <path d="M9 10h.01"/><path d="M15 10h.01"/>
                    <path d="M12 2a8 8 0 0 0-8 8v12l3-3 2.5 2.5L12 19l2.5 2.5L17 19l3 3V10a8 8 0 0 0-8-8z"/>
                </svg>
                <div style="font-size:14px;font-weight:600;color:#0f172a;margin-bottom:4px;">Nothing loaded yet</div>
                <div style="font-size:12px;color:#475569;line-height:1.4;">Target &amp; section controls appear here once you add data.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return None

    with st.sidebar:
        st.subheader("Configuration")
        suggestions = _get_cached_suggestions()
        options = ["None"] + list(st.session_state.df.columns)
        file_id = st.session_state.get("loaded_file_id") or st.session_state.get("input_source")
        if st.session_state.get("target_defaulted_for_id") != file_id:
            st.session_state.target_variable_select = suggestions[0].column if suggestions else "None"
            st.session_state.target_defaulted_for_id = file_id
        elif "target_variable_select" not in st.session_state or st.session_state.target_variable_select not in options:
            st.session_state.target_variable_select = "None"

        target_help = (
            "Used for bivariate charts and the regression check. "
            "DORA picks the column best explained by the rest of your data."
        )
        if suggestions:
            target_help += f" Picked '{suggestions[0].column}' ({suggestions[0].reason})."

        target_variable = st.selectbox(
            "Target variable",
            options=options,
            key="target_variable_select",
            help=target_help,
        )
        if target_variable == "None":
            target_variable = None
            st.warning("Pick a target variable above if you want bivariate charts.")
        elif suggestions and target_variable == suggestions[0].column:
            st.caption(f"Auto-selected ({suggestions[0].reason})")
        st.session_state.selected_target = target_variable

        st.caption("Sections")
        sections = [
            (
                "run_profile",
                "Profile",
                "Summary stats, missing counts, duplicates, and tiny distribution charts for every column.",
            ),
            (
                "run_univariate",
                "Univariate",
                "Single column charts: histograms and box plots for numbers, bar charts for categories.",
            ),
            (
                "run_bivariate",
                "Bivariate",
                "Charts comparing each feature against your target column.",
            ),
            (
                "run_multivariate",
                "Multivariate",
                "Correlation heatmap showing how numeric columns move together.",
            ),
        ]
        section_state: dict[str, bool] = {}
        for key, label, tooltip in sections:
            state_key = f"state_{key}"
            current = bool(st.session_state.get(state_key, True))
            val = _squish_switch(
                label=label,
                tooltip=tooltip,
                checked=current,
                key=f"switch_{key}",
            )
            resolved = current if val is None else bool(val)
            st.session_state[state_key] = resolved
            section_state[key] = resolved

        config = {
            "target_variable": target_variable,
            **section_state,
        }

        st.divider()
        if st.button("Run analysis", type="primary", use_container_width=True, key="sidebar_run_analysis"):
            st.session_state.run_requested = True

        reset_ts = _hold_button(label="Hold to start over", done_label="Resetting...", key="hold_start_over")
        if reset_ts and reset_ts != st.session_state.get("last_reset_ts"):
            st.session_state.clear()
            st.session_state.last_reset_ts = reset_ts
            st.rerun()

    return config


def _create_zip_archive() -> None:
    """Create a downloadable ZIP archive of the output directory."""
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    raw_name = str(st.session_state.input_source)
    safe_name = raw_name.rsplit(".", 1)[0] if "." in raw_name else raw_name
    safe_name = re.sub(r"[^\w\-]", "_", safe_name)

    zip_filename = f"{safe_name}_{timestamp}"
    zip_base_path = st.session_state.output_dir.parent / zip_filename
    archive_path_str = shutil.make_archive(str(zip_base_path), "zip", st.session_state.output_dir)
    st.session_state.zip_path = Path(archive_path_str)


def execute_analysis(config: dict[str, object]) -> None:
    """Execute the analysis pipeline via dora.analyzer.run_analysis."""
    with st.spinner("Building report..."):
        charts_dir = st.session_state.output_dir / "charts"
        if charts_dir.exists():
            shutil.rmtree(charts_dir, ignore_errors=True)

        report_path = st.session_state.output_dir / "eda_report.html"
        if report_path.exists():
            try:
                os.remove(report_path)
            except OSError:
                pass

        st.session_state.output_dir.mkdir(parents=True, exist_ok=True)
        charts_dir.mkdir(exist_ok=True)

        try:
            dora_config = Config(
                input_file=Path(str(st.session_state.input_source or "uploaded.csv")),
                output_dir=st.session_state.output_dir,
                report_title=f"EDA Report for {st.session_state.input_source}",
                target_variable=config["target_variable"],  # type: ignore[arg-type]
                profile_enabled=bool(config["run_profile"]),
                univariate_enabled=bool(config["run_univariate"]),
                bivariate_enabled=bool(config["run_bivariate"]),
                multivariate_enabled=bool(config["run_multivariate"]),
            )
            st.session_state.report_data = run_analysis(st.session_state.df, dora_config)
            st.session_state.analysis_complete = True
            _create_zip_archive()
        except (ValueError, TypeError, OSError, KeyError, RuntimeError) as e:
            st.error(f"Analysis failed: {e}")


def _fmt_stat(val: float | None) -> str:
    return f"{val:,.2f}" if val is not None else "—"


def _render_stat_cards_html(column_profiles: list[dict]) -> str:
    """Render editorial HTML stat cards matching report_template.html."""
    cards: list[str] = []
    for col in column_profiles:
        name = html.escape(str(col["name"]))
        ctype = html.escape(str(col["type"]))
        stats = col["stats"]

        if col["type"] == "Numerical":
            kv = (
                f'<div class="dora-kv-grid">'
                f'<div class="dora-kv"><span class="dora-k">Mean</span><span class="dora-v">{_fmt_stat(stats.get("mean"))}</span></div>'
                f'<div class="dora-kv"><span class="dora-k">Median</span><span class="dora-v">{_fmt_stat(stats.get("median"))}</span></div>'
                f'<div class="dora-kv"><span class="dora-k">Std</span><span class="dora-v">{_fmt_stat(stats.get("std"))}</span></div>'
                f'<div class="dora-kv"><span class="dora-k">Min</span><span class="dora-v">{_fmt_stat(stats.get("min"))}</span></div>'
                f'<div class="dora-kv"><span class="dora-k">Max</span><span class="dora-v">{_fmt_stat(stats.get("max"))}</span></div>'
                f"</div>"
            )
            spark = (
                f'<div class="dora-sparkline"><img src="data:image/svg+xml;base64,{col["sparkline_base64"]}" /></div>'
                if col.get("sparkline_base64")
                else ""
            )
            body = kv + spark
        else:
            unique_val = stats.get("unique_values", 0)
            top_val = html.escape(str(stats.get("top_value", "N/A")))
            kv = (
                f'<div class="dora-kv-grid">'
                f'<div class="dora-kv"><span class="dora-k">Unique</span><span class="dora-v">{unique_val:,}</span></div>'
                f'<div class="dora-kv"><span class="dora-k">Top</span><span class="dora-v" title="{top_val}">{top_val[:14]}</span></div>'
                f"</div>"
            )
            max_cnt = max(stats.get("top_5_max_count", 0), 1)
            bars = []
            for cat, cnt in stats.get("top_5_counts", {}).items():
                pct = round(cnt / max_cnt * 100)
                cat_esc = html.escape(str(cat))
                bars.append(
                    f'<div class="dora-bar-row">'
                    f'<span class="dora-bar-lbl" title="{cat_esc}">{cat_esc}</span>'
                    f'<div class="dora-bar-track"><div class="dora-bar-fill" style="width:{pct}%"></div></div>'
                    f'<span class="dora-bar-cnt">{cnt:,}</span>'
                    f"</div>"
                )
            body = kv + (f'<div class="dora-bars">{"".join(bars)}</div>' if bars else "")

        cards.append(
            f'<div class="dora-card">'
            f'<div class="dora-card-head"><span class="dora-col-name" title="{name}">{name}</span>'
            f'<span class="dora-badge">{ctype}</span></div>{body}</div>'
        )
    return f'<div class="dora-grid">{"".join(cards)}</div>'


def render_profile_tab(report_data: dict) -> None:
    """Render profile with 1 hero KPI + 3 secondary metrics + editorial stat cards."""
    profile_data = report_data["profile"]
    rows, cols = profile_data["dataset_shape"]
    dups = profile_data.get("duplicates", 0)
    dup_pct = (dups / rows * 100) if rows > 0 else 0.0
    n_num = sum(1 for c in profile_data["column_profiles"] if c["type"] == "Numerical")
    n_cat = len(profile_data["column_profiles"]) - n_num
    mem = html.escape(str(profile_data.get("memory_usage", "—")))

    st.markdown(
        f"""
        <div class="dora-kpi-layout">
            <div class="dora-kpi-hero">
                <div class="dora-kpi-label">Rows</div>
                <div class="dora-kpi-hero-val">{rows:,}</div>
                <div class="dora-kpi-sub">{cols:,} columns · {n_num} numeric · {n_cat} categorical</div>
            </div>
            <div class="dora-kpi-secondary">
                <div class="dora-kpi-label">Columns</div>
                <div class="dora-kpi-val">{cols:,}</div>
                <div class="dora-kpi-sub">{n_num} num / {n_cat} cat</div>
            </div>
            <div class="dora-kpi-secondary">
                <div class="dora-kpi-label">Duplicates</div>
                <div class="dora-kpi-val">{dups:,}</div>
                <div class="dora-kpi-sub">{dup_pct:.1f}% of rows</div>
            </div>
            <div class="dora-kpi-secondary">
                <div class="dora-kpi-label">Memory</div>
                <div class="dora-kpi-val">{mem}</div>
                <div class="dora-kpi-sub">RAM used</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(_render_stat_cards_html(profile_data["column_profiles"]), unsafe_allow_html=True)

    if profile_data.get("missing_values_html"):
        st.subheader("Missing values")
        st.markdown(f'<div class="dora-table-wrap">{profile_data["missing_values_html"]}</div>', unsafe_allow_html=True)


def _render_chart_grid(plot_paths: list[str], charts_dir: Path, columns_per_row: int = 2) -> None:
    if not plot_paths:
        st.caption("No charts for this section.")
        return
    if columns_per_row == 1:
        for path_str in plot_paths:
            full_path = charts_dir / Path(path_str).name
            if full_path.exists():
                st.image(str(full_path), use_container_width=True)
        return
    cols = st.columns(columns_per_row)
    for i, path_str in enumerate(plot_paths):
        full_path = charts_dir / Path(path_str).name
        if full_path.exists():
            cols[i % columns_per_row].image(str(full_path), use_container_width=True)


def render_report_tabs() -> None:
    """Render the analysis results in tabs."""
    if not (st.session_state.analysis_complete and st.session_state.report_data):
        return

    charts_dir = st.session_state.output_dir / "charts"
    report_data = st.session_state.report_data

    tab_defs: list[tuple[str, str]] = []
    if "profile" in report_data:
        tab_defs.append(("Profile", "profile"))
    if "univariate_plots" in report_data:
        tab_defs.append(("Univariate", "univariate"))
    if "bivariate_plots" in report_data:
        tab_defs.append(("Bivariate", "bivariate"))
    if "multivariate_plots" in report_data:
        tab_defs.append(("Multivariate", "multivariate"))

    target = st.session_state.get("selected_target")
    diag_results = (
        check_linear_regression_assumptions(st.session_state.df, str(target))
        if target and st.session_state.df is not None
        else []
    )
    if diag_results:
        tab_defs.append(("Regression Check", "regression"))

    if not tab_defs:
        return

    tabs = st.tabs([label for label, _ in tab_defs])
    for tab, (_, key) in zip(tabs, tab_defs, strict=True):
        with tab:
            if key == "profile":
                render_profile_tab(report_data)
            elif key == "univariate":
                _render_chart_grid(report_data["univariate_plots"], charts_dir, columns_per_row=2)
            elif key == "bivariate":
                _render_chart_grid(report_data["bivariate_plots"], charts_dir, columns_per_row=2)
            elif key == "multivariate":
                _render_chart_grid(report_data["multivariate_plots"], charts_dir, columns_per_row=1)
            elif key == "regression":
                n_warn = sum(1 for item in diag_results if item.status != "Pass")
                if n_warn == 0:
                    st.success(f"`{target}` passes all 4 linear regression checks.")
                else:
                    st.warning(
                        f"`{target}` failed {n_warn} of 4 linear regression checks, "
                        "so a plain linear model may mislead you here."
                    )
                cards = []
                for item in diag_results:
                    pill_cls = "dora-pill-pass" if item.status == "Pass" else "dora-pill-warn"
                    cards.append(
                        f'<div class="dora-diag-card">'
                        f'<div class="dora-diag-head"><span>{html.escape(item.name)}</span>'
                        f'<span class="{pill_cls}">{html.escape(item.status)}</span></div>'
                        f'<div class="dora-diag-metric">{html.escape(item.metric)}</div>'
                        f'<div class="dora-diag-ev"><strong>Evidence:</strong> {html.escape(item.evidence)}</div>'
                        f'<div class="dora-diag-ev" style="color:#0f172a;margin-top:8px;">{html.escape(getattr(item, "explanation", ""))}</div>'
                        f"</div>"
                    )
                st.markdown(f'<div class="dora-diag-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def render_action_bar(config: dict[str, object] | None) -> None:
    """Execute queued sidebar run and render download button when ready."""
    if config is None:
        return

    if st.session_state.pop("run_requested", False):
        execute_analysis(config)

    zip_path = st.session_state.get("zip_path")
    if st.session_state.analysis_complete and zip_path and zip_path.exists():
        col_dl, _ = st.columns([1.6, 4.4])
        with col_dl, open(zip_path, "rb") as f:
            st.download_button(
                label="Download report (.zip)",
                data=f,
                file_name=zip_path.name,
                mime="application/zip",
                use_container_width=True,
            )


def main() -> None:
    """Main function to run the Streamlit application."""
    init_session_state()
    setup_page()
    render_ingestion()
    render_onboarding()
    render_preview()
    config = render_sidebar()
    render_action_bar(config)
    render_report_tabs()


if __name__ == "__main__":
    main()
