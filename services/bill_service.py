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


def sync_expense_debts_to_bills(budget_id: int) -> int:
    """
    Helper method called when saving expense transactions to keep bill statuses in sync.
    """
    return sync_bills_to_transactions(budget_id)


def sync_bills_to_transactions(budget_id: int) -> int:
    """
    Ensure every Paid Bill in the budget has a corresponding Expense Transaction
    so that it reflects in Transactions, Dashboard, Reports, History, and Banks & Cards.
    Removes synced transactions if a bill is marked unpaid or deleted.
    """
    synced_count = 0
    with db_session() as session:
        bills = session.query(Bill).filter_by(budget_id=budget_id).all()
        txns = session.query(Transaction).filter_by(budget_id=budget_id).all()

        # Index transactions by bill tag e.g. "[Bill #12]" or "[Bill] Title"
        bill_tag_txns = {}
        for t in txns:
            if t.notes and t.notes.startswith("[Bill"):
                # Try to extract bill ID if present
                for b in bills:
                    tag = f"[Bill #{b.id}]"
                    alt_tag = f"[Bill] {b.title}"
                    if tag in t.notes or alt_tag in t.notes:
                        bill_tag_txns[b.id] = t
                        break

        for b in bills:
            matched_txn = bill_tag_txns.get(b.id)

            if b.is_paid:
                txn_date = b.paid_date or b.due_date or date.today()
                tag_prefix = f"[Bill #{b.id}] {b.title}"
                notes_str = tag_prefix + (f" - {b.notes}" if b.notes else "")

                # Infer payment method if not explicitly set
                pay_method = b.payment_method
                if not pay_method:
                    b_name_lower = (b.bank_name or "").lower()
                    if "card" in b_name_lower or "flipkart" in b_name_lower or "freedom" in b_name_lower:
                        pay_method = "Credit Card"
                    elif "cash" in b_name_lower:
                        pay_method = "Cash"
                    else:
                        pay_method = "Bank"

                if matched_txn:
                    # Update transaction if amounts or details changed
                    matched_txn.amount = b.amount
                    matched_txn.date = txn_date
                    matched_txn.category_id = b.category_id
                    matched_txn.payment_method = pay_method
                    matched_txn.bank_name = b.bank_name
                    matched_txn.notes = notes_str
                    matched_txn.sub_label = b.title
                else:
                    new_txn = Transaction(
                        budget_id=b.budget_id,
                        type="expense",
                        amount=b.amount,
                        date=txn_date,
                        category_id=b.category_id,
                        payment_method=pay_method,
                        bank_name=b.bank_name,
                        notes=notes_str,
                        sub_label=b.title,
                        is_recurring=False,
                    )
                    session.add(new_txn)
                    synced_count += 1
            else:
                # If bill is unpaid, delete any previously auto-synced transaction
                if matched_txn:
                    session.delete(matched_txn)

        session.commit()
    return synced_count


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
    """Create a new bill entry for a budget month and sync transaction if paid."""
    if is_paid and not paid_date:
        paid_date = date.today()
    elif not is_paid:
        paid_date = None

    if not payment_method and bank_name:
        bn_lower = bank_name.lower()
        if "card" in bn_lower or "flipkart" in bn_lower or "freedom" in bn_lower:
            payment_method = "Credit Card"
        elif "cash" in bn_lower:
            payment_method = "Cash"
        else:
            payment_method = "Bank"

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
        bill_id = b.id

    sync_bills_to_transactions(budget_id)

    with db_session() as session:
        return session.get(Bill, bill_id)


def get_bills(budget_id: int, sync: bool = False) -> List[Dict[str, Any]]:
    """Retrieve all bill records for the specified budget month."""
    if sync:
        sync_bills_to_transactions(budget_id)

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
    budget_id = None
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        budget_id = b.budget_id
        b.is_paid = is_paid
        if is_paid:
            b.paid_date = paid_date or date.today()
        else:
            b.paid_date = None
        session.commit()

    if budget_id:
        sync_bills_to_transactions(budget_id)
    return True


def update_bill(bill_id: int, **kwargs) -> bool:
    """Update bill fields."""
    budget_id = None
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        budget_id = b.budget_id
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

    if budget_id:
        sync_bills_to_transactions(budget_id)
    return True


def delete_bill(bill_id: int) -> bool:
    """Delete a bill entry and remove its synced transaction."""
    budget_id = None
    with db_session() as session:
        b = session.get(Bill, bill_id)
        if not b:
            return False
        budget_id = b.budget_id

        # Delete any synced transaction for this bill
        tag = f"[Bill #{bill_id}]"
        alt_tag = f"[Bill] {b.title}"
        synced_txns = session.query(Transaction).filter(
            Transaction.budget_id == budget_id,
            (Transaction.notes.like(f"%{tag}%") | Transaction.notes.like(f"%{alt_tag}%"))
        ).all()
        for st in synced_txns:
            session.delete(st)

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
