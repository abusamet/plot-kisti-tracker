# SPDX-License-Identifier: MIT
"""Feature tests: cheques, refund, reschedule, commission, portfolio,
forecast, risk, CSV, backup/restore, audit, receipt, dashboard.

Author: Abu Samet Ibna Haque
"""

import json
import tempfile
import threading
import unittest
import urllib.request
from datetime import date
from pathlib import Path

from plot_kisti_tracker import Tracker
from plot_kisti_tracker.csv_io import (export_buyers, export_payments,
                                       export_queue, import_buyers,
                                       import_payments)
from plot_kisti_tracker.dashboard import make_server, render_dashboard
from plot_kisti_tracker.demo_data import build_demo
from plot_kisti_tracker.money import money
from plot_kisti_tracker.receipt import render_receipt
from plot_kisti_tracker.store import (backup_store, load_store,
                                      restore_store, save_store)
try:
    from test_core import make_tracker
except ImportError:  # running as a package from the repo root
    from tests.test_core import make_tracker


class ChequeTests(unittest.TestCase):
    def test_cheque_lifecycle(self):
        tracker = make_tracker()
        cheque = tracker.add_cheque("B1", "CHQ-1", bank="Demo Bank",
                                    amount=100_000, due_date=date(2026, 3, 1))
        self.assertEqual(cheque["status"], "pending")
        tracker.update_cheque(cheque["id"], "cleared", record_payment=True,
                              paid_on=date(2026, 3, 2))
        self.assertEqual(tracker.total_paid("B1"), money(100_000))
        self.assertEqual(tracker.cheques("cleared")[0]["cheque_no"], "CHQ-1")

    def test_bounced_cheque_no_payment(self):
        tracker = make_tracker()
        cheque = tracker.add_cheque("B1", "CHQ-2", amount=50_000,
                                    due_date=date(2026, 3, 1))
        tracker.update_cheque(cheque["id"], "bounced")
        self.assertEqual(tracker.total_paid("B1"), money(0))

    def test_duplicate_cheque_rejected(self):
        tracker = make_tracker()
        tracker.add_cheque("B1", "CHQ-3", amount=1, due_date=date(2026, 3, 1))
        with self.assertRaises(ValueError):
            tracker.add_cheque("B1", "CHQ-3", amount=1,
                               due_date=date(2026, 3, 1))

    def test_bad_cheque_status(self):
        tracker = make_tracker()
        cheque = tracker.add_cheque("B1", "CHQ-4", amount=1,
                                    due_date=date(2026, 3, 1))
        with self.assertRaises(ValueError):
            tracker.update_cheque(cheque["id"], "lost")


class RefundRescheduleTests(unittest.TestCase):
    def test_cancellation_quote(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 400_000, paid_on=date(2026, 2, 10))
        quote = tracker.cancellation_quote("B1", fee_pct=5,
                                           forfeit_booking=True)
        # 400k paid - 50k fee - 100k booking = 250k refund.
        self.assertEqual(quote["refund_due"], "250000.00")

    def test_cancellation_quote_floor_zero(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 10_000, paid_on=date(2026, 1, 10))
        quote = tracker.cancellation_quote("B1", fee_pct=50)
        self.assertEqual(quote["refund_due"], "0.00")
        self.assertGreater(money(quote["shortfall"]), money(0))

    def test_cancel_buyer_blocks_payments(self):
        tracker = make_tracker()
        tracker.cancel_buyer("B1")
        with self.assertRaises(ValueError):
            tracker.record_payment("B1", 1, paid_on=date(2026, 1, 10))

    def test_reschedule_remaining(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 350_000, paid_on=date(2026, 2, 10))
        statement = tracker.reschedule("B1", n_installments=13,
                                       start_date=date(2026, 6, 10),
                                       due_day=10)
        total = sum(money(i["amount"]) for i in statement["installments"])
        self.assertEqual(total, money(1_000_000))
        self.assertEqual(statement["balance"], "650000.00")
        self.assertEqual(statement["total_paid"], "350000.00")

    def test_reschedule_fully_paid_rejected(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 1_000_000, paid_on=date(2026, 1, 10))
        with self.assertRaises(ValueError):
            tracker.reschedule("B1", n_installments=5,
                               start_date=date(2026, 6, 1))


