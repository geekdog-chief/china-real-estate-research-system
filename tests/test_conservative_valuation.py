"""保守估值模块测试（宪法 V1.0.1 A 章验收口径，公式手工可复算）。

基准案例：月租金单价 50 元/㎡ → 年化 600 元/㎡；目标毛租金回报率 4%
→ 保守估值单价 15000 元/㎡；标准面积 90 ㎡ → 总估值 1,350,000 元。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from conservative_valuation import (annual_rent_unit_price,
                                    conservative_unit_price, standard_total_value,
                                    gross_capitalization_value, net_rental_yield)


class ConservativeValuationTests(unittest.TestCase):
    def test_monthly_to_annual_rent_conversion(self):
        self.assertEqual(600.0, annual_rent_unit_price(50))

    def test_normal_valuation_hand_computable(self):
        # 600 / 0.04 = 15000
        result = conservative_unit_price(50, 0.04, "APPROVED")
        self.assertAlmostEqual(15000.0, result.value)
        self.assertEqual("formal", result.result_kind)

    def test_total_value_hand_computable(self):
        # 15000 × 90 = 1350000
        result = standard_total_value(15000, 90, "APPROVED")
        self.assertAlmostEqual(1350000.0, result.value)
        self.assertEqual("formal", result.result_kind)

    def test_different_target_yields(self):
        self.assertAlmostEqual(12000.0, conservative_unit_price(50, 0.05, "APPROVED").value)  # 600/0.05
        self.assertAlmostEqual(20000.0, conservative_unit_price(50, 0.03, "APPROVED").value)  # 600/0.03

    def test_gross_capitalization_total(self):
        # 60000 / 0.04 = 1500000
        self.assertAlmostEqual(1500000.0,
                               gross_capitalization_value(60000, 0.04, "APPROVED").value)

    def test_illegal_rent_rejected(self):
        for bad in (0, -50, True, "50", float("nan"), float("inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    conservative_unit_price(bad, 0.04, "APPROVED")

    def test_illegal_yield_rejected(self):
        for bad in (0, -0.04, 1.5, True, "0.04", float("nan"), float("inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    conservative_unit_price(50, bad, "APPROVED")

    def test_pending_produces_no_value(self):
        result = conservative_unit_price(50, 0.04, "PENDING")
        self.assertIsNone(result.value)
        self.assertEqual("none", result.result_kind)

    def test_researched_produces_preview_only(self):
        result = conservative_unit_price(50, 0.04, "RESEARCHED")
        self.assertAlmostEqual(15000.0, result.value)
        self.assertEqual("research_preview", result.result_kind)
        self.assertNotEqual("formal", result.result_kind)

    def test_approved_produces_formal(self):
        result = standard_total_value(15000, 90, "APPROVED")
        self.assertEqual("formal", result.result_kind)

    def test_net_yield_allows_zero_costs(self):
        result = net_rental_yield(0.04, 0, 0, 0, 0, "APPROVED")
        self.assertAlmostEqual(0.04, result.value)

    def test_net_yield_rejects_negative_nan_inf(self):
        for bad_cost in (-0.01, float("nan"), float("inf")):
            with self.subTest(bad=bad_cost):
                with self.assertRaises(ValueError):
                    net_rental_yield(0.04, bad_cost, 0, 0, 0, "APPROVED")
        with self.assertRaises(ValueError):
            net_rental_yield(0, 0, 0, 0, 0, "APPROVED")
        with self.assertRaises(ValueError):
            net_rental_yield(float("nan"), 0, 0, 0, 0, "APPROVED")

    def test_net_yield_not_truncated_when_negative(self):
        # 0.02 - 0.05 = -0.03，不得截断为零
        result = net_rental_yield(0.02, 0.05, 0, 0, 0, "APPROVED")
        self.assertAlmostEqual(-0.03, result.value)

    def test_pending_still_rejects_illegal_inputs(self):
        # PENDING 只豁免估值生成，不豁免输入校验
        for bad_rent in (0, -50, float("nan"), float("inf")):
            with self.subTest(bad_rent=bad_rent):
                with self.assertRaises(ValueError):
                    conservative_unit_price(bad_rent, 0.04, "PENDING")
        for bad_yield in (0, -0.04, float("nan"), float("inf")):
            with self.subTest(bad_yield=bad_yield):
                with self.assertRaises(ValueError):
                    conservative_unit_price(50, bad_yield, "PENDING")
        with self.assertRaises(ValueError):
            standard_total_value(15000, 0, "PENDING")
        with self.assertRaises(ValueError):
            standard_total_value(float("nan"), 90, "PENDING")

    def test_net_yield_hand_computable(self):
        # 0.08 - 0.05 - 0.01 - 0.01 - 0.005 = 0.005
        result = net_rental_yield(0.08, 0.05, 0.01, 0.01, 0.005, "APPROVED")
        self.assertAlmostEqual(0.005, result.value)


if __name__ == "__main__":
    unittest.main()
