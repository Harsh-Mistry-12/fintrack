"""
DashboardView — PySide6 modern dashboard.
"""

from __future__ import annotations

import calendar
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QProgressBar, QListWidget, QListWidgetItem, QFrame
)

import services.budget_service as bgt_svc
import services.transaction_service as txn_svc
from ui.widgets.summary_card import SummaryCard
from ui.widgets.chart_widget import ChartWidget
from ui.dialogs.add_transaction_dialog import AddTransactionDialog
from ui.styles.theme import COLORS, TYPE_META


class DashboardView(QWidget):
    month_changed = Signal(int, int)

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._budget = None
        self.setObjectName("DashboardView")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # Header Row
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        title = QLabel("Dashboard")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        title_col.addWidget(title)

        self._subtitle = QLabel("Loading...")
        self._subtitle.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 12px;")
        title_col.addWidget(self._subtitle)

        header.addLayout(title_col)
        header.addStretch()

        month_lbl = QLabel("Month:")
        month_lbl.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 12px;")
        header.addWidget(month_lbl)

        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(160)
        self._month_combo.currentIndexChanged.connect(self._on_month_changed_slot)
        header.addWidget(self._month_combo)

        add_btn = QPushButton("+ Add Transaction")
        add_btn.setFixedHeight(36)
        add_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        add_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 16px;"
        )
        add_btn.clicked.connect(self._open_add_dialog)
        header.addWidget(add_btn)

        root.addLayout(header)

        # Row 1: 4 Equal Cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        self._card_income  = SummaryCard("Income", "💰", COLORS["COLOR_INCOME"], currency=self._currency)
        self._card_expense = SummaryCard("Expenses", "💸", COLORS["COLOR_EXPENSE"], currency=self._currency)
        self._card_alloc   = SummaryCard("Savings + Investments", "🏦", COLORS["COLOR_SAVING"], currency=self._currency)
        self._card_net     = SummaryCard("Available Balance", "💵", COLORS["ACCENT"], currency=self._currency)
        self._card_net.set_signed(True)

        cards_row.addWidget(self._card_income)
        cards_row.addWidget(self._card_expense)
        cards_row.addWidget(self._card_alloc)
        cards_row.addWidget(self._card_net)
        root.addLayout(cards_row)

        # Row 2: 70% Chart / 30% Recent List
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        self._chart = ChartWidget(fig_width=6, fig_height=3.2)
        row2.addWidget(self._chart, stretch=7)

        recent_card = QFrame()
        recent_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        rc_layout = QVBoxLayout(recent_card)
        rc_layout.setContentsMargins(14, 12, 14, 12)
        rc_layout.setSpacing(8)

        rc_title = QLabel("Recent Transactions")
        rc_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        rc_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        rc_layout.addWidget(rc_title)

        self._recent_list = QListWidget()
        self._recent_list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; font-size: 11px; }}"
            f"QListWidget::item {{ padding: 6px 0px; border-bottom: 1px solid {COLORS['BORDER']}; }}"
        )
        rc_layout.addWidget(self._recent_list)

        row2.addWidget(recent_card, stretch=3)
        root.addLayout(row2)

        # Row 3: Quick Summary Progress Bars
        row3_card = QFrame()
        row3_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        r3_layout = QVBoxLayout(row3_card)
        r3_layout.setContentsMargins(16, 12, 16, 14)
        r3_layout.setSpacing(10)

        r3_title = QLabel("Quick Summary")
        r3_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        r3_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        r3_layout.addWidget(r3_title)

        pb_row = QHBoxLayout()
        pb_row.setSpacing(16)

        self._bars = {}
        items = [
            ("budget_used", "Budget Used", COLORS["COLOR_EXPENSE"]),
            ("savings_rate", "Savings Rate", COLORS["COLOR_SAVING"]),
            ("invest_pct", "Investment %", COLORS["COLOR_INVESTMENT"]),
            ("donation_pct", "Donation %", COLORS["COLOR_DONATION"]),
        ]

        for key, label, color in items:
            col = QVBoxLayout()
            col.setSpacing(4)

            lbl_row = QHBoxLayout()
            l_name = QLabel(label)
            l_name.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            l_val = QLabel("0%")
            l_val.setFont(QFont("Segoe UI", 11, QFont.Bold))
            l_val.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

            lbl_row.addWidget(l_name)
            lbl_row.addStretch()
            lbl_row.addWidget(l_val)
            col.addLayout(lbl_row)

            pb = QProgressBar()
            pb.setFixedHeight(6)
            pb.setTextVisible(False)
            pb.setStyleSheet(
                f"QProgressBar {{ background-color: {COLORS['BG_HOVER']}; border: none; border-radius: 3px; }}"
                f"QProgressBar::chunk {{ background-color: {color}; border-radius: 3px; }}"
            )
            col.addWidget(pb)

            pb_row.addLayout(col)
            self._bars[key] = (pb, l_val)

        r3_layout.addLayout(pb_row)
        root.addWidget(row3_card)

    def load_data(self, month: int | None = None, year: int | None = None):
        today = date.today()
        month = month or today.month
        year  = year  or today.year

        self._budget = bgt_svc.get_or_create_budget(month, year)
        all_budgets = bgt_svc.get_all_budgets()

        self._month_combo.blockSignals(True)
        self._month_combo.clear()
        sel = 0
        for i, b in enumerate(all_budgets):
            self._month_combo.addItem(b["label"], userData=(b["month"], b["year"]))
            if b["month"] == month and b["year"] == year:
                sel = i
        self._month_combo.setCurrentIndex(sel)
        self._month_combo.blockSignals(False)

        self._refresh_content()

    def _refresh_content(self):
        if not self._budget: return
        bid = self._budget["id"]
        m   = self._budget["month"]
        y   = self._budget["year"]

        self._subtitle.setText(
            f"{calendar.month_name[m]} {y} • {'Carry-forward ON' if self._budget['carry_forward_enabled'] else 'No carry-forward'}"
        )

        summary = txn_svc.get_monthly_summary(bid)
        self._card_income.set_amount(summary["income"], sub_text=f"incl. {self._currency}{summary['carry_forward']:,.0f} carry-fwd" if self._budget["carry_forward_enabled"] else "")
        self._card_expense.set_amount(summary["expense"])
        self._card_alloc.set_amount(summary["allocated"], sub_text=f"Sav {self._currency}{summary['saving']:,.0f} • Inv {self._currency}{summary['investment']:,.0f}")
        self._card_net.set_amount(summary["available"])

        trend = txn_svc.get_trend_data(n_months=6)
        self._chart.plot_grouped_bar(
            trend["labels"],
            [("Income", COLORS["COLOR_INCOME"], trend["income"]), ("Expenses", COLORS["COLOR_EXPENSE"], trend["expense"])],
            title="Income vs Expense",
        )

        # Recent list
        self._recent_list.clear()
        txns = txn_svc.get_transactions(budget_id=bid)[:8]
        for t in txns:
            meta = TYPE_META.get(t["type"], {})
            label = t.get("category_name") or t.get("source_name") or t.get("sub_label") or t["type"].title()
            item = QListWidgetItem(f"{meta.get('icon', '•')}  {t['date_str']}  ·  {label:<18} {self._currency}{t['amount']:,.2f}")
            item.setForeground(QColor(meta.get("color", COLORS["TEXT_PRIMARY"])))
            self._recent_list.addItem(item)

        # Progress bars
        inc = summary["income"] or 1.0
        exp_pct = min(1.0, summary["expense"] / inc)
        sav_pct = min(1.0, summary["saving"] / inc)
        inv_pct = min(1.0, summary["investment"] / inc)
        don_pct = min(1.0, summary["donation"] / inc)

        self._bars["budget_used"][0].setValue(int(exp_pct * 100))
        self._bars["budget_used"][1].setText(f"{exp_pct*100:.1f}%")

        self._bars["savings_rate"][0].setValue(int(sav_pct * 100))
        self._bars["savings_rate"][1].setText(f"{sav_pct*100:.1f}%")

        self._bars["invest_pct"][0].setValue(int(inv_pct * 100))
        self._bars["invest_pct"][1].setText(f"{inv_pct*100:.1f}%")

        self._bars["donation_pct"][0].setValue(int(don_pct * 100))
        self._bars["donation_pct"][1].setText(f"{don_pct*100:.1f}%")

    def _on_month_changed_slot(self, index: int):
        if index < 0: return
        m, y = self._month_combo.itemData(index)
        self._budget = bgt_svc.get_or_create_budget(m, y)
        self._refresh_content()
        self.month_changed.emit(m, y)

    def _open_add_dialog(self):
        if not self._budget: return
        dlg = AddTransactionDialog(budget_id=self._budget["id"], currency=self._currency, parent=self)
        if dlg.exec():
            self._refresh_content()

    def on_month_synced(self, month: int, year: int):
        self.load_data(month, year)
