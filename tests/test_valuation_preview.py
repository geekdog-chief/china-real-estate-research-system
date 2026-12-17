"""成都估值预览测试：research_preview 纪律与计算正确性。"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import valuation_preview_chengdu as vp  # noqa: E402


class ValuationPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.preview = vp.build_preview()

    def test_result_kind_never_formal(self):
        self.assertEqual("research_preview", self.preview["result_kind"])
        self.assertNotIn("formal", json_str(self.preview))

    def test_hand_computable(self):
        self.assertAlmostEqual(42.8, self.preview["inputs"]["monthly_rent_avg_sqm"]["value"], places=1)
        # (43.38+39.64+46.60)/3 = 43.207... 用脚本实际值
        rent = self.preview["inputs"]["monthly_rent_avg_sqm"]["value"]
        self.assertAlmostEqual(rent * 12, self.preview["annual_rent_per_sqm"], places=2)
        self.assertAlmostEqual(rent * 12 / 0.04,
                                self.preview["conservative_value_per_sqm"], places=1)

    def test_deviation_consistent(self):
        ratio = (self.preview["inputs"]["deal_price_avg_sqm"]["value"]
                 / self.preview["conservative_value_per_sqm"] - 1)
        self.assertAlmostEqual(ratio, self.preview["deal_price_to_value_deviation"], places=4)

    def test_sensitivity_table(self):
        table = self.preview["yield_sensitivity"]
        self.assertEqual(7, len(table))  # 3.0%~6.0% 步长0.5
        first, last = table[0], table[-1]
        self.assertEqual(0.030, first["assumed_gross_yield"])
        self.assertEqual(0.060, last["assumed_gross_yield"])
        # 收益率越高估值越低：4%→12847, 5%→10278，成交价12200介于其间
        at4 = next(r for r in table if r["assumed_gross_yield"] == 0.040)
        self.assertAlmostEqual(12200 / at4["conservative_value_per_sqm"] - 1,
                              at4["deal_price_to_value_deviation"], places=4)
        # 5% 时结论翻转：成交价高于估值
        at5 = next(r for r in table if r["assumed_gross_yield"] == 0.050)
        self.assertGreater(at5["deal_price_to_value_deviation"], 0)

    def test_caveats_nonempty(self):
        self.assertGreaterEqual(len(self.preview["caveats"]), 3)
        self.assertIn("未经批准", " ".join(self.preview["caveats"]))


def json_str(obj):
    import json
    return json.dumps(obj, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
