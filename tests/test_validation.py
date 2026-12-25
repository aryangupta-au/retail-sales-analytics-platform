import unittest
from datetime import date
from decimal import Decimal

from retail_analytics import validation as v
from retail_analytics.models import ex_gst, gst_component, money
from helpers import SALES_CSV, sale


class MoneyTests(unittest.TestCase):
    def test_money_rounds_half_up(self):
        self.assertEqual(money("10.005"), Decimal("10.01"))

    def test_gst_component_is_eleventh(self):
        self.assertEqual(gst_component(Decimal("110.00")), Decimal("10.00"))

    def test_ex_gst(self):
        self.assertEqual(ex_gst(Decimal("110.00")), Decimal("100.00"))

    def test_sale_net_revenue_after_discount(self):
        self.assertEqual(sale(qty=2, price="110", discount="20").net_revenue,
                         Decimal("200.00"))

    def test_returned_line_is_negative(self):
        record = sale(returned=True)
        self.assertEqual(record.net_revenue, Decimal("-110.00"))
        self.assertEqual(record.signed_quantity, -1)

    def test_gross_profit_uses_ex_gst_revenue(self):
        # $110 inc GST = $100 ex GST; cost $50 -> $50 profit.
        self.assertEqual(sale().gross_profit, Decimal("50.00"))


class ParsingTests(unittest.TestCase):
    def test_channel_aliases(self):
        self.assertEqual(v.normalise_channel("E-commerce"), "online")
        self.assertEqual(v.normalise_channel("in store"), "in-store")
        self.assertEqual(v.normalise_channel("Click & Collect"), "click-and-collect")

    def test_unknown_channel_rejected(self):
        with self.assertRaises(v.RowError):
            v.normalise_channel("carrier pigeon")

    def test_state_names_normalised(self):
        self.assertEqual(v.normalise_state("Victoria"), "VIC")
        self.assertEqual(v.normalise_state("nsw"), "NSW")

    def test_unknown_state_rejected(self):
        with self.assertRaises(v.RowError):
            v.normalise_state("California")

    def test_australian_date_format(self):
        self.assertEqual(v.parse_date("05/01/2026", "order_date"), date(2026, 1, 5))

    def test_iso_date_format(self):
        self.assertEqual(v.parse_date("2026-01-05", "order_date"), date(2026, 1, 5))

    def test_bad_date_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_date("next Tuesday", "order_date")

    def test_currency_symbols_and_commas_stripped(self):
        self.assertEqual(v.parse_decimal("$1,234.50", "price"), Decimal("1234.50"))

    def test_fractional_quantity_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_int("1.5", "quantity")

    def test_bool_variants(self):
        self.assertTrue(v.parse_bool("yes", "returned"))
        self.assertFalse(v.parse_bool("", "returned"))
        with self.assertRaises(v.RowError):
            v.parse_bool("maybe", "returned")


class SaleRowTests(unittest.TestCase):
    def _row(self, **overrides):
        row = {
            "line_id": "L1", "order_id": "O1", "order_date": "2026-01-05",
            "customer_id": "C1", "store_id": "mel01", "store_name": "Melbourne",
            "state": "VIC", "channel": "online", "category": "apparel",
            "product_sku": "app-001", "product_name": "Jumper", "quantity": "1",
            "unit_price_aud": "110", "discount_aud": "0",
            "unit_cost_aud": "50", "returned": "no",
        }
        row.update(overrides)
        return row

    def test_row_cleaning(self):
        record = v.parse_sale_row(self._row())
        self.assertEqual(record.store_id, "MEL01")
        self.assertEqual(record.product_sku, "APP-001")
        self.assertEqual(record.category, "Apparel")

    def test_missing_customer_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_sale_row(self._row(customer_id="  "))

    def test_zero_quantity_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_sale_row(self._row(quantity="0"))

    def test_negative_price_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_sale_row(self._row(unit_price_aud="-5"))

    def test_discount_over_gross_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_sale_row(self._row(discount_aud="999"))

    def test_non_aud_currency_rejected(self):
        with self.assertRaises(v.RowError):
            v.parse_sale_row(self._row(currency="USD"))

    def test_missing_columns_reported(self):
        with self.assertRaises(v.RowError):
            v.require_columns(["line_id"], v.SALES_COLUMNS, "sales")

    def test_quarantine_and_dedupe(self):
        rows = [self._row(), self._row(), self._row(line_id="L2", quantity="0")]
        result = v.validate_rows(rows, v.parse_sale_row, dedupe_key=lambda r: r.line_id)
        self.assertEqual(result.accepted, 1)
        self.assertEqual(result.rejected, 2)
        self.assertIn("duplicate", result.quarantined[0]["reason"])

    def test_sample_csv_parses(self):
        import csv
        import io

        rows = list(csv.DictReader(io.StringIO(SALES_CSV)))
        result = v.validate_rows(rows, v.parse_sale_row, dedupe_key=lambda r: r.line_id)
        self.assertEqual(result.accepted, 2)
        self.assertTrue(result.records[1].returned)


if __name__ == "__main__":
    unittest.main()
