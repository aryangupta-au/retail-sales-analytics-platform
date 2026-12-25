"""REST API over the KPI engine using only the standard library.

Endpoints
---------
GET  /health                 service status and warehouse row counts
GET  /api/kpis               headline KPIs (supports ?store=&channel=&from=&to=)
GET  /api/categories         category performance
GET  /api/stores             store performance incl. conversion
GET  /api/channels           channel performance incl. conversion
GET  /api/trend              monthly trend + forecast
GET  /api/cohorts            cohort retention
GET  /api/rfm                RFM segments
GET  /api/products?limit=10  top products
GET  /api/inventory          turnover + low stock
GET  /api/analysis           full payload (what the dashboard consumes)
GET  /api/report             self-contained HTML report
POST /api/ingest?kind=sales  ingest a CSV body (text/csv)

If the ``RETAIL_API_TOKEN`` environment variable is set, every /api route
requires ``Authorization: Bearer <token>``. No token is bundled or defaulted.
"""

from __future__ import annotations

import json
import os
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .ingestion import ingest_csv_text
from .kpis import full_analysis
from .reporting import render_html_report
from .warehouse import Warehouse


def _parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


class AnalyticsService:
    """Transport-independent request handling, unit-testable without sockets."""

    def __init__(self, warehouse: Warehouse, token: str | None = None):
        self.warehouse = warehouse
        self.token = token if token is not None else os.environ.get("RETAIL_API_TOKEN")

    def authorised(self, headers: dict) -> bool:
        if not self.token:
            return True
        return headers.get("authorization", "") == f"Bearer {self.token}"

    def analysis(self, params: dict) -> dict:
        records = self.warehouse.sales(
            date_from=_parse_date(params.get("from")),
            date_to=_parse_date(params.get("to")),
            store_id=params.get("store"),
            channel=params.get("channel"),
        )
        return full_analysis(records, self.warehouse.traffic(),
                             self.warehouse.inventory())

    def handle(self, method: str, raw_path: str, headers: dict | None = None,
               body: bytes = b"") -> tuple[int, str, bytes]:
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        parsed = urlparse(raw_path)
        path = parsed.path.rstrip("/") or "/"
        params = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        def json_response(status: int, payload) -> tuple[int, str, bytes]:
            return status, "application/json", json.dumps(payload).encode()

        if path == "/health" and method == "GET":
            return json_response(200, {"status": "ok", "service": "retail-analytics",
                                       "warehouse_counts": self.warehouse.counts()})
        if not path.startswith("/api"):
            return json_response(404, {"error": "not found", "path": path})
        if not self.authorised(headers):
            return json_response(401, {"error": "unauthorised: bearer token required"})

        try:
            if method == "POST" and path == "/api/ingest":
                kind = params.get("kind", "sales")
                report = ingest_csv_text(self.warehouse, body.decode("utf-8-sig"),
                                         kind, source="api-upload")
                return json_response(201, report.as_dict())
            if method != "GET":
                return json_response(405, {"error": "method not allowed"})
            if path == "/api/report":
                html = render_html_report(self.analysis(params))
                return 200, "text/html; charset=utf-8", html.encode()
            analysis = self.analysis(params)
            routes = {
                "/api/kpis": analysis["kpis"],
                "/api/categories": analysis["categories"],
                "/api/stores": analysis["stores"],
                "/api/channels": analysis["channels"],
                "/api/states": analysis["states"],
                "/api/trend": {"monthly_trend": analysis["monthly_trend"],
                               "forecast": analysis["forecast"]},
                "/api/cohorts": analysis["cohorts"],
                "/api/rfm": analysis["rfm"],
                "/api/inventory": analysis["inventory"],
                "/api/analysis": analysis,
            }
            if path == "/api/products":
                limit = int(params.get("limit", "10"))
                return json_response(200, analysis["top_products"][: max(limit, 0)])
            if path in routes:
                return json_response(200, routes[path])
            return json_response(404, {"error": "not found", "path": path})
        except ValueError as exc:
            return json_response(400, {"error": str(exc)})


def make_handler(service: AnalyticsService):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            status, content_type, payload = service.handle(
                method, self.path, dict(self.headers), body)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):  # noqa: N802 - http.server API
            self._dispatch("GET")

        def do_POST(self):  # noqa: N802
            self._dispatch("POST")

        def do_OPTIONS(self):  # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format, *args):  # keep test/CLI output clean
            pass

    return Handler


def serve(warehouse: Warehouse, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), make_handler(AnalyticsService(warehouse)))
    print(f"Retail analytics API listening on http://{host}:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
