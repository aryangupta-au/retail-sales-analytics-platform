-- Retail Sales Analytics Platform — warehouse schema (SQLite dialect).
-- The same shape ports directly to PostgreSQL: swap TEXT money columns for
-- NUMERIC(12,2) and AUTOINCREMENT for GENERATED ALWAYS AS IDENTITY.
-- Money is stored as TEXT in SQLite so Decimal values round-trip exactly;
-- prices are GST-inclusive AUD, costs are GST-exclusive AUD.

CREATE TABLE IF NOT EXISTS sales (
    line_id        TEXT PRIMARY KEY,
    order_id       TEXT NOT NULL,
    order_date     TEXT NOT NULL,           -- ISO date YYYY-MM-DD
    customer_id    TEXT NOT NULL,
    store_id       TEXT NOT NULL,
    store_name     TEXT NOT NULL,
    state          TEXT NOT NULL CHECK (state IN
                     ('NSW','VIC','QLD','SA','WA','TAS','NT','ACT')),
    channel        TEXT NOT NULL CHECK (channel IN
                     ('in-store','online','click-and-collect')),
    category       TEXT NOT NULL,
    product_sku    TEXT NOT NULL,
    product_name   TEXT NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_aud TEXT NOT NULL,           -- GST-inclusive
    discount_aud   TEXT NOT NULL DEFAULT '0',
    unit_cost_aud  TEXT NOT NULL DEFAULT '0', -- GST-exclusive
    returned       INTEGER NOT NULL DEFAULT 0 CHECK (returned IN (0,1))
);
CREATE INDEX IF NOT EXISTS idx_sales_order_date ON sales(order_date);
CREATE INDEX IF NOT EXISTS idx_sales_store      ON sales(store_id);
CREATE INDEX IF NOT EXISTS idx_sales_customer   ON sales(customer_id);
CREATE INDEX IF NOT EXISTS idx_sales_category   ON sales(category);
CREATE INDEX IF NOT EXISTS idx_sales_order      ON sales(order_id);

CREATE TABLE IF NOT EXISTS traffic (
    traffic_date TEXT NOT NULL,
    store_id     TEXT NOT NULL,
    channel      TEXT NOT NULL,
    sessions     INTEGER NOT NULL CHECK (sessions >= 0),
    PRIMARY KEY (traffic_date, store_id, channel)
);

CREATE TABLE IF NOT EXISTS inventory (
    snapshot_date  TEXT NOT NULL,
    store_id       TEXT NOT NULL,
    product_sku    TEXT NOT NULL,
    product_name   TEXT NOT NULL,
    category       TEXT NOT NULL,
    units_on_hand  INTEGER NOT NULL CHECK (units_on_hand >= 0),
    unit_cost_aud  TEXT NOT NULL,
    reorder_point  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_date, store_id, product_sku)
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    source      TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('sales','traffic','inventory')),
    accepted    INTEGER NOT NULL,
    quarantined INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS quarantine (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER NOT NULL REFERENCES ingestion_runs(run_id),
    line_number INTEGER NOT NULL,
    reason      TEXT NOT NULL,
    raw_row     TEXT NOT NULL   -- JSON of the rejected CSV row
);

-- Convenience view: signed net revenue per line (returns negative).
CREATE VIEW IF NOT EXISTS v_sales_net AS
SELECT *,
       (CASE WHEN returned = 1 THEN -1 ELSE 1 END)
         * (CAST(unit_price_aud AS REAL) * quantity
            - CAST(discount_aud AS REAL)) AS net_revenue_aud
FROM sales;
