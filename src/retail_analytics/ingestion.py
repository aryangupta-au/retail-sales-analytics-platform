"""CSV ingestion pipeline: read -> validate/clean -> warehouse upsert."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path

from . import validation as v
from .warehouse import Warehouse


@dataclass
class IngestReport:
    kind: str
    source: str
    accepted: int
    quarantined: int
    quarantine_reasons: list[str]
    run_id: int

    def as_dict(self) -> dict:
        return {
            "kind": self.kind, "source": self.source, "accepted": self.accepted,
            "quarantined": self.quarantined,
            "quarantine_reasons": self.quarantine_reasons, "run_id": self.run_id,
        }


_PARSERS = {
    "sales": (v.SALES_COLUMNS, v.parse_sale_row, lambda r: r.line_id),
    "traffic": (v.TRAFFIC_COLUMNS, v.parse_traffic_row,
                lambda r: (r.traffic_date, r.store_id, r.channel)),
    "inventory": (v.INVENTORY_COLUMNS, v.parse_inventory_row,
                  lambda r: (r.snapshot_date, r.store_id, r.product_sku)),
}


def ingest_csv_text(warehouse: Warehouse, text: str, kind: str, source: str) -> IngestReport:
    if kind not in _PARSERS:
        raise ValueError(f"unknown ingest kind: {kind!r} (expected sales, traffic or inventory)")
    columns, parser, dedupe_key = _PARSERS[kind]
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    v.require_columns(reader.fieldnames, columns, kind)
    result = v.validate_rows(list(reader), parser, dedupe_key=dedupe_key)
    upsert = {
        "sales": warehouse.upsert_sales,
        "traffic": warehouse.upsert_traffic,
        "inventory": warehouse.upsert_inventory,
    }[kind]
    run_id = upsert(result.records, source, result.quarantined)
    return IngestReport(
        kind=kind, source=source, accepted=result.accepted,
        quarantined=result.rejected,
        quarantine_reasons=[q["reason"] for q in result.quarantined],
        run_id=run_id,
    )


def ingest_csv_file(warehouse: Warehouse, path: str | Path, kind: str) -> IngestReport:
    path = Path(path)
    return ingest_csv_text(warehouse, path.read_text(encoding="utf-8-sig"), kind, str(path))
