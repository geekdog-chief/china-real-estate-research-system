"""房价收入比测试（宪法 V1.0.1 C 章验收口径，手工可复算）。

基准案例：单价 15000 元/㎡ × 90 ㎡ = 总价 135 万；
人均收入 6 万，家庭规模 2.5 人/户 → 家庭收入 15 万 → 家庭房价收入比 9.0。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from housing_affordability import (housing_price_income_ratio,
                                   HouseholdEvidence, CALIBER_AREAS)


EVIDENCE = HouseholdEvidence(
    source="成都2024统计年鉴",
    source_url="https://example.org/chengdu-yearbook-2024",
    locator="表3-2 家庭户规模",
    region="成都", year=2024,
    size_value=2.5, size_unit="人/户")


class AffordabilityTests(unittest.TestCase):
    def test_household_ratio_hand_computable(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE,
                                       region="成都")
        self.assertAlmostEqual(9.0, r.ratio)  # 1350000 / 150000

    def test_per_capita_mode_produces_no_family_ratio(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="per_capita")
        self.assertIsNone(r.ratio)
        self.assertEqual("per_capita", r.income_basis)

    def test_household_requires_structured_evidence(self):
        with self.assertRaisesRegex(ValueError, "C4"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household")
        with self.assertRaisesRegex(ValueError, "C4"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5,
                                       household_evidence="成都2024统计年鉴")

    def test_evidence_requires_all_seven_fields(self):
        cases = [
            HouseholdEvidence(source="", source_url="u", locator="l",
                              region="成都", year=2024, size_value=2.5, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="", locator="l",
                              region="成都", year=2024, size_value=2.5, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="u", locator="",
                              region="成都", year=2024, size_value=2.5, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="", year=2024, size_value=2.5, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="成都", year=0, size_value=2.5, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="成都", year=2024, size_value=0, size_unit="人/户"),
            HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="成都", year=2024, size_value=2.5, size_unit=""),
        ]
        for bad in cases:
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "C4"):
                    housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                               household_size=2.5, household_evidence=bad,
                                               region="成都")

    def test_region_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "区域不匹配"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE,
                                       region="重庆")

    def test_year_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "年份不匹配"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE,
                                       region="成都", stat_year=2025)

    def test_matching_region_and_year_accepted(self):
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE,
                                       region="成都", stat_year=2024)
        self.assertAlmostEqual(9.0, r.ratio)
        self.assertIn("2.5人/户", r.caliber)
        self.assertIn("表3-2", r.caliber)

    def test_size_must_match_evidence_value(self):
        e31 = HouseholdEvidence(source="s", source_url="u", locator="l",
                                  region="成都", year=2024, size_value=3.1,
                                  size_unit="人/户")
        ok = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                        household_size=3.1, household_evidence=e31,
                                        region="成都")
        self.assertAlmostEqual(ok.ratio, 1350000 / (60000 * 3.1))
        with self.assertRaisesRegex(ValueError, "不一致"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=e31,
                                       region="成都")

    def test_size_defaults_to_evidence_value(self):
        e31 = HouseholdEvidence(source="s", source_url="u", locator="l",
                                region="成都", year=2024, size_value=3.1,
                                size_unit="人/户")
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=e31, region="成都")
        self.assertAlmostEqual(3.1, r.household_size)
        self.assertIn("3.1人/户", r.caliber)

    def test_city_level_evidence_rejected_for_district_study(self):
        city_e = HouseholdEvidence(source="s", source_url="u", locator="l",
                                   region="成都市", year=2024, size_value=2.5,
                                   size_unit="人/户")  # 市级证据，无区级代码
        with self.assertRaisesRegex(ValueError, "不匹配"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=city_e,
                                       region="成都市锦江区", area_code="510104")

    def test_area_code_mismatch_rejected(self):
        dist_e = HouseholdEvidence(source="s", source_url="u", locator="l",
                                   region="成都市锦江区", year=2024, size_value=2.5,
                                   size_unit="人/户", area_code="510104")
        with self.assertRaisesRegex(ValueError, "行政区代码不一致"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=dist_e,
                                       region="成都市武侯区", area_code="510107")

    def test_area_code_match_accepted(self):
        dist_e = HouseholdEvidence(source="s", source_url="u", locator="l",
                                   region="成都市锦江区", year=2024, size_value=2.5,
                                   size_unit="人/户", area_code="510104")
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=dist_e,
                                       region="成都市锦江区", area_code="510104",
                                       stat_year=2024)
        self.assertAlmostEqual(9.0, r.ratio)

    def test_containment_no_longer_matches(self):
        # 严格相等：包含关系不构成匹配（旧逻辑会错误放行）
        e = HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="成都市", year=2024, size_value=2.5,
                              size_unit="人/户")
        with self.assertRaisesRegex(ValueError, "不匹配"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=e, region="成都市锦江区")

    def test_region_and_area_code_both_missing_rejected(self):
        with self.assertRaisesRegex(ValueError, "必须提供 region 或 area_code"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_size=2.5, household_evidence=EVIDENCE)

    def test_code_matches_but_names_contradict_rejected(self):
        e = HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="重庆", year=2024, size_value=2.5,
                              size_unit="人/户", area_code="510104")
        with self.assertRaisesRegex(ValueError, "名称矛盾"):
            housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=e,
                                       region="成都", area_code="510104")

    def test_code_and_alias_name_accepted(self):
        e = HouseholdEvidence(source="s", source_url="u", locator="l",
                              region="成都市", year=2024, size_value=2.5,
                              size_unit="人/户", area_code="510100")
        r = housing_price_income_ratio(15000, 90, 60000, income_basis="household",
                                       household_evidence=e,
                                       region="成都", area_code="510100")
        self.assertAlmostEqual(9.0, r.ratio)

    def test_caliber_areas_preserved(self):
        self.assertEqual((70, 90, 120), CALIBER_AREAS)

    def test_non_positive_inputs_rejected(self):
        for args in ((0, 90, 60000), (15000, -90, 60000), (15000, 90, 0),
                     (float("nan"), 90, 60000)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    housing_price_income_ratio(*args)


if __name__ == "__main__":
    unittest.main()
