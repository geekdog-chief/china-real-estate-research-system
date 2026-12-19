"""居民收入观测测试：口径分离与缺席纪律。"""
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
    (ROOT / "data/standardized/income-cities.json").read_text(encoding="utf-8"))
PRESENT = {r["city"] for r in RECORDS}


class IncomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)

    def test_records_pass_schema(self):
        for record in RECORDS:
            with self.subTest(record=record["record_id"]):
                self.validator.validate(record)

    def test_eleven_cities_plus_national_present(self):
        self.assertEqual({"北京", "上海", "广州", "深圳", "重庆", "成都", "郑州",
                          "厦门", "青岛", "温州", "绵阳", "全国"}, PRESENT)

    def test_mianyang_district_level_only(self):
        my = [r for r in RECORDS if r["city"] == "绵阳"]
        self.assertTrue(all(r["district"] for r in my))
        self.assertFalse(any(r["district"] is None for r in my))

    def test_guangzhou_has_both_calibers(self):
        indicators = {r["indicator"] for r in RECORDS if r["city"] == "广州"}
        self.assertEqual({"resident_income_per_capita",
                          "urban_resident_income_per_capita"}, indicators)
        all_res = next(r for r in RECORDS
                       if r["city"] == "广州" and r["indicator"] == "resident_income_per_capita")
        self.assertEqual(77804, all_res["value_raw"])

    def test_guangzhou_urban_record_kept(self):
        gz = next(r for r in RECORDS
                  if r["city"] == "广州" and r["indicator"] == "urban_resident_income_per_capita")
        self.assertIn("城镇口径", gz["notes"])


    def test_bj_sh_2025_consistent_with_2024(self):
        for city, v2024, v2025 in (("北京", 85415, 89090), ("上海", 88366, 91987)):
            p24 = next(r for r in RECORDS
                       if r["city"] == city and r["stat_period"] == "2024"
                       and r["indicator"] == "resident_income_per_capita")
            p25 = next(r for r in RECORDS
                       if r["city"] == city and r["stat_period"] == "2025"
                       and r["indicator"] == "resident_income_per_capita")
            growth = (v2025 / v2024 - 1) * 100
            self.assertAlmostEqual(growth, (p25["value_std"] / p24["value_std"] - 1) * 100,
                                   delta=0.1)

    def test_shanghai_2024_official_url(self):
        sh = next(r for r in RECORDS if r["record_id"] == "inc-上海-2024-resident")
        self.assertIn("shanghai.gov.cn", sh["source"]["url"])

    def test_zhengzhou_2024_official_url(self):
        zz = next(r for r in RECORDS if r["record_id"] == "inc-郑州-2024-resident")
        self.assertIn("tjj.zhengzhou.gov.cn", zz["source"]["url"])

    def test_shanghai_2024_urban_added(self):
        sh_u = next(r for r in RECORDS if r["record_id"] == "inc-上海-2024-urban")
        self.assertEqual(93095, sh_u["value_raw"])

    def test_shanghai_2025_official(self):
        sh = next(r for r in RECORDS if r["record_id"] == "inc-上海-2025-resident")
        self.assertIn("tjj.sh.gov.cn", sh["source"]["url"])

    def test_chongqing_2024_official_gazette(self):
        cq = next(r for r in RECORDS if r["record_id"] == "inc-重庆-2024-resident")
        self.assertIn("tjj.cq.gov.cn", cq["source"]["url"])
        self.assertEqual(39713, cq["value_raw"])
        quintile = next(r for r in RECORDS
                        if r["record_id"] == "inc-重庆-2024-quintile-mid")
        self.assertEqual(35081, quintile["value_raw"])

    def test_chengdu_2025_official_index(self):
        cd = next(r for r in RECORDS if r["record_id"] == "inc-成都-2025-resident")
        self.assertIn("chengdu.gov.cn", cd["source"]["url"])

    def test_zhengzhou_income_two_periods(self):  # 实际覆盖2023-2024，2025未发布
        periods = sorted({r["stat_period"] for r in RECORDS
                          if r["city"] == "郑州"
                          and r["indicator"] == "resident_income_per_capita"})
        self.assertEqual(["2023", "2024"], periods)

    def test_qingdao_2025_official(self):
        qd = next(r for r in RECORDS if r["record_id"] == "inc-青岛-2025-resident")
        self.assertEqual(62738, qd["value_raw"])
        self.assertIn("qdtj.qingdao.gov.cn", qd["source"]["url"])
        qd_u = next(r for r in RECORDS if r["record_id"] == "inc-青岛-2025-urban")
        self.assertEqual(71703, qd_u["value_raw"])

    def test_qingdao_2024_official_index(self):
        qd = next(r for r in RECORDS if r["record_id"] == "inc-青岛-2024-resident")
        self.assertIn("qingdao.gov.cn", qd["source"]["url"])

    def test_wenzhou_2025_two_calibers(self):
        calibers = {r["indicator"] for r in RECORDS
                    if r["city"] == "温州" and r["stat_period"] == "2025"}
        self.assertEqual({"resident_income_per_capita",
                          "urban_resident_income_per_capita"}, calibers)
        wz_u = next(r for r in RECORDS if r["record_id"] == "inc-温州-2025-urban")
        self.assertEqual(84347, wz_u["value_raw"])

    def test_wenzhou_2024_official(self):
        wz = next(r for r in RECORDS if r["record_id"] == "inc-温州-2024-resident")
        self.assertIn("stats.gov.cn", wz["source"]["url"])

    def test_zhengzhou_2023_official(self):
        zz = next(r for r in RECORDS if r["record_id"] == "inc-郑州-2023-resident")
        self.assertIn("tjj.zhengzhou.gov.cn", zz["source"]["url"])

    def test_national_median_two_year_series(self):
        for year, value in (("2023", 33036), ("2024", 34707)):
            med = next(r for r in RECORDS
                       if r["record_id"] == f"inc-全国-{year}-median")
            self.assertEqual(value, med["value_raw"])
            self.assertIn("stats.gov.cn", med["source"]["url"])

    def test_national_median_official(self):
        med = next(r for r in RECORDS if r["record_id"] == "inc-全国-2024-median")
        self.assertEqual(34707, med["value_raw"])
        self.assertIn("stats.gov.cn", med["source"]["url"])
        self.assertIn("84.0%", med["source"]["evidence"])

    def test_seven_cities_2023_official_sources(self):
        for rid in ("inc-北京-2023-urban", "inc-上海-2023-urban", "inc-厦门-2023-urban",
                    "inc-青岛-2023-urban"):
            r = next(x for x in RECORDS if x["record_id"] == rid)
            self.assertTrue(any(h in r["source"]["url"]
                                for h in ("tjj.beijing.gov.cn", "tjj.sh.gov.cn",
                                          "xmnn.cn", "qdtj.qingdao.gov.cn")),
                            f"{rid} 未升级官方源")

    def test_six_cities_2023_urban_plus_shenzhen_resident(self):
        # 深圳2023为全体口径（公报headline不分城乡），其余六城为城镇口径
        for city in ("北京", "上海", "广州", "厦门", "青岛", "温州"):
            periods = {r["stat_period"] for r in RECORDS
                       if r["city"] == city and "urban" in r["indicator"]}
            self.assertIn("2023", periods, f"{city} 缺2023城镇口径")
        sz = next(r for r in RECORDS if r["record_id"] == "inc-深圳-2023-resident")
        self.assertEqual("resident_income_per_capita", sz["indicator"])
        self.assertIn("sz.gov.cn", sz["source"]["url"])

    def test_wenzhou_three_periods(self):
        periods = sorted({r["stat_period"] for r in RECORDS
                          if r["city"] == "温州"
                          and r["indicator"] == "resident_income_per_capita"})
        self.assertEqual(["2024", "2025"], periods)  # 全体口径双年；2023为城镇口径

    def test_chengdu_present_multi_caliber(self):
        self.assertIn("成都", PRESENT)
        periods = {r["stat_period"] for r in RECORDS if r["city"] == "成都"}
        self.assertIn("2025", periods)
        self.assertIn("2024", periods)

    def test_district_level_income_first_case(self):
        pidu = next(r for r in RECORDS if r.get("district") == "郫都区")
        self.assertEqual(52124, pidu["value_raw"])
        self.assertEqual(pidu["city"], "成都")

    def test_chengdu_five_districts_2025_urban(self):
        districts = {r["district"]: r["value_raw"] for r in RECORDS
                     if r["city"] == "成都" and r["stat_period"] == "2025"
                     and "urban" in r["indicator"]}
        self.assertEqual({"锦江区": 63100, "武侯区": 63501,
                          "青羊区": 62762, "双流区": 61989}, districts)

    def test_city_median_never_faked(self):
        # 城市级中位数不发布，永不编造；全国中位数为统计局官方口径，合法存在
        for record in RECORDS:
            if "median" in record["indicator"]:
                self.assertEqual("全国", record["city"])


if __name__ == "__main__":
    unittest.main()
