# Retail Sales Analytics Platform

![Retail Sales Analytics Platform](assets/banner.svg)

An end-to-end retail analytics platform for Australian stores: CSV
ingestion with validation and quarantine, a SQLite warehouse, a KPI
engine (revenue, AOV, conversion, margin, category/store/channel
performance), customer cohort and RFM segmentation, inventory turnover,
revenue forecasting, a REST API, a self-contained HTML report, and a
TypeScript/React dashboard.

All amounts are **AUD**; revenue is **GST-inclusive** unless a field says
`ex_gst`. All bundled data is **synthetic sample data** (invented
customers, stores and orders) — see
[`data/README.md`](data/README.md). The Python core uses only the
standard library, so it runs anywhere Python 3.11+ does with no installs.

![Dashboard mockup](assets/dashboard-mockup.svg)

## What it does

| Area | Detail |
| --- | --- |
| **Ingestion** | Sales, traffic (sessions) and inventory CSVs. Cleaning: whitespace, state/channel aliases (`E-commerce` → `online`, `Victoria` → `VIC`), SKU/store upper-casing, `$`/comma stripping, ISO and `DD/MM/YYYY` dates. Invalid rows are **quarantined with reasons**, never silently dropped. Re-ingesting is an idempotent upsert. |
| **Warehouse** | SQLite schema with indexes, ingestion audit trail and quarantine table ([`sql/schema.sql`](sql/schema.sql)); money stored exactly via `Decimal`. |
| **KPIs** | Revenue inc./ex GST and GST collected, discounts, refunds/return rate, gross profit and margin, orders, units, **average order value**, items per order, **conversion rate** (orders ÷ sessions), revenue per customer. |
| **Performance breakdowns** | Category, store, channel, state and weekday — each with revenue share, orders, AOV and margin; monthly/daily trends with month-on-month change; top products. |
| **Customers** | Repeat-customer rate, average customer value, **monthly acquisition cohorts** with retention by period, and **RFM segmentation** (quintile scores → Champions, Loyal, At risk, Hibernating, …). |
| **Inventory** | Stock value at cost, **inventory turnover**, days-of-stock estimate and low-stock lines against reorder points. |
| **Forecasting** | 3-month moving average blended 50/50 with a least-squares linear trend, plus a hold-out **backtest MAPE** so accuracy is always shown. |
| **Outputs** | CLI (JSON), REST API, single-file HTML report with inline SVG charts (works offline/prints), SQL analytics queries, and a React dashboard. |

## Architecture

![Architecture](assets/architecture.svg)

```text
src/retail_analytics/
  models.py        Sale/Traffic/Inventory records, Decimal money, GST helpers
  validation.py    CSV cleaning + validation rules, quarantine reasons
  ingestion.py     read → validate → warehouse upsert pipeline
  warehouse.py     SQLite schema, upserts, filtered reads, audit tables
  kpis.py          headline KPIs, breakdowns, cohorts, inventory, full payload
  segmentation.py  RFM quintile scoring and segment naming
  forecasting.py   moving average + linear trend blend, backtest MAPE
  charts.py        server-side inline SVG bar/line/donut charts
  reporting.py     self-contained HTML report renderer
  api.py           stdlib REST API (optional bearer token)
  cli.py           generate-sample / ingest / analyze / report / serve
  sample_data.py   deterministic, labelled synthetic data generator
sql/               schema.sql + analytics_queries.sql (14 analyst queries)
dashboard/         TypeScript + React dashboard (typed API contract)
tests/             unittest suite (validation, KPIs, RFM, forecast, API, CLI)
docs/              data dictionary and architecture notes
```

Design notes and honest scaling limits are in
[`docs/architecture.md`](docs/architecture.md); column and KPI definitions
are in [`docs/data-dictionary.md`](docs/data-dictionary.md).

## Quick start

Requires Python 3.11+. No dependencies to install.

```bash
git clone https://github.com/aryangupta-au/retail-sales-analytics-platform.git
cd retail-sales-analytics-platform
export PYTHONPATH=src

# 1. Ingest the bundled synthetic sample data
python -m retail_analytics --db retail_warehouse.db ingest \
  --sales data/sample/sample_sales.csv \
  --traffic data/sample/sample_traffic.csv \
  --inventory data/sample/sample_inventory.csv
# sales: accepted=1513 quarantined=0 · traffic: accepted=6570 · inventory: accepted=96

# 2. Print the full KPI analysis as JSON (or --out analysis.json)
python -m retail_analytics --db retail_warehouse.db analyze

# 3. Render the HTML report and open it in a browser
python -m retail_analytics --db retail_warehouse.db report --out retail_report.html

# 4. Or serve the REST API
python -m retail_analytics --db retail_warehouse.db serve --port 8000
curl http://127.0.0.1:8000/api/kpis
```

Generate a fresh synthetic dataset any time (seeded and reproducible):

```bash
python -m retail_analytics generate-sample --out data/sample --orders 900 --seed 42
```

### Sample output (synthetic data, seed 42)

