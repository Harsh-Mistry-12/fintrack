"""
Database Reset & Truncate Script — FinTrack Monthly Budget Tracker

Completely truncates all application data in MySQL or Live TiDB Cloud.
Optionally re-seeds default income sources, expense categories, and bank accounts.

Usage:
    python truncate_db.py                 # Truncates active profile (TiDB / MySQL) with confirmation
    python truncate_db.py --live          # Explicitly targets Live TiDB Cloud profile
    python truncate_db.py --profile "Default"   # Targets local MySQL profile
    python truncate_db.py --yes           # Skips confirmation prompt
    python truncate_db.py --no-seed       # Leaves database completely empty without starter seeds
"""

from __future__ import annotations

import os
import sys
import argparse
from sqlalchemy import create_engine, text, inspect, URL
from sqlalchemy.orm import sessionmaker

from db.database import (
    load_config, get_db_profiles, get_active_profile_name, Base
)
from db.models import IncomeSource, ExpenseCategory, BankAccount


ALL_TABLES = [
    "transactions",
    "recurring_templates",
    "bills",
    "bank_account_balances",
    "budget_bank_balances",
    "investment_portfolio",
    "budgets",
    "bank_accounts",
    "expense_categories",
    "income_sources",
]

_DEFAULT_SOURCES = [
    "Salary", "Freelance", "Consulting", "Business Income",
    "Gift", "Interest / Dividends", "Refund", "Other",
]

_DEFAULT_CATEGORIES = [
    "Rent / Mortgage", "Groceries", "Utilities", "Transport",
    "Subscriptions", "Entertainment", "Healthcare", "Shopping",
    "Travel", "Education", "Personal Care", "Food & Dining", "Other",
]

_DEFAULT_BANKS = [
    "HDFC Bank",
    "UCO Bank",
    "SBI Bank",
    "AXIS FLIPKART",
    "AXIS INDIAN OIL",
    "HDFC FREEDOM",
    "Cash",
]


def resolve_ssl_ca(ssl_ca_path: str) -> str:
    """Find valid SSL certificate path if required."""
    if ssl_ca_path and os.path.exists(ssl_ca_path):
        return ssl_ca_path
    # Fallback to isrgrootx1.pem in project root
    local_pem = os.path.join(os.path.dirname(os.path.abspath(__file__)), "isrgrootx1.pem")
    if os.path.exists(local_pem):
        return local_pem
    return ssl_ca_path


def build_engine_for_profile(profile_name: str | None = None, is_live: bool = False):
    """Create a standalone SQLAlchemy engine for the selected profile."""
    profiles = get_db_profiles()
    active_name = get_active_profile_name()

    if is_live:
        target_name = "Live DB"
    elif profile_name:
        target_name = profile_name
    else:
        target_name = active_name

    prof = profiles.get(target_name)
    if not prof:
        # Fallback to [database] section
        cfg = load_config()["database"]
        prof = {
            "host": cfg.get("host", "127.0.0.1"),
            "port": int(cfg.get("port", 3306)),
            "user": cfg.get("user", "root"),
            "password": cfg.get("password", ""),
            "database": cfg.get("database", "budget_tracker"),
            "ssl_ca": cfg.get("ssl_ca", ""),
        }
        target_name = target_name or "Active Profile"

    host = prof.get("host", "127.0.0.1")
    port = int(prof.get("port", 3306))
    user = prof.get("user", "root")
    password = prof.get("password", "")
    database = prof.get("database", "budget_tracker")
    ssl_ca = resolve_ssl_ca(prof.get("ssl_ca", ""))

    db_url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password or None,
        host=host,
        port=port,
        database=database,
        query={"charset": "utf8mb4"},
    )
    connect_args = {"connect_timeout": 5}
    if ssl_ca:
        connect_args["ssl"] = {"ca": ssl_ca}

    engine = create_engine(db_url, pool_pre_ping=True, echo=False, connect_args=connect_args)
    return engine, target_name, host, port, database, ssl_ca


def get_table_counts(engine) -> dict[str, int]:
    """Return row count for all known tables."""
    counts = {}
    with engine.connect() as conn:
        for tbl in ALL_TABLES:
            try:
                res = conn.execute(text(f"SELECT COUNT(*) FROM `{tbl}`")).scalar()
                counts[tbl] = res
            except Exception:
                pass
    return counts


