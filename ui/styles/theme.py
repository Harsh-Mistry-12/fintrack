"""
PySide6 Theme Design System — Premium dark mode palette, QSS helpers, and typography tokens.
Notion simplicity + Linear.app cleanliness + Windows 11 Fluent dark aesthetics.
"""

from __future__ import annotations

COLORS: dict[str, str] = {
    "BG_DARK":       "#0B0F19",   # Deep charcoal/navy window background
    "BG_SIDEBAR":    "#111726",   # Sidebar panel
    "BG_CARD":       "#161E2E",   # Card surface
    "BG_HOVER":      "#222E42",   # Hover state
    "BG_INPUT":      "#0D1322",   # Input background

    "ACCENT":        "#38BDF8",   # Sky Blue
    "ACCENT_HOVER":  "#0284C7",   # Darker Sky Blue
    "ACCENT_MUTED":  "#1E3A5F",

    "COLOR_INCOME":     "#10B981",   # Emerald Green
    "COLOR_EXPENSE":    "#F43F5E",   # Rose Red
    "COLOR_SAVING":     "#38BDF8",   # Sky Blue
    "COLOR_INVESTMENT": "#8B5CF6",   # Purple
    "COLOR_DONATION":   "#F59E0B",   # Amber

    "TEXT_PRIMARY":   "#F8FAFC",   # White
    "TEXT_SECONDARY": "#94A3B8",   # Light Gray
    "TEXT_MUTED":     "#64748B",   # Slate Gray

    "BORDER":         "#1E293B",   # Subtle border
    "BORDER_LIGHT":   "#334155",
}

TYPE_META: dict[str, dict] = {
    "income":     {"label": "Income",     "color": COLORS["COLOR_INCOME"],     "icon": "💰"},
    "expense":    {"label": "Expense",    "color": COLORS["COLOR_EXPENSE"],    "icon": "💸"},
    "saving":     {"label": "Saving",     "color": COLORS["COLOR_SAVING"],     "icon": "🏦"},
    "investment": {"label": "Investment", "color": COLORS["COLOR_INVESTMENT"], "icon": "📈"},
    "donation":   {"label": "Donation",   "color": COLORS["COLOR_DONATION"],   "icon": "❤️"},
}

TRANSACTION_TYPES = ["income", "expense", "saving", "investment", "donation"]
PAYMENT_METHODS          = ["Bank", "Autopay", "Cash", "UPI", "Debit Card", "Credit Card", "Bank Transfer", "Cheque", "Other"]
SAVING_PAYMENT_MODES     = ["Bank", "Cash"]
INVESTMENT_PAYMENT_MODES = ["Bank", "Autopay", "Cash", "UPI"]
DONATION_PAYMENT_MODES   = ["Bank", "Autopay", "Cash", "UPI"]

INVESTMENT_TYPES  = ["Mutual Fund", "Stocks / Equities", "Fixed Deposit", "Crypto", "Gold / Silver", "Real Estate", "PPF / NPS", "Bonds", "Other"]
SAVING_LABELS     = ["Emergency Fund", "Goal-based Saving", "House / Down Payment", "Vacation Fund", "Education Fund", "General Savings", "Other"]

# Global PySide6 Qt Stylesheet
GLOBAL_QSS = f"""
QWidget {{
    background: transparent;
    color: {COLORS['TEXT_PRIMARY']};
    font-family: "Segoe UI", sans-serif;
}}

QMainWindow, QDialog {{
    background: {COLORS['BG_DARK']};
}}

QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit {{
    background-color: {COLORS['BG_INPUT']};
    color: {COLORS['TEXT_PRIMARY']};
    border: 1px solid {COLORS['BORDER_LIGHT']};
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}}

QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{
    border: 1px solid {COLORS['ACCENT']};
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLORS['BG_CARD']};
    color: {COLORS['TEXT_PRIMARY']};
    selection-background-color: {COLORS['BG_HOVER']};
    border: 1px solid {COLORS['BORDER']};
}}

QTableWidget {{
    background-color: {COLORS['BG_CARD']};
    color: {COLORS['TEXT_PRIMARY']};
    border: 1px solid {COLORS['BORDER']};
    border-radius: 10px;
    gridline-color: transparent;
    font-size: 12px;
    outline: none;
}}

QHeaderView::section {{
    background-color: {COLORS['BG_SIDEBAR']};
    color: {COLORS['TEXT_SECONDARY']};
    font-weight: bold;
    font-size: 11px;
    border: none;
    border-bottom: 1px solid {COLORS['BORDER_LIGHT']};
    padding: 8px 12px;
}}

QTableWidget::item {{
    padding: 8px 12px;
    border-bottom: 1px solid {COLORS['BORDER']};
}}

QTableWidget::item:selected {{
    background-color: {COLORS['BG_HOVER']};
    color: {COLORS['TEXT_PRIMARY']};
}}

QScrollBar:vertical {{
    background: {COLORS['BG_DARK']};
    width: 8px;
    margin: 0px;
}}

QScrollBar::handle:vertical {{
    background: {COLORS['BORDER_LIGHT']};
    min-height: 20px;
    border-radius: 4px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""

MPL_RC: dict[str, object] = {
    "figure.facecolor":      COLORS["BG_CARD"],
    "axes.facecolor":        COLORS["BG_CARD"],
    "axes.edgecolor":        COLORS["BORDER"],
    "axes.labelcolor":       COLORS["TEXT_SECONDARY"],
    "axes.titlecolor":       COLORS["TEXT_PRIMARY"],
    "xtick.color":           COLORS["TEXT_SECONDARY"],
    "ytick.color":           COLORS["TEXT_SECONDARY"],
    "text.color":            COLORS["TEXT_PRIMARY"],
    "grid.color":            COLORS["BORDER"],
    "grid.alpha":            0.3,
    "font.size":             9,
    "figure.autolayout":     True,
}

DONUT_PALETTE = [
    "#38BDF8", "#8B5CF6", "#F59E0B", "#10B981", "#F43F5E",
    "#06B6D4", "#EC4899", "#14B8A6", "#EF4444", "#A78BFA",
]
