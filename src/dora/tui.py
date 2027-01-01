"""
Interactive full-terminal Textual TUI for configuring and launching DORA.
"""

from pathlib import Path
from typing import ClassVar

from textual import events, work
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.timer import Timer
from textual.widgets import Button, Input, Label, Select, Static, Switch

_NONE_TARGET = "__none__"
_DEFAULT_HINTS = "↑/↓ Move  ·  ←/→ Samples & Cycle target  ·  Enter Select/Run  ·  Space Toggle  ·  Ctrl+Q Quit"
_DROPDOWN_HINTS = "↑/↓ Choose option  ·  Enter Confirm  ·  Esc Close"


class DoraTUI(App):
    """A full-terminal OpenCode-inspired TUI for DORA configuration."""

    _column_load_timer: Timer | None = None
    _latest_path: str = ""
    _target_options: ClassVar[list[tuple[str, str]]] = [("None", _NONE_TARGET)]

    CSS = """
    Screen {
        background: #0b1120;
        color: #f8fafc;
    }
    #topbar {
        dock: top;
        height: 2;
        background: #0f172a;
        border-bottom: solid #1e293b;
        padding: 0 3;
        layout: horizontal;
        align: left middle;
    }
    #brand {
        width: auto;
        color: #4ecdc4;
        text-style: bold;
    }
    #brand-sub {
        width: auto;
        color: #94a3b8;
        margin-left: 2;
    }
    #status-label {
        width: 1fr;
        content-align: right middle;
        text-style: bold;
    }
    .status-success { color: #4ecdc4; }
    .status-error { color: #f87171; }
    .status-loading { color: #fbbf24; }

    #workspace {
        height: 1fr;
        overflow-y: auto;
        padding: 1 3;
        align: center top;
    }
    #form-inner {
        width: 100%;
        max-width: 96;
        height: auto;
    }
    .section-title {
        color: #64748b;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 1;
    }
    .row {
        height: auto;
        margin-bottom: 1;
        align: left middle;
    }
    .row Label {
        width: 14;
        content-align: right middle;
        margin-right: 2;
        color: #cbd5e1;
    }
    Input {
        width: 1fr;
        height: 1;
        padding: 0 1;
        background: #111827;
        color: #f8fafc;
        border: none;
    }
    Input:focus {
        background: #1e293b;
        color: #4ecdc4;
    }
    Select {
        width: 1fr;
    }
    Select > SelectCurrent {
        background: #111827;
        color: #f8fafc;
        border: none;
    }
    Select:focus > SelectCurrent {
        background: #1e293b;
        color: #4ecdc4;
    }
    .sample-row {
        height: auto;
        margin-left: 16;
        margin-bottom: 1;
    }
    .sample-btn {
        width: auto;
        min-width: 18;
        height: 1;
        margin-right: 2;
        background: #111827;
        color: #cbd5e1;
        border: none;
    }
    .sample-btn:hover, .sample-btn:focus {
        background: #1e293b;
        color: #4ecdc4;
    }
    .split-row {
        height: auto;
        margin-bottom: 1;
    }
    .split-col {
        width: 1fr;
        height: auto;
        align: left middle;
    }
    .split-col Label {
        width: 14;
        content-align: right middle;
        margin-right: 2;
        color: #cbd5e1;
    }
    .switch-grid {
        height: auto;
        margin-left: 16;
    }
    .switch-row {
        height: auto;
        margin-bottom: 0;
    }
    .switch-item {
        width: 28;
        height: auto;
        align: left middle;
    }
    .switch-item Label {
        width: 14;
        color: #e2e8f0;
        margin-left: 1;
    }
    Switch {
        background: transparent;
        border: none;
    }
    Switch:focus {
        border: tall #4ecdc4;
    }

    #footer {
        dock: bottom;
        height: 2;
        background: #0f172a;
        border-top: solid #1e293b;
        padding: 0 3;
        align: left middle;
    }
    #run_btn {
        width: 20;
        height: 1;
        background: #1a535c;
        color: #ffffff;
        text-style: bold;
        border: none;
        margin-right: 3;
    }
    #run_btn:hover, #run_btn:focus {
        background: #4ecdc4;
        color: #0b1120;
    }
    #run_btn:disabled {
        background: #1e293b;
        color: #64748b;
    }
    #keybind-bar {
        width: 1fr;
        color: #94a3b8;
        content-align: right middle;
    }
    .hidden {
        display: none;
    }
    """

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("ctrl+q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static("DORA.", id="brand")
            yield Static("Data-Oriented Report Automator", id="brand-sub")
            yield Label("No dataset loaded", id="status-label")

        with Container(id="workspace"), Vertical(id="form-inner"):
            yield Static("DATASET", classes="section-title")
            with Horizontal(classes="row"):
                yield Label("Input / URL:")
                yield Input(placeholder="Path or Kaggle URL (owner/dataset)", id="input_file")

            samples = [
                ("Insurance", Path("data/raw/insurance.csv")),
                ("Titanic", Path("data/raw/titantic.csv")),
            ]
            available = [(name, p) for name, p in samples if p.exists()]
            if available:
                with Horizontal(classes="sample-row"):
                    for name, path in available:
                        yield Button(f"Sample: {name}", id=f"sample_{path.stem}", classes="sample-btn")

            with Container(id="further-steps", classes="hidden"):
                yield Static("CONFIGURATION", classes="section-title")
                with Horizontal(classes="row"):
                    yield Label("Target:")
                    yield Select([("None", _NONE_TARGET)], value=_NONE_TARGET, allow_blank=False, id="target_variable")
                with Horizontal(classes="split-row"):
                    with Horizontal(classes="split-col"):
                        yield Label("Output dir:")
                        yield Input(value="output", id="output_dir")
                    with Horizontal(classes="split-col"):
                        yield Label("Title:")
                        yield Input(value="EDA Report", id="report_title")

                yield Static("SECTIONS", classes="section-title")
                with Vertical(classes="switch-grid"):
                    with Horizontal(classes="switch-row"):
                        with Horizontal(classes="switch-item"):
                            yield Switch(value=True, id="step_profile")
                            yield Label("Profile")
                        with Horizontal(classes="switch-item"):
                            yield Switch(value=True, id="step_univariate")
                            yield Label("Univariate")
                    with Horizontal(classes="switch-row"):
                        with Horizontal(classes="switch-item"):
                            yield Switch(value=True, id="step_bivariate")
                            yield Label("Bivariate")
                        with Horizontal(classes="switch-item"):
                            yield Switch(value=True, id="step_multivariate")
                            yield Label("Multivariate")

        with Horizontal(id="footer"):
            yield Button("Run Analysis", id="run_btn", disabled=True)
            yield Static(_DEFAULT_HINTS, id="keybind-bar")

    def _visible_focus_order(self) -> list[str]:
        order = ["input_file"]
        for sid in ("sample_insurance", "sample_titantic"):
            if self.query(f"#{sid}"):
                order.append(sid)
        if not self.query_one("#further-steps").has_class("hidden"):
            order.extend(
                [
                    "target_variable",
                    "output_dir",
                    "report_title",
                    "step_profile",
                    "step_univariate",
                    "step_bivariate",
                    "step_multivariate",
                    "run_btn",
                ]
            )
        return order

    def _move_focus_row(self, delta: int) -> None:
        focused = self.focused
        fid = focused.id if focused else None
        order = self._visible_focus_order()
        if fid not in order:
            self.query_one(f"#{order[0]}").focus()
            return
        idx = order.index(fid)
        if fid in ("sample_insurance", "sample_titantic"):
            next_idx = (order.index("target_variable") if "target_variable" in order else 0) if delta > 0 else 0
        elif fid in ("output_dir", "report_title"):
            next_idx = order.index("step_profile" if fid == "output_dir" else "step_univariate") if delta > 0 else order.index("target_variable")
        elif fid in ("step_profile", "step_univariate"):
            next_idx = order.index("step_bivariate" if fid == "step_profile" else "step_multivariate") if delta > 0 else order.index("output_dir" if fid == "step_profile" else "report_title")
        elif fid in ("step_bivariate", "step_multivariate"):
            next_idx = order.index("run_btn") if delta > 0 else order.index("step_profile" if fid == "step_bivariate" else "step_univariate")
        else:
            next_idx = (idx + delta) % len(order)
        self.query_one(f"#{order[next_idx]}").focus()

    def _cycle_target(self, delta: int) -> None:
        sel = self.query_one("#target_variable", Select)
        if not self._target_options:
            return
        vals = [v for _, v in self._target_options]
        cur = sel.value if sel.value in vals else vals[0]
        sel.value = vals[(vals.index(cur) + delta) % len(vals)]

    def on_key(self, event: events.Key) -> None:
        """Trap-free Up/Down row navigation and Left/Right horizontal cycling."""
        focused = self.focused
        fid = focused.id if focused else None
        hint = self.query_one("#keybind-bar", Static)

        if isinstance(focused, Select) and focused.expanded:
            hint.update(_DROPDOWN_HINTS)
            if event.key == "escape":
                focused.expanded = False
                hint.update(_DEFAULT_HINTS)
                event.stop()
            return

        hint.update(_DEFAULT_HINTS)

        if event.key == "up":
            self._move_focus_row(-1)
            event.stop()
            event.prevent_default()
        elif event.key == "down":
            self._move_focus_row(1)
            event.stop()
            event.prevent_default()
        elif event.key in ("left", "right"):
            delta = -1 if event.key == "left" else 1
            if fid in ("sample_insurance", "sample_titantic") and self.query("#sample_insurance") and self.query("#sample_titantic"):
                other = "sample_titantic" if fid == "sample_insurance" else "sample_insurance"
                self.query_one(f"#{other}").focus()
                event.stop()
            elif fid == "target_variable":
                self._cycle_target(delta)
                event.stop()
            elif fid in ("output_dir", "report_title"):
                self.query_one("#report_title" if fid == "output_dir" else "#output_dir").focus()
                event.stop()
            elif fid in ("step_profile", "step_univariate"):
                self.query_one("#step_univariate" if fid == "step_profile" else "#step_profile").focus()
                event.stop()
            elif fid in ("step_bivariate", "step_multivariate"):
                self.query_one("#step_multivariate" if fid == "step_bivariate" else "#step_bivariate").focus()
                event.stop()

    def _submit(self) -> None:
        if self.query_one("#further-steps").has_class("hidden"):
            return

        input_file = self.query_one("#input_file", Input).value.strip()
        if not input_file:
            self.notify("Input/URL is required to run DORA!", severity="error")
            return

        output_dir = self.query_one("#output_dir", Input).value.strip() or "output"
        report_title = self.query_one("#report_title", Input).value.strip() or "EDA Report"
        target_val = self.query_one("#target_variable", Select).value
        target_variable = None if target_val in (None, Select.BLANK, _NONE_TARGET) else str(target_val)

        self.exit(
            {
                "input_file": input_file,
                "output_dir": output_dir,
                "report_title": report_title,
                "target_variable": target_variable,
                "profile_enabled": self.query_one("#step_profile", Switch).value,
                "univariate_enabled": self.query_one("#step_univariate", Switch).value,
                "bivariate_enabled": self.query_one("#step_bivariate", Switch).value,
                "multivariate_enabled": self.query_one("#step_multivariate", Switch).value,
            }
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle Run button or quick sample button presses."""
        if event.button.id == "run_btn":
            self._submit()
        elif event.button.id in ("sample_insurance", "sample_titantic"):
            sample_path = "data/raw/insurance.csv" if event.button.id == "sample_insurance" else "data/raw/titantic.csv"
            self._latest_path = sample_path
            if self._column_load_timer is not None:
                self._column_load_timer.stop()
            inp = self.query_one("#input_file", Input)
            with inp.prevent(Input.Changed):
                inp.value = sample_path
            self.load_columns(sample_path)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Submit form on Enter inside any input."""
        self._submit()

    @work(thread=True)
    def load_columns(self, path: str) -> None:
        import logging

        import pandas as pd

        from dora.kaggle import download_files, extract_dataset_id, is_kaggle_url
        from dora.target_suggester import suggest_targets

        def set_status(text: str, status_class: str) -> None:
            if self._latest_path != path:
                return
            lbl = self.query_one("#status-label", Label)
            lbl.update(text)
            lbl.remove_class("status-success", "status-error", "status-loading")
            lbl.add_class(status_class)

        def reveal_steps(cols: list[str], n_rows: int, suggested: str | None, reason: str) -> None:
            if self._latest_path != path:
                return
            self.query_one("#further-steps").remove_class("hidden")
            self.query_one("#run_btn", Button).disabled = False
            target_select = self.query_one("#target_variable", Select)
            options = [("None", _NONE_TARGET)] + [(str(c), str(c)) for c in cols]
            self._target_options = options
            target_select.set_options(options)
            target_select.value = suggested if suggested in cols else _NONE_TARGET

            msg = f"✓ {n_rows:,} × {len(cols)}"
            if suggested:
                msg += f" · Target: {suggested}"
            set_status(msg, "status-success")

        def hide_steps(error_msg: str) -> None:
            if self._latest_path != path:
                return
            self.query_one("#further-steps").add_class("hidden")
            self.query_one("#run_btn", Button).disabled = True
            set_status(f"✗ {error_msg}", "status-error")

        try:
            self.call_from_thread(set_status, "⧗ Loading...", "status-loading")

            if is_kaggle_url(path):
                dataset_id = extract_dataset_id(path)
                files = download_files(dataset_id)
                if not files:
                    self.call_from_thread(hide_steps, "Kaggle download failed")
                    return
                file_path = Path(files[0])
            else:
                file_path = Path(path)
                if not file_path.exists() or not file_path.is_file():
                    self.call_from_thread(hide_steps, "File not found")
                    return

            suffix = file_path.suffix.lower()
            if suffix == ".csv":
                df_sample = pd.read_csv(file_path, nrows=2500)
            elif suffix == ".parquet":
                df_sample = pd.read_parquet(file_path).iloc[:2500]
            elif suffix == ".xlsx":
                df_sample = pd.read_excel(file_path, nrows=2500)
            elif suffix == ".json":
                df_sample = pd.read_json(file_path).iloc[:2500]
            else:
                self.call_from_thread(hide_steps, "Unsupported format")
                return

            cols = df_sample.columns.tolist()
            cands = suggest_targets(df_sample, top_k=1)
            suggested = cands[0].column if cands else None
            reason = cands[0].reason if cands else ""
            self.call_from_thread(reveal_steps, cols, len(df_sample), suggested, reason)

        except (OSError, ValueError, RuntimeError) as e:
            logging.getLogger(__name__).debug("Failed to load columns: %s", e)
            self.call_from_thread(hide_steps, "Error reading file")

    def on_input_changed(self, event: Input.Changed) -> None:
        """Debounce input changes and load columns + target suggestion in background."""
        if event.input.id == "input_file":
            path = event.value.strip()
            self._latest_path = path

            if self._column_load_timer is not None:
                self._column_load_timer.stop()

            if path:
                self._column_load_timer = self.set_timer(0.4, lambda: self.load_columns(path))
            else:
                self.query_one("#further-steps").add_class("hidden")
                self.query_one("#run_btn", Button).disabled = True
                lbl = self.query_one("#status-label", Label)
                lbl.update("No dataset loaded")
                lbl.remove_class("status-success", "status-error", "status-loading")
                self.query_one("#keybind-bar", Static).update(_DEFAULT_HINTS)
