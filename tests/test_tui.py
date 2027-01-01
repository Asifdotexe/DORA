"""Headless Textual tests for DoraTUI."""

import asyncio
from pathlib import Path

from textual.widgets import Select

from dora.tui import DoraTUI


async def _run_tui_sample_and_nav_flow():
    app = DoraTUI()
    async with app.run_test(size=(80, 24)) as pilot:
        # Left/Right navigates between sample buttons
        app.query_one("#sample_insurance").focus()
        await pilot.pause(0.05)
        await pilot.press("right")
        assert app.focused and app.focused.id == "sample_titantic"
        await pilot.press("left")
        assert app.focused and app.focused.id == "sample_insurance"

        await pilot.click("#sample_insurance")
        for _ in range(25):
            await pilot.pause(0.1)
            if not app.query_one("#further-steps").has_class("hidden"):
                break

        assert not app.query_one("#further-steps").has_class("hidden")
        assert app.query_one("#target_variable", Select).value == "charges"

        # Up/Down must never get trapped on collapsed Select
        app.query_one("#target_variable").focus()
        await pilot.pause(0.05)
        await pilot.press("down")
        assert app.focused and app.focused.id == "output_dir"
        await pilot.press("up")
        assert app.focused and app.focused.id == "target_variable"

        # Left/Right cycles target options directly, then cycle back to charges
        await pilot.press("right")
        await pilot.pause(0.05)
        assert app.query_one("#target_variable", Select).value != "charges"
        await pilot.press("left")
        await pilot.pause(0.05)
        assert app.query_one("#target_variable", Select).value == "charges"

        await pilot.click("#run_btn")
        await pilot.pause(0.1)

    return app.return_value


def test_tui_sample_loads_suggests_target_and_navigates():
    assert Path("data/raw/insurance.csv").exists()
    result = asyncio.run(_run_tui_sample_and_nav_flow())
    assert result is not None
    assert result["input_file"] == "data/raw/insurance.csv"
    assert result["target_variable"] == "charges"
    assert result["profile_enabled"] is True
    assert result["univariate_enabled"] is True
    assert result["bivariate_enabled"] is True
    assert result["multivariate_enabled"] is True
