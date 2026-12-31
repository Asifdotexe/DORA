"""
This module defines and applies a consistent, modern visual style for all plots.

The design principles are inspired by "Storytelling with Data" by Cole Nussbaumer Knaflic,
focusing on clarity, de-cluttering, and strategic use of color.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

# To ensure our charts are clean and professional, we define a specific color palette.
# We use a strong primary color to draw attention and shades of gray for context.
PRIMARY_BLUE = "#1a535c"  # The deep teal from the 'DORA' text
ACCENT_AQUA = "#4ecdc4"  # The light aqua from the 'O' pie chart
ACCENT_NAVY = "#003f5c"  # A darker blue for contrast
BACKGROUND_COLOR = "#f8f9fa"  # A very light gray for a soft, clean look
TEXT_COLOR = "#343a40"  # A dark gray for readable text
GRAY_COLOR = "#adb5bd"  # A light gray for non-critical elements like grid lines
GRID_COLOR = "#dee2e6"


def apply_custom_styling() -> None:
    """
    Applies a clean, modern style to matplotlib and seaborn plots.
    This function acts as a single source of truth for all visual styling.
    """
    sns.set_style(
        "whitegrid",
        {
            "axes.facecolor": BACKGROUND_COLOR,
            "figure.facecolor": BACKGROUND_COLOR,
            "grid.color": GRID_COLOR,
            "text.color": TEXT_COLOR,
            "axes.labelcolor": TEXT_COLOR,
            "xtick.color": TEXT_COLOR,
            "ytick.color": TEXT_COLOR,
        },
    )

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Lato", "Arial", "sans-serif"],
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": True,
            "axes.edgecolor": GRAY_COLOR,
            "axes.titlepad": 25,
            "axes.labelpad": 15,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "xtick.major.pad": 10,
            "ytick.major.pad": 10,
            "figure.titlesize": "large",
            "figure.titleweight": "bold",
            "axes.titlesize": "large",
            "axes.labelsize": "medium",
        }
    )


def create_styled_figure(figsize: tuple[float, float] = (10, 6)) -> tuple[Figure, Axes]:
    """Create a thread-safe Matplotlib Figure and Axes with DORA styling (no global pyplot state)."""
    fig = Figure(figsize=figsize, facecolor=BACKGROUND_COLOR)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    style_axes(ax)
    return fig, ax


def style_axes(ax: Axes) -> None:
    """Apply DORA's minimalist styling directly to an Axes instance."""
    ax.set_facecolor(BACKGROUND_COLOR)
    ax.grid(True, color=GRID_COLOR, linestyle="-", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color(GRAY_COLOR)
    ax.tick_params(axis="both", which="both", length=0, pad=8, colors=TEXT_COLOR)
    ax.xaxis.label.set_color(TEXT_COLOR)
    ax.yaxis.label.set_color(TEXT_COLOR)
    ax.title.set_color(TEXT_COLOR)


def save_figure(fig: Figure, path: Path, dpi: int = 100) -> None:
    """Layout and save a Figure to disk without touching pyplot's global state."""
    fig.tight_layout()
    fig.savefig(path, dpi=dpi, facecolor=fig.get_facecolor())
