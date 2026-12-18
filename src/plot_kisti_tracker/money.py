# SPDX-License-Identifier: MIT
"""Money helpers: Decimal amounts, BDT formatting, amount-in-words.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MoneyLike = Decimal | int | float | str

_CENT = Decimal("0.01")


def money(value: MoneyLike) -> Decimal:
    """Convert *value* to a Decimal quantized to paisa (2 dp)."""
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"invalid amount: {value!r}") from exc
    return amount.quantize(_CENT, rounding=ROUND_HALF_UP)


def fmt_bdt(value: MoneyLike) -> str:
    """Format as ``Tk 1,23,456.00`` using South-Asian digit grouping."""
    amount = money(value)
    sign = "-" if amount < 0 else ""
    whole, _, frac = f"{abs(amount):.2f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts: list[str] = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join([*parts, tail])
    return f"{sign}Tk {whole}.{frac}"


_ONES = [
    "", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
         "eighty", "ninety"]


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f" {_ONES[ones]}" if ones else "")


def _three_digits(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(f"{_ONES[hundreds]} hundred")
    if rest:
        parts.append(_two_digits(rest))
    return " ".join(parts)


def amount_in_words(value: MoneyLike) -> str:
    """English amount in words using lakh/crore grouping, for receipts."""
    amount = money(value)
    if amount < 0:
        raise ValueError("amount_in_words does not accept negative amounts")
    taka = int(amount)
    paisa = int((amount - taka) * 100)
    if taka == 0:
        words = "zero"
    else:
        crore, rest = divmod(taka, 10_000_000)
        lakh, rest = divmod(rest, 100_000)
        thousand, rest = divmod(rest, 1_000)
        parts = []
        if crore:
            parts.append(f"{_three_digits(crore)} crore")
        if lakh:
            parts.append(f"{_two_digits(lakh)} lakh")
        if thousand:
            parts.append(f"{_two_digits(thousand)} thousand")
        if rest:
            parts.append(_three_digits(rest))
        words = " ".join(parts)
    result = f"{words} taka"
    if paisa:
        result += f" and {_two_digits(paisa)} paisa"
    return result.capitalize() + " only"
