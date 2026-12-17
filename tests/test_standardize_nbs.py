"""NBS 标准化入库测试。"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys_path_backup = list(__import__("sys").path)
__import__("sys").path.insert(0, str(ROOT / "scripts"))
import standardize_nbs as std  # noqa: E402
__import__("sys").path[:] = sys_path_backup

spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

AUX = ROOT / "data/auxiliary"


class StandardizeNbsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)
        cls.all_records = []
        for path in sorted(AUX.glob("nbs-resale-price-index-*.json")):
            cls.all_records.extend(std.standardize_file(path, "2026-12-16"))

    def test_record_count_twelve_periods_ten_cities(self):
        self.assertEqual(350, len(self.all_records))  # 12×10×3 - 10（2026-01 缺 ytd 字段）

    def test_every_record_passes_schema(self):
        for record in self.all_records:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_a_tier_sample_pending(self):
        for record in self.all_records:
            self.assertEqual("A", record["trust_tier"])
            self.assertEqual("SAMPLE", record["coverage_type"])
            self.assertEqual("pending", record["review_status"])

    def test_base_break_note_preserved(self):
        dec2025 = [r for r in self.all_records
                   if r["stat_period"] == "2025-12"]
        self.assertTrue(dec2025)
        for record in dec2025:
            self.assertIn("2025", record["notes"])

    def test_collected_at_from_schema_date(self):
        for record in self.all_records:
            self.assertRegex(record["collected_at"], r"^\d{4}-\d{2}-\d{2}$")

    def test_ledger_fallback_marked_not_faked(self):
        # H-09：台账日期缺失 → 用处理日期并在 review_log 显式标注
        import datetime
        path = sorted(AUX.glob("nbs-resale-price-index-*.json"))[0]
        records = std.standardize_file(path, "")
        today = datetime.date.today().isoformat()
        for record in records[:3]:
            self.assertEqual(today, record["collected_at"])
            notes = " ".join(entry.get("note", "")
                             for entry in record["review_log"])
            self.assertIn("台账缺失", notes)


if __name__ == "__main__":
    unittest.main()
