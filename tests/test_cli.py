# SPDX-License-Identifier: MIT
"""CLI tests driving every subcommand against a temp store.

Author: Abu Samet Ibna Haque
"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from plot_kisti_tracker.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = str(Path(self.tmp.name) / "kisti.json")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv: str) -> str:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([*argv, "--store", self.store])
        self.assertEqual(code, 0, buffer.getvalue())
        return buffer.getvalue()

    def add_buyer(self) -> str:
        return self.run_cli(
            "plan", "--id", "B1", "--name", "Test Buyer",
            "--phone", "01700000000", "--project", "Demo Project",
            "--plot", "Plot 1", "--total", "1000000", "--booking", "100000",
            "--down", "200000", "--installments", "7",
            "--start", "2026-03-10", "--due-day", "10",
            "--booking-date", "2026-01-10", "--down-date", "2026-02-10",
            "--agent", "Agent X", "--commission-pct", "2",
            "--late-fee-pct", "1", "--grace-days", "7")

    def test_plan_preview(self):
        output = self.run_cli(
            "plan", "--preview", "--id", "B1", "--name", "T",
            "--total", "300000", "--booking", "50000",
            "--installments", "5", "--start", "2026-03-10")
        self.assertIn("Booking money", output)
        self.assertFalse(Path(self.store).exists())

    def test_full_flow(self):
        self.add_buyer()
        payment = json.loads(self.run_cli(
            "pay", "--buyer", "B1", "--amount", "300000",
            "--date", "2026-02-10", "--method", "bank"))
        self.assertEqual(payment["id"], "P0001")
        statement = json.loads(self.run_cli(
            "statement", "--buyer", "B1", "--as-of", "2026-02-15"))
        self.assertEqual(statement["balance"], "700000.00")
        aging = json.loads(self.run_cli("aging", "--as-of", "2026-05-01"))
        self.assertIn("buckets", aging)
        reminders = self.run_cli("reminders", "--language", "banglish",
                                 "--as-of", "2026-03-05")
        self.assertIn("kisti", reminders)
        collection = json.loads(self.run_cli("collection"))
        self.assertTrue(collection)
        portfolio = json.loads(self.run_cli("portfolio"))
        self.assertEqual(portfolio["totals"]["buyers"], 1)
        forecast = json.loads(self.run_cli("forecast", "--months", "6",
                                           "--as-of", "2026-03-01"))
        self.assertEqual(len(forecast["forecast"]), 6)
        risk = json.loads(self.run_cli("risk", "--buyer", "B1"))
        self.assertIn("score", risk)
        commission = json.loads(self.run_cli("commission"))
        self.assertEqual(commission[0]["agent"], "Agent X")

    def test_cheque_refund_reschedule_receipt(self):
        self.add_buyer()
        cheque = json.loads(self.run_cli(
            "cheque", "add", "--buyer", "B1", "--number", "CHQ-1",
            "--amount", "100000", "--due", "2026-03-01"))
        updated = json.loads(self.run_cli(
            "cheque", "update", "--id", cheque["id"], "--status", "cleared",
            "--record-payment", "--date", "2026-03-02"))
        self.assertEqual(updated["status"], "cleared")
        listed = json.loads(self.run_cli("cheque", "list",
                                         "--status", "cleared"))
        self.assertEqual(len(listed), 1)
        quote = json.loads(self.run_cli(
            "refund", "--buyer", "B1", "--fee-pct", "5",
            "--forfeit-booking"))
        self.assertIn("refund_due", quote)
        statement = json.loads(self.run_cli(
            "reschedule", "--buyer", "B1", "--installments", "9",
            "--start", "2026-06-10"))
        self.assertEqual(statement["balance"], "900000.00")
        receipt_path = str(Path(self.tmp.name) / "receipt.html")
        self.run_cli("receipt", "--payment", "P0001", "--out", receipt_path)
        self.assertIn("Money Receipt",
                      Path(receipt_path).read_text(encoding="utf-8"))

    def test_queue_import_export_backup_restore_audit(self):
        buyers_csv = Path(self.tmp.name) / "buyers.csv"
        buyers_csv.write_text(
            "id,name,phone,project,plot,total_price,booking_money,"
            "down_payment,n_installments,start_date\n"
            "B9,Csv Buyer,01700000009,Demo,Plot 9,600000,50000,50000,10,"
            "2026-03-05\n", encoding="utf-8")
        self.assertIn("Imported 1", self.run_cli(
            "import", "--buyers", str(buyers_csv)))
        queue = self.run_cli("queue", "--channel", "whatsapp",
                             "--as-of", "2026-03-01", "--within-days", "30")
        self.assertIn("whatsapp", queue)
        exported = self.run_cli("export", "--buyers", "-")
        self.assertIn("B9", exported)
        backup_output = self.run_cli("backup")
        backup_path = backup_output.split(": ", 1)[1].strip()
        self.assertTrue(Path(backup_path).exists())
        self.assertIn("Restored", self.run_cli(
            "restore", "--from", backup_path))
        audit = json.loads(self.run_cli("audit"))
        self.assertEqual(audit[-1]["action"], "restore")

    def test_demo(self):
        output = self.run_cli("demo")
        self.assertIn("Fictional demo", output)
        self.assertIn("portfolio", output)

    def test_error_returns_1(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["statement", "--buyer", "nope",
                         "--store", self.store])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
