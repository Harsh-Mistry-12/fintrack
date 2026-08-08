"""
Monthly Budget Tracker — Entry Point (PySide6 Native Desktop App).
"""

import sys
import os

from PySide6.QtWidgets import QApplication, QMessageBox
from db.database import init_db
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Initialize Database Schema
    try:
        init_db()
    except Exception as exc:
        msg = (
            f"Failed to initialize database: {exc}\n\n"
            "Please ensure MySQL is running locally and credentials in config.ini are correct."
        )
        QMessageBox.critical(None, "Database Connection Error", msg)
        sys.exit(1)

    main_win = MainWindow()
    main_win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