| Metric | Value |
| --- | --- |
| Revenue (inc. GST) | $221,254.70 |
| Revenue (ex GST) / GST collected | $201,140.80 / $20,113.90 |
| Orders / customers | 883 / 271 |
| Average order value | $250.57 |
| Conversion rate | 1.67% (52,791 sessions) |
| Gross margin | 49.44% |
| Repeat customer rate | 60.52% |
| Inventory turnover | 2.40× |
| Forecast (Jul–Sep 2026) | $21,945 / $22,384 / $22,823 per month, backtest MAPE 32.64% |

These figures describe the synthetic generator's output only — they are
not real trading results. The MAPE is reported honestly: monthly sample
revenue is noisy and the forecast does not model seasonality.

## CLI reference

```text
retail-analytics [--db PATH] <command>

  generate-sample [--out DIR] [--orders N] [--seed N]
  ingest [--sales CSV] [--traffic CSV] [--inventory CSV]
  analyze [--store STORE_ID] [--channel in-store|online|click-and-collect]
          [--out analysis.json]
  report [--out retail_report.html] [--title TITLE] [--data-label LABEL]
  serve [--host 127.0.0.1] [--port 8000]
```

Installing the package (`pip install .`) provides the `retail-analytics`
console script; `python -m retail_analytics` works without installing.

## REST API

| Endpoint | Description |
| --- | --- |
| `GET /health` | Status and warehouse row counts |
| `GET /api/kpis` | Headline KPIs |
| `GET /api/categories` · `/api/stores` · `/api/channels` · `/api/states` | Performance breakdowns |
| `GET /api/trend` | Monthly trend + forecast |
| `GET /api/cohorts` · `/api/rfm` | Cohort retention · RFM segments |
| `GET /api/products?limit=10` | Top products by revenue |
| `GET /api/inventory` | Turnover and low-stock lines |
| `GET /api/analysis` | Full payload (what the dashboard consumes) |
| `GET /api/report` | Self-contained HTML report |
| `POST /api/ingest?kind=sales\|traffic\|inventory` | Ingest a CSV request body |

Filters: `?store=MEL01&channel=online&from=2026-01-01&to=2026-03-31`.
If the `RETAIL_API_TOKEN` environment variable is set, `/api` routes
require `Authorization: Bearer <token>`; no token is bundled or defaulted.

## Dashboard (TypeScript + React)

```bash
python -m retail_analytics --db retail_warehouse.db serve --port 8000
cd dashboard && npm install && npm run dev
```

Components: KPI cards, SVG category chart, trend chart with dashed
forecast, store league table and RFM panel, with a channel filter.
`dashboard/src/lib/types.ts` mirrors the API payload field-for-field.

## Docker

```bash
docker compose up --build
curl http://127.0.0.1:8000/health
```

The image seeds its warehouse from the labelled synthetic sample data at
build time so the API serves demo numbers immediately.

## SQL analytics

[`sql/analytics_queries.sql`](sql/analytics_queries.sql) contains 14
queries that reproduce the headline numbers directly in SQL — monthly
trend with `LAG()` month-on-month change, category margin, store
conversion, RFM base table, cohorts, returns/discount rates, low stock
and turnover — so Python and SQL definitions can be cross-checked.

## Testing

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The suite covers money/GST arithmetic, every validation rule and
quarantine path, KPI definitions against hand-checked fixtures, cohort
retention across a year boundary, RFM scoring/segments, forecast and
backtest behaviour, warehouse upsert idempotency, API routes/auth/errors,
HTML report rendering/escaping, and an end-to-end CLI flow. GitHub
Actions CI (`.github/workflows/ci.yml`) runs the tests on Python 3.11 and
3.12 plus a sample-pipeline smoke test.

## Tech stack

- **Python 3.11+** (standard library only): `csv`, `sqlite3`, `decimal`,
  `http.server`, `argparse`, `unittest`
- **SQL**: SQLite warehouse schema, indexes, views, window functions
- **TypeScript + React + Vite**: typed dashboard with hand-rolled SVG charts
- **Docker / docker-compose**, **GitHub Actions CI**

## What I learned

- Money must be `Decimal` from parse to output; storing it as TEXT in
  SQLite preserves exactness that REAL columns would lose.
- GST-inclusive pricing changes every margin definition — profit has to be
  computed on GST-exclusive revenue, and field names should say which
  basis they use.
- A quarantine table beats failing the whole load or silently dropping
  rows: data-quality problems become visible and countable.
- Forecasts should ship with their backtest error attached; a number
  without an accuracy signal invites false confidence.
- Keeping KPI logic as pure functions lets CLI, API, HTML and tests share
  one definition — and SQL queries can then be checked against it.

## Honest limits

- Sample data is synthetic; nothing here is a real retailer's trading data.
- Inventory turnover uses the latest snapshot only (labelled in output);
  production would average several snapshots.
- The forecast is a transparent moving-average/trend blend, not machine
  learning, and does not model seasonality or promotions.
- SQLite + single-process HTTP server suit demo/small-retailer scale;
  the PostgreSQL/WSGI scaling path is documented in
  [`docs/architecture.md`](docs/architecture.md).
- Auth is one optional bearer token; there are no user accounts or roles.

## Licence

MIT — see [`LICENSE`](LICENSE).
