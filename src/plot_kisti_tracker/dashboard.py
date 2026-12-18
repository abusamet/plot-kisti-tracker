# SPDX-License-Identifier: MIT
"""Local web dashboard using only the standard-library HTTP server.

Binds to localhost by default. It is a read-only view over the JSON
store: buyer list, aging buckets, collection and forecast charts
(inline SVG), portfolio, and risk table. No authentication is built
in, so do not expose it to a network you do not trust.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import html
import json
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .money import fmt_bdt, money
from .receipt import GOLD, NAVY, render_receipt
from .tracker import Tracker


def _bar_chart(title: str, pairs: list[tuple[str, Decimal]]) -> str:
    peak = max((value for _, value in pairs), default=Decimal(0)) or Decimal(1)
    bars = []
    for label, value in pairs:
        width = float(value / peak * 100)
        bars.append(
            f"<div class='bar-row'><span>{html.escape(label)}</span>"
            f"<div class='bar-track'><div class='bar' "
            f"style='width:{width:.1f}%'></div></div>"
            f"<strong>{html.escape(fmt_bdt(value))}</strong></div>")
    return f"<section><h2>{html.escape(title)}</h2>{''.join(bars)}</section>"


def render_dashboard(tracker: Tracker) -> str:
    portfolio = tracker.portfolio()
    totals = portfolio["totals"]
    aging = tracker.aging()
    collections = tracker.collection_summary()[-6:]
    forecast = tracker.forecast(months=6)
    risks = {r["buyer_id"]: r for r in tracker.risk_report()}
    esc = html.escape

    cards = "".join(
        f"<div class='card'><span>{esc(label)}</span>"
        f"<strong>{esc(fmt_bdt(value))}</strong></div>"
        for label, value in [
            ("Sold value", totals["sold_value"]),
            ("Collected", totals["collected"]),
            ("Outstanding", totals["outstanding"]),
            ("Overdue", totals["overdue"]),
        ])
    buyer_rows = []
    for buyer in tracker.data["buyers"]:
        statement = tracker.statement(buyer["id"])
        risk = risks.get(buyer["id"], {"score": 0, "level": "low"})
        buyer_rows.append(
            f"<tr><td>{esc(buyer['id'])}</td><td>{esc(buyer['name'])}</td>"
            f"<td>{esc(buyer['project'])}</td><td>{esc(buyer['plot'])}</td>"
            f"<td class='num'>{esc(fmt_bdt(statement['total_price']))}</td>"
            f"<td class='num'>{esc(fmt_bdt(statement['total_paid']))}</td>"
            f"<td class='num'>{esc(fmt_bdt(statement['balance']))}</td>"
            f"<td><span class='risk {esc(risk['level'])}'>"
            f"{risk['score']} · {esc(risk['level'])}</span></td></tr>")
    aging_chart = _bar_chart(
        "Overdue aging", [(k, money(v)) for k, v in aging["buckets"].items()])
    collection_chart = _bar_chart(
        "Collections by month",
        [(r["month"], money(r["collected"])) for r in collections])
    forecast_chart = _bar_chart(
        "Forecast — next 6 months",
        [(r["month"], money(r["expected"])) for r in forecast["forecast"]])
    project_rows = "".join(
        f"<tr><td>{esc(r['project'])}</td><td>{r['buyers']}</td>"
        f"<td class='num'>{esc(fmt_bdt(r['sold_value']))}</td>"
        f"<td class='num'>{esc(fmt_bdt(r['collected']))}</td>"
        f"<td class='num'>{esc(fmt_bdt(r['overdue']))}</td></tr>"
        for r in portfolio["projects"])

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plot Kisti Tracker</title>
<style>
 body {{ font-family: system-ui, sans-serif; margin: 0; background: #f4f6fa;
   color: #16233c; }}
 header {{ background: {NAVY}; color: #fff; padding: 1.25rem 2rem;
   border-bottom: 4px solid {GOLD}; }}
 header h1 {{ margin: 0; }} header p {{ color: {GOLD}; margin: .25rem 0 0; }}
 main {{ max-width: 1100px; margin: auto; padding: 1.5rem; }}
 .cards {{ display: grid; grid-template-columns: repeat(auto-fit,minmax(200px,1fr));
   gap: 1rem; }}
 .card {{ background: #fff; border-top: 3px solid {GOLD}; padding: 1rem;
   border-radius: 8px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
 .card span {{ display: block; color: #5a6a85; font-size: .85rem; }}
 .card strong {{ font-size: 1.3rem; color: {NAVY}; }}
 section {{ background: #fff; border-radius: 8px; padding: 1rem 1.25rem;
   margin-top: 1.25rem; box-shadow: 0 1px 4px rgba(0,0,0,.08);
   overflow-x: auto; }}
 table {{ width: 100%; border-collapse: collapse; }}
 th, td {{ padding: .5rem; border-bottom: 1px solid #e3e8f0;
   text-align: left; white-space: nowrap; }}
 th {{ color: {NAVY}; }} .num {{ text-align: right; }}
 .bar-row {{ display: grid; grid-template-columns: 90px 1fr 150px;
   gap: .75rem; align-items: center; margin: .4rem 0; }}
 .bar-track {{ background: #e8edf5; height: 18px; border-radius: 4px; }}
 .bar {{ background: linear-gradient(90deg, {NAVY}, {GOLD}); height: 100%;
   border-radius: 4px; min-width: 2px; }}
 .risk {{ padding: .15rem .5rem; border-radius: 999px; font-size: .85rem;
   background: #e6f4ea; }}
 .risk.medium {{ background: #fef3c7; }} .risk.high {{ background: #fde68a; }}
 .risk.critical {{ background: #fecaca; }}
 footer {{ text-align: center; color: #5a6a85; padding: 1.5rem; }}
</style></head><body>
<header><h1>Plot Kisti Tracker</h1>
<p>{totals['buyers']} buyer(s) · {totals['projects']} project(s) · local dashboard</p></header>
<main>
<div class="cards">{cards}</div>
<section><h2>Buyers</h2><table>
<tr><th>ID</th><th>Name</th><th>Project</th><th>Plot/Flat</th>
<th class="num">Total</th><th class="num">Paid</th><th class="num">Balance</th>
<th>Risk</th></tr>{''.join(buyer_rows) or '<tr><td colspan="8">No buyers yet.</td></tr>'}
</table></section>
{aging_chart}{collection_chart}{forecast_chart}
<section><h2>Projects</h2><table>
<tr><th>Project</th><th>Buyers</th><th class="num">Sold</th>
<th class="num">Collected</th><th class="num">Overdue</th></tr>
{project_rows}</table></section>
</main>
<footer>plot-kisti-tracker · read-only local view · figures from your JSON store</footer>
</body></html>
"""


def make_server(tracker: Tracker, host: str = "127.0.0.1",
                port: int = 8765) -> ThreadingHTTPServer:
    """Create (but do not start) the dashboard HTTP server."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib API name
            if self.path in ("/", "/index.html"):
                body = render_dashboard(tracker).encode("utf-8")
                self._send(body, "text/html; charset=utf-8")
            elif self.path == "/api/summary":
                payload = {"portfolio": tracker.portfolio(),
                           "aging": tracker.aging(),
                           "forecast": tracker.forecast()}
                self._send(json.dumps(payload).encode("utf-8"),
                           "application/json")
            elif self.path.startswith("/receipt/"):
                try:
                    body = render_receipt(
                        tracker, self.path.rsplit("/", 1)[-1]).encode()
                except KeyError:
                    self.send_error(404, "unknown payment")
                    return
                self._send(body, "text/html; charset=utf-8")
            else:
                self.send_error(404, "not found")

        def _send(self, body: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)


def serve(tracker: Tracker, host: str = "127.0.0.1",
          port: int = 8765) -> None:
    server = make_server(tracker, host, port)
    print(f"Dashboard at http://{host}:{port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
