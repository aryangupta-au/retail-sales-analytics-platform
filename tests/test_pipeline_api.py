import json
import tempfile
import unittest
from pathlib import Path

from retail_analytics.api import AnalyticsService
from retail_analytics.charts import bar_chart, donut_chart, line_chart
from retail_analytics.cli import main as cli_main
from retail_analytics.ingestion import ingest_csv_text
from retail_analytics.kpis import full_analysis
from retail_analytics.reporting import render_html_report
from retail_analytics.sample_data import (
    generate_inventory_csv,
    generate_sales_csv,
    generate_traffic_csv,
    write_sample_dataset,
)
from retail_analytics.warehouse import Warehouse
from helpers import SALES_CSV, sample_inventory, sample_records, sample_traffic

BAD_SALES_CSV = SALES_CSV + (
    "L3,O3,2026-01-06,C3,MEL01,Melbourne Central,VIC,online,Apparel,"
    "APP-001,Jumper,0,110,0,50,no\n"
    "L1,O4,2026-01-07,C4,MEL01,Melbourne Central,VIC,online,Apparel,"
    "APP-001,Jumper,1,110,0,50,no\n"
)


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.warehouse = Warehouse(":memory:")

    def tearDown(self):
        self.warehouse.close()

    def test_ingest_and_read_back(self):
        report = ingest_csv_text(self.warehouse, SALES_CSV, "sales", "test")
        self.assertEqual(report.accepted, 2)
        self.assertEqual(report.quarantined, 0)
        records = self.warehouse.sales()
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].store_id, "MEL01")

    def test_quarantined_rows_are_audited(self):
        report = ingest_csv_text(self.warehouse, BAD_SALES_CSV, "sales", "test")
        self.assertEqual(report.accepted, 2)
        self.assertEqual(report.quarantined, 2)
        counts = self.warehouse.counts()
        self.assertEqual(counts["quarantine"], 2)
        self.assertEqual(counts["ingestion_runs"], 1)

    def test_reingest_is_idempotent_upsert(self):
        ingest_csv_text(self.warehouse, SALES_CSV, "sales", "test")
        ingest_csv_text(self.warehouse, SALES_CSV, "sales", "test")
        self.assertEqual(self.warehouse.counts()["sales"], 2)

    def test_filters(self):
        ingest_csv_text(self.warehouse, SALES_CSV, "sales", "test")
        self.assertEqual(len(self.warehouse.sales(store_id="syd01")), 1)
        self.assertEqual(len(self.warehouse.sales(channel="online")), 1)

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            ingest_csv_text(self.warehouse, SALES_CSV, "payroll", "test")

    def test_missing_columns_rejected(self):
        with self.assertRaises(ValueError):
            ingest_csv_text(self.warehouse, "a,b\n1,2\n", "sales", "test")


