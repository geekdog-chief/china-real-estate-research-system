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
        r = _city("重庆")
        self.assertAlmostEqual(9.64, r["mechanical_growth_residual"], places=2)

    def test_hand_computable_shenzhen(self):
        r = _city("深圳")
        self.assertAlmostEqual(19.94, r["population_change"], places=2)
        self.assertAlmostEqual(6.95, r["mechanical_growth_residual"], places=2)

    def test_five_cities_from_records(self):
        self.assertEqual(5, len(OUT["cities"]))
        self.assertEqual("research_preview", OUT["result_kind"])

    def test_input_refs_complete(self):
        for c in OUT["cities"]:
            for key in ("population_start", "population_end", "natural_rate"):
                self.assertTrue(c["input_refs"][key]["record_id"])
                self.assertIn(c["input_refs"][key]["trust_tier"], ("A", "B"))


if __name__ == "__main__":
    unittest.main()
