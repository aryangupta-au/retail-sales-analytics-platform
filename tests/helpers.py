"""Shared fixtures: small hand-checkable datasets (synthetic)."""

from datetime import date
from decimal import Decimal

from retail_analytics.models import InventoryRecord, SaleRecord, TrafficRecord


def sale(line="L1", order="O1", day=date(2026, 1, 5), customer="C1",
         store="MEL01", store_name="Melbourne Central", state="VIC",
         channel="online", category="Apparel", sku="APP-001",
         name="Merino Crew Jumper", qty=1, price="110.00", discount="0",
         cost="50.00", returned=False):
    return SaleRecord(
        line_id=line, order_id=order, order_date=day, customer_id=customer,
        store_id=store, store_name=store_name, state=state, channel=channel,
        category=category, product_sku=sku, product_name=name, quantity=qty,
        unit_price_aud=Decimal(price), discount_aud=Decimal(discount),
        unit_cost_aud=Decimal(cost), returned=returned,
    )


def sample_records():
    """Four kept lines + one return, across two months/customers/stores."""
    return [
        sale("L1", "O1", date(2026, 1, 5), "C1", qty=2, price="110.00",
             discount="20.00"),                                   # net 200
        sale("L2", "O1", date(2026, 1, 5), "C1", sku="HOM-003",
             name="Scented Soy Candle", category="Homewares",
             price="33.00", cost="10.00"),                        # net 33
        sale("L3", "O2", date(2026, 1, 20), "C2", store="SYD01",
             store_name="Sydney CBD", state="NSW", channel="in-store",
             price="55.00", cost="20.00"),                        # net 55
        sale("L4", "O3", date(2026, 2, 3), "C1", price="110.00"),  # net 110
        sale("L5", "O4", date(2026, 2, 10), "C3", price="110.00",
             returned=True),                                      # net -110
    ]


def sample_traffic():
    return [
        TrafficRecord(date(2026, 1, 5), "MEL01", "online", 100),
        TrafficRecord(date(2026, 1, 20), "SYD01", "in-store", 50),
        TrafficRecord(date(2026, 2, 3), "MEL01", "online", 50),
    ]


def sample_inventory():
    return [
        InventoryRecord(date(2026, 2, 28), "MEL01", "APP-001",
                        "Merino Crew Jumper", "Apparel", 5, Decimal("50.00"), 10),
        InventoryRecord(date(2026, 2, 28), "MEL01", "HOM-003",
                        "Scented Soy Candle", "Homewares", 100, Decimal("10.00"), 10),
    ]


SALES_CSV = """line_id,order_id,order_date,customer_id,store_id,store_name,state,channel,category,product_sku,product_name,quantity,unit_price_aud,discount_aud,unit_cost_aud,returned
L1,O1,2026-01-05,C1,MEL01,Melbourne Central,Victoria,E-commerce,apparel,app-001,Merino Crew Jumper,2,$110.00,20.00,50.00,no
L2,O2,05/01/2026,C2,SYD01,Sydney CBD,NSW,in store,Homewares,HOM-003,Scented Soy Candle,1,33.00,0,10.00,yes
"""
