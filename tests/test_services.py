"""
Unit test suite for FinTrack Budget Tracker services and database operations.
"""

import os
import unittest
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import db.database as db_mod
from db.database import Base, db_session
import services.budget_service as bgt_svc
import services.transaction_service as txn_svc
import services.category_service as cat_svc
import services.account_service as acc_svc
import services.bill_service as bill_svc
import services.investment_service as inv_svc
import services.export_service as exp_svc


class TestFinTrackServices(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Create SQLite in-memory engine for unit testing
        test_engine = create_engine("sqlite:///:memory:", echo=False)
        db_mod._engine = test_engine
        db_mod._SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=test_engine,
            expire_on_commit=False,
        )
        Base.metadata.create_all(bind=test_engine)

    def setUp(self):
        # Ensure default seed data
        cat_svc.seed_default_data()
        cat_svc.seed_bank_accounts()

    def test_budget_creation_and_carry_forward(self):
        budget = bgt_svc.get_or_create_budget(1, 2026)
        self.assertIsNotNone(budget)
        self.assertEqual(budget["month"], 1)
        self.assertEqual(budget["year"], 2026)

        budgets = bgt_svc.get_all_budgets()
        self.assertTrue(len(budgets) >= 1)

    def test_transaction_crud(self):
        budget = bgt_svc.get_or_create_budget(2, 2026)
        bid = budget["id"]

        # Add transaction
        txn = txn_svc.add_transaction(
            budget_id=bid,
            txn_type="income",
            amount=5000.0,
            txn_date=date(2026, 2, 1),
            notes="Salary Deposit",
            expected_amount=5000.0,
            payment_method="Bank",
            bank_name="HDFC Bank"
        )
        self.assertIsNotNone(txn["id"])
        self.assertEqual(txn["amount"], 5000.0)

        # Get transactions
        txns = txn_svc.get_transactions(budget_id=bid)
        self.assertTrue(any(t["id"] == txn["id"] for t in txns))

        # Update transaction
        updated = txn_svc.update_transaction(txn["id"], amount=5500.0)
        self.assertEqual(updated["amount"], 5500.0)

        # Summary check
        summary = txn_svc.get_monthly_summary(bid)
        self.assertEqual(summary["income"], 5500.0)

        # Delete transaction
        txn_svc.delete_transaction(txn["id"])
        txns_after = txn_svc.get_transactions(budget_id=bid)
        self.assertFalse(any(t["id"] == txn["id"] for t in txns_after))

    def test_bank_accounts_and_summary(self):
        accounts = acc_svc.get_all_bank_accounts()
        self.assertTrue(len(accounts) > 0)

        budget = bgt_svc.get_or_create_budget(3, 2026)
        bid = budget["id"]

        acc_summary = acc_svc.get_accounts_summary(bid)
        self.assertIn("banks", acc_summary)
        self.assertIn("cards", acc_summary)

    def test_bill_tracker_and_sync(self):
        budget = bgt_svc.get_or_create_budget(4, 2026)
        bid = budget["id"]

        # Add bill
        b = bill_svc.add_bill(
            budget_id=bid,
            title="Electricity Bill",
            amount=1200.0,
            due_date=date(2026, 4, 15),
            is_paid=True,
            bank_name="HDFC Bank"
        )
        self.assertIsNotNone(b.id)

        # Verify bill retrieval
        bills = bill_svc.get_bills(bid)
        self.assertTrue(any(item["id"] == b.id for item in bills))

        # Test sync_expense_debts_to_bills function exists and runs
        count = bill_svc.sync_expense_debts_to_bills(bid)
        self.assertIsInstance(count, int)

        # Delete bill
        bill_svc.delete_bill(b.id)

    def test_investment_portfolio(self):
        asset = inv_svc.add_investment(
            name="Nifty 50 Index Fund",
            category="Mutual Fund",
            institution="HDFC AMC",
            mode="SIP",
            amount_invested=10000.0,
            sip_amount=2000.0,
            current_value=11500.0
        )
        self.assertIsNotNone(asset.id)

        inv_summary = inv_svc.get_investment_summary()
        self.assertTrue(inv_summary["total_invested"] >= 10000.0)

        # Cleanup
        inv_svc.delete_investment(asset.id)

    def test_export_import_csv(self):
        budget = bgt_svc.get_or_create_budget(5, 2026)
        bid = budget["id"]

        txn_svc.add_transaction(
            budget_id=bid,
            txn_type="expense",
            amount=150.0,
            txn_date=date(2026, 5, 10),
            notes="Test Expense Export"
        )

        csv_file = "test_export_temp.csv"
        txns = txn_svc.get_transactions(budget_id=bid)
        count = exp_svc.export_transactions_csv(txns, csv_file)
        self.assertTrue(count > 0)
        self.assertTrue(os.path.exists(csv_file))

        # Test import
        imported, errors = exp_svc.import_transactions_csv(csv_file)
        self.assertTrue(imported > 0)

        # Cleanup file
        if os.path.exists(csv_file):
            os.remove(csv_file)


if __name__ == "__main__":
    unittest.main()
