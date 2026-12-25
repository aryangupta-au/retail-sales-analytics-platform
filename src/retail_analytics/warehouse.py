"""SQLite warehouse: schema, upserts and record retrieval.

SQLite keeps the whole platform runnable with zero infrastructure while the
schema (see ``sql/schema.sql``) mirrors what would be deployed to
PostgreSQL in production: typed columns, primary keys, indexes on the
dimensions analysts filter by, and an ingestion audit trail.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from .models import InventoryRecord, SaleRecord, TrafficRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    line_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    order_date TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    store_name TEXT NOT NULL,
    state TEXT NOT NULL,
    channel TEXT NOT NULL,
    category TEXT NOT NULL,
    product_sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_aud TEXT NOT NULL,
    discount_aud TEXT NOT NULL,
    unit_cost_aud TEXT NOT NULL,
    returned INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sales_order_date ON sales(order_date);
CREATE INDEX IF NOT EXISTS idx_sales_store ON sales(store_id);
CREATE INDEX IF NOT EXISTS idx_sales_customer ON sales(customer_id);
CREATE INDEX IF NOT EXISTS idx_sales_category ON sales(category);
CREATE INDEX IF NOT EXISTS idx_sales_order ON sales(order_id);

CREATE TABLE IF NOT EXISTS traffic (
    traffic_date TEXT NOT NULL,
    store_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    sessions INTEGER NOT NULL,
    PRIMARY KEY (traffic_date, store_id, channel)
);

CREATE TABLE IF NOT EXISTS inventory (
    snapshot_date TEXT NOT NULL,
    store_id TEXT NOT NULL,
    product_sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    units_on_hand INTEGER NOT NULL,
    unit_cost_aud TEXT NOT NULL,
    reorder_point INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_date, store_id, product_sku)
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    source TEXT NOT NULL,
    kind TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    quarantined INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES ingestion_runs(run_id),
    line_number INTEGER NOT NULL,
    reason TEXT NOT NULL,
    raw_row TEXT NOT NULL
);
"""


