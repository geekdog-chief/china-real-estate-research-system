"""成都人均收入购房年数预览测试（H-44/H-45 数据驱动版）。"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import affordability_preview_chengdu as aff  # noqa: E402

PREVIEW = aff.build()


class AffordabilityPreviewTests(unittest.TestCase):
    def test_main_caliber_hand_computable(self):
        main = next(c for c in PREVIEW["calibers"] if c["is_main_caliber"])
        self.assertEqual(90, main["area_sqm"])
        self.assertAlmostEqual(12200 * 90 / 54363,
                               main["years_of_income_per_capita"], places=2)

    def test_three_calibers(self):
        ratios = {c["area_sqm"]: c["years_of_income_per_capita"]
                  for c in PREVIEW["calibers"]}
        self.assertEqual({70, 90, 120}, set(ratios))

    def test_household_always_none(self):
        for c in PREVIEW["calibers"]:
            self.assertIsNone(c["household_ratio"])  # C4 纪律

    def test_input_provenance(self):
        self.assertEqual("deal-chengdu-2026-01-avg",
                         PREVIEW["inputs"]["unit_price_sqm"]["record_id"])
        for key in ("stat_period", "review_status", "coverage_type", "trust_tier"):
            self.assertIn(key, PREVIEW["inputs"]["unit_price_sqm"])
            self.assertIn(key, PREVIEW["inputs"]["annual_income_per_capita"])

    def test_renamed_not_standard_ratio(self):
        ans = PREVIEW["main_answer"]
        self.assertTrue(ans.startswith("成都人均收入购房年数（90㎡住宅）"))
        self.assertIn(" 年", ans)

    def test_preview_never_formal(self):
        self.assertEqual("research_preview", PREVIEW["result_kind"])


if __name__ == "__main__":
    unittest.main()
