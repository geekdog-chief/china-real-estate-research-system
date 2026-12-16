from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]
POC = ROOT / "docs" / "DATA_SOURCE_POC_CHENGDU_2026-12-16.md"


class ChengduDataSourcePocRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = POC.read_text(encoding="utf-8")

    def test_required_research_domains_are_explicit(self):
        for label in ("二手住宅成交", "租金", "法拍", "辅助统计"):
            with self.subTest(label=label):
                self.assertIn(label, self.text)

    def test_mianyang_new_home_statistics_are_not_substituted_for_resale_prices(self):
        self.assertIn("绵阳不在国家统计局 70 城住宅价格调查范围", self.text)
        self.assertIn("不得用新建商品房销售", self.text)
        self.assertIn("UNKNOWN / 未找到可核验公开来源", self.text)

    def test_unverified_sources_are_not_claimed_as_automated(self):
        self.assertIn("不具备实施依据", self.text)
        self.assertIn("未验证", self.text)
        self.assertIn("没有创建爬虫或定时任务", self.text)

    def test_evidence_and_limitations_are_recorded(self):
        self.assertIn("## 来源证据", self.text)
        self.assertIn("## 本记录的限制", self.text)
        self.assertGreaterEqual(self.text.count("https://"), 8)

    def test_admin_area_research_keeps_official_codes_and_survey_codes_separate(self):
        research = (ROOT / "docs" / "ADMIN_AREA_SOURCE_RESEARCH_2026-12-16.md").read_text(encoding="utf-8")
        self.assertIn("官方行政区划代码", research)
        self.assertIn("特定 70 城调查报表编码", research)
        self.assertIn("不可以用作 11 城完整、当前的法定行政区目录", research.replace("可用", "可以用"))
        self.assertIn("Schema v1.0.0 已按 ADR-0002 建立", research)
        self.assertIn("行政区种子数据尚未创建", research)
        self.assertIn("正式地区记录仍须等待当前官方快照核验", research)

    def test_broker_directory_is_not_misrepresented_as_transaction_data(self):
        self.assertIn("房地产经纪机构信息", self.text)
        self.assertIn("不能用作交易价格数据", self.text)
        self.assertIn("HTTP 412", self.text)
        self.assertIn("未绕过限制", self.text)

    def test_judicial_auction_publication_is_not_misrepresented_as_reuse_permission(self):
        auction = (ROOT / "docs" / "POC_JUDICIAL_AUCTIONS_CHENGDU_2026-12-16.md").read_text(encoding="utf-8")
        self.assertIn("不证明第三方获得了批量下载/API", auction)
        self.assertIn("本系统不采集、不存储身份信息", auction)
        self.assertIn("未知税费/欠费/腾退/维修成本不得填零", auction)
        self.assertIn("成都具体平台页面", auction)

    def test_restricted_database_is_not_treated_as_open_data(self):
        self.assertIn("已购资源", self.text)
        self.assertIn("不能当作开放数据", self.text)
        self.assertIn("授权前不导出", self.text)

    def test_mianyang_internal_transaction_system_is_not_misrepresented_as_public_data(self):
        self.assertIn("网签合同、楼盘表、竣工验收备案", self.text)
        self.assertIn("官方方案曾安排这些业务数据域", self.text)
        self.assertIn("不能证明相关系统按计划建成并仍在运行", self.text)
        self.assertIn("不证明这些数据公开可下载", self.text)
        self.assertIn("当前仍无可导入的绵阳二手住宅成交数据源", self.text)

    def test_price_reference_and_price_index_are_not_misrepresented(self):
        self.assertIn("参考价并非实际成交记录", self.text)
        self.assertIn("指数不提供目标行政区实际成交均价", self.text)

    def test_rent_level_publications_are_not_misrepresented_as_executed_rents(self):
        self.assertIn("官方参考租金水平", self.text)
        self.assertIn("不能称为实际成交租金、已签约租金或市场挂牌租金", self.text)
        self.assertIn("统计方法、样本量与代表性", self.text)
        self.assertIn("批量下载/API及再利用许可", self.text)
        self.assertIn("不转录报道图片中的数值", self.text)
        self.assertIn("条例第三十二条", self.text)

    def test_only_provenanced_auxiliary_index_is_in_data_directory(self):
        data_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "data" / "auxiliary").rglob("*")
                      if p.is_file() and p.name != "README.md"}
        months = ("2025-12", "2026-01", "2026-02", "2026-03", "2026-04",
                  "2026-05", "2026-06", "2026-07", "2026-08", "2026-09",
                  "2026-10", "2026-11")
        expected_files = {f"data/auxiliary/nbs-resale-price-index-{month}.json"
                          for month in months}
        self.assertEqual(expected_files, data_files)
        record = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2026-11.json")
                            .read_text(encoding="utf-8-sig"))
        self.assertEqual("previous_period=100", record["unit"])
        observations = record["observations"]
        cities = {observation["city"] for observation in observations}
        self.assertEqual({"北京", "上海", "广州", "深圳", "成都", "重庆",
                          "郑州", "青岛", "厦门", "温州"}, cities)
        self.assertNotIn("绵阳", cities)
        self.assertEqual(10, len(observations))
        self.assertTrue(record["source"]["url"].startswith("https://www.stats.gov.cn/"))
        self.assertIn("非行政区", record["coverage_note"])
        self.assertIn("2025年", record["index_base_note"])

    def test_each_new_month_has_ten_provenanced_focus_city_records(self):
        focus_cities = {"北京", "上海", "广州", "深圳", "成都", "重庆",
                        "郑州", "青岛", "厦门", "温州"}
        for month in ("2026-02", "2026-03", "2026-04", "2026-05", "2026-06",
                      "2026-07", "2026-08", "2026-09", "2026-10"):
            with self.subTest(month=month):
                record = json.loads((ROOT / f"data/auxiliary/nbs-resale-price-index-{month}.json")
                                    .read_text(encoding="utf-8-sig"))
                self.assertEqual(month, record["reference_month"])
                self.assertEqual(focus_cities, {row["city"] for row in record["observations"]})
                self.assertTrue(record["source"]["url"].startswith("https://www.stats.gov.cn/"))
                self.assertEqual("manual", record["source"]["transcription"])
                self.assertEqual(10, len(record["observations"]))
                for row in record["observations"]:
                    for field in ("month_on_month_index", "year_on_year_index", "year_to_date_index"):
                        self.assertIsInstance(row[field], (int, float))
                        self.assertGreater(row[field], 0)
                        self.assertLess(row[field], 200)

    def test_official_index_observations_keep_the_2026_base_break(self):
        december = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2025-12.json")
                              .read_text(encoding="utf-8-sig"))
        january = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2026-01.json")
                             .read_text(encoding="utf-8-sig"))
        self.assertEqual(10, len(december["observations"]))
        self.assertEqual(10, len(january["observations"]))
        self.assertIn("distinct", december["base_period_note"])
        self.assertIn("不得未经校准", january["base_period_note"])
        self.assertNotIn("year_to_date_index", january["observations"][0])


class BeijingDataSourcePocRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "docs" / "DATA_SOURCE_POC_BEIJING_2026-12-16.md").read_text(encoding="utf-8")

    def test_does_not_promote_mixed_district_signings_to_residential_data(self):
        self.assertIn("无法确认只含住宅", self.text)
        self.assertIn("不能直接当成行政区住宅成交量", self.text)
        self.assertIn("未验证到满足本系统核心要求", self.text)

    def test_does_not_claim_price_series_or_automation(self):
        self.assertIn("未验证到可导入来源", self.text)
        self.assertIn("没有创建爬虫、定时任务或正式数据集", self.text)
        self.assertIn("不以其替代成交均价或逐笔成交数据", self.text)

    def test_records_source_terms_and_pii_boundary(self):
        self.assertIn("免费获取并享有非排他使用权", self.text)
        self.assertIn("同时要求注明来源并及时备案应用情况", self.text)
        self.assertIn("门牌号、业务编号", self.text)
        self.assertGreaterEqual(self.text.count("https://"), 5)

    def test_download_login_response_is_not_misreported_as_dataset(self):
        self.assertIn("直接下载链接返回登录页", self.text)
        self.assertIn("服务器返回了“个人中心”登录页面", self.text)
        self.assertIn("不得绕过登录或验证码", self.text)
        self.assertIn("没有创建账号凭据", self.text)

    def test_official_price_index_is_kept_as_auxiliary_survey_data(self):
        self.assertIn("二手住宅价格调查采用非全面调查", self.text)
        self.assertIn("数据来源于房地产经纪机构", self.text)
        self.assertIn("不能替代行政区成交均价", self.text)


if __name__ == "__main__":
    unittest.main()
