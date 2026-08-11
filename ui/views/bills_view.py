"""
BillsView — PySide6 modern bill payment tracker & checklist view.
Allows users to manage monthly bills (Rent, Electricity, Credit Card, Broadband, Insurance) and mark them as Paid or Pending.
"""

from __future__ import annotations

import calendar
from datetime import date
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QScrollArea,
    QFrame, QMessageBox, QAbstractItemView, QCheckBox
)

import services.budget_service as bgt_svc
import services.bill_service as bill_svc
from ui.styles.theme import COLORS
from ui.widgets.summary_card import SummaryCard
from ui.dialogs.add_bill_dialog import AddBillDialog
from ui.widgets.icons import get_icon


class BillsView(QWidget):
    month_changed = Signal(int, int)
    data_updated = Signal()

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._budget = None
        self._active_filter = "All"
        self.setObjectName("BillsView")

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

        title = QLabel("Bill Tracker & Payment Checklist")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        col.addWidget(title)

        subtitle = QLabel("Track monthly bills, due dates, and mark payment status")
        subtitle.setFont(QFont("Segoe UI", 10))
        subtitle.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']};")
        col.addWidget(subtitle)

        header_row.addLayout(col)
        header_row.addStretch()

        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(150)
        self._month_combo.setFixedHeight(38)
        self._month_combo.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._month_combo.setCursor(Qt.PointingHandCursor)
        self._month_combo.setStyleSheet(
            f"QComboBox {{ background-color: {COLORS['BG_CARD']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 14px; }}"
        )
        self._month_combo.currentIndexChanged.connect(self._on_month_combo_changed)
        header_row.addWidget(self._month_combo)

        btn_add = QPushButton(" Add New Bill")
        btn_add.setIcon(get_icon("add", "#000000", 16))
        btn_add.setFont(QFont("Segoe UI", 10, QFont.Bold))
        btn_add.setFixedHeight(38)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['ACCENT']}; color: #000000; border: none; border-radius: 6px; padding: 0 18px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['ACCENT_HOVER']}; }}"
        )
        btn_add.clicked.connect(self._on_add_bill)
        header_row.addWidget(btn_add)

        layout.addLayout(header_row)

        # ── 2. SUMMARY KPI CARDS ─────────────────────────────────────────────
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)

        self._c_total   = SummaryCard("Total Bills Amount", "bills", COLORS["ACCENT"], currency=self._currency)
        self._c_paid    = SummaryCard("Total Paid", "check", COLORS["COLOR_INCOME"], currency=self._currency)
        self._c_unpaid  = SummaryCard("Pending / Unpaid", "clock", "#F59E0B", currency=self._currency)
        self._c_overdue = SummaryCard("Overdue Bills Alert", "alert", COLORS["COLOR_EXPENSE"], currency=self._currency)

        kpi_row.addWidget(self._c_total)
        kpi_row.addWidget(self._c_paid)
        kpi_row.addWidget(self._c_unpaid)
        kpi_row.addWidget(self._c_overdue)

        layout.addLayout(kpi_row)

        # ── 3. FILTER TABS & SEARCH BAR ──────────────────────────────────────
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)

        tabs_frame = QFrame()
        tabs_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        t_layout = QHBoxLayout(tabs_frame)
        t_layout.setContentsMargins(4, 4, 4, 4)
        t_layout.setSpacing(4)

        filters = [
            ("All", "All Bills"),
            ("Pending", "Pending / Unpaid"),
            ("Paid", "Paid"),
            ("Overdue", "Overdue"),
        ]
        self._filter_btns = {}
        for key, label in filters:
            btn = QPushButton(label)
            btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._set_filter(k))
            t_layout.addWidget(btn)
            self._filter_btns[key] = btn

        filter_row.addWidget(tabs_frame)
        filter_row.addStretch()

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search bills, categories, notes...")
        self._search_input.setFixedWidth(240)
        self._search_input.setFixedHeight(34)
        self._search_input.setStyleSheet(
            f"QLineEdit {{ background: {COLORS['BG_CARD']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 0 10px; }}"
        )
        self._search_input.textChanged.connect(self._load_bills_table)
        filter_row.addWidget(self._search_input)

        layout.addLayout(filter_row)

        # ── 4. BILLS TABLE & CHECKLIST ─────────────────────────────────────────
        tbl_card = QFrame()
        tbl_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        tc_layout = QVBoxLayout(tbl_card)
        tc_layout.setContentsMargins(12, 12, 12, 12)
        tc_layout.setSpacing(10)

        self._table = QTableWidget()
        self._table.setMinimumHeight(320)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)

        headers = [
            "Paid?", "Status", "Bill Title", "Category", "Due Date",
            "Amount Due", "Paid Date", "Payment Account", "Actions"
        ]
        self._table.setColumnCount(len(headers))
        self._table.setHorizontalHeaderLabels(headers)

        h_header = self._table.horizontalHeader()
        h_header.setSectionResizeMode(0, QHeaderView.Fixed)
        h_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(2, QHeaderView.Stretch)
        h_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        self._table.setColumnWidth(0, 60)

        tc_layout.addWidget(self._table)

        # ── 5. TOTAL SUMMARY FOOTER BAR ──────────────────────────────────────
        sum_frame = QFrame()
        sum_frame.setFixedHeight(38)
        sum_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_INPUT']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        sf_layout = QHBoxLayout(sum_frame)
        sf_layout.setContentsMargins(12, 4, 12, 4)
        sf_layout.setSpacing(16)

        self._lbl_total_count = QLabel("Total Bills: 0")
        self._lbl_total_count.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self._lbl_total_count.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']};")
        sf_layout.addWidget(self._lbl_total_count)

        sf_layout.addStretch()

        self._lbl_total_amt = QLabel("Total Amount: ₹0.00")
        self._lbl_total_amt.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_amt.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

        self._lbl_paid_amt = QLabel("Paid: ₹0.00")
        self._lbl_paid_amt.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_paid_amt.setStyleSheet(f"border: none; color: {COLORS['COLOR_INCOME']};")

        self._lbl_pending_amt = QLabel("Pending: ₹0.00")
        self._lbl_pending_amt.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_pending_amt.setStyleSheet("border: none; color: #F59E0B;")

        sf_layout.addWidget(self._lbl_total_amt)
        sf_layout.addWidget(self._lbl_paid_amt)
        sf_layout.addWidget(self._lbl_pending_amt)

        tc_layout.addWidget(sum_frame)
        layout.addWidget(tbl_card)

        scroll.setWidget(container)
        root.addWidget(scroll)

        self._set_filter("All")

    def _set_filter(self, key: str):
        self._active_filter = key
        for k, btn in self._filter_btns.items():
            if k == key:
                btn.setStyleSheet(
                    f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 6px 14px; border: none;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: transparent; color: {COLORS['TEXT_SECONDARY']}; border-radius: 6px; padding: 6px 14px; border: none;"
                )
        self._load_bills_table()

    def _populate_month_combo(self, selected_month: int, selected_year: int):
        self._month_combo.blockSignals(True)
        self._month_combo.clear()
        budgets = bgt_svc.get_all_budgets()

        selected_idx = 0
        for idx, b in enumerate(budgets):
            d_str = b.get("label") or f"{calendar.month_name[b['month']]} {b['year']}"
            self._month_combo.addItem(d_str, userData=(b['month'], b['year']))
            if b['month'] == selected_month and b['year'] == selected_year:
                selected_idx = idx

        self._month_combo.setCurrentIndex(selected_idx)
        self._month_combo.blockSignals(False)

    def _on_month_combo_changed(self):
        data = self._month_combo.currentData()
        if data:
            m, y = data
            self.load_data(m, y)
            self.month_changed.emit(m, y)

    def load_data(self, month: int | None = None, year: int | None = None):
        today = date.today()
        m = month or today.month
        y = year or today.year

        self._budget = bgt_svc.get_or_create_budget(m, y)
        self._populate_month_combo(m, y)

        summary = bill_svc.get_bill_summary(self._budget["id"])
        self._c_total.set_amount(summary["total_amount"], sub_text=f"{summary['total_bills']} Total Bills")
        self._c_paid.set_amount(summary["paid_amount"], sub_text=f"{summary['paid_count']} Paid")
        self._c_unpaid.set_amount(summary["unpaid_amount"], sub_text=f"{summary['unpaid_count']} Pending")
        self._c_overdue.set_amount(summary["overdue_amount"], sub_text=f"{summary['overdue_count']} Overdue")

        self._load_bills_table()

    def _load_bills_table(self):
        if not self._budget:
            return

        all_bills = bill_svc.get_bills(self._budget["id"])
        search = self._search_input.text().strip().lower()

        filtered = []
        for b in all_bills:
            if self._active_filter == "Pending" and b["is_paid"]:
                continue
            if self._active_filter == "Paid" and not b["is_paid"]:
                continue
            if self._active_filter == "Overdue" and not b["is_overdue"]:
                continue
            if search:
                haystack = f"{b['title']} {b['category_name']} {b['payment_method']} {b['bank_name']} {b['notes']}".lower()
                if search not in haystack:
                    continue
            filtered.append(b)

        self._table.setRowCount(0)
        self._table.setRowCount(len(filtered))

        tot_amt = 0.0
        tot_paid = 0.0
        tot_pending = 0.0

        for row, b in enumerate(filtered):
            tot_amt += b["amount"]
            if b["is_paid"]:
                tot_paid += b["amount"]
            else:
                tot_pending += b["amount"]

            # Column 0: Checkbox
            chk = QCheckBox()
            chk.setChecked(b["is_paid"])
            chk.setStyleSheet("margin-left: 18px;")
            chk.toggled.connect(lambda checked, bid=b["id"]: self._on_toggle_paid(bid, checked))
            self._table.setCellWidget(row, 0, chk)

            # Column 1: Status (Coloured Dots: Green = Paid, Red = Overdue, Yellow = Pending)
            status_widget = QWidget()
            status_lay = QHBoxLayout(status_widget)
            status_lay.setContentsMargins(0, 0, 0, 0)
            status_lay.setAlignment(Qt.AlignCenter)

            status_dot = QFrame()
            status_dot.setFixedSize(12, 12)

            if b["is_paid"]:
                color = "#10B981"  # Green
                tooltip_text = "Paid"
            elif b["is_overdue"]:
                color = "#F43F5E"  # Red
                tooltip_text = "Overdue"
            else:
                color = "#F59E0B"  # Yellow
                tooltip_text = "Pending"

            status_dot.setStyleSheet(f"background-color: {color}; border-radius: 6px; border: none;")
            status_dot.setToolTip(tooltip_text)
            status_widget.setToolTip(tooltip_text)
            status_lay.addWidget(status_dot)
            self._table.setCellWidget(row, 1, status_widget)

            # Column 2: Bill Title
            title_item = QTableWidgetItem(b["title"])
            title_item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            if b["is_paid"]:
                title_item.setForeground(QColor(COLORS["TEXT_MUTED"]))
            self._table.setItem(row, 2, title_item)

            # Column 3: Category
            self._table.setItem(row, 3, QTableWidgetItem(b["category_name"]))

            # Column 4: Due Date
            due_item = QTableWidgetItem(b["due_date_str"])
            if b["is_overdue"]:
                due_item.setForeground(QColor("#F43F5E"))
                due_item.setFont(QFont("Segoe UI", 9, QFont.Bold))
            self._table.setItem(row, 4, due_item)

            # Column 5: Amount Due
            amt_item = QTableWidgetItem(f"{self._currency}{b['amount']:,.2f}")
            amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            amt_item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            if b["is_paid"]:
                amt_item.setForeground(QColor("#10B981"))
            self._table.setItem(row, 5, amt_item)

            # Column 6: Paid Date
            self._table.setItem(row, 6, QTableWidgetItem(b["paid_date_str"]))

            # Column 7: Payment Account
            acc_str = b["payment_method"]
            if b["bank_name"] != "—":
                acc_str += f" ({b['bank_name']})"
            self._table.setItem(row, 7, QTableWidgetItem(acc_str))

            # Column 8: Actions
            act_widget = QWidget()
            act_lay = QHBoxLayout(act_widget)
            act_lay.setContentsMargins(4, 2, 4, 2)
            act_lay.setSpacing(6)

            btn_edit = QPushButton(" Edit")
            btn_edit.setIcon(get_icon("edit", COLORS["TEXT_SECONDARY"], 14))
            btn_edit.setIconSize(QSize(14, 14))
            btn_edit.setCursor(Qt.PointingHandCursor)
            btn_edit.setStyleSheet(f"border: none; background: transparent; font-size: 11px; color: {COLORS['TEXT_SECONDARY']};")
            btn_edit.clicked.connect(lambda _, bid=b["id"]: self._on_edit_bill(bid))

            btn_del = QPushButton(" Delete")
            btn_del.setIcon(get_icon("trash", "#F43F5E", 14))
            btn_del.setIconSize(QSize(14, 14))
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.setStyleSheet("border: none; background: transparent; font-size: 11px; color: #F43F5E;")
            btn_del.clicked.connect(lambda _, bid=b["id"], btitle=b["title"]: self._on_delete_bill(bid, btitle))

            act_lay.addWidget(btn_edit)
            act_lay.addWidget(btn_del)
            self._table.setCellWidget(row, 8, act_widget)

        self._lbl_total_count.setText(f"Total Bills: {len(filtered)}")
        self._lbl_total_amt.setText(f"Total Amount: {self._currency}{tot_amt:,.2f}")
        self._lbl_paid_amt.setText(f"Paid: {self._currency}{tot_paid:,.2f}")
        self._lbl_pending_amt.setText(f"Pending: {self._currency}{tot_pending:,.2f}")

    def _on_toggle_paid(self, bill_id: int, is_paid: bool):
        bill_svc.toggle_bill_paid(bill_id, is_paid)
        self.load_data(self._budget["month"], self._budget["year"])
        self.data_updated.emit()

    def _on_add_bill(self):
        if not self._budget:
            return
        dlg = AddBillDialog(budget_id=self._budget["id"], currency=self._currency, parent=self)
        if dlg.exec() == AddBillDialog.Accepted:
            self.load_data(self._budget["month"], self._budget["year"])
            self.data_updated.emit()

    def _on_edit_bill(self, bill_id: int):
        if not self._budget:
            return
        dlg = AddBillDialog(budget_id=self._budget["id"], bill_id=bill_id, currency=self._currency, parent=self)
        if dlg.exec() == AddBillDialog.Accepted:
            self.load_data(self._budget["month"], self._budget["year"])
            self.data_updated.emit()

    def _on_delete_bill(self, bill_id: int, title: str):
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete bill '{title}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            bill_svc.delete_bill(bill_id)
            self.load_data(self._budget["month"], self._budget["year"])
            self.data_updated.emit()

    def on_month_synced(self, month: int, year: int):
        self.load_data(month, year)
