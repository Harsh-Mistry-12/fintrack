"""
Export / Import / Backup service.

• CSV export of any transaction list.
• CSV import with basic validation.
• Timestamped backup by exporting all transactions to a zip of CSVs.
"""

from __future__ import annotations

import csv
import os
import zipfile
from datetime import datetime, date
from typing import Optional

from db.database import db_session
from db.models import Transaction, Budget, ExpenseCategory, IncomeSource
from services import budget_service


# ─────────────────────────────────────────────────────────────────────────────
# CSV Export
# ─────────────────────────────────────────────────────────────────────────────

_CSV_HEADERS = [
    "id", "budget_month", "budget_year", "type", "amount", "date",
    "category", "source", "sub_label", "payment_method", "notes", "is_recurring",
]


def export_transactions_csv(transactions: list[dict], filepath: str) -> int:
    """
    Write a list of transaction dicts to a CSV file.
    Returns the number of rows written.
    """
    if os.path.dirname(filepath):
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=_CSV_HEADERS, extrasaction="ignore")
        writer.writeheader()
        for txn in transactions:
            b_month = txn.get("budget_month")
            b_year = txn.get("budget_year")
            if (not b_month or not b_year) and txn.get("budget_id"):
                with db_session() as session:
                    b = session.get(Budget, txn["budget_id"])
                    if b:
                        b_month, b_year = b.month, b.year
            if (not b_month or not b_year) and txn.get("date"):
                d_val = txn["date"]
                if isinstance(d_val, str):
                    d_val = date.fromisoformat(d_val)
                b_month, b_year = d_val.month, d_val.year

            row = {
                "id":             txn.get("id", ""),
                "budget_month":   b_month or "",
                "budget_year":    b_year or "",
                "type":           txn.get("type", ""),
                "amount":         txn.get("amount", ""),
                "date":           txn.get("date", ""),
                "category":       txn.get("category_name", ""),
                "source":         txn.get("source_name", ""),
                "sub_label":      txn.get("sub_label", ""),
                "payment_method": txn.get("payment_method", ""),
                "notes":          txn.get("notes", ""),
                "is_recurring":   txn.get("is_recurring", False),
            }
            writer.writerow(row)
    return len(transactions)


def export_all_transactions_csv(filepath: str) -> int:
    """Export every transaction in the database to a single CSV file."""
    with db_session() as session:
        rows = (
            session.query(Transaction, Budget)
            .join(Budget, Transaction.budget_id == Budget.id)
            .outerjoin(Transaction.category)
            .outerjoin(Transaction.source)
            .order_by(Budget.year.desc(), Budget.month.desc(), Transaction.date.desc())
            .all()
        )
        data = []
        for txn, budget in rows:
            data.append({
                "id":             txn.id,
                "budget_month":   budget.month,
                "budget_year":    budget.year,
                "type":           txn.type,
                "amount":         float(txn.amount),
                "date":           txn.date.isoformat() if txn.date else "",
                "category_name":  txn.category.name if txn.category else "",
                "source_name":    txn.source.name if txn.source else "",
                "sub_label":      txn.sub_label or "",
                "payment_method": txn.payment_method or "",
                "notes":          txn.notes or "",
                "is_recurring":   txn.is_recurring,
            })
    return export_transactions_csv(data, filepath)


# ─────────────────────────────────────────────────────────────────────────────
# CSV Import
# ─────────────────────────────────────────────────────────────────────────────

def import_transactions_csv(filepath: str) -> tuple[int, list[str]]:
    """
    Import transactions from a CSV file previously exported by this app.

    Returns (imported_count, list_of_error_messages).
    Skips rows with validation errors but continues processing the rest.
    """
    imported = 0
    errors: list[str] = []

    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=2):   # row 1 = header
            try:
                month  = int(row["budget_month"])
                year   = int(row["budget_year"])
                budget = budget_service.get_or_create_budget(month, year)

                txn_date = date.fromisoformat(row["date"])
                amount   = float(row["amount"])

                with db_session() as session:
                    # Resolve category / source by name
                    cat = session.query(ExpenseCategory).filter_by(name=row["category"]).first() if row.get("category") else None
                    src = session.query(IncomeSource).filter_by(name=row["source"]).first() if row.get("source") else None

                    txn = Transaction(
                        budget_id      = budget["id"],
                        type           = row["type"].lower(),
                        amount         = amount,
                        date           = txn_date,
                        category_id    = cat.id if cat else None,
                        source_id      = src.id if src else None,
                        sub_label      = row.get("sub_label") or None,
                        payment_method = row.get("payment_method") or None,
                        notes          = row.get("notes") or None,
                        is_recurring   = row.get("is_recurring", "").lower() in ("true", "1", "yes"),
                    )
                    session.add(txn)
                imported += 1
            except Exception as exc:
                errors.append(f"Row {i}: {exc}")

    return imported, errors


# ─────────────────────────────────────────────────────────────────────────────
# Backup
# ─────────────────────────────────────────────────────────────────────────────

def backup_data(backup_dir: str) -> str:
    """
    Export all transactions to a timestamped CSV and zip it in backup_dir.
    Returns the path to the created zip file.
    """
    os.makedirs(backup_dir, exist_ok=True)
    timestamp  = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path   = os.path.join(backup_dir, f"backup_{timestamp}.csv")
    zip_path   = os.path.join(backup_dir, f"backup_{timestamp}.zip")

    export_all_transactions_csv(csv_path)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(csv_path, os.path.basename(csv_path))

    os.remove(csv_path)   # keep only the zip
    return zip_path
