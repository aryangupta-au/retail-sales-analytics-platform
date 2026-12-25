import unittest
from datetime import date

from retail_analytics import kpis
from helpers import sale, sample_inventory, sample_records, sample_traffic


class HeadlineKpiTests(unittest.TestCase):
    def setUp(self):
        self.records = sample_records()
        self.result = kpis.headline_kpis(self.records, sample_traffic())

    def test_revenue_net_of_returns(self):
        # 200 + 33 + 55 + 110 - 110
        self.assertEqual(self.result["revenue_aud"], 288.00)

    def test_gst_split(self):
        self.assertAlmostEqual(self.result["gst_collected_aud"], 26.18, places=2)
        self.assertAlmostEqual(
            self.result["revenue_ex_gst_aud"] + self.result["gst_collected_aud"],
            self.result["revenue_aud"], places=2)

    def test_orders_exclude_return_only_order(self):
        self.assertEqual(self.result["orders"], 3)

    def test_average_order_value(self):
        self.assertEqual(self.result["average_order_value_aud"], 96.00)

    def test_units_sold_signed(self):
        self.assertEqual(self.result["units_sold"], 2 + 1 + 1 + 1 - 1)

    def test_conversion_rate(self):
        # 3 orders / 200 sessions
        self.assertEqual(self.result["conversion_rate_pct"], 1.5)

    def test_conversion_none_without_traffic(self):
        self.assertIsNone(kpis.headline_kpis(self.records)["conversion_rate_pct"])

    def test_refunds_and_discounts(self):
        self.assertEqual(self.result["refunds_aud"], 110.00)
        self.assertEqual(self.result["discounts_aud"], 20.00)

    def test_empty_records(self):
        result = kpis.headline_kpis([])
        self.assertEqual(result["orders"], 0)
        self.assertIsNone(result["average_order_value_aud"])
        self.assertIsNone(result["date_from"])

    def test_date_range(self):
        self.assertEqual(self.result["date_from"], "2026-01-05")
        self.assertEqual(self.result["date_to"], "2026-02-10")


class GroupPerformanceTests(unittest.TestCase):
    def setUp(self):
        self.records = sample_records()

    def test_category_ranking_and_share(self):
        rows = kpis.category_performance(self.records)
        self.assertEqual(rows[0]["category"], "Apparel")
        self.assertAlmostEqual(sum(r["revenue_share_pct"] for r in rows), 100.0, places=1)

    def test_store_conversion(self):
        rows = {r["store_id"]: r for r in kpis.store_performance(
            self.records, sample_traffic())}
        self.assertEqual(rows["MEL01"]["sessions"], 150)
        self.assertAlmostEqual(rows["MEL01"]["conversion_rate_pct"], 1.33, places=2)

    def test_channel_performance(self):
        rows = {r["channel"]: r for r in kpis.channel_performance(
            self.records, sample_traffic())}
        self.assertEqual(rows["in-store"]["revenue_aud"], 55.00)
        self.assertEqual(rows["online"]["orders"], 2)

    def test_state_performance(self):
        rows = {r["state"]: r for r in kpis.state_performance(self.records)}
        self.assertEqual(rows["NSW"]["revenue_aud"], 55.00)

    def test_monthly_trend_and_mom(self):
        rows = kpis.monthly_trend(self.records)
        self.assertEqual([r["month"] for r in rows], ["2026-01", "2026-02"])
        self.assertEqual(rows[0]["revenue_aud"], 288.00)
        self.assertEqual(rows[1]["revenue_aud"], 0.00)
        self.assertEqual(rows[1]["month_on_month_pct"], -100.0)

    def test_daily_trend_sorted(self):
        rows = kpis.daily_trend(self.records)
        self.assertEqual(rows[0]["date"], "2026-01-05")
        self.assertEqual(rows[0]["orders"], 1)

    def test_weekday_order(self):
        rows = kpis.weekday_performance(self.records)
        names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                 "Saturday", "Sunday"]
        self.assertEqual([r["weekday"] for r in rows],
                         sorted((r["weekday"] for r in rows), key=names.index))

    def test_top_products_limit(self):
        rows = kpis.top_products(self.records, limit=1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["product_sku"], "APP-001")


class CustomerAndInventoryTests(unittest.TestCase):
    def test_customer_summary_repeat_rate(self):
        result = kpis.customer_summary(sample_records())
        self.assertEqual(result["customers"], 2)
        self.assertEqual(result["repeat_customers"], 1)
        self.assertEqual(result["repeat_rate_pct"], 50.0)

    def test_customer_summary_empty(self):
        self.assertIsNone(kpis.customer_summary([])["repeat_rate_pct"])

    def test_cohort_retention(self):
        rows = kpis.cohort_analysis(sample_records())
        january = rows[0]
        self.assertEqual(january["cohort_month"], "2026-01")
        self.assertEqual(january["customers"], 2)
        self.assertEqual(january["retention_pct_by_period"][0], 100.0)
        self.assertEqual(january["retention_pct_by_period"][1], 50.0)

    def test_cohort_year_boundary(self):
        records = [
            sale("L1", "O1", date(2025, 12, 10), "C1"),
            sale("L2", "O2", date(2026, 1, 10), "C1"),
        ]
        rows = kpis.cohort_analysis(records)
        self.assertEqual(rows[0]["retention_pct_by_period"][1], 100.0)

    def test_inventory_turnover_and_low_stock(self):
        result = kpis.inventory_metrics(sample_records(), sample_inventory())
        self.assertEqual(result["stock_value_at_cost_aud"], 5 * 50 + 100 * 10)
        self.assertEqual(result["low_stock_lines"], 1)
        self.assertEqual(result["low_stock"][0]["product_sku"], "APP-001")
        self.assertIsNotNone(result["inventory_turnover_ratio"])

    def test_inventory_empty(self):
        result = kpis.inventory_metrics([], [])
        self.assertIsNone(result["inventory_turnover_ratio"])

    def test_full_analysis_shape(self):
        result = kpis.full_analysis(sample_records(), sample_traffic(),
                                    sample_inventory())
        for key in ("kpis", "categories", "stores", "channels", "monthly_trend",
                    "cohorts", "rfm", "forecast", "inventory", "top_products"):
            self.assertIn(key, result)
        self.assertEqual(result["currency"], "AUD")


if __name__ == "__main__":
    unittest.main()
