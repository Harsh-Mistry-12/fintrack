"""
BanksCardsView — PySide6 Modern Banks & Credit Cards Management View.
Allows users to set opening balances and monitor real-time calculated current balances.
"""

from __future__ import annotations

import calendar
from datetime import date
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QDoubleSpinBox, QScrollArea, QFrame, QMessageBox, QGridLayout
)

import services.budget_service as bgt_svc
import services.account_service as acc_svc
from ui.styles.theme import COLORS
from ui.widgets.icons import get_icon
from ui.dialogs.add_account_dialog import AddAccountDialog


class BanksCardsView(QWidget):
    month_changed = Signal(int, int)
    data_updated = Signal()

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._budget = None
        self._spin_boxes = {}  # account_id -> QDoubleSpinBox
        self.setObjectName("BanksCardsView")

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

        # ── 1. HEADER ROW ─────────────────────────────────────────────────────
        header_row = QHBoxLayout()

        col = QVBoxLayout()
        col.setSpacing(2)

        title = QLabel("Banks & Cards")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        col.addWidget(title)

        subtitle = QLabel("Manage opening balances and monitor live current account balances")
        subtitle.setFont(QFont("Segoe UI", 10))
        subtitle.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']};")
        col.addWidget(subtitle)

        header_row.addLayout(col)
        header_row.addStretch()

        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(160)
        self._month_combo.setFixedHeight(38)
        self._month_combo.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._month_combo.setCursor(Qt.PointingHandCursor)
        self._month_combo.setStyleSheet(
            f"QComboBox {{ background-color: {COLORS['BG_CARD']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 14px; }}"
        )
        self._month_combo.currentIndexChanged.connect(self._on_month_combo_changed)
        header_row.addWidget(self._month_combo)

        btn_refresh = QPushButton(" Refresh")
        btn_refresh.setIcon(get_icon("refresh", COLORS["TEXT_PRIMARY"], 16))
        btn_refresh.setFixedHeight(38)
        btn_refresh.setFont(QFont("Segoe UI", 10))
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['BG_CARD']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 14px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['BG_HOVER']}; }}"
        )
        btn_refresh.clicked.connect(self._refresh_content)
        header_row.addWidget(btn_refresh)

        btn_add = QPushButton(" + Add Bank / Card")
        btn_add.setFont(QFont("Segoe UI", 10, QFont.Bold))
        btn_add.setFixedHeight(38)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['ACCENT']}; color: #000000; border: none; border-radius: 6px; padding: 0 18px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['ACCENT_HOVER']}; }}"
        )
        btn_add.clicked.connect(self._on_add_account)
        header_row.addWidget(btn_add)

        layout.addLayout(header_row)

        # ── 2. MAIN 2-COLUMN SPLIT (Accounts on Left, Summary Cards on Right) ──
        main_split = QHBoxLayout()
        main_split.setSpacing(20)
        main_split.setAlignment(Qt.AlignTop)

        # Left: Accounts Container (70% width stretch)
        left_container = QVBoxLayout()
        left_container.setSpacing(16)

        # Column Table Headers Strip
        hdr_card = QFrame()
        hdr_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        hdr_layout = QHBoxLayout(hdr_card)
        hdr_layout.setContentsMargins(16, 8, 16, 8)

        lbl_h_acc = QLabel("ACCOUNT")
        lbl_h_acc.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_h_acc.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; border: none;")

        lbl_h_open = QLabel("user enters\nOPENING")
        lbl_h_open.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_h_open.setAlignment(Qt.AlignCenter)
        lbl_h_open.setStyleSheet(f"color: {COLORS['ACCENT']}; border: none;")

        lbl_h_curr = QLabel("from the app\nCURRENT")
        lbl_h_curr.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_h_curr.setAlignment(Qt.AlignCenter)
        lbl_h_curr.setStyleSheet(f"color: {COLORS['COLOR_SAVING']}; border: none;")

        lbl_h_act = QLabel("ACTIONS")
        lbl_h_act.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_h_act.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lbl_h_act.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; border: none;")

        hdr_layout.addWidget(lbl_h_acc, stretch=4)
        hdr_layout.addWidget(lbl_h_open, stretch=3)
        hdr_layout.addWidget(lbl_h_curr, stretch=3)
        hdr_layout.addWidget(lbl_h_act, stretch=2)

        left_container.addWidget(hdr_card)

        # Dynamic rows container
        self._accounts_layout = QVBoxLayout()
        self._accounts_layout.setSpacing(10)
        left_container.addLayout(self._accounts_layout)
        left_container.addStretch()

        main_split.addLayout(left_container, stretch=7)

        # Right: Summary Cards Panel (30% width stretch)
        right_panel = QVBoxLayout()
        right_panel.setSpacing(16)
        right_panel.setAlignment(Qt.AlignTop)

        # Card 1: Total of All Banks
        self._bank_summary_card = QFrame()
        self._bank_summary_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        bs_layout = QVBoxLayout(self._bank_summary_card)
        bs_layout.setContentsMargins(18, 16, 18, 16)
        bs_layout.setSpacing(12)

        bs_hdr = QHBoxLayout()
        bs_icon = QLabel()
        bs_icon.setPixmap(get_icon("bank", COLORS["COLOR_SAVING"], 20).pixmap(20, 20))
        bs_title = QLabel("Total of All Banks")
        bs_title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        bs_title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        bs_hdr.addWidget(bs_icon)
        bs_hdr.addWidget(bs_title)
        bs_hdr.addStretch()
        bs_layout.addLayout(bs_hdr)

        self._bank_current_total = QLabel(f"{self._currency} 0.00")
        self._bank_current_total.setFont(QFont("Segoe UI", 22, QFont.Bold))
        self._bank_current_total.setStyleSheet(f"color: {COLORS['COLOR_SAVING']}; border: none;")
        bs_layout.addWidget(self._bank_current_total)

        self._bank_sub_stats = QLabel("Opening: ₹ 0.00 | In: +₹ 0.00 | Out: -₹ 0.00")
        self._bank_sub_stats.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        bs_layout.addWidget(self._bank_sub_stats)

        right_panel.addWidget(self._bank_summary_card)

        # Card 2: Total of All Cards
        self._card_summary_card = QFrame()
        self._card_summary_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        cs_layout = QVBoxLayout(self._card_summary_card)
        cs_layout.setContentsMargins(18, 16, 18, 16)
        cs_layout.setSpacing(12)

        cs_hdr = QHBoxLayout()
        cs_icon = QLabel()
        cs_icon.setPixmap(get_icon("card", COLORS["COLOR_EXPENSE"], 20).pixmap(20, 20))
        cs_title = QLabel("Total of All Cards")
        cs_title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        cs_title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        cs_hdr.addWidget(cs_icon)
        cs_hdr.addWidget(cs_title)
        cs_hdr.addStretch()
        cs_layout.addLayout(cs_hdr)

        self._card_current_total = QLabel(f"{self._currency} 0.00")
        self._card_current_total.setFont(QFont("Segoe UI", 22, QFont.Bold))
        self._card_current_total.setStyleSheet(f"color: {COLORS['COLOR_EXPENSE']}; border: none;")
        cs_layout.addWidget(self._card_current_total)

        self._card_sub_stats = QLabel("Opening / Limit: ₹ 0.00 | Spends: -₹ 0.00 | Paid: +₹ 0.00")
        self._card_sub_stats.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        cs_layout.addWidget(self._card_sub_stats)

        right_panel.addWidget(self._card_summary_card)

        # Card 3: Net Liquid / Available Snapshot
        self._net_summary_card = QFrame()
        self._net_summary_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        ns_layout = QVBoxLayout(self._net_summary_card)
        ns_layout.setContentsMargins(18, 16, 18, 16)
        ns_layout.setSpacing(10)

        ns_title = QLabel("Financial Overview")
        ns_title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        ns_title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        ns_layout.addWidget(ns_title)

        self._net_total_lbl = QLabel(f"Net Available: {self._currency} 0.00")
        self._net_total_lbl.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self._net_total_lbl.setStyleSheet(f"color: {COLORS['ACCENT']}; border: none;")
        ns_layout.addWidget(self._net_total_lbl)

        ns_tip = QLabel("• Opening balances are editable per month.\n• Current balances update live with every transaction.")
        ns_tip.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; font-size: 11px; border: none;")
        ns_layout.addWidget(ns_tip)

        right_panel.addWidget(self._net_summary_card)
        right_panel.addStretch()

        main_split.addLayout(right_panel, stretch=3)

        layout.addLayout(main_split)
        scroll.setWidget(container)
        root.addWidget(scroll)

    def load_data(self, month: int | None = None, year: int | None = None):
        today = date.today()
        month = month or today.month
        year = year or today.year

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
        if not self._budget:
            return
        bid = self._budget["id"]

        summary = acc_svc.get_accounts_summary(bid)

        # Clear existing account rows
        while self._accounts_layout.count():
            item = self._accounts_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._spin_boxes.clear()

        # Render Bank Accounts & Cash
        banks = summary.get("banks", [])
        if banks:
            sec_lbl = QLabel("BANK ACCOUNTS & CASH")
            sec_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
            sec_lbl.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; margin-top: 4px; margin-bottom: 2px;")
            self._accounts_layout.addWidget(sec_lbl)

            for b in banks:
                row_widget = self._create_account_row(b, is_card=False)
                self._accounts_layout.addWidget(row_widget)

        # Render Credit Cards
        cards = summary.get("cards", [])
        if cards:
            sec_lbl = QLabel("CREDIT CARDS")
            sec_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
            sec_lbl.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; margin-top: 12px; margin-bottom: 2px;")
            self._accounts_layout.addWidget(sec_lbl)

            for c in cards:
                row_widget = self._create_account_row(c, is_card=True)
                self._accounts_layout.addWidget(row_widget)

        # Update Right Summary Cards
        bank_curr = summary.get("total_bank_current", 0.0)
        bank_open = summary.get("total_bank_opening", 0.0)
        bank_in   = summary.get("total_bank_inflows", 0.0)
        bank_out  = summary.get("total_bank_outflows", 0.0)

        self._bank_current_total.setText(f"{self._currency} {bank_curr:,.2f}")
        self._bank_sub_stats.setText(
            f"Opening: {self._currency} {bank_open:,.2f} | In: +{self._currency} {bank_in:,.2f} | Out: -{self._currency} {bank_out:,.2f}"
        )

        card_curr = summary.get("total_card_current", 0.0)
        card_open = summary.get("total_card_opening", 0.0)
        card_spends = summary.get("total_card_spends", 0.0)
        card_pay = summary.get("total_card_payments", 0.0)

        self._card_current_total.setText(f"{self._currency} {card_curr:,.2f}")
        self._card_sub_stats.setText(
            f"Opening Limit: {self._currency} {card_open:,.2f} | Spends: -{self._currency} {card_spends:,.2f} | Paid: +{self._currency} {card_pay:,.2f}"
        )

        net = summary.get("net_liquidity", 0.0)
        self._net_total_lbl.setText(f"Net Available: {self._currency} {net:,.2f}")

    def _create_account_row(self, acc: dict, is_card: bool) -> QWidget:
        row_frame = QFrame()
        row_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
            f"QFrame:hover {{ border: 1px solid {COLORS['ACCENT']}; }}"
        )
        row_layout = QHBoxLayout(row_frame)
        row_layout.setContentsMargins(14, 10, 14, 10)
        row_layout.setSpacing(12)

        # 1. Account Name + Icon
        name_box = QHBoxLayout()
        name_box.setSpacing(8)

        icon_name = "card" if is_card else ("wallet" if acc["name"].lower() == "cash" else "bank")
        icon_color = COLORS["COLOR_EXPENSE"] if is_card else (COLORS["COLOR_SAVING"] if acc["name"].lower() == "cash" else COLORS["COLOR_TRANSFER"])
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon(icon_name, icon_color, 18).pixmap(18, 18))
        name_box.addWidget(icon_lbl)

        col_name = QVBoxLayout()
        col_name.setSpacing(2)
        lbl_name = QLabel(acc["name"])
        lbl_name.setFont(QFont("Segoe UI", 11, QFont.Bold))
        lbl_name.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        col_name.addWidget(lbl_name)

        badge_type = "Credit Card" if is_card else ("Cash" if acc["name"].lower() == "cash" else "Bank Account")
        pending_amt = acc.get("pending_bills_amount", 0.0)
        pending_str = f"  •  ⏳ {self._currency}{pending_amt:,.2f} due bills" if pending_amt > 0 else ""
        lbl_type = QLabel(f"{badge_type}{pending_str}")
        lbl_type.setFont(QFont("Segoe UI", 8))
        if pending_amt > 0:
            lbl_type.setStyleSheet(f"color: {COLORS['COLOR_SAVING_MUTED']}; border: none; font-weight: bold;")
        else:
            lbl_type.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; border: none;")
        col_name.addWidget(lbl_type)

        name_box.addLayout(col_name)
        row_layout.addLayout(name_box, stretch=4)

        # 2. Opening Balance Editor (User enters)
        open_spin = QDoubleSpinBox()
        open_spin.setRange(-99999999.0, 99999999.0)
        open_spin.setDecimals(2)
        open_spin.setPrefix(f"{self._currency} ")
        open_spin.setValue(acc.get("opening", 0.0))
        open_spin.setFixedHeight(34)
        open_spin.setFont(QFont("Segoe UI", 10, QFont.Bold))
        open_spin.setStyleSheet(
            f"QDoubleSpinBox {{"
            f"  background-color: {COLORS['BG_INPUT']};"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 6px;"
            f"  padding: 0 8px;"
            f"}}"
            f"QDoubleSpinBox:focus {{"
            f"  border: 1px solid {COLORS['ACCENT']};"
            f"}}"
        )
        acc_id = acc["id"]
        open_spin.editingFinished.connect(lambda aid=acc_id, sb=open_spin: self._on_opening_changed(aid, sb))
        self._spin_boxes[acc_id] = open_spin
        row_layout.addWidget(open_spin, stretch=3)

        # 3. Current Balance Box (From the app)
        curr_val = acc.get("current", 0.0)
        curr_box = QFrame()
        curr_box.setFixedHeight(34)
        curr_bg = COLORS["BG_INPUT"]
        curr_color = COLORS["COLOR_SAVING"] if curr_val >= 0 else COLORS["COLOR_EXPENSE"]
        if is_card:
            curr_color = COLORS["TEXT_PRIMARY"]

        curr_box.setStyleSheet(
            f"QFrame {{ background-color: {curr_bg}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 8px; }}"
        )
        curr_lay = QHBoxLayout(curr_box)
        curr_lay.setContentsMargins(8, 0, 8, 0)

        curr_lbl = QLabel(f"{self._currency} {curr_val:,.2f}")
        curr_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        curr_lbl.setStyleSheet(f"color: {curr_color}; border: none;")
        curr_lay.addWidget(curr_lbl, alignment=Qt.AlignCenter)
        row_layout.addWidget(curr_box, stretch=3)

        # 4. Actions (Edit & Delete)
        act_box = QHBoxLayout()
        act_box.setSpacing(6)
        act_box.setAlignment(Qt.AlignRight)

        btn_edit = QPushButton()
        btn_edit.setIcon(get_icon("edit", COLORS["TEXT_SECONDARY"], 14))
        btn_edit.setFixedSize(28, 28)
        btn_edit.setCursor(Qt.PointingHandCursor)
        btn_edit.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['BG_HOVER']}; border: none; border-radius: 4px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['BORDER']}; }}"
        )
        btn_edit.clicked.connect(lambda _, a=acc: self._on_edit_account(a))
        act_box.addWidget(btn_edit)

        btn_del = QPushButton()
        btn_del.setIcon(get_icon("trash", COLORS["COLOR_EXPENSE"], 14))
        btn_del.setFixedSize(28, 28)
        btn_del.setCursor(Qt.PointingHandCursor)
        btn_del.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['BG_HOVER']}; border: none; border-radius: 4px; }}"
            f"QPushButton:hover {{ background-color: rgba(239, 68, 68, 0.2); }}"
        )
        btn_del.clicked.connect(lambda _, a=acc: self._on_delete_account(a))
        act_box.addWidget(btn_del)

        row_layout.addLayout(act_box, stretch=2)

        return row_frame

    def _on_opening_changed(self, account_id: int, spinbox: QDoubleSpinBox):
        if not self._budget:
            return
        val = spinbox.value()
        acc_svc.set_opening_balance(self._budget["id"], account_id, val)
        self._refresh_content()
        self.data_updated.emit()

    def _on_add_account(self):
        if not self._budget:
            return
        dlg = AddAccountDialog(budget_id=self._budget["id"], currency=self._currency, parent=self)
        if dlg.exec():
            self._refresh_content()
            self.data_updated.emit()

    def _on_edit_account(self, acc: dict):
        if not self._budget:
            return
        dlg = AddAccountDialog(
            budget_id=self._budget["id"],
            account_id=acc["id"],
            account_name=acc["name"],
            account_type=acc["type"],
            opening_balance=acc.get("opening", 0.0),
            currency=self._currency,
            parent=self
        )
        if dlg.exec():
            self._refresh_content()
            self.data_updated.emit()

    def _on_delete_account(self, acc: dict):
        ans = QMessageBox.question(
            self,
            "Delete Account",
            f"Are you sure you want to delete '{acc['name']}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if ans == QMessageBox.Yes:
            acc_svc.delete_bank_account(acc["id"])
            self._refresh_content()
            self.data_updated.emit()

    def _on_month_combo_changed(self, index: int):
        if index < 0:
            return
        m, y = self._month_combo.itemData(index)
        self._budget = bgt_svc.get_or_create_budget(m, y)
        self._refresh_content()
        self.month_changed.emit(m, y)
