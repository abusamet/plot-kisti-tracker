# SPDX-License-Identifier: MIT
"""Printable HTML money receipts (navy/gold, print stylesheet).

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import html

from .money import amount_in_words, fmt_bdt
from .tracker import Tracker

NAVY = "#0A1F44"
GOLD = "#C9A227"


def render_receipt(tracker: Tracker, payment_id: str,
                   *, company: str = "Your Company") -> str:
    """Render a standalone printable receipt for one payment."""
    payment = next((p for p in tracker.data["payments"]
                    if p["id"] == payment_id), None)
    if payment is None:
        raise KeyError(f"unknown payment: {payment_id}")
    buyer = tracker.get_buyer(payment["buyer_id"])
    statement = tracker.statement(buyer["id"])
    esc = html.escape
    allocations = "".join(
        f"<tr><td>{esc(str(a['seq'] or '—'))}</td>"
        f"<td>{esc(a['kind'])}</td>"
        f"<td class='num'>{esc(fmt_bdt(a['amount']))}</td></tr>"
        for a in payment["allocations"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Receipt {esc(payment_id)}</title>
<style>
 body {{ font-family: Georgia, serif; margin: 2rem; color: #1a1a1a; }}
 .receipt {{ max-width: 720px; margin: auto; border: 2px solid {NAVY};
   padding: 2rem; }}
 header {{ background: {NAVY}; color: #fff; padding: 1rem 1.25rem;
   border-bottom: 4px solid {GOLD}; }}
 header h1 {{ margin: 0; font-size: 1.4rem; }}
 header p {{ margin: .25rem 0 0; color: {GOLD}; }}
 table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; }}
 th, td {{ border-bottom: 1px solid #ccc; padding: .45rem; text-align: left; }}
 .num {{ text-align: right; }}
 .amount {{ font-size: 1.5rem; font-weight: bold; color: {NAVY}; }}
 .sign {{ margin-top: 3rem; display: flex; justify-content: space-between; }}
 @media print {{ body {{ margin: 0; }} .receipt {{ border: none; }} }}
</style></head><body><div class="receipt">
<header><h1>{esc(company)}</h1><p>Money Receipt — {esc(payment_id)}</p></header>
<p>Date: {esc(payment['date'])} &nbsp;|&nbsp; Method: {esc(payment['method'])}
{f"&nbsp;|&nbsp; Reference: {esc(payment['reference'])}" if payment['reference'] else ""}</p>
<p>Received from <strong>{esc(buyer['name'])}</strong> ({esc(buyer['id'])})
for {esc(buyer['project'])} — {esc(buyer['plot'])}.</p>
<p class="amount">{esc(fmt_bdt(payment['amount']))}</p>
<p>In words: {esc(amount_in_words(payment['amount']))}</p>
<table><tr><th>Installment</th><th>Kind</th><th class="num">Allocated</th></tr>
{allocations}</table>
<p>Total price: {esc(fmt_bdt(statement['total_price']))} |
Paid so far: {esc(fmt_bdt(statement['total_paid']))} |
Balance: {esc(fmt_bdt(statement['balance']))}</p>
<div class="sign"><span>Received by: ______________</span>
<span>Authorized signature: ______________</span></div>
</div></body></html>
"""
