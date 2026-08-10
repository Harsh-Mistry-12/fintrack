"""
Investment Service — CRUD and analytics engine for user investment portfolio assets
(Mutual Funds, Physical Gold/Silver, Stocks, Fixed Deposits, Real Estate, Crypto, PPF/NPS).
"""

from __future__ import annotations

from datetime import date
from typing import Optional, List, Dict, Any
from sqlalchemy import select, func

from db.database import db_session
from db.models import InvestmentPortfolio, Transaction


def add_investment(
    name: str,
    category: str,
    institution: Optional[str] = None,
    mode: str = "SIP",
    amount_invested: float = 0.0,
    sip_amount: float = 0.0,
    current_value: float = 0.0,
    quantity: Optional[str] = None,
    start_date: Optional[date] = None,
    folio_number: Optional[str] = None,
    status: str = "Active",
    notes: Optional[str] = None,
) -> InvestmentPortfolio:
    """Create a new investment portfolio record."""
    if not start_date:
        start_date = date.today()

    if current_value <= 0:
        current_value = amount_invested

    with db_session() as session:
        asset = InvestmentPortfolio(
            name=name.strip(),
            category=category.strip(),
            institution=institution.strip() if institution else None,
            mode=mode.strip(),
            amount_invested=amount_invested,
            sip_amount=sip_amount,
            current_value=current_value,
            quantity=quantity.strip() if quantity else None,
            start_date=start_date,
            folio_number=folio_number.strip() if folio_number else None,
            status=status.strip(),
            notes=notes.strip() if notes else None,
        )
        session.add(asset)
        session.commit()
        session.refresh(asset)
        return asset


