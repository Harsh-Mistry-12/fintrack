"""
Account Service — Manages Bank Accounts, Credit Cards, monthly Opening Balances,
and real-time live Current Balance calculations.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any
from sqlalchemy import select, and_
from sqlalchemy.orm import joinedload

from db.database import db_session
from db.models import BankAccount, BankAccountBalance, Transaction, Budget, Bill
import services.category_service as cat_svc


def get_all_bank_accounts(include_inactive: bool = False) -> list[dict]:
    """Return all bank and card accounts."""
    return cat_svc.get_all_bank_accounts(include_inactive=include_inactive)


def add_bank_account(
    name: str,
    account_type: str = "bank",
    opening_balance: float = 0.0,
    budget_id: Optional[int] = None,
) -> dict:
    """Add a new bank or credit card account and optionally initialize opening balance."""
    res = cat_svc.add_bank_account(name=name, account_type=account_type)
    if budget_id and opening_balance != 0:
        set_opening_balance(budget_id, res["id"], opening_balance)
    return res


def update_bank_account(bank_id: int, name: str, account_type: str) -> bool:
    """Update bank account name and type."""
    name = name.strip()
    if not name:
        raise ValueError("Account name cannot be empty.")
    with db_session() as session:
        b = session.get(BankAccount, bank_id)
        if not b:
            return False
        b.name = name
        b.type = account_type
        session.commit()
        return True


def delete_bank_account(bank_id: int) -> bool:
    """Soft-delete or delete a bank account."""
    with db_session() as session:
        b = session.get(BankAccount, bank_id)
        if not b:
            return False
        b.is_active = False
        session.commit()
        return True


def set_opening_balance(budget_id: int, bank_account_id: int, amount: float) -> None:
    """Create or update opening balance for a specific bank account in a budget month."""
    with db_session() as session:
        rec = session.query(BankAccountBalance).filter_by(
            budget_id=budget_id,
            bank_account_id=bank_account_id
        ).first()

        if rec:
            rec.opening_balance = amount
        else:
            rec = BankAccountBalance(
                budget_id=budget_id,
                bank_account_id=bank_account_id,
                opening_balance=amount
            )
            session.add(rec)
        session.commit()


import services.bill_service as bill_svc


def match_account_id(bank_name: str | None, pay_method: str | None, accounts: list[BankAccount], text_hint: str | None = None) -> int | None:
    """Find best matching BankAccount id based on bank_name, payment_method, and text hints."""
    bn = (bank_name or "").strip().lower()
    pm = (pay_method or "").strip().lower()
    th = (text_hint or "").strip().lower()

    if not accounts:
        return None

    # 1. Exact match on bank_name
    if bn:
        for acc in accounts:
            if acc.name.lower().strip() == bn:
                return acc.id

    # 2. Match on text hint (e.g. bill title "Flipkart Axis CC" -> "AXIS FLIPKART")
    if th:
        for acc in accounts:
            an = acc.name.lower().strip()
            # Check key token matches
            tokens = [t for t in an.split() if len(t) > 2]
            if tokens and all(tok in th for tok in tokens):
                return acc.id

    # 3. Partial substring match on bank_name
    if bn:
        for acc in accounts:
            an = acc.name.lower().strip()
            if bn in an or an in bn:
                return acc.id

    # 4. Exact match on payment_method
    if pm:
        for acc in accounts:
            if acc.name.lower().strip() == pm:
                return acc.id

    # 5. Method-based match
    if pm == "cash" or bn == "cash":
        for acc in accounts:
            if acc.type == "cash" or "cash" in acc.name.lower():
                return acc.id

    if pm in ("credit card", "credit_card", "card"):
        # Match first credit card
        for acc in accounts:
            if acc.type == "credit_card" or "card" in acc.name.lower() or "flipkart" in acc.name.lower():
                return acc.id

    if pm in ("bank", "net banking", "debit card", "upi"):
        # Match first standard bank
        for acc in accounts:
            if acc.type == "bank":
                return acc.id

    return None


def get_accounts_summary(budget_id: int) -> Dict[str, Any]:
    """
    Compute comprehensive opening and current balances for all Banks & Credit Cards
    for the specified budget month. Automatically syncs paid bills to transactions.
    """
    cat_svc.seed_bank_accounts()

    # Ensure paid bills are fully synced to transactions for 100% balance consistency
    try:
        bill_svc.sync_bills_to_transactions(budget_id)
    except Exception:
        pass

    with db_session() as session:
        # 1. Fetch budget record
        budget = session.get(Budget, budget_id)
        if not budget:
            return {
                "banks": [],
                "cards": [],
                "total_bank_opening": 0.0,
                "total_bank_current": 0.0,
                "total_bank_inflows": 0.0,
                "total_bank_outflows": 0.0,
                "total_card_opening": 0.0,
                "total_card_current": 0.0,
                "total_card_spends": 0.0,
                "total_card_payments": 0.0,
                "net_liquidity": 0.0,
            }

        # 2. Fetch all active bank accounts
        accounts = session.query(BankAccount).filter_by(is_active=True).order_by(BankAccount.name).all()

        # 3. Fetch opening balance records for this budget
        balances = session.query(BankAccountBalance).filter_by(budget_id=budget_id).all()
        balance_map = {b.bank_account_id: float(b.opening_balance or 0) for b in balances}

        # 4. Fetch transactions and bills for this budget
        txns = session.query(Transaction).filter_by(budget_id=budget_id).all()
        bills = session.query(Bill).filter_by(budget_id=budget_id).all()

        # Initialize tracking dicts per account
        acc_stats: Dict[int, Dict[str, Any]] = {}
        for acc in accounts:
            open_val = balance_map.get(acc.id, 0.0)
            
            acc_stats[acc.id] = {
                "id": acc.id,
                "name": acc.name,
                "type": acc.type,  # 'bank', 'credit_card', 'cash'
                "opening": open_val,
                "inflows": 0.0,
                "outflows": 0.0,
                "current": open_val,
                "pending_bills_amount": 0.0,
                "pending_bills_count": 0,
                "txns": [],
            }

        for t in txns:
            amt = float(t.amount or 0)
            target_id = match_account_id(t.bank_name, t.payment_method, accounts)

            # Check if this transaction is a bill payment for a credit card from a bank
            card_hint_id = None
            if t.notes and "[bill" in t.notes.lower():
                card_hint_id = match_account_id(None, None, accounts, text_hint=t.notes)

            if target_id is not None and target_id in acc_stats:
                st = acc_stats[target_id]
                if t.type in ("income", "cashback"):
                    st["inflows"] += amt
                else:
                    st["outflows"] += amt
                st["txns"].append(t)

            # If this is a credit card bill payment from a bank, also credit the target card's payments!
            if card_hint_id is not None and card_hint_id != target_id and card_hint_id in acc_stats:
                card_st = acc_stats[card_hint_id]
                if card_st["type"] == "credit_card" or "card" in card_st["name"].lower() or "flipkart" in card_st["name"].lower():
                    card_st["inflows"] += amt  # Payment to credit card reduces debt

        # Track pending (unpaid) bills per account
        for b in bills:
            if not b.is_paid:
                b_amt = float(b.amount or 0)
                b_target_id = match_account_id(b.bank_name, b.payment_method, accounts, text_hint=b.title)
                if b_target_id is not None and b_target_id in acc_stats:
                    acc_stats[b_target_id]["pending_bills_amount"] += b_amt
                    acc_stats[b_target_id]["pending_bills_count"] += 1

        # Build list for Banks and Cards
        banks_list = []
        cards_list = []

        total_bank_opening = 0.0
        total_bank_current = 0.0
        total_bank_inflows = 0.0
        total_bank_outflows = 0.0

        total_card_opening = 0.0
        total_card_current = 0.0
        total_card_spends = 0.0
        total_card_payments = 0.0

        for acc in accounts:
            st = acc_stats[acc.id]
            is_card = st["type"] == "credit_card" or "card" in st["name"].lower() or "flipkart" in st["name"].lower()

            if is_card:
                # For Credit Cards:
                # Opening represents Limit or Starting Balance
                # Spends = outflows, Payments/Rewards = inflows
                st["type"] = "credit_card"
                st["current"] = st["opening"] - st["outflows"] + st["inflows"]
                cards_list.append(st)

                total_card_opening += st["opening"]
                total_card_current += st["current"]
                total_card_spends += st["outflows"]
                total_card_payments += st["inflows"]
            else:
                # For Banks & Cash:
                # Current = Opening + Inflows - Outflows
                st["current"] = st["opening"] + st["inflows"] - st["outflows"]
                banks_list.append(st)

                total_bank_opening += st["opening"]
                total_bank_current += st["current"]
                total_bank_inflows += st["inflows"]
                total_bank_outflows += st["outflows"]

        net_liquidity = total_bank_current

        return {
            "banks": banks_list,
            "cards": cards_list,
            "total_bank_opening": total_bank_opening,
            "total_bank_current": total_bank_current,
            "total_bank_inflows": total_bank_inflows,
            "total_bank_outflows": total_bank_outflows,
            "total_card_opening": total_card_opening,
            "total_card_current": total_card_current,
            "total_card_spends": total_card_spends,
            "total_card_payments": total_card_payments,
            "net_liquidity": net_liquidity,
        }
