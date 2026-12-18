# SPDX-License-Identifier: MIT
"""CSV import/export for buyers, payments, and the reminder queue.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path

from .tracker import Tracker

BUYER_FIELDS = ["id", "name", "phone", "project", "plot", "total_price",
                "booking_money", "down_payment", "n_installments",
                "start_date", "due_day", "agent", "commission_pct",
                "late_fee_pct", "grace_days"]
PAYMENT_FIELDS = ["id", "buyer_id", "date", "amount", "method", "reference"]
QUEUE_FIELDS = ["channel", "language", "buyer_id", "name", "phone",
                "project", "plot", "amount", "due_date", "overdue",
                "message"]


def _read(source: str | Path) -> list[dict]:
    text = Path(source).read_text(encoding="utf-8-sig") \
        if Path(str(source)).exists() else str(source)
    return list(csv.DictReader(io.StringIO(text)))


def import_buyers(tracker: Tracker, source: str | Path) -> int:
    """Import buyers (with plans) from CSV; returns the count added."""
    count = 0
    for row in _read(source):
        tracker.add_buyer(
            row["id"].strip(), row["name"].strip(),
            phone=(row.get("phone") or "").strip(),
            project=(row.get("project") or "").strip(),
            plot=(row.get("plot") or "").strip(),
            total_price=row["total_price"],
            booking_money=row.get("booking_money") or 0,
            down_payment=row.get("down_payment") or 0,
            n_installments=int(row.get("n_installments") or 0),
            start_date=date.fromisoformat(row["start_date"].strip()),
            due_day=int(row["due_day"]) if row.get("due_day") else None,
            agent=(row.get("agent") or "").strip(),
            commission_pct=float(row.get("commission_pct") or 0),
            late_fee_pct=float(row.get("late_fee_pct") or 0),
            grace_days=int(row.get("grace_days") or 0))
        count += 1
    return count


def import_payments(tracker: Tracker, source: str | Path) -> int:
    count = 0
    for row in _read(source):
        tracker.record_payment(
            row["buyer_id"].strip(), row["amount"],
            paid_on=date.fromisoformat(row["date"].strip()),
            method=(row.get("method") or "cash").strip(),
            reference=(row.get("reference") or "").strip())
        count += 1
    return count


def _write(rows: list[dict], fields: list[str],
           target: str | Path | None) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    text = buffer.getvalue()
    if target:
        Path(target).write_text(text, encoding="utf-8")
    return text


def export_buyers(tracker: Tracker,
                  target: str | Path | None = None) -> str:
    rows = []
    for buyer in tracker.data["buyers"]:
        statement = tracker.statement(buyer["id"])
        rows.append({**buyer, "total_paid": statement["total_paid"],
                     "balance": statement["balance"]})
    fields = ["id", "name", "phone", "project", "plot", "status",
              "total_price", "total_paid", "balance", "agent"]
    return _write(rows, fields, target)


def export_payments(tracker: Tracker,
                    target: str | Path | None = None) -> str:
    return _write(tracker.data["payments"], PAYMENT_FIELDS, target)


def export_queue(queue: list[dict],
                 target: str | Path | None = None) -> str:
    return _write(queue, QUEUE_FIELDS, target)
