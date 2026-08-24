"""
Category and recurring-template management service.

Also provides seed_default_data() which inserts starter income sources
and expense categories on first run (idempotent).
"""

from __future__ import annotations

from typing import Optional

from db.database import db_session
from db.models import IncomeSource, ExpenseCategory, Transaction, RecurringTemplate


# ─────────────────────────────────────────────────────────────────────────────
# Default seed data
# ─────────────────────────────────────────────────────────────────────────────

_DEFAULT_SOURCES = [
    "Salary", "Freelance", "Consulting", "Business Income",
    "Gift", "Interest / Dividends", "Refund", "Other",
]

_DEFAULT_CATEGORIES = [
    "Rent / Mortgage", "Groceries", "Utilities", "Transport",
    "Subscriptions", "Entertainment", "Healthcare", "Shopping",
    "Travel", "Education", "Personal Care", "Food & Dining", "Other",
]


def seed_default_data() -> None:
    """Insert default income sources and expense categories if none exist yet."""
    with db_session() as session:
        # Income sources
        if session.query(IncomeSource).count() == 0:
            for name in _DEFAULT_SOURCES:
                session.add(IncomeSource(name=name))

        # Expense categories
        if session.query(ExpenseCategory).count() == 0:
            for name in _DEFAULT_CATEGORIES:
                session.add(ExpenseCategory(name=name))


# ─────────────────────────────────────────────────────────────────────────────
# Income Sources
# ─────────────────────────────────────────────────────────────────────────────

def get_all_income_sources(include_inactive: bool = False) -> list[dict]:
    with db_session() as session:
        q = session.query(IncomeSource)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        return [{"id": s.id, "name": s.name, "is_active": s.is_active}
                for s in q.order_by(IncomeSource.name).all()]


