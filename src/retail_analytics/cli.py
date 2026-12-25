"""Command-line interface: generate-sample / ingest / analyze / report / serve."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import serve
from .ingestion import ingest_csv_file
from .kpis import full_analysis
from .reporting import render_html_report
from .sample_data import write_sample_dataset
from .warehouse import Warehouse

DEFAULT_DB = "retail_warehouse.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="retail-analytics",
        description="Retail sales analytics: ingest CSVs, compute KPIs, "
                    "segment customers, forecast revenue and render reports. "
                    "All amounts AUD; revenue GST-inclusive unless stated.")
    parser.add_argument("--db", default=DEFAULT_DB,
                        help=f"SQLite warehouse path (default {DEFAULT_DB})")
    sub = parser.add_subparsers(dest="command", required=True)

    sample = sub.add_parser("generate-sample",
                            help="write labelled synthetic sample CSVs")
    sample.add_argument("--out", default="data/sample")
    sample.add_argument("--orders", type=int, default=900)
    sample.add_argument("--seed", type=int, default=42)

    ingest = sub.add_parser("ingest", help="validate and load CSV files")
    ingest.add_argument("--sales", help="sales CSV path")
    ingest.add_argument("--traffic", help="traffic/sessions CSV path")
    ingest.add_argument("--inventory", help="inventory snapshot CSV path")

    analyze = sub.add_parser("analyze", help="print KPI analysis as JSON")
    analyze.add_argument("--store", help="filter to one store_id, e.g. MEL01")
    analyze.add_argument("--channel", choices=["in-store", "online", "click-and-collect"])
    analyze.add_argument("--out", help="write JSON to this file instead of stdout")

    report = sub.add_parser("report", help="render the HTML report")
    report.add_argument("--out", default="retail_report.html")
    report.add_argument("--title", default="Retail Sales Analytics Report")
    report.add_argument("--data-label", default="Synthetic sample data")

    server = sub.add_parser("serve", help="run the REST API")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8000)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "generate-sample":
        manifest = write_sample_dataset(args.out, orders=args.orders, seed=args.seed)
        print(f"Wrote synthetic sample dataset to {args.out}/ "
              f"({', '.join(manifest['files'])})")
        print(manifest["data_classification"])
        return 0

    with Warehouse(args.db) as warehouse:
        if args.command == "ingest":
            provided = [(kind, getattr(args, kind))
                        for kind in ("sales", "traffic", "inventory")
                        if getattr(args, kind)]
            if not provided:
                print("Nothing to ingest: pass --sales, --traffic and/or --inventory.",
                      file=sys.stderr)
                return 2
            for kind, path in provided:
                report = ingest_csv_file(warehouse, path, kind)
                print(f"{kind}: accepted={report.accepted} "
                      f"quarantined={report.quarantined} (run {report.run_id})")
                for reason in report.quarantine_reasons[:10]:
                    print(f"  quarantined: {reason}")
            return 0

        if args.command == "analyze":
            records = warehouse.sales(store_id=args.store, channel=args.channel)
            analysis = full_analysis(records, warehouse.traffic(),
                                     warehouse.inventory())
            text = json.dumps(analysis, indent=2)
            if args.out:
                Path(args.out).write_text(text + "\n", encoding="utf-8")
                print(f"Wrote analysis JSON to {args.out}")
            else:
                print(text)
            return 0

        if args.command == "report":
            analysis = full_analysis(warehouse.sales(), warehouse.traffic(),
                                     warehouse.inventory())
            html = render_html_report(analysis, title=args.title,
                                      data_label=args.data_label)
            Path(args.out).write_text(html, encoding="utf-8")
            print(f"Wrote HTML report to {args.out} "
                  f"(revenue ${analysis['kpis']['revenue_aud']:,.2f} inc. GST, "
                  f"{analysis['kpis']['orders']:,} orders)")
            return 0

        if args.command == "serve":
            serve(warehouse, host=args.host, port=args.port)
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
