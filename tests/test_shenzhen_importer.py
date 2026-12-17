"""深圳导入器 v2 测试（按真实接口字段与双计陷阱设计）。"""
import importlib.util
import json
import sys
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import import_shenzhen_volume as imp  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

# 实测返回格式的固件（含双计陷阱：全市行 + 区行 + 非住宅行同日并存）
FIXTURE_ROWS = [
    {"TJ_DATE": "2026-12-01", "CJ_NUM": 194, "CJ_AREA": 16551.30,
     "ZONE": "全市", "HOUSE_USAGE2": "全部", "ID": "1"},
    {"TJ_DATE": "2026-12-01", "CJ_NUM": 150, "CJ_AREA": 12000.0,
     "ZONE": "全市", "HOUSE_USAGE2": "住宅", "ID": "2"},
    {"TJ_DATE": "2026-12-01", "CJ_NUM": 80, "CJ_AREA": 6400.0,
     "ZONE": "南山", "HOUSE_USAGE2": "住宅", "ID": "3"},
    {"TJ_DATE": "2026-12-01", "CJ_NUM": 70, "CJ_AREA": 5600.0,
     "ZONE": "宝安", "HOUSE_USAGE2": "住宅", "ID": "4"},
    {"TJ_DATE": "2026-12-02", "CJ_NUM": 12, "CJ_AREA": 815.36,
     "ZONE": "全市", "HOUSE_USAGE2": "商业", "ID": "5"},
    {"TJ_DATE": "2026-12-02", "CJ_NUM": 143, "CJ_AREA": 11000.0,
     "ZONE": "全市", "HOUSE_USAGE2": "住宅", "ID": "6"},
    {"TJ_DATE": "2026-12-02", "CJ_NUM": 90, "CJ_AREA": 7200.0,
     "ZONE": "南山", "HOUSE_USAGE2": "住宅", "ID": "7"},
]


class ImporterV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = imp.rows_to_monthly_records(FIXTURE_ROWS, "2026-12-17")
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in self.records:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_residential_filter_and_no_double_counting(self):
        by_zone = {r["district"]: r["value_std"] for r in self.records}
        self.assertAlmostEqual(293.0, by_zone[None])       # 150+143 全市住宅
        self.assertAlmostEqual(170.0, by_zone["南山"])       # 80+90
        self.assertAlmostEqual(70.0, by_zone["宝安"])
        # 商业/全部行不得混入；全市不得等于各区之和以外的值
        self.assertEqual(3, len(self.records))

    def test_monthly_aggregation(self):
        self.assertTrue(all(r["stat_period"] == "2026-12" for r in self.records))
        self.assertEqual("secondhand_residential_deal_count_monthly",
                         self.records[0]["indicator"])

    def test_a_tier_pending(self):
        for record in self.records:
            self.assertEqual("A", record["trust_tier"])
            self.assertEqual("pending", record["review_status"])

    def test_no_secret_hardcoded(self):
        import re
        body = (ROOT / "scripts/import_shenzhen_volume.py").read_text(encoding="utf-8")
        self.assertIn("appKey=", body)
        self.assertIsNone(re.search(r"appKey=[0-9a-fA-F]{16,}", body))

    def test_empty_total_rejected(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps({"total": 0, "data": []}).encode()
        original = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeResponse()
        try:
            with self.assertRaises(SystemExit):
                imp.fetch_all_rows("dummy")
        finally:
            urllib.request.urlopen = original


if __name__ == "__main__":
    unittest.main()
