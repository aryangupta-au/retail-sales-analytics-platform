# Data dictionary

All money is **AUD**. Sale prices are **GST-inclusive** (Australian retail
convention); unit costs are GST-exclusive. GST component of a GST-inclusive
amount is `amount / 11` at the standard 10% rate.

## Sales CSV (`--sales`)

| Column | Type | Notes |
| --- | --- | --- |
| `line_id` | string, unique | Primary key; re-ingesting the same `line_id` updates the row (idempotent). |
| `order_id` | string | An order may have several lines. |
| `order_date` | date | `YYYY-MM-DD` or Australian `DD/MM/YYYY`. |
| `customer_id` | string | Stable customer identifier (no names/emails needed). |
| `store_id` / `store_name` | string | Store code is upper-cased during cleaning. |
| `state` | enum | NSW, VIC, QLD, SA, WA, TAS, NT, ACT (full names accepted). |
| `channel` | enum | `in-store`, `online`, `click-and-collect` (common aliases accepted). |
| `category` | string | Title-cased during cleaning. |
| `product_sku` / `product_name` | string | SKU is upper-cased. |
| `quantity` | positive integer | Returns are flagged, not negative quantities. |
| `unit_price_aud` | decimal ≥ 0 | GST-inclusive. `$` and commas are stripped. |
| `discount_aud` | decimal ≥ 0 | Line-level discount; cannot exceed line gross. |
| `unit_cost_aud` | decimal ≥ 0 | GST-exclusive cost for margin/COGS. |
| `returned` | yes/no | Returned lines count as negative revenue/units. |
| `currency` | optional | If present it must be `AUD`. |

## Traffic CSV (`--traffic`)

| Column | Type | Notes |
| --- | --- | --- |
| `traffic_date` | date | Day of the session count. |
| `store_id` | string | Matches sales `store_id`. |
| `channel` | enum | Same channel values as sales. |
| `sessions` | integer ≥ 0 | Footfall (in-store) or sessions (online); conversion = orders / sessions. |

## Inventory CSV (`--inventory`)

| Column | Type | Notes |
| --- | --- | --- |
| `snapshot_date` | date | Reporting uses the latest snapshot. |
| `store_id`, `product_sku` | string | Composite key with snapshot date. |
| `product_name`, `category` | string | Display fields. |
| `units_on_hand` | integer ≥ 0 | Stock at snapshot. |
| `unit_cost_aud` | decimal ≥ 0 | GST-exclusive; stock value = units × cost. |
| `reorder_point` | integer ≥ 0 | Lines at/below this are flagged low stock. |

## Derived KPI definitions

- **Net revenue** — Σ (unit price × quantity − discount), returns negative, GST-inclusive.
- **Average order value (AOV)** — net revenue / distinct orders with at least one kept line.
- **Conversion rate** — distinct orders / sessions (requires traffic data).
- **Gross margin %** — (GST-exclusive revenue − COGS) / GST-exclusive revenue.
- **Repeat rate** — customers with >1 order / all customers.
- **Cohort retention** — share of a first-purchase-month cohort ordering again N months later.
- **RFM** — quintile scores (1–5) for recency (days since last order, inverted),
  frequency (orders) and monetary (net spend); mapped to named segments.
- **Inventory turnover** — COGS / stock value at cost (latest snapshot; an
  approximation until multiple snapshots are averaged).
- **Forecast** — 3-month moving average blended 50/50 with a least-squares
  linear trend, with a hold-out backtest MAPE.
