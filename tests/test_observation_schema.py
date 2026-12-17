"""观测记录 Schema 契约测试（宪法 8.2/8.3）。

正向样例：NBS 派生 A 级记录、法拍宏观 C 级记录（ADR-0003 口径）。
负向样例：非法可信等级、非法覆盖类型、缺 collected_at、D 级冒充观测。
"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

import jsonschema  # noqa: E402

OBS_SCHEMA = ROOT / "data/schema/observation.schema.json"


class ObservationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(OBS_SCHEMA)

    def _record(self, **overrides):
        record = {
            "schema_version": "1.0",
            "record_id": "sha256-demo-001",
            "city": "成都",
            "district": None,
            "indicator": "resale_price_index_month_on_month",
            "value_raw": 99.6,
            "value_std": 99.6,
            "unit": "index previous_period=100",
            "stat_period": "2026-11",
            "published_at": "2026-12-15",
            "collected_at": "2026-12-16",
            "source": {"name": "国家统计局", "url": "https://www.stats.gov.cn/x",
                       "evidence": "表2"},
            "trust_tier": "A",
            "coverage_type": "SAMPLE",
            "review_status": "approved",
            "revision": 1,
            "supersedes": None,
        }
        record.update(overrides)
        return record

    def test_nbs_derived_record_valid(self):
        self.validator.validate(self._record())

    def test_auction_macro_c_tier_record_valid(self):
        self.validator.validate(self._record(
            record_id="sha256-demo-002",
            indicator="auction_deal_rate",
            value_raw={"value": 31.0, "numerator": "住宅成交套数",
                       "denominator": "住宅挂拍套数",
                       "statistical_object": "住宅法拍（机构月报口径）",
                       "quote": "原文证据句"},
            value_std=None,
            unit="percent",
            trust_tier="C",
            coverage_type="PARTIAL",
            review_status="pending",
        ))

    def test_missing_unit_rejected(self):
        record = self._record()
        del record["unit"]
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(record)

    def test_value_std_string_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(value_std="99.6"))

    def test_value_std_number_and_null_accepted(self):
        self.validator.validate(self._record(value_std=99.6))
        self.validator.validate(self._record(value_std=None))

    def test_invalid_calendar_date_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(collected_at="2026-02-31"))
        self.validator.validate(self._record(collected_at="2026-02-28"))

    def test_annual_stat_period_valid(self):
        self.validator.validate(self._record(stat_period="2024"))

    def test_bad_trust_tier_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(trust_tier="E"))

    def test_bad_coverage_type_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(coverage_type="FULL"))

    def test_missing_collected_at_rejected(self):
        record = self._record()
        del record["collected_at"]
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(record)

    def test_unknown_field_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(invented=True))

    def test_revision_must_be_positive(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validator.validate(self._record(revision=0))


if __name__ == "__main__":
    unittest.main()
