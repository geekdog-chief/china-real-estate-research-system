"""租金聚合与估值执行器测试（A2 纪律）。"""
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
import aggregate_rent as agg  # noqa: E402
import run_valuation as rv  # noqa: E402

ROWS = json.loads(
    (ROOT / "data/standardized/rent-chengdu-2026q2.json").read_text(encoding="utf-8"))


class RentAggregateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = agg.aggregate(ROWS)
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_aggregates_pass_schema(self):
        for record in self.out:
            self.validator.validate(record)

    def test_jinjiang_average(self):
        jinjiang = next(r for r in self.out if r["district"] == "锦江区")
        self.assertAlmostEqual(43.38, jinjiang["value_std"], places=2)

    def test_small_sample_districts_excluded(self):
        # 少于2街道样本的区（武侯/成华/高新/龙泉驿固件中各1条）不得出聚合值
        districts = {r["district"] for r in self.out}
        # 固件中武侯/成华/龙泉驿各 1 个街道样本（<2 不出聚合值）；
        # 高新区有 2 个街道样本（石羊、桂溪），正常聚合
        for small in ("武侯区", "成华区", "龙泉驿区"):
            self.assertNotIn(small, districts)
        self.assertIn("高新区", districts)

    def test_aggregation_rule_documented(self):
        for record in self.out:
            self.assertIn("算术平均", record["notes"])


class ValuationRunnerTests(unittest.TestCase):
    def test_pending_param_no_value(self):
        result = rv.run("成都", "锦江区")
        self.assertIsNone(result["research_preview"])
        self.assertIn("PENDING", result["reason"])

    def test_missing_district_no_fabrication(self):
        result = rv.run("成都", "不存在区")
        self.assertIsNone(result["research_preview"])

    def test_researched_param_preview_only(self):
        # 模拟：人为把锦江设为 RESEARCHED 4% → research_preview，非正式
        params_path = ROOT / "data/param/target-yield.json"
        original = params_path.read_text(encoding="utf-8")
        try:
            params = json.loads(original)
            district = params["cities"]["成都"]["districts"]["锦江区"]
            district.update(target_gross_yield=0.04, status="RESEARCHED")
            params_path.write_text(json.dumps(params, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
            result = rv.run("成都", "锦江区")
            self.assertEqual("research_preview", result["result_kind"])
            self.assertAlmostEqual(13014.0, result["research_preview"], delta=1)
            self.assertAlmostEqual(43.38 * 12, result["annual_rent_per_sqm"], delta=0.1)  # 用聚合值 43.38
        finally:
            params_path.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
