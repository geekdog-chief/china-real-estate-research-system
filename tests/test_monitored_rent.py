"""监测租金与深圳挂牌估值预览测试。"""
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
    (ROOT / "data/standardized/rent-monitored-cities.json").read_text(encoding="utf-8"))
PREVIEW = json.loads(
    (ROOT / "data/summary/valuation-preview-shenzhen.json").read_text(encoding="utf-8"))


class MonitoredRentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_three_cities_and_five_months(self):
        cities = {r["city"] for r in RECORDS}
        self.assertEqual({"北京", "上海", "深圳", "全国"}, cities)
        national = [r for r in RECORDS if r["city"] == "全国"]
        self.assertEqual(5, len(national))

    def test_c_tier_sample(self):
        for record in RECORDS:
            self.assertEqual("C", record["trust_tier"])
            self.assertEqual("SAMPLE", record["coverage_type"])


class ShenzhenListingPreviewTests(unittest.TestCase):
    def test_hand_computable(self):
        self.assertAlmostEqual(997.2, PREVIEW["annual_rent_per_sqm"], places=1)
        self.assertAlmostEqual(24930, PREVIEW["conservative_value_per_sqm"], delta=1)
        self.assertAlmostEqual(2.00, PREVIEW["listing_to_value_ratio"], delta=0.01)
        self.assertAlmostEqual(2.00, PREVIEW["implied_gross_yield_at_listing"], delta=0.01)

    def test_preview_never_formal(self):
        self.assertEqual("research_preview", PREVIEW["result_kind"])


if __name__ == "__main__":
    unittest.main()
