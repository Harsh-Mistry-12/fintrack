"""
ChartWidget — PySide6 Matplotlib QtAgg Canvas wrapper.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget, QVBoxLayout
import matplotlib
matplotlib.use("QtAgg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np

from ui.styles.theme import COLORS, MPL_RC, DONUT_PALETTE

plt.rcParams.update(MPL_RC)


class ChartWidget(QWidget):
    def __init__(self, fig_width: float = 5, fig_height: float = 3.2, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            f"QWidget {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        self.fig = Figure(figsize=(fig_width, fig_height), tight_layout=True)
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setStyleSheet("border: none; background: transparent;")
        layout.addWidget(self.canvas)

    def _new_ax(self):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_facecolor(COLORS["BG_CARD"])
        for spine in ax.spines.values():
            spine.set_visible(False)
        return ax

    def _fmt_currency(self, val, _pos=None) -> str:
        if val >= 1_000_000: return f"₹{val/1_000_000:.1f}M"
        if val >= 1_000:     return f"₹{val/1_000:.0f}K"
        return f"₹{val:.0f}"

    def _no_data(self, ax, message: str = "No data"):
        ax.text(0.5, 0.5, message, ha="center", va="center", color=COLORS["TEXT_MUTED"], fontsize=11, transform=ax.transAxes)
        self.canvas.draw()

    def plot_grouped_bar(self, labels: list[str], datasets: list[tuple[str, str, list[float]]], title: str = ""):
        ax = self._new_ax()
        if not labels or not datasets:
            self._no_data(ax)
            return

        n_groups = len(labels)
        n_bars   = len(datasets)
        bar_w    = 0.7 / n_bars
        x        = np.arange(n_groups)

        for i, (name, color, values) in enumerate(datasets):
            offset = (i - n_bars / 2 + 0.5) * bar_w
            ax.bar(x + offset, values, bar_w, label=name, color=color, alpha=0.9, zorder=3, linewidth=0)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8, color=COLORS["TEXT_SECONDARY"])
        ax.yaxis.set_major_formatter(plt.FuncFormatter(self._fmt_currency))
        ax.tick_params(colors=COLORS["TEXT_SECONDARY"], labelsize=8)
        ax.set_title(title, color=COLORS["TEXT_PRIMARY"], fontsize=10, pad=6, fontweight="bold")
        ax.legend(fontsize=8, framealpha=0.85)
        ax.grid(axis="y", alpha=0.15, color=COLORS["TEXT_SECONDARY"], zorder=0)
        ax.set_axisbelow(True)
        self.canvas.draw()

    def plot_donut(self, labels: list[str], values: list[float], title: str = "", colors: list[str] | None = None):
        ax = self._new_ax()
        if not values or sum(values) == 0:
            self._no_data(ax)
            return

        palette = (colors or DONUT_PALETTE)[: len(values)]
        wedges, _, autotexts = ax.pie(
            values, labels=None, colors=palette, autopct="%1.1f%%",
            startangle=90, pctdistance=0.75,
            wedgeprops=dict(width=0.5, edgecolor=COLORS["BG_CARD"], linewidth=2),
        )
        for at in autotexts:
            at.set_color(COLORS["TEXT_PRIMARY"])
            at.set_fontsize=8

        ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(0.95, 0.5), fontsize=8, framealpha=0.85)
        ax.set_title(title, color=COLORS["TEXT_PRIMARY"], fontsize=10, pad=6, fontweight="bold")
        self.canvas.draw()

    def plot_horizontal_bar(self, labels: list[str], values: list[float], title: str = "", colors: list[str] | None = None):
        ax = self._new_ax()
        if not labels or not values:
            self._no_data(ax)
            return

        palette = (colors or DONUT_PALETTE)[: len(labels)]
        y_pos   = list(range(len(labels)))

        ax.barh(y_pos, values, color=palette, alpha=0.9, zorder=3, linewidth=0)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=8, color=COLORS["TEXT_SECONDARY"])
        ax.xaxis.set_major_formatter(plt.FuncFormatter(self._fmt_currency))
        ax.tick_params(axis="x", colors=COLORS["TEXT_SECONDARY"], labelsize=8)
        ax.set_title(title, color=COLORS["TEXT_PRIMARY"], fontsize=10, pad=6, fontweight="bold")
        ax.grid(axis="x", alpha=0.15, color=COLORS["TEXT_SECONDARY"], zorder=0)
        ax.set_axisbelow(True)
        self.canvas.draw()

    def plot_line(self, x_labels: list[str], datasets: list[tuple[str, str, list[float]]], title: str = ""):
        ax = self._new_ax()
        if not x_labels or not datasets:
            self._no_data(ax)
            return

        x = list(range(len(x_labels)))
        for name, color, values in datasets:
            ax.plot(x, values, label=name, color=color, linewidth=2, marker="o", markersize=4, zorder=3)
            ax.fill_between(x, values, alpha=0.08, color=color)

        ax.set_xticks(x)
        ax.set_xticklabels(x_labels, fontsize=8, color=COLORS["TEXT_SECONDARY"], rotation=30, ha="right")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(self._fmt_currency))
        ax.tick_params(colors=COLORS["TEXT_SECONDARY"], labelsize=8)
        ax.set_title(title, color=COLORS["TEXT_PRIMARY"], fontsize=10, pad=6, fontweight="bold")
        ax.legend(fontsize=8, framealpha=0.85)
        ax.grid(alpha=0.12, color=COLORS["TEXT_SECONDARY"])
        self.canvas.draw()
