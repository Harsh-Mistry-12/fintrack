"""
AddInvestmentDialog — Modal dialog to add or edit an investment asset (Mutual Funds, Physical Gold/Silver, Stocks, FDs, etc.).
"""

from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit, QPushButton,
    QFormLayout, QMessageBox, QFrame
)

from ui.styles.theme import COLORS
from db.models import INVESTMENT_CATEGORIES, INVESTMENT_MODES
import services.investment_service as inv_svc


class AddInvestmentDialog(QDialog):
    def __init__(self, investment_id: int | None = None, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._investment_id = investment_id
        self._currency = currency

        title_str = "Edit Investment Asset" if investment_id else "Add New Investment Asset"
        self.setWindowTitle(title_str)
        self.setFixedWidth(520)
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

        if self._investment_id:
            self._load_existing_data()

    def _build_ui(self, title_str: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Header
        hdr = QLabel(title_str)
        hdr.setFont(QFont("Segoe UI", 16, QFont.Bold))
        hdr.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        layout.addWidget(hdr)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # 1. Asset Name
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("e.g. Nippon India Small Cap Fund / 24K Physical Gold")
        form.addRow("Asset Name *:", self._name_edit)

        # 2. Category
        self._cat_combo = QComboBox()
        self._cat_combo.addItems(list(INVESTMENT_CATEGORIES))
        self._cat_combo.currentTextChanged.connect(self._on_category_changed)
        form.addRow("Category *:", self._cat_combo)

        # 3. Institution / AMC / Company
        self._inst_edit = QLineEdit()
        self._inst_edit.setPlaceholderText("e.g. Nippon Life India AMC / HDFC Bank / Tanishq")
        form.addRow("AMC / Provider:", self._inst_edit)

        # 4. Investment Mode
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(list(INVESTMENT_MODES))
        self._mode_combo.currentTextChanged.connect(self._on_mode_changed)
        form.addRow("Investment Mode *:", self._mode_combo)

        # 5. Amount Invested
        self._amount_spin = QDoubleSpinBox()
        self._amount_spin.setRange(0.0, 1000000000.0)
        self._amount_spin.setPrefix(f"{self._currency} ")
        self._amount_spin.setDecimals(2)
        form.addRow("Invested Amount *:", self._amount_spin)

        # 6. Monthly SIP Amount
        self._sip_spin = QDoubleSpinBox()
        self._sip_spin.setRange(0.0, 10000000.0)
        self._sip_spin.setPrefix(f"{self._currency} ")
        self._sip_spin.setDecimals(2)
        form.addRow("Monthly SIP Amount:", self._sip_spin)

        # 7. Current Valuation
        self._cur_val_spin = QDoubleSpinBox()
        self._cur_val_spin.setRange(0.0, 1000000000.0)
        self._cur_val_spin.setPrefix(f"{self._currency} ")
        self._cur_val_spin.setDecimals(2)
        form.addRow("Current Value:", self._cur_val_spin)

        # 8. Quantity / Units
        self._qty_edit = QLineEdit()
        self._qty_edit.setPlaceholderText("e.g. 15.5 grams / 250 units / 10 shares")
        form.addRow("Quantity / Units:", self._qty_edit)

        # 9. Start / Purchase Date
        self._date_edit = QDateEdit()
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setDisplayFormat("dd MMM yyyy")
        self._date_edit.setDate(QDate.currentDate())
        form.addRow("Start / Purchase Date:", self._date_edit)

        # 10. Folio / Account #
        self._folio_edit = QLineEdit()
        self._folio_edit.setPlaceholderText("e.g. Folio # 91028391 / Account # 5010029384")
        form.addRow("Folio / Account #:", self._folio_edit)

        # 11. Status
        self._status_combo = QComboBox()
        self._status_combo.addItems(["Active", "Matured", "Paused", "Closed"])
        form.addRow("Status:", self._status_combo)

        # 12. Notes
        self._notes_edit = QTextEdit()
        self._notes_edit.setFixedHeight(54)
        self._notes_edit.setPlaceholderText("Optional notes or description...")
        form.addRow("Notes:", self._notes_edit)

        layout.addLayout(form)

        # Action Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setStyleSheet(
            f"QPushButton {{ background-color: transparent; color: {COLORS['TEXT_SECONDARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 6px; padding: 6px 16px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['BG_HOVER']}; }}"
        )
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save Investment")
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['ACCENT']}; color: #000000; font-weight: bold; border: none; border-radius: 6px; padding: 6px 20px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['ACCENT_HOVER']}; }}"
        )
        btn_save.clicked.connect(self._save)

        btn_box.addWidget(btn_cancel)
        btn_box.addWidget(btn_save)
        layout.addLayout(btn_box)

    def _on_category_changed(self, cat: str):
        if cat == "Mutual Fund":
            self._mode_combo.setCurrentText("SIP")
        elif cat == "Physical Asset":
            self._mode_combo.setCurrentText("Physical Purchase")

    def _on_mode_changed(self, mode: str):
        self._sip_spin.setEnabled(mode == "SIP")

    def _load_existing_data(self):
        data = inv_svc.get_investment_by_id(self._investment_id)
        if not data: return

        self._name_edit.setText(data["name"])
        self._cat_combo.setCurrentText(data["category"])
        self._inst_edit.setText(data["institution"])
        self._mode_combo.setCurrentText(data["mode"])
        self._amount_spin.setValue(data["amount_invested"])
        self._sip_spin.setValue(data["sip_amount"])
        self._cur_val_spin.setValue(data["current_value"])
        self._qty_edit.setText(data["quantity"])
        if data["start_date"]:
            d = data["start_date"]
            self._date_edit.setDate(QDate(d.year, d.month, d.day))
        self._folio_edit.setText(data["folio_number"])
        self._status_combo.setCurrentText(data["status"])
        self._notes_edit.setPlainText(data["notes"])

    def _save(self):
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Please enter an asset name.")
            return

        cat = self._cat_combo.currentText()
        inst = self._inst_edit.text().strip()
        mode = self._mode_combo.currentText()
        inv_amt = self._amount_spin.value()
        sip_amt = self._sip_spin.value() if mode == "SIP" else 0.0
        cur_val = self._cur_val_spin.value()
        if cur_val <= 0:
            cur_val = inv_amt

        qty = self._qty_edit.text().strip()
        qd = self._date_edit.date()
        s_date = date(qd.year(), qd.month(), qd.day())
        folio = self._folio_edit.text().strip()
        status = self._status_combo.currentText()
        notes = self._notes_edit.toPlainText().strip()

        if self._investment_id:
            inv_svc.update_investment(
                self._investment_id,
                name=name,
                category=cat,
                institution=inst,
                mode=mode,
                amount_invested=inv_amt,
                sip_amount=sip_amt,
                current_value=cur_val,
                quantity=qty,
                start_date=s_date,
                folio_number=folio,
                status=status,
                notes=notes,
            )
        else:
            inv_svc.add_investment(
                name=name,
                category=cat,
                institution=inst,
                mode=mode,
                amount_invested=inv_amt,
                sip_amount=sip_amt,
                current_value=cur_val,
                quantity=qty,
                start_date=s_date,
                folio_number=folio,
                status=status,
                notes=notes,
            )

        self.accept()
