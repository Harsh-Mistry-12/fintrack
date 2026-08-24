"""
AddAccountDialog — Modal dialog to add or edit a Bank Account or Credit Card.
"""

from __future__ import annotations

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QDoubleSpinBox, QPushButton, QFormLayout, QMessageBox
)

from ui.styles.theme import COLORS
import services.account_service as acc_svc


class AddAccountDialog(QDialog):
    def __init__(
        self,
        budget_id: int,
        account_id: Optional[int] = None,
        account_name: str = "",
        account_type: str = "bank",
        opening_balance: float = 0.0,
        currency: str = "₹",
        parent=None,
    ):
        super().__init__(parent)
        self._budget_id = budget_id
        self._account_id = account_id
        self._currency = currency

        is_edit = account_id is not None
        title_str = "Edit Account" if is_edit else "Add New Bank / Card Account"
        self.setWindowTitle(title_str)
        self.setFixedWidth(440)
        self.setStyleSheet(
            f"QDialog {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
            f"QLabel {{ color: {COLORS['TEXT_PRIMARY']}; font-size: 12px; }}"
            f"QLineEdit, QComboBox, QDoubleSpinBox {{"
            f"  background-color: {COLORS['BG_INPUT']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 6px;"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"  padding: 6px 10px;"
            f"}}"
            f"QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{"
            f"  border: 1px solid {COLORS['ACCENT']};"
            f"}}"
        )

        self._build_ui(title_str, account_name, account_type, opening_balance, is_edit)

    def _build_ui(self, title_str: str, init_name: str, init_type: str, init_opening: float, is_edit: bool):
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

        # 1. Account Name
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("e.g. HDFC Salary, ICICI Amazon Pay, SBI Savings")
        self._name_edit.setText(init_name)
        form.addRow("Account Name *:", self._name_edit)

        # 2. Account Type
        self._type_combo = QComboBox()
        self._type_combo.addItem("🏦 Bank Account / Savings", "bank")
        self._type_combo.addItem("💳 Credit Card", "credit_card")
        self._type_combo.addItem("💵 Cash Account", "cash")
        idx = 0
        if init_type == "credit_card":
            idx = 1
        elif init_type == "cash":
            idx = 2
        self._type_combo.setCurrentIndex(idx)
        form.addRow("Account Type *:", self._type_combo)

        # 3. Opening Balance
        self._opening_spin = QDoubleSpinBox()
        self._opening_spin.setRange(-99999999.0, 99999999.0)
        self._opening_spin.setDecimals(2)
        self._opening_spin.setPrefix(f"{self._currency} ")
        self._opening_spin.setValue(init_opening)
        form.addRow("Opening Balance:", self._opening_spin)

        layout.addLayout(form)

        # Buttons Row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setFixedHeight(34)
        btn_cancel.setStyleSheet(
            f"background-color: {COLORS['BG_HOVER']}; color: {COLORS['TEXT_PRIMARY']}; border-radius: 6px; padding: 0 16px; border: 1px solid {COLORS['BORDER']};"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton(" Save Account")
        btn_save.setFixedHeight(34)
        btn_save.setFont(QFont("Segoe UI", 10, QFont.Bold))
        btn_save.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 20px; border: none;"
        )
        btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(btn_save)

        layout.addLayout(btn_row)

    def _on_save(self):
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Please enter an account name.")
            return

        acc_type = self._type_combo.currentData()
        opening = self._opening_spin.value()

        try:
            if self._account_id:
                acc_svc.update_bank_account(self._account_id, name, acc_type)
                acc_svc.set_opening_balance(self._budget_id, self._account_id, opening)
            else:
                acc_svc.add_bank_account(name, acc_type, opening_balance=opening, budget_id=self._budget_id)
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Error Saving Account", str(exc))
