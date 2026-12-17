"""常住人口观测测试：六城已录、五城缺席不补零。"""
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
    (ROOT / "data/standardized/population-cities.json").read_text(encoding="utf-8"))
PRESENT = {r["city"] for r in RECORDS}
ABSENT = ["郑州", "青岛", "厦门", "温州", "绵阳"]


class PopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_six_cities_two_shenzhen_periods(self):
        self.assertEqual({"北京", "上海", "广州", "深圳", "成都", "重庆"}, PRESENT)
        self.assertEqual(2, sum(1 for r in RECORDS if r["city"] == "深圳"))

    def test_absent_cities_not_fabricated(self):
        for city in ABSENT:
            self.assertNotIn(city, PRESENT)

    def test_shenzhen_growth_verifiable(self):
        sz2024 = next(r for r in RECORDS if r["city"] == "深圳" and r["stat_period"] == "2024")
        sz2025 = next(r for r in RECORDS if r["city"] == "深圳" and r["stat_period"] == "2025")
        self.assertAlmostEqual(25.90, sz2025["value_std"] - sz2024["value_std"], places=2)

    def test_a_tier_complete(self):
        for record in RECORDS:
            self.assertEqual("A", record["trust_tier"])
            self.assertEqual("COMPLETE", record["coverage_type"])


if __name__ == "__main__":
    unittest.main()
