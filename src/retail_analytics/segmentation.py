"""RFM (recency, frequency, monetary) customer segmentation.

Scores are quintile-based (1-5) across the customers in the dataset, with
recency inverted so 5 always means "best". Segment names follow common
retail practice (Champions, Loyal, At risk, Hibernating, ...).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from .models import SaleRecord, money

ZERO = Decimal("0")


def _quintile_scores(values: dict[str, float], *, higher_is_better: bool) -> dict[str, int]:
    """Map each customer to a 1-5 score by rank quintile (ties share rank)."""
    if not values:
        return {}
    ordered = sorted(values.items(), key=lambda item: item[1],
                     reverse=not higher_is_better)
    scores, total = {}, len(ordered)
    for rank, (customer, _value) in enumerate(ordered):
        # rank 0 is the worst customer; quintile 1..5 from worst to best.
        scores[customer] = min(5, int(rank / total * 5) + 1) if total > 1 else 3
    return scores


def segment_name(recency: int, frequency: int, monetary: int) -> str:
    if recency >= 4 and frequency >= 4 and monetary >= 4:
        return "Champions"
    if recency <= 2 and frequency >= 3:
        return "At risk"
    if frequency >= 4 and monetary >= 3:
        return "Loyal customers"
    if recency >= 4 and frequency <= 2:
        return "New / promising"
    if recency <= 2 and frequency <= 2:
        return "Hibernating"
    if monetary >= 4:
        return "Big spenders"
    return "Regulars"


def rfm_segmentation(records: list[SaleRecord],
                     reference_date: date | None = None) -> dict:
    kept = [r for r in records if not r.returned]
    if not kept:
        return {"reference_date": None, "customers": 0, "segments": [], "top_customers": []}
    reference = reference_date or max(r.order_date for r in kept)
    last_order: dict[str, date] = {}
    orders: dict[str, set[str]] = defaultdict(set)
    spend: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for record in kept:
        orders[record.customer_id].add(record.order_id)
        spend[record.customer_id] += record.net_revenue
        if record.customer_id not in last_order or record.order_date > last_order[record.customer_id]:
            last_order[record.customer_id] = record.order_date
    recency_days = {c: float((reference - last_order[c]).days) for c in orders}
    frequency = {c: float(len(orders[c])) for c in orders}
    monetary = {c: float(spend[c]) for c in orders}
    r_scores = _quintile_scores(recency_days, higher_is_better=False)
    f_scores = _quintile_scores(frequency, higher_is_better=True)
    m_scores = _quintile_scores(monetary, higher_is_better=True)

    customers = []
    for customer in orders:
        r, f, m = r_scores[customer], f_scores[customer], m_scores[customer]
        customers.append({
            "customer_id": customer,
            "recency_days": int(recency_days[customer]),
            "frequency_orders": int(frequency[customer]),
            "monetary_aud": float(money(spend[customer])),
            "rfm_score": f"{r}{f}{m}",
            "segment": segment_name(r, f, m),
        })

    segments: dict[str, list[dict]] = defaultdict(list)
    for customer in customers:
        segments[customer["segment"]].append(customer)
    segment_rows = [
        {
            "segment": name,
            "customers": len(members),
            "customer_share_pct": round(len(members) / len(customers) * 100, 2),
            "revenue_aud": round(sum(m["monetary_aud"] for m in members), 2),
            "average_recency_days": round(
                sum(m["recency_days"] for m in members) / len(members), 1),
            "average_orders": round(
                sum(m["frequency_orders"] for m in members) / len(members), 2),
        }
        for name, members in segments.items()
    ]
    segment_rows.sort(key=lambda row: row["revenue_aud"], reverse=True)
    top = sorted(customers, key=lambda c: c["monetary_aud"], reverse=True)[:10]
    return {
        "reference_date": reference.isoformat(),
        "customers": len(customers),
        "segments": segment_rows,
        "top_customers": top,
    }
