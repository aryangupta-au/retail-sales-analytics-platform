"""Domain models and money helpers.

Money is handled with :class:`decimal.Decimal` end to end so KPI totals do
not drift through binary floating-point rounding. Revenue stored on a sale
line is GST-inclusive (Australian retail convention); GST-exclusive and GST
component figures are derived at the standard 10% rate.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

GST_RATE = Decimal("0.10")
CENT = Decimal("0.01")

AU_STATES = {"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"}
CHANNELS = {"in-store", "online", "click-and-collect"}


def money(value: Decimal | int | str) -> Decimal:
    """Return ``value`` as a Decimal quantised to cents (half-up)."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def gst_component(gst_inclusive: Decimal) -> Decimal:
    """GST contained in a GST-inclusive amount (amount / 11 at 10%)."""
    return money(gst_inclusive / Decimal("11"))


def ex_gst(gst_inclusive: Decimal) -> Decimal:
    """GST-exclusive value of a GST-inclusive amount."""
    return money(gst_inclusive - gst_component(gst_inclusive))


@dataclass(frozen=True)
class SaleRecord:
    """One validated sales line (an order may have several lines)."""

    line_id: str
    order_id: str
    order_date: date
    customer_id: str
    store_id: str
    store_name: str
    state: str
    channel: str
    category: str
    product_sku: str
    product_name: str
    quantity: int
    unit_price_aud: Decimal  # GST-inclusive
    discount_aud: Decimal = Decimal("0")
    unit_cost_aud: Decimal = Decimal("0")  # GST-exclusive cost
    returned: bool = False

    @property
    def gross_revenue(self) -> Decimal:
        return money(self.unit_price_aud * self.quantity)

    @property
    def net_revenue(self) -> Decimal:
        """GST-inclusive revenue after discount; returns are negative."""
        value = money(self.gross_revenue - self.discount_aud)
        return -value if self.returned else value

    @property
    def revenue_ex_gst(self) -> Decimal:
        return ex_gst(self.net_revenue)

    @property
    def gst(self) -> Decimal:
        return gst_component(self.net_revenue)

    @property
    def cost_of_goods(self) -> Decimal:
        value = money(self.unit_cost_aud * self.quantity)
        return -value if self.returned else value

    @property
    def gross_profit(self) -> Decimal:
        """Profit on a GST-exclusive revenue basis minus COGS."""
        return money(self.revenue_ex_gst - self.cost_of_goods)

    @property
    def signed_quantity(self) -> int:
        return -self.quantity if self.returned else self.quantity


@dataclass(frozen=True)
class TrafficRecord:
    """Sessions/footfall for a store, channel and day (conversion base)."""

    traffic_date: date
    store_id: str
    channel: str
    sessions: int


@dataclass(frozen=True)
class InventoryRecord:
    """A stock snapshot line used for turnover and low-stock reporting."""

    snapshot_date: date
    store_id: str
    product_sku: str
    product_name: str
    category: str
    units_on_hand: int
    unit_cost_aud: Decimal
    reorder_point: int = 0

    @property
    def stock_value(self) -> Decimal:
        return money(self.unit_cost_aud * self.units_on_hand)

    @property
    def is_low_stock(self) -> bool:
        return self.units_on_hand <= self.reorder_point
