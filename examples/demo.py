# SPDX-License-Identifier: MIT
"""Runnable demo with fictional data.

Run from the repo root:  PYTHONPATH=src python examples/demo.py

Author: Abu Samet Ibna Haque
"""

from plot_kisti_tracker import fmt_bdt
from plot_kisti_tracker.demo_data import build_demo


def main() -> None:
    tracker = build_demo()
    portfolio = tracker.portfolio()
    print("Fictional demo portfolio")
    for row in portfolio["projects"]:
        print(f"  {row['project']}: {row['buyers']} buyer(s), "
              f"sold {fmt_bdt(row['sold_value'])}, "
              f"collected {fmt_bdt(row['collected'])}, "
              f"overdue {fmt_bdt(row['overdue'])}")
    print("\nAging buckets:")
    for bucket, amount in tracker.aging()["buckets"].items():
        print(f"  {bucket:>6} days: {fmt_bdt(amount)}")
    print("\nForecast (next 6 months):")
    for row in tracker.forecast(months=6)["forecast"]:
        print(f"  {row['month']}: {fmt_bdt(row['expected'])}")
    print("\nRisk report:")
    for row in tracker.risk_report():
        print(f"  {row['name']}: {row['score']} ({row['level']})")
    print("\nReminders (Banglish):")
    for row in tracker.reminders(language="banglish"):
        print(f"  [{row['buyer_id']}] {row['message']}")


if __name__ == "__main__":
    main()
