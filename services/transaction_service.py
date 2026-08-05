"""
Transaction CRUD and analytics service.

All public functions return plain Python dicts or lists of dicts so
the UI layer never holds detached SQLAlchemy ORM objects.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Optional

from sqlalchemy import func

from db.database import db_session
from db.models import Budget, Transaction, ExpenseCategory, IncomeSource


# ─────────────────────────────────────────────────────────────────────────────
# Private helpers
# ─────────────────────────────────────────────────────────────────────────────

def _txn_to_dict(t: Transaction) -> dict:
    return {
        "id":             t.id,
        "budget_id":      t.budget_id,
        "type":           t.type,
        "amount":         float(t.amount),
        "date":           t.date,
        "date_str":       t.date.strftime("%d %b %Y") if t.date else "",
        "category_id":    t.category_id,
        "category_name":  t.category.name if t.category else "",
        "source_id":      t.source_id,
        "source_name":    t.source.name if t.source else "",
        "sub_label":      t.sub_label or "",
        "payment_method": t.payment_method or "",
        "bank_name":      t.bank_name or "",
        "notes":          t.notes or "",
        "is_recurring":   t.is_recurring,
        "created_at":     t.created_at,
    }


def _months_back(n: int) -> tuple[int, int]:
    """Return (month, year) for n months before today."""
    today       = date.today()
    total       = today.year * 12 + (today.month - 1) - n
    return (total % 12) + 1, total // 12


# ─────────────────────────────────────────────────────────────────────────────
# CRUD
# ─────────────────────────────────────────────────────────────────────────────

def add_transaction(
    budget_id:      int,
    txn_type:       str,
    amount:         float,
    txn_date:       date,
    category_id:    Optional[int] = None,
    source_id:      Optional[int] = None,
    sub_label:      Optional[str] = None,
    payment_method: Optional[str] = None,
    bank_name:      Optional[str] = None,
    notes:          Optional[str] = None,
    is_recurring:   bool = False,
) -> dict:
    """Insert a new transaction and return its dict representation."""
    with db_session() as session:
        txn = Transaction(
            budget_id      = budget_id,
            type           = txn_type,
            amount         = amount,
            date           = txn_date,
            category_id    = category_id,
            source_id      = source_id,
            sub_label      = sub_label,
            payment_method = payment_method,
            bank_name      = bank_name,
            notes          = notes,
            is_recurring   = is_recurring,
        )
        session.add(txn)
        session.flush()
        return _txn_to_dict(txn)


def get_transactions(
    budget_id:    Optional[int] = None,
    txn_type:     Optional[str] = None,
    date_from:    Optional[date] = None,
    date_to:      Optional[date] = None,
    category_id:  Optional[int] = None,
    source_id:    Optional[int] = None,
    search:       Optional[str] = None,
) -> list[dict]:
    """Return transactions matching the given filters, newest-first."""
    with db_session() as session:
        q = (
            session.query(Transaction)
            .outerjoin(Transaction.category)
            .outerjoin(Transaction.source)
        )
        if budget_id   is not None: q = q.filter(Transaction.budget_id   == budget_id)
        if txn_type    is not None: q = q.filter(Transaction.type        == txn_type)
        if date_from   is not None: q = q.filter(Transaction.date        >= date_from)
        if date_to     is not None: q = q.filter(Transaction.date        <= date_to)
        if category_id is not None: q = q.filter(Transaction.category_id == category_id)
        if source_id   is not None: q = q.filter(Transaction.source_id   == source_id)
        if search:
            term = f"%{search}%"
            q = q.filter(
                Transaction.notes.ilike(term)
                | Transaction.sub_label.ilike(term)
                | Transaction.bank_name.ilike(term)
                | ExpenseCategory.name.ilike(term)
                | IncomeSource.name.ilike(term)
            )
        q = q.order_by(Transaction.date.desc(), Transaction.created_at.desc())
        return [_txn_to_dict(t) for t in q.all()]


def update_transaction(transaction_id: int, **kwargs) -> dict:
    """Update one or more fields of a transaction by ID."""
    allowed = {
        "type", "amount", "date", "category_id", "source_id",
        "sub_label", "payment_method", "bank_name", "notes",
    }
    with db_session() as session:
        txn = session.get(Transaction, transaction_id)
        if not txn:
            raise ValueError(f"Transaction id={transaction_id} not found.")
        for key, value in kwargs.items():
            if key in allowed:
                setattr(txn, key, value)
        return _txn_to_dict(txn)


def delete_transaction(transaction_id: int) -> None:
    """Permanently remove a transaction by ID."""
    with db_session() as session:
        txn = session.get(Transaction, transaction_id)
        if txn:
            session.delete(txn)


# ─────────────────────────────────────────────────────────────────────────────
# Analytics — per-budget
# ─────────────────────────────────────────────────────────────────────────────

def get_monthly_summary(budget_id: int) -> dict:
    """
    Return totals broken down by transaction type for a single budget month.
    Also includes carry-forward and the final available balance.
    """
    with db_session() as session:
        rows = (
            session.query(Transaction.type, func.sum(Transaction.amount))
            .filter_by(budget_id=budget_id)
            .group_by(Transaction.type)
            .all()
        )
        totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation")}
        for txn_type, total in rows:
            totals[txn_type] = float(total or 0)

        allocated = totals["saving"] + totals["investment"] + totals["donation"]
        net       = totals["income"] - totals["expense"] - allocated

        budget = session.get(Budget, budget_id)
        cf = float(budget.carry_forward_amount or 0) if (budget and budget.carry_forward_enabled) else 0.0

        return {
            **totals,
            "allocated":  allocated,
            "net":        net,
            "carry_forward": cf,
            "available":  net + cf,
        }


def get_category_breakdown(budget_id: int) -> list[dict]:
    """Return expense amounts grouped by category for a budget month."""
    with db_session() as session:
        rows = (
            session.query(ExpenseCategory.name, func.sum(Transaction.amount))
            .join(Transaction, Transaction.category_id == ExpenseCategory.id)
            .filter(Transaction.budget_id == budget_id, Transaction.type == "expense")
            .group_by(ExpenseCategory.name)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )
        total = sum(float(r[1]) for r in rows) or 1
        return [
            {"name": r[0], "amount": float(r[1]), "pct": round(float(r[1]) / total * 100, 1)}
            for r in rows
        ]


def get_income_breakdown(budget_id: int) -> list[dict]:
    """Return income amounts grouped by source for a budget month."""
    with db_session() as session:
        rows = (
            session.query(IncomeSource.name, func.sum(Transaction.amount))
            .join(Transaction, Transaction.source_id == IncomeSource.id)
            .filter(Transaction.budget_id == budget_id, Transaction.type == "income")
            .group_by(IncomeSource.name)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )
        total = sum(float(r[1]) for r in rows) or 1
        return [
            {"name": r[0], "amount": float(r[1]), "pct": round(float(r[1]) / total * 100, 1)}
            for r in rows
        ]


# ─────────────────────────────────────────────────────────────────────────────
# Analytics — trend / multi-month
# ─────────────────────────────────────────────────────────────────────────────

def get_trend_data(n_months: int = 6) -> dict:
    """
    Return month-over-month income, expense, and net data for the last n_months.
    Months with no budget record show zeros.
    """
    with db_session() as session:
        labels, income_vals, expense_vals, net_vals = [], [], [], []

        for i in range(n_months - 1, -1, -1):
            m, y = _months_back(i)
            labels.append(f"{calendar.month_abbr[m]} {y}")

            budget = session.query(Budget).filter_by(month=m, year=y).first()
            if not budget:
                income_vals.append(0.0)
                expense_vals.append(0.0)
                net_vals.append(0.0)
                continue

            rows = (
                session.query(Transaction.type, func.sum(Transaction.amount))
                .filter_by(budget_id=budget.id)
                .group_by(Transaction.type)
                .all()
            )
            totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation")}
            for txn_type, total in rows:
                totals[txn_type] = float(total or 0)

            inc = totals["income"]
            exp = totals["expense"] + totals["saving"] + totals["investment"] + totals["donation"]
            income_vals.append(inc)
            expense_vals.append(exp)
            net_vals.append(inc - exp)

        return {"labels": labels, "income": income_vals, "expense": expense_vals, "net": net_vals}


def get_savings_investment_trend(n_months: int = 12) -> dict:
    """Return month-over-month savings and investment amounts."""
    with db_session() as session:
        labels, saving_vals, invest_vals, donation_vals = [], [], [], []

        for i in range(n_months - 1, -1, -1):
            m, y = _months_back(i)
            labels.append(f"{calendar.month_abbr[m]} {y}")

            budget = session.query(Budget).filter_by(month=m, year=y).first()
            if not budget:
                saving_vals.append(0.0)
                invest_vals.append(0.0)
                donation_vals.append(0.0)
                continue

            rows = (
                session.query(Transaction.type, func.sum(Transaction.amount))
                .filter(Transaction.budget_id == budget.id,
                        Transaction.type.in_(["saving", "investment", "donation"]))
                .group_by(Transaction.type)
                .all()
            )
            totals = {"saving": 0.0, "investment": 0.0, "donation": 0.0}
            for txn_type, total in rows:
                totals[txn_type] = float(total or 0)

            saving_vals.append(totals["saving"])
            invest_vals.append(totals["investment"])
            donation_vals.append(totals["donation"])

        return {
            "labels":    labels,
            "saving":    saving_vals,
            "investment": invest_vals,
            "donation":  donation_vals,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Analytics — arbitrary date range (for Reports view)
# ─────────────────────────────────────────────────────────────────────────────

def get_range_summary(start_date: date, end_date: date) -> dict:
    """Return totals for all transactions in the given date range."""
    with db_session() as session:
        rows = (
            session.query(Transaction.type, func.sum(Transaction.amount))
            .filter(Transaction.date >= start_date, Transaction.date <= end_date)
            .group_by(Transaction.type)
            .all()
        )
        totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation")}
        for txn_type, total in rows:
            totals[txn_type] = float(total or 0)
        allocated = totals["saving"] + totals["investment"] + totals["donation"]
        net       = totals["income"] - totals["expense"] - allocated
        return {**totals, "allocated": allocated, "net": net}


def get_range_category_breakdown(start_date: date, end_date: date) -> list[dict]:
    """Return expense category breakdown for a date range."""
    with db_session() as session:
        rows = (
            session.query(ExpenseCategory.name, func.sum(Transaction.amount))
            .join(Transaction, Transaction.category_id == ExpenseCategory.id)
            .filter(Transaction.date >= start_date, Transaction.date <= end_date,
                    Transaction.type == "expense")
            .group_by(ExpenseCategory.name)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )
        total = sum(float(r[1]) for r in rows) or 1
        return [
            {"name": r[0], "amount": float(r[1]), "pct": round(float(r[1]) / total * 100, 1)}
            for r in rows
        ]


def get_range_income_breakdown(start_date: date, end_date: date) -> list[dict]:
    """Return income source breakdown for a date range."""
    with db_session() as session:
        rows = (
            session.query(IncomeSource.name, func.sum(Transaction.amount))
            .join(Transaction, Transaction.source_id == IncomeSource.id)
            .filter(Transaction.date >= start_date, Transaction.date <= end_date,
                    Transaction.type == "income")
            .group_by(IncomeSource.name)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )
        total = sum(float(r[1]) for r in rows) or 1
        return [
            {"name": r[0], "amount": float(r[1]), "pct": round(float(r[1]) / total * 100, 1)}
            for r in rows
        ]


def get_range_trend_data(start_date: date, end_date: date) -> dict:
    """Return month-by-month income/expense data for an arbitrary date range."""
    with db_session() as session:
        labels, income_vals, expense_vals = [], [], []

        # Enumerate every month in the range
        cur_year, cur_month = start_date.year, start_date.month
        end_year, end_month = end_date.year, end_date.month

        while (cur_year, cur_month) <= (end_year, end_month):
            labels.append(f"{calendar.month_abbr[cur_month]} {cur_year}")

            budget = session.query(Budget).filter_by(month=cur_month, year=cur_year).first()
            if not budget:
                income_vals.append(0.0)
                expense_vals.append(0.0)
            else:
                rows = (
                    session.query(Transaction.type, func.sum(Transaction.amount))
                    .filter(Transaction.budget_id == budget.id,
                            Transaction.date >= start_date,
                            Transaction.date <= end_date)
                    .group_by(Transaction.type)
                    .all()
                )
                totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation")}
                for txn_type, total in rows:
                    totals[txn_type] = float(total or 0)
                income_vals.append(totals["income"])
                expense_vals.append(
                    totals["expense"] + totals["saving"] + totals["investment"] + totals["donation"]
                )

            # Advance by one month
            cur_month += 1
            if cur_month > 12:
                cur_month = 1
                cur_year += 1

        return {"labels": labels, "income": income_vals, "expense": expense_vals}
