# Contributing

Thanks for your interest in `plot-kisti-tracker`.

## Ground rules

- **Standard library only.** No new runtime dependencies; Python 3.11+.
- **Decimal money.** Amounts are `Decimal` end to end — never floats.
- **Never invent figures.** Reminders, receipts, and reports may only use
  numbers from the store.
- **Fictional data only** in tests, examples, and issues. Never commit a
  real buyer name, phone number, or `kisti.json` store.

## Development

```bash
git clone https://github.com/abusamet/plot-kisti-tracker.git
cd plot-kisti-tracker
PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src tests examples
```

Add tests for every behaviour change. Keep the CLI a thin wrapper over
`Tracker` so library and CLI never diverge.

## Pull requests

- One focused change per PR, with tests.
- Update `CHANGELOG.md` under an "Unreleased" heading.
- New Python files carry the `# SPDX-License-Identifier: MIT` header.