def get_all_investments(
    category_filter: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieve all investment portfolio items with computed returns."""
    with db_session() as session:
        stmt = select(InvestmentPortfolio)
        if category_filter and category_filter != "All":
            if category_filter == "Mutual Funds & Stocks":
                stmt = stmt.where(InvestmentPortfolio.category.in_(["Mutual Fund", "Stocks / Equities"]))
            elif category_filter == "Physical Investments":
                stmt = stmt.where(InvestmentPortfolio.category.in_(["Physical Asset", "Real Estate"]))
            elif category_filter == "FDs & Fixed Returns":
                stmt = stmt.where(InvestmentPortfolio.category.in_(["Fixed Deposit", "PPF / NPS"]))
            else:
                stmt = stmt.where(InvestmentPortfolio.category == category_filter)

        if status_filter and status_filter != "All":
            stmt = stmt.where(InvestmentPortfolio.status == status_filter)

        stmt = stmt.order_by(InvestmentPortfolio.start_date.desc(), InvestmentPortfolio.id.desc())
        results = session.execute(stmt).scalars().all()

        out = []
        for r in results:
            inv = float(r.amount_invested or 0)
            cur = float(r.current_value or inv)
            gain = cur - inv
            pct_gain = (gain / inv * 100.0) if inv > 0 else 0.0

            out.append({
                "id": r.id,
                "name": r.name,
                "category": r.category,
                "institution": r.institution or "—",
                "mode": r.mode,
                "amount_invested": inv,
                "sip_amount": float(r.sip_amount or 0),
                "current_value": cur,
                "gain_loss": gain,
                "pct_gain": round(pct_gain, 2),
                "quantity": r.quantity or "—",
                "start_date": r.start_date,
                "start_date_str": r.start_date.strftime("%d %b %Y") if r.start_date else "—",
                "folio_number": r.folio_number or "—",
                "status": r.status,
                "notes": r.notes or "",
            })
        return out


def get_investment_by_id(investment_id: int) -> Optional[Dict[str, Any]]:
    """Get single investment item by ID."""
    with db_session() as session:
        r = session.get(InvestmentPortfolio, investment_id)
        if not r:
            return None
        inv = float(r.amount_invested or 0)
        cur = float(r.current_value or inv)
        gain = cur - inv
        pct_gain = (gain / inv * 100.0) if inv > 0 else 0.0

        return {
            "id": r.id,
            "name": r.name,
            "category": r.category,
            "institution": r.institution or "",
            "mode": r.mode,
            "amount_invested": inv,
            "sip_amount": float(r.sip_amount or 0),
            "current_value": cur,
            "gain_loss": gain,
            "pct_gain": round(pct_gain, 2),
            "quantity": r.quantity or "",
            "start_date": r.start_date,
            "start_date_str": r.start_date.strftime("%d %b %Y") if r.start_date else "",
            "folio_number": r.folio_number or "",
            "status": r.status,
            "notes": r.notes or "",
        }


def update_investment(investment_id: int, **kwargs) -> bool:
    """Update investment details."""
    with db_session() as session:
        r = session.get(InvestmentPortfolio, investment_id)
        if not r:
            return False
        for k, v in kwargs.items():
            if hasattr(r, k):
                if k == "name" and isinstance(v, str):
                    v = v.strip()
                setattr(r, k, v)
        session.commit()
        return True


def delete_investment(investment_id: int) -> bool:
    """Delete an investment record."""
    with db_session() as session:
        r = session.get(InvestmentPortfolio, investment_id)
        if not r:
            return False
        session.delete(r)
        session.commit()
        return True


def get_investment_summary() -> Dict[str, Any]:
    """Calculate overall portfolio summary KPIs and category breakdowns."""
    with db_session() as session:
        items = session.execute(select(InvestmentPortfolio)).scalars().all()

        total_invested = 0.0
        total_current_val = 0.0
        active_monthly_sip = 0.0
        mutual_funds_total = 0.0
        physical_assets_total = 0.0
        stocks_fd_total = 0.0

        category_totals: Dict[str, float] = {}

        for item in items:
            inv = float(item.amount_invested or 0)
            cur = float(item.current_value or inv)
            sip = float(item.sip_amount or 0)
            cat = item.category

            total_invested += inv
            total_current_val += cur

            if item.status == "Active" and item.mode == "SIP":
                active_monthly_sip += sip

            if cat == "Mutual Fund":
                mutual_funds_total += inv
            elif cat in ("Physical Asset", "Real Estate"):
                physical_assets_total += inv
            else:
                stocks_fd_total += inv

            category_totals[cat] = category_totals.get(cat, 0.0) + inv

        total_returns = total_current_val - total_invested
        overall_gain_pct = (total_returns / total_invested * 100.0) if total_invested > 0 else 0.0

        cat_breakdown = [
            {"name": k, "amount": v, "pct": round((v / total_invested * 100.0), 1) if total_invested > 0 else 0.0}
            for k, v in category_totals.items()
        ]
        cat_breakdown.sort(key=lambda x: x["amount"], reverse=True)

        return {
            "total_invested": total_invested,
            "total_current_val": total_current_val,
            "total_returns": total_returns,
            "overall_gain_pct": round(overall_gain_pct, 2),
            "active_monthly_sip": active_monthly_sip,
            "mutual_funds_total": mutual_funds_total,
            "physical_assets_total": physical_assets_total,
            "stocks_fd_total": stocks_fd_total,
            "category_breakdown": cat_breakdown,
            "asset_count": len(items),
        }


from sqlalchemy import select, func, or_


def get_investment_transactions(
    asset_name: Optional[str] = None,
    category_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch transaction logs of type 'investment' matching given asset name or category filter."""
    with db_session() as session:
        stmt = select(Transaction).where(Transaction.type == "investment")

        if asset_name:
            stmt = stmt.where(
                (Transaction.sub_label.ilike(f"%{asset_name}%")) | (Transaction.notes.ilike(f"%{asset_name}%"))
            )
        elif category_filter and category_filter != "All":
            keywords = []
            if category_filter == "Mutual Funds & Stocks":
                keywords = ["mutual", "fund", "sip", "stock", "equity", "nifty", "amc", "shares"]
            elif category_filter == "Physical Investments":
                keywords = ["gold", "silver", "physical", "real estate", "property", "jewel", "bullion"]
            elif category_filter == "FDs & Fixed Returns":
                keywords = ["fd", "fixed deposit", "ppf", "nps", "bond", "recurring deposit", "rd", "interest"]
            else:
                keywords = [category_filter.lower()]

            conditions = [
                (Transaction.sub_label.ilike(f"%{kw}%")) | (Transaction.notes.ilike(f"%{kw}%"))
                for kw in keywords
            ]
            stmt = stmt.where(or_(*conditions))

        stmt = stmt.order_by(Transaction.date.desc())
        results = session.execute(stmt).scalars().all()

        out = []
        for t in results:
            out.append({
                "id": t.id,
                "date_str": t.date.strftime("%d %b %Y"),
                "amount": float(t.amount),
                "sub_label": t.sub_label or "—",
                "payment_method": t.payment_method or "—",
                "bank_name": t.bank_name or "—",
                "notes": t.notes or "—",
            })
        return out
