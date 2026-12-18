"""成都官方租金首批观测测试。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)


class ChengduRentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads(
            (ROOT / "data/standardized/rent-chengdu-2026q2.json")
            .read_text(encoding="utf-8"))
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in self.records:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_official_source_url(self):
        for record in self.records[:5]:
            self.assertIn("cdzj.chengdu.gov.cn", record["source"]["url"])

    def test_a_tier_street_grain(self):
        for record in self.records:
            self.assertEqual("A", record["trust_tier"])
            self.assertEqual("成都", record["city"])
            self.assertTrue(record["district"])
            self.assertIn("街道", record["source"]["evidence"])

    def test_evidence_quote_exact(self):
        for record in self.records:
            self.assertIn(str(record["value_raw"]), record["source"]["evidence"])
            self.assertIn("元/㎡·月", record["source"]["evidence"])

    def test_pending_and_valuation_guard(self):
        for record in self.records:
            self.assertEqual("pending", record["review_status"])
            self.assertIn("不作正式估值输入", record["notes"])


if __name__ == "__main__":
    unittest.main()
