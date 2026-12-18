# SPDX-License-Identifier: MIT
"""Core plan/payment/statement/aging/reminder tests.

Author: Abu Samet Ibna Haque
"""

import unittest
from datetime import date
from decimal import Decimal

from plot_kisti_tracker import Tracker, generate_plan
from plot_kisti_tracker.money import amount_in_words, fmt_bdt, money
from plot_kisti_tracker.plan import add_months
from plot_kisti_tracker.reminders import reminder_message


def make_tracker() -> Tracker:
    tracker = Tracker()
    tracker.add_buyer(
        "B1", "Test Buyer", phone="01700000000", project="Demo Project",
        plot="Plot 1", total_price=1_000_000, booking_money=100_000,
        down_payment=200_000, n_installments=7,
        start_date=date(2026, 3, 10), due_day=10,
        booking_date=date(2026, 1, 10), down_payment_date=date(2026, 2, 10),
        late_fee_pct=1.0, grace_days=7)
    return tracker


class MoneyTests(unittest.TestCase):
    def test_money_quantizes(self):
        self.assertEqual(money("100.005"), Decimal("100.01"))

    def test_fmt_bdt_lakh_grouping(self):
        self.assertEqual(fmt_bdt(1234567), "Tk 12,34,567.00")

    def test_fmt_bdt_small(self):
        self.assertEqual(fmt_bdt(500), "Tk 500.00")

    def test_amount_in_words_lakh(self):
        self.assertEqual(amount_in_words(150000),
                         "One lakh fifty thousand taka only")

    def test_amount_in_words_crore_and_paisa(self):
        self.assertIn("crore", amount_in_words("10000000.50"))
        self.assertIn("fifty paisa", amount_in_words("10000000.50"))

    def test_amount_in_words_zero(self):
        self.assertEqual(amount_in_words(0), "Zero taka only")


class PlanTests(unittest.TestCase):
    def test_plan_sums_to_total(self):
        plan = generate_plan(1_000_000, booking_money=100_000,
                             down_payment=200_000, n_installments=7,
                             start_date=date(2026, 3, 10))
        self.assertEqual(sum(money(i.amount) for i in plan),
                         Decimal("1000000.00"))

    def test_last_installment_absorbs_rounding(self):
        plan = generate_plan(100, n_installments=3,
                             start_date=date(2026, 1, 1))
        self.assertEqual([i.amount for i in plan],
                         ["33.33", "33.33", "33.34"])

    def test_due_day_clamped_in_february(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1, 31),
                         date(2026, 2, 28))

    def test_special_installment_included(self):
        plan = generate_plan(
            500_000, booking_money=50_000, n_installments=4,
            start_date=date(2026, 2, 1),
            special_installments=[("Handover", 50_000, date(2026, 9, 1))])
        kinds = [i.kind for i in plan]
        self.assertIn("special", kinds)
        self.assertEqual(sum(money(i.amount) for i in plan),
                         Decimal("500000.00"))

    def test_plan_rejects_overfixed(self):
        with self.assertRaises(ValueError):
            generate_plan(100, booking_money=200, start_date=date(2026, 1, 1))

    def test_plan_rejects_bad_due_day(self):
        with self.assertRaises(ValueError):
            generate_plan(100, n_installments=1, start_date=date(2026, 1, 1),
                          due_day=32)

    def test_seq_is_due_ordered(self):
        plan = generate_plan(
            300, booking_money=100, n_installments=2,
            start_date=date(2026, 3, 1), booking_date=date(2026, 1, 1))
        self.assertEqual([i.seq for i in plan], [1, 2, 3])
        self.assertEqual(plan[0].kind, "booking")


class PaymentTests(unittest.TestCase):
    def test_partial_payment_allocation(self):
        tracker = make_tracker()
        payment = tracker.record_payment("B1", 40_000,
                                         paid_on=date(2026, 1, 10))
        self.assertEqual(payment["allocations"],
                         [{"seq": 1, "kind": "booking",
                           "amount": "40000.00"}])

    def test_advance_payment_flows_forward(self):
        tracker = make_tracker()
        payment = tracker.record_payment("B1", 350_000,
                                         paid_on=date(2026, 1, 10))
        seqs = [a["seq"] for a in payment["allocations"]]
        self.assertEqual(seqs, [1, 2, 3])

    def test_overpayment_becomes_advance(self):
        tracker = make_tracker()
        payment = tracker.record_payment("B1", 1_100_000,
                                         paid_on=date(2026, 1, 10))
        self.assertEqual(payment["allocations"][-1]["kind"], "advance")
        self.assertEqual(payment["allocations"][-1]["amount"], "100000.00")

    def test_payment_rejects_non_positive(self):
        tracker = make_tracker()
        with self.assertRaises(ValueError):
            tracker.record_payment("B1", 0, paid_on=date(2026, 1, 10))

    def test_duplicate_buyer_rejected(self):
        tracker = make_tracker()
        with self.assertRaises(ValueError):
            tracker.add_buyer("B1", "Again", total_price=100,
                              n_installments=1, start_date=date(2026, 1, 1))

    def test_unknown_buyer(self):
        with self.assertRaises(KeyError):
            Tracker().statement("nope")


