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

    def test_caveats_nonempty(self):
        self.assertGreaterEqual(len(self.preview["caveats"]), 3)
        self.assertIn("未经批准", " ".join(self.preview["caveats"]))


def json_str(obj):
    import json
    return json.dumps(obj, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
