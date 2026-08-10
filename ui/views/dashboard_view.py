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
    QProgressBar, QListWidget, QListWidgetItem, QFrame, QDoubleSpinBox
)

import services.budget_service as bgt_svc
import services.transaction_service as txn_svc
from ui.widgets.summary_card import SummaryCard
from ui.widgets.chart_widget import ChartWidget
from ui.dialogs.add_transaction_dialog import AddTransactionDialog
from ui.styles.theme import COLORS, TYPE_META


class DashboardView(QWidget):
    month_changed = Signal(int, int)
    navigate_transactions = Signal(str)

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

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setFixedHeight(36)
        refresh_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        refresh_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['BG_HOVER']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 14px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['BG_CARD']}; }}"
        )
        refresh_btn.clicked.connect(lambda: self.load_data(self._budget["month"] if self._budget else None, self._budget["year"] if self._budget else None))
        header.addWidget(refresh_btn)

        add_btn = QPushButton("+ Add Transaction")
        add_btn.setFixedHeight(36)
        add_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        add_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 16px;"
        )
        add_btn.clicked.connect(self._open_add_dialog)
        header.addWidget(add_btn)

        root.addLayout(header)

        # Row 1: 5 Equal Cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        self._card_income   = SummaryCard("Income", "💰", COLORS["COLOR_INCOME"], currency=self._currency)
        self._card_cashback = SummaryCard("Cashback Earned", "🎁", COLORS["COLOR_CASHBACK"], currency=self._currency)
        self._card_expense  = SummaryCard("Expenses", "💸", COLORS["COLOR_EXPENSE"], currency=self._currency)
        self._card_alloc    = SummaryCard("Savings + Investments", "🏦", COLORS["COLOR_SAVING"], currency=self._currency)
        self._card_net      = SummaryCard("Available Balance", "💵", COLORS["ACCENT"], currency=self._currency)
        self._card_net.set_signed(True)

        self._card_income.clicked.connect(lambda: self.navigate_transactions.emit("income"))
        self._card_cashback.clicked.connect(lambda: self.navigate_transactions.emit("cashback"))
        self._card_expense.clicked.connect(lambda: self.navigate_transactions.emit("expense"))
        self._card_alloc.clicked.connect(lambda: self.navigate_transactions.emit("saving"))
        self._card_net.clicked.connect(lambda: self.navigate_transactions.emit("expense"))

        cards_row.addWidget(self._card_income)
        cards_row.addWidget(self._card_cashback)
        cards_row.addWidget(self._card_expense)
        cards_row.addWidget(self._card_alloc)
        cards_row.addWidget(self._card_net)
        root.addLayout(cards_row)

        # Row 1.5: Starting Balances Editor Card
        sb_card = QFrame()
        sb_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        sb_layout = QHBoxLayout(sb_card)
        sb_layout.setContentsMargins(14, 10, 14, 10)
        sb_layout.setSpacing(12)
        
        sb_title = QLabel("Monthly Starting:")
        sb_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        sb_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        sb_layout.addWidget(sb_title)
        
        sb_layout.addWidget(QLabel("Bank:"))
        self._bank_start = QDoubleSpinBox()
        self._bank_start.setRange(0.0, 99999999.0)
        self._bank_start.setPrefix(f"{self._currency} ")
        sb_layout.addWidget(self._bank_start)
        
        sb_layout.addWidget(QLabel("Cash:"))
        self._cash_start = QDoubleSpinBox()
        self._cash_start.setRange(0.0, 99999999.0)
        self._cash_start.setPrefix(f"{self._currency} ")
        sb_layout.addWidget(self._cash_start)
        
        sb_layout.addWidget(QLabel("Credit Card Limit:"))
        self._card_start = QDoubleSpinBox()
        self._card_start.setRange(0.0, 99999999.0)
        self._card_start.setPrefix(f"{self._currency} ")
        sb_layout.addWidget(self._card_start)
        
        sb_save = QPushButton("Update Balances")
        sb_save.setFixedHeight(30)
        sb_save.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 12px; font-weight: bold; border: none;"
        )
        sb_save.clicked.connect(self._update_starting_balances)
        sb_layout.addWidget(sb_save)
        
        root.addWidget(sb_card)

        # Row 2: 70% Chart / 30% Recent List
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        self._chart = ChartWidget(fig_width=6, fig_height=2.8)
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

        # Row 3: Account Breakdown Columns (Bank, Cash, Credit Card)
        row3 = QHBoxLayout()
        row3.setSpacing(12)
        
        self._ac_panels = {}
        for ac in ["Bank", "Cash", "Credit Card"]:
            panel = QFrame()
            panel.setStyleSheet(
                f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
            )
            p_lay = QVBoxLayout(panel)
            p_lay.setContentsMargins(14, 12, 14, 12)
            p_lay.setSpacing(6)
            
            p_title = QLabel(f"🏦 {ac} Account")
            if ac == "Cash": p_title.setText(f"💵 {ac} Account")
            elif ac == "Credit Card": p_title.setText(f"💳 {ac} Account")
            p_title.setFont(QFont("Segoe UI", 13, QFont.Bold))
            p_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
            p_lay.addWidget(p_title)
            
            p_stat = QLabel("Loading...")
            p_stat.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            p_lay.addWidget(p_stat)
            
            p_list = QListWidget()
            p_list.setStyleSheet(
                f"QListWidget {{ background: transparent; border: none; font-size: 11px; }}"
                f"QListWidget::item {{ padding: 5px 0px; border-bottom: 1px solid {COLORS['BORDER']}; }}"
            )
            p_list.setFixedHeight(160)
            p_lay.addWidget(p_list)
            
            row3.addWidget(panel)
            self._ac_panels[ac] = (p_stat, p_list)
            
        root.addLayout(row3)

        # Row 4: Quick Summary Progress Bars
        row4_card = QFrame()
        row4_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        r4_layout = QVBoxLayout(row4_card)
        r4_layout.setContentsMargins(16, 12, 16, 14)
        r4_layout.setSpacing(10)

        r4_title = QLabel("Quick Summary")
        r4_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        r4_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        r4_layout.addWidget(r4_title)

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

        r4_layout.addLayout(pb_row)
        root.addWidget(row4_card)

    def _update_starting_balances(self):
        if not self._budget: return
        cash = self._cash_start.value()
        bank = self._bank_start.value()
        card = self._card_start.value()
        bgt_svc.update_starting_balances(self._budget["id"], cash, bank, card)
        self.load_data(self._budget["month"], self._budget["year"])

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

        # Set Starting balance inputs
        self._cash_start.blockSignals(True)
        self._bank_start.blockSignals(True)
        self._card_start.blockSignals(True)
        self._cash_start.setValue(self._budget.get("start_cash", 0.0))
        self._bank_start.setValue(self._budget.get("start_bank", 0.0))
        self._card_start.setValue(self._budget.get("start_card", 0.0))
        self._cash_start.blockSignals(False)
        self._bank_start.blockSignals(False)
        self._card_start.blockSignals(False)

        self._refresh_content()

    def _refresh_content(self):
        if not self._budget: return
        bid = self._budget["id"]
        m   = self._budget["month"]
        y   = self._budget["year"]

        summary = txn_svc.get_monthly_summary(bid)
        
        # Calculate Expected vs Actual differences and overspending habit triggers
        exp_inc = summary.get("expected_income", 0.0)
        exp_exp = summary.get("expected_expense", 0.0)
        act_inc = summary.get("actual_income", 0.0)
        act_exp = summary.get("actual_expense", 0.0)
        
        exp_diff = exp_exp - act_exp # Positive means actual spent is less than expected (savings)
        habit_str = ""
        if exp_diff < 0:
            habit_str = f" • ⚠️ Overspent by {self._currency}{abs(exp_diff):,.2f}!"
        else:
            habit_str = f" • ✅ Saved {self._currency}{exp_diff:,.2f} from expected spend!"

        self._subtitle.setText(
            f"{calendar.month_name[m]} {y} • {'Carry-forward ON' if self._budget['carry_forward_enabled'] else 'No carry-forward'}\n"
            f"Expected Expense: {self._currency}{exp_exp:,.2f} | Actual Expense: {self._currency}{act_exp:,.2f}{habit_str}"
        )

        cb_val = summary.get("cashback", 0.0)
        self._card_income.set_amount(summary["income"], sub_text=f"incl. {self._currency}{summary['carry_forward']:,.0f} carry-fwd" if self._budget["carry_forward_enabled"] else "")
        self._card_cashback.set_amount(cb_val)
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
        txns = txn_svc.get_transactions(budget_id=bid)
        for t in txns[:8]:
            meta = TYPE_META.get(t["type"], {})
            label = t.get("category_name") or t.get("source_name") or t.get("sub_label") or t["type"].title()
            item = QListWidgetItem(f"{meta.get('icon', '•')}  {t['date_str']}  ·  {label:<18} {self._currency}{t['amount']:,.2f}")
            item.setForeground(QColor(meta.get("color", COLORS["TEXT_PRIMARY"])))
            self._recent_list.addItem(item)

        # Populate account panels
        ac_summary = summary.get("account_summary", {})
        for ac in ["Bank", "Cash", "Credit Card"]:
            p_stat, p_list = self._ac_panels[ac]
            p_list.clear()
            
            start_val = 0.0
            if ac == "Bank": start_val = self._budget.get("start_bank", 0.0)
            elif ac == "Cash": start_val = self._budget.get("start_cash", 0.0)
            elif ac == "Credit Card": start_val = self._budget.get("start_card", 0.0)
            
            info = ac_summary.get(ac, {"spent": 0.0, "income": 0.0})
            spent = info["spent"]
            income = info["income"]
            current = start_val - spent
            
            p_stat.setText(
                f"Start: {self._currency}{start_val:,.2f} • In: {self._currency}{income:,.2f} • Out: {self._currency}{spent:,.2f}\n"
                f"Current Balance: {self._currency}{current:,.2f}"
            )
            
            ac_txns = [t for t in txns if t["payment_method"] == ac][:5]
            for t in ac_txns:
                meta = TYPE_META.get(t["type"], {})
                label = t.get("category_name") or t.get("source_name") or t.get("sub_label") or t["type"].title()
                sign = "+" if t["type"] in ("income", "cashback") else "-"
                item = QListWidgetItem(f"{meta.get('icon', '•')} {t['date_str']} · {label:<14} {sign}{self._currency}{t['amount']:,.2f}")
                item.setForeground(QColor(meta.get("color", COLORS["TEXT_PRIMARY"])))
                p_list.addItem(item)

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