class ReportTests(unittest.TestCase):
    def test_commission_on_collected(self):
        tracker = Tracker()
        tracker.add_buyer("B1", "A", total_price=1_000_000,
                          n_installments=10, start_date=date(2026, 1, 1),
                          agent="Agent X", commission_pct=2.0)
        tracker.record_payment("B1", 500_000, paid_on=date(2026, 1, 1))
        row = tracker.commission()[0]
        self.assertEqual(row["commission_earned"], "10000.00")
        self.assertEqual(row["commission_on_full_sale"], "20000.00")

    def test_portfolio_multi_project(self):
        tracker = build_demo(date(2026, 6, 1))
        portfolio = tracker.portfolio()
        self.assertEqual(portfolio["totals"]["projects"], 2)
        self.assertEqual(portfolio["totals"]["buyers"], 3)

    def test_forecast_six_months(self):
        tracker = make_tracker()
        forecast = tracker.forecast(as_of=date(2026, 1, 1), months=6)
        self.assertEqual(len(forecast["forecast"]), 6)
        self.assertEqual(forecast["forecast"][0]["month"], "2026-01")
        self.assertEqual(forecast["forecast"][0]["expected"], "100000.00")

    def test_forecast_overdue_already(self):
        tracker = make_tracker()
        forecast = tracker.forecast(as_of=date(2026, 6, 1), months=6)
        self.assertGreater(money(forecast["overdue_already"]), money(0))

    def test_risk_score_high_for_defaulter(self):
        tracker = make_tracker()
        risk = tracker.risk_score("B1", as_of=date(2026, 12, 1))
        self.assertGreaterEqual(risk["score"], 50)
        self.assertIn(risk["level"], ("high", "critical"))

    def test_risk_score_low_when_paid(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 1_000_000, paid_on=date(2026, 1, 10))
        risk = tracker.risk_score("B1", as_of=date(2026, 12, 1))
        self.assertEqual(risk["score"], 0)
        self.assertEqual(risk["level"], "low")

    def test_risk_bounced_cheque_adds_points(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 1_000_000, paid_on=date(2026, 1, 10))
        cheque = tracker.add_cheque("B1", "CHQ-9", amount=1,
                                    due_date=date(2026, 3, 1))
        tracker.update_cheque(cheque["id"], "bounced")
        self.assertEqual(tracker.risk_score("B1")["score"], 10)

    def test_audit_log_records_actions(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 100, paid_on=date(2026, 1, 10))
        actions = [e["action"] for e in tracker.audit_log()]
        self.assertEqual(actions, ["add_buyer", "record_payment"])
        self.assertEqual(len(tracker.audit_log(limit=1)), 1)


class CsvStoreTests(unittest.TestCase):
    BUYERS_CSV = (
        "id,name,phone,project,plot,total_price,booking_money,"
        "down_payment,n_installments,start_date,due_day,agent,"
        "commission_pct,late_fee_pct,grace_days\n"
        "B9,Csv Buyer,01700000009,Demo,Plot 9,600000,50000,50000,10,"
        "2026-03-05,5,Agent Y,2,1,7\n")

    def test_import_buyers_and_payments(self):
        tracker = Tracker()
        self.assertEqual(import_buyers(tracker, self.BUYERS_CSV), 1)
        payments = ("buyer_id,date,amount,method,reference\n"
                    "B9,2026-01-05,50000,bank,REF1\n")
        self.assertEqual(import_payments(tracker, payments), 1)
        self.assertEqual(tracker.statement("B9")["balance"], "550000.00")

    def test_export_buyers_payments_queue(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 100_000, paid_on=date(2026, 1, 10))
        self.assertIn("B1", export_buyers(tracker))
        self.assertIn("P0001", export_payments(tracker))
        queue_csv = export_queue(tracker.reminder_queue(
            as_of=date(2026, 2, 1), within_days=30))
        self.assertIn("whatsapp", queue_csv)

    def test_store_roundtrip_backup_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "kisti.json"
            tracker = make_tracker()
            tracker.record_payment("B1", 100_000, paid_on=date(2026, 1, 10))
            save_store(tracker, store)
            loaded = load_store(store)
            self.assertEqual(loaded.statement("B1")["balance"], "900000.00")
            backup = backup_store(store)
            self.assertTrue(backup.exists())
            # Corrupt the live store, then restore from backup.
            store.write_text(json.dumps({"version": 1, "buyers": [],
                                         "payments": [], "cheques": [],
                                         "audit": []}), encoding="utf-8")
            restored = restore_store(backup, store)
            self.assertEqual(len(restored.data["buyers"]), 1)
            self.assertEqual(restored.audit_log()[-1]["action"], "restore")

    def test_load_missing_store_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = load_store(Path(tmp) / "missing.json")
            self.assertEqual(tracker.data["buyers"], [])

    def test_restore_rejects_bad_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"hello": 1}', encoding="utf-8")
            with self.assertRaises(ValueError):
                restore_store(bad, Path(tmp) / "kisti.json")


class ReceiptDashboardTests(unittest.TestCase):
    def test_receipt_html(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 100_000, paid_on=date(2026, 1, 10),
                               method="bank", reference="REF-1")
        page = render_receipt(tracker, "P0001", company="Demo Developers")
        self.assertIn("Money Receipt", page)
        self.assertIn("One lakh taka only", page)
        self.assertIn("#0A1F44", page)
        self.assertIn("@media print", page)

    def test_receipt_unknown_payment(self):
        with self.assertRaises(KeyError):
            render_receipt(make_tracker(), "P9999")

    def test_dashboard_render(self):
        page = render_dashboard(build_demo(date(2026, 6, 1)))
        self.assertIn("Plot Kisti Tracker", page)
        self.assertIn("Rahim Uddin", page)
        self.assertIn("Overdue aging", page)
        self.assertIn("Forecast", page)
        self.assertIn("#C9A227", page)

    def test_dashboard_server_endpoints(self):
        server = make_server(build_demo(date(2026, 6, 1)),
                             "127.0.0.1", 0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/", timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("Buyers", response.read().decode())
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/summary",
                    timeout=5) as response:
                payload = json.loads(response.read())
                self.assertIn("portfolio", payload)
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/receipt/P0001",
                    timeout=5) as response:
                self.assertIn("Receipt", response.read().decode())
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
