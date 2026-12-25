"""CSV row cleaning and validation.

Every input row either becomes a typed record or is quarantined with a
human-readable reason. Nothing is silently dropped: ingestion reports the
accepted/quarantined counts and stores quarantined rows in the warehouse
for review, which is how a real pipeline protects downstream KPIs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .models import AU_STATES, CHANNELS, InventoryRecord, SaleRecord, TrafficRecord

SALES_COLUMNS = [
    "line_id", "order_id", "order_date", "customer_id", "store_id",
    "store_name", "state", "channel", "category", "product_sku",
    "product_name", "quantity", "unit_price_aud", "discount_aud",
    "unit_cost_aud", "returned",
]
TRAFFIC_COLUMNS = ["traffic_date", "store_id", "channel", "sessions"]
INVENTORY_COLUMNS = [
    "snapshot_date", "store_id", "product_sku", "product_name", "category",
    "units_on_hand", "unit_cost_aud", "reorder_point",
]

_CHANNEL_ALIASES = {
    "instore": "in-store", "in store": "in-store", "store": "in-store",
    "retail": "in-store", "ecommerce": "online", "e-commerce": "online",
    "web": "online", "click and collect": "click-and-collect",
    "click & collect": "click-and-collect", "c&c": "click-and-collect",
    "pickup": "click-and-collect",
}
_STATE_ALIASES = {
    "new south wales": "NSW", "victoria": "VIC", "queensland": "QLD",
    "south australia": "SA", "western australia": "WA", "tasmania": "TAS",
    "northern territory": "NT", "australian capital territory": "ACT",
}
_TRUE = {"1", "true", "yes", "y", "returned"}
_FALSE = {"0", "false", "no", "n", "", "kept"}


class RowError(ValueError):
    """A single CSV row failed validation; message explains why."""


@dataclass
class ValidationResult:
    records: list = field(default_factory=list)
    quarantined: list[dict] = field(default_factory=list)

    @property
    def accepted(self) -> int:
        return len(self.records)

    @property
    def rejected(self) -> int:
        return len(self.quarantined)


def _clean(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalise_channel(raw: str) -> str:
    value = _clean(raw).lower()
    value = _CHANNEL_ALIASES.get(value, value)
    if value not in CHANNELS:
        raise RowError(f"unknown channel: {raw!r}")
    return value


def normalise_state(raw: str) -> str:
    value = _clean(raw)
    value = _STATE_ALIASES.get(value.lower(), value.upper())
    if value not in AU_STATES:
        raise RowError(f"unknown Australian state/territory: {raw!r}")
    return value


def parse_date(raw: str, field_name: str) -> date:
    value = _clean(raw)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise RowError(f"{field_name} is not a recognised date: {raw!r}")


def parse_decimal(raw: str, field_name: str) -> Decimal:
    value = _clean(raw).replace("$", "").replace(",", "")
    try:
        return Decimal(value)
    except InvalidOperation:
        raise RowError(f"{field_name} is not a number: {raw!r}") from None


def parse_int(raw: str, field_name: str) -> int:
    value = _clean(raw).replace(",", "")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise RowError(f"{field_name} is not a whole number: {raw!r}") from None
    if number != number.to_integral_value():
        raise RowError(f"{field_name} must be a whole number: {raw!r}")
    return int(number)


def parse_bool(raw: str, field_name: str) -> bool:
    value = _clean(raw).lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise RowError(f"{field_name} is not a yes/no value: {raw!r}")


def require_columns(fieldnames: list[str] | None, required: list[str], kind: str) -> None:
    present = {_clean(name).lower() for name in (fieldnames or [])}
    missing = [c for c in required if c not in present]
    if missing:
        raise RowError(f"{kind} CSV is missing required columns: {', '.join(missing)}")


def _row(row: dict) -> dict:
    return {_clean(k).lower(): _clean(v) for k, v in row.items() if k is not None}


def parse_sale_row(raw_row: dict) -> SaleRecord:
    row = _row(raw_row)
    for name in ("line_id", "order_id", "customer_id", "store_id", "category", "product_sku"):
        if not row.get(name):
            raise RowError(f"{name} is required")
    quantity = parse_int(row.get("quantity", ""), "quantity")
    if quantity <= 0:
        raise RowError("quantity must be greater than zero")
    unit_price = parse_decimal(row.get("unit_price_aud", ""), "unit_price_aud")
    discount = parse_decimal(row.get("discount_aud") or "0", "discount_aud")
    unit_cost = parse_decimal(row.get("unit_cost_aud") or "0", "unit_cost_aud")
    if unit_price < 0 or discount < 0 or unit_cost < 0:
        raise RowError("prices, discounts and costs cannot be negative")
    if discount > unit_price * quantity:
        raise RowError("discount_aud exceeds the line gross value")
    currency = row.get("currency", "AUD").upper() or "AUD"
    if currency != "AUD":
        raise RowError(f"unsupported currency {currency!r}; this platform reports in AUD")
    return SaleRecord(
        line_id=row["line_id"],
        order_id=row["order_id"],
        order_date=parse_date(row.get("order_date", ""), "order_date"),
        customer_id=row["customer_id"],
        store_id=row["store_id"].upper(),
        store_name=row.get("store_name") or row["store_id"],
        state=normalise_state(row.get("state", "")),
        channel=normalise_channel(row.get("channel", "")),
        category=row["category"].title(),
        product_sku=row["product_sku"].upper(),
        product_name=row.get("product_name") or row["product_sku"],
        quantity=quantity,
        unit_price_aud=unit_price,
        discount_aud=discount,
        unit_cost_aud=unit_cost,
        returned=parse_bool(row.get("returned", ""), "returned"),
    )


def parse_traffic_row(raw_row: dict) -> TrafficRecord:
    row = _row(raw_row)
    sessions = parse_int(row.get("sessions", ""), "sessions")
    if sessions < 0:
        raise RowError("sessions cannot be negative")
    if not row.get("store_id"):
        raise RowError("store_id is required")
    return TrafficRecord(
        traffic_date=parse_date(row.get("traffic_date", ""), "traffic_date"),
        store_id=row["store_id"].upper(),
        channel=normalise_channel(row.get("channel", "")),
        sessions=sessions,
    )


def parse_inventory_row(raw_row: dict) -> InventoryRecord:
    row = _row(raw_row)
    on_hand = parse_int(row.get("units_on_hand", ""), "units_on_hand")
    reorder = parse_int(row.get("reorder_point") or "0", "reorder_point")
    unit_cost = parse_decimal(row.get("unit_cost_aud") or "0", "unit_cost_aud")
    if on_hand < 0 or reorder < 0 or unit_cost < 0:
        raise RowError("inventory quantities and costs cannot be negative")
    if not row.get("store_id") or not row.get("product_sku"):
        raise RowError("store_id and product_sku are required")
    return InventoryRecord(
        snapshot_date=parse_date(row.get("snapshot_date", ""), "snapshot_date"),
        store_id=row["store_id"].upper(),
        product_sku=row["product_sku"].upper(),
        product_name=row.get("product_name") or row["product_sku"],
        category=(row.get("category") or "Uncategorised").title(),
        units_on_hand=on_hand,
        unit_cost_aud=unit_cost,
        reorder_point=reorder,
    )


def validate_rows(rows: list[dict], parser, *, dedupe_key=None) -> ValidationResult:
    """Parse rows, quarantining failures and exact duplicate keys."""
    result = ValidationResult()
    seen: set = set()
    for index, raw in enumerate(rows, start=2):  # line 1 is the CSV header
        try:
            record = parser(raw)
            if dedupe_key is not None:
                key = dedupe_key(record)
                if key in seen:
                    raise RowError(f"duplicate record key: {key}")
                seen.add(key)
        except RowError as exc:
            result.quarantined.append(
                {"line_number": index, "reason": str(exc), "row": {str(k): v for k, v in raw.items()}}
            )
        else:
            result.records.append(record)
    return result
