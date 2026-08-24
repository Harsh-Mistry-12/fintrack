"""
MainWindow — PySide6 modern application window shell.
"""

from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QPushButton, QLabel, QFrame
)

from db.database import load_config
import services.export_service as exp_svc
from ui.views.dashboard_view import DashboardView
from ui.views.transactions_view import TransactionsView
from ui.views.banks_cards_view import BanksCardsView
from ui.views.investments_view import InvestmentsView
from ui.views.reports_view import ReportsView
from ui.views.categories_view import CategoriesView
from ui.views.history_view import HistoryView
from ui.views.settings_view import SettingsView
from ui.views.bills_view import BillsView
from ui.styles.theme import COLORS, GLOBAL_QSS
from ui.widgets.icons import get_icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        cfg = load_config()
        currency = cfg.get("app", "currency_symbol", fallback="₹")

        self.setWindowTitle("FinTrack")
        self.resize(1600, 900)
        self.setMinimumSize(1200, 700)
        self.setStyleSheet(GLOBAL_QSS)

        self._currency = currency
        today = date.today()
        self._cur_month = today.month
        self._cur_year = today.year
        self._current_view_name = "dashboard"
        self._dirty_views = {"dashboard", "transactions", "banks", "bills", "investments", "reports", "categories", "history"}

        self._build_ui(currency)
        self._show_view("dashboard")

    def _build_ui(self, currency: str):
        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── SIDEBAR ───────────────────────────────────────────────────────────
        sidebar = QFrame()
        sidebar.setFixedWidth(220)
        sidebar.setStyleSheet(f"QFrame {{ background-color: {COLORS['BG_SIDEBAR']}; border: none; }}")

        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(12, 20, 12, 20)
        sb_layout.setSpacing(4)

        logo_layout = QHBoxLayout()
        logo_layout.setContentsMargins(8, 0, 8, 20)
        logo_layout.setSpacing(8)
        logo_icon_lbl = QLabel()
        logo_icon_lbl.setPixmap(get_icon("wallet", COLORS["ACCENT"], 22).pixmap(22, 22))
        logo = QLabel("FinTrack")
        logo.setFont(QFont("Segoe UI", 14, QFont.Bold))
        logo.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']}; border: none;")
        logo_layout.addWidget(logo_icon_lbl)
        logo_layout.addWidget(logo)
        logo_layout.addStretch()
        sb_layout.addLayout(logo_layout)

        nav_items = [
            ("dashboard",    "Dashboard"),
            ("transactions", "Transactions"),
            ("banks",        "Banks & Cards"),
            ("bills",        "Bill Tracker"),
            ("investments",  "Investments"),
            ("reports",      "Reports"),
            ("categories",   "Categories"),
            ("history",      "History"),
        ]

        self._nav_btns = {}
        for key, label in nav_items:
            btn = QPushButton(f"  {label}")
            btn.setIcon(get_icon(key, COLORS["TEXT_SECONDARY"], 18))
            btn.setIconSize(QSize(18, 18))
            btn.setFixedHeight(42)
            btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(self._make_nav_cmd(key))
            sb_layout.addWidget(btn)
            self._nav_btns[key] = btn

        sb_layout.addStretch()

        settings_btn = QPushButton("  Settings")
        settings_btn.setIcon(get_icon("settings", COLORS["TEXT_SECONDARY"], 18))
        settings_btn.setIconSize(QSize(18, 18))
        settings_btn.setFixedHeight(42)
        settings_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.clicked.connect(self._make_nav_cmd("settings"))
        sb_layout.addWidget(settings_btn)
        self._nav_btns["settings"] = settings_btn

        root.addWidget(sidebar)

        # ── STACKED VIEW CONTAINER ─────────────────────────────────────────────
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"QStackedWidget {{ background-color: {COLORS['BG_DARK']}; }}")

        self.views = {
            "dashboard":    DashboardView(currency=currency),
            "transactions": TransactionsView(currency=currency),
            "banks":        BanksCardsView(currency=currency),
            "bills":        BillsView(currency=currency),
            "investments":  InvestmentsView(currency=currency),
            "reports":      ReportsView(currency=currency),
            "categories":   CategoriesView(),
            "history":      HistoryView(currency=currency),
            "settings":     SettingsView(),
        }

        # Connect synchronization signals
        self.views["dashboard"].month_changed.connect(self._on_month_changed)
        self.views["dashboard"].navigate_transactions.connect(self.navigate_to_transactions)
        self.views["investments"].data_updated.connect(self._refresh_all_views)
        self.views["reports"].navigate_transactions.connect(self.navigate_to_transactions)
        self.views["transactions"].month_changed.connect(self._on_month_changed)
        self.views["transactions"].data_updated.connect(self._refresh_all_views)
        self.views["banks"].month_changed.connect(self._on_month_changed)
        self.views["banks"].data_updated.connect(self._refresh_all_views)
        self.views["bills"].month_changed.connect(self._on_month_changed)
        self.views["bills"].data_updated.connect(self._refresh_all_views)
        self.views["categories"].category_changed.connect(self._on_categories_changed)
        self.views["settings"].data_refreshed.connect(self._refresh_all_views)

        for view in self.views.values():
            self._stack.addWidget(view)

        root.addWidget(self._stack)

    def navigate_to_transactions(self, txn_type: str = "expense"):
        self._show_view("transactions")
        txn_view = self.views["transactions"]
        if hasattr(txn_view, "_switch_type"):
            txn_view._switch_type(txn_type)

    def _make_nav_cmd(self, view_name: str):
        return lambda: self._show_view(view_name)

    def _show_view(self, name: str):
        self._current_view_name = name
        for k, btn in self._nav_btns.items():
            if k == name:
                btn.setIcon(get_icon(k, COLORS["ACCENT"], 18))
                btn.setStyleSheet(
                    f"background-color: {COLORS['BG_HOVER']}; color: {COLORS['ACCENT']}; border: none; border-radius: 8px; text-align: left; padding-left: 12px;"
                )
            else:
                btn.setIcon(get_icon(k, COLORS["TEXT_SECONDARY"], 18))
                btn.setStyleSheet(
                    f"background-color: transparent; color: {COLORS['TEXT_SECONDARY']}; border: none; border-radius: 8px; text-align: left; padding-left: 12px;"
                )

        view = self.views[name]
        self._stack.setCurrentWidget(view)
        if name in self._dirty_views:
            if hasattr(view, "load_data"):
                if name in ("dashboard", "transactions", "bills", "banks"):
                    view.load_data(self._cur_month, self._cur_year)
                else:
                    view.load_data()
            self._dirty_views.discard(name)

    def _mark_all_dirty(self):
        self._dirty_views = {"dashboard", "transactions", "banks", "bills", "investments", "reports", "categories", "history"}

    def _load_active_view(self):
        name = self._current_view_name
        view = self.views[name]
        if hasattr(view, "load_data"):
            if name in ("dashboard", "transactions", "bills", "banks"):
                view.load_data(self._cur_month, self._cur_year)
            else:
                view.load_data()
        self._dirty_views.discard(name)

    def _on_month_changed(self, month: int, year: int):
        self._cur_month = month
        self._cur_year = year
        self._mark_all_dirty()
        self._load_active_view()

    def _refresh_all_views(self):
        self._mark_all_dirty()
        self._load_active_view()

    def _on_categories_changed(self):
        self.views["transactions"]._refresh_categories()
        self.views["transactions"]._refresh_sources()

    def closeEvent(self, event):
        cfg = load_config()
        if cfg.getboolean("app", "backup_on_close", fallback=True):
            try:
                exp_svc.backup_data("data/backups")
            except Exception:
                pass
        event.accept()
