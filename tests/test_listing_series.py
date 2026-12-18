"""挂牌价序列测试：口径分离与完整年月。"""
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
    (ROOT / "data/standardized/listing-price-cities.json").read_text(encoding="utf-8"))


class ListingSeriesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_sz_gz_twelve_months(self):
        for city in ("深圳", "广州"):
            months = sorted(r["stat_period"] for r in RECORDS if r["city"] == city)
            self.assertEqual(12, len(months))
            self.assertEqual("2026-01", months[0])
            self.assertEqual("2026-12", months[-1])

    def test_listing_not_deal(self):
        for record in RECORDS:
            self.assertIn("listing", record["indicator"])
            self.assertNotIn("deal", record["indicator"])
            self.assertIn("挂牌", record["notes"])

    def test_sz_declining_trend(self):
        sz = sorted((r["stat_period"], r["value_std"]) for r in RECORDS
                    if r["city"] == "深圳")
        self.assertGreater(sz[0][1], sz[-1][1])  # 53,390 → 49,984 全年阴跌
        self.assertAlmostEqual(-6.4, (sz[-1][1] / sz[0][1] - 1) * 100, delta=0.1)


if __name__ == "__main__":
    unittest.main()
