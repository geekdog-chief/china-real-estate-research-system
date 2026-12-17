"""成交价首批观测与郑州收入补录测试。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

DEAL = json.loads(
    (ROOT / "data/standardized/deal-chengdu-2026-01.json").read_text(encoding="utf-8"))
INCOME = json.loads(
    (ROOT / "data/standardized/income-cities.json").read_text(encoding="utf-8"))


class DealPriceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_deal_record_passes_schema(self):
        for record in DEAL:
            self.validator.validate(record)

    def test_deal_is_c_tier_not_confused_with_listing(self):
        record = DEAL[0]
        self.assertEqual("C", record["trust_tier"])
        self.assertNotIn("挂牌", record["indicator"])
        self.assertIn("成交", record["source"]["evidence"])

    def test_zhengzhou_income_both_calibers(self):
        zz = {r["indicator"] for r in INCOME if r["city"] == "郑州"}
        self.assertEqual({"resident_income_per_capita",
                          "urban_resident_income_per_capita"}, zz)
        self.assertIn("郑州", {r["city"] for r in INCOME})


if __name__ == "__main__":
    unittest.main()
