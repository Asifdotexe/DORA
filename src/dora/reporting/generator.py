"""
This module would be responsible to put together a HTML report
"""

import datetime
import logging
import os
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

logger = logging.getLogger(__name__)


def create_report(report_data: dict[str, Any], output_dir: str | Path) -> None:
    """
    Generates an HTML report from the analysis using the Jinja2 templates

    :param report_data: The report data that needs to be added to the report
    :param output_dir: Path to the location we want to save the report to
    """
    template_dir = os.path.join(os.path.dirname(__file__), "templates")

    # autoescape=True provides defense-in-depth against untrusted column/category names.
    env = Environment(loader=FileSystemLoader(template_dir), autoescape=True)
    template = env.get_template("report_template.html")

    report_data["generation_time"] = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S")

    html_content = template.render(report_data)

    report_path = os.path.join(output_dir, "eda_report.html")

    try:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html_content)
    # Handling potential IOErrors (permission, disk full etc.) to provide the user with more specific errors
    except OSError as e:
        logger.error("Failed to write report to %s: %s", report_path, e)
        raise