def add_income_source(name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("Income source name cannot be empty.")
    with db_session() as session:
        existing = session.query(IncomeSource).filter_by(name=name).first()
        if existing:
            # Re-activate if previously deactivated
            existing.is_active = True
            return {"id": existing.id, "name": existing.name, "is_active": True}
        src = IncomeSource(name=name)
        session.add(src)
        session.flush()
        return {"id": src.id, "name": src.name, "is_active": src.is_active}


def rename_income_source(source_id: int, new_name: str) -> dict:
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("Name cannot be empty.")
    with db_session() as session:
        src = session.get(IncomeSource, source_id)
        if not src:
            raise ValueError(f"Income source id={source_id} not found.")
        src.name = new_name
        return {"id": src.id, "name": src.name, "is_active": src.is_active}


def deactivate_income_source(source_id: int) -> None:
    """Deactivate (soft-delete) — preserves historical transaction links."""
    with db_session() as session:
        src = session.get(IncomeSource, source_id)
        if src:
            src.is_active = False


def delete_income_source(source_id: int) -> None:
    """Hard-delete only if no transactions reference this source."""
    with db_session() as session:
        count = session.query(Transaction).filter_by(source_id=source_id).count()
        if count > 0:
            raise ValueError(
                f"Cannot delete: {count} transaction(s) reference this income source. "
                "Deactivate it instead."
            )
        src = session.get(IncomeSource, source_id)
        if src:
            session.delete(src)


# ─────────────────────────────────────────────────────────────────────────────
# Expense Categories
# ─────────────────────────────────────────────────────────────────────────────

def get_all_expense_categories(include_inactive: bool = False) -> list[dict]:
    with db_session() as session:
        q = session.query(ExpenseCategory)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        return [{"id": c.id, "name": c.name, "is_active": c.is_active}
                for c in q.order_by(ExpenseCategory.name).all()]


def add_expense_category(name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("Category name cannot be empty.")
    with db_session() as session:
        existing = session.query(ExpenseCategory).filter_by(name=name).first()
        if existing:
            existing.is_active = True
            return {"id": existing.id, "name": existing.name, "is_active": True}
        cat = ExpenseCategory(name=name)
        session.add(cat)
        session.flush()
        return {"id": cat.id, "name": cat.name, "is_active": cat.is_active}


def rename_expense_category(category_id: int, new_name: str) -> dict:
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("Name cannot be empty.")
    with db_session() as session:
        cat = session.get(ExpenseCategory, category_id)
        if not cat:
            raise ValueError(f"Expense category id={category_id} not found.")
        cat.name = new_name
        return {"id": cat.id, "name": cat.name, "is_active": cat.is_active}


def deactivate_expense_category(category_id: int) -> None:
    with db_session() as session:
        cat = session.get(ExpenseCategory, category_id)
        if cat:
            cat.is_active = False


def delete_expense_category(category_id: int) -> None:
    with db_session() as session:
        count = session.query(Transaction).filter_by(category_id=category_id).count()
        if count > 0:
            raise ValueError(
                f"Cannot delete: {count} transaction(s) use this category. "
                "Deactivate it instead."
            )
        cat = session.get(ExpenseCategory, category_id)
        if cat:
            session.delete(cat)


# ─────────────────────────────────────────────────────────────────────────────
# Recurring Templates
# ─────────────────────────────────────────────────────────────────────────────

def _tmpl_to_dict(t: RecurringTemplate) -> dict:
    return {
        "id":             t.id,
        "description":    t.description,
        "type":           t.type,
        "amount":         float(t.amount),
        "category_id":    t.category_id,
        "category_name":  t.category.name if t.category else "",
        "source_id":      t.source_id,
        "source_name":    t.source.name if t.source else "",
        "sub_label":      t.sub_label or "",
        "payment_method": t.payment_method or "",
        "notes":          t.notes or "",
        "is_active":      t.is_active,
    }


def get_all_recurring_templates(include_inactive: bool = False) -> list[dict]:
    with db_session() as session:
        q = session.query(RecurringTemplate)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        return [_tmpl_to_dict(t) for t in q.order_by(RecurringTemplate.description).all()]


def add_recurring_template(
    description:    str,
    txn_type:       str,
    amount:         float,
    category_id:    Optional[int] = None,
    source_id:      Optional[int] = None,
    sub_label:      Optional[str] = None,
    payment_method: Optional[str] = None,
    notes:          Optional[str] = None,
) -> dict:
    with db_session() as session:
        tmpl = RecurringTemplate(
            description    = description.strip(),
            type           = txn_type,
            amount         = amount,
            category_id    = category_id,
            source_id      = source_id,
            sub_label      = sub_label,
            payment_method = payment_method,
            notes          = notes,
        )
        session.add(tmpl)
        session.flush()
        return _tmpl_to_dict(tmpl)


def update_recurring_template(template_id: int, **kwargs) -> dict:
    allowed = {
        "description", "type", "amount", "category_id", "source_id",
        "sub_label", "payment_method", "notes",
    }
    with db_session() as session:
        tmpl = session.get(RecurringTemplate, template_id)
        if not tmpl:
            raise ValueError(f"Template id={template_id} not found.")
        for key, value in kwargs.items():
            if key in allowed:
                setattr(tmpl, key, value)
        return _tmpl_to_dict(tmpl)


def deactivate_recurring_template(template_id: int) -> None:
    with db_session() as session:
        tmpl = session.get(RecurringTemplate, template_id)
        if tmpl:
            tmpl.is_active = False


def delete_recurring_template(template_id: int) -> None:
    with db_session() as session:
        tmpl = session.get(RecurringTemplate, template_id)
        if tmpl:
            session.delete(tmpl)


# ─────────────────────────────────────────────────────────────────────────────
# Bank Accounts & Credit Cards
# ─────────────────────────────────────────────────────────────────────────────

_DEFAULT_BANKS = [
    "HDFC Bank",
    "UCO Bank",
    "SBI Bank",
    "AXIS FLIPKART",
    "AXIS INDIAN OIL",
    "HDFC FREEDOM",
    "Cash",
]

_bank_accounts_seeded = False

def seed_bank_accounts() -> None:
    global _bank_accounts_seeded
    if _bank_accounts_seeded:
        return
    from db.models import BankAccount
    with db_session() as session:
        existing_names = set(b.name for b in session.query(BankAccount).all())
        for b in _DEFAULT_BANKS:
            if b not in existing_names:
                b_type = "credit_card" if ("AXIS" in b.upper() or "FREEDOM" in b.upper() or "CARD" in b.upper()) else "bank"
                session.add(BankAccount(name=b, type=b_type))
    _bank_accounts_seeded = True



def get_all_bank_accounts(include_inactive: bool = False) -> list[dict]:
    from db.models import BankAccount
    seed_bank_accounts()
    with db_session() as session:
        q = session.query(BankAccount)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        return [{"id": b.id, "name": b.name, "type": b.type, "is_active": b.is_active}
                for b in q.order_by(BankAccount.name).all()]


def add_bank_account(name: str, account_type: str = "bank") -> dict:
    from db.models import BankAccount
    name = name.strip()
    if not name:
        raise ValueError("Bank / Card name cannot be empty.")
    with db_session() as session:
        existing = session.query(BankAccount).filter_by(name=name).first()
        if existing:
            existing.is_active = True
            existing.type = account_type
            return {"id": existing.id, "name": existing.name, "type": existing.type, "is_active": True}
        b = BankAccount(name=name, type=account_type)
        session.add(b)
        session.flush()
        return {"id": b.id, "name": b.name, "type": b.type, "is_active": b.is_active}


def delete_bank_account(bank_id: int) -> None:
    from db.models import BankAccount
    with db_session() as session:
        b = session.get(BankAccount, bank_id)
        if b:
            session.delete(b)
