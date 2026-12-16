"""回撤计算测试（宪法 V1.0.1 D 章验收口径，手工可复算）。

基准序列：100 → 90 → 80，最大回撤 20%，峰 2024-01、谷 2024-03。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from price_drawdown import drawdown_metrics


class DrawdownTests(unittest.TestCase):
    def test_monotonic_decline_hand_computable(self):
        points = [("2024-01", 100.0), ("2024-02", 90.0), ("2024-03", 80.0)]
        r = drawdown_metrics(points)
        self.assertAlmostEqual(20.0, r.max_drawdown_pct)  # (100-80)/100
        self.assertEqual("2024-01", r.max_drawdown_peak_period)
        self.assertEqual("2024-03", r.max_drawdown_trough_period)
        self.assertAlmostEqual(20.0, r.current_drawdown_pct)
        self.assertEqual(100.0, r.history_peak_value)

    def test_recovery_resets_current_but_keeps_history(self):
        points = [("2024-01", 100.0), ("2024-02", 80.0),
                  ("2024-03", 110.0), ("2024-04", 99.0)]
        r = drawdown_metrics(points)
        self.assertAlmostEqual(20.0, r.max_drawdown_pct)
        self.assertAlmostEqual(10.0, r.current_drawdown_pct)  # (110-99)/110

    def test_missing_months_not_filled(self):
        points = [("2024-01", 100.0), ("2024-03", 70.0)]  # 2024-02 缺失
        r = drawdown_metrics(points)
        self.assertTrue(r.missing_periods_not_filled)
        self.assertEqual(2, r.point_count)
        self.assertAlmostEqual(30.0, r.max_drawdown_pct)

    def test_new_high_gives_zero_current_drawdown(self):
        points = [("2024-01", 100.0), ("2024-02", 90.0), ("2024-03", 120.0)]
        r = drawdown_metrics(points)
        self.assertAlmostEqual(0.0, r.current_drawdown_pct)
        self.assertAlmostEqual(10.0, r.max_drawdown_pct)

    def test_non_positive_price_rejected(self):
        for bad in (0, -100.0):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "strictly positive"):
                    drawdown_metrics([("2024-01", bad)])

    def test_nan_and_infinity_rejected(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "finite"):
                    drawdown_metrics([("2024-01", bad)])

    def test_non_numeric_rejected(self):
        with self.assertRaises(ValueError):
            drawdown_metrics([("2024-01", "100")])

    def test_descending_periods_rejected_not_resorted(self):
        points = [("2024-02", 90.0), ("2024-01", 100.0)]
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            drawdown_metrics(points)

    def test_duplicate_periods_rejected(self):
        points = [("2024-01", 100.0), ("2024-01", 99.0)]
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            drawdown_metrics(points)

    def test_invalid_period_format_rejected(self):
        with self.assertRaisesRegex(ValueError, "YYYY-MM"):
            drawdown_metrics([("2024/01", 100.0)])
        with self.assertRaisesRegex(ValueError, "YYYY-MM"):
            drawdown_metrics([("2024-13", 100.0)])


if __name__ == "__main__":
    unittest.main()
