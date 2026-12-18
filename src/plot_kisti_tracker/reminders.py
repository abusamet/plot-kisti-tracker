# SPDX-License-Identifier: MIT
"""Reminder message templates in English, Bangla, and Banglish.

Messages are built only from figures supplied by the caller (taken from a
statement). Nothing here invents an amount, date, or discount.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

from .money import MoneyLike, fmt_bdt

LANGUAGES = ("en", "bn", "banglish")


def reminder_message(
    *,
    language: str,
    name: str,
    project: str,
    plot: str,
    amount: MoneyLike,
    due_date: str,
    overdue: bool,
    days: int,
    contact: str = "",
) -> str:
    """Render one due-soon or overdue reminder in the chosen language."""
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {LANGUAGES}")
    amount_text = fmt_bdt(amount)
    suffix = f" {contact}" if contact else ""
    if language == "en":
        when = (f"was due on {due_date} ({days} day(s) overdue)"
                if overdue else f"is due on {due_date} (in {days} day(s))")
        return (f"Dear {name}, your installment of {amount_text} for "
                f"{project} ({plot}) {when}. Please arrange payment. "
                f"Thank you.{suffix}").strip()
    if language == "bn":
        when = (f"{due_date} তারিখে দেওয়ার কথা ছিল ({days} দিন অতিবাহিত)"
                if overdue else f"{due_date} তারিখে দিতে হবে ({days} দিন বাকি)")
        return (f"প্রিয় {name}, {project} ({plot})-এর {amount_text} কিস্তি "
                f"{when}। অনুগ্রহ করে পরিশোধের ব্যবস্থা করুন। ধন্যবাদ।{suffix}").strip()
    when = (f"{due_date} tarikhe dewar kotha chilo ({days} din overdue)"
            if overdue else f"{due_date} tarikhe dite hobe ({days} din baki)")
    return (f"Priyo {name}, {project} ({plot})-er {amount_text} kisti "
            f"{when}. Onugroho kore porishodher bebostha korun. "
            f"Dhonnobad.{suffix}").strip()
