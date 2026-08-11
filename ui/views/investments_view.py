"""
InvestmentsView — PySide6 modern, interactive investment portfolio management hub.
Tracks Mutual Funds (SIP / Lump Sum), Physical Assets (Gold, Silver, Real Estate), Stocks, FDs, and linked transaction history.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QScrollArea, QFrame, QMessageBox, QAbstractItemView
)

from ui.styles.theme import COLORS
from ui.widgets.summary_card import SummaryCard
from ui.dialogs.add_investment_dialog import AddInvestmentDialog
from ui.widgets.icons import get_icon
import services.investment_service as inv_svc


class InvestmentsView(QWidget):
    data_updated = Signal()

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._active_tab = "All"
        self._active_status = "All"
        self._selected_investment_id = None
        self.setObjectName("InvestmentsView")

        self._build_ui()
        self.load_data()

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

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        title = QLabel("Investment Portfolio & Asset Manager")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        title_col.addWidget(title)

        sub = QLabel("Single consolidated hub for Mutual Funds, Physical Gold/Silver, Stocks, FDs & Assets")
        sub.setFont(QFont("Segoe UI", 10))
        sub.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']};")
        title_col.addWidget(sub)

        header_row.addLayout(title_col)
        header_row.addStretch()

        btn_add = QPushButton(" Add Investment Asset")
        btn_add.setIcon(get_icon("add", "#000000", 16))
        btn_add.setFont(QFont("Segoe UI", 10, QFont.Bold))
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['ACCENT']}; color: #000000; border: none; border-radius: 8px; padding: 10px 20px; }}"
            f"QPushButton:hover {{ background-color: {COLORS['ACCENT_HOVER']}; }}"
        )
        btn_add.clicked.connect(self._on_add_investment)
        header_row.addWidget(btn_add)

        layout.addLayout(header_row)

        # ── 2. KPI SUMMARY CARDS ─────────────────────────────────────────────
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)

        self._c_total_val  = SummaryCard("Total Portfolio Value", "investments", COLORS["ACCENT"], currency=self._currency)
        self._c_mf         = SummaryCard("Mutual Funds & SIPs", "reports", COLORS["COLOR_INCOME"], currency=self._currency)
        self._c_physical   = SummaryCard("Physical Gold / Assets", "wallet", "#F59E0B", currency=self._currency)
        self._c_stocks_fd  = SummaryCard("Stocks & Fixed Returns", "investments", "#8B5CF6", currency=self._currency)
        self._c_monthly_sip = SummaryCard("Active Monthly SIP", "clock", COLORS["COLOR_SAVING"], currency=self._currency)

        kpi_row.addWidget(self._c_total_val)
        kpi_row.addWidget(self._c_mf)
        kpi_row.addWidget(self._c_physical)
        kpi_row.addWidget(self._c_stocks_fd)
        kpi_row.addWidget(self._c_monthly_sip)

        layout.addLayout(kpi_row)

        # ── 3. FILTER TABS BAR & STATUS SELECTOR ──────────────────────────────
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)

        # Category Tabs
        tabs_frame = QFrame()
        tabs_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        t_layout = QHBoxLayout(tabs_frame)
        t_layout.setContentsMargins(4, 4, 4, 4)
        t_layout.setSpacing(4)

        tabs = [
            ("All", "All Portfolio"),
            ("Mutual Funds & Stocks", "Mutual Funds & Stocks"),
            ("Physical Investments", "Physical Assets (Gold/Silver)"),
            ("FDs & Fixed Returns", "FDs & Fixed Returns"),
        ]
        self._tab_btns = {}
        for key, label in tabs:
            btn = QPushButton(label)
            btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._set_category_tab(k))
            self._tab_btns[key] = btn
            t_layout.addWidget(btn)

        filter_row.addWidget(tabs_frame)
        filter_row.addStretch()

        # Status Dropdown
        lbl_status = QLabel("Status:")
        lbl_status.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; font-weight: bold;")
        filter_row.addWidget(lbl_status)

        self._status_combo = QComboBox()
        self._status_combo.addItems(["All Statuses", "Active", "Matured", "Paused", "Closed"])
        self._status_combo.setStyleSheet(
            f"QComboBox {{"
            f"  background-color: {COLORS['BG_CARD']};"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 6px;"
            f"  padding: 6px 12px;"
            f"}}"
        )
        self._status_combo.currentTextChanged.connect(self._on_status_filter_changed)
        filter_row.addWidget(self._status_combo)

        layout.addLayout(filter_row)

        # ── 4. ASSETS MAIN TABLE ─────────────────────────────────────────────
        self._table = QTableWidget()
        self._table.setMinimumHeight(280)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)

        self._table.setStyleSheet(
            f"QTableWidget {{"
            f"  background-color: {COLORS['BG_CARD']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 12px;"
            f"  font-size: 12px;"
            f"  gridline-color: {COLORS['BORDER']};"
            f"}}"
            f"QTableWidget::item {{"
            f"  padding: 8px 10px;"
            f"}}"
            f"QTableWidget::item:selected {{"
            f"  background-color: {COLORS['ACCENT_MUTED']};"
            f"  color: {COLORS['TEXT_PRIMARY']};"
            f"}}"
            f"QHeaderView::section {{"
            f"  background-color: {COLORS['BG_SIDEBAR']};"
            f"  color: {COLORS['TEXT_SECONDARY']};"
            f"  font-weight: bold;"
            f"  padding: 8px 10px;"
            f"  border: none;"
            f"  border-bottom: 1px solid {COLORS['BORDER_LIGHT']};"
            f"}}"
        )

        headers = [
            "Asset Name", "Category", "AMC / Institution", "Mode",
            "Start Date", "Quantity / Folio #", "Invested Amt",
            "Current Value", "Returns", "Status", "Actions"
        ]
        self._table.setColumnCount(len(headers))
        self._table.setHorizontalHeaderLabels(headers)

        h_header = self._table.horizontalHeader()
        h_header.setSectionResizeMode(0, QHeaderView.Stretch)
        h_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(9, QHeaderView.ResizeToContents)
        h_header.setSectionResizeMode(10, QHeaderView.ResizeToContents)

        self._table.itemSelectionChanged.connect(self._on_table_row_selected)
        layout.addWidget(self._table)

        # ── TOTAL SUMMARY FOOTER BAR ──────────────────────────────────────────
        sum_frame = QFrame()
        sum_frame.setFixedHeight(38)
        sum_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        sf_layout = QHBoxLayout(sum_frame)
        sf_layout.setContentsMargins(12, 4, 12, 4)
        sf_layout.setSpacing(16)

        self._lbl_inv_count = QLabel("Total Assets: 0")
        self._lbl_inv_count.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self._lbl_inv_count.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']};")
        sf_layout.addWidget(self._lbl_inv_count)

        sf_layout.addStretch()

        self._lbl_total_invested = QLabel("Total Invested: ₹0.00")
        self._lbl_total_invested.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_invested.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

        self._lbl_total_current = QLabel("Total Current Value: ₹0.00")
        self._lbl_total_current.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_total_current.setStyleSheet(f"border: none; color: {COLORS['ACCENT']};")

        self._lbl_total_returns = QLabel("Total Returns: ₹0.00")
        self._lbl_total_returns.setFont(QFont("Segoe UI", 10, QFont.Bold))

        sf_layout.addWidget(self._lbl_total_invested)
        sf_layout.addWidget(self._lbl_total_current)
        sf_layout.addWidget(self._lbl_total_returns)

        layout.addWidget(sum_frame)

        # ── 5. LINKED TRANSACTIONS HISTORY PANEL ─────────────────────────────
        txn_panel = QFrame()
        txn_panel.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        tp_layout = QVBoxLayout(txn_panel)
        tp_layout.setContentsMargins(16, 14, 16, 14)
        tp_layout.setSpacing(10)

        tp_hdr = QHBoxLayout()
        self._txn_lbl = QLabel("📜 Linked Investment Transactions")
        self._txn_lbl.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self._txn_lbl.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        tp_hdr.addWidget(self._txn_lbl)
        tp_hdr.addStretch()

        tp_layout.addLayout(tp_hdr)

        self._txn_table = QTableWidget()
        self._txn_table.setFixedHeight(160)
        self._txn_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._txn_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._txn_table.setStyleSheet(
            f"QTableWidget {{"
            f"  background-color: {COLORS['BG_INPUT']};"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 8px;"
            f"  font-size: 11px;"
            f"}}"
            f"QHeaderView::section {{"
            f"  background-color: {COLORS['BG_SIDEBAR']};"
            f"  color: {COLORS['TEXT_SECONDARY']};"
            f"  font-weight: bold;"
            f"  padding: 6px 8px;"
            f"  border: none;"
            f"}}"
        )
        txn_headers = ["Date", "Amount", "Sub Label / Asset", "Payment Method", "Bank / Account", "Notes"]
        self._txn_table.setColumnCount(len(txn_headers))
        self._txn_table.setHorizontalHeaderLabels(txn_headers)

        th_header = self._txn_table.horizontalHeader()
        th_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        th_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        th_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        th_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        th_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        th_header.setSectionResizeMode(5, QHeaderView.Stretch)

        tp_layout.addWidget(self._txn_table)
        layout.addWidget(txn_panel)

        scroll.setWidget(container)
        root.addWidget(scroll)

    def _set_category_tab(self, key: str):
        self._active_tab = key
        for k, btn in self._tab_btns.items():
            if k == key:
                btn.setStyleSheet(
                    f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 6px 14px; border: none;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: transparent; color: {COLORS['TEXT_SECONDARY']}; border-radius: 6px; padding: 6px 14px; border: none;"
                )
        self.load_data()

    def _on_status_filter_changed(self, text: str):
        self._active_status = "All" if text == "All Statuses" else text
        self.load_data()

    def load_data(self):
        # 1. Load Summary KPIs
        summary = inv_svc.get_investment_summary()
        self._c_total_val.set_amount(
            summary["total_current_val"],
            sub_text=f"Returns: {self._currency}{summary['total_returns']:+,.2f} ({summary['overall_gain_pct']:+,.1f}%)"
        )
        self._c_mf.set_amount(
            summary["mutual_funds_total"],
            sub_text="Mutual Fund Holdings"
        )
        self._c_physical.set_amount(
            summary["physical_assets_total"],
            sub_text="Gold, Silver & Real Estate"
        )
        self._c_stocks_fd.set_amount(
            summary["stocks_fd_total"],
            sub_text="Equities, FDs & Fixed Assets"
        )
        self._c_monthly_sip.set_amount(
            summary["active_monthly_sip"],
            sub_text="Monthly Commitment"
        )

        # 2. Load Assets Table
        assets = inv_svc.get_all_investments(
            category_filter=self._active_tab,
            status_filter=self._active_status,
        )

        self._table.setRowCount(0)
        self._table.setRowCount(len(assets))
        self._row_asset_map = {}

        cat_icons = {
            "Mutual Fund": "📈",
            "Physical Asset": "🪙",
            "Stocks / Equities": "📊",
            "Fixed Deposit": "🏦",
            "Real Estate": "🏡",
            "Crypto": "🪙",
            "PPF / NPS": "🛡️",
            "Other": "💼",
        }

        for row, a in enumerate(assets):
            self._row_asset_map[row] = a
            icon = cat_icons.get(a["category"], "💼")

            # Column 0: Asset Name
            item_name = QTableWidgetItem(a["name"])
            item_name.setFont(QFont("Segoe UI", 10, QFont.Bold))
            self._table.setItem(row, 0, item_name)

            # Column 1: Category
            self._table.setItem(row, 1, QTableWidgetItem(a["category"]))

            # Column 2: AMC / Institution
            self._table.setItem(row, 2, QTableWidgetItem(a["institution"]))

            # Column 3: Mode
            mode_str = a["mode"]
            if a["mode"] == "SIP" and a["sip_amount"] > 0:
                mode_str += f" ({self._currency}{a['sip_amount']:,.0f}/mo)"
            self._table.setItem(row, 3, QTableWidgetItem(mode_str))

            # Column 4: Start Date
            self._table.setItem(row, 4, QTableWidgetItem(a["start_date_str"]))

            # Column 5: Quantity / Folio #
            qty_folio = a["quantity"]
            if a["folio_number"] != "—":
                qty_folio += f" ({a['folio_number']})"
            self._table.setItem(row, 5, QTableWidgetItem(qty_folio))

            # Column 6: Invested Amt
            item_inv = QTableWidgetItem(f"{self._currency}{a['amount_invested']:,.2f}")
            item_inv.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 6, item_inv)

            # Column 7: Current Value
            item_cur = QTableWidgetItem(f"{self._currency}{a['current_value']:,.2f}")
            item_cur.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 7, item_cur)

            # Column 8: Returns
            ret_str = f"{self._currency}{a['gain_loss']:+,.2f} ({a['pct_gain']:+,.1f}%)"
            item_ret = QTableWidgetItem(ret_str)
            item_ret.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if a["gain_loss"] >= 0:
                item_ret.setForeground(QColor(COLORS["COLOR_INCOME"]))
            else:
                item_ret.setForeground(QColor(COLORS["COLOR_EXPENSE"]))
            self._table.setItem(row, 8, item_ret)

            # Column 9: Status
            item_status = QTableWidgetItem(a["status"])
            item_status.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(row, 9, item_status)

            # Column 10: Actions
            actions_widget = QWidget()
            act_layout = QHBoxLayout(actions_widget)
            act_layout.setContentsMargins(4, 2, 4, 2)
            act_layout.setSpacing(6)

            btn_edit = QPushButton(" Edit")
            btn_edit.setIcon(get_icon("edit", COLORS["TEXT_SECONDARY"], 14))
            btn_edit.setIconSize(QSize(14, 14))
            btn_edit.setCursor(Qt.PointingHandCursor)
            btn_edit.setStyleSheet(f"border: none; background: transparent; font-size: 11px; color: {COLORS['TEXT_SECONDARY']};")
            btn_edit.clicked.connect(lambda _, aid=a["id"]: self._on_edit_investment(aid))

            btn_del = QPushButton(" Delete")
            btn_del.setIcon(get_icon("trash", "#F43F5E", 14))
            btn_del.setIconSize(QSize(14, 14))
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.setStyleSheet("border: none; background: transparent; font-size: 11px; color: #F43F5E;")
            btn_del.clicked.connect(lambda _, aid=a["id"], aname=a["name"]: self._on_delete_investment(aid, aname))

            act_layout.addWidget(btn_edit)
            act_layout.addWidget(btn_del)
            self._table.setCellWidget(row, 10, actions_widget)

        # Update Summary Footer Bar
        total_inv = sum(float(a.get("amount_invested") or 0.0) for a in assets)
        total_cur = sum(float(a.get("current_value") or 0.0) for a in assets)
        total_ret = total_cur - total_inv
        total_pct = (total_ret / total_inv * 100.0) if total_inv > 0 else 0.0

        self._lbl_inv_count.setText(f"Total Assets: {len(assets)}")
        self._lbl_total_invested.setText(f"Total Invested: {self._currency}{total_inv:,.2f}")
        self._lbl_total_current.setText(f"Total Current Value: {self._currency}{total_cur:,.2f}")

        ret_sign = "+" if total_ret > 0 else ("-" if total_ret < 0 else "")
        ret_color = COLORS["COLOR_INCOME"] if total_ret > 0 else (COLORS["COLOR_EXPENSE"] if total_ret < 0 else COLORS["TEXT_PRIMARY"])
        self._lbl_total_returns.setText(f"Total Returns: {ret_sign}{self._currency}{abs(total_ret):,.2f} ({ret_sign}{abs(total_pct):.1f}%)")
        self._lbl_total_returns.setStyleSheet(f"border: none; font-weight: bold; color: {ret_color};")

        # Select first row if available
        if assets:
            self._table.selectRow(0)
        else:
            self._load_linked_transactions(None)

    def _on_table_row_selected(self):
        selected = self._table.selectedItems()
        if not selected:
            self._load_linked_transactions(None)
            return

        row = selected[0].row()
        asset = self._row_asset_map.get(row)
        if asset:
            self._load_linked_transactions(asset["name"])

    def _load_linked_transactions(self, asset_name: str | None):
        if asset_name:
            self._txn_lbl.setText(f"📜 Linked Investment Transactions for '{asset_name}'")
            txns = inv_svc.get_investment_transactions(asset_name=asset_name)
        elif self._active_tab != "All":
            self._txn_lbl.setText(f"📜 Investment Transactions Log ({self._active_tab})")
            txns = inv_svc.get_investment_transactions(category_filter=self._active_tab)
        else:
            self._txn_lbl.setText("📜 All Investment Transactions Log")
            txns = inv_svc.get_investment_transactions(category_filter="All")

        self._txn_table.setRowCount(0)
        self._txn_table.setRowCount(len(txns))

        for row, t in enumerate(txns):
            self._txn_table.setItem(row, 0, QTableWidgetItem(t["date_str"]))

            item_amt = QTableWidgetItem(f"{self._currency}{t['amount']:,.2f}")
            item_amt.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_amt.setForeground(QColor(COLORS["COLOR_INCOME"]))
            self._txn_table.setItem(row, 1, item_amt)

            self._txn_table.setItem(row, 2, QTableWidgetItem(t["sub_label"]))
            self._txn_table.setItem(row, 3, QTableWidgetItem(t["payment_method"]))
            self._txn_table.setItem(row, 4, QTableWidgetItem(t["bank_name"]))
            self._txn_table.setItem(row, 5, QTableWidgetItem(t["notes"]))

    def _on_add_investment(self):
        dlg = AddInvestmentDialog(currency=self._currency, parent=self)
        if dlg.exec() == AddInvestmentDialog.Accepted:
            self.load_data()
            self.data_updated.emit()

    def _on_edit_investment(self, investment_id: int):
        dlg = AddInvestmentDialog(investment_id=investment_id, currency=self._currency, parent=self)
        if dlg.exec() == AddInvestmentDialog.Accepted:
            self.load_data()
            self.data_updated.emit()

    def _on_delete_investment(self, investment_id: int, asset_name: str):
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to delete investment asset '{asset_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            inv_svc.delete_investment(investment_id)
            self.load_data()
            self.data_updated.emit()