class Warehouse:
    """Thin, explicit wrapper around a SQLite database file (or :memory:)."""

    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Warehouse":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- writes ---------------------------------------------------------
    def _log_run(self, source: str, kind: str, accepted: int, quarantined: list[dict]) -> int:
        cursor = self.conn.execute(
            "INSERT INTO ingestion_runs (started_at, source, kind, accepted, quarantined)"
            " VALUES (?, ?, ?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), source, kind, accepted, len(quarantined)),
        )
        run_id = int(cursor.lastrowid)
        self.conn.executemany(
            "INSERT INTO quarantine (run_id, line_number, reason, raw_row) VALUES (?, ?, ?, ?)",
            [
                (run_id, q["line_number"], q["reason"], json.dumps(q["row"], default=str))
                for q in quarantined
            ],
        )
        return run_id

    def upsert_sales(self, records: list[SaleRecord], source: str,
                     quarantined: list[dict] | None = None) -> int:
        """Insert or replace sales lines by line_id (idempotent re-ingest)."""
        self.conn.executemany(
            """INSERT INTO sales VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(line_id) DO UPDATE SET
                 order_id=excluded.order_id, order_date=excluded.order_date,
                 customer_id=excluded.customer_id, store_id=excluded.store_id,
                 store_name=excluded.store_name, state=excluded.state,
                 channel=excluded.channel, category=excluded.category,
                 product_sku=excluded.product_sku, product_name=excluded.product_name,
                 quantity=excluded.quantity, unit_price_aud=excluded.unit_price_aud,
                 discount_aud=excluded.discount_aud, unit_cost_aud=excluded.unit_cost_aud,
                 returned=excluded.returned""",
            [
                (r.line_id, r.order_id, r.order_date.isoformat(), r.customer_id,
                 r.store_id, r.store_name, r.state, r.channel, r.category,
                 r.product_sku, r.product_name, r.quantity, str(r.unit_price_aud),
                 str(r.discount_aud), str(r.unit_cost_aud), int(r.returned))
                for r in records
            ],
        )
        run_id = self._log_run(source, "sales", len(records), quarantined or [])
        self.conn.commit()
        return run_id

    def upsert_traffic(self, records: list[TrafficRecord], source: str,
                       quarantined: list[dict] | None = None) -> int:
        self.conn.executemany(
            """INSERT INTO traffic VALUES (?,?,?,?)
               ON CONFLICT(traffic_date, store_id, channel)
               DO UPDATE SET sessions=excluded.sessions""",
            [(r.traffic_date.isoformat(), r.store_id, r.channel, r.sessions) for r in records],
        )
        run_id = self._log_run(source, "traffic", len(records), quarantined or [])
        self.conn.commit()
        return run_id

    def upsert_inventory(self, records: list[InventoryRecord], source: str,
                         quarantined: list[dict] | None = None) -> int:
        self.conn.executemany(
            """INSERT INTO inventory VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(snapshot_date, store_id, product_sku) DO UPDATE SET
                 product_name=excluded.product_name, category=excluded.category,
                 units_on_hand=excluded.units_on_hand,
                 unit_cost_aud=excluded.unit_cost_aud,
                 reorder_point=excluded.reorder_point""",
            [
                (r.snapshot_date.isoformat(), r.store_id, r.product_sku, r.product_name,
                 r.category, r.units_on_hand, str(r.unit_cost_aud), r.reorder_point)
                for r in records
            ],
        )
        run_id = self._log_run(source, "inventory", len(records), quarantined or [])
        self.conn.commit()
        return run_id

    # -- reads ----------------------------------------------------------
    def sales(self, *, date_from: date | None = None, date_to: date | None = None,
              store_id: str | None = None, channel: str | None = None) -> list[SaleRecord]:
        query, params = "SELECT * FROM sales WHERE 1=1", []
        if date_from:
            query += " AND order_date >= ?"; params.append(date_from.isoformat())
        if date_to:
            query += " AND order_date <= ?"; params.append(date_to.isoformat())
        if store_id:
            query += " AND store_id = ?"; params.append(store_id.upper())
        if channel:
            query += " AND channel = ?"; params.append(channel)
        query += " ORDER BY order_date, order_id, line_id"
        return [
            SaleRecord(
                line_id=r["line_id"], order_id=r["order_id"],
                order_date=date.fromisoformat(r["order_date"]),
                customer_id=r["customer_id"], store_id=r["store_id"],
                store_name=r["store_name"], state=r["state"], channel=r["channel"],
                category=r["category"], product_sku=r["product_sku"],
                product_name=r["product_name"], quantity=r["quantity"],
                unit_price_aud=Decimal(r["unit_price_aud"]),
                discount_aud=Decimal(r["discount_aud"]),
                unit_cost_aud=Decimal(r["unit_cost_aud"]),
                returned=bool(r["returned"]),
            )
            for r in self.conn.execute(query, params)
        ]

    def traffic(self) -> list[TrafficRecord]:
        return [
            TrafficRecord(date.fromisoformat(r["traffic_date"]), r["store_id"],
                          r["channel"], r["sessions"])
            for r in self.conn.execute("SELECT * FROM traffic ORDER BY traffic_date")
        ]

    def inventory(self, *, latest_only: bool = True) -> list[InventoryRecord]:
        query = "SELECT * FROM inventory"
        if latest_only:
            query += " WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM inventory)"
        query += " ORDER BY store_id, product_sku"
        return [
            InventoryRecord(
                snapshot_date=date.fromisoformat(r["snapshot_date"]),
                store_id=r["store_id"], product_sku=r["product_sku"],
                product_name=r["product_name"], category=r["category"],
                units_on_hand=r["units_on_hand"],
                unit_cost_aud=Decimal(r["unit_cost_aud"]),
                reorder_point=r["reorder_point"],
            )
            for r in self.conn.execute(query)
        ]

    def counts(self) -> dict[str, int]:
        result = {}
        for table in ("sales", "traffic", "inventory", "ingestion_runs", "quarantine"):
            result[table] = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return result
