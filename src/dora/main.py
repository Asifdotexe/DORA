"""
Application entrypoint for DORA (Data-Oriented Report Automator).

Supports:
1. File Mode: `dora --config config.yaml`
2. Interactive TUI Mode: `dora`
"""

import argparse
import cProfile
import io
import logging
import pstats
from importlib import metadata
from pathlib import Path

import pandas as pd
import yaml
from rich import print as rprint
from rich.prompt import Confirm

from dora.analyzer import run_analysis
from dora.config_loader import load_config
from dora.data_loader import read_data
from dora.kaggle import download_dataset, extract_dataset_id, is_kaggle_url
from dora.schema import Config

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def get_version_string() -> str:
    """Return the installed dora-eda version string."""
    return f"DORA v{metadata.version('dora-eda')}"


def handle_kaggle_download(dataset_id: str) -> Path:
    """Download a Kaggle dataset and return its selected file path."""
    rprint(f"[cyan]Downloading dataset {dataset_id}...[/cyan]")
    try:
        file_path = download_dataset(dataset_id)
        rprint(f"[green]Download complete. Using file {file_path.name}[/green]")
        return file_path
    except (ValueError, RuntimeError) as e:
        rprint(f"[bold red]{e}[/bold red]")
        raise SystemExit(1) from e
    except OSError as e:
        rprint(f"[bold red]An unexpected error occurred during download: {e}[/bold red]")
        raise SystemExit(1) from e


def create_config_interactively() -> tuple[pd.DataFrame, Config]:
    """Launch the full-terminal Textual TUI to build the config, then load the dataset."""
    from dora.tui import DoraTUI

    tui = DoraTUI()
    result = tui.run()

    if not result:
        rprint("\n[bold cyan]Thanks for using DORA![/bold cyan]")
        rprint("If it helped, please drop a star on GitHub: https://github.com/Asifdotexe/DORA")
        raise SystemExit(0)

    input_str = result["input_file"]
    if is_kaggle_url(input_str):
        dataset_id = extract_dataset_id(input_str)
        input_file = handle_kaggle_download(dataset_id)
    else:
        input_file = Path(input_str)

    if not input_file.exists() or not input_file.is_file():
        rprint("[bold red]File not found. Please provide a valid path.[/bold red]")
        raise SystemExit(1)

    try:
        df = read_data(input_file)
    except (ValueError, OSError, RuntimeError) as e:
        rprint(f"[bold red]Error reading file: {e}[/bold red]")
        raise SystemExit(1) from e

    target_variable = result["target_variable"]
    if target_variable and target_variable not in df.columns:
        rprint(f"[yellow]Warning: Column '{target_variable}' not found. Proceeding without a target.[/yellow]")
        target_variable = None

    config = Config(
        input_file=input_file,
        output_dir=Path(result["output_dir"]),
        report_title=result["report_title"],
        target_variable=target_variable,
        profile_enabled=result["profile_enabled"],
        univariate_enabled=result["univariate_enabled"],
        bivariate_enabled=result["bivariate_enabled"],
        multivariate_enabled=result["multivariate_enabled"],
    )
    return df, config


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="dora", description="DORA: The Data-Oriented Report Automator")
    parser.add_argument(
        "--config",
        "-c",
        dest="config_path",
        type=Path,
        default=None,
        help="Path to a configuration YAML file. If omitted, starts interactive TUI mode.",
    )
    parser.add_argument(
        "--profile",
        action="store_true",
        help="Enable performance profiling and print the results.",
    )
    parser.add_argument(
        "--version",
        "-v",
        action="store_true",
        help="Show the application version and exit.",
    )
    return parser


def run(config_path: Path | None = None, profile: bool = False) -> None:
    """Execute the automated EDA pipeline from a config file or the interactive TUI."""
    profiler = None
    if profile:
        profiler = cProfile.Profile()
        profiler.enable()

    try:
        if config_path is not None:
            logger.info("Running in File Mode.")
            if not config_path.exists():
                rprint(f"[bold red]Error: Config file not found at {config_path}[/bold red]")
                raise SystemExit(1)

            logger.info("Loading configuration from: %s", config_path)
            config = load_config(config_path)

            if not config.input_file.exists():
                raise FileNotFoundError(f"Input file not found: {config.input_file}")

            logger.info("Loading data from: %s", config.input_file)
            df = read_data(config.input_file)
        else:
            df, config = create_config_interactively()
            if Confirm.ask("\nSave this configuration to 'config.yaml' for future use?", default=False):
                with open("config.yaml", "w", encoding="utf-8") as f:
                    yaml.dump(config.model_dump(mode="json"), f, sort_keys=False)
                rprint("[green]Configuration saved to 'config.yaml'.[/green]")

        logger.info("Starting analysis pipeline...")
        run_analysis(df, config)
        logger.info("Analysis complete. Report saved in: %s", config.output_dir)
        rprint(
            "\n[dim]Running in TUI mode. To run the web GUI locally: "
            'pip install "dora-eda\\[gui]" && streamlit run app.py[/dim]'
        )
        rprint("[cyan]Enjoying DORA? Drop a star on GitHub: https://github.com/Asifdotexe/DORA[/cyan]")
    except SystemExit:
        raise
    except FileNotFoundError as e:
        logger.error("Error: Input file not found. %s", e)
        raise SystemExit(1) from e
    except (ValueError, OSError, RuntimeError) as e:
        logger.exception("An unexpected error occurred")
        raise SystemExit(1) from e
    finally:
        if profiler:
            profiler.disable()
            rprint("\n[bold magenta] --- Performance Profile --- [/bold magenta]")
            s = io.StringIO()
            ps = pstats.Stats(profiler, stream=s).sort_stats("cumulative")
            ps.print_stats(30)
            rprint(s.getvalue())

            profile_output_file = "dora_profile.prof"
            profiler.dump_stats(profile_output_file)
            rprint(f"[green]Full profiling stats saved to '{profile_output_file}'.[/green]")


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint."""
    args = build_parser().parse_args(argv)
    if args.version:
        rprint(get_version_string())
        raise SystemExit(0)
    run(config_path=args.config_path, profile=args.profile)


if __name__ == "__main__":
    main()
