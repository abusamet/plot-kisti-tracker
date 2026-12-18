# SPDX-License-Identifier: MIT
"""Fictional demo data — invented people, projects, and amounts only.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

from datetime import date, timedelta

from .tracker import Tracker


def build_demo(today: date | None = None) -> Tracker:
    """A small fictional portfolio relative to *today* (for live demos)."""
    today = today or date.today()
    tracker = Tracker()
    tracker.add_buyer(
        "B001", "Rahim Uddin", phone="01700000001",
        project="Green Valley Enclave", plot="Plot A-12",
        total_price=2_400_000, booking_money=100_000,
        down_payment=300_000, n_installments=20,
        start_date=today - timedelta(days=150), due_day=10,
        booking_date=today - timedelta(days=210),
        down_payment_date=today - timedelta(days=180),
        special_installments=[("Handover payment", 200_000,
                               today + timedelta(days=420))],
        agent="Sales Agent One", commission_pct=2.0,
        late_fee_pct=1.0, grace_days=7)
    tracker.add_buyer(
        "B002", "Fatema Begum", phone="01800000002",
        project="Green Valley Enclave", plot="Plot B-03",
        total_price=1_800_000, booking_money=100_000,
        down_payment=200_000, n_installments=15,
        start_date=today - timedelta(days=100), due_day=5,
        booking_date=today - timedelta(days=160),
        down_payment_date=today - timedelta(days=130),
        agent="Sales Agent One", commission_pct=2.0,
        late_fee_pct=1.0, grace_days=7)
    tracker.add_buyer(
        "B003", "Karim Chowdhury", phone="01900000003",
        project="Lakeview Residences", plot="Flat 7B",
        total_price=6_500_000, booking_money=500_000,
        down_payment=1_000_000, n_installments=25,
        start_date=today - timedelta(days=40), due_day=15,
        booking_date=today - timedelta(days=100),
        down_payment_date=today - timedelta(days=70),
        agent="Sales Agent Two", commission_pct=1.5,
        late_fee_pct=0.5, grace_days=10)
    # B001: booking + down + four monthlies, one partial.
    tracker.record_payment("B001", 100_000,
                           paid_on=today - timedelta(days=210),
                           method="bank", reference="DEMO-1")
    tracker.record_payment("B001", 300_000,
                           paid_on=today - timedelta(days=180),
                           method="bank", reference="DEMO-2")
    tracker.record_payment("B001", 270_000,
                           paid_on=today - timedelta(days=60),
                           method="bkash", reference="DEMO-3")
    # B002: booking + down only — monthlies are overdue.
    tracker.record_payment("B002", 300_000,
                           paid_on=today - timedelta(days=130),
                           method="cash", reference="DEMO-4")
    # B003: booking + down + one monthly in advance.
    tracker.record_payment("B003", 1_700_000,
                           paid_on=today - timedelta(days=70),
                           method="bank", reference="DEMO-5")
    tracker.add_cheque("B002", "DEMO-CHQ-001", bank="Demo Bank",
                       amount=100_000, due_date=today - timedelta(days=20))
    tracker.update_cheque("C0001", "bounced")
    tracker.add_cheque("B001", "DEMO-CHQ-002", bank="Demo Bank",
                       amount=90_000, due_date=today + timedelta(days=12))
    return tracker
