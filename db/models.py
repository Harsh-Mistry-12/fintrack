"""
SQLAlchemy ORM models for the Monthly Budget Tracker.

All monetary columns use Numeric(12, 2) — never FLOAT — to avoid
floating-point rounding errors that corrupt financial calculations.
"""

from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    Column, Integer, SmallInteger, String, Boolean,
    Numeric, Date, DateTime, Text, ForeignKey, Enum,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from db.database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Shared type constant
# ─────────────────────────────────────────────────────────────────────────────

TRANSACTION_TYPES = ("income", "expense", "saving", "investment", "donation", "cashback", "transfer")


# ─────────────────────────────────────────────────────────────────────────────
# Reference / Lookup tables
# ─────────────────────────────────────────────────────────────────────────────

class IncomeSource(Base):
    """User-editable list of income sources (Salary, Freelance, Gift, …)."""

    __tablename__ = "income_sources"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    name      = Column(String(100), nullable=False, unique=True)
    is_active = Column(Boolean, nullable=False, default=True)

    transactions = relationship(
        "Transaction", back_populates="source", foreign_keys="Transaction.source_id"
    )
    recurring_templates = relationship(
        "RecurringTemplate", back_populates="source", foreign_keys="RecurringTemplate.source_id"
    )


class ExpenseCategory(Base):
    """User-editable list of expense categories (Rent, Groceries, Travel, …)."""

    __tablename__ = "expense_categories"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    name      = Column(String(100), nullable=False, unique=True)
    is_active = Column(Boolean, nullable=False, default=True)

    transactions = relationship(
        "Transaction", back_populates="category", foreign_keys="Transaction.category_id"
    )
    recurring_templates = relationship(
        "RecurringTemplate", back_populates="category", foreign_keys="RecurringTemplate.category_id"
    )


class BankAccount(Base):
    """User-editable list of bank accounts and credit cards."""

    __tablename__ = "bank_accounts"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    name      = Column(String(100), nullable=False, unique=True)
    type      = Column(String(20), nullable=False, default="bank") # "bank" or "credit_card"
    is_active = Column(Boolean, nullable=False, default=True)


# ─────────────────────────────────────────────────────────────────────────────
# Budget (monthly cycle)
# ─────────────────────────────────────────────────────────────────────────────

