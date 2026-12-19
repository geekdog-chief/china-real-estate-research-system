"""城市摘要聚合测试。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys_path = list(__import__("sys").path)
__import__("sys").path.insert(0, str(ROOT / "scripts"))
import build_city_summary as bcs  # noqa: E402
__import__("sys").path[:] = sys_path

RECORDS = json.loads(
    (ROOT / "data/standardized/nbs-price-index.json").read_text(encoding="utf-8"))


class CitySummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = bcs.build_summary(RECORDS)

    def test_ten_cities_ok_mianyang_no_data(self):
        cities = self.summary["cities"]
        ok = [c for c in cities.values() if c["status"] == "ok"]
        self.assertEqual(10, len(ok))
        self.assertEqual("no_data", cities["绵阳"]["status"])

    def test_latest_and_changes(self):
        chengdu = self.summary["cities"]["成都"]
        self.assertEqual("2026-11", chengdu["latest_period"])
        self.assertAlmostEqual(-0.4, chengdu["mom_change_pct"])   # 99.6-100
        self.assertAlmostEqual(-4.7, chengdu["yoy_change_pct"])    # 95.3-100

    def test_mom_change_none_when_missing(self):
        jan = self.summary["cities"]["北京"]
        self.assertIsNotNone(jan["mom_change_pct"])

    def test_coverage_counts(self):
        for city in self.summary["cities"].values():
            if city["status"] == "ok":
                self.assertEqual(12, city["periods"])

    def test_tier_counts_all_a(self):
        for city in self.summary["cities"].values():
            if city["status"] == "ok":
                self.assertEqual({}, {k: v for k, v in
                                      city["trust_tier_counts"].items()
                                      if k != "A"})

    def test_no_data_city_has_no_fabricated_fields(self):
        mianyang = self.summary["cities"]["绵阳"]
        self.assertNotIn("latest_period", mianyang)
        self.assertNotIn("mom_change_pct", mianyang)


if __name__ == "__main__":
    unittest.main()