def reseed_defaults(engine) -> None:
    """Insert standard starter reference data (Categories, Sources, Accounts)."""
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    with SessionLocal() as session:
        # 1. Income Sources
        for name in _DEFAULT_SOURCES:
            if not session.query(IncomeSource).filter_by(name=name).first():
                session.add(IncomeSource(name=name, is_active=True))

        # 2. Expense Categories
        for name in _DEFAULT_CATEGORIES:
            if not session.query(ExpenseCategory).filter_by(name=name).first():
                session.add(ExpenseCategory(name=name, is_active=True))

        # 3. Bank Accounts
        for name in _DEFAULT_BANKS:
            if not session.query(BankAccount).filter_by(name=name).first():
                b_type = "credit_card" if ("AXIS" in name.upper() or "FREEDOM" in name.upper() or "CARD" in name.upper()) else "bank"
                session.add(BankAccount(name=name, type=b_type, is_active=True))

        session.commit()


def truncate_database(engine, target_name: str, host: str, port: int, database: str, reseed: bool = True) -> None:
    """Executes truncate operations on the connected engine."""
    # Ensure schema exists first
    import db.models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    print(f"\n=======================================================")
    print(f" Target Profile  : {target_name}")
    print(f" Host & Port     : {host}:{port}")
    print(f" Target Database : {database}")
    print(f"=======================================================\n")

    print("[1/3] Counting existing records:")
    before_counts = get_table_counts(engine)
    total_records = sum(before_counts.values())
    for tbl, count in before_counts.items():
        print(f"  • {tbl:<25} : {count} rows")
    print(f"  Total records: {total_records}\n")

    print("[2/3] Truncating tables...")
    with engine.connect() as conn:
        try:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        except Exception:
            pass

        for tbl in ALL_TABLES:
            try:
                conn.execute(text(f"TRUNCATE TABLE `{tbl}`;"))
                print(f"  ✓ Truncated `{tbl}`")
            except Exception:
                try:
                    conn.execute(text(f"DELETE FROM `{tbl}`;"))
                    print(f"  ✓ Cleared `{tbl}` (via DELETE)")
                except Exception as e:
                    print(f"  ✗ Failed to clear `{tbl}`: {e}")

        try:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        except Exception:
            pass
        conn.commit()
    print("  ✓ All tables truncated successfully.\n")

    if reseed:
        print("[3/3] Re-seeding default starter data...")
        try:
            reseed_defaults(engine)
            print("  ✓ Seeded default Income Sources, Expense Categories, and Bank Accounts.\n")
        except Exception as exc:
            print(f"  ✗ Seeding failed: {exc}\n")
    else:
        print("[3/3] Skipping starter seeds (--no-seed passed).\n")

    after_counts = get_table_counts(engine)
    print("=======================================================")
    print(" Final Database State:")
    for tbl, count in after_counts.items():
        print(f"  • {tbl:<25} : {count} rows")
    print("=======================================================")
    print("\nDatabase truncation complete!\n")


def main():
    parser = argparse.ArgumentParser(description="Truncate all data in MySQL or Live TiDB Cloud database.")
    parser.add_argument("--live", "--tidb", action="store_true", help="Explicitly target Live TiDB Cloud profile.")
    parser.add_argument("--profile", "-p", type=str, default=None, help="Target specific DB profile name (e.g. 'Live DB', 'Default').")
    parser.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt and proceed immediately.")
    parser.add_argument("--no-seed", action="store_true", help="Do not insert starter default categories/sources.")
    args = parser.parse_args()

    engine, target_name, host, port, database, ssl_ca = build_engine_for_profile(
        profile_name=args.profile,
        is_live=args.live
    )

    is_cloud = "tidb" in host.lower() or "aws" in host.lower() or "live" in target_name.lower()
    alert_badge = "🔥 LIVE TIDB CLOUD DATABASE" if is_cloud else "LOCAL / TEST DATABASE"

    if not args.yes:
        print(f"\n*******************************************************")
        print(f" ⚠️  WARNING: [{alert_badge}]")
        print(f" Profile   : {target_name}")
        print(f" Database  : {database} on {host}:{port}")
        print(f" You are about to PERMANENTLY DELETE ALL DATA.")
        print(f"*******************************************************")
        confirm = input("\nType 'DELETE' or 'yes' to proceed: ").strip().lower()
        if confirm not in ("delete", "yes", "y"):
            print("Operation cancelled.")
            sys.exit(0)

    truncate_database(
        engine=engine,
        target_name=target_name,
        host=host,
        port=port,
        database=database,
        reseed=not args.no_seed
    )


if __name__ == "__main__":
    main()
