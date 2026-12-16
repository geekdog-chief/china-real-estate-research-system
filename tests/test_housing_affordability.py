"""房价收入比测试（宪法 V1.0.1 C 章验收口径，手工可复算）。

基准案例：单价 15000 元/㎡ × 90 ㎡ = 总价 135 万；
人均收入 6 万，家庭规模 2.5 → 家庭收入 15 万 → 家庭房价收入比 9.0。
per_capita 模式不生成家庭房价收入比，ratio 恒为 None。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from housing_affordability import (housing_price_income_ratio,
                                   HouseholdEvidence, CALIBER_AREAS)


EVIDENCE = HouseholdEvidence(source="成都2024统计年鉴", region="成都", year=2024)


class AffordabilityTests(unittest.TestCase):
    def test_household_ratio_hand_computable(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE)
        self.assertAlmostEqual(9.0, r.ratio)  # 1350000 / 150000

    def test_per_capita_mode_produces_no_family_ratio(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="per_capita")
        self.assertIsNone(r.ratio)
        self.assertEqual("per_capita", r.income_basis)

    def test_household_requires_structured_evidence(self):
        with self.assertRaisesRegex(ValueError, "C4"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household")
        with self.assertRaisesRegex(ValueError, "C4"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5,
                                       household_evidence="成都2024统计年鉴")

    def test_evidence_requires_source_region_year(self):
        for bad in (HouseholdEvidence(source="", region="成都", year=2024),
                    HouseholdEvidence(source="年鉴", region="", year=2024),
                    HouseholdEvidence(source="年鉴", region="成都", year=0),
                    HouseholdEvidence(source="年鉴", region="成都", year="2024")):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "C4"):
                    housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                               household_size=2.5, household_evidence=bad)

    def test_household_income_uses_evidence_caliber(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE)
        self.assertIn("成都", r.caliber)
        self.assertIn("2024", r.caliber)
        self.assertEqual(EVIDENCE, r.household_evidence)

    def test_caliber_areas_preserved(self):
        self.assertEqual((70, 90, 120), CALIBER_AREAS)

    def test_non_positive_inputs_rejected(self):
        for args in ((0, 90, 60000), (15000, -90, 60000), (15000, 90, 0),
                     (float("nan"), 90, 60000)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    housing_price_income_ratio(*args)


if __name__ == "__main__":
    unittest.main()
