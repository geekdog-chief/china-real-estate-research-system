"""成交价记录与四城估值对比测试。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

RECORDS = json.loads(
    (ROOT / "data/standardized/deal-price-cities.json").read_text(encoding="utf-8"))
COMP = json.loads(
    (ROOT / "data/summary/valuation-comparison-4city.json").read_text(encoding="utf-8"))


class DealPriceCitiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_shanghai_is_a_tier_net_sign(self):
        sh = next(r for r in RECORDS if r["record_id"] == "deal-上海-2026-10")
        self.assertEqual("A", sh["trust_tier"])
        self.assertIn("网签", sh["notes"])

    def test_six_cities_plus_national(self):
        self.assertEqual(9, len(RECORDS))  # 8+上海存量房登记面积（自population移入）
        cities = {r["city"] for r in RECORDS}
        self.assertIn("全国", cities)


class ComparisonTests(unittest.TestCase):
    def test_four_cities_hand_computable(self):
        cities = {c["city"]: c for c in COMP["cities"]}
        self.assertEqual({"成都", "深圳", "上海", "北京"}, set(cities))
        for c in COMP["cities"]:
            self.assertAlmostEqual(c["rent"] * 12 / 0.04, c["value_per_sqm"], delta=1)
            self.assertAlmostEqual(c["price"] / (c["rent"] * 12 / 0.04),
                                   c["price_to_value"], delta=0.01)

    def test_shanghai_highest_overvaluation(self):
        ranked = sorted(COMP["cities"], key=lambda c: -c["price_to_value"])
        self.assertEqual("上海", ranked[0]["city"])
        self.assertAlmostEqual(2.36, ranked[0]["price_to_value"], delta=0.01)

    def test_guangzhou_excluded_not_guessed(self):
        self.assertEqual(1, len(COMP["excluded"]))
        self.assertEqual("广州", COMP["excluded"][0]["city"])
        self.assertIn("不取区间中位数", COMP["excluded"][0]["reason"])

    def test_never_formal(self):
        self.assertEqual("research_preview", COMP["result_kind"])


if __name__ == "__main__":
    unittest.main()
