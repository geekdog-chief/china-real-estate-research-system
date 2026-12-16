"""房价收入比测试（宪法 V1.0.1 C 章验收口径）。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from housing_affordability import (housing_price_income_ratio, CALIBER_AREAS)


class AffordabilityTests(unittest.TestCase):
    def test_per_capita_ratio(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="per_capita")
        self.assertAlmostEqual(22.5, r.ratio)  # 135万 / 6万
        self.assertEqual("per_capita", r.income_basis)

    def test_household_ratio_with_evidence(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5,
                                       household_size_source="成都2024统计年鉴")
        self.assertAlmostEqual(9.0, r.ratio)  # 135万 / 15万

    def test_household_conversion_without_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError, "C4"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household")
        with self.assertRaises(ValueError):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_size_source=None)

    def test_caliber_areas_preserved(self):
        self.assertEqual((70, 90, 120), CALIBER_AREAS)

    def test_non_positive_inputs_rejected(self):
        with self.assertRaises(ValueError):
            housing_price_income_ratio(0, 90, 60000)
        with self.assertRaises(ValueError):
            housing_price_income_ratio(15000, -90, 60000)
        with self.assertRaises(ValueError):
            housing_price_income_ratio(15000, 90, True)


if __name__ == "__main__":
    unittest.main()
