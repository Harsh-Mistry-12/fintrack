"""
HistoryView — PySide6 timeline style history cards view.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QFrame
)

import services.transaction_service as txn_svc
import services.export_service as exp_svc
from ui.styles.theme import COLORS, TYPE_META, TRANSACTION_TYPES, PAYMENT_METHODS


class HistoryView(QWidget):
    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._all_transactions = []
        self.setObjectName("HistoryView")

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header Row
        header = QHBoxLayout()
        title = QLabel("Transaction History")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        header.addWidget(title)

        header.addStretch()

        exp_btn = QPushButton("⬇ Export CSV")
        exp_btn.setFixedHeight(36)
        exp_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        exp_btn.setStyleSheet(
            f"background-color: {COLORS['COLOR_SAVING']}; color: #000000; border-radius: 6px; padding: 0 14px;"
        )
        exp_btn.clicked.connect(self._export_csv)
        header.addWidget(exp_btn)

        root.addLayout(header)

        # Filters Bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)

        self._search = QLineEdit()
        self._search.setPlaceholderText("🔍 Search notes, categories...")
        self._search.setFixedWidth(220)
        self._search.textChanged.connect(self._apply_filters)
        filter_bar.addWidget(self._search)

        self._type_opt = QComboBox()
        self._type_opt.setFixedWidth(120)
        self._type_opt.addItem("All Types")
        for t in TRANSACTION_TYPES:
            self._type_opt.addItem(TYPE_META[t]["label"], userData=t)
        self._type_opt.currentIndexChanged.connect(self._apply_filters)
        filter_bar.addWidget(self._type_opt)

        self._pay_opt = QComboBox()
        self._pay_opt.setFixedWidth(130)
        self._pay_opt.addItem("All Methods")
        self._pay_opt.addItems(PAYMENT_METHODS)
        self._pay_opt.currentIndexChanged.connect(self._apply_filters)
        filter_bar.addWidget(self._pay_opt)

        reset_btn = QPushButton("Reset")
        reset_btn.setFixedHeight(32)
        reset_btn.clicked.connect(self._reset_filters)
        filter_bar.addWidget(reset_btn)

        filter_bar.addStretch()

        self._count_lbl = QLabel("0 items")
        self._count_lbl.setStyleSheet(f"color: {COLORS['TEXT_MUTED']}; font-size: 11px;")
        filter_bar.addWidget(self._count_lbl)

        root.addLayout(filter_bar)

        # Table List
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["Date", "Type", "Category / Note", "Payment Method", "Amount"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Interactive)
        self._table.setColumnWidth(0, 100)
        self._table.setColumnWidth(1, 100)
        self._table.setColumnWidth(3, 120)
        self._table.setColumnWidth(4, 120)
        self._table.verticalHeader().setDefaultSectionSize(40)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)

        root.addWidget(self._table)

        # Summary footer bar
        sum_frame = QFrame()
        sum_frame.setFixedHeight(38)
        sum_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_INPUT']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        sf_layout = QHBoxLayout(sum_frame)
        sf_layout.setContentsMargins(12, 4, 12, 4)
        sf_layout.setSpacing(16)

        self._lbl_total_items = QLabel("Total Items: 0")
        self._lbl_total_items.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self._lbl_total_items.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']};")
        sf_layout.addWidget(self._lbl_total_items)

        sf_layout.addStretch()

        self._lbl_total_sum = QLabel("Total Amount: ₹0.00")
        self._lbl_total_sum.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._lbl_total_sum.setStyleSheet(f"border: none; color: {COLORS['ACCENT']};")
        sf_layout.addWidget(self._lbl_total_sum)

        root.addWidget(sum_frame)

    def load_data(self, *args):
        self._all_transactions = txn_svc.get_transactions()
        self._apply_filters()

    def _apply_filters(self):
        search = self._search.text().strip().lower()
        type_key = self._type_opt.currentData()
        pay_str = self._pay_opt.currentText()

        filtered = []
        for t in self._all_transactions:
            if type_key and t["type"] != type_key: continue
            if pay_str != "All Methods" and t["payment_method"] != pay_str: continue
            if search:
                haystack = f"{t['notes']} {t['category_name']} {t['source_name']} {t['sub_label']} {t['payment_method']}".lower()
                if search not in haystack: continue
            filtered.append(t)

        self._populate_table(filtered)

    def _populate_table(self, transactions: list[dict]):
        self._table.setRowCount(0)
        total_sum = 0.0
        for t in transactions:
            total_sum += float(t.get("amount") or 0.0)
            row = self._table.rowCount()
            self._table.insertRow(row)

            meta = TYPE_META.get(t["type"], {})
            cat_or_src = t["category_name"] or t["source_name"] or t["sub_label"] or t["type"].title()
            notes_str = f"{cat_or_src} ({t['notes']})" if t["notes"] else cat_or_src

            i0 = QTableWidgetItem(t["date_str"])
            i1 = QTableWidgetItem(f"{meta.get('icon', '•')} {meta.get('label', t['type'].title())}")
            i2 = QTableWidgetItem(notes_str)
            i3 = QTableWidgetItem(t["payment_method"] or "N/A")
            i4 = QTableWidgetItem(f"{self._currency}{t['amount']:,.2f}")

            i4.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self._table.setItem(row, 0, i0)
            self._table.setItem(row, 1, i1)
            self._table.setItem(row, 2, i2)
            self._table.setItem(row, 3, i3)
            self._table.setItem(row, 4, i4)

        self._count_lbl.setText(f"{len(transactions)} transaction(s)")
        self._lbl_total_items.setText(f"Total Items: {len(transactions)}")
        self._lbl_total_sum.setText(f"Total Amount: {self._currency}{total_sum:,.2f}")

    def _reset_filters(self):
        self._search.clear()
        self._type_opt.setCurrentIndex(0)
        self._pay_opt.setCurrentIndex(0)
        self.load_data()

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "", "CSV Files (*.csv)")
        if not path: return
        try:
            count = exp_svc.export_transactions_csv(self._all_transactions, path)
            QMessageBox.information(self, "Export Complete", f"Exported {count} rows to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def on_month_synced(self, *args):
        pass
