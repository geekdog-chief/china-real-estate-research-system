"""房价收入比预览测试。"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import affordability_preview_chengdu as ap  # noqa: E402


class AffordabilityPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.preview = ap.build()

    def test_main_caliber_hand_computable(self):
        main = next(c for c in self.preview["calibers"] if c["is_main_caliber"])
        self.assertEqual(90, main["area_sqm"])
        self.assertAlmostEqual(12200 * 90 / 54363, main["ratio_per_capita"], places=2)
        self.assertAlmostEqual(20.20, main["ratio_per_capita"], places=2)

    def test_three_calibers(self):
        ratios = {c["area_sqm"]: c["ratio_per_capita"] for c in self.preview["calibers"]}
        self.assertEqual({70, 90, 120}, set(ratios))
        self.assertAlmostEqual(70 * 12200 / 54363, ratios[70], places=2)
        self.assertAlmostEqual(120 * 12200 / 54363, ratios[120], places=2)

    def test_household_always_none(self):
        for c in self.preview["calibers"]:
            self.assertIsNone(c["household_ratio"])  # C4 纪律

    def test_per_capita_caliber_labeled(self):
        for c in self.preview["calibers"]:
            self.assertIn("人均口径", c["caliber_note"])

    def test_renamed_not_standard_ratio(self):
        # H-44：名称必须为“人均收入购房年数”，不得称标准房价收入比
        ans = self.preview["main_answer"]
        self.assertTrue(ans.startswith("成都人均收入购房年数（90㎡住宅）"))
        self.assertIn(" 年", ans)  # 单位为"年"非"倍"

    def test_preview_never_formal(self):
        self.assertEqual("research_preview", self.preview["result_kind"])

    def test_input_provenance(self):
        self.assertEqual("C", self.preview["inputs"]["unit_price_sqm"]["tier"])
        self.assertEqual("A", self.preview["inputs"]["annual_income_per_capita"]["tier"])
        self.assertIn("record_id", self.preview["inputs"]["unit_price_sqm"])


if __name__ == "__main__":
    unittest.main()
