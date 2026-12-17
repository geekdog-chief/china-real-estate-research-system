"""H-38：季度统计期格式合法性测试。"""
import importlib.util
import unittest

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

BASE = {
    "schema_version": "1.0", "record_id": "q-test", "city": "成都",
    "district": None, "indicator": "demo", "value_raw": 1, "value_std": 1.0,
    "unit": "元每平方米每月", "stat_period": "2026-Q2",
    "published_at": None, "collected_at": "2026-12-17",
    "source": {"name": "demo", "url": None, "evidence": "demo"},
    "trust_tier": "A", "coverage_type": "SAMPLE", "review_status": "pending",
    "revision": 1, "supersedes": None,
}


class QuarterPeriodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_all_four_quarters_valid(self):
        for q in ("2026-Q1", "2026-Q2", "2026-Q3", "2026-Q4"):
            with self.subTest(period=q):
                self.validator.validate(dict(BASE, record_id=f"t-{q}",
                                             stat_period=q))

    def test_invalid_quarters_rejected(self):
        import jsonschema
        for bad in ("2026-Q5", "2026-Q0", "2026-Q", "2026-Q12", "Q2-2026"):
            with self.subTest(period=bad):
                with self.assertRaises(jsonschema.ValidationError):
                    self.validator.validate(dict(BASE, record_id=f"t-{bad}",
                                                 stat_period=bad))

    def test_monthly_and_annual_still_valid(self):
        self.validator.validate(dict(BASE, record_id="t-m-monthly", stat_period="2026-12"))
        self.validator.validate(dict(BASE, record_id="t-y-annual", stat_period="2026"))


if __name__ == "__main__":
    unittest.main()
