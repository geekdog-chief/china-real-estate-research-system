"""温州网签面积导入器测试（离线固件）。"""
import importlib.util
import json
import sys
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import import_wenzhou_area as imp  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

FIXTURE_ROWS = [
    {"日期": "20261201", "行政区划编码": "330301", "名称": "市辖区", "值": 3200.5},
    {"日期": "20261202", "行政区划编码": "330301", "名称": "市辖区", "值": 2879.5},
]


class WenzhouImporterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = imp.rows_to_monthly_records(FIXTURE_ROWS, "2026-12-17")
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_observation_schema(self):
        for record in self.records:
            self.validator.validate(record)

    def test_aggregation_rule_sum(self):
        self.assertEqual(1, len(self.records))
        self.assertAlmostEqual(6080.0, self.records[0]["value_std"])
        self.assertEqual("2026-12", self.records[0]["stat_period"])

    def test_a_tier_complete_pending(self):
        record = self.records[0]
        self.assertEqual("A", record["trust_tier"])
        self.assertEqual("COMPLETE", record["coverage_type"])
        self.assertEqual("平方米", record["unit"])

    def test_no_secret_in_source(self):
        body = (ROOT / "scripts/import_wenzhou_area.py").read_text(encoding="utf-8")
        self.assertIn("WZ_OPEN_DATA_KEY", body)
        import re
        self.assertIsNone(re.search(r"appsecret=[0-9a-fA-F]{16,}", body))

    def test_empty_api_response_rejected(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps({"data": []}).encode()
        original = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeResponse()
        try:
            with self.assertRaises(SystemExit):
                imp.fetch_rows("dummy")
        finally:
            urllib.request.urlopen = original


if __name__ == "__main__":
    unittest.main()
