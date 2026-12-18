# Automation Workflow — Weekly Collection Cycle

A practical weekly rhythm for a small team. Every step is a CLI command;
sending messages and recording money always stay with a human.

## Daily (5 minutes)

```bash
plot-kisti-tracker reminders --language banglish --within-days 3
plot-kisti-tracker cheque list --status pending
```

Send due-soon reminders, and check which cheques should clear today.

## Monday — overdue sweep

```bash
plot-kisti-tracker aging
plot-kisti-tracker risk
plot-kisti-tracker queue --channel whatsapp --language banglish --out queue.csv
```

Work the `90+` bucket and `critical` risk buyers first. The queue CSV is
reviewed by a person before anything is sent.

## On every payment

```bash
plot-kisti-tracker pay --buyer B001 --amount 90000 --method bkash --reference TXN123
plot-kisti-tracker receipt --payment P0007 --company "Your Company" --out receipt.html
```

Print or PDF the receipt and give it to the buyer.

## Month end

```bash
plot-kisti-tracker collection
plot-kisti-tracker portfolio
plot-kisti-tracker forecast --months 6
plot-kisti-tracker commission
plot-kisti-tracker backup
```

Review collection rate per month, next-half-year forecast, and agent
commission earned on collected amounts. Back up the store off-machine.

## Guardrails

- Never edit `kisti.json` by hand; use the CLI so the audit log stays true.
- A bounced cheque is updated the same day (`cheque update --status bounced`)
  so risk scores and aging stay honest.
- Reschedules and cancellations are quoted first (`refund` without
  `--apply`), approved by management, then applied.
