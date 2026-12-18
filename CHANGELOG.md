# Changelog

All notable changes to this project are documented here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this project adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-18

### Added

- Payment-plan generation: total price, booking money, down payment,
  monthly installments with a pinned due day, and special installments
  (for example a handover payment); schedules sum to the price exactly.
- Payment recording with FIFO allocation — partial and advance payments.
- Late-fee calculation (configurable percent per started month, grace days).
- Customer statements, overdue aging buckets (1-30 / 31-60 / 61-90 / 90+),
  and collection summary by month with collection rate.
- Reminder messages in English, Bangla, and Banglish, plus an exportable
  WhatsApp/SMS reminder queue (sending stays with a human).
- Local web dashboard (standard-library HTTP server, navy/gold) with
  buyer list, aging/collection/forecast charts, and a JSON summary API.
- Printable HTML money receipts with amount-in-words (lakh/crore).
- Cheque tracking (pending / cleared / bounced), cancellation and refund
  calculation, and rescheduling of the remaining balance.
- Sales-agent commission on collected amounts, multi-project portfolio
  summary, 6-month collection forecast, and a documented defaulter
  risk score.
- CSV import/export for buyers and payments, JSON store with
  backup/restore, and an audit log of every mutation.
- CLI with `plan`, `pay`, `statement`, `aging`, `reminders`, `queue`,
  `collection`, `portfolio`, `forecast`, `risk`, `commission`, `cheque`,
  `refund`, `reschedule`, `receipt`, `dashboard`, `import`, `export`,
  `backup`, `restore`, `audit`, and `demo` subcommands.
