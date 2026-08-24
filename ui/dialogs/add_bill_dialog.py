"""
AddBillDialog — Modal dialog to add or edit a monthly bill entry with payment tracking.
"""

from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit, QPushButton,
    QFormLayout, QMessageBox, QCheckBox
)

from ui.styles.theme import COLORS, PAYMENT_METHODS
import services.bill_service as bill_svc
import services.category_service as cat_svc


class AddBillDialog(QDialog):
    def __init__(self, budget_id: int, bill_id: int | None = None, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._budget_id = budget_id
        self._bill_id = bill_id
        self._currency = currency

        title_str = "Edit Bill Details" if bill_id else "Add New Bill Item"
        self.setWindowTitle(title_str)
        self.setFixedWidth(480)
        self.setStyleSheet(
            f"QDialog {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
            f"QLabel {{ color: {COLORS['TEXT_PRIMARY']}; font-size: 12px; }}"
            f"QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit {{"
            f"  background-color: {COLORS['BG_INPUT']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 6px;"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"  padding: 6px 10px;"
            f"}}"
            f"QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus {{"
            f"  border: 1px solid {COLORS['ACCENT']};"
            f"}}"
        )

        self._build_ui(title_str)

        if self._bill_id:
            self._load_existing_data()

    def _build_ui(self, title_str: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        hdr = QLabel(title_str)
        hdr.setFont(QFont("Segoe UI", 16, QFont.Bold))
        hdr.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        layout.addWidget(hdr)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # 1. Bill Title
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("e.g. Electricity Bill / House Rent / Credit Card")
        form.addRow("Bill Title *:", self._title_edit)

        # 2. Category
        self._cat_combo = QComboBox()
        self._cat_combo.addItem("Uncategorized", userData=None)
        cats = cat_svc.get_all_expense_categories()
        for c in cats:
            self._cat_combo.addItem(c["name"], userData=c["id"])
        form.addRow("Category:", self._cat_combo)

        # 3. Bill Amount
        self._amount_spin = QDoubleSpinBox()
        self._amount_spin.setRange(0.0, 100000000.0)
        self._amount_spin.setPrefix(f"{self._currency} ")
        self._amount_spin.setDecimals(2)
        form.addRow("Amount Due *:", self._amount_spin)

        # 4. Due Date
        self._due_date_edit = QDateEdit()
        self._due_date_edit.setCalendarPopup(True)
        self._due_date_edit.setDisplayFormat("yyyy-MM-dd")
        self._due_date_edit.setDate(QDate.currentDate())
        form.addRow("Due Date *:", self._due_date_edit)

        # 5. Is Paid Checkbox
        self._paid_chk = QCheckBox("Mark as Paid")
        self._paid_chk.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; font-weight: bold; border: none;")
        self._paid_chk.toggled.connect(self._on_paid_toggled)
        form.addRow("Payment Status:", self._paid_chk)

        # 6. Paid Date
        self._paid_date_edit = QDateEdit()
        self._paid_date_edit.setCalendarPopup(True)
        self._paid_date_edit.setDisplayFormat("yyyy-MM-dd")
        self._paid_date_edit.setDate(QDate.currentDate())
        self._paid_date_edit.setEnabled(False)
        form.addRow("Paid Date:", self._paid_date_edit)

        # 7. Payment Method
        self._pay_method_combo = QComboBox()
        self._pay_method_combo.addItem("N/A / None", None)
        for pm in PAYMENT_METHODS:
            self._pay_method_combo.addItem(pm, pm)
        form.addRow("Payment Method:", self._pay_method_combo)

        # 8. Bank Account
        self._bank_combo = QComboBox()
        self._bank_combo.addItem("None / Select Account", None)
        banks = cat_svc.get_all_bank_accounts()
        for b in banks:
            self._bank_combo.addItem(b["name"], b["name"])
        self._bank_combo.currentIndexChanged.connect(self._on_bank_combo_changed)
        form.addRow("Bank / Credit Card:", self._bank_combo)

        # 9. Notes
        self._notes_edit = QTextEdit()
        self._notes_edit.setFixedHeight(60)
        self._notes_edit.setPlaceholderText("Optional notes or reference numbers...")
        form.addRow("Notes:", self._notes_edit)

        layout.addLayout(form)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setFixedHeight(36)
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save Bill")
        btn_save.setFixedHeight(36)
        btn_save.setFont(QFont("Segoe UI", 10, QFont.Bold))
        btn_save.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 18px;"
        )
        btn_save.clicked.connect(self._on_save)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)

        layout.addLayout(btn_row)

    def _on_bank_combo_changed(self, index: int):
        bank_name = self._bank_combo.currentData()
        if not bank_name:
            return
        bn_lower = bank_name.lower()
        if "card" in bn_lower or "flipkart" in bn_lower or "freedom" in bn_lower:
            idx = self._pay_method_combo.findData("Credit Card")
            if idx >= 0:
                self._pay_method_combo.setCurrentIndex(idx)
        elif "cash" in bn_lower:
            idx = self._pay_method_combo.findData("Cash")
            if idx >= 0:
                self._pay_method_combo.setCurrentIndex(idx)
        else:
            idx = self._pay_method_combo.findData("Bank")
            if idx >= 0:
                self._pay_method_combo.setCurrentIndex(idx)

    def _on_paid_toggled(self, checked: bool):
        self._paid_date_edit.setEnabled(checked)

    def _load_existing_data(self):
        bills = bill_svc.get_bills(self._budget_id)
        b = next((x for x in bills if x["id"] == self._bill_id), None)
        if not b:
            return

        self._title_edit.setText(b["title"])
        self._amount_spin.setValue(b["amount"])

        if b["category_id"]:
            idx = self._cat_combo.findData(b["category_id"])
            if idx >= 0:
                self._cat_combo.setCurrentIndex(idx)

        if b["due_date"]:
            self._due_date_edit.setDate(QDate(b["due_date"].year, b["due_date"].month, b["due_date"].day))

        self._paid_chk.setChecked(b["is_paid"])
        if b["is_paid"] and b["paid_date"]:
            self._paid_date_edit.setDate(QDate(b["paid_date"].year, b["paid_date"].month, b["paid_date"].day))

        if b["payment_method"]:
            idx = self._pay_method_combo.findData(b["payment_method"])
            if idx >= 0:
                self._pay_method_combo.setCurrentIndex(idx)

        if b["bank_name"]:
            idx = self._bank_combo.findData(b["bank_name"])
            if idx >= 0:
                self._bank_combo.setCurrentIndex(idx)

        self._notes_edit.setText(b["notes"])

    def _on_save(self):
        title = self._title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "Validation Error", "Please enter a bill title.")
            return

        amt = self._amount_spin.value()

        qd_due = self._due_date_edit.date()
        due_dt = date(qd_due.year(), qd_due.month(), qd_due.day())

        is_paid = self._paid_chk.isChecked()
        paid_dt = None
        if is_paid:
            qd_paid = self._paid_date_edit.date()
            paid_dt = date(qd_paid.year(), qd_paid.month(), qd_paid.day())

        cat_id = self._cat_combo.currentData()
        pay_method = self._pay_method_combo.currentData()
        bank_name = self._bank_combo.currentData()
        notes = self._notes_edit.toPlainText().strip()

        try:
            if self._bill_id:
                bill_svc.update_bill(
                    self._bill_id,
                    title=title,
                    amount=amt,
                    due_date=due_dt,
                    category_id=cat_id,
                    is_paid=is_paid,
                    paid_date=paid_dt,
                    payment_method=pay_method,
                    bank_name=bank_name,
                    notes=notes,
                )
            else:
                bill_svc.add_bill(
                    budget_id=self._budget_id,
                    title=title,
                    amount=amt,
                    due_date=due_dt,
                    category_id=cat_id,
                    is_paid=is_paid,
                    paid_date=paid_dt,
                    payment_method=pay_method,
                    bank_name=bank_name,
                    notes=notes,
                )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Failed to save bill:\n{exc}")
