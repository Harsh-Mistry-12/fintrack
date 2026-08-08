"""
SettingsView — PySide6 modern settings panel.
"""

from __future__ import annotations

import os
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QCheckBox, QFileDialog, QMessageBox, QScrollArea, QFrame
)

from db.database import load_config, save_config, test_connection
import services.export_service as exp_svc
from ui.styles.theme import COLORS


class ConnTestThread(QThread):
    finished_signal = Signal(bool, str)

    def __init__(self, host, port, user, password, database, ssl_ca):
        super().__init__()
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.ssl_ca = ssl_ca

    def run(self):
        ok, msg = test_connection(
            self.host, self.port, self.user, self.password, self.database, self.ssl_ca
        )
        self.finished_signal.emit(ok, msg)


class SettingsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingsView")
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

        title = QLabel("Settings & Database Configuration")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        layout.addWidget(title)

        # ── 1. MYSQL CONNECTION SETTINGS ──────────────────────────────────────
        card1 = QFrame()
        card1.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        c1_lay = QVBoxLayout(card1)
        c1_lay.setContentsMargins(16, 14, 16, 16)
        c1_lay.setSpacing(10)

        s1_title = QLabel("MySQL Server Connection")
        s1_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s1_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        c1_lay.addWidget(s1_title)

        self._entries = {}
        fields = [
            ("host", "Host", "127.0.0.1"),
            ("port", "Port", "3306"),
            ("user", "User", "root"),
            ("password", "Password", ""),
            ("database", "Database Name", "budget_tracker"),
            ("ssl_ca", "SSL CA File (.pem)", ""),
        ]

        cfg = load_config()
        for key, label, default in fields:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setFixedWidth(120)
            lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")

            val = cfg.get("database", key, fallback=default)
            entry = QLineEdit(val)
            if key == "password":
                entry.setEchoMode(QLineEdit.Password)

            row.addWidget(lbl)
            row.addWidget(entry)

            if key == "ssl_ca":
                browse_btn = QPushButton("Browse...")
                browse_btn.setFixedWidth(80)
                browse_btn.clicked.connect(lambda checked=False, e=entry: self._browse_ssl_ca(e))
                row.addWidget(browse_btn)

            c1_lay.addLayout(row)
            self._entries[key] = entry

        btn_row = QHBoxLayout()
        self._test_btn = QPushButton("🔌 Test Connection")
        self._test_btn.setFixedHeight(34)
        self._test_btn.clicked.connect(self._test_conn)

        save_db_btn = QPushButton("💾 Save Database Settings")
        save_db_btn.setFixedHeight(34)
        save_db_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        save_db_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 14px;"
        )
        save_db_btn.clicked.connect(self._save_db_config)

        btn_row.addWidget(self._test_btn)
        btn_row.addWidget(save_db_btn)
        c1_lay.addLayout(btn_row)

        layout.addWidget(card1)

        # ── 2. APP PREFERENCES ────────────────────────────────────────────────
        card2 = QFrame()
        card2.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        c2_lay = QVBoxLayout(card2)
        c2_lay.setContentsMargins(16, 14, 16, 16)
        c2_lay.setSpacing(10)

        s2_title = QLabel("Application Preferences")
        s2_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s2_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        c2_lay.addWidget(s2_title)

        curr_row = QHBoxLayout()
        c_lbl = QLabel("Currency Symbol")
        c_lbl.setFixedWidth(120)
        c_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")

        self._curr_entry = QLineEdit(cfg.get("app", "currency_symbol", fallback="₹"))
        self._curr_entry.setFixedWidth(60)

        curr_row.addWidget(c_lbl)
        curr_row.addWidget(self._curr_entry)
        curr_row.addStretch()
        c2_lay.addLayout(curr_row)

        self._carry_chk = QCheckBox("Enable Carry-Forward by default for new months")
        self._carry_chk.setChecked(cfg.getboolean("app", "default_carry_forward", fallback=True))
        self._carry_chk.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")
        c2_lay.addWidget(self._carry_chk)

        save_pref_btn = QPushButton("Save Preferences")
        save_pref_btn.setFixedHeight(34)
        save_pref_btn.clicked.connect(self._save_app_prefs)
        c2_lay.addWidget(save_pref_btn, alignment=Qt.AlignLeft)

        layout.addWidget(card2)

        # ── 3. DATA BACKUP & IMPORT ────────────────────────────────────────────
        card3 = QFrame()
        card3.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        c3_lay = QVBoxLayout(card3)
        c3_lay.setContentsMargins(16, 14, 16, 16)
        c3_lay.setSpacing(10)

        s3_title = QLabel("Data Backup & CSV Import")
        s3_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s3_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        c3_lay.addWidget(s3_title)

        ops_row = QHBoxLayout()
        backup_btn = QPushButton("🗜 Backup Now (Zip)")
        backup_btn.setFixedHeight(34)
        backup_btn.clicked.connect(self._run_backup)

        import_btn = QPushButton("⬆ Import from CSV")
        import_btn.setFixedHeight(34)
        import_btn.clicked.connect(self._run_csv_import)

        ops_row.addWidget(backup_btn)
        ops_row.addWidget(import_btn)
        c3_lay.addLayout(ops_row)

        layout.addWidget(card3)

        scroll.setWidget(container)
        root.addWidget(scroll)

    def _browse_ssl_ca(self, entry: QLineEdit):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select SSL CA Certificate File", "", "PEM Files (*.pem);;All Files (*)"
        )
        if path:
            entry.setText(path)

    def _test_conn(self):
        host = self._entries["host"].text().strip()
        port = self._entries["port"].text().strip()
        user = self._entries["user"].text().strip()
        password = self._entries["password"].text().strip()
        database = self._entries["database"].text().strip()
        ssl_ca = self._entries["ssl_ca"].text().strip()

        self._test_btn.setEnabled(False)
        self._test_btn.setText("🔌 Connecting...")

        self._conn_thread = ConnTestThread(host, port, user, password, database, ssl_ca)
        self._conn_thread.finished_signal.connect(self._on_test_conn_finished)
        self._conn_thread.start()

    def _on_test_conn_finished(self, ok, msg):
        self._test_btn.setEnabled(True)
        self._test_btn.setText("🔌 Test Connection")
        if ok:
            QMessageBox.information(self, "Success", "Connection successful! MySQL server is reachable.")
        else:
            QMessageBox.critical(self, "Connection Failed", f"Could not connect to MySQL server:\n{msg}")

    def _save_db_config(self):
        cfg = load_config()
        if not cfg.has_section("database"):
            cfg.add_section("database")

        for key, entry in self._entries.items():
            cfg.set("database", key, entry.text().strip())

        save_config(cfg)
        QMessageBox.information(self, "Saved", "Database configuration saved to config.ini.")

    def _save_app_prefs(self):
        cfg = load_config()
        if not cfg.has_section("app"):
            cfg.add_section("app")

        cfg.set("app", "currency_symbol", self._curr_entry.text().strip())
        cfg.set("app", "default_carry_forward", "true" if self._carry_chk.isChecked() else "false")

        save_config(cfg)
        QMessageBox.information(self, "Saved", "Application preferences saved.")

    def _run_backup(self):
        try:
            path = exp_svc.backup_data("data/backups")
            QMessageBox.information(self, "Backup Complete", f"Backup created successfully:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _run_csv_import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV Files (*.csv)")
        if not path: return
        try:
            count = exp_svc.import_transactions_csv(path, budget_id=1)
            QMessageBox.information(self, "Import Complete", f"Imported {count} transactions from CSV.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def load_data(self, *args):
        pass

    def on_month_synced(self, *args):
        pass
