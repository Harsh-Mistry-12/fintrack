"""
ReportsView — PySide6 modern reports analytics view.
"""

from __future__ import annotations

from datetime import date, timedelta
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea, QFrame
)

import services.transaction_service as txn_svc
from ui.widgets.chart_widget import ChartWidget
from ui.styles.theme import COLORS, DONUT_PALETTE, TYPE_META


class _ReportStatCard(QFrame):
    def __init__(self, title: str, color: str, currency: str = "₹", parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 10px; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 12, 8)
        layout.setSpacing(8)

        stripe = QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(f"background-color: {color}; border-radius: 2px;")
        layout.addWidget(stripe)

        col = QVBoxLayout()
        col.setSpacing(2)

        lbl = QLabel(title)
        lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        col.addWidget(lbl)

        self._val = QLabel(f"{currency}0.00")
        self._val.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self._val.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        col.addWidget(self._val)

        layout.addLayout(col)

    def set_value(self, amount: float, currency: str = "₹"):
        self._val.setText(f"{currency}{amount:,.2f}")


class ReportsView(QWidget):
    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._start_date = date.today() - timedelta(days=30)
        self._end_date = date.today()
        self.setObjectName("ReportsView")

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        title = QLabel("Reports & Analytics")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(title)

        # Presets Bar
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)

        presets = ["1W", "1M", "3M", "6M", "1Y"]
        self._preset_btns = {}
        for p in presets:
            btn = QPushButton(p)
            btn.setFixedSize(54, 32)
            btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
            btn.clicked.connect(lambda _, pr=p: self._set_preset(pr))
            self._preset_btns[p] = btn
            preset_row.addWidget(btn)

        preset_row.addStretch()
        layout.addLayout(preset_row)

        # ── 1. CARDS FIRST ───────────────────────────────────────────────────
        sec1 = QLabel("Performance Summary")
        sec1.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec1.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec1)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)

        self._c_sum  = _ReportStatCard("Monthly Summary", COLORS["ACCENT"], self._currency)
        self._c_exp  = _ReportStatCard("Expenses", COLORS["COLOR_EXPENSE"], self._currency)
        self._c_sav  = _ReportStatCard("Savings", COLORS["COLOR_SAVING"], self._currency)
        self._c_inv  = _ReportStatCard("Investments", COLORS["COLOR_INVESTMENT"], self._currency)
        self._c_don  = _ReportStatCard("Donations", COLORS["COLOR_DONATION"], self._currency)

        cards_row.addWidget(self._c_sum)
        cards_row.addWidget(self._c_exp)
        cards_row.addWidget(self._c_sav)
        cards_row.addWidget(self._c_inv)
        cards_row.addWidget(self._c_don)
        layout.addLayout(cards_row)

        # ── 2. CHARTS ────────────────────────────────────────────────────────
        sec2 = QLabel("Visual Analytics")
        sec2.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec2.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec2)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)

        self._chart_pie  = ChartWidget(fig_width=3.6, fig_height=2.8)
        self._chart_line = ChartWidget(fig_width=3.6, fig_height=2.8)
        self._chart_bar  = ChartWidget(fig_width=3.6, fig_height=2.8)

        charts_row.addWidget(self._chart_pie)
        charts_row.addWidget(self._chart_line)
        charts_row.addWidget(self._chart_bar)
        layout.addLayout(charts_row)

        # ── 3. DETAILED ANALYTICS TABLE ──────────────────────────────────────
        sec3 = QLabel("Detailed Category Analytics")
        sec3.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec3.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec3)

        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["Category Name", "Total Amount", "% of Total Expense"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
        self._table.setColumnWidth(1, 160)
        self._table.setColumnWidth(2, 160)
        self._table.setFixedHeight(220)
        layout.addWidget(self._table)

        scroll.setWidget(container)
        root.addWidget(scroll)

    def _set_preset(self, preset: str):
        today = date.today()
        days_map = {"1W": 7, "1M": 30, "3M": 90, "6M": 183, "1Y": 365}
        days = days_map.get(preset, 30)

        self._start_date = today - timedelta(days=days)
        self._end_date = today

        for p, btn in self._preset_btns.items():
            if p == preset:
                btn.setStyleSheet(f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px;")
            else:
                btn.setStyleSheet(f"background-color: {COLORS['BG_CARD']}; color: {COLORS['TEXT_SECONDARY']}; border-radius: 6px;")

        self._load_charts()

    def _load_charts(self):
        s, e = self._start_date, self._end_date
        summary = txn_svc.get_range_summary(s, e)

        self._c_sum.set_value(summary["income"], self._currency)
        self._c_exp.set_value(summary["expense"], self._currency)
        self._c_sav.set_value(summary["saving"], self._currency)
        self._c_inv.set_value(summary["investment"], self._currency)
        self._c_don.set_value(summary["donation"], self._currency)

        cat_data = txn_svc.get_range_category_breakdown(s, e)
        self._chart_pie.plot_donut([c["name"] for c in cat_data], [c["amount"] for c in cat_data], title="Category Spending")

        trend = txn_svc.get_savings_investment_trend(n_months=6)
        self._chart_line.plot_line(
            trend["labels"],
            [("Savings", COLORS["COLOR_SAVING"], trend["saving"]), ("Investments", COLORS["COLOR_INVESTMENT"], trend["investment"])],
            title="Monthly Growth",
        )

        mom_data = txn_svc.get_range_trend_data(s, e)
        self._chart_bar.plot_grouped_bar(
            mom_data["labels"],
            [("Income", COLORS["COLOR_INCOME"], mom_data["income"]), ("Expenses", COLORS["COLOR_EXPENSE"], mom_data["expense"])],
            title="Income vs Expense",
        )

        self._table.setRowCount(0)
        for c in cat_data:
            row = self._table.rowCount()
            self._table.insertRow(row)

            i0 = QTableWidgetItem(c["name"])
            i1 = QTableWidgetItem(f"{self._currency}{c['amount']:,.2f}")
            i2 = QTableWidgetItem(f"{c['pct']}%")

            i1.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            i2.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self._table.setItem(row, 0, i0)
            self._table.setItem(row, 1, i1)
            self._table.setItem(row, 2, i2)

    def load_data(self, *args):
        self._set_preset("1M")
