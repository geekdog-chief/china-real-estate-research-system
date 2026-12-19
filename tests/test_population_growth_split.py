"""人口增长拆分测试（数据驱动版，H-54）。"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import population_growth_split as pgs  # noqa: E402

OUT = pgs.build()


def _city(city):
    return next(c for c in OUT["cities"] if c["city"] == city)


class GrowthSplitTests(unittest.TestCase):
    def test_hand_computable_shanghai(self):
        r = _city("上海")
        self.assertAlmostEqual(5.15, r["population_change"], places=2)
        self.assertAlmostEqual(-5.70, r["natural_growth"], places=2)
        self.assertAlmostEqual(10.85, r["mechanical_growth_residual"], places=2)
        self.assertIn("推算机械增长为正", r["reading"])

    def test_hand_computable_chongqing(self):
        # 2023→2024对：自然率现用期末期2024（-2.88‰）→ 机械+8.23
        r = _city("重庆")
        self.assertAlmostEqual(8.23, r["mechanical_growth_residual"], places=2)
        self.assertEqual("期末期", r["natural_rate_period"])

    def test_hand_computable_shenzhen(self):
        r = _city("深圳")
        self.assertAlmostEqual(19.94, r["population_change"], places=2)
        self.assertAlmostEqual(6.95, r["mechanical_growth_residual"], places=2)

    def test_eight_city_pairs_from_records(self):  # 重庆/温州各两对，共8对
        self.assertEqual(10, len(OUT["cities"]))  # +绵阳一对

    def test_mianyang_split(self):
        # 绵阳2023→2024：+1.10 = 自然-1.75 + 机械+2.85（自然收缩，机械流入撑住）
        r = _city("绵阳")
        self.assertAlmostEqual(1.10, r["population_change"], places=2)
        self.assertAlmostEqual(-1.75, r["natural_growth"], places=2)
        self.assertAlmostEqual(2.85, r["mechanical_growth_residual"], places=2)

    def test_xiamen_split(self):
        # 厦门2023→2024：+2.30 = 自然+1.83 + 机械+0.47（双低，人口稳定型）
        r = _city("厦门")
        self.assertAlmostEqual(2.30, r["population_change"], places=2)
        self.assertAlmostEqual(1.83, r["natural_growth"], places=2)
        self.assertAlmostEqual(0.47, r["mechanical_growth_residual"], places=2)

    def test_cross_period_flagged(self):
        # 温州2024→2025：自然率退回基期2024，必须显式标"跨期近似"
        wz = next(c for c in OUT["cities"]
                  if c["city"] == "温州" and c["period"] == "2024→2025")
        self.assertIn("跨期近似", wz["natural_rate_period"])

    def test_floating_population_excluded(self):
        # 上海外来人口记录不得混入市级配对
        sh = [c for c in OUT["cities"] if c["city"] == "上海"]
        self.assertEqual(1, len(sh))
        self.assertAlmostEqual(5.15, sh[0]["population_change"], places=2)

    def test_wenzhou_split(self):
        # 温州2023→2024：+9.10 = 自然-0.59 + 机械+9.69（增长全靠机械流入）
        r = _city("温州")
        self.assertAlmostEqual(9.10, r["population_change"], places=2)
        self.assertAlmostEqual(-0.59, r["natural_growth"], places=2)
        self.assertAlmostEqual(9.69, r["mechanical_growth_residual"], places=2)
        self.assertEqual("research_preview", OUT["result_kind"])

    def test_input_refs_complete(self):
        for c in OUT["cities"]:
            for key in ("population_start", "population_end", "natural_rate"):
                self.assertTrue(c["input_refs"][key]["record_id"])
                self.assertIn(c["input_refs"][key]["trust_tier"], ("A", "B"))


if __name__ == "__main__":
    unittest.main()
