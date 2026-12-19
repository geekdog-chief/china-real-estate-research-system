"""人口增长拆分测试。"""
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

NAT = json.loads(
    (ROOT / "data/standardized/population-natural-growth.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(ROOT / "scripts"))
import population_growth_split as pgs  # noqa: E402


class NaturalRateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in NAT:
            self.validator.validate(record)

    def test_rate_values(self):
        rates = {r["city"]: r["value_std"] for r in NAT}
        self.assertEqual({"北京": -0.73, "上海": -2.3,
                          "重庆": -3.32, "郑州": 2.64, "深圳": 7.3}, rates)


class GrowthSplitTests(unittest.TestCase):
    def test_hand_computable_shanghai(self):
        r = pgs.split("上海", "2024", "2025", 2480.26, 2485.41, -2.3)
        self.assertAlmostEqual(5.15, r["population_change"], places=2)
        self.assertAlmostEqual(-5.70, r["natural_growth"], places=2)
        self.assertAlmostEqual(10.85, r["mechanical_growth"], places=2)
        self.assertIn("推算机械增长为正", r["reading"])

    def test_hand_computable_chongqing(self):
        # 重庆：常住-0.96万=自然-10.60万+机械+9.64万
        r = pgs.split("重庆", "2023", "2024", 3191.43, 3190.47, -3.32)
        self.assertAlmostEqual(9.64, r["mechanical_growth"], places=2)
        self.assertIn("推算机械增长为正", r["reading"])

    def test_main_outputs_five_cities(self):
        result = subprocess_run()
        self.assertEqual(5, len(result["cities"]))
        self.assertEqual("research_preview", result["result_kind"])

    def test_shenzhen_split(self):
        # 深圳2023→2024：常住+19.94=自然+12.99+机械+6.95
        r = pgs.split("深圳", "2023", "2024", 1779.01, 1798.95, 7.3)
        self.assertAlmostEqual(19.94, r["population_change"], places=2)
        self.assertAlmostEqual(12.99, r["natural_growth"], places=2)
        self.assertAlmostEqual(6.95, r["mechanical_growth"], places=2)
        self.assertIn("推算机械增长为正", r["reading"])

    def test_split_ref_consistency_note(self):
        ref = json.loads(
            (ROOT / "data/standardized/population-split-shenzhen-2024.json")
            .read_text(encoding="utf-8"))[0]
        self.assertEqual("C", ref["trust_tier"])
        self.assertIn("差异源于自然率基期选择", ref["notes"])


def subprocess_run():
    import subprocess
    r = subprocess.run([sys.executable, "scripts/population_growth_split.py"],
                       capture_output=True, text=True, cwd=ROOT)
    return json.loads((ROOT / "data/summary/population-growth-split.json")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
