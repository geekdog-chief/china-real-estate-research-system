"""保守估值模块测试（宪法 V1.0.1 A 章验收口径）。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from conservative_valuation import (gross_capitalization_value,
                                    conservative_unit_price, net_rental_yield)


class ConservativeValuationTests(unittest.TestCase):
    def test_pending_status_produces_no_official_estimate(self):
        result = gross_capitalization_value(60000, 0.04, "PENDING")
        self.assertIsNone(result.value)
        self.assertEqual("PENDING", result.status)
        result = conservative_unit_price(15000, 0.05, "PENDING")
        self.assertIsNone(result.value)

    def test_capitalization_divides_rent_by_yield(self):
        result = gross_capitalization_value(60000, 0.04, "APPROVED")
        self.assertAlmostEqual(1500000.0, result.value)

    def test_unit_price_formula(self):
        result = conservative_unit_price(12000, 0.05, "APPROVED")
        self.assertAlmostEqual(240000.0, result.value)

    def test_zero_or_negative_yield_rejected(self):
        for bad in (0, -0.04, 1.5, True, "0.04"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    gross_capitalization_value(60000, bad, "APPROVED")

    def test_non_positive_rent_rejected(self):
        with self.assertRaises(ValueError):
            gross_capitalization_value(0, 0.04, "APPROVED")
        with self.assertRaises(ValueError):
            gross_capitalization_value(-100, 0.04, "APPROVED")

    def test_net_yield_subtracts_all_costs(self):
        result = net_rental_yield(0.08, 0.05, 0.01, 0.01, 0.005, "APPROVED")
        self.assertAlmostEqual(0.005, result.value)

    def test_net_yield_pending_returns_none(self):
        result = net_rental_yield(0.08, 0.05, 0.01, 0.01, 0.005, "PENDING")
        self.assertIsNone(result.value)

    def test_unknown_status_rejected(self):
        with self.assertRaises(ValueError):
            gross_capitalization_value(60000, 0.04, "GUESSED")


if __name__ == "__main__":
    unittest.main()
