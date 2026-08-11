"""
SummaryCard — PySide6 modern compact financial stat card.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from ui.styles.theme import COLORS
from ui.widgets.icons import get_icon


class SummaryCard(QFrame):
    clicked = Signal()

    def __init__(
        self,
        title: str,
        icon: str,
        accent_color: str,
        currency: str = "₹",
        parent=None,
    ):
        super().__init__(parent)
        self._accent = accent_color
        self._currency = currency
        self._is_signed = False

        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['BG_CARD']}; border: 1px solid {COLORS['BORDER']}; border-radius: 12px; }}"
            f"QFrame:hover {{ border: 1px solid {accent_color}; }}"
        )

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 14, 10)
        root.setSpacing(10)

        # Left Accent Stripe (4px)
        stripe = QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(f"background-color: {self._accent}; border-radius: 2px;")
        root.addWidget(stripe)

        # Content Column
        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(2)

        # Row 1: Icon + Title
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        ico = QLabel()
        ico.setStyleSheet("border: none; background: transparent;")
        if icon in ("dashboard", "transactions", "bills", "investments", "reports", "categories", "history", "settings", "wallet", "check", "clock", "alert", "refresh", "add"):
            ico.setPixmap(get_icon(icon, accent_color, 16).pixmap(16, 16))
        else:
            ico.setText("")
        header.addWidget(ico)

        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_SECONDARY']}; font-size: 12px;")
        header.addWidget(t_lbl)
        header.addStretch()

        content.addLayout(header)

        # Row 2: Amount
        self._amount_lbl = QLabel(f"{self._currency}0.00")
        self._amount_lbl.setFont(QFont("Segoe UI", 18, QFont.Bold))
        self._amount_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")
        content.addWidget(self._amount_lbl)

        # Row 3: Subtitle
        self._sub_lbl = QLabel("")
        self._sub_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_MUTED']}; font-size: 10px;")
        content.addWidget(self._sub_lbl)

        root.addLayout(content)

    def set_amount(self, amount: float, sub_text: str = "") -> None:
        formatted = f"{self._currency}{abs(amount):,.2f}"
        if self._is_signed:
            if amount >= 0:
                color = COLORS["COLOR_INCOME"]
                prefix = "+"
            else:
                color = COLORS["COLOR_EXPENSE"]
                prefix = "−"
            self._amount_lbl.setText(f"{prefix}{formatted}")
            self._amount_lbl.setStyleSheet(f"border: none; color: {color};")
        else:
            self._amount_lbl.setText(formatted)
            self._amount_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']};")

        self._sub_lbl.setText(sub_text)

    def set_signed(self, signed: bool) -> None:
        self._is_signed = signed

    def set_currency(self, symbol: str) -> None:
        self._currency = symbol

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
