import unittest
from datetime import date, timedelta

from retail_analytics import forecasting, segmentation
from helpers import sale, sample_records


def many_customers():
    records = []
    line = 0
    # 20 customers: early ones buy often/recently/big, late ones rarely.
    for index in range(20):
        orders = max(1, 10 - index // 2)
        for order in range(orders):
            line += 1
            day = date(2026, 6, 30) - timedelta(days=index * 15 + order * 7)
            records.append(sale(
                f"L{line}", f"O{index}-{order}", day, f"C{index:02d}",
                price=str(200 - index * 5)))
    return records


class RfmTests(unittest.TestCase):
    def test_segment_names(self):
        self.assertEqual(segmentation.segment_name(5, 5, 5), "Champions")
        self.assertEqual(segmentation.segment_name(1, 5, 3), "At risk")
        self.assertEqual(segmentation.segment_name(1, 1, 1), "Hibernating")
        self.assertEqual(segmentation.segment_name(5, 1, 2), "New / promising")

    def test_rfm_covers_all_customers(self):
        result = segmentation.rfm_segmentation(many_customers())
        self.assertEqual(result["customers"], 20)
        self.assertEqual(sum(s["customers"] for s in result["segments"]), 20)

    def test_rfm_top_customer_is_biggest_spender(self):
        result = segmentation.rfm_segmentation(many_customers())
        self.assertEqual(result["top_customers"][0]["customer_id"], "C00")
        self.assertEqual(len(result["top_customers"][0]["rfm_score"]), 3)

    def test_rfm_reference_date_defaults_to_last_order(self):
        result = segmentation.rfm_segmentation(sample_records())
        self.assertEqual(result["reference_date"], "2026-02-03")

    def test_rfm_empty(self):
        result = segmentation.rfm_segmentation([])
        self.assertEqual(result["customers"], 0)
        self.assertEqual(result["segments"], [])

    def test_rfm_ignores_returns(self):
        result = segmentation.rfm_segmentation(sample_records())
        self.assertEqual(result["customers"], 2)  # C3 only returned


class ForecastingTests(unittest.TestCase):
    def test_moving_average(self):
        self.assertEqual(forecasting.moving_average([10, 20, 30, 40], 3),
                         [10.0, 15.0, 20.0, 30.0])

    def test_moving_average_rejects_bad_window(self):
        with self.assertRaises(ValueError):
            forecasting.moving_average([1], 0)

    def test_linear_trend(self):
        slope, intercept = forecasting.linear_trend([10, 20, 30])
        self.assertAlmostEqual(slope, 10.0)
        self.assertAlmostEqual(intercept, 10.0)

    def test_linear_trend_single_point(self):
        self.assertEqual(forecasting.linear_trend([42.0]), (0.0, 42.0))

    def test_forecast_grows_with_trend(self):
        values = [100.0, 120.0, 140.0, 160.0, 180.0]
        result = forecasting.forecast_series(values, periods=3)
        self.assertEqual(len(result), 3)
        self.assertGreater(result[0], values[-1] - 40)
        self.assertLess(result[0], result[1])

    def test_forecast_never_negative(self):
        result = forecasting.forecast_series([100.0, 60.0, 20.0], periods=5)
        self.assertTrue(all(value >= 0 for value in result))

    def test_forecast_empty(self):
        self.assertEqual(forecasting.forecast_series([]), [])

    def test_backtest_mape(self):
        values = [100, 110, 120, 130, 140, 150, 160, 170]
        mape = forecasting.backtest_mape(values)
        self.assertIsNotNone(mape)
        self.assertLess(mape, 25)

    def test_backtest_needs_history(self):
        self.assertIsNone(forecasting.backtest_mape([100, 110]))

    def test_monthly_forecast_month_rollover(self):
        trend = [{"month": "2026-11", "revenue_aud": 100.0},
                 {"month": "2026-12", "revenue_aud": 150.0}]
        result = forecasting.forecast_monthly_revenue(trend, periods=2)
        self.assertEqual([f["month"] for f in result["forecast"]],
                         ["2027-01", "2027-02"])

    def test_monthly_forecast_insufficient_history(self):
        result = forecasting.forecast_monthly_revenue(
            [{"month": "2026-12", "revenue_aud": 100.0}])
        self.assertEqual(result["forecast"], [])


if __name__ == "__main__":
    unittest.main()
