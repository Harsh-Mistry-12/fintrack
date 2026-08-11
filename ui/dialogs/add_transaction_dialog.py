"""
AddTransactionDialog — PySide6 modern dialog modal.
"""

from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QDoubleSpinBox, QDateEdit, QLineEdit, QCheckBox, QMessageBox
)

import services.category_service as cat_svc
import services.transaction_service as txn_svc
from ui.styles.theme import (
    COLORS, TYPE_META, TRANSACTION_TYPES, PAYMENT_METHODS,
    SAVING_PAYMENT_MODES, INVESTMENT_PAYMENT_MODES, DONATION_PAYMENT_MODES,
    CASHBACK_PAYMENT_MODES, CASHBACK_SOURCES,
    INVESTMENT_TYPES, SAVING_LABELS,
)


class AddTransactionDialog(QDialog):
    def __init__(self, budget_id: int, currency: str = "₹", initial_type: str = "expense", parent=None):
        super().__init__(parent)
        self._budget_id = budget_id
        self._currency = currency
        self._current_type = initial_type

        self.setWindowTitle("New Transaction")
        self.resize(440, 520)
        self.setModal(True)

        self._build_ui()
        self._switch_type(initial_type)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        title = QLabel("New Transaction")
        title.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        root.addWidget(title)

        # Type tabs
        type_row = QHBoxLayout()
        type_row.setSpacing(4)
        self._type_btns = {}
        for t in TRANSACTION_TYPES:
            meta = TYPE_META[t]
            btn = QPushButton(meta["label"])
            btn.setFixedHeight(32)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, typ=t: self._switch_type(typ))
            self._type_btns[t] = btn
            type_row.addWidget(btn)
        root.addLayout(type_row)

        # Form layout
        self._form_layout = QVBoxLayout()
        self._form_layout.setSpacing(10)
        root.addLayout(self._form_layout)
        root.addStretch()

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(36)
        cancel_btn.setStyleSheet(
            f"background-color: {COLORS['BG_HOVER']}; color: {COLORS['TEXT_SECONDARY']}; border-radius: 6px;"
        )
        cancel_btn.clicked.connect(self.reject)

        self._save_btn = QPushButton("Save Transaction")
        self._save_btn.setFixedHeight(36)
        self._save_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self._save_btn)
        root.addLayout(btn_row)

    def _switch_type(self, txn_type: str):
        self._current_type = txn_type
        meta = TYPE_META[txn_type]
        color = meta["color"]

        for t, btn in self._type_btns.items():
            t_meta = TYPE_META[t]
            if t == txn_type:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {t_meta['color']}; color: {t_meta['text_color']}; font-weight: bold; font-size: 11px; border-radius: 6px; padding: 0px 12px; border: none; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {COLORS['BG_INPUT']}; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; border-radius: 6px; padding: 0px 12px; border: 1px solid {COLORS['BORDER']}; }}"
                    f"QPushButton:hover {{ background-color: {COLORS['BG_HOVER']}; color: {COLORS['TEXT_PRIMARY']}; }}"
                )

        self._save_btn.setStyleSheet(
            f"background-color: {color}; color: {meta['text_color']}; font-weight: bold; border-radius: 6px;"
        )

        # Clear layout
        while self._form_layout.count():
            item = self._form_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._entries = {}

        # Amount
        lbl_a = QLabel("Amount *")
        lbl_a.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        sp_a = QDoubleSpinBox()
        sp_a.setRange(0.01, 9999999.99)
        sp_a.setPrefix(f"{self._currency} ")
        self._form_layout.addWidget(lbl_a)
        self._form_layout.addWidget(sp_a)
        self._entries["amount"] = sp_a

        # Expected Amount
        lbl_exp = QLabel("Expected Amount *")
        lbl_exp.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        sp_exp = QDoubleSpinBox()
        sp_exp.setRange(0.00, 9999999.99)
        sp_exp.setPrefix(f"{self._currency} ")
        self._form_layout.addWidget(lbl_exp)
        self._form_layout.addWidget(sp_exp)
        self._entries["expected_amount"] = sp_exp

        # Auto-set expected amount when actual amount is typed for the first time
        sp_a.setProperty("prev_val", 0.0)
        def _on_amt_changed(val):
            prev = sp_a.property("prev_val")
            if sp_exp.value() == 0 or sp_exp.value() == prev:
                sp_exp.setValue(val)
            sp_a.setProperty("prev_val", val)
        sp_a.valueChanged.connect(_on_amt_changed)

        # Date
        lbl_d = QLabel("Date *")
        lbl_d.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        dt_e = QDateEdit(QDate.currentDate())
        dt_e.setCalendarPopup(True)
        self._form_layout.addWidget(lbl_d)
        self._form_layout.addWidget(dt_e)
        self._entries["date"] = dt_e

        if txn_type == "income":
            lbl = QLabel("Source")
            lbl.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb = QComboBox()
            sources = cat_svc.get_all_income_sources()
            for s in sources:
                cb.addItem(s["name"], s["id"])
            self._form_layout.addWidget(lbl)
            self._form_layout.addWidget(cb)
            self._entries["source"] = cb

            lbl_p = QLabel("Account (Deposit To)")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_p = QComboBox()
            cb_p.addItems(PAYMENT_METHODS)
            self._form_layout.addWidget(lbl_p)
            self._form_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "expense":
            lbl_c = QLabel("Category")
            lbl_c.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_c = QComboBox()
            cats = cat_svc.get_all_expense_categories()
            for c in cats:
                cb_c.addItem(c["name"], c["id"])
            self._form_layout.addWidget(lbl_c)
            self._form_layout.addWidget(cb_c)
            self._entries["category"] = cb_c

            lbl_p = QLabel("Payment Method")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_p = QComboBox()
            cb_p.addItems(PAYMENT_METHODS)
            self._form_layout.addWidget(lbl_p)
            self._form_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

            chk_r = QCheckBox("Save as recurring template")
            chk_r.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            self._form_layout.addWidget(chk_r)
            self._entries["recurring"] = chk_r

        elif txn_type in ("saving", "investment"):
            lbl_sub = QLabel("Sub-label / Type")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_sub = QComboBox()
            cb_sub.addItems(SAVING_LABELS if txn_type == "saving" else INVESTMENT_TYPES)
            cb_sub.setEditable(True)
            self._form_layout.addWidget(lbl_sub)
            self._form_layout.addWidget(cb_sub)
            self._entries["sublabel"] = cb_sub

            lbl_p = QLabel("Mode of Saving" if txn_type == "saving" else "Payment Mode")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_p = QComboBox()
            cb_p.addItems(SAVING_PAYMENT_MODES if txn_type == "saving" else INVESTMENT_PAYMENT_MODES)
            self._form_layout.addWidget(lbl_p)
            self._form_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "donation":
            lbl_sub = QLabel("Recipient / Cause")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            le_sub = QLineEdit()
            le_sub.setPlaceholderText("e.g. NGO Name")
            self._form_layout.addWidget(lbl_sub)
            self._form_layout.addWidget(le_sub)
            self._entries["sublabel"] = le_sub

            lbl_p = QLabel("Payment Mode")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_p = QComboBox()
            cb_p.addItems(DONATION_PAYMENT_MODES)
            self._form_layout.addWidget(lbl_p)
            self._form_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        elif txn_type == "cashback":
            lbl_sub = QLabel("Cashback Source / Description")
            lbl_sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_sub = QComboBox()
            cb_sub.addItems(CASHBACK_SOURCES)
            cb_sub.setEditable(True)
            self._form_layout.addWidget(lbl_sub)
            self._form_layout.addWidget(cb_sub)
            self._entries["sublabel"] = cb_sub

            lbl_p = QLabel("Deposit To / Account")
            lbl_p.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
            cb_p = QComboBox()
            cb_p.addItems(CASHBACK_PAYMENT_MODES)
            self._form_layout.addWidget(lbl_p)
            self._form_layout.addWidget(cb_p)
            self._entries["payment"] = cb_p

        # Bank Account / Credit Card Selector for ALL forms
        lbl_b = QLabel("Bank / Credit Card Name")
        lbl_b.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        cb_b = QComboBox()
        cb_b.addItem("None / Select Bank", None)
        banks = cat_svc.get_all_bank_accounts()
        for b in banks:
            cb_b.addItem(b["name"], b["name"])
        self._form_layout.addWidget(lbl_b)
        self._form_layout.addWidget(cb_b)
        self._entries["bank_name"] = cb_b

        # Notes
        lbl_n = QLabel("Notes")
        lbl_n.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        le_n = QLineEdit()
        le_n.setPlaceholderText("Optional notes...")
        self._form_layout.addWidget(lbl_n)
        self._form_layout.addWidget(le_n)
        self._entries["notes"] = le_n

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

        if self._current_type == "income":
            src_id = self._entries["source"].currentData()
            payment = self._entries["payment"].currentText()
        elif self._current_type == "expense":
            cat_id = self._entries["category"].currentData()
            payment = self._entries["payment"].currentText()
            is_rec = self._entries["recurring"].isChecked()
        elif self._current_type in ("saving", "investment", "cashback"):
            sublabel = self._entries["sublabel"].currentText().strip() or None if hasattr(self._entries["sublabel"], "currentText") else self._entries["sublabel"].text().strip() or None
            payment = self._entries["payment"].currentText()
        elif self._current_type == "donation":
            sublabel = self._entries["sublabel"].text().strip() or None
            payment = self._entries["payment"].currentText()

        bank_name = self._entries["bank_name"].currentData()
        notes = self._entries["notes"].text().strip() or None
        expected_amt = self._entries["expected_amount"].value()

        try:
            txn_svc.add_transaction(
                budget_id=self._budget_id,
                txn_type=self._current_type,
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
            if is_rec and self._current_type == "expense":
                cat_svc.add_recurring_template(
                    description=notes or "Recurring expense",
                    txn_type="expense",
                    amount=amt,
                    category_id=cat_id,
                    payment_method=payment,
                )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
