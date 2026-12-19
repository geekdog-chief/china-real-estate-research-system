"""法拍宏观首跑（1D）数据质量测试：ADR-0003 口径约束。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)


class AuctionsFirstRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads(
            (ROOT / "data/standardized/auctions-2026-12.json")
            .read_text(encoding="utf-8"))
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_every_record_passes_observation_schema(self):
        for record in self.records:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_all_records_are_c_tier_pending(self):
        for record in self.records:
            self.assertEqual("C", record["trust_tier"])
            self.assertEqual("pending", record["review_status"])

    def test_every_record_carries_source_evidence_quote(self):
        for record in self.records:
            evidence = record["source"].get("evidence", "")
            self.assertGreater(len(evidence), 80, f"{record['record_id']} 缺少原文证据")

    def test_no_city_outside_research_scope(self):
        allowed = {"北京", "上海", "广州", "深圳", "成都", "重庆", "郑州", "青岛",
                   "厦门", "绵阳", "温州", "全国", "一线城市", "二线城市", "三四线城市"}
        for record in self.records:
            self.assertIn(record["city"], allowed)

    def test_discount_ratio_is_source_value_not_computed(self):
        for record in self.records:
            if "deal_appraisal_ratio" in record["indicator"]:
                self.assertTrue("折价率" in record["source"]["evidence"]
                                or "折价率" in record["notes"],
                                f"{record['record_id']} 折价率缺口径说明")

    def test_missing_cities_are_absent_not_zero(self):
        cities = {r["city"] for r in self.records}
        for absent in ("成都", "郑州", "青岛", "厦门", "绵阳", "温州"):
            self.assertNotIn(absent, cities)


if __name__ == "__main__":
    unittest.main()
