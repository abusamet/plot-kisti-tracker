<p align="center">
  <img src="assets/banner.svg" alt="plot-kisti-tracker banner" width="100%">
</p>

<h1 align="center">plot-kisti-tracker</h1>

<p align="center">
  <strong>Plot and flat installment (kisti) tracking for Bangladesh land developers and small teams — plans, payments, aging, reminders, receipts, and a local dashboard, in one zero-dependency Python package.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <a href="https://github.com/abusamet/plot-kisti-tracker/actions/workflows/ci.yml"><img src="https://github.com/abusamet/plot-kisti-tracker/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue.svg" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/dependencies-none-brightgreen.svg" alt="No dependencies">
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs welcome"></a>
</p>

## Why This Exists

A plot sold on installments lives or dies on follow-up. The booking money
is easy; the next twenty kistis are where small developers lose track —
who paid partially, whose cheque bounced, which buyers are 90+ days
behind, what next month's collection should look like, and what refund a
cancellation actually owes. Spreadsheets answer these questions until
they don't: one overwritten formula and the balances stop matching the
receipts.

`plot-kisti-tracker` keeps the whole book in one local JSON file with
exact `Decimal` money: generate the plan once, record each payment, and
every report — statement, aging, forecast, commission, risk — is derived
from the same allocations, so the numbers always agree with each other.
Reminder messages in English, Bangla, and Banglish are built **only**
from statement figures; the tool never invents an amount, a date, or a
discount, and sending always stays with a human.

## Key Features

- **Payment plans** — total price, booking money, down payment, N monthly
  installments pinned to a due day (clamped for short months), plus
  special installments such as a handover payment. Schedules sum to the
  price to the paisa; the last installment absorbs rounding.
- **Payment recording** — FIFO allocation across open dues; partial
  payments settle part of an installment, advance payments flow into
  future kistis, overpayment is kept as advance balance.
- **Late fees** — configurable percent per started month beyond a grace
  period, charged on the still-open amount.
- **Statements & aging** — per-buyer statement with status per
  installment, and portfolio overdue aging in 1-30 / 31-60 / 61-90 / 90+
  day buckets.
- **Collection summary** — expected vs collected by month, with
  collection rate.
- **Reminders** — due-soon and overdue messages in English, Bangla
  script, and Banglish, plus an exportable WhatsApp/SMS queue CSV.
- **Local web dashboard** — standard-library HTTP server (navy/gold):
  buyer list with risk badges, aging/collection/forecast charts,
  multi-project summary, `/api/summary` JSON, and receipt pages.
- **Printable receipts** — standalone HTML with allocation breakdown and
  amount-in-words in lakh/crore grouping.
- **Cheque tracking** — pending / cleared / bounced; clearing can record
  the payment in one step; bounces feed the risk score.
- **Refund & cancellation** — quote first (fee percent, forfeited
  booking, other deductions), apply only when approved.
- **Rescheduling** — spread the remaining balance over a fresh schedule
  while paid history stays intact and totals still match the price.
- **Commission** — per sales agent, earned on collected amounts, with
  full-sale commission alongside.
- **Portfolio & forecast** — multi-project sold/collected/overdue totals,
  and expected collections for the next 6 months (configurable).
- **Defaulter risk score** — documented 0-100 heuristic from overdue
  share, overdue age, missed installments, and bounced cheques.
- **CSV import/export** — buyers and payments in, buyers/payments/queue
  out, for moving between spreadsheets and the tracker.
- **Backup, restore, audit log** — timestamped store backups, validated
  restore, and an audit entry for every mutation.
- **Zero dependencies** — Python 3.11+ standard library only; your data
  is one JSON file you own.

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="plot-kisti-tracker architecture" width="100%">
</p>

`plan.py` generates schedules, `tracker.py` holds all business rules
(allocation, late fees, aging, cheques, refund, reschedule, commission,
portfolio, forecast, risk) over a plain JSON-serializable dict,
`store.py` persists it with backup/restore, and `cli.py`,
`dashboard.py`, `receipt.py`, and `csv_io.py` are thin surfaces over the
same core — so the dashboard, a receipt, and a statement can never
disagree. Money is `Decimal` everywhere and stored as strings in JSON.

## Quick Start

This package is **not on PyPI yet** — install it from GitHub:

```bash
pip install git+https://github.com/abusamet/plot-kisti-tracker.git
```

Or from a local clone:

```bash
git clone https://github.com/abusamet/plot-kisti-tracker.git
cd plot-kisti-tracker
pip install -e .
```

No install at all also works: `PYTHONPATH=src python -m plot_kisti_tracker --help`.

### See the fictional demo first

```bash
plot-kisti-tracker demo
PYTHONPATH=src python examples/demo.py
plot-kisti-tracker dashboard --demo        # http://127.0.0.1:8765/
```

Real output from `examples/demo.py` (dates are relative to today, so
figures shift as the demo ages):

```text
Fictional demo portfolio
  Green Valley Enclave: 2 buyer(s), sold Tk 42,00,000.00, collected Tk 9,70,000.00, overdue Tk 6,70,000.00
  Lakeview Residences: 1 buyer(s), sold Tk 65,00,000.00, collected Tk 17,00,000.00, overdue Tk 2,00,000.00

Aging buckets:
    1-30 days: Tk 3,90,000.00
   31-60 days: Tk 1,90,000.00
   61-90 days: Tk 1,90,000.00
     90+ days: Tk 1,00,000.00
```

### A real workflow

