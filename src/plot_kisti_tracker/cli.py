# SPDX-License-Identifier: MIT
"""Command-line interface for plot-kisti-tracker.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .csv_io import (export_buyers, export_payments, export_queue,
                     import_buyers, import_payments)
from .dashboard import serve
from .demo_data import build_demo
from .money import fmt_bdt
from .plan import generate_plan
from .receipt import render_receipt
from .store import backup_store, load_store, restore_store, save_store


def _date(text: str) -> date:
    return date.fromisoformat(text)


def _special(text: str) -> tuple[str, str, date]:
    # Format: label:amount:YYYY-MM-DD
    label, amount, due = text.rsplit(":", 2)
    return label, amount, date.fromisoformat(due)


def _print_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="plot-kisti-tracker",
        description="Bangladesh plot/flat installment (kisti) tracker.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", default="kisti.json",
                        help="JSON store path (default: kisti.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("plan", parents=[common],
                       help="create a buyer with a payment plan")
    p.add_argument("--id", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--phone", default="")
    p.add_argument("--project", default="")
    p.add_argument("--plot", default="")
    p.add_argument("--total", required=True)
    p.add_argument("--booking", default="0")
    p.add_argument("--down", default="0")
    p.add_argument("--installments", type=int, default=0)
    p.add_argument("--start", type=_date, required=True,
                   help="first monthly installment date (YYYY-MM-DD)")
    p.add_argument("--due-day", type=int)
    p.add_argument("--booking-date", type=_date)
    p.add_argument("--down-date", type=_date)
    p.add_argument("--special", action="append", type=_special, default=[],
                   metavar="LABEL:AMOUNT:YYYY-MM-DD")
    p.add_argument("--agent", default="")
    p.add_argument("--commission-pct", type=float, default=0.0)
    p.add_argument("--late-fee-pct", type=float, default=0.0)
    p.add_argument("--grace-days", type=int, default=0)
    p.add_argument("--preview", action="store_true",
                   help="print the plan without saving")

    p = sub.add_parser("pay", parents=[common], help="record a payment")
    p.add_argument("--buyer", required=True)
    p.add_argument("--amount", required=True)
    p.add_argument("--date", type=_date, default=date.today())
    p.add_argument("--method", default="cash")
    p.add_argument("--reference", default="")

    p = sub.add_parser("statement", parents=[common],
                       help="customer statement")
    p.add_argument("--buyer", required=True)
    p.add_argument("--as-of", type=_date)

    p = sub.add_parser("aging", parents=[common], help="overdue aging")
    p.add_argument("--as-of", type=_date)

    p = sub.add_parser("reminders", parents=[common],
                       help="due-soon/overdue reminder messages")
    p.add_argument("--language", choices=["en", "bn", "banglish"],
                   default="banglish")
    p.add_argument("--within-days", type=int, default=7)
    p.add_argument("--as-of", type=_date)
    p.add_argument("--contact", default="")

    p = sub.add_parser("queue", parents=[common],
                       help="export WhatsApp/SMS reminder queue as CSV")
    p.add_argument("--channel", choices=["whatsapp", "sms"],
                   default="whatsapp")
    p.add_argument("--language", choices=["en", "bn", "banglish"],
                   default="banglish")
    p.add_argument("--within-days", type=int, default=7)
    p.add_argument("--as-of", type=_date)
    p.add_argument("--out")

    sub.add_parser("collection", parents=[common],
                   help="collection summary by month")
    sub.add_parser("portfolio", parents=[common],
                   help="multi-project portfolio summary")

    p = sub.add_parser("forecast", parents=[common],
                       help="forecast collections")
    p.add_argument("--months", type=int, default=6)
    p.add_argument("--as-of", type=_date)

    p = sub.add_parser("risk", parents=[common],
                       help="defaulter risk scores")
    p.add_argument("--buyer")
    p.add_argument("--as-of", type=_date)

    p = sub.add_parser("commission", parents=[common],
                       help="sales-agent commission")
    p.add_argument("--agent")

    p = sub.add_parser("cheque", parents=[common], help="cheque tracking")
    cheque_sub = p.add_subparsers(dest="cheque_command", required=True)
    c = cheque_sub.add_parser("add", parents=[common])
    c.add_argument("--buyer", required=True)
    c.add_argument("--number", required=True)
    c.add_argument("--bank", default="")
    c.add_argument("--amount", required=True)
    c.add_argument("--due", type=_date, required=True)
    c = cheque_sub.add_parser("update", parents=[common])
    c.add_argument("--id", required=True)
    c.add_argument("--status", required=True,
                   choices=["pending", "cleared", "bounced"])
    c.add_argument("--record-payment", action="store_true")
    c.add_argument("--date", type=_date)
    c = cheque_sub.add_parser("list", parents=[common])
    c.add_argument("--status", choices=["pending", "cleared", "bounced"])

    p = sub.add_parser("refund", parents=[common],
                       help="cancellation/refund calculation")
    p.add_argument("--buyer", required=True)
    p.add_argument("--fee-pct", type=float, default=0.0)
    p.add_argument("--forfeit-booking", action="store_true")
    p.add_argument("--other-deductions", default="0")
    p.add_argument("--apply", action="store_true",
                   help="actually cancel the buyer (default: quote only)")

    p = sub.add_parser("reschedule", parents=[common],
                       help="reschedule the remaining balance")
    p.add_argument("--buyer", required=True)
    p.add_argument("--installments", type=int, required=True)
    p.add_argument("--start", type=_date, required=True)
    p.add_argument("--due-day", type=int)

    p = sub.add_parser("receipt", parents=[common],
                       help="printable HTML receipt for a payment")
    p.add_argument("--payment", required=True)
    p.add_argument("--company", default="Your Company")
    p.add_argument("--out", help="write HTML here (default: stdout)")

    p = sub.add_parser("dashboard", parents=[common],
                       help="local web dashboard (stdlib HTTP server)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--demo", action="store_true",
                   help="serve fictional demo data instead of the store")

    p = sub.add_parser("import", parents=[common], help="CSV import")
    p.add_argument("--buyers")
    p.add_argument("--payments")

    p = sub.add_parser("export", parents=[common], help="CSV export")
    p.add_argument("--buyers", help="output path, or - for stdout")
    p.add_argument("--payments", help="output path, or - for stdout")

    p = sub.add_parser("backup", parents=[common], help="back up the store")
    p.add_argument("--dir")

    p = sub.add_parser("restore", parents=[common],
                       help="restore the store from a backup")
    p.add_argument("--from", dest="source", required=True)

    p = sub.add_parser("audit", parents=[common], help="show the audit log")
    p.add_argument("--limit", type=int)

    p = sub.add_parser("demo", parents=[common],
                       help="fictional demo portfolio and reports")
    p.add_argument("--save", action="store_true",
                   help="also write the demo store to --store")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (KeyError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace) -> int:
    command = args.command
    if command == "demo":
        tracker = build_demo()
        if args.save:
            save_store(tracker, args.store)
        print("Fictional demo portfolio (invented people and amounts):")
        _print_json({
            "portfolio": tracker.portfolio(),
            "aging": tracker.aging(),
            "forecast": tracker.forecast(months=6),
            "risk": tracker.risk_report(),
            "reminders": tracker.reminders(language="banglish"),
        })
        return 0
    if command == "dashboard" and args.demo:
        serve(build_demo(), args.host, args.port)
        return 0
    if command == "restore":
        restore_store(args.source, args.store)
        print(f"Restored {args.store} from {args.source}")
        return 0
    if command == "backup":
        print(f"Backup written: {backup_store(args.store, args.dir)}")
        return 0

    tracker = load_store(args.store)
    mutating = command in {"plan", "pay", "cheque", "reschedule", "import"} \
        or (command == "refund" and args.apply)

    if command == "plan":
        if args.preview:
            plan = generate_plan(
                args.total, booking_money=args.booking,
                down_payment=args.down, n_installments=args.installments,
                start_date=args.start, due_day=args.due_day,
                booking_date=args.booking_date,
                down_payment_date=args.down_date,
                special_installments=args.special)
            for item in plan:
                print(f"{item.seq:>3}  {item.due_date}  {item.kind:<12} "
                      f"{item.label:<28} {fmt_bdt(item.amount)}")
            return 0
        buyer = tracker.add_buyer(
            args.id, args.name, phone=args.phone, project=args.project,
            plot=args.plot, total_price=args.total,
            booking_money=args.booking, down_payment=args.down,
            n_installments=args.installments, start_date=args.start,
            due_day=args.due_day, booking_date=args.booking_date,
            down_payment_date=args.down_date,
            special_installments=args.special, agent=args.agent,
            commission_pct=args.commission_pct,
            late_fee_pct=args.late_fee_pct, grace_days=args.grace_days)
        _print_json(buyer)
    elif command == "pay":
        _print_json(tracker.record_payment(
            args.buyer, args.amount, paid_on=args.date,
            method=args.method, reference=args.reference))
    elif command == "statement":
        _print_json(tracker.statement(args.buyer, as_of=args.as_of))
    elif command == "aging":
        _print_json(tracker.aging(as_of=args.as_of))
    elif command == "reminders":
        for row in tracker.reminders(as_of=args.as_of,
                                     within_days=args.within_days,
                                     language=args.language,
                                     contact=args.contact):
            print(f"[{row['buyer_id']}] {row['phone']}  {row['message']}")
    elif command == "queue":
        queue = tracker.reminder_queue(channel=args.channel,
                                       language=args.language,
                                       as_of=args.as_of,
                                       within_days=args.within_days)
        text = export_queue(queue, args.out)
        print(text if not args.out else
              f"Wrote {len(queue)} reminder(s) to {args.out}")
    elif command == "collection":
        _print_json(tracker.collection_summary())
    elif command == "portfolio":
        _print_json(tracker.portfolio())
    elif command == "forecast":
        _print_json(tracker.forecast(as_of=args.as_of, months=args.months))
    elif command == "risk":
        _print_json(tracker.risk_score(args.buyer, as_of=args.as_of)
                    if args.buyer else tracker.risk_report(as_of=args.as_of))
    elif command == "commission":
        _print_json(tracker.commission(args.agent))
    elif command == "cheque":
        if args.cheque_command == "add":
            _print_json(tracker.add_cheque(
                args.buyer, args.number, bank=args.bank,
                amount=args.amount, due_date=args.due))
        elif args.cheque_command == "update":
            _print_json(tracker.update_cheque(
                args.id, args.status,
                record_payment=args.record_payment, paid_on=args.date))
        else:
            _print_json(tracker.cheques(args.status))
            mutating = False
    elif command == "refund":
        kwargs = {"fee_pct": args.fee_pct,
                  "forfeit_booking": args.forfeit_booking,
                  "other_deductions": args.other_deductions}
        _print_json(tracker.cancel_buyer(args.buyer, **kwargs)
                    if args.apply
                    else tracker.cancellation_quote(args.buyer, **kwargs))
    elif command == "reschedule":
        _print_json(tracker.reschedule(
            args.buyer, n_installments=args.installments,
            start_date=args.start, due_day=args.due_day))
    elif command == "receipt":
        page = render_receipt(tracker, args.payment, company=args.company)
        if args.out:
            Path(args.out).write_text(page, encoding="utf-8")
            print(f"Receipt written: {args.out}")
        else:
            print(page)
    elif command == "dashboard":
        serve(tracker, args.host, args.port)
    elif command == "import":
        if not args.buyers and not args.payments:
            print("error: pass --buyers and/or --payments", file=sys.stderr)
            return 1
        if args.buyers:
            print(f"Imported {import_buyers(tracker, args.buyers)} buyer(s)")
        if args.payments:
            print(f"Imported {import_payments(tracker, args.payments)} "
                  "payment(s)")
    elif command == "export":
        if args.buyers:
            text = export_buyers(
                tracker, None if args.buyers == "-" else args.buyers)
            if args.buyers == "-":
                print(text, end="")
        if args.payments:
            text = export_payments(
                tracker, None if args.payments == "-" else args.payments)
            if args.payments == "-":
                print(text, end="")
        if not args.buyers and not args.payments:
            print("error: pass --buyers and/or --payments", file=sys.stderr)
            return 1
    elif command == "audit":
        _print_json(tracker.audit_log(args.limit))
    else:  # pragma: no cover - argparse restricts commands
        return 1

    if mutating:
        save_store(tracker, args.store)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
