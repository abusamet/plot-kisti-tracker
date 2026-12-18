# SPDX-License-Identifier: MIT
"""Payment-plan generation for plot/flat installment (kisti) sales.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal

from .money import MoneyLike, money


@dataclass(frozen=True)
class Installment:
    """One scheduled amount in a payment plan."""

    seq: int
    kind: str  # booking | down_payment | monthly | special
    label: str
    due_date: str  # ISO date
    amount: str  # Decimal as string, exact in JSON

    def to_dict(self) -> dict:
        return asdict(self)


def add_months(day: date, months: int, due_day: int | None = None) -> date:
    """Return *day* shifted by *months*, clamping to the month's last day."""
    total = (day.year * 12 + day.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    last = calendar.monthrange(year, month)[1]
    wanted = due_day if due_day is not None else day.day
    return date(year, month, min(wanted, last))


def generate_plan(
    total_price: MoneyLike,
    *,
    booking_money: MoneyLike = 0,
    down_payment: MoneyLike = 0,
    n_installments: int = 0,
    start_date: date,
    due_day: int | None = None,
    booking_date: date | None = None,
    down_payment_date: date | None = None,
    special_installments: list[tuple[str, MoneyLike, date]] | None = None,
) -> list[Installment]:
    """Build a schedule whose amounts sum exactly to ``total_price``.

    ``start_date`` is the first monthly installment's month; ``due_day``
    (1-31) pins the day of month, clamped for short months. Booking and
    down-payment entries default to ``start_date`` unless dated explicitly.
    Special installments are ``(label, amount, due_date)`` triples (for
    example a handover payment). The final monthly installment absorbs
    rounding so the schedule always totals the price to the paisa.
    """
    total = money(total_price)
    booking = money(booking_money)
    down = money(down_payment)
    specials = [
        (label, money(amount), due)
        for label, amount, due in (special_installments or [])
    ]
    if total <= 0:
        raise ValueError("total_price must be positive")
    if booking < 0 or down < 0 or any(a <= 0 for _, a, _ in specials):
        raise ValueError("booking/down must be >= 0 and specials > 0")
    if n_installments < 0:
        raise ValueError("n_installments must be >= 0")
    if due_day is not None and not 1 <= due_day <= 31:
        raise ValueError("due_day must be between 1 and 31")
    fixed = booking + down + sum((a for _, a, _ in specials), Decimal("0"))
    remaining = total - fixed
    if remaining < 0:
        raise ValueError("booking + down + specials exceed total_price")
    if remaining > 0 and n_installments == 0:
        raise ValueError("remaining balance needs at least one installment")
    if remaining == 0 and n_installments > 0:
        raise ValueError("nothing left for monthly installments")

    plan: list[Installment] = []
    seq = 0
    if booking > 0:
        seq += 1
        plan.append(Installment(seq, "booking", "Booking money",
                                (booking_date or start_date).isoformat(),
                                str(booking)))
    if down > 0:
        seq += 1
        plan.append(Installment(seq, "down_payment", "Down payment",
                                (down_payment_date or start_date).isoformat(),
                                str(down)))
    if n_installments:
        base = money(remaining / n_installments)
        for i in range(n_installments):
            amount = base if i < n_installments - 1 else money(
                remaining - base * (n_installments - 1))
            seq += 1
            plan.append(Installment(
                seq, "monthly", f"Monthly installment {i + 1}",
                add_months(start_date, i, due_day).isoformat(), str(amount)))
    for label, amount, due in specials:
        seq += 1
        plan.append(Installment(seq, "special", label, due.isoformat(),
                                str(amount)))
    plan.sort(key=lambda item: (item.due_date, item.seq))
    # Renumber in due order so allocation is simply sequential.
    return [
        Installment(i + 1, item.kind, item.label, item.due_date, item.amount)
        for i, item in enumerate(plan)
    ]