class SampleDataTests(unittest.TestCase):
    def test_generator_is_deterministic(self):
        self.assertEqual(generate_sales_csv(orders=20, seed=7),
                         generate_sales_csv(orders=20, seed=7))

    def test_generated_data_ingests_cleanly(self):
        warehouse = Warehouse(":memory:")
        sales = ingest_csv_text(warehouse, generate_sales_csv(orders=120),
                                "sales", "sample")
        traffic = ingest_csv_text(warehouse, generate_traffic_csv(days=30),
                                  "traffic", "sample")
        inventory = ingest_csv_text(warehouse, generate_inventory_csv(),
                                    "inventory", "sample")
        self.assertEqual(sales.quarantined, 0)
        self.assertGreater(sales.accepted, 120)
        self.assertEqual(traffic.quarantined, 0)
        self.assertEqual(inventory.accepted, 6 * 16)
        warehouse.close()

    def test_manifest_labels_synthetic(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = write_sample_dataset(tmp, orders=10)
            self.assertIn("SYNTHETIC", manifest["data_classification"])
            self.assertTrue((Path(tmp) / "SAMPLE_DATA_MANIFEST.json").exists())


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.warehouse = Warehouse(":memory:")
        ingest_csv_text(self.warehouse, generate_sales_csv(orders=150),
                        "sales", "sample")
        ingest_csv_text(self.warehouse, generate_traffic_csv(days=60),
                        "traffic", "sample")
        self.service = AnalyticsService(self.warehouse, token="")

    def tearDown(self):
        self.warehouse.close()

    def get(self, path, service=None):
        status, content_type, payload = (service or self.service).handle("GET", path)
        return status, content_type, payload

    def test_health(self):
        status, _ct, payload = self.get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload)["status"], "ok")

    def test_kpis_endpoint(self):
        status, _ct, payload = self.get("/api/kpis")
        body = json.loads(payload)
        self.assertEqual(status, 200)
        self.assertGreater(body["revenue_aud"], 0)
        self.assertGreater(body["orders"], 0)

    def test_analysis_endpoint_shape(self):
        _s, _ct, payload = self.get("/api/analysis?channel=online")
        body = json.loads(payload)
        self.assertEqual(body["currency"], "AUD")
        self.assertIn("rfm", body)

    def test_products_limit(self):
        _s, _ct, payload = self.get("/api/products?limit=3")
        self.assertLessEqual(len(json.loads(payload)), 3)

    def test_report_endpoint_is_html(self):
        status, content_type, payload = self.get("/api/report")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"Synthetic sample data", payload)

    def test_unknown_route_404(self):
        status, _ct, _p = self.get("/api/nope")
        self.assertEqual(status, 404)

    def test_token_required_when_configured(self):
        service = AnalyticsService(self.warehouse, token="test-token")
        status, _ct, _p = self.get("/api/kpis", service)
        self.assertEqual(status, 401)
        status, _ct, payload = service.handle(
            "GET", "/api/kpis", {"Authorization": "Bearer test-token"})
        self.assertEqual(status, 200)

    def test_post_ingest(self):
        status, _ct, payload = self.service.handle(
            "POST", "/api/ingest?kind=sales", {}, SALES_CSV.encode())
        self.assertEqual(status, 201)
        self.assertEqual(json.loads(payload)["accepted"], 2)

    def test_bad_date_filter_400(self):
        status, _ct, _p = self.get("/api/kpis?from=not-a-date")
        self.assertEqual(status, 400)


class ReportAndChartTests(unittest.TestCase):
    def setUp(self):
        self.analysis = full_analysis(sample_records(), sample_traffic(),
                                      sample_inventory())

    def test_report_contains_kpis_and_charts(self):
        html = render_html_report(self.analysis)
        self.assertIn("$288.00", html)
        self.assertIn("<svg", html)
        self.assertIn("RFM customer segments", html)
        self.assertIn("GST-inclusive", html)

    def test_report_escapes_title(self):
        html = render_html_report(self.analysis, title="<script>x</script>")
        self.assertNotIn("<script>x</script>", html)

    def test_bar_chart_empty(self):
        self.assertIn("No data", bar_chart([], "a", "b"))

    def test_line_chart_with_forecast(self):
        svg = line_chart(
            [{"month": "2026-01", "revenue_aud": 100.0}],
            "month", "revenue_aud",
            [{"month": "2026-02", "forecast_revenue_aud": 120.0}])
        self.assertIn("stroke-dasharray", svg)

    def test_donut_chart_legend(self):
        html = donut_chart(
            [{"channel": "online", "revenue_aud": 75.0},
             {"channel": "in-store", "revenue_aud": 25.0}],
            "channel", "revenue_aud")
        self.assertIn("75.0%", html)


class CliTests(unittest.TestCase):
    def test_end_to_end_cli_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db = str(tmp_path / "warehouse.db")
            sample_dir = tmp_path / "sample"
            self.assertEqual(cli_main(
                ["--db", db, "generate-sample", "--out", str(sample_dir),
                 "--orders", "80"]), 0)
            self.assertEqual(cli_main(
                ["--db", db, "ingest",
                 "--sales", str(sample_dir / "sample_sales.csv"),
                 "--traffic", str(sample_dir / "sample_traffic.csv"),
                 "--inventory", str(sample_dir / "sample_inventory.csv")]), 0)
            analysis_path = tmp_path / "analysis.json"
            self.assertEqual(cli_main(
                ["--db", db, "analyze", "--out", str(analysis_path)]), 0)
            analysis = json.loads(analysis_path.read_text())
            self.assertGreater(analysis["kpis"]["orders"], 0)
            report_path = tmp_path / "report.html"
            self.assertEqual(cli_main(
                ["--db", db, "report", "--out", str(report_path)]), 0)
            self.assertIn("Retail Sales Analytics Report",
                          report_path.read_text())

    def test_ingest_without_files_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                cli_main(["--db", str(Path(tmp) / "x.db"), "ingest"]), 2)


if __name__ == "__main__":
    unittest.main()
