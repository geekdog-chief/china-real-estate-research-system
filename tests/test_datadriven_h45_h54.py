"""H-45/H-54：数据驱动与更新联动测试。"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

sys.path.insert(0, str(ROOT / "scripts"))
import population_growth_split as pgs  # noqa: E402
import affordability_preview_chengdu as aff  # noqa: E402


class H54DynamicSplitTests(unittest.TestCase):
    def test_outputs_derive_from_records(self):
        out = pgs.build()
        self.assertGreaterEqual(len(out["cities"]), 5)
        for c in out["cities"]:
            for key in ("population_start", "population_end", "natural_rate"):
                self.assertIn(key, c["input_refs"])
                self.assertTrue(c["input_refs"][key]["record_id"])
                self.assertIn(c["input_refs"][key]["trust_tier"], ("A", "B"))

    def test_data_change_propagates(self):
        # 更新联动：临时修改郑州2024人口，输出必须同步变化
        pop_path = ROOT / "data/standardized/population-cities.json"
        original = pop_path.read_text(encoding="utf-8")
        try:
            records = json.loads(original)
            target = next(r for r in records
                          if r["record_id"] == "pop-郑州-2024")
            target["value_std"] = 9999.0
            pop_path.write_text(json.dumps(records, ensure_ascii=False),
                                encoding="utf-8")
            zz = next(c for c in pgs.build()["cities"] if c["city"] == "郑州")
            self.assertAlmostEqual(9999.0 - 1300.8 - 2.64 * 1300.8 / 1000,
                                   zz["population_change"] - zz["natural_growth"],
                                   places=2)
        finally:
            pop_path.write_text(original, encoding="utf-8")

    def test_low_tier_rejected(self):
        nat = pgs.load_records("population-natural-growth.json")
        bad = dict(nat[0])
        bad["trust_tier"] = "D"
        with self.assertRaises(ValueError):
            pgs.split("测试", "2024", "2025",
                      pgs.load_records("population-cities.json")[0],
                      pgs.load_records("population-cities.json")[0], bad)


class H45DynamicAffordabilityTests(unittest.TestCase):
    def test_reads_by_record_id(self):
        preview = aff.build()
        self.assertEqual("deal-chengdu-2026-01-avg",
                         preview["inputs"]["unit_price_sqm"]["record_id"])
        self.assertEqual("inc-成都-2025-resident",
                         preview["inputs"]["annual_income_per_capita"]["record_id"])
        for key in ("stat_period", "review_status", "coverage_type", "trust_tier"):
            self.assertIn(key, preview["inputs"]["unit_price_sqm"])

    def test_income_update_propagates(self):
        # H-45：收入数据更新后计算结果同步变化
        inc_path = ROOT / "data/standardized/income-cities.json"
        original = inc_path.read_text(encoding="utf-8")
        try:
            records = json.loads(original)
            target = next(r for r in records
                          if r["record_id"] == "inc-成都-2025-resident")
            target["value_std"] = 100000.0
            inc_path.write_text(json.dumps(records, ensure_ascii=False),
                                encoding="utf-8")
            preview = aff.build()
            main = next(c for c in preview["calibers"] if c["is_main_caliber"])
            self.assertAlmostEqual(12200 * 90 / 100000.0,
                                   main["years_of_income_per_capita"], places=2)
        finally:
            inc_path.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
