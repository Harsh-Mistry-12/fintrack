"""
Transaction CRUD and analytics service.

All public functions return plain Python dicts or lists of dicts so
the UI layer never holds detached SQLAlchemy ORM objects.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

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
        "expected_amount": float(t.expected_amount or 0),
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
    txn_date:       date | str,
    category_id:    Optional[int] = None,
    source_id:      Optional[int] = None,
    sub_label:      Optional[str] = None,
    payment_method: Optional[str] = None,
    bank_name:      Optional[str] = None,
    notes:          Optional[str] = None,
    is_recurring:   bool = False,
    expected_amount: float = 0,
) -> dict:
    """Insert a new transaction and return its dict representation."""
    if isinstance(txn_date, str):
        try:
            txn_date = datetime.strptime(txn_date, "%Y-%m-%d").date()
        except ValueError:
            txn_date = date.today()

    with db_session() as session:
        txn = Transaction(
            budget_id      = budget_id,
            type           = txn_type,
            amount         = amount,
            expected_amount = expected_amount,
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
            .options(joinedload(Transaction.category), joinedload(Transaction.source))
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
        "type", "amount", "expected_amount", "date", "category_id", "source_id",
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


def bulk_delete_transactions(transaction_ids: list[int]) -> int:
    """Permanently remove multiple transactions in a single query."""
    if not transaction_ids:
        return 0
    with db_session() as session:
        count = session.query(Transaction).filter(Transaction.id.in_(transaction_ids)).delete(synchronize_session=False)
        session.commit()
        return count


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
            session.query(
                Transaction.type, 
                func.sum(Transaction.amount),
                func.sum(Transaction.expected_amount)
            )
            .filter_by(budget_id=budget_id)
            .group_by(Transaction.type)
            .all()
        )
        totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation", "cashback")}
        expected_totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation", "cashback")}
        for txn_type, total, exp_total in rows:
            totals[txn_type] = float(total or 0)
            expected_totals[txn_type] = float(exp_total or 0)

        allocated = totals["saving"] + totals["investment"] + totals["donation"]
        total_income = totals["income"] + totals["cashback"]
        net       = total_income - totals["expense"] - allocated

        budget = session.get(Budget, budget_id)
        cf = float(budget.carry_forward_amount or 0) if (budget and budget.carry_forward_enabled) else 0.0

        txns = session.query(Transaction).filter_by(budget_id=budget_id).all()
        
        account_summary = {
            "Bank": {"spent": 0.0, "income": 0.0},
            "Cash": {"spent": 0.0, "income": 0.0},
            "Credit Card": {"spent": 0.0, "income": 0.0},
        }
        
        for t in txns:
            method_key = t.payment_method or "Bank"
            amount_val = float(t.amount or 0)
            
            if t.type in ("income", "cashback"):
                if method_key not in account_summary:
                    account_summary[method_key] = {"spent": 0.0, "income": 0.0}
                account_summary[method_key]["income"] += amount_val
            else:
                if method_key == "Cash":
                    # Case 1: saving is Cash and selected bank is some bank (e.g. HDFC Bank) -> Withdrawn from Bank, so Bank spent
                    if t.type == "saving" and t.bank_name and t.bank_name != "Cash":
                        account_summary["Bank"]["spent"] += amount_val
                    # Case 2: normal cash spend (payment method cash and mode of payment is cash or empty)
                    elif t.bank_name == "Cash" or not t.bank_name:
                        account_summary["Cash"]["spent"] += amount_val
                    else:
                        # Fallback case: if payment method is cash but bank name is set to a bank, count as Bank spent
                        account_summary["Bank"]["spent"] += amount_val
                else:
                    if method_key not in account_summary:
                        account_summary[method_key] = {"spent": 0.0, "income": 0.0}
                    account_summary[method_key]["spent"] += amount_val

        return {
            **totals,
            "allocated":  allocated,
            "net":        net,
            "carry_forward": cf,
            "available":  net + cf,
            "expected_income": expected_totals["income"] + expected_totals["cashback"],
            "expected_expense": expected_totals["expense"] + expected_totals["saving"] + expected_totals["investment"] + expected_totals["donation"],
            "actual_income": total_income,
            "actual_expense": totals["expense"] + allocated,
            "account_summary": account_summary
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
        target_months = []
        for i in range(n_months - 1, -1, -1):
            m, y = _months_back(i)
            target_months.append((m, y))

        filters = [((Budget.month == m) & (Budget.year == y)) for m, y in target_months]
        budgets = session.query(Budget).filter(or_(*filters)).all()
        budget_map = {(b.month, b.year): b for b in budgets}

        budget_ids = [b.id for b in budgets]
        sums = {}
        if budget_ids:
            rows = (
                session.query(Transaction.budget_id, Transaction.type, func.sum(Transaction.amount))
                .filter(Transaction.budget_id.in_(budget_ids))
                .group_by(Transaction.budget_id, Transaction.type)
                .all()
            )
            for bid, txn_type, total in rows:
                if bid not in sums:
                    sums[bid] = {}
                sums[bid][txn_type] = float(total or 0)

        for m, y in target_months:
            labels.append(f"{calendar.month_abbr[m]} {y}")
            budget = budget_map.get((m, y))

            totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation", "cashback")}
            if budget and budget.id in sums:
                totals.update(sums[budget.id])

            inc = totals["income"] + totals["cashback"]
            exp = totals["expense"] + totals["saving"] + totals["investment"] + totals["donation"]
            income_vals.append(inc)
            expense_vals.append(exp)
            net_vals.append(inc - exp)

        return {"labels": labels, "income": income_vals, "expense": expense_vals, "net": net_vals}


def get_savings_investment_trend(n_months: int = 12) -> dict:
    """Return month-over-month savings and investment amounts."""
    with db_session() as session:
        labels, saving_vals, invest_vals, donation_vals = [], [], [], []
        target_months = []
        for i in range(n_months - 1, -1, -1):
            m, y = _months_back(i)
            target_months.append((m, y))

        filters = [((Budget.month == m) & (Budget.year == y)) for m, y in target_months]
        budgets = session.query(Budget).filter(or_(*filters)).all()
        budget_map = {(b.month, b.year): b for b in budgets}

        budget_ids = [b.id for b in budgets]
        sums = {}
        if budget_ids:
            rows = (
                session.query(Transaction.budget_id, Transaction.type, func.sum(Transaction.amount))
                .filter(Transaction.budget_id.in_(budget_ids),
                        Transaction.type.in_(["saving", "investment", "donation"]))
                .group_by(Transaction.budget_id, Transaction.type)
                .all()
            )
            for bid, txn_type, total in rows:
                if bid not in sums:
                    sums[bid] = {}
                sums[bid][txn_type] = float(total or 0)

        for m, y in target_months:
            labels.append(f"{calendar.month_abbr[m]} {y}")
            budget = budget_map.get((m, y))

            totals = {"saving": 0.0, "investment": 0.0, "donation": 0.0}
            if budget and budget.id in sums:
                totals.update(sums[budget.id])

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

        # Fallback check for investment portfolio assets if no direct investment transaction found
        if totals["investment"] == 0.0:
            try:
                import services.investment_service as inv_svc
                inv_sum = inv_svc.get_investment_summary()
                if inv_sum.get("total_invested", 0) > 0:
                    totals["investment"] = float(inv_sum["total_invested"])
            except Exception:
                pass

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

        target_months = []
        while (cur_year, cur_month) <= (end_year, end_month):
            target_months.append((cur_month, cur_year))
            cur_month += 1
            if cur_month > 12:
                cur_month = 1
                cur_year += 1

        if not target_months:
            return {"labels": [], "income": [], "expense": []}

        filters = [((Budget.month == m) & (Budget.year == y)) for m, y in target_months]
        budgets = session.query(Budget).filter(or_(*filters)).all()
        budget_map = {(b.month, b.year): b for b in budgets}

        budget_ids = [b.id for b in budgets]
        sums = {}
        if budget_ids:
            rows = (
                session.query(Transaction.budget_id, Transaction.type, func.sum(Transaction.amount))
                .filter(
                    Transaction.budget_id.in_(budget_ids),
                    Transaction.date >= start_date,
                    Transaction.date <= end_date
                )
                .group_by(Transaction.budget_id, Transaction.type)
                .all()
            )
            for bid, txn_type, total in rows:
                if bid not in sums:
                    sums[bid] = {}
                sums[bid][txn_type] = float(total or 0)

        for cur_month, cur_year in target_months:
            labels.append(f"{calendar.month_abbr[cur_month]} {cur_year}")
            budget = budget_map.get((cur_month, cur_year))

            totals = {t: 0.0 for t in ("income", "expense", "saving", "investment", "donation")}
            if budget and budget.id in sums:
                totals.update(sums[budget.id])

            income_vals.append(totals["income"])
            expense_vals.append(
                totals["expense"] + totals["saving"] + totals["investment"] + totals["donation"]
            )

        return {"labels": labels, "income": income_vals, "expense": expense_vals}


def get_range_category_tree_data(start_date: date, end_date: date) -> list[dict]:
    """
    Return category breakdown with itemized transactions for the given date range.
    Structure:
    [
        {
            "name": "Subscriptions",
            "amount": 1499.0,
            "pct": 85.2,
            "count": 3,
            "transactions": [
                {"date_str": "05 Aug 2026", "payment_method": "Credit Card", "bank_name": "HDFC Bank", "notes": "Netflix", "amount": 499.0},
                ...
            ]
        },
        ...
    ]
    """
    with db_session() as session:
        txns = (
            session.query(Transaction)
            .options(joinedload(Transaction.category))
            .filter(
                Transaction.type == "expense",
                Transaction.date >= start_date,
                Transaction.date <= end_date
            )
            .order_by(Transaction.date.desc())
            .all()
        )

        categories: dict[str, list[Transaction]] = {}
        for t in txns:
            cat_name = t.category.name if t.category else "Uncategorized"
            if cat_name not in categories:
                categories[cat_name] = []
            categories[cat_name].append(t)

        total_expense = sum(float(t.amount or 0) for t in txns) or 1.0

        res = []
        for cat_name, cat_txns in categories.items():
            cat_total = sum(float(t.amount or 0) for t in cat_txns)
            items = []
            for t in cat_txns:
                items.append({
                    "id": t.id,
                    "date_str": t.date.strftime("%d %b %Y") if t.date else "",
                    "payment_method": t.payment_method or "Bank",
                    "bank_name": t.bank_name or "",
                    "notes": t.notes or "Expense",
                    "amount": float(t.amount or 0),
                })
            res.append({
                "name": cat_name,
                "amount": cat_total,
                "pct": round(cat_total / total_expense * 100, 1),
                "count": len(cat_txns),
                "transactions": items
            })

        res.sort(key=lambda x: x["amount"], reverse=True)
        return res
