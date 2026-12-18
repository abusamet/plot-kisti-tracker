# SPDX-License-Identifier: MIT
"""Core tracker: buyers, payments, cheques, reports, and calculations.

All state is a plain JSON-serializable dict so it can live in a single
local file (see :mod:`plot_kisti_tracker.store`). Amounts are stored as
strings and handled as :class:`~decimal.Decimal` — never floats.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import copy
import math
from datetime import date, datetime, timezone
from decimal import Decimal

from .money import MoneyLike, money
from .plan import add_months, generate_plan
from .reminders import reminder_message

ZERO = Decimal("0.00")
BUCKETS = ("1-30", "31-60", "61-90", "90+")
CHEQUE_STATUSES = ("pending", "cleared", "bounced")


def empty_store() -> dict:
    return {"version": 1, "buyers": [], "payments": [], "cheques": [],
            "audit": []}


def _bucket(days_overdue: int) -> str:
    if days_overdue <= 30:
        return "1-30"
    if days_overdue <= 60:
        return "31-60"
    if days_overdue <= 90:
        return "61-90"
    return "90+"


class Tracker:
    """Installment tracker over an in-memory store dict."""

    def __init__(self, data: dict | None = None) -> None:
        self.data = data if data is not None else empty_store()
        for key in ("buyers", "payments", "cheques", "audit"):
            self.data.setdefault(key, [])

    # -- audit -----------------------------------------------------------
    def _audit(self, action: str, detail: str) -> None:
        self.data["audit"].append({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "action": action,
            "detail": detail,
        })

    def audit_log(self, limit: int | None = None) -> list[dict]:
        entries = list(self.data["audit"])
        return entries[-limit:] if limit else entries

    # -- buyers ----------------------------------------------------------
    def get_buyer(self, buyer_id: str) -> dict:
        for buyer in self.data["buyers"]:
            if buyer["id"] == buyer_id:
                return buyer
        raise KeyError(f"unknown buyer: {buyer_id}")

    def add_buyer(
        self,
        buyer_id: str,
        name: str,
        *,
        phone: str = "",
        project: str = "",
        plot: str = "",
        total_price: MoneyLike,
        booking_money: MoneyLike = 0,
        down_payment: MoneyLike = 0,
        n_installments: int = 0,
        start_date: date,
        due_day: int | None = None,
        booking_date: date | None = None,
        down_payment_date: date | None = None,
        special_installments: list[tuple[str, MoneyLike, date]] | None = None,
        agent: str = "",
        commission_pct: float = 0.0,
        late_fee_pct: float = 0.0,
        grace_days: int = 0,
    ) -> dict:
        if any(b["id"] == buyer_id for b in self.data["buyers"]):
            raise ValueError(f"duplicate buyer id: {buyer_id}")
        if late_fee_pct < 0 or commission_pct < 0 or grace_days < 0:
            raise ValueError("percentages and grace_days must be >= 0")
        plan = generate_plan(
            total_price, booking_money=booking_money,
            down_payment=down_payment, n_installments=n_installments,
            start_date=start_date, due_day=due_day,
            booking_date=booking_date, down_payment_date=down_payment_date,
            special_installments=special_installments)
        buyer = {
            "id": buyer_id, "name": name, "phone": phone,
            "project": project, "plot": plot,
            "total_price": str(money(total_price)),
            "agent": agent, "commission_pct": commission_pct,
            "late_fee_pct": late_fee_pct, "grace_days": grace_days,
            "status": "active",
            "installments": [item.to_dict() for item in plan],
        }
        self.data["buyers"].append(buyer)
        self._audit("add_buyer", f"{buyer_id} {name} total={buyer['total_price']}")
        return buyer

    # -- payments --------------------------------------------------------
    def _paid_by_seq(self, buyer_id: str) -> dict[int, Decimal]:
        paid: dict[int, Decimal] = {}
        for payment in self.data["payments"]:
            if payment["buyer_id"] != buyer_id:
                continue
            for alloc in payment["allocations"]:
                if alloc["seq"] is not None:
                    paid[alloc["seq"]] = paid.get(alloc["seq"], ZERO) + money(
                        alloc["amount"])
        return paid

    def total_paid(self, buyer_id: str) -> Decimal:
        return sum((money(p["amount"]) for p in self.data["payments"]
                    if p["buyer_id"] == buyer_id), ZERO)

    def record_payment(
        self,
        buyer_id: str,
        amount: MoneyLike,
        *,
        paid_on: date,
        method: str = "cash",
        reference: str = "",
    ) -> dict:
        """Record a payment, allocating FIFO to the earliest open dues.

        Partial payments settle part of an installment; overpayment flows
        into future installments (advance), and anything beyond the full
        price is kept as an ``advance`` allocation with ``seq=None``.
        """
        buyer = self.get_buyer(buyer_id)
        if buyer["status"] == "cancelled":
            raise ValueError(f"buyer {buyer_id} is cancelled")
        amount = money(amount)
        if amount <= 0:
            raise ValueError("payment amount must be positive")
        paid = self._paid_by_seq(buyer_id)
        remaining = amount
        allocations: list[dict] = []
        for inst in buyer["installments"]:
            if remaining <= 0:
                break
            open_amount = money(inst["amount"]) - paid.get(inst["seq"], ZERO)
            if open_amount <= 0:
                continue
            take = min(open_amount, remaining)
            allocations.append({"seq": inst["seq"], "kind": inst["kind"],
                                "amount": str(take)})
            remaining -= take
        if remaining > 0:
            allocations.append({"seq": None, "kind": "advance",
                                "amount": str(remaining)})
        payment = {
            "id": f"P{len(self.data['payments']) + 1:04d}",
            "buyer_id": buyer_id, "date": paid_on.isoformat(),
            "amount": str(amount), "method": method,
            "reference": reference, "allocations": allocations,
        }
        self.data["payments"].append(payment)
        self._audit("record_payment",
                    f"{payment['id']} {buyer_id} amount={amount} {method}")
        return payment

    # -- statement / late fees ------------------------------------------
    def late_fee(self, buyer: dict, inst: dict, open_amount: Decimal,
                 as_of: date) -> Decimal:
        """Late fee on an installment's open balance.

        ``late_fee_pct`` percent per started month beyond the grace
        period, charged on the still-open amount.
        """
        due = date.fromisoformat(inst["due_date"])
        overdue_days = (as_of - due).days - int(buyer["grace_days"])
        if overdue_days <= 0 or open_amount <= 0 or not buyer["late_fee_pct"]:
            return ZERO
        months = math.ceil(overdue_days / 30)
        return money(open_amount * Decimal(str(buyer["late_fee_pct"]))
                     / Decimal(100) * months)

    def statement(self, buyer_id: str, *, as_of: date | None = None) -> dict:
        as_of = as_of or date.today()
        buyer = self.get_buyer(buyer_id)
        paid = self._paid_by_seq(buyer_id)
        rows = []
        total_late = ZERO
        for inst in buyer["installments"]:
            amount = money(inst["amount"])
            settled = paid.get(inst["seq"], ZERO)
            open_amount = amount - settled
            fee = self.late_fee(buyer, inst, open_amount, as_of)
            total_late += fee
            due = date.fromisoformat(inst["due_date"])
            if open_amount <= 0:
                status = "paid"
            elif settled > 0:
                status = "partial"
            elif due < as_of:
                status = "overdue"
            else:
                status = "due"
            rows.append({**inst, "paid": str(settled),
                         "open": str(open_amount), "late_fee": str(fee),
                         "status": status,
                         "days_overdue": max(0, (as_of - due).days)
                         if open_amount > 0 else 0})
        total = money(buyer["total_price"])
        collected = self.total_paid(buyer_id)
        return {
            "buyer_id": buyer_id, "name": buyer["name"],
            "phone": buyer["phone"], "project": buyer["project"],
            "plot": buyer["plot"], "status": buyer["status"],
            "as_of": as_of.isoformat(), "total_price": str(total),
            "total_paid": str(collected),
            "balance": str(total - collected),
            "late_fees_due": str(total_late),
            "installments": rows,
            "payments": [p for p in self.data["payments"]
                         if p["buyer_id"] == buyer_id],
        }

    # -- aging / collections --------------------------------------------
    def aging(self, *, as_of: date | None = None) -> dict:
        """Overdue open balances in 1-30 / 31-60 / 61-90 / 90+ buckets."""
        as_of = as_of or date.today()
        totals = {bucket: ZERO for bucket in BUCKETS}
        counts = {bucket: 0 for bucket in BUCKETS}
        per_buyer: list[dict] = []
        current = ZERO
        for buyer in self.data["buyers"]:
            if buyer["status"] == "cancelled":
                continue
            paid = self._paid_by_seq(buyer["id"])
            buyer_buckets = {bucket: ZERO for bucket in BUCKETS}
            for inst in buyer["installments"]:
                open_amount = money(inst["amount"]) - paid.get(
                    inst["seq"], ZERO)
                if open_amount <= 0:
                    continue
                days = (as_of - date.fromisoformat(inst["due_date"])).days
                if days <= 0:
                    current += open_amount
                else:
                    bucket = _bucket(days)
                    totals[bucket] += open_amount
                    counts[bucket] += 1
                    buyer_buckets[bucket] += open_amount
            overdue = sum(buyer_buckets.values(), ZERO)
            if overdue > 0:
                per_buyer.append({
                    "buyer_id": buyer["id"], "name": buyer["name"],
                    "project": buyer["project"], "plot": buyer["plot"],
                    "buckets": {k: str(v) for k, v in buyer_buckets.items()},
                    "total_overdue": str(overdue),
                })
        per_buyer.sort(key=lambda r: money(r["total_overdue"]), reverse=True)
        return {
            "as_of": as_of.isoformat(),
            "buckets": {k: str(v) for k, v in totals.items()},
            "counts": counts,
            "total_overdue": str(sum(totals.values(), ZERO)),
            "not_yet_due": str(current),
            "buyers": per_buyer,
        }

    def collection_summary(self) -> list[dict]:
        """Expected (due) vs collected amounts grouped by month."""
        expected: dict[str, Decimal] = {}
        collected: dict[str, Decimal] = {}
        counts: dict[str, int] = {}
        for buyer in self.data["buyers"]:
            if buyer["status"] == "cancelled":
                continue
            for inst in buyer["installments"]:
                month = inst["due_date"][:7]
                expected[month] = expected.get(month, ZERO) + money(
                    inst["amount"])
        for payment in self.data["payments"]:
            month = payment["date"][:7]
            collected[month] = collected.get(month, ZERO) + money(
                payment["amount"])
            counts[month] = counts.get(month, 0) + 1
        rows = []
        for month in sorted(set(expected) | set(collected)):
            exp, col = expected.get(month, ZERO), collected.get(month, ZERO)
            rows.append({
                "month": month, "expected": str(exp),
                "collected": str(col), "payments": counts.get(month, 0),
                "collection_rate_pct": round(float(col / exp * 100), 1)
                if exp else None,
            })
        return rows

    # -- reminders -------------------------------------------------------
    def reminders(self, *, as_of: date | None = None, within_days: int = 7,
                  language: str = "en", contact: str = "") -> list[dict]:
        """Due-soon and overdue reminders, from statement figures only."""
        as_of = as_of or date.today()
        out: list[dict] = []
        for buyer in self.data["buyers"]:
            if buyer["status"] == "cancelled":
                continue
            paid = self._paid_by_seq(buyer["id"])
            for inst in buyer["installments"]:
                open_amount = money(inst["amount"]) - paid.get(
                    inst["seq"], ZERO)
                if open_amount <= 0:
                    continue
                due = date.fromisoformat(inst["due_date"])
                delta = (due - as_of).days
                if delta > within_days:
                    continue
                overdue = delta < 0
                out.append({
                    "buyer_id": buyer["id"], "name": buyer["name"],
                    "phone": buyer["phone"], "project": buyer["project"],
                    "plot": buyer["plot"], "seq": inst["seq"],
                    "amount": str(open_amount),
                    "due_date": inst["due_date"], "overdue": overdue,
                    "days": abs(delta),
                    "message": reminder_message(
                        language=language, name=buyer["name"],
                        project=buyer["project"], plot=buyer["plot"],
                        amount=open_amount, due_date=inst["due_date"],
                        overdue=overdue, days=abs(delta), contact=contact),
                })
                break  # earliest open installment per buyer only
        out.sort(key=lambda r: (not r["overdue"], r["due_date"]))
        return out

    def reminder_queue(self, *, channel: str = "whatsapp",
                       language: str = "banglish",
                       as_of: date | None = None,
                       within_days: int = 7) -> list[dict]:
        """Exportable WhatsApp/SMS queue; sending stays with the human."""
        if channel not in ("whatsapp", "sms"):
            raise ValueError("channel must be 'whatsapp' or 'sms'")
        return [{"channel": channel, "language": language, **row}
                for row in self.reminders(as_of=as_of,
                                          within_days=within_days,
                                          language=language)]

    # -- cheques ---------------------------------------------------------
    def add_cheque(self, buyer_id: str, cheque_no: str, *, bank: str = "",
                   amount: MoneyLike, due_date: date) -> dict:
        self.get_buyer(buyer_id)
        if any(c["cheque_no"] == cheque_no for c in self.data["cheques"]):
            raise ValueError(f"duplicate cheque number: {cheque_no}")
        cheque = {
            "id": f"C{len(self.data['cheques']) + 1:04d}",
            "buyer_id": buyer_id, "cheque_no": cheque_no, "bank": bank,
            "amount": str(money(amount)), "due_date": due_date.isoformat(),
            "status": "pending",
        }
        self.data["cheques"].append(cheque)
        self._audit("add_cheque", f"{cheque['id']} {buyer_id} {cheque_no}")
        return cheque

    def update_cheque(self, cheque_id: str, status: str, *,
                      record_payment: bool = False,
                      paid_on: date | None = None) -> dict:
        if status not in CHEQUE_STATUSES:
            raise ValueError(f"status must be one of {CHEQUE_STATUSES}")
        for cheque in self.data["cheques"]:
            if cheque["id"] == cheque_id:
                cheque["status"] = status
                self._audit("update_cheque", f"{cheque_id} -> {status}")
                if status == "cleared" and record_payment:
                    self.record_payment(
                        cheque["buyer_id"], cheque["amount"],
                        paid_on=paid_on or date.today(), method="cheque",
                        reference=cheque["cheque_no"])
                return cheque
        raise KeyError(f"unknown cheque: {cheque_id}")

    def cheques(self, status: str | None = None) -> list[dict]:
        return [c for c in self.data["cheques"]
                if status is None or c["status"] == status]

    # -- cancellation / refund ------------------------------------------
    def cancellation_quote(self, buyer_id: str, *,
                           fee_pct: float = 0.0,
                           forfeit_booking: bool = False,
                           other_deductions: MoneyLike = 0) -> dict:
        """Refund maths for a cancellation; does not change any state."""
        buyer = self.get_buyer(buyer_id)
        if fee_pct < 0:
            raise ValueError("fee_pct must be >= 0")
        paid = self.total_paid(buyer_id)
        fee = money(money(buyer["total_price"]) * Decimal(str(fee_pct)) / 100)
        booking = sum((money(i["amount"]) for i in buyer["installments"]
                       if i["kind"] == "booking"), ZERO)
        forfeited = booking if forfeit_booking else ZERO
        deductions = fee + forfeited + money(other_deductions)
        refund = max(ZERO, paid - deductions)
        return {
            "buyer_id": buyer_id, "total_price": buyer["total_price"],
            "total_paid": str(paid), "cancellation_fee": str(fee),
            "forfeited_booking": str(forfeited),
            "other_deductions": str(money(other_deductions)),
            "refund_due": str(refund),
            "shortfall": str(max(ZERO, deductions - paid)),
        }

    def cancel_buyer(self, buyer_id: str, **quote_kwargs: object) -> dict:
        quote = self.cancellation_quote(buyer_id, **quote_kwargs)  # type: ignore[arg-type]
        self.get_buyer(buyer_id)["status"] = "cancelled"
        self._audit("cancel_buyer",
                    f"{buyer_id} refund={quote['refund_due']}")
        return quote

    # -- reschedule ------------------------------------------------------
    def reschedule(self, buyer_id: str, *, n_installments: int,
                   start_date: date, due_day: int | None = None) -> dict:
        """Spread the remaining balance over a fresh monthly schedule.

        Fully/partially paid installments are kept (partial ones trimmed
        to the amount already paid); unpaid ones are replaced, so the
        schedule still totals the original price.
        """
        buyer = self.get_buyer(buyer_id)
        if buyer["status"] == "cancelled":
            raise ValueError(f"buyer {buyer_id} is cancelled")
        paid = self._paid_by_seq(buyer_id)
        remaining = money(buyer["total_price"]) - self.total_paid(buyer_id)
        if remaining <= 0:
            raise ValueError("nothing left to reschedule")
        kept = []
        for inst in buyer["installments"]:
            settled = paid.get(inst["seq"], ZERO)
            if settled > 0:
                kept.append({**inst, "amount": str(
                    min(settled, money(inst["amount"])))})
        new_plan = generate_plan(remaining, n_installments=n_installments,
                                 start_date=start_date, due_day=due_day)
        combined = kept + [
            {**item.to_dict(), "label": f"Rescheduled installment {i + 1}"}
            for i, item in enumerate(new_plan)]
        combined.sort(key=lambda i: i["due_date"])
        old_to_new: dict[int, int] = {}
        for seq, inst in enumerate(combined, start=1):
            if inst in kept:
                old_to_new[inst["seq"]] = seq
            inst["seq"] = seq
        for payment in self.data["payments"]:
            if payment["buyer_id"] != buyer_id:
                continue
            for alloc in payment["allocations"]:
                if alloc["seq"] in old_to_new:
                    alloc["seq"] = old_to_new[alloc["seq"]]
        buyer["installments"] = combined
        self._audit("reschedule",
                    f"{buyer_id} remaining={remaining} n={n_installments}")
        return self.statement(buyer_id)

    # -- commission / portfolio / forecast / risk -----------------------
    def commission(self, agent: str | None = None) -> list[dict]:
        """Per-agent commission on collected amounts."""
        rows: dict[str, dict] = {}
        for buyer in self.data["buyers"]:
            name = buyer["agent"] or "(unassigned)"
            if agent and name != agent:
                continue
            row = rows.setdefault(name, {
                "agent": name, "buyers": 0, "sold_value": ZERO,
                "collected": ZERO, "commission_earned": ZERO,
                "commission_on_full_sale": ZERO})
            collected = self.total_paid(buyer["id"])
            pct = Decimal(str(buyer["commission_pct"])) / 100
            row["buyers"] += 1
            row["sold_value"] += money(buyer["total_price"])
            row["collected"] += collected
            row["commission_earned"] += money(collected * pct)
            row["commission_on_full_sale"] += money(
                money(buyer["total_price"]) * pct)
        return [{k: (str(v) if isinstance(v, Decimal) else v)
                 for k, v in row.items()}
                for row in sorted(rows.values(), key=lambda r: r["agent"])]

    def portfolio(self) -> dict:
        """Multi-project summary: sold, collected, overdue, buyers."""
        projects: dict[str, dict] = {}
        aging = {r["buyer_id"]: money(r["total_overdue"])
                  for r in self.aging()["buyers"]}
        for buyer in self.data["buyers"]:
            name = buyer["project"] or "(no project)"
            row = projects.setdefault(name, {
                "project": name, "buyers": 0, "active": 0, "cancelled": 0,
                "sold_value": ZERO, "collected": ZERO, "outstanding": ZERO,
                "overdue": ZERO})
            row["buyers"] += 1
            row["active" if buyer["status"] == "active"
                else "cancelled"] += 1
            if buyer["status"] == "active":
                row["sold_value"] += money(buyer["total_price"])
                row["collected"] += self.total_paid(buyer["id"])
                row["outstanding"] += (money(buyer["total_price"])
                                       - self.total_paid(buyer["id"]))
                row["overdue"] += aging.get(buyer["id"], ZERO)
        rows = [{k: (str(v) if isinstance(v, Decimal) else v)
                 for k, v in row.items()}
                for row in sorted(projects.values(),
                                  key=lambda r: r["project"])]
        totals = {
            key: str(sum((money(r[key]) for r in rows), ZERO))
            for key in ("sold_value", "collected", "outstanding", "overdue")}
        totals["buyers"] = sum(r["buyers"] for r in rows)
        totals["projects"] = len(rows)
        return {"projects": rows, "totals": totals}

    def forecast(self, *, as_of: date | None = None,
                 months: int = 6) -> dict:
        """Expected collections per month for the next ``months`` months."""
        as_of = as_of or date.today()
        if months < 1:
            raise ValueError("months must be >= 1")
        keys = [add_months(date(as_of.year, as_of.month, 1), i).strftime(
            "%Y-%m") for i in range(months)]
        buckets = {key: ZERO for key in keys}
        overdue = ZERO
        beyond = ZERO
        for buyer in self.data["buyers"]:
            if buyer["status"] == "cancelled":
                continue
            paid = self._paid_by_seq(buyer["id"])
            for inst in buyer["installments"]:
                open_amount = money(inst["amount"]) - paid.get(
                    inst["seq"], ZERO)
                if open_amount <= 0:
                    continue
                month = inst["due_date"][:7]
                if inst["due_date"] < as_of.isoformat() and month < keys[0]:
                    overdue += open_amount
                elif month in buckets:
                    buckets[month] += open_amount
                elif month < keys[0]:
                    overdue += open_amount
                else:
                    beyond += open_amount
        return {
            "as_of": as_of.isoformat(), "months": months,
            "overdue_already": str(overdue),
            "forecast": [{"month": k, "expected": str(v)}
                         for k, v in buckets.items()],
            "beyond_horizon": str(beyond),
            "total_in_horizon": str(sum(buckets.values(), ZERO)),
        }

    def risk_score(self, buyer_id: str, *,
                   as_of: date | None = None) -> dict:
        """Defaulter risk 0-100 from overdue depth, misses, and bounces.

        Deterministic heuristic (documented, not a credit score):
        overdue share of price up to 40 pts, oldest overdue age up to
        30 pts, missed installments 5 pts each up to 20, bounced
        cheques 10 pts each up to 10.
        """
        as_of = as_of or date.today()
        buyer = self.get_buyer(buyer_id)
        statement = self.statement(buyer_id, as_of=as_of)
        overdue_rows = [r for r in statement["installments"]
                        if r["status"] in ("overdue", "partial")
                        and r["days_overdue"] > 0]
        overdue_amount = sum((money(r["open"]) for r in overdue_rows), ZERO)
        total = money(buyer["total_price"])
        share_pts = float(overdue_amount / total * 40) if total else 0.0
        oldest = max((r["days_overdue"] for r in overdue_rows), default=0)
        age_pts = min(30.0, oldest / 90 * 30)
        missed_pts = min(20.0, len(overdue_rows) * 5.0)
        bounced = sum(1 for c in self.data["cheques"]
                      if c["buyer_id"] == buyer_id
                      and c["status"] == "bounced")
        bounce_pts = min(10.0, bounced * 10.0)
        score = round(min(100.0, share_pts + age_pts + missed_pts
                          + bounce_pts))
        level = ("low" if score < 25 else "medium" if score < 50
                 else "high" if score < 75 else "critical")
        return {
            "buyer_id": buyer_id, "name": buyer["name"], "score": score,
            "level": level, "overdue_amount": str(overdue_amount),
            "oldest_overdue_days": oldest,
            "missed_installments": len(overdue_rows),
            "bounced_cheques": bounced,
            "factors": {
                "overdue_share": round(share_pts, 1),
                "overdue_age": round(age_pts, 1),
                "missed": missed_pts, "bounced_cheques": bounce_pts,
            },
        }

    def risk_report(self, *, as_of: date | None = None) -> list[dict]:
        rows = [self.risk_score(b["id"], as_of=as_of)
                for b in self.data["buyers"] if b["status"] == "active"]
        return sorted(rows, key=lambda r: r["score"], reverse=True)

    def snapshot(self) -> dict:
        return copy.deepcopy(self.data)
