"""
CategoriesView — PySide6 3-column card grid layout for categories & recurring templates.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QGridLayout, QScrollArea, QFrame, QTextEdit, QMessageBox, QComboBox
)

import services.category_service as cat_svc
from ui.styles.theme import COLORS, TYPE_META, PAYMENT_METHODS
from ui.widgets.icons import get_icon


class _CategoryItemCard(QFrame):
    def __init__(self, name: str, cat_id: int, kind: str, on_edit=None, on_delete=None, parent=None):
        super().__init__(parent)
        self._name = name
        self._cat_id = cat_id
        self._kind = kind
        self._on_edit = on_edit
        self._on_delete = on_delete

        self.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(6)

        t_lbl = QLabel(name)
        t_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        t_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        header.addWidget(t_lbl)
        header.addStretch()

        e_btn = QPushButton()
        e_btn.setIcon(get_icon("edit", COLORS["TEXT_SECONDARY"], 14))
        e_btn.setIconSize(QSize(14, 14))
        e_btn.setFixedSize(26, 26)
        e_btn.setStyleSheet(f"background-color: {COLORS['BG_HOVER']}; border: none; border-radius: 4px;")
        e_btn.clicked.connect(lambda: self._on_edit(self._cat_id, self._name, self._kind) if self._on_edit else None)

        d_btn = QPushButton()
        d_btn.setIcon(get_icon("trash", COLORS["COLOR_EXPENSE"], 14))
        d_btn.setIconSize(QSize(14, 14))
        d_btn.setFixedSize(26, 26)
        d_btn.setStyleSheet(f"background-color: {COLORS['BG_HOVER']}; border: none; border-radius: 4px;")
        d_btn.clicked.connect(lambda: self._on_delete(self._cat_id, self._name, self._kind) if self._on_delete else None)

        header.addWidget(e_btn)
        header.addWidget(d_btn)
        layout.addLayout(header)

        sub = QLabel("Active Category")
        sub.setStyleSheet(f"border: none; color: {COLORS['TEXT_MUTED']}; font-size: 11px;")
        layout.addWidget(sub)


class _TemplatePanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        lbl = QLabel("Recurring Templates")
        lbl.setFont(QFont("Segoe UI", 14, QFont.Bold))
        lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(lbl)

        hint = QLabel("Applied automatically when a new budget month is created.")
        hint.setStyleSheet(f"border: none; color: {COLORS['TEXT_MUTED']}; font-size: 11px;")
        layout.addWidget(hint)

        self._totals_lbl = QLabel("")
        self._totals_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px; font-weight: bold;")
        layout.addWidget(self._totals_lbl)

        self._textbox = QTextEdit()
        self._textbox.setReadOnly(True)
        self._textbox.setFixedHeight(120)
        self._textbox.setFont(QFont("Consolas", 10))
        self._textbox.setStyleSheet(
            f"QTextEdit {{ background-color: {COLORS['BG_INPUT']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER_LIGHT']}; border-radius: 6px; }}"
        )
        layout.addWidget(self._textbox)

        form = QHBoxLayout()
        form.setSpacing(8)

        self._desc = QLineEdit()
        self._desc.setPlaceholderText("Template description...")
        
        self._type_combo = QComboBox()
        self._type_combo.addItems(["Expense", "Income"])
        self._type_combo.setFixedWidth(100)

        self._amt = QLineEdit()
        self._amt.setPlaceholderText("Amount")
        self._amt.setFixedWidth(100)

        add_btn = QPushButton("+ Add Template")
        add_btn.setFixedHeight(32)
        add_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        add_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 12px;"
        )
        add_btn.clicked.connect(self._add)

        form.addWidget(self._desc)
        form.addWidget(self._type_combo)
        form.addWidget(self._amt)
        form.addWidget(add_btn)
        layout.addLayout(form)

    def refresh(self):
        templates = cat_svc.get_all_recurring_templates()
        self._textbox.clear()
        
        total_inc = sum(t["amount"] for t in templates if t["type"] == "income")
        total_exp = sum(t["amount"] for t in templates if t["type"] == "expense")
        self._totals_lbl.setText(f"Total Recurring Income: ₹{total_inc:,.2f}  |  Total Recurring Expense: ₹{total_exp:,.2f}")
        
        if not templates:
            self._textbox.setText("No recurring templates created yet.")
        else:
            lines = []
            for t in templates:
                meta = TYPE_META.get(t["type"], {})
                lines.append(f"{meta.get('icon', '•')} {t['description']:<26} ₹{t['amount']:<12,.2f} [{t['type'].title()}]")
            self._textbox.setText("\n".join(lines))

    def _add(self):
        desc = self._desc.text().strip()
        txn_type = self._type_combo.currentText().lower()
        try:
            amt = float(self._amt.text())
            if amt <= 0: raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Validation", "Enter a valid positive amount.")
            return

        if not desc:
            QMessageBox.warning(self, "Validation", "Description is required.")
            return

        try:
            cat_svc.add_recurring_template(description=desc, txn_type=txn_type, amount=amt)
            self._desc.clear()
            self._amt.clear()
            self.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))


class CategoriesView(QWidget):
    category_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CategoriesView")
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
        layout.setSpacing(16)

        title = QLabel("Categories & Templates")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(title)

        # Expense Grid Section
        sec1 = QLabel("Expense Categories")
        sec1.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec1.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec1)

        self._cat_grid = QGridLayout()
        self._cat_grid.setSpacing(12)
        layout.addLayout(self._cat_grid)

        # Income Grid Section
        sec2 = QLabel("Income Sources")
        sec2.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec2.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec2)

        self._src_grid = QGridLayout()
        self._src_grid.setSpacing(12)
        layout.addLayout(self._src_grid)

        # Bank Accounts & Credit Cards Grid Section
        sec3 = QLabel("Bank Accounts & Credit Cards")
        sec3.setFont(QFont("Segoe UI", 14, QFont.Bold))
        sec3.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(sec3)

        self._bank_grid = QGridLayout()
        self._bank_grid.setSpacing(12)
        layout.addLayout(self._bank_grid)

        # Recurring Templates Panel
        self._tmpl_panel = _TemplatePanel()
        layout.addWidget(self._tmpl_panel)

        scroll.setWidget(container)
        root.addWidget(scroll)

    def load_data(self, *args):
        self._render_expense_grid()
        self._render_income_grid()
        self._render_bank_grid()
        self._tmpl_panel.refresh()

    def _render_expense_grid(self):
        while self._cat_grid.count():
            item = self._cat_grid.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        # Add Card FIRST
        add_card = QFrame()
        add_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 2px solid {COLORS['ACCENT']}; border-radius: 12px; }}"
        )
        ac_layout = QVBoxLayout(add_card)
        ac_layout.setContentsMargins(14, 12, 14, 12)
        ac_layout.setSpacing(6)

        ac_lbl = QLabel("+ Add Expense Category")
        ac_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        ac_lbl.setStyleSheet(f"border: none; color: {COLORS['ACCENT']};")
        ac_layout.addWidget(ac_lbl)

        self._cat_entry = QLineEdit()
        self._cat_entry.setPlaceholderText("New Category Name...")
        ac_layout.addWidget(self._cat_entry)

        save_btn = QPushButton("Save")
        save_btn.setFixedHeight(28)
        save_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 4px; font-size: 11px;"
        )
        save_btn.clicked.connect(lambda: self._add_item("category"))
        ac_layout.addWidget(save_btn, alignment=Qt.AlignRight)

        self._cat_grid.addWidget(add_card, 0, 0)

        categories = cat_svc.get_all_expense_categories()
        for idx, cat in enumerate(categories, start=1):
            r = idx // 3
            c = idx % 3
            card = _CategoryItemCard(cat["name"], cat["id"], "category", on_edit=self._edit_item, on_delete=self._delete_item)
            self._cat_grid.addWidget(card, r, c)

    def _render_income_grid(self):
        while self._src_grid.count():
            item = self._src_grid.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        # Add Card FIRST
        add_card = QFrame()
        add_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 2px solid {COLORS['COLOR_INCOME']}; border-radius: 12px; }}"
        )
        ac_layout = QVBoxLayout(add_card)
        ac_layout.setContentsMargins(14, 12, 14, 12)
        ac_layout.setSpacing(6)

        ac_lbl = QLabel("+ Add Income Source")
        ac_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        ac_lbl.setStyleSheet(f"border: none; color: {COLORS['COLOR_INCOME']};")
        ac_layout.addWidget(ac_lbl)

        self._src_entry = QLineEdit()
        self._src_entry.setPlaceholderText("New Source Name...")
        ac_layout.addWidget(self._src_entry)

        save_btn = QPushButton("Save")
        save_btn.setFixedHeight(28)
        save_btn.setStyleSheet(
            f"background-color: {COLORS['COLOR_INCOME']}; color: #000000; border-radius: 4px; font-size: 11px;"
        )
        save_btn.clicked.connect(lambda: self._add_item("source"))
        ac_layout.addWidget(save_btn, alignment=Qt.AlignRight)

        self._src_grid.addWidget(add_card, 0, 0)

        sources = cat_svc.get_all_income_sources()
        for idx, src in enumerate(sources, start=1):
            r = idx // 3
            c = idx % 3
            card = _CategoryItemCard(src["name"], src["id"], "source", on_edit=self._edit_item, on_delete=self._delete_item)
            self._src_grid.addWidget(card, r, c)

    def _render_bank_grid(self):
        while self._bank_grid.count():
            item = self._bank_grid.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        # Add Card FIRST
        add_card = QFrame()
        add_card.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 2px solid {COLORS['COLOR_SAVING']}; border-radius: 12px; }}"
        )
        ac_layout = QVBoxLayout(add_card)
        ac_layout.setContentsMargins(14, 12, 14, 12)
        ac_layout.setSpacing(6)

        ac_lbl = QLabel("+ Add Bank / Credit Card")
        ac_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        ac_lbl.setStyleSheet(f"border: none; color: {COLORS['COLOR_SAVING']};")
        ac_layout.addWidget(ac_lbl)

        self._bank_entry = QLineEdit()
        self._bank_entry.setPlaceholderText("Bank / Card Name (e.g. HDFC Bank)...")
        ac_layout.addWidget(self._bank_entry)

        save_btn = QPushButton("Save")
        save_btn.setFixedHeight(28)
        save_btn.setStyleSheet(
            f"background-color: {COLORS['COLOR_SAVING']}; color: #000000; border-radius: 4px; font-size: 11px;"
        )
        save_btn.clicked.connect(lambda: self._add_item("bank"))
        ac_layout.addWidget(save_btn, alignment=Qt.AlignRight)

        self._bank_grid.addWidget(add_card, 0, 0)

        banks = cat_svc.get_all_bank_accounts()
        for idx, b in enumerate(banks, start=1):
            r = idx // 3
            c = idx % 3
            card = _CategoryItemCard(b["name"], b["id"], "bank", on_edit=self._edit_item, on_delete=self._delete_item)
            self._bank_grid.addWidget(card, r, c)

    def _add_item(self, kind: str):
        if kind == "category": entry = self._cat_entry
        elif kind == "source": entry = self._src_entry
        else:                  entry = self._bank_entry

        name = entry.text().strip()
        if not name: return
        try:
            if kind == "category": cat_svc.add_expense_category(name)
            elif kind == "source": cat_svc.add_income_source(name)
            else:                  cat_svc.add_bank_account(name)
            self.load_data()
            self.category_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _edit_item(self, item_id: int, current_name: str, kind: str):
        if kind == "category": entry = self._cat_entry
        elif kind == "source": entry = self._src_entry
        else:                  entry = self._bank_entry
        entry.setText(current_name)

    def _delete_item(self, item_id: int, name: str, kind: str):
        if QMessageBox.question(self, "Delete", f"Delete '{name}'?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            try:
                if kind == "category":  cat_svc.delete_expense_category(item_id)
                elif kind == "source":  cat_svc.delete_income_source(item_id)
                else:                   cat_svc.delete_bank_account(item_id)
                self.load_data()
                self.category_changed.emit()
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def on_month_synced(self, *args):
        pass