```bash
# 1. Preview, then create a buyer with a plan (store defaults to kisti.json)
plot-kisti-tracker plan --preview --id B001 --name "Rahim Uddin" \
  --total 2400000 --booking 100000 --down 300000 --installments 20 \
  --start 2026-04-10 --due-day 10 --booking-date 2026-01-10 \
  --down-date 2026-02-10 --special "Handover payment:200000:2027-12-01"

plot-kisti-tracker plan --id B001 --name "Rahim Uddin" --phone 01700000001 \
  --project "Green Valley Enclave" --plot "Plot A-12" \
  --total 2400000 --booking 100000 --down 300000 --installments 20 \
  --start 2026-04-10 --due-day 10 --booking-date 2026-01-10 \
  --down-date 2026-02-10 --special "Handover payment:200000:2027-12-01" \
  --agent "Sales Agent One" --commission-pct 2 --late-fee-pct 1 --grace-days 7

# 2. Record payments (partial and advance both allocate automatically)
plot-kisti-tracker pay --buyer B001 --amount 100000 --date 2026-01-10 --method bank
plot-kisti-tracker pay --buyer B001 --amount 300000 --date 2026-02-10 --method bank
plot-kisti-tracker receipt --payment P0001 --company "Your Company" --out receipt.html

# 3. Follow up
plot-kisti-tracker statement --buyer B001
plot-kisti-tracker aging
plot-kisti-tracker reminders --language banglish --within-days 7
plot-kisti-tracker queue --channel whatsapp --language banglish --out queue.csv
plot-kisti-tracker risk
```

The plan preview prints the exact schedule (real output, first rows):

```text
  1  2026-01-10  booking      Booking money                Tk 1,00,000.00
  2  2026-02-10  down_payment Down payment                 Tk 3,00,000.00
  3  2026-04-10  monthly      Monthly installment 1        Tk 90,000.00
  4  2026-05-10  monthly      Monthly installment 2        Tk 90,000.00
```

### Every command

| Command | What it does |
| --- | --- |
| `plan` | Create a buyer + payment plan (`--preview` to only print) |
| `pay` | Record a payment with automatic allocation |
| `statement` | Customer statement with per-installment status |
| `aging` | Overdue buckets 1-30 / 31-60 / 61-90 / 90+ |
| `reminders` | Due-soon/overdue messages (en / bn / banglish) |
| `queue` | Export the WhatsApp/SMS reminder queue as CSV |
| `collection` | Expected vs collected by month |
| `portfolio` | Multi-project sold/collected/overdue summary |
| `forecast` | Expected collections, next N months (default 6) |
| `risk` | Defaulter risk scores for all buyers or one |
| `commission` | Sales-agent commission on collected amounts |
| `cheque add/update/list` | Cheque tracking (pending/cleared/bounced) |
| `refund` | Cancellation/refund quote; `--apply` to cancel |
| `reschedule` | Spread the remaining balance over a new schedule |
| `receipt` | Printable HTML money receipt for a payment |
| `dashboard` | Local web dashboard (`--demo` for fictional data) |
| `import` / `export` | CSV buyers and payments |
| `backup` / `restore` | Timestamped store backup and validated restore |
| `audit` | Audit log of every mutation |
| `demo` | Fictional portfolio with all headline reports |

Every command accepts `--store PATH` (default `kisti.json`).

### Library use

```python
from datetime import date
from plot_kisti_tracker import Tracker, fmt_bdt

tracker = Tracker()
tracker.add_buyer("B001", "Rahim Uddin", project="Green Valley Enclave",
                  plot="Plot A-12", total_price=2_400_000,
                  booking_money=100_000, down_payment=300_000,
                  n_installments=20, start_date=date(2026, 4, 10),
                  due_day=10, late_fee_pct=1.0, grace_days=7)
tracker.record_payment("B001", 100_000, paid_on=date(2026, 1, 10),
                       method="bank")
statement = tracker.statement("B001")
print(fmt_bdt(statement["balance"]))   # Tk 23,00,000.00
print(tracker.aging()["buckets"])
print(tracker.forecast(months=6)["forecast"])
```

## Prompts

Ready-to-use agent prompts live in [`prompts/`](prompts/):

- [`prompts/system_agent.md`](prompts/system_agent.md) — a collections
  assistant that answers only from tracker figures and never invents an
  amount, discount, or promise.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — a
  weekly collection cycle: daily reminders, Monday overdue sweep,
  month-end portfolio/forecast/commission, and backup discipline.

## Honest Limitations

- **Single-file, single-team.** The JSON store suits one office working
  from one copy. There is no multi-user locking, sync, or access
  control; concurrent edits from two machines can overwrite each other.
- **The dashboard has no authentication** and binds to localhost by
  default. It is a local read-only view — do not expose it to the
  internet (see [SECURITY.md](SECURITY.md)).
- **It records money; it does not move it.** No bKash/Nagad/bank
  integration, no automatic WhatsApp/SMS sending — the queue is an
  export a human reviews and sends.
- **Late fees and risk scores are documented heuristics**, not legal or
  credit advice. Your deed/contract terms govern what you may charge.
- **No accounting export** (journal entries, VAT/tax reports) yet; CSV
  export is the bridge to your accountant's spreadsheet.

## Roadmap

- Per-project late-fee and reminder-template overrides
- Buyer statement as printable HTML/PDF alongside receipts
- Optional SQLite store backend for larger portfolios
- Accountant-friendly monthly journal CSV export
- Reminder templates with company letterhead fields

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Short version: standard library
only, `Decimal` money, fictional data in tests and issues, and run
`PYTHONPATH=src python -m unittest discover -s tests -v` before opening
a PR.

## License

[MIT](LICENSE) © 2026 Abu Samet Ibna Haque
