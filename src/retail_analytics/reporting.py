"""Self-contained HTML report rendering from a full-analysis payload."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape

from .charts import bar_chart, donut_chart, line_chart

CSS = """
:root{--ink:#0f172a;--muted:#64748b;--teal:#0f766e;--line:#e2e8f0;--bg:#f8fafc}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;
background:var(--bg);color:var(--ink)}main{max-width:1080px;margin:0 auto;padding:32px 20px 56px}
header{background:linear-gradient(120deg,#0f766e,#155e75);color:#fff;border-radius:16px;
padding:28px}header h1{margin:0 0 6px;font-size:28px}header p{margin:0;opacity:.88}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:20px 0}
.card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px}
.card .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.card .value{font-size:24px;font-weight:700;margin-top:6px}
section{background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px;margin:16px 0}
h2{margin:0 0 14px;font-size:18px}table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:600}td.num,th.num{text-align:right}
.chart{width:100%;height:auto}.chart-label{font-size:12px;fill:#64748b}
.chart-value{font-size:12px;fill:#0f172a;font-weight:600}.gridline{stroke:#e2e8f0}
.donut{max-width:260px}.donut-centre{font-size:18px;font-weight:700;fill:#0f172a}
.legend{list-style:none;padding:0;font-size:14px}.legend li{margin:6px 0}
.swatch{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:8px}
.split{display:grid;grid-template-columns:1fr 1fr;gap:24px}@media(max-width:760px){.split{grid-template-columns:1fr}}
.note{color:var(--muted);font-size:13px}.empty{color:var(--muted)}
footer{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}
"""


def _aud(value) -> str:
    return "—" if value is None else f"${value:,.2f}"


def _pct(value) -> str:
    return "—" if value is None else f"{value:.2f}%"


def _table(rows: list[dict], columns: list[tuple[str, str, object]]) -> str:
    if not rows:
        return '<p class="empty">No data available.</p>'
    head = "".join(
        f'<th class="{"num" if numeric else ""}">{escape(title)}</th>'
        for _key, title, numeric in [(c[0], c[1], len(c) > 3 and c[3]) for c in columns]
    )
    body = []
    for row in rows:
        cells = []
        for column in columns:
            key, _title, formatter = column[0], column[1], column[2]
            numeric = len(column) > 3 and column[3]
            cells.append(f'<td class="{"num" if numeric else ""}">'
                         f'{escape(str(formatter(row.get(key))))}</td>')
        body.append(f"<tr>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def render_html_report(analysis: dict, *, title: str = "Retail Sales Analytics Report",
                       data_label: str = "Synthetic sample data") -> str:
    kpis = analysis["kpis"]
    generated = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    cards = [
        ("Revenue (inc. GST)", _aud(kpis["revenue_aud"])),
        ("Revenue (ex GST)", _aud(kpis["revenue_ex_gst_aud"])),
        ("Orders", f"{kpis['orders']:,}"),
        ("Average order value", _aud(kpis["average_order_value_aud"])),
        ("Conversion rate", _pct(kpis["conversion_rate_pct"])),
        ("Gross margin", _pct(kpis["gross_margin_pct"])),
        ("Repeat customer rate", _pct(analysis["customers"]["repeat_rate_pct"])),
        ("Inventory turnover", str(analysis["inventory"]["inventory_turnover_ratio"] or "—")),
    ]
    card_html = "".join(
        f'<div class="card"><div class="label">{escape(label)}</div>'
        f'<div class="value">{escape(value)}</div></div>' for label, value in cards
    )
    forecast = analysis["forecast"]
    forecast_rows = "".join(
        f"<tr><td>{escape(f['month'])}</td><td class='num'>{_aud(f['forecast_revenue_aud'])}</td></tr>"
        for f in forecast["forecast"]
    ) or "<tr><td colspan='2'>Not enough history to forecast.</td></tr>"
    cohort_rows = [
        {"cohort_month": c["cohort_month"], "customers": c["customers"],
         "retention": " · ".join("—" if v is None else f"{v:.0f}%"
                                  for v in c["retention_pct_by_period"])}
        for c in analysis["cohorts"][:12]
    ]
    return f"""<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><style>{CSS}</style></head><body><main>
<header><h1>{escape(title)}</h1>
<p>{escape(data_label)} · AUD, GST-inclusive unless stated · {escape(str(kpis['date_from']))} to {escape(str(kpis['date_to']))} · Generated {generated}</p></header>
<div class="cards">{card_html}</div>

<section><h2>Monthly revenue trend &amp; forecast</h2>
{line_chart(analysis['monthly_trend'], 'month', 'revenue_aud', forecast['forecast'])}
<p class="note">Dashed line: {escape(forecast['method'])}.
Backtest MAPE: {_pct(forecast['backtest_mape_pct'])}. {escape(forecast['note'])}</p>
<table><thead><tr><th>Forecast month</th><th class="num">Forecast revenue</th></tr></thead>
<tbody>{forecast_rows}</tbody></table></section>

<section><h2>Category performance</h2><div class="split">
<div>{bar_chart(analysis['categories'], 'category', 'revenue_aud')}</div>
<div>{donut_chart(analysis['channels'], 'channel', 'revenue_aud')}
<p class="note">Revenue share by channel.</p></div></div>
{_table(analysis['categories'], [('category', 'Category', lambda v: v),
 ('revenue_aud', 'Revenue', _aud, True), ('revenue_share_pct', 'Share', _pct, True),
 ('orders', 'Orders', lambda v: f"{v:,}", True),
 ('average_order_value_aud', 'AOV', _aud, True),
 ('gross_margin_pct', 'Margin', _pct, True)])}</section>

<section><h2>Store performance</h2>
{_table(analysis['stores'], [('store', 'Store', lambda v: v),
 ('revenue_aud', 'Revenue', _aud, True), ('orders', 'Orders', lambda v: f"{v:,}", True),
 ('average_order_value_aud', 'AOV', _aud, True),
 ('conversion_rate_pct', 'Conversion', _pct, True),
 ('gross_margin_pct', 'Margin', _pct, True)])}</section>

<section><h2>Top products</h2>
{_table(analysis['top_products'], [('product_sku', 'SKU', lambda v: v),
 ('product_name', 'Product', lambda v: v), ('category', 'Category', lambda v: v),
 ('units_sold', 'Units', lambda v: f"{v:,}", True),
 ('revenue_aud', 'Revenue', _aud, True)])}</section>

<section><h2>Customer cohorts (retention by month since first order)</h2>
{_table(cohort_rows, [('cohort_month', 'Cohort', lambda v: v),
 ('customers', 'Customers', lambda v: f"{v:,}", True),
 ('retention', 'Retention % by period', lambda v: v)])}</section>

<section><h2>RFM customer segments</h2>
{_table(analysis['rfm']['segments'], [('segment', 'Segment', lambda v: v),
 ('customers', 'Customers', lambda v: f"{v:,}", True),
 ('customer_share_pct', 'Share', _pct, True),
 ('revenue_aud', 'Revenue', _aud, True),
 ('average_recency_days', 'Avg recency (days)', lambda v: v, True),
 ('average_orders', 'Avg orders', lambda v: v, True)])}</section>

<section><h2>Inventory</h2>
<p>Stock value at cost {_aud(analysis['inventory']['stock_value_at_cost_aud'])} ·
{analysis['inventory']['units_on_hand']:,} units on hand ·
{analysis['inventory']['low_stock_lines']} low-stock lines.
<span class="note">{escape(analysis['inventory']['note'])}</span></p>
{_table(analysis['inventory']['low_stock'][:10],
 [('store_id', 'Store', lambda v: v), ('product_sku', 'SKU', lambda v: v),
  ('product_name', 'Product', lambda v: v),
  ('units_on_hand', 'On hand', lambda v: v, True),
  ('reorder_point', 'Reorder point', lambda v: v, True)])}</section>

<footer>Retail Sales Analytics Platform · {escape(data_label)} · Figures are
GST-inclusive AUD unless labelled ex GST.</footer>
</main></body></html>
"""
