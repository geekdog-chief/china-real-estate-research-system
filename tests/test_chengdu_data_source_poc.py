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

    def test_restricted_database_is_not_treated_as_open_data(self):
        self.assertIn("已购资源", self.text)
        self.assertIn("不能当作开放数据", self.text)
        self.assertIn("授权前不导出", self.text)

    def test_price_reference_and_price_index_are_not_misrepresented(self):
        self.assertIn("参考价并非实际成交记录", self.text)
        self.assertIn("指数不提供目标行政区实际成交均价", self.text)

    def test_only_provenanced_auxiliary_index_is_in_data_directory(self):
        data_file = ROOT / "data/auxiliary/nbs-resale-price-index-2026-11.json"
        data_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "data").rglob("*")
                      if p.is_file() and p.name != "README.md"}
        self.assertEqual({"data/auxiliary/nbs-resale-price-index-2026-11.json"}, data_files)
        record = json.loads(data_file.read_text(encoding="utf-8-sig"))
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


if __name__ == "__main__":
    unittest.main()
