"""
TransactionsView — PySide6 modern split view layout with Table & Sections Form.
"""

from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, Signal, QDate
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QCheckBox,
    QScrollArea, QFrame, QMessageBox, QAbstractItemView, QDoubleSpinBox, QDateEdit,
    QFileDialog
)

import services.budget_service as bgt_svc
import services.transaction_service as txn_svc
import services.category_service as cat_svc
import services.export_service as exp_svc
import services.bill_service as bill_svc
from ui.dialogs.add_transaction_dialog import AddTransactionDialog
from ui.styles.theme import (
    COLORS, TYPE_META, TRANSACTION_TYPES, PAYMENT_METHODS,
    SAVING_PAYMENT_MODES, INVESTMENT_PAYMENT_MODES, DONATION_PAYMENT_MODES,
    CASHBACK_PAYMENT_MODES, CASHBACK_SOURCES,
    INVESTMENT_TYPES, SAVING_LABELS,
)


class TransactionsView(QWidget):
    month_changed = Signal(int, int)
    data_updated = Signal()

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._budget = None
        self._active_type = "expense"
        self._edit_txn_id = None
        self.setObjectName("TransactionsView")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # ── TOP TOOLBAR ───────────────────────────────────────────────────────
        toolbar = QFrame()
        toolbar.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 10px; }}"
        )
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(10, 8, 10, 8)
        tb_layout.setSpacing(8)

        # Left: Type Tabs
        self._type_btns = {}
        for t in TRANSACTION_TYPES:
            meta = TYPE_META[t]
            btn = QPushButton(meta["label"])
            btn.setFixedHeight(32)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, typ=t: self._switch_type(typ))
            self._type_btns[t] = btn
            tb_layout.addWidget(btn)

        tb_layout.addSpacing(10)

        # Center: Search & Category Filter
        self._search_ent = QLineEdit()
        self._search_ent.setPlaceholderText("Search...")
        self._search_ent.setFixedWidth(160)
        self._search_ent.textChanged.connect(self._load_table)
        tb_layout.addWidget(self._search_ent)

        self._cat_filter = QComboBox()
        self._cat_filter.setFixedWidth(130)
        self._cat_filter.currentIndexChanged.connect(self._load_table)
        tb_layout.addWidget(self._cat_filter)

        tb_layout.addStretch()

        # Right: Month selector, Export, Import, New
        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(140)
        self._month_combo.currentIndexChanged.connect(self._on_month_changed_slot)
        tb_layout.addWidget(self._month_combo)

        exp_btn = QPushButton("⬇ Export")
        exp_btn.setFixedHeight(32)
        exp_btn.clicked.connect(self._export_csv)
        tb_layout.addWidget(exp_btn)

        imp_btn = QPushButton("⬆ Import")
        imp_btn.setFixedHeight(32)
        imp_btn.clicked.connect(self._import_csv)
        tb_layout.addWidget(imp_btn)

        new_btn = QPushButton("+ New")
        new_btn.setFixedHeight(32)
        new_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        new_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 12px;"
        )
        new_btn.clicked.connect(self._open_new_modal)
        tb_layout.addWidget(new_btn)

        root.addWidget(toolbar)

        # ── BULK ACTIONS BAR ──────────────────────────────────────────────────
        self._bulk_bar = QFrame()
        self._bulk_bar.setVisible(False)
        self._bulk_bar.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['ACCENT_MUTED']}; border: 1px solid {COLORS['ACCENT']}; border-radius: 6px; }}"
        )
        bb_layout = QHBoxLayout(self._bulk_bar)
        bb_layout.setContentsMargins(12, 6, 12, 6)

        self._bulk_lbl = QLabel("0 items selected")
        self._bulk_lbl.setStyleSheet(f"border: none; font-weight: bold; color: {COLORS['TEXT_PRIMARY']};")
        bb_layout.addWidget(self._bulk_lbl)
        bb_layout.addStretch()

        b_del = QPushButton("Delete Selected")
        b_del.setFixedHeight(28)
        b_del.setStyleSheet(
            f"background-color: {COLORS['COLOR_EXPENSE']}; color: #ffffff; border-radius: 4px; padding: 0 10px;"
        )
        b_del.clicked.connect(self._bulk_delete)
        bb_layout.addWidget(b_del)

        root.addWidget(self._bulk_bar)

        # ── MAIN BODY: SPLIT LAYOUT (65% Table / 35% Form) ───────────────────
        body = QHBoxLayout()
        body.setSpacing(14)

        # Left 65%: Table
        tbl_card = QFrame()
        tbl_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        tc_layout = QVBoxLayout(tbl_card)
        tc_layout.setContentsMargins(10, 10, 10, 10)

        self._table = QTableWidget(0, 8)
        self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Category", "Account", "Expected", "Actual", "Difference"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(6, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(7, QHeaderView.Interactive)
        self._table.setColumnWidth(0, 32)
        self._table.setColumnWidth(1, 95)
        self._table.setColumnWidth(3, 110)
        self._table.setColumnWidth(4, 100)
        self._table.setColumnWidth(5, 90)
        self._table.setColumnWidth(6, 90)
        self._table.setColumnWidth(7, 90)
        self._table.verticalHeader().setDefaultSectionSize(46)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)
        self._table.cellClicked.connect(self._on_cell_clicked)

        tc_layout.addWidget(self._table)

        # ── TOTAL SUMMARY FOOTER BAR ──────────────────────────────────────────
        sum_frame = QFrame()
        sum_frame.setFixedHeight(38)
        sum_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_INPUT']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        sf_layout = QHBoxLayout(sum_frame)
        sf_layout.setContentsMargins(12, 4, 12, 4)
        sf_layout.setSpacing(16)

        self._lbl_total_count = QLabel("Total Items: 0")
        self._lbl_total_count.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self._lbl_total_count.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']};")
        sf_layout.addWidget(self._lbl_total_count)

        sf_layout.addStretch()

        self._lbl_total_exp = QLabel("Total Expected: ₹0.00")
        self._lbl_total_exp.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_exp.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

        self._lbl_total_act = QLabel("Total Actual: ₹0.00")
        self._lbl_total_act.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_act.setStyleSheet(f"border: none; color: {COLORS['ACCENT']};")

        self._lbl_total_diff = QLabel("Total Difference: ₹0.00")
        self._lbl_total_diff.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_diff.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

        sf_layout.addWidget(self._lbl_total_exp)
        sf_layout.addWidget(self._lbl_total_act)
        sf_layout.addWidget(self._lbl_total_diff)

        tc_layout.addWidget(sum_frame)
        body.addWidget(tbl_card, stretch=65)

        # Right 35%: Form
        self._form_card = QFrame()
        self._form_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        fc_layout = QVBoxLayout(self._form_card)
        fc_layout.setContentsMargins(16, 14, 16, 16)
        fc_layout.setSpacing(10)

        self._form_title = QLabel("Add Expense")
        self._form_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self._form_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        fc_layout.addWidget(self._form_title)

        # Scrollable form layout
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        form_widget = QWidget()
        self._form_body_layout = QVBoxLayout(form_widget)
        self._form_body_layout.setContentsMargins(0, 0, 0, 0)
        self._form_body_layout.setSpacing(10)
        scroll.setWidget(form_widget)

        fc_layout.addWidget(scroll)

        # Sticky Actions
        self._save_btn = QPushButton("Save Transaction")
        self._save_btn.setFixedHeight(38)
        self._save_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._save_btn.clicked.connect(self._on_save)
        fc_layout.addWidget(self._save_btn)

        row_b2 = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(self._cancel_edit)
        reset_btn = QPushButton("Reset")
        reset_btn.setFixedHeight(32)
        reset_btn.clicked.connect(self._reset_form)

        row_b2.addWidget(cancel_btn)
        row_b2.addWidget(reset_btn)
        fc_layout.addLayout(row_b2)

        body.addWidget(self._form_card, stretch=35)
        root.addLayout(body)

        self._switch_type("expense")

    def _switch_type(self, txn_type: str):
        self._active_type = txn_type
        self._edit_txn_id = None

        meta = TYPE_META[txn_type]
        color = meta["color"]

        for t, btn in self._type_btns.items():
            t_meta = TYPE_META[t]
            if t == txn_type:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {t_meta['color']}; color: {t_meta['text_color']}; font-weight: bold; font-size: 11px; border-radius: 6px; padding: 0px 16px; border: none; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {COLORS['BG_INPUT']}; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border-radius: 6px; padding: 0px 16px; border: 1px solid {COLORS['BORDER']}; }}"
                    f"QPushButton:hover {{ background-color: {COLORS['BG_HOVER']}; color: {COLORS['TEXT_PRIMARY']}; }}"
                )

        self._form_title.setText(f"Add {meta['label']}")
        self._save_btn.setStyleSheet(f"background-color: {color}; color: {meta['text_color']}; font-weight: bold; border-radius: 6px;")

        # Clear form
        while self._form_body_layout.count():
            item = self._form_body_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._entries = {}

        # Basic Info
        s1 = QLabel("Basic Information")
        s1.setStyleSheet(f"color: {COLORS['ACCENT']}; font-weight: bold; font-size: 12px; border: none;")
        self._form_body_layout.addWidget(s1)

        lbl_a = QLabel("Amount *")
        lbl_a.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        sp_a = QDoubleSpinBox()
        sp_a.setRange(0.01, 9999999.99)
        sp_a.setPrefix(f"{self._currency} ")
        self._form_body_layout.addWidget(lbl_a)
        self._form_body_layout.addWidget(sp_a)
        self._entries["amount"] = sp_a

        # Expected Amount
        lbl_exp = QLabel("Expected Amount *")
        lbl_exp.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        sp_exp = QDoubleSpinBox()
        sp_exp.setRange(0.00, 9999999.99)
        sp_exp.setPrefix(f"{self._currency} ")
        self._form_body_layout.addWidget(lbl_exp)
        self._form_body_layout.addWidget(sp_exp)
        self._entries["expected_amount"] = sp_exp

        # Auto-set expected amount when actual amount is typed for the first time
        sp_a.setProperty("prev_val", 0.0)
        def _on_amt_changed(val):
            prev = sp_a.property("prev_val")
            if sp_exp.value() == 0 or sp_exp.value() == prev:
                sp_exp.setValue(val)
            sp_a.setProperty("prev_val", val)
        sp_a.valueChanged.connect(_on_amt_changed)

        lbl_d = QLabel("Date *")
        lbl_d.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        dt_e = QDateEdit(QDate.currentDate())
        dt_e.setCalendarPopup(True)
        self._form_body_layout.addWidget(lbl_d)
        self._form_body_layout.addWidget(dt_e)
        self._entries["date"] = dt_e

        if txn_type == "income":
            lbl_s = QLabel("Source")
            lbl_s.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_s = QComboBox()
            sources = cat_svc.get_all_income_sources()
            for s in sources:
                cb_s.addItem(s["name"], s["id"])
            self._form_body_layout.addWidget(lbl_s)
            self._form_body_layout.addWidget(cb_s)
            self._entries["source"] = cb_s

            lbl_p = QLabel("Account (Deposit To)")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_p = QComboBox()
            cb_p.addItems(PAYMENT_METHODS)
            self._form_body_layout.addWidget(lbl_p)
            self._form_body_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "expense":
            lbl_c = QLabel("Category")
            lbl_c.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_c = QComboBox()
            cats = cat_svc.get_all_expense_categories()
            for c in cats:
                cb_c.addItem(c["name"], c["id"])
            self._form_body_layout.addWidget(lbl_c)
            self._form_body_layout.addWidget(cb_c)
            self._entries["category"] = cb_c

            lbl_p = QLabel("Payment Method")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_p = QComboBox()
            cb_p.addItems(PAYMENT_METHODS)
            self._form_body_layout.addWidget(lbl_p)
            self._form_body_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type in ("saving", "investment"):
            lbl_sub = QLabel("Sub-label / Type")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_sub = QComboBox()
            cb_sub.addItems(SAVING_LABELS if txn_type == "saving" else INVESTMENT_TYPES)
            cb_sub.setEditable(True)
            self._form_body_layout.addWidget(lbl_sub)
            self._form_body_layout.addWidget(cb_sub)
            self._entries["sublabel"] = cb_sub

            lbl_p = QLabel("Mode of Saving" if txn_type == "saving" else "Payment Mode")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_p = QComboBox()
            cb_p.addItems(SAVING_PAYMENT_MODES if txn_type == "saving" else INVESTMENT_PAYMENT_MODES)
            self._form_body_layout.addWidget(lbl_p)
            self._form_body_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "donation":
            lbl_sub = QLabel("Recipient / Cause")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            le_sub = QLineEdit()
            le_sub.setPlaceholderText("e.g. NGO Name")
            self._form_body_layout.addWidget(lbl_sub)
            self._form_body_layout.addWidget(le_sub)
            self._entries["sublabel"] = le_sub

            lbl_p = QLabel("Payment Mode")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_p = QComboBox()
            cb_p.addItems(DONATION_PAYMENT_MODES)
            self._form_body_layout.addWidget(lbl_p)
            self._form_body_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "cashback":
            lbl_sub = QLabel("Cashback Source / Description")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_sub = QComboBox()
            cb_sub.addItems(CASHBACK_SOURCES)
            cb_sub.setEditable(True)
            self._form_body_layout.addWidget(lbl_sub)
            self._form_body_layout.addWidget(cb_sub)
            self._entries["sublabel"] = cb_sub

            lbl_p = QLabel("Deposit To / Account")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            cb_p = QComboBox()
            cb_p.addItems(CASHBACK_PAYMENT_MODES)
            self._form_body_layout.addWidget(lbl_p)
            self._form_body_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        # Bank Account / Credit Card Selector for ALL forms
        lbl_b = QLabel("Bank / Credit Card Name")
        lbl_b.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        cb_b = QComboBox()
        cb_b.addItem("None / Select Bank", None)
        banks = cat_svc.get_all_bank_accounts()
        for b in banks:
            cb_b.addItem(b["name"], b["name"])
        self._form_body_layout.addWidget(lbl_b)
        self._form_body_layout.addWidget(cb_b)
        self._entries["bank_name"] = cb_b

        # Optional Info
        s2 = QLabel("Optional")
        s2.setStyleSheet(f"color: {COLORS['ACCENT']}; font-weight: bold; font-size: 12px; border: none;")
        self._form_body_layout.addWidget(s2)

        lbl_n = QLabel("Notes")
        lbl_n.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
        le_n = QLineEdit()
        le_n.setPlaceholderText("Optional notes...")
        self._form_body_layout.addWidget(lbl_n)
        self._form_body_layout.addWidget(le_n)
        self._entries["notes"] = le_n

        if txn_type == "expense":
            chk_r = QCheckBox("Save as recurring template")
            chk_r.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border: none;")
            self._form_body_layout.addWidget(chk_r)
            self._entries["recurring"] = chk_r

        self._load_table()

    def _load_table(self):
        if not self._budget: return
        self._table.setRowCount(0)

        # Update column headers based on active tab
        if self._active_type == "expense":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Category", "Account", "Expected", "Actual", "Difference"])
        elif self._active_type == "income":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Source", "Account", "Expected", "Actual", "Difference"])
        elif self._active_type == "saving":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Saving Goal", "Account", "Expected", "Actual", "Difference"])
        elif self._active_type == "investment":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Investment Type", "Account", "Expected", "Actual", "Difference"])
        elif self._active_type == "donation":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Recipient / Cause", "Account", "Expected", "Actual", "Difference"])
        elif self._active_type == "cashback":
            self._table.setHorizontalHeaderLabels(["", "Date", "Note", "Cashback Source", "Account", "Expected", "Actual", "Difference"])

        txns = txn_svc.get_transactions(budget_id=self._budget["id"], txn_type=self._active_type)
        self._current_txns = txns

        # Category filter update
        if self._active_type == "expense":
            self._cat_filter.blockSignals(True)
            self._cat_filter.clear()
            self._cat_filter.addItem("All Categories")
            cats = list(set(t["category_name"] for t in txns if t["category_name"]))
            self._cat_filter.addItems(cats)
            self._cat_filter.blockSignals(False)

        cat_filter_val = self._cat_filter.currentText()
        search_term = self._search_ent.text().strip().lower()
        color = TYPE_META[self._active_type]["color"]

        total_count = 0
        total_exp = 0.0
        total_act = 0.0
        total_diff = 0.0

        for t in txns:
            if cat_filter_val != "All Categories" and t.get("category_name") != cat_filter_val:
                continue
            if search_term:
                haystack = f"{t['notes']} {t['category_name']} {t['source_name']} {t['sub_label']} {t['payment_method']} {t['bank_name']}".lower()
                if search_term not in haystack:
                    continue

            total_count += 1
            row = self._table.rowCount()
            self._table.insertRow(row)

            # Checkbox item
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk_item.setCheckState(Qt.Unchecked)
            chk_item.setData(Qt.UserRole, t["id"])
            self._table.setItem(row, 0, chk_item)

            cat_or_src = t["category_name"] or t["source_name"] or t["sub_label"] or t["type"].title()
            notes_str = t["notes"] or f"({cat_or_src})"
            pay_str = t["payment_method"] or "N/A"
            if t["bank_name"]:
                pay_str += f" ({t['bank_name']})"

            expected = float(t.get("expected_amount") or 0.0)
            actual = float(t["amount"])
            if t["type"] in ("income", "cashback"):
                diff = actual - expected
            else:
                diff = expected - actual

            total_exp += expected
            total_act += actual
            total_diff += diff

            diff_color = COLORS["TEXT_PRIMARY"]
            sign = ""
            if diff > 0:
                diff_color = COLORS["COLOR_INCOME"]
                sign = "+"
            elif diff < 0:
                diff_color = COLORS["COLOR_EXPENSE"]
                sign = "-"

            item_exp = QTableWidgetItem(f"{self._currency}{expected:,.2f}")
            item_act = QTableWidgetItem(f"{self._currency}{actual:,.2f}")
            item_diff = QTableWidgetItem(f"{sign}{self._currency}{abs(diff):,.2f}")

            item_exp.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_act.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_diff.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            item_act.setForeground(QColor(color))
            item_diff.setForeground(QColor(diff_color))

            items = [
                QTableWidgetItem(t["date_str"]),
                QTableWidgetItem(notes_str),
                QTableWidgetItem(cat_or_src),
                QTableWidgetItem(pay_str),
                item_exp,
                item_act,
                item_diff
            ]

            for col_idx, item in enumerate(items, start=1):
                item.setData(Qt.UserRole, t["id"])
                self._table.setItem(row, col_idx, item)

        self._lbl_total_count.setText(f"Total Items: {total_count}")
        self._lbl_total_exp.setText(f"Total Expected: {self._currency}{total_exp:,.2f}")
        self._lbl_total_act.setText(f"Total Actual: {self._currency}{total_act:,.2f}")

        diff_sign = "+" if total_diff > 0 else ("-" if total_diff < 0 else "")
        diff_color = COLORS["COLOR_INCOME"] if total_diff > 0 else (COLORS["COLOR_EXPENSE"] if total_diff < 0 else COLORS["TEXT_PRIMARY"])
        self._lbl_total_diff.setText(f"Total Difference: {diff_sign}{self._currency}{abs(total_diff):,.2f}")
        self._lbl_total_diff.setStyleSheet(f"border: none; font-weight: bold; color: {diff_color};")

    def _on_cell_clicked(self, row: int, col: int):
        if col == 0:
            # Toggle bulk selection
            self._update_bulk_selection()
            return

        item = self._table.item(row, 1)
        if not item: return
        tid = item.data(Qt.UserRole)
        txn = next((t for t in self._current_txns if t["id"] == tid), None)
        if not txn: return

        self._edit_txn_id = tid
        self._form_title.setText(f"Edit {TYPE_META[self._active_type]['label']}")

        e = self._entries
        e["amount"].setValue(txn["amount"])
        if "expected_amount" in e:
            e["expected_amount"].setValue(txn.get("expected_amount", 0.0))
        qd = QDate(txn["date"].year, txn["date"].month, txn["date"].day)
        e["date"].setDate(qd)
        e["notes"].setText(txn["notes"] or "")

        if self._active_type == "income" and txn.get("source_id"):
            idx = e["source"].findData(txn["source_id"])
            if idx >= 0: e["source"].setCurrentIndex(idx)
        elif self._active_type == "expense" and txn.get("category_id"):
            idx = e["category"].findData(txn["category_id"])
            if idx >= 0: e["category"].setCurrentIndex(idx)
        elif self._active_type in ("saving", "investment", "donation", "cashback") and txn.get("sub_label"):
            if "sublabel" in e:
                if hasattr(e["sublabel"], "setCurrentText"):
                    e["sublabel"].setCurrentText(txn["sub_label"])
                else:
                    e["sublabel"].setText(txn["sub_label"])

        # Populate Payment Method for per-record edit
        if "payment" in e and txn.get("payment_method"):
            idx = e["payment"].findText(txn["payment_method"])
            if idx >= 0: e["payment"].setCurrentIndex(idx)

        # Populate Bank / Credit Card Name for per-record edit
        if "bank_name" in e and txn.get("bank_name"):
            idx = e["bank_name"].findData(txn["bank_name"])
            if idx >= 0: e["bank_name"].setCurrentIndex(idx)

    def _update_bulk_selection(self):
        selected_ids = []
        for r in range(self._table.rowCount()):
            item = self._table.item(r, 0)
            if item and item.checkState() == Qt.Checked:
                selected_ids.append(item.data(Qt.UserRole))

        self._selected_txn_ids = selected_ids
        if selected_ids:
            self._bulk_lbl.setText(f"{len(selected_ids)} item(s) selected")
            self._bulk_bar.setVisible(True)
        else:
            self._bulk_bar.setVisible(False)

    def _bulk_delete(self):
        if not hasattr(self, "_selected_txn_ids") or not self._selected_txn_ids: return
        if QMessageBox.question(self, "Delete", f"Delete {len(self._selected_txn_ids)} selected items?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            txn_svc.bulk_delete_transactions(self._selected_txn_ids)
            self._bulk_bar.setVisible(False)
            self._load_table()
            self.data_updated.emit()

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

        self._load_table()

    def _on_save(self):
        amt = self._entries["amount"].value()
        if amt <= 0:
            QMessageBox.warning(self, "Validation", "Please enter a valid positive amount.")
            return

        qd = self._entries["date"].date()
        txn_date = date(qd.year(), qd.month(), qd.day())

        cat_id = None
        src_id = None
        sublabel = None
        payment = None
        is_rec = False

        if self._active_type == "income":
            src_id = self._entries["source"].currentData()
            payment = self._entries["payment"].currentText()
        elif self._active_type == "expense":
            cat_id = self._entries["category"].currentData()
            payment = self._entries["payment"].currentText()
            is_rec = self._entries.get("recurring") and self._entries["recurring"].isChecked()
        elif self._active_type in ("saving", "investment", "cashback"):
            sublabel = self._entries["sublabel"].currentText().strip() or None if hasattr(self._entries["sublabel"], "currentText") else self._entries["sublabel"].text().strip() or None
            payment = self._entries["payment"].currentText()
        elif self._active_type == "donation":
            sublabel = self._entries["sublabel"].text().strip() or None
            payment = self._entries["payment"].currentText()

        bank_name = self._entries["bank_name"].currentData()
        notes = self._entries["notes"].text().strip() or None
        expected_amt = self._entries["expected_amount"].value()

        try:
            if self._edit_txn_id:
                txn_svc.update_transaction(
                    self._edit_txn_id,
                    amount=amt,
                    expected_amount=expected_amt,
                    date=txn_date,
                    category_id=cat_id,
                    source_id=src_id,
                    sub_label=sublabel,
                    payment_method=payment,
                    bank_name=bank_name,
                    notes=notes,
                )
            else:
                txn_svc.add_transaction(
                    budget_id=self._budget["id"],
                    txn_type=self._active_type,
                    amount=amt,
                    txn_date=txn_date,
                    category_id=cat_id,
                    source_id=src_id,
                    sub_label=sublabel,
                    payment_method=payment,
                    bank_name=bank_name,
                    notes=notes,
                    is_recurring=is_rec,
                    expected_amount=expected_amt,
                )
                if is_rec and self._active_type == "expense":
                    cat_svc.add_recurring_template(
                        description=notes or "Recurring expense",
                        txn_type="expense",
                        amount=amt,
                        category_id=cat_id,
                        payment_method=payment,
                    )
            if self._active_type == "expense" and self._budget:
                bill_svc.sync_expense_debts_to_bills(self._budget["id"])
            self._cancel_edit()
            self._load_table()
            self.data_updated.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _cancel_edit(self):
        self._edit_txn_id = None
        self._form_title.setText(f"Add {TYPE_META[self._active_type]['label']}")
        self._reset_form()

    def _reset_form(self):
        if not hasattr(self, "_entries"): return
        e = self._entries
        if "amount" in e: e["amount"].setValue(0)
        if "date" in e: e["date"].setDate(QDate.currentDate())
        if "notes" in e: e["notes"].clear()

    def _on_month_changed_slot(self, index: int):
        if index < 0: return
        m, y = self._month_combo.itemData(index)
        self._budget = bgt_svc.get_or_create_budget(m, y)
        self._load_table()
        self.month_changed.emit(m, y)

    def _open_new_modal(self):
        if not self._budget: return
        dlg = AddTransactionDialog(budget_id=self._budget["id"], currency=self._currency, parent=self)
        if dlg.exec():
            self._load_table()
            self.data_updated.emit()

    def _export_csv(self):
        if not self._budget:
            return
        default_name = f"transactions_{self._budget['month']}_{self._budget['year']}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export Transactions CSV", default_name, "CSV Files (*.csv)")
        if path:
            try:
                txns = txn_svc.get_transactions(budget_id=self._budget["id"], txn_type=self._active_type)
                count = exp_svc.export_transactions_csv(txns, path)
                QMessageBox.information(self, "Export Complete", f"Exported {count} transaction(s) to CSV:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Failed", str(exc))

    def _import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Transactions CSV", "", "CSV Files (*.csv)")
        if path:
            try:
                imported, errors = exp_svc.import_transactions_csv(path)
                err_msg = f"\n\nErrors encountered:\n" + "\n".join(errors[:5]) if errors else ""
                QMessageBox.information(self, "Import Complete", f"Successfully imported {imported} transaction(s).{err_msg}")
                self._load_table()
                self.data_updated.emit()
            except Exception as exc:
                QMessageBox.critical(self, "Import Failed", str(exc))

    def _refresh_categories(self):
        if "category" in self._entries:
            cb = self._entries["category"]
            cb.clear()
            for c in cat_svc.get_all_expense_categories():
                cb.addItem(c["name"], c["id"])

    def _refresh_sources(self):
        if "source" in self._entries:
            cb = self._entries["source"]
            cb.clear()
            for s in cat_svc.get_all_income_sources():
                cb.addItem(s["name"], s["id"])

    def on_month_synced(self, month: int, year: int):
        self.load_data(month, year)
