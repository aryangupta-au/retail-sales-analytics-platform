"""KPI engine: pure functions over validated sale records.

Definitions (documented so numbers can be audited):
- Revenue is GST-inclusive net revenue (after discounts, returns negative).
- AOV = net revenue / distinct orders (orders with only returns excluded
  from the denominator only if they have no kept lines — see code).
- Conversion = distinct orders / sessions (requires traffic data).
- Gross margin % = gross profit / GST-exclusive revenue.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from .models import InventoryRecord, SaleRecord, TrafficRecord, money

ZERO = Decimal("0")


def _pct(numerator, denominator) -> float | None:
    if not denominator:
        return None
    return round(float(numerator) / float(denominator) * 100, 2)


def _ratio(numerator, denominator, digits: int = 4) -> float | None:
    if not denominator:
        return None
    return round(float(numerator) / float(denominator), digits)


def kept_orders(records: list[SaleRecord]) -> set[str]:
    return {r.order_id for r in records if not r.returned}


def headline_kpis(records: list[SaleRecord],
                  traffic: list[TrafficRecord] | None = None) -> dict:
    orders = kept_orders(records)
    revenue = sum((r.net_revenue for r in records), ZERO)
    revenue_ex = sum((r.revenue_ex_gst for r in records), ZERO)
    gst = sum((r.gst for r in records), ZERO)
    gross = sum((r.gross_revenue for r in records if not r.returned), ZERO)
    discounts = sum((r.discount_aud for r in records if not r.returned), ZERO)
    refunds = -sum((r.net_revenue for r in records if r.returned), ZERO)
    profit = sum((r.gross_profit for r in records), ZERO)
    units = sum(r.signed_quantity for r in records)
    customers = {r.customer_id for r in records if not r.returned}
    sessions = sum(t.sessions for t in (traffic or []))
    return {
        "revenue_aud": float(money(revenue)),
        "revenue_ex_gst_aud": float(money(revenue_ex)),
        "gst_collected_aud": float(money(gst)),
        "gross_revenue_aud": float(money(gross)),
        "discounts_aud": float(money(discounts)),
        "discount_rate_pct": _pct(discounts, gross),
        "refunds_aud": float(money(refunds)),
        "return_rate_pct": _pct(refunds, gross),
        "gross_profit_aud": float(money(profit)),
        "gross_margin_pct": _pct(profit, revenue_ex),
        "orders": len(orders),
        "units_sold": units,
        "customers": len(customers),
        "average_order_value_aud": float(money(revenue / len(orders))) if orders else None,
        "items_per_order": _ratio(units, len(orders), 2),
        "revenue_per_customer_aud": float(money(revenue / len(customers))) if customers else None,
        "sessions": sessions or None,
        "conversion_rate_pct": _pct(len(orders), sessions) if sessions else None,
        "date_from": min((r.order_date for r in records), default=None).isoformat()
        if records else None,
        "date_to": max((r.order_date for r in records), default=None).isoformat()
        if records else None,
    }


def _group_performance(records: list[SaleRecord], key_fn, label: str) -> list[dict]:
    groups: dict[str, list[SaleRecord]] = defaultdict(list)
    for record in records:
        groups[key_fn(record)].append(record)
    total_revenue = sum((r.net_revenue for r in records), ZERO)
    rows = []
    for name, group in groups.items():
        revenue = sum((r.net_revenue for r in group), ZERO)
        orders = kept_orders(group)
        profit = sum((r.gross_profit for r in group), ZERO)
        revenue_ex = sum((r.revenue_ex_gst for r in group), ZERO)
        rows.append({
            label: name,
            "revenue_aud": float(money(revenue)),
            "revenue_share_pct": _pct(revenue, total_revenue),
            "orders": len(orders),
            "units_sold": sum(r.signed_quantity for r in group),
            "average_order_value_aud": float(money(revenue / len(orders))) if orders else None,
            "gross_margin_pct": _pct(profit, revenue_ex),
        })
    return sorted(rows, key=lambda row: row["revenue_aud"], reverse=True)


def category_performance(records: list[SaleRecord]) -> list[dict]:
    return _group_performance(records, lambda r: r.category, "category")


def store_performance(records: list[SaleRecord],
                      traffic: list[TrafficRecord] | None = None) -> list[dict]:
    rows = _group_performance(records, lambda r: f"{r.store_id} — {r.store_name}", "store")
    sessions_by_store: dict[str, int] = defaultdict(int)
    for item in traffic or []:
        sessions_by_store[item.store_id] += item.sessions
    for row in rows:
        store_id = row["store"].split(" — ")[0]
        sessions = sessions_by_store.get(store_id, 0)
        row["store_id"] = store_id
        row["sessions"] = sessions or None
        row["conversion_rate_pct"] = _pct(row["orders"], sessions) if sessions else None
    return rows


def channel_performance(records: list[SaleRecord],
                        traffic: list[TrafficRecord] | None = None) -> list[dict]:
    rows = _group_performance(records, lambda r: r.channel, "channel")
    sessions_by_channel: dict[str, int] = defaultdict(int)
    for item in traffic or []:
        sessions_by_channel[item.channel] += item.sessions
    for row in rows:
        sessions = sessions_by_channel.get(row["channel"], 0)
        row["sessions"] = sessions or None
        row["conversion_rate_pct"] = _pct(row["orders"], sessions) if sessions else None
    return rows


def state_performance(records: list[SaleRecord]) -> list[dict]:
    return _group_performance(records, lambda r: r.state, "state")


def monthly_trend(records: list[SaleRecord]) -> list[dict]:
    groups: dict[str, list[SaleRecord]] = defaultdict(list)
    for record in records:
        groups[record.order_date.strftime("%Y-%m")].append(record)
    rows, previous = [], None
    for month in sorted(groups):
        group = groups[month]
        revenue = float(money(sum((r.net_revenue for r in group), ZERO)))
        orders = len(kept_orders(group))
        rows.append({
            "month": month,
            "revenue_aud": revenue,
            "orders": orders,
            "average_order_value_aud": round(revenue / orders, 2) if orders else None,
            "month_on_month_pct": _pct(revenue - previous, previous) if previous else None,
        })
        previous = revenue
    return rows


def daily_trend(records: list[SaleRecord]) -> list[dict]:
    groups: dict[str, list[SaleRecord]] = defaultdict(list)
    for record in records:
        groups[record.order_date.isoformat()].append(record)
    return [
        {"date": day,
         "revenue_aud": float(money(sum((r.net_revenue for r in groups[day]), ZERO))),
         "orders": len(kept_orders(groups[day]))}
        for day in sorted(groups)
    ]


def weekday_performance(records: list[SaleRecord]) -> list[dict]:
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    rows = _group_performance(records, lambda r: names[r.order_date.weekday()], "weekday")
    return sorted(rows, key=lambda row: names.index(row["weekday"]))


def top_products(records: list[SaleRecord], limit: int = 10) -> list[dict]:
    groups: dict[str, list[SaleRecord]] = defaultdict(list)
    for record in records:
        groups[record.product_sku].append(record)
    rows = []
    for sku, group in groups.items():
        rows.append({
            "product_sku": sku,
            "product_name": group[0].product_name,
            "category": group[0].category,
            "revenue_aud": float(money(sum((r.net_revenue for r in group), ZERO))),
            "units_sold": sum(r.signed_quantity for r in group),
            "orders": len(kept_orders(group)),
        })
    return sorted(rows, key=lambda row: row["revenue_aud"], reverse=True)[: max(limit, 0)]


def customer_summary(records: list[SaleRecord]) -> dict:
    by_customer: dict[str, list[SaleRecord]] = defaultdict(list)
    for record in records:
        if not record.returned:
            by_customer[record.customer_id].append(record)
    if not by_customer:
        return {"customers": 0, "repeat_customers": 0, "repeat_rate_pct": None,
                "average_orders_per_customer": None, "average_customer_value_aud": None}
    order_counts = {c: len({r.order_id for r in group}) for c, group in by_customer.items()}
    repeat = sum(1 for count in order_counts.values() if count > 1)
    values = [sum((r.net_revenue for r in group), ZERO) for group in by_customer.values()]
    return {
        "customers": len(by_customer),
        "repeat_customers": repeat,
        "repeat_rate_pct": _pct(repeat, len(by_customer)),
        "average_orders_per_customer": _ratio(sum(order_counts.values()), len(by_customer), 2),
        "average_customer_value_aud": float(money(sum(values, ZERO) / len(values))),
        "top_customer_value_aud": float(money(max(values))),
    }


def cohort_analysis(records: list[SaleRecord], max_periods: int = 6) -> list[dict]:
    """Monthly acquisition cohorts and the share still ordering later.

    Period 0 is the cohort's first-purchase month (100% by definition);
    period N is the share of the cohort with an order N months later.
    """
    first_month: dict[str, tuple[int, int]] = {}
    active_months: dict[str, set[tuple[int, int]]] = defaultdict(set)
    for record in records:
        if record.returned:
            continue
        month = (record.order_date.year, record.order_date.month)
        active_months[record.customer_id].add(month)
        if record.customer_id not in first_month or month < first_month[record.customer_id]:
            first_month[record.customer_id] = month
    cohorts: dict[tuple[int, int], list[str]] = defaultdict(list)
    for customer, month in first_month.items():
        cohorts[month].append(customer)

    def add_months(month: tuple[int, int], offset: int) -> tuple[int, int]:
        total = month[0] * 12 + (month[1] - 1) + offset
        return total // 12, total % 12 + 1

    rows = []
    for month in sorted(cohorts):
        members = cohorts[month]
        retention = []
        for period in range(max_periods + 1):
            target = add_months(month, period)
            active = sum(1 for c in members if target in active_months[c])
            retention.append(_pct(active, len(members)))
        rows.append({
            "cohort_month": f"{month[0]:04d}-{month[1]:02d}",
            "customers": len(members),
            "retention_pct_by_period": retention,
        })
    return rows


def inventory_metrics(records: list[SaleRecord],
                      inventory: list[InventoryRecord]) -> dict:
    """Turnover and low-stock view from the latest stock snapshot.

    Turnover = cost of goods sold / current stock value at cost. With a
    single snapshot this is an approximation (a production system would
    average several snapshots); the report labels it as such.
    """
    cogs = sum((r.cost_of_goods for r in records), ZERO)
    stock_value = sum((i.stock_value for i in inventory), ZERO)
    units_sold_by_sku: dict[str, int] = defaultdict(int)
    for record in records:
        units_sold_by_sku[record.product_sku] += record.signed_quantity
    low_stock = [
        {"store_id": i.store_id, "product_sku": i.product_sku,
         "product_name": i.product_name, "units_on_hand": i.units_on_hand,
         "reorder_point": i.reorder_point,
         "units_sold_in_period": units_sold_by_sku.get(i.product_sku, 0)}
        for i in inventory if i.is_low_stock
    ]
    return {
        "stock_value_at_cost_aud": float(money(stock_value)),
        "units_on_hand": sum(i.units_on_hand for i in inventory),
        "cost_of_goods_sold_aud": float(money(cogs)),
        "inventory_turnover_ratio": _ratio(cogs, stock_value, 2),
        "days_of_stock_estimate": _ratio(stock_value, cogs / Decimal("365"), 1)
        if cogs > 0 else None,
        "low_stock_lines": len(low_stock),
        "low_stock": sorted(low_stock, key=lambda r: r["units_on_hand"])[:20],
        "note": "Turnover uses the latest snapshot only; average multiple "
                "snapshots for a production figure.",
    }


def full_analysis(records: list[SaleRecord],
                  traffic: list[TrafficRecord] | None = None,
                  inventory: list[InventoryRecord] | None = None) -> dict:
    """Everything the API, CLI and HTML report render, in one payload."""
    from .forecasting import forecast_monthly_revenue
    from .segmentation import rfm_segmentation

    trend = monthly_trend(records)
    return {
        "currency": "AUD",
        "gst_note": "Revenue is GST-inclusive unless a field says ex_gst.",
        "kpis": headline_kpis(records, traffic),
        "categories": category_performance(records),
        "stores": store_performance(records, traffic),
        "channels": channel_performance(records, traffic),
        "states": state_performance(records),
        "monthly_trend": trend,
        "weekdays": weekday_performance(records),
        "top_products": top_products(records),
        "customers": customer_summary(records),
        "cohorts": cohort_analysis(records),
        "rfm": rfm_segmentation(records),
        "forecast": forecast_monthly_revenue(trend),
        "inventory": inventory_metrics(records, inventory or []),
    }
