"""Deterministic synthetic sample-data generator.

Every generated file is synthetic: invented customers, stores and orders
for demonstration and testing only. The generator is seeded so smoke tests
and screenshots are reproducible, and it writes a manifest that labels the
data as synthetic next to the CSVs.
"""

from __future__ import annotations

import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

STORES = [
    ("SYD01", "Sydney CBD", "NSW"), ("MEL01", "Melbourne Central", "VIC"),
    ("BNE01", "Brisbane City", "QLD"), ("PER01", "Perth Murray Street", "WA"),
    ("ADL01", "Adelaide Rundle Mall", "SA"), ("HBA01", "Hobart Elizabeth Street", "TAS"),
]
CATALOGUE = [
    ("APP-001", "Merino Crew Jumper", "Apparel", 129.00, 52.00),
    ("APP-002", "Organic Cotton Tee", "Apparel", 49.00, 16.50),
    ("APP-003", "Waterproof Rain Jacket", "Apparel", 189.00, 84.00),
    ("HOM-001", "Stoneware Dinner Set", "Homewares", 119.00, 47.00),
    ("HOM-002", "Linen Quilt Cover Set", "Homewares", 149.00, 61.00),
    ("HOM-003", "Scented Soy Candle", "Homewares", 39.00, 12.00),
    ("ELE-001", "Noise-Cancelling Headphones", "Electronics", 299.00, 158.00),
    ("ELE-002", "Smart Speaker Mini", "Electronics", 99.00, 48.00),
    ("ELE-003", "USB-C Charging Hub", "Electronics", 79.00, 31.00),
    ("BEA-001", "Vitamin C Serum", "Beauty", 59.00, 19.00),
    ("BEA-002", "Mineral Sunscreen SPF50", "Beauty", 34.00, 11.50),
    ("SPO-001", "Trail Running Shoes", "Sport", 219.00, 96.00),
    ("SPO-002", "Insulated Drink Bottle 1L", "Sport", 45.00, 15.00),
    ("SPO-003", "Yoga Mat Pro", "Sport", 89.00, 33.00),
    ("TOY-001", "Wooden Train Set", "Toys", 79.00, 29.00),
    ("TOY-002", "1000-Piece Jigsaw Puzzle", "Toys", 29.00, 9.50),
]
CHANNEL_WEIGHTS = [("in-store", 0.55), ("online", 0.32), ("click-and-collect", 0.13)]


def _pick_channel(rng: random.Random) -> str:
    roll, cumulative = rng.random(), 0.0
    for channel, weight in CHANNEL_WEIGHTS:
        cumulative += weight
        if roll <= cumulative:
            return channel
    return "in-store"


def generate_sales_csv(orders: int = 900, seed: int = 42,
                       start: date = date(2025, 7, 1), days: int = 365) -> str:
    rng = random.Random(seed)
    customers = [f"CUST-{index:04d}" for index in range(1, 321)]
    # A loyal minority orders far more often, so RFM/cohorts are interesting.
    weighted_customers = customers[:40] * 6 + customers
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "line_id", "order_id", "order_date", "customer_id", "store_id",
        "store_name", "state", "channel", "category", "product_sku",
        "product_name", "quantity", "unit_price_aud", "discount_aud",
        "unit_cost_aud", "returned",
    ])
    line_number = 0
    for order_index in range(1, orders + 1):
        order_day = start + timedelta(days=rng.randrange(days))
        # Mild growth + December peak so trend/forecast have signal.
        seasonal = 1.35 if order_day.month == 12 else 1.0
        if rng.random() > 0.72 * seasonal and order_index > orders * 0.4:
            order_day = start + timedelta(days=rng.randrange(days // 2, days))
        store_id, store_name, state = rng.choice(STORES)
        channel = _pick_channel(rng)
        customer = rng.choice(weighted_customers)
        for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
            sku, name, category, price, cost = rng.choice(CATALOGUE)
            quantity = rng.choice([1, 1, 1, 2, 3])
            discount = round(price * quantity * rng.choice([0, 0, 0, 0.1, 0.15, 0.2]), 2)
            returned = "yes" if rng.random() < 0.04 else "no"
            line_number += 1
            writer.writerow([
                f"LINE-{line_number:06d}", f"ORD-{order_index:06d}",
                order_day.isoformat(), customer, store_id, store_name, state,
                channel, category, sku, name, quantity, f"{price:.2f}",
                f"{discount:.2f}", f"{cost:.2f}", returned,
            ])
    return output.getvalue()


def generate_traffic_csv(seed: int = 42, start: date = date(2025, 7, 1),
                         days: int = 365) -> str:
    rng = random.Random(seed + 1)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["traffic_date", "store_id", "channel", "sessions"])
    for offset in range(days):
        day = start + timedelta(days=offset)
        weekend_boost = 1.4 if day.weekday() >= 5 else 1.0
        december_boost = 1.5 if day.month == 12 else 1.0
        for store_id, _name, _state in STORES:
            for channel, base in (("in-store", 6), ("online", 14),
                                  ("click-and-collect", 2)):
                sessions = int(base * weekend_boost * december_boost
                               * rng.uniform(0.75, 1.25))
                writer.writerow([day.isoformat(), store_id, channel, sessions])
    return output.getvalue()


def generate_inventory_csv(seed: int = 42, snapshot: date = date(2026, 6, 30)) -> str:
    rng = random.Random(seed + 2)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["snapshot_date", "store_id", "product_sku", "product_name",
                     "category", "units_on_hand", "unit_cost_aud", "reorder_point"])
    for store_id, _name, _state in STORES:
        for sku, name, category, _price, cost in CATALOGUE:
            writer.writerow([snapshot.isoformat(), store_id, sku, name, category,
                             rng.randrange(0, 21), f"{cost:.2f}", rng.choice([4, 6, 8])])
    return output.getvalue()


def write_sample_dataset(directory: str | Path, orders: int = 900, seed: int = 42) -> dict:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    files = {
        "sample_sales.csv": generate_sales_csv(orders=orders, seed=seed),
        "sample_traffic.csv": generate_traffic_csv(seed=seed),
        "sample_inventory.csv": generate_inventory_csv(seed=seed),
    }
    for name, content in files.items():
        (directory / name).write_text(content, encoding="utf-8")
    manifest = {
        "data_classification": "SYNTHETIC SAMPLE DATA — invented customers, "
                               "stores and orders for demonstration only; "
                               "not real trading data.",
        "currency": "AUD (GST-inclusive prices)",
        "seed": seed,
        "files": sorted(files),
    }
    (directory / "SAMPLE_DATA_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