class Budget(Base):
    """
    One record per calendar month.
    Uniqueness is enforced by the (month, year) composite constraint.
    """

    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("month", "year", name="uq_budget_month_year"),
    )

    id                    = Column(Integer,      primary_key=True, autoincrement=True)
    month                 = Column(SmallInteger, nullable=False)          # 1–12
    year                  = Column(SmallInteger, nullable=False)
    carry_forward_enabled = Column(Boolean,      nullable=False, default=True)
    carry_forward_amount  = Column(Numeric(12, 2), nullable=False, default=0)
    start_cash            = Column(Numeric(12, 2), nullable=False, default=0)
    start_bank            = Column(Numeric(12, 2), nullable=False, default=0)
    start_card            = Column(Numeric(12, 2), nullable=False, default=0)
    created_at            = Column(DateTime,     nullable=False, default=datetime.utcnow)

    transactions = relationship(
        "Transaction",
        back_populates="budget",
        cascade="all, delete-orphan",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Transaction
# ─────────────────────────────────────────────────────────────────────────────

class Transaction(Base):
    """A single financial event (income, expense, saving, investment, or donation)."""

    __tablename__ = "transactions"

    id             = Column(Integer,               primary_key=True, autoincrement=True)
    budget_id      = Column(Integer,               ForeignKey("budgets.id", ondelete="CASCADE"), nullable=False, index=True)
    type           = Column(Enum(*TRANSACTION_TYPES), nullable=False, index=True)
    amount         = Column(Numeric(12, 2),        nullable=False)
    expected_amount = Column(Numeric(12, 2),        nullable=False, default=0)
    date           = Column(Date,                  nullable=False, index=True)
    category_id    = Column(Integer,               ForeignKey("expense_categories.id"), nullable=True, index=True)
    source_id      = Column(Integer,               ForeignKey("income_sources.id"),     nullable=True, index=True)
    sub_label      = Column(String(100),           nullable=True)
    payment_method = Column(String(50),            nullable=True)
    bank_name      = Column(String(100),           nullable=True)
    notes          = Column(Text,                  nullable=True)
    is_recurring   = Column(Boolean,               nullable=False, default=False)
    created_at     = Column(DateTime,              nullable=False, default=datetime.utcnow)

    budget   = relationship("Budget",          back_populates="transactions")
    category = relationship("ExpenseCategory", back_populates="transactions", foreign_keys=[category_id], lazy="joined")
    source   = relationship("IncomeSource",    back_populates="transactions", foreign_keys=[source_id], lazy="joined")


# ─────────────────────────────────────────────────────────────────────────────
# Recurring Template
# ─────────────────────────────────────────────────────────────────────────────

class RecurringTemplate(Base):
    """
    Blueprint for a transaction that should repeat every month.
    """

    __tablename__ = "recurring_templates"

    id             = Column(Integer,                 primary_key=True, autoincrement=True)
    description    = Column(String(200),             nullable=False)
    type           = Column(Enum(*TRANSACTION_TYPES), nullable=False)
    amount         = Column(Numeric(12, 2),          nullable=False)
    category_id    = Column(Integer,                 ForeignKey("expense_categories.id"), nullable=True)
    source_id      = Column(Integer,                 ForeignKey("income_sources.id"),     nullable=True)
    sub_label      = Column(String(100),             nullable=True)
    payment_method = Column(String(50),              nullable=True)
    bank_name      = Column(String(100),           nullable=True)
    notes          = Column(Text,                    nullable=True)
    is_active      = Column(Boolean,                 nullable=False, default=True)
    created_at     = Column(DateTime,                nullable=False, default=datetime.utcnow)

    category = relationship("ExpenseCategory", back_populates="recurring_templates", foreign_keys=[category_id])
    source   = relationship("IncomeSource",    back_populates="recurring_templates", foreign_keys=[source_id])


# ─────────────────────────────────────────────────────────────────────────────
# Investment Portfolio
# ─────────────────────────────────────────────────────────────────────────────

INVESTMENT_CATEGORIES = (
    "Mutual Fund",
    "Physical Asset",
    "Stocks / Equities",
    "Fixed Deposit",
    "Real Estate",
    "Crypto",
    "PPF / NPS",
    "Other",
)

INVESTMENT_MODES = (
    "SIP",
    "Lump Sum",
    "Physical Purchase",
)


class InvestmentPortfolio(Base):
    """
    Detailed investment asset model (Mutual Funds, Physical Gold/Silver, Stocks, FDs, Real Estate, etc.).
    """

    __tablename__ = "investment_portfolio"

    id              = Column(Integer,        primary_key=True, autoincrement=True)
    name            = Column(String(150),    nullable=False)
    category        = Column(String(50),     nullable=False)
    institution     = Column(String(100),    nullable=True)
    mode            = Column(String(50),     nullable=False, default="SIP")
    amount_invested = Column(Numeric(12, 2), nullable=False, default=0)
    sip_amount      = Column(Numeric(12, 2), nullable=False, default=0)
    current_value   = Column(Numeric(12, 2), nullable=False, default=0)
    quantity        = Column(String(50),     nullable=True)
    start_date      = Column(Date,           nullable=False)
    folio_number    = Column(String(100),    nullable=True)
    status          = Column(String(20),     nullable=False, default="Active")
    notes           = Column(Text,           nullable=True)
    created_at      = Column(DateTime,       nullable=False, default=datetime.utcnow)


# ─────────────────────────────────────────────────────────────────────────────
# Bill Tracker Model
# ─────────────────────────────────────────────────────────────────────────────

class Bill(Base):
    """
    Monthly recurring or one-off bill item (Rent, Electricity, Credit Card, Broadband, Insurance, etc.)
    with paid status tracking.
    """

    __tablename__ = "bills"

    id             = Column(Integer,        primary_key=True, autoincrement=True)
    budget_id      = Column(Integer,        ForeignKey("budgets.id", ondelete="CASCADE"), nullable=False, index=True)
    title          = Column(String(150),    nullable=False)
    category_id    = Column(Integer,        ForeignKey("expense_categories.id"), nullable=True)
    amount         = Column(Numeric(12, 2), nullable=False, default=0)
    due_date       = Column(Date,           nullable=False)
    is_paid        = Column(Boolean,        nullable=False, default=False)
    paid_date      = Column(Date,           nullable=True)
    payment_method = Column(String(50),     nullable=True)
    bank_name      = Column(String(100),    nullable=True)
    notes          = Column(Text,           nullable=True)
    created_at     = Column(DateTime,       nullable=False, default=datetime.utcnow)

    budget   = relationship("Budget",          foreign_keys=[budget_id])
    category = relationship("ExpenseCategory", foreign_keys=[category_id], lazy="joined")


# ─────────────────────────────────────────────────────────────────────────────
# Bank Account Monthly Balance Model
# ─────────────────────────────────────────────────────────────────────────────

class BankAccountBalance(Base):
    """
    Monthly opening balance record for each bank account or credit card.
    """

    __tablename__ = "bank_account_balances"
    __table_args__ = (
        UniqueConstraint("budget_id", "bank_account_id", name="uq_budget_bank_account"),
    )

    id              = Column(Integer,        primary_key=True, autoincrement=True)
    budget_id       = Column(Integer,        ForeignKey("budgets.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id = Column(Integer,        ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False)
    opening_balance = Column(Numeric(12, 2), nullable=False, default=0)
    created_at      = Column(DateTime,       nullable=False, default=datetime.utcnow)

    budget       = relationship("Budget",      foreign_keys=[budget_id])
    bank_account = relationship("BankAccount", foreign_keys=[bank_account_id], lazy="joined")



