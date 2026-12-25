# Architecture notes

![Architecture](../assets/architecture.svg)

## Design choices

- **Standard library only for the core.** The pipeline, warehouse, KPI
  engine, API and HTML report run on a bare Python 3.11+ install — no
  `pip install` step, which keeps CI fast and the project easy to audit.
  The trade-off is hand-rolled HTTP routing and SVG charts instead of
  Flask/Plotly; both are small, tested modules here.
- **Decimal money everywhere.** Prices, discounts and costs are
  `decimal.Decimal` from CSV parse to KPI output, and are stored as TEXT
  in SQLite so they round-trip exactly. Floats only appear in final
  JSON percentages/ratios.
- **Quarantine, never silent drops.** Invalid rows are stored with their
  line number and rejection reason, and every ingest writes an audit row.
  Analysts can see exactly what was excluded and why.
- **Idempotent upserts.** Re-running an ingest updates rows by primary key
  instead of duplicating them, so scheduled loads can be retried safely.
- **Pure KPI functions.** `kpis.py`, `segmentation.py` and
  `forecasting.py` take record lists and return plain dicts, so the CLI,
  API, HTML report and tests all share one definition of every metric.
  `sql/analytics_queries.sql` mirrors the same definitions in SQL.
- **Typed dashboard contract.** The TypeScript dashboard's `types.ts`
  mirrors the `/api/analysis` payload field-for-field, including the
  GST-inclusive naming, so front-end and back-end cannot drift silently.

## Scaling path (honest limits)

SQLite and a single-process `http.server` suit a portfolio/demo scale and
small retailers. A production deployment would move the warehouse to
PostgreSQL (schema notes in `sql/schema.sql`), run the API behind a real
WSGI/ASGI server, schedule ingestion with a job runner, average multiple
inventory snapshots for turnover, and add seasonality to the forecast.
Authentication is a single optional bearer token (`RETAIL_API_TOKEN`);
per-user accounts and roles are out of scope.
