"""居民收入观测测试：口径分离与缺席纪律。"""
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
    (ROOT / "data/standardized/income-cities.json").read_text(encoding="utf-8"))
PRESENT = {r["city"] for r in RECORDS}


class IncomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_five_cities_present(self):
        self.assertEqual({"北京", "上海", "广州", "深圳", "重庆"}, PRESENT)

    def test_guangzhou_is_urban_caliber(self):
        gz = next(r for r in RECORDS if r["city"] == "广州")
        self.assertEqual("urban_resident_income_per_capita", gz["indicator"])
        self.assertIn("城镇口径", gz["notes"])

    def test_six_cities_absent_not_fabricated(self):
        for city in ("成都", "郑州", "青岛", "厦门", "温州", "绵阳"):
            self.assertNotIn(city, PRESENT)

    def test_median_not_faked(self):
        for record in RECORDS:
            self.assertNotIn("median", record["indicator"])


if __name__ == "__main__":
    unittest.main()
