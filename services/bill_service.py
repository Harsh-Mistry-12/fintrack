"""
Bill Service — CRUD operations and summary analytics for monthly bill tracking.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, List, Dict, Any
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from db.database import db_session
from db.models import Bill, Transaction, ExpenseCategory


def add_bill(
    budget_id: int,
    title: str,
    amount: float,
    due_date: date,
    category_id: Optional[int] = None,
    is_paid: bool = False,
    paid_date: Optional[date] = None,
    payment_method: Optional[str] = None,
    bank_name: Optional[str] = None,
    notes: Optional[str] = None,
) -> Bill:
    """Create a new bill entry for a budget month."""
    if is_paid and not paid_date:
        paid_date = date.today()
    elif not is_paid:
        paid_date = None

    with db_session() as session:
        b = Bill(
            budget_id=budget_id,
            title=title.strip(),
            category_id=category_id,
            amount=amount,
            due_date=due_date,
            is_paid=is_paid,
            paid_date=paid_date,
            payment_method=payment_method.strip() if payment_method else None,
            bank_name=bank_name.strip() if bank_name else None,
            notes=notes.strip() if notes else None,
        )
        session.add(b)
        session.commit()
        session.refresh(b)
        return b


def sync_expense_debts_to_bills(budget_id: int) -> int:
    """
    Find Expense transactions for the given budget where:
    - Category name matches 'Debts' or contains 'debt'
    - Account / Payment Method is 'Credit Card' or contains 'credit card' or bank account name contains 'card'
    Automatically creates corresponding Bill entries in the Bill Tracker if not already present.
    """
    added_count = 0

    with db_session() as session:
        txns = (
            session.query(Transaction)
            .options(joinedload(Transaction.category))
            .filter(Transaction.budget_id == budget_id, Transaction.type == "expense")
            .all()
        )
        if not txns:
            return 0

        existing_bills = session.execute(
            select(Bill).where(Bill.budget_id == budget_id)
        ).scalars().all()

        existing_signatures = set()
        for eb in existing_bills:
            sig = f"{eb.title.lower()}_{float(eb.amount)}_{eb.due_date}"
            existing_signatures.add(sig)

        for t in txns:
            cat_name = (t.category.name if t.category else "").lower()
            pay_method = (t.payment_method or "").lower()
            bank_name = (t.bank_name or "").lower()

            is_debt_cat = "debt" in cat_name
            is_credit_card = "credit card" in pay_method or "credit card" in bank_name or "card" in pay_method or "card" in bank_name

            if is_debt_cat and is_credit_card:
                c_display = t.category.name if t.category else "Debts"
                title = t.notes or f"{c_display} ({t.bank_name or t.payment_method or 'Credit Card'})"
                amt = float(t.amount)
                due_dt = t.date
                sig = f"{title.lower()}_{amt}_{due_dt}"

                if sig not in existing_signatures:
                    b = Bill(
                        budget_id=budget_id,
                        title=title,
                        category_id=t.category_id,
                        amount=amt,
                        due_date=due_dt,
                        is_paid=True,
                        paid_date=due_dt,
                        payment_method=t.payment_method,
                        bank_name=t.bank_name,
                        notes=f"Auto-synced from Expense Transaction (Category: {c_display}, Account: {t.bank_name or t.payment_method})",
                    )
                    session.add(b)
                    existing_signatures.add(sig)
                    added_count += 1

        if added_count > 0:
            session.commit()

    return added_count


def get_bills(budget_id: int) -> List[Dict[str, Any]]:
    """Retrieve all bill records for the specified budget month."""
    sync_expense_debts_to_bills(budget_id)

    with db_session() as session:
        stmt = select(Bill).where(Bill.budget_id == budget_id).order_by(Bill.due_date.asc(), Bill.id.asc())
        bills = session.execute(stmt).scalars().all()

        today = date.today()
        out = []
        for b in bills:
            amt = float(b.amount or 0)
            is_overdue = (not b.is_paid) and (b.due_date < today)

            cat_name = b.category.name if b.category else "Uncategorized"

            out.append({
                "id": b.id,
                "budget_id": b.budget_id,
                "title": b.title,
                "category_id": b.category_id,
                "category_name": cat_name,
                "amount": amt,
                "due_date": b.due_date,
                "due_date_str": b.due_date.strftime("%d %b %Y") if b.due_date else "—",
                "is_paid": b.is_paid,
                "paid_date": b.paid_date,
                "paid_date_str": b.paid_date.strftime("%d %b %Y") if b.paid_date else "—",
                "is_overdue": is_overdue,
                "payment_method": b.payment_method or "—",
                "bank_name": b.bank_name or "—",
                "notes": b.notes or "",
            })
        return out


def toggle_bill_paid(bill_id: int, is_paid: bool, paid_date: Optional[date] = None) -> bool:
    """Quick 1-click toggle for marking a bill paid or unpaid."""
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        b.is_paid = is_paid
        if is_paid:
            b.paid_date = paid_date or date.today()
        else:
            b.paid_date = None
        session.commit()
        return True


def update_bill(bill_id: int, **kwargs) -> bool:
    """Update bill fields."""
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        for k, v in kwargs.items():
            if hasattr(b, k):
                if k == "title" and isinstance(v, str):
                    v = v.strip()
                setattr(b, k, v)
        if b.is_paid and not b.paid_date:
            b.paid_date = date.today()
        elif not b.is_paid:
            b.paid_date = None
        session.commit()
        return True


def delete_bill(bill_id: int) -> bool:
    """Delete a bill entry."""
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        session.delete(b)
        session.commit()
        return True


def get_bill_summary(budget_id: int) -> Dict[str, Any]:
    """Compute overall summary KPIs for bills in the selected month."""
    bills = get_bills(budget_id)

    total_bills = len(bills)
    total_amount = sum(b["amount"] for b in bills)

    paid_bills = [b for b in bills if b["is_paid"]]
    paid_count = len(paid_bills)
    paid_amount = sum(b["amount"] for b in paid_bills)

    unpaid_bills = [b for b in bills if not b["is_paid"]]
    unpaid_count = len(unpaid_bills)
    unpaid_amount = sum(b["amount"] for b in unpaid_bills)

    overdue_bills = [b for b in bills if b["is_overdue"]]
    overdue_count = len(overdue_bills)
    overdue_amount = sum(b["amount"] for b in overdue_bills)

    return {
        "total_bills": total_bills,
        "total_amount": total_amount,
        "paid_count": paid_count,
        "paid_amount": paid_amount,
        "unpaid_count": unpaid_count,
        "unpaid_amount": unpaid_amount,
        "overdue_count": overdue_count,
        "overdue_amount": overdue_amount,
    }
