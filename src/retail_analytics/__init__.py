"""Retail Sales Analytics Platform.

A dependency-free (Python standard library) analytics pipeline for Australian
retail sales data: CSV ingestion and validation, a SQLite warehouse, a KPI
engine, RFM segmentation, cohort analysis, forecasting and reporting.

All bundled data is synthetic sample data. Amounts are AUD and, unless a
field name says otherwise, revenue figures are GST-inclusive.
"""

from .models import SaleRecord, TrafficRecord, InventoryRecord

__version__ = "1.0.0"
__all__ = ["SaleRecord", "TrafficRecord", "InventoryRecord", "__version__"]
