"""
Budget lifecycle service.

Manages the monthly Budget records: creation, carry-forward calculation,
and auto-population of recurring templates when a new month is opened.
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Optional

from db.database import db_session, load_config
from db.models import Budget, Transaction, RecurringTemplate


# ─────────────────────────────────────────────────────────────────────────────
# Private helpers
# ─────────────────────────────────────────────────────────────────────────────

def _budget_to_dict(b: Budget) -> dict:
    return {
        "id":                    b.id,
        "month":                 b.month,
        "year":                  b.year,
        "carry_forward_enabled": b.carry_forward_enabled,
        "carry_forward_amount":  float(b.carry_forward_amount or 0),
        "start_cash":            float(b.start_cash or 0),
        "start_bank":            float(b.start_bank or 0),
        "start_card":            float(b.start_card or 0),
        "created_at":            b.created_at,
        "label":                 f"{calendar.month_name[b.month]} {b.year}",
    }


def _calc_previous_net(session, month: int, year: int) -> float:
    """Return the net balance of the previous calendar month's budget."""
    prev_month = month - 1 if month > 1 else 12
    prev_year  = year      if month > 1 else year - 1

    prev_budget = session.query(Budget).filter_by(
        month=prev_month, year=prev_year
    ).first()
    if not prev_budget:
        return 0.0

    rows   = session.query(Transaction.type, Transaction.amount).filter_by(
        budget_id=prev_budget.id
    ).all()
    income = sum(float(r.amount) for r in rows if r.type == "income")
    out    = sum(float(r.amount) for r in rows if r.type != "income")
    return income - out


def _apply_recurring_templates(session, budget: Budget) -> None:
    """
    Insert one Transaction per active RecurringTemplate into the new budget.
    Transactions are dated to the 1st of the budget's month.
    """
    templates   = session.query(RecurringTemplate).filter_by(is_active=True).all()
    first_of_m  = date(budget.year, budget.month, 1)

    for tmpl in templates:
        txn = Transaction(
            budget_id      = budget.id,
            type           = tmpl.type,
            amount         = tmpl.amount,
            date           = first_of_m,
            category_id    = tmpl.category_id,
            source_id      = tmpl.source_id,
            sub_label      = tmpl.sub_label,
            payment_method = tmpl.payment_method,
            notes          = tmpl.notes or f"[Recurring] {tmpl.description}",
            is_recurring   = True,
        )
        session.add(txn)


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def get_or_create_budget(month: int, year: int) -> dict:
    """
    Return the budget dict for the given month/year.
    If no record exists yet, create it, apply recurring templates,
    and carry forward the previous month's net surplus.
    """
    with db_session() as session:
        budget = session.query(Budget).filter_by(month=month, year=year).first()
        if budget is None:
            config     = load_config()
            cf_default = config.getboolean("app", "carry_forward_default", fallback=True)
            cf_amount  = _calc_previous_net(session, month, year)
            # Only carry forward a positive balance
            cf_amount  = max(cf_amount, 0.0) if cf_default else 0.0

            budget = Budget(
                month                 = month,
                year                  = year,
                carry_forward_enabled = cf_default,
                carry_forward_amount  = cf_amount,
            )
            session.add(budget)
            session.flush()  # populate budget.id before using it
            _apply_recurring_templates(session, budget)

        return _budget_to_dict(budget)


def get_all_budgets() -> list[dict]:
    """Return all budgets ordered newest-first."""
    with db_session() as session:
        budgets = (
            session.query(Budget)
            .order_by(Budget.year.desc(), Budget.month.desc())
            .all()
        )
        return [_budget_to_dict(b) for b in budgets]


def get_budget_by_id(budget_id: int) -> Optional[dict]:
    """Return a specific budget by primary key, or None if not found."""
    with db_session() as session:
        b = session.get(Budget, budget_id)
        return _budget_to_dict(b) if b else None


def update_carry_forward(budget_id: int, enabled: bool) -> dict:
    """Toggle carry-forward for a budget; recalculates amount if enabled, zeroes when disabled."""
    with db_session() as session:
        budget = session.get(Budget, budget_id)
        if not budget:
            raise ValueError(f"Budget id={budget_id} not found.")
        budget.carry_forward_enabled = enabled
        if not enabled:
            budget.carry_forward_amount = 0
        else:
            cf = _calc_previous_net(session, budget.month, budget.year)
            budget.carry_forward_amount = max(cf, 0.0)
        return _budget_to_dict(budget)


def set_global_carry_forward(enabled: bool, apply_to_all_budgets: bool = False) -> None:
    """Update carry forward in config.ini and optionally update existing budgets."""
    from db.database import save_config
    cfg = load_config()
    if not cfg.has_section("app"):
        cfg.add_section("app")
    cfg.set("app", "carry_forward_default", "true" if enabled else "false")
    save_config(cfg)

    if apply_to_all_budgets:
        with db_session() as session:
            budgets = session.query(Budget).all()
            for b in budgets:
                b.carry_forward_enabled = enabled
                if not enabled:
                    b.carry_forward_amount = 0
                else:
                    cf = _calc_previous_net(session, b.month, b.year)
                    b.carry_forward_amount = max(cf, 0.0)
            session.commit()



def update_starting_balances(budget_id: int, cash: float, bank: float, card: float) -> dict:
    """Update starting balances for the given budget."""
    with db_session() as session:
        budget = session.get(Budget, budget_id)
        if not budget:
            raise ValueError(f"Budget id={budget_id} not found.")
        budget.start_cash = cash
        budget.start_bank = bank
        budget.start_card = card
        return _budget_to_dict(budget)
