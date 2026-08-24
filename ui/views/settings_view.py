"""
SettingsView — PySide6 modern settings panel.
"""

from __future__ import annotations

import os
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QCheckBox, QFileDialog, QMessageBox, QScrollArea, QFrame, QComboBox,
    QInputDialog
)

from db.database import (
    load_config, save_config, test_connection, get_db_profiles,
    get_active_profile_name, save_db_profile, delete_db_profile,
    set_active_db_profile, init_engine, init_db
)
import services.export_service as exp_svc
import services.budget_service as bgt_svc
from ui.styles.theme import COLORS
from ui.widgets.icons import get_icon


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
    data_refreshed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingsView")
        self._build_ui()
        self._reload_profiles_list()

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

        # Header Row with Refresh All Data Button
        top_header_layout = QHBoxLayout()
        title = QLabel("Settings & Database Configuration")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))
        title.setStyleSheet(f"color: {COLORS['TEXT_PRIMARY']};")
        top_header_layout.addWidget(title)

        refresh_all_btn = QPushButton(" Refresh / Recall All Data")
        refresh_all_btn.setIcon(get_icon("refresh", "#000000", 16))
        refresh_all_btn.setFixedHeight(38)
        refresh_all_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        refresh_all_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 16px;"
        )
        refresh_all_btn.clicked.connect(self._refresh_and_recall_data)
        top_header_layout.addWidget(refresh_all_btn, alignment=Qt.AlignRight)

        layout.addLayout(top_header_layout)

        # ── 1. MYSQL CONNECTION SETTINGS ──────────────────────────────────────
        card1 = QFrame()
        card1.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        c1_lay = QVBoxLayout(card1)
        c1_lay.setContentsMargins(16, 14, 16, 16)
        c1_lay.setSpacing(12)

        s1_title = QLabel("Database Configuration Profiles")
        s1_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s1_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        c1_lay.addWidget(s1_title)

        # Profile selection & management row
        prof_row = QHBoxLayout()
        prof_lbl = QLabel("Configuration Profile:")
        prof_lbl.setFixedWidth(130)
        prof_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 11px;")

        self._profile_combo = QComboBox()
        self._profile_combo.setFixedHeight(30)
        self._profile_combo.setStyleSheet(
            f"QComboBox {{ background: {COLORS['BG_DARK']}; color: {COLORS['TEXT_PRIMARY']}; border: 1px solid {COLORS['BORDER']}; border-radius: 4px; padding: 0 8px; }}"
        )
        self._profile_combo.currentTextChanged.connect(self._on_profile_selected)

        self._active_status_lbl = QLabel("")
        self._active_status_lbl.setFont(QFont("Segoe UI", 9, QFont.Bold))

        new_prof_btn = QPushButton(" New Profile")
        new_prof_btn.setIcon(get_icon("add", COLORS["TEXT_PRIMARY"], 14))
        new_prof_btn.setFixedHeight(30)
        new_prof_btn.clicked.connect(self._add_new_profile)

        del_prof_btn = QPushButton(" Delete Profile")
        del_prof_btn.setIcon(get_icon("trash", COLORS["COLOR_EXPENSE"], 14))
        del_prof_btn.setFixedHeight(30)
        del_prof_btn.clicked.connect(self._delete_profile)

        prof_row.addWidget(prof_lbl)
        prof_row.addWidget(self._profile_combo, 1)
        prof_row.addWidget(self._active_status_lbl)
        prof_row.addWidget(new_prof_btn)
        prof_row.addWidget(del_prof_btn)
        c1_lay.addLayout(prof_row)

        c1_lay.addWidget(QLabel("Connection Credentials:"))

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
            lbl.setFixedWidth(130)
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

        save_db_btn = QPushButton("💾 Save Profile")
        save_db_btn.setFixedHeight(34)
        save_db_btn.clicked.connect(self._save_current_profile)

        activate_db_btn = QPushButton("⚡ Save & Activate Profile")
        activate_db_btn.setFixedHeight(34)
        activate_db_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        activate_db_btn.setStyleSheet(
            f"background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 14px;"
        )
        activate_db_btn.clicked.connect(self._activate_current_profile)

        btn_row.addWidget(self._test_btn)
        btn_row.addWidget(save_db_btn)
        btn_row.addWidget(activate_db_btn)
        c1_lay.addLayout(btn_row)

        layout.addWidget(card1)

        # ── 2. APP PREFERENCES ────────────────────────────────────────────────
        card2 = QFrame()
        card2.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
        )
        c2_lay = QVBoxLayout(card2)
        c2_lay.setContentsMargins(18, 16, 18, 18)
        c2_lay.setSpacing(14)

        s2_title = QLabel("Application Preferences & Carry-Forward")
        s2_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s2_title.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        c2_lay.addWidget(s2_title)

        curr_row = QHBoxLayout()
        c_lbl = QLabel("Currency Symbol:")
        c_lbl.setFixedWidth(140)
        c_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 12px;")

        self._curr_entry = QLineEdit(cfg.get("app", "currency_symbol", fallback="₹"))
        self._curr_entry.setFixedWidth(70)
        self._curr_entry.setFixedHeight(32)

        curr_row.addWidget(c_lbl)
        curr_row.addWidget(self._curr_entry)
        curr_row.addStretch()
        c2_lay.addLayout(curr_row)

        # Carry forward section box
        cf_box = QFrame()
        cf_box.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_DARK']}; border: 1px solid {COLORS['BORDER']}; border-radius: 8px; }}"
        )
        cf_lay = QVBoxLayout(cf_box)
        cf_lay.setContentsMargins(14, 12, 14, 12)
        cf_lay.setSpacing(6)

        self._carry_chk = QCheckBox(" Enable Monthly Surplus Carry-Forward")
        self._carry_chk.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._carry_chk.setChecked(cfg.getboolean("app", "carry_forward_default", fallback=True))
        self._carry_chk.setCursor(Qt.PointingHandCursor)
        self._carry_chk.setStyleSheet(
            f"QCheckBox {{ color: {COLORS['TEXT_PRIMARY']}; border: none; }}"
            f"QCheckBox::indicator {{ width: 18px; height: 18px; }}"
        )
        cf_lay.addWidget(self._carry_chk)

        cf_desc = QLabel(
            "When enabled, any unspent net balance / savings surplus from the previous calendar month is automatically added to the current month's Available Balance."
        )
        cf_desc.setFont(QFont("Segoe UI", 9))
        cf_desc.setWordWrap(True)
        cf_desc.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']}; border: none; padding-left: 24px;")
        cf_lay.addWidget(cf_desc)

        self._apply_all_chk = QCheckBox(" Apply this setting to existing monthly budgets immediately")
        self._apply_all_chk.setChecked(True)
        self._apply_all_chk.setFont(QFont("Segoe UI", 9))
        self._apply_all_chk.setCursor(Qt.PointingHandCursor)
        self._apply_all_chk.setStyleSheet(
            f"QCheckBox {{ color: {COLORS['ACCENT']}; border: none; margin-top: 6px; padding-left: 24px; }}"
        )
        cf_lay.addWidget(self._apply_all_chk)

        c2_lay.addWidget(cf_box)

        save_pref_btn = QPushButton(" Save Preferences")
        save_pref_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        save_pref_btn.setFixedHeight(36)
        save_pref_btn.setCursor(Qt.PointingHandCursor)
        save_pref_btn.setStyleSheet(
            f"QPushButton {{ background-color: {COLORS['ACCENT']}; color: #000000; border-radius: 6px; padding: 0 20px; border: none; }}"
            f"QPushButton:hover {{ background-color: {COLORS['ACCENT_HOVER']}; }}"
        )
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

    def _reload_profiles_list(self, select_name: str | None = None):
        profiles = get_db_profiles()
        active_name = get_active_profile_name()

        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        
        target = select_name or active_name
        idx_to_select = 0

        for idx, prof_name in enumerate(profiles.keys()):
            display_str = prof_name + (" (Active)" if prof_name == active_name else "")
            self._profile_combo.addItem(display_str, userData=prof_name)
            if prof_name == target:
                idx_to_select = idx

        self._profile_combo.setCurrentIndex(idx_to_select)
        self._profile_combo.blockSignals(False)
        self._on_profile_selected()

    def _on_profile_selected(self, text: str = ""):
        current_prof = self._profile_combo.currentData()
        if not current_prof:
            return
        
        profiles = get_db_profiles()
        active_name = get_active_profile_name()

        if current_prof == active_name:
            self._active_status_lbl.setText("● Active Connection Profile")
            self._active_status_lbl.setStyleSheet("color: #10b981;") # emerald green
        else:
            self._active_status_lbl.setText("○ Inactive Profile")
            self._active_status_lbl.setStyleSheet(f"color: {COLORS['TEXT_SECONDARY']};")

        prof_data = profiles.get(current_prof, {})
        for key in ["host", "port", "user", "password", "database", "ssl_ca"]:
            val = prof_data.get(key, "")
            if key in self._entries:
                self._entries[key].setText(val)

    def _add_new_profile(self):
        name, ok = QInputDialog.getText(self, "New DB Profile", "Enter name for the new Database Profile:")
        if ok and name.strip():
            prof_name = name.strip()
            profiles = get_db_profiles()
            if prof_name in profiles:
                QMessageBox.warning(self, "Duplicate Profile", f"Profile '{prof_name}' already exists.")
                return
            
            # Save default configuration under new profile name
            current_fields = {k: entry.text().strip() for k, entry in self._entries.items()}
            save_db_profile(prof_name, current_fields, set_active=False)
            self._reload_profiles_list(select_name=prof_name)

    def _delete_profile(self):
        current_prof = self._profile_combo.currentData()
        if not current_prof:
            return
        active_name = get_active_profile_name()
        if current_prof == active_name:
            QMessageBox.warning(self, "Cannot Delete Active Profile", "You cannot delete the currently active DB profile. Switch to another profile first.")
            return

        reply = QMessageBox.question(
            self, "Confirm Delete Profile",
            f"Are you sure you want to delete database profile '{current_prof}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            if delete_db_profile(current_prof):
                QMessageBox.information(self, "Deleted", f"Profile '{current_prof}' deleted successfully.")
                self._reload_profiles_list()

    def _get_current_fields(self) -> dict[str, str]:
        return {k: entry.text().strip() for k, entry in self._entries.items()}

    def _save_current_profile(self):
        current_prof = self._profile_combo.currentData()
        if not current_prof:
            return
        fields = self._get_current_fields()
        save_db_profile(current_prof, fields, set_active=False)
        QMessageBox.information(self, "Saved", f"Profile '{current_prof}' saved successfully.")
        self._reload_profiles_list(select_name=current_prof)

    def _activate_current_profile(self):
        current_prof = self._profile_combo.currentData()
        if not current_prof:
            return
        fields = self._get_current_fields()
        save_db_profile(current_prof, fields, set_active=True)
        try:
            init_engine(reconnect=True)
            init_db()
            self._reload_profiles_list(select_name=current_prof)
            self.data_refreshed.emit()
            QMessageBox.information(
                self, "Profile Activated",
                f"DB Profile '{current_prof}' is now active.\nEngine reconnected and data views refreshed!"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Connection Error", f"Failed to connect using profile '{current_prof}':\n{exc}")

    def _refresh_and_recall_data(self):
        try:
            init_engine(reconnect=True)
            init_db()
            self._reload_profiles_list()
            self.data_refreshed.emit()
            QMessageBox.information(
                self, "Data Recalled & Refreshed",
                "Database connection re-established and all data views have been recalled and refreshed successfully!"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error Refreshing Data", f"Failed to recall database data:\n{exc}")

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

    def _save_app_prefs(self):
        cfg = load_config()
        if not cfg.has_section("app"):
            cfg.add_section("app")

        curr_sym = self._curr_entry.text().strip() or "₹"
        cfg.set("app", "currency_symbol", curr_sym)

        is_cf_on = self._carry_chk.isChecked()
        apply_existing = self._apply_all_chk.isChecked()

        cfg.set("app", "carry_forward_default", "true" if is_cf_on else "false")
        save_config(cfg)

        bgt_svc.set_global_carry_forward(is_cf_on, apply_to_all_budgets=apply_existing)

        status_text = "ON (Active)" if is_cf_on else "OFF (Disabled)"
        QMessageBox.information(
            self,
            "Preferences Saved",
            f"Application preferences saved successfully!\n\n• Carry-Forward: {status_text}\n• Currency: {curr_sym}"
        )
        self.data_refreshed.emit()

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
            self.data_refreshed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def load_data(self, *args):
        self._reload_profiles_list()
        cfg = load_config()
        self._curr_entry.setText(cfg.get("app", "currency_symbol", fallback="₹"))
        self._carry_chk.setChecked(cfg.getboolean("app", "carry_forward_default", fallback=True))

    def on_month_synced(self, *args):
        pass

