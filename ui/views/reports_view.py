"""
ReportsView — PySide6 modern, animated, interactive reports analytics dashboard.
Features count-up cards, glassmorphism UI, animated native charts, and a sortable,
expandable category tree view with 2-way cross-highlighting.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from PySide6.QtCore import Qt, Signal, Property, QVariantAnimation, QEasingCurve, QModelIndex, QItemSelectionModel
from PySide6.QtGui import QFont, QColor, QStandardItemModel, QStandardItem
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTreeView, QHeaderView, QScrollArea, QFrame, QAbstractItemView
)

import services.transaction_service as txn_svc
from ui.widgets.animated_charts import AnimatedDonutChart, AnimatedLineChart, AnimatedBarChart
from ui.styles.theme import COLORS, ANIMATION_DURATIONS


# ─────────────────────────────────────────────────────────────────────────────
# Animated Count-Up Glass Stat Card
# ─────────────────────────────────────────────────────────────────────────────

class ReportStatCard(QFrame):
    clicked = Signal(str)

    def __init__(self, title: str, color: str, currency: str = "₹", txn_type: str = "expense", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._txn_type = txn_type
        self._current_val: float = 0.0

        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("ReportStatCard")
        self.setFixedHeight(74)
        self.setStyleSheet(
            f"QFrame#ReportStatCard {{"
            f"  background-color: rgba(22, 30, 46, 0.85);"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 12px;"
            f"}}"
            f"QFrame#ReportStatCard:hover {{"
            f"  background-color: rgba(30, 42, 64, 0.95);"
            f"  border: 1px solid {color};"
            f"}}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 14, 10)
        layout.setSpacing(10)

        # Left color stripe indicator
        stripe = QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(f"background-color: {color}; border-radius: 2px;")
        layout.addWidget(stripe)

        col = QVBoxLayout()
        col.setSpacing(2)

        lbl = QLabel(title)
        lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; background: transparent;")
        col.addWidget(lbl)

        self._val_lbl = QLabel(f"{currency}0.00")
        self._val_lbl.setFont(QFont("Segoe UI", 15, QFont.Bold))
        self._val_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']}; background: transparent;")
        col.addWidget(self._val_lbl)

        layout.addLayout(col)

        # Count-Up Animation
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(ANIMATION_DURATIONS["SLOW"])
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_count_tick)

    def set_value(self, target_val: float):
        start_val = self._current_val
        self._anim.stop()
        self._anim.setStartValue(start_val)
        self._anim.setEndValue(target_val)
        self._anim.start()

    def _on_count_tick(self, val):
        self._current_val = float(val)
        self._val_lbl.setText(f"{self._currency}{self._current_val:,.2f}")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._txn_type:
            self.clicked.emit(self._txn_type)
        super().mousePressEvent(event)


# ─────────────────────────────────────────────────────────────────────────────
# ReportsView Main Dashboard
# ─────────────────────────────────────────────────────────────────────────────

class ReportsView(QWidget):
    navigate_transactions = Signal(str)

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        today = date.today()
        self._start_date = today - timedelta(days=30)
        last_day = calendar.monthrange(today.year, today.month)[1]
        self._end_date = date(today.year, today.month, last_day)
        self._active_preset = "1M"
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
        layout.setSpacing(18)

        # Title Row
        title_row = QHBoxLayout()
        title = QLabel("Reports & Analytics")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        title_row.addWidget(title)

        title_row.addStretch()

        # Time-range Preset Toggle Bar
        presets_bar = QFrame()
        presets_bar.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        pb_layout = QHBoxLayout(presets_bar)
        pb_layout.setContentsMargins(4, 4, 4, 4)
        pb_layout.setSpacing(4)

        presets = ["1W", "1M", "3M", "6M", "1Y"]
        self._preset_btns = {}
        for p in presets:
            btn = QPushButton(p)
            btn.setFixedSize(48, 28)
            btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, pr=p: self._set_preset(pr))
            self._preset_btns[p] = btn
            pb_layout.addWidget(btn)

        title_row.addWidget(presets_bar)
        layout.addLayout(title_row)

        # ── 1. PERFORMANCE SUMMARY CARDS ─────────────────────────────────────
        sec1 = QLabel("Performance Summary")
        sec1.setFont(QFont("Segoe UI", 13, QFont.Bold))
        sec1.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec1)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        self._c_sum = ReportStatCard("Monthly Income", COLORS["COLOR_INCOME"], self._currency, txn_type="income")
        self._c_exp = ReportStatCard("Expenses", COLORS["COLOR_EXPENSE"], self._currency, txn_type="expense")
        self._c_sav = ReportStatCard("Savings", COLORS["COLOR_SAVING"], self._currency, txn_type="saving")
        self._c_inv = ReportStatCard("Investments", COLORS["COLOR_INVESTMENT"], self._currency, txn_type="investment")
        self._c_don = ReportStatCard("Donations", COLORS["COLOR_DONATION"], self._currency, txn_type="donation")

        for card in [self._c_sum, self._c_exp, self._c_sav, self._c_inv, self._c_don]:
            card.clicked.connect(self.navigate_transactions.emit)

        cards_row.addWidget(self._c_sum)
        cards_row.addWidget(self._c_exp)
        cards_row.addWidget(self._c_sav)
        cards_row.addWidget(self._c_inv)
        cards_row.addWidget(self._c_don)
        layout.addLayout(cards_row)

        # ── 2. VISUAL ANALYTICS CHARTS ────────────────────────────────────────
        sec2 = QLabel("Visual Analytics")
        sec2.setFont(QFont("Segoe UI", 13, QFont.Bold))
        sec2.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec2)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        self._chart_donut = AnimatedDonutChart(title="Category Spending", currency=self._currency)
        self._chart_line  = AnimatedLineChart(title="Monthly Growth", currency=self._currency)
        self._chart_bar   = AnimatedBarChart(title="Income vs Expense", currency=self._currency)

        charts_row.addWidget(self._chart_donut, stretch=1)
        charts_row.addWidget(self._chart_line, stretch=1)
        charts_row.addWidget(self._chart_bar, stretch=1)
        layout.addLayout(charts_row)

        # ── 3. DETAILED CATEGORY ANALYTICS TREE TABLE ────────────────────────
        sec3 = QLabel("Detailed Category Analytics")
        sec3.setFont(QFont("Segoe UI", 13, QFont.Bold))
        sec3.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec3)

        self._tree_view = QTreeView()
        self._tree_view.setObjectName("CategoryAnalyticsTree")
        self._tree_view.setFixedHeight(260)
        self._tree_view.setAnimated(True)
        self._tree_view.setSortingEnabled(True)
        self._tree_view.setEditTriggers(QAbstractItemView.NoEditTriggers)

        self._tree_view.setStyleSheet(
            f"QTreeView {{"
            f"  background-color: {COLORS['BG_CARD']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 12px;"
            f"  font-size: 12px;"
            f"}}"
            f"QTreeView::item {{"
            f"  padding: 8px 12px;"
            f"  border-bottom: 1px solid {COLORS['BORDER']};"
            f"}}"
            f"QTreeView::item:hover {{"
            f"  background-color: {COLORS['BG_HOVER']};"
            f"}}"
            f"QTreeView::item:selected {{"
            f"  background-color: {COLORS['ACCENT_MUTED']};"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"}}"
            f"QHeaderView::section {{"
            f"  background-color: {COLORS['BG_SIDEBAR']};"
            f"  color: {COLORS['TEXT_SECONDARY']};"
            f"  font-weight: bold;"
            f"  padding: 8px 12px;"
            f"  border: none;"
            f"  border-bottom: 1px solid {COLORS['BORDER_LIGHT']};"
            f"}}"
        )

        self._tree_model = QStandardItemModel()
        self._tree_model.setHorizontalHeaderLabels([
            "Category / Transaction Note", "Payment / Account", "Total Amount", "% of Expense"
        ])
        self._tree_view.setModel(self._tree_model)

        header = self._tree_view.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        self._tree_view.setColumnWidth(1, 180)
        self._tree_view.setColumnWidth(2, 140)
        self._tree_view.setColumnWidth(3, 120)

        layout.addWidget(self._tree_view)

        scroll.setWidget(container)
        root.addWidget(scroll)

        # ── Cross-Highlight Connections ─────────────────────────────────────
        self._tree_view.clicked.connect(self._on_tree_row_clicked)
        self._chart_donut.canvas.slice_selected.connect(self._on_donut_slice_selected)

    def _set_preset(self, preset: str):
        self._active_preset = preset
        today = date.today()
        days_map = {"1W": 7, "1M": 30, "3M": 90, "6M": 183, "1Y": 365}
        days = days_map.get(preset, 30)

        self._start_date = today - timedelta(days=days)
        # End date covers through the end of current month to capture all month records
        last_day = calendar.monthrange(today.year, today.month)[1]
        self._end_date = date(today.year, today.month, last_day)

        # Update button styling
        for p, btn in self._preset_btns.items():
            if p == preset:
                btn.setStyleSheet(
                    f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; font-weight: bold; border: none;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: transparent; color: {COLORS['TEXT_SECONDARY']}; border-radius: 6px; border: none;"
                )

        self._load_data_internal()

    def _load_data_internal(self):
        s, e = self._start_date, self._end_date
        summary = txn_svc.get_range_summary(s, e)

        # Count-Up Stat Cards
        self._c_sum.set_value(summary["income"])
        self._c_exp.set_value(summary["expense"])
        self._c_sav.set_value(summary["saving"])
        self._c_inv.set_value(summary["investment"])
        self._c_don.set_value(summary["donation"])

        # Donut Chart
        cat_data = txn_svc.get_range_category_breakdown(s, e)
        self._chart_donut.set_data(
            [c["name"] for c in cat_data],
            [c["amount"] for c in cat_data]
        )

        # Line Chart (Monthly Growth)
        trend = txn_svc.get_savings_investment_trend(n_months=6)
        self._chart_line.set_data(
            trend["labels"],
            [
                ("Savings", COLORS["COLOR_SAVING"], trend["saving"]),
                ("Investments", COLORS["COLOR_INVESTMENT"], trend["investment"])
            ]
        )

        # Bar Chart (Income vs Expense)
        mom_data = txn_svc.get_range_trend_data(s, e)
        self._chart_bar.set_data(
            mom_data["labels"],
            [
                ("Income", COLORS["COLOR_INCOME"], mom_data["income"]),
                ("Expenses", COLORS["COLOR_EXPENSE"], mom_data["expense"])
            ]
        )

        # Tree View Table (Category & Itemized Breakdown)
        self._tree_model.removeRows(0, self._tree_model.rowCount())

        tree_data = txn_svc.get_range_category_tree_data(s, e)
        self._category_row_map = {}

        for cat_info in tree_data:
            cat_name = cat_info["name"]
            c_item0 = QStandardItem(f"🏷  {cat_name}")
            c_item1 = QStandardItem(f"{cat_info['count']} item(s)")
            c_item2 = QStandardItem(f"{self._currency}{cat_info['amount']:,.2f}")
            c_item3 = QStandardItem(f"{cat_info['pct']}%")

            c_item2.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            c_item3.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            # Itemized Child Rows
            for txn in cat_info["transactions"]:
                sub_label = f"   └ {txn['notes']} ({txn['date_str']})"
                pay_info = f"{txn['payment_method']}"
                if txn["bank_name"]:
                    pay_info += f" ({txn['bank_name']})"

                ch0 = QStandardItem(sub_label)
                ch1 = QStandardItem(pay_info)
                ch2 = QStandardItem(f"{self._currency}{txn['amount']:,.2f}")
                ch3 = QStandardItem("")

                ch0.setForeground(QColor(COLORS["TEXT_MUTED"]))
                ch1.setForeground(QColor(COLORS["TEXT_MUTED"]))
                ch2.setForeground(QColor(COLORS["TEXT_MUTED"]))
                ch2.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                c_item0.appendRow([ch0, ch1, ch2, ch3])

            self._tree_model.appendRow([c_item0, c_item1, c_item2, c_item3])
            self._category_row_map[cat_name] = c_item0.index()

    def _on_tree_row_clicked(self, index: QModelIndex):
        if not index.isValid(): return
        item = self._tree_model.itemFromIndex(index)
        if not item: return

        # If child row, get parent
        parent = item.parent()
        cat_item = parent if parent else item
        cat_name = cat_item.text().replace("🏷  ", "").strip()

        self._chart_donut.canvas.highlight_category(cat_name)

    def _on_donut_slice_selected(self, cat_name: str):
        if cat_name in self._category_row_map:
            idx = self._category_row_map[cat_name]
            self._tree_view.selectionModel().clearSelection()
            self._tree_view.selectionModel().select(idx, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
            self._tree_view.expand(idx)
            self._tree_view.scrollTo(idx)

    def load_data(self, *args):
        self._set_preset("1M")
