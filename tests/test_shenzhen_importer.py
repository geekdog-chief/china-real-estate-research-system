"""深圳成交量导入器测试（离线固件，不触网、不需要 API 密钥）。"""
import importlib.util
import json
import sys
import re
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

FIXTURE_ROWS = [
    {"日期": "20261201", "套数": 168, "面积": 15234.5},
    {"日期": "20261202", "套数": 143, "面积": 12980.0},
]


class ImporterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = imp.rows_to_monthly_records(FIXTURE_ROWS, "2026-12-17")
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_observation_schema(self):
        for record in self.records:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_aggregation_rule_sum(self):
        self.assertEqual(1, len(self.records))
        self.assertEqual(311, self.records[0]["value_std"])  # 168+143
        self.assertEqual("2026-12", self.records[0]["stat_period"])

    def test_a_tier_complete_pending(self):
        record = self.records[0]
        self.assertEqual("A", record["trust_tier"])
        self.assertEqual("COMPLETE", record["coverage_type"])
        self.assertEqual("pending", record["review_status"])

    def test_aggregation_rule_documented(self):
        self.assertIn("求和", self.records[0]["notes"])

    def test_no_secret_in_source(self):
        body = (ROOT / "scripts/import_shenzhen_volume.py").read_text(encoding="utf-8")
        self.assertIn("SZ_OPEN_DATA_KEY", body)
        self.assertIn("appKey=", body)  # 官方请求示例参数名
        # 断言无硬编码密钥（16位以上十六进制/数字串出现在 appkey= 后），
        # 参数名本身允许存在
        self.assertIsNone(re.search(r"appKey=[0-9a-fA-F]{16,}", body))

    def test_empty_api_response_rejected(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps({"data": []}).encode()
        original = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeResponse()
        try:
            with self.assertRaises(SystemExit):
                imp.fetch_rows("dummy-key")
        finally:
            urllib.request.urlopen = original


if __name__ == "__main__":
    unittest.main()
