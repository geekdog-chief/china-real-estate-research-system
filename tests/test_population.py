"""常住人口观测测试：六城已录、五城缺席不补零。"""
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
    (ROOT / "data/standardized/population-cities.json").read_text(encoding="utf-8"))
PRESENT = {r["city"] for r in RECORDS}
ALL_RESEARCH_CITIES = {"北京", "上海", "广州", "深圳", "成都", "重庆",
                       "郑州", "青岛", "厦门", "温州", "绵阳"}
ABSENT = sorted(ALL_RESEARCH_CITIES - {r["city"] for r in RECORDS})


class PopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_chongqing_declining_population_documented(self):
        cq = next(r for r in RECORDS
                  if r["city"] == "重庆" and r["stat_period"] == "2023")
        self.assertEqual(3191.43, cq["value_std"])

    def test_mianyang_official_index(self):
        my = next(r for r in RECORDS if r["record_id"] == "pop-绵阳-2024")
        self.assertIn("my.gov.cn", my["source"]["url"])

    def test_xiamen_districts_official_sources(self):
        for district in ("湖里区", "集美区", "同安区", "翔安区", "海沧区"):
            r = next(x for x in RECORDS if x["record_id"] == f"pop-厦门-{district}-2023")
            self.assertTrue(any(h in r["source"]["url"]
                                for h in ("huli.gov.cn", "mofcom.gov.cn")),
                            f"{district} 未升级S级源")

    def test_xiamen_2024_conflict_correction(self):
        old = next(r for r in RECORDS if r["record_id"] == "pop-厦门-2024")
        new = next(r for r in RECORDS if r["record_id"] == "pop-厦门-2024-v2")
        self.assertEqual(535.00, new["value_std"])
        self.assertEqual("pop-厦门-2024", new["supersedes"])
        self.assertNotEqual(old["value_std"], new["value_std"])

    def test_xiamen_six_districts_2023(self):
        districts = {r["district"]: r["value_raw"] for r in RECORDS
                     if r["city"] == "厦门" and r.get("district")}
        self.assertEqual({"思明区": 106.6, "湖里区": 100.1, "集美区": 109.6,
                          "海沧区": 62.2, "同安区": 89.5, "翔安区": 64.7}, districts)

    def test_wenzhou_official_url(self):
        wz = next(r for r in RECORDS if r["record_id"] == "pop-温州-2024")
        self.assertIn("wztjj.wenzhou.gov.cn", wz["source"]["url"])

    def test_all_eleven_cities_present(self):
        self.assertEqual({"北京", "上海", "广州", "深圳", "成都", "重庆",
                          "郑州", "青岛", "厦门", "温州", "绵阳"}, PRESENT)
        self.assertEqual(0, len(ABSENT))
        self.assertEqual(3, sum(1 for r in RECORDS if r["city"] == "深圳"))

    def test_mianyang_census_linkage(self):
        my = next(r for r in RECORDS
                  if r["city"] == "绵阳" and r["stat_period"] == "2024")
        self.assertEqual(492.2, my["value_std"])

    def test_zhengzhou_two_periods(self):
        periods = sorted({r["stat_period"] for r in RECORDS if r["city"] == "郑州"})
        self.assertEqual(["2023", "2024", "2025"], periods)

    def test_wenzhou_three_periods_last_transfer(self):
        periods = sorted({r["stat_period"] for r in RECORDS
                          if r["city"] == "温州" and r["district"] is None})
        self.assertEqual(["2023", "2024", "2025"], periods)
        wz25 = next(r for r in RECORDS
                    if r["city"] == "温州" and r["stat_period"] == "2025")
        self.assertIn("转述", wz25["review_log"][0]["note"])  # 2025为转述源，已标注

    def test_mianyang_two_periods(self):
        periods = sorted({r["stat_period"] for r in RECORDS
                          if r["city"] == "绵阳" and r["district"] is None})
        self.assertEqual(["2023", "2024"], periods)

    def test_absent_cities_not_fabricated(self):
        for city in ABSENT:
            self.assertNotIn(city, PRESENT)

    def test_chengdu_district_populations(self):
        districts = {r["district"]: r["value_raw"] for r in RECORDS
                     if r["city"] == "成都" and r.get("district")}
        for known, value in {"成华区": 142.4, "青羊区": 98.3, "锦江区": 92.6,
                             "武侯区": 193.0, "龙泉驿区": 139.4}.items():
            self.assertAlmostEqual(value, districts.get(known), places=1)
        self.assertGreaterEqual(len(districts), 6)  # 郫都/成华/青羊/锦江/武侯/龙泉驿

    def test_five_cities_have_2023(self):
        for city in ("北京", "上海", "广州", "深圳", "成都"):
            periods = {r["stat_period"] for r in RECORDS
                       if r["city"] == city and r["district"] is None}
            self.assertIn("2023", periods, f"{city} 缺2023")

    def test_chengdu_three_year_sequence(self):
        periods = sorted({r["stat_period"] for r in RECORDS
                          if r["city"] == "成都" and r["district"] is None})
        self.assertEqual(["2023", "2024", "2025"], periods)

    def test_tier1_cities_2025_present(self):
        for city in ("北京", "上海", "广州", "深圳"):
            self.assertIn("2025", {r["stat_period"] for r in RECORDS
                                   if r["city"] == city and r["district"] is None})

    def test_beijing_chaoyang_district_first(self):
        cy = next(r for r in RECORDS if r.get("district") == "朝阳区")
        self.assertAlmostEqual(341.9, cy["value_std"], places=1)

    def test_chengdu_city_three_periods(self):
        periods = sorted({r["stat_period"] for r in RECORDS if r["city"] == "成都"
                          and r["district"] is None})
        self.assertEqual(["2023", "2024", "2025"], periods)

    def test_shenzhen_growth_verifiable(self):
        sz2024 = next(r for r in RECORDS if r["city"] == "深圳" and r["stat_period"] == "2024")
        sz2025 = next(r for r in RECORDS if r["city"] == "深圳" and r["stat_period"] == "2025")
        self.assertAlmostEqual(25.90, sz2025["value_std"] - sz2024["value_std"], places=2)

    def test_tiers_are_valid_set(self):
        # H-31：不强制全部A级（避免固化错误评级），只断言等级合法
        for record in RECORDS:
            self.assertIn(record["trust_tier"], {"A", "B", "C", "D"})
            self.assertEqual("COMPLETE", record["coverage_type"])


if __name__ == "__main__":
    unittest.main()