class StatementTests(unittest.TestCase):
    def test_statement_balance(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 300_000, paid_on=date(2026, 2, 10))
        statement = tracker.statement("B1", as_of=date(2026, 2, 15))
        self.assertEqual(statement["balance"], "700000.00")
        self.assertEqual(statement["installments"][0]["status"], "paid")

    def test_late_fee_after_grace(self):
        tracker = make_tracker()
        # Booking due 10 Jan, grace 7 days, 1%/month on 100,000 open.
        statement = tracker.statement("B1", as_of=date(2026, 2, 20))
        self.assertEqual(statement["installments"][0]["late_fee"],
                         "2000.00")  # 34 days past grace -> 2 started months

    def test_no_late_fee_within_grace(self):
        tracker = make_tracker()
        statement = tracker.statement("B1", as_of=date(2026, 1, 15))
        self.assertEqual(statement["late_fees_due"], "0.00")

    def test_partial_status(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 10_000, paid_on=date(2026, 1, 10))
        statement = tracker.statement("B1", as_of=date(2026, 1, 10))
        self.assertEqual(statement["installments"][0]["status"], "partial")


class AgingCollectionTests(unittest.TestCase):
    def test_aging_buckets(self):
        tracker = make_tracker()
        aging = tracker.aging(as_of=date(2026, 5, 1))
        # Booking 111d overdue, down 80d, Mar 52d, Apr 21d (100k each x7
        # monthlies of 100,000).
        self.assertEqual(aging["buckets"]["90+"], "100000.00")
        self.assertEqual(aging["buckets"]["61-90"], "200000.00")
        self.assertEqual(aging["buckets"]["31-60"], "100000.00")
        self.assertEqual(aging["buckets"]["1-30"], "100000.00")

    def test_aging_excludes_paid(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 1_000_000, paid_on=date(2026, 1, 10))
        aging = tracker.aging(as_of=date(2027, 1, 1))
        self.assertEqual(aging["total_overdue"], "0.00")

    def test_collection_summary(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 100_000, paid_on=date(2026, 1, 10))
        rows = {r["month"]: r for r in tracker.collection_summary()}
        self.assertEqual(rows["2026-01"]["collected"], "100000.00")
        self.assertEqual(rows["2026-01"]["expected"], "100000.00")
        self.assertEqual(rows["2026-01"]["collection_rate_pct"], 100.0)


class ReminderTests(unittest.TestCase):
    def test_reminder_languages(self):
        for language in ("en", "bn", "banglish"):
            message = reminder_message(
                language=language, name="Test", project="Demo", plot="P1",
                amount=100_000, due_date="2026-03-10", overdue=False,
                days=3)
            self.assertIn("Tk 1,00,000.00", message)

    def test_reminder_rejects_bad_language(self):
        with self.assertRaises(ValueError):
            reminder_message(language="fr", name="T", project="D", plot="P",
                             amount=1, due_date="2026-01-01", overdue=False,
                             days=1)

    def test_reminders_due_soon_and_overdue(self):
        tracker = make_tracker()
        tracker.record_payment("B1", 300_000, paid_on=date(2026, 2, 10))
        rows = tracker.reminders(as_of=date(2026, 3, 5), within_days=7,
                                 language="en")
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["overdue"])
        rows = tracker.reminders(as_of=date(2026, 3, 20), language="en")
        self.assertTrue(rows[0]["overdue"])

    def test_reminder_queue_channel(self):
        tracker = make_tracker()
        queue = tracker.reminder_queue(channel="sms",
                                       as_of=date(2026, 3, 5),
                                       within_days=90)
        self.assertEqual(queue[0]["channel"], "sms")
        with self.assertRaises(ValueError):
            tracker.reminder_queue(channel="email")


if __name__ == "__main__":
    unittest.main()
