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
        data_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "data").rglob("*")
                      if p.is_file() and p.name != "README.md"}
        self.assertEqual({"data/auxiliary/nbs-resale-price-index-2026-11.json"}, data_files)
        record = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2026-11.json")
                            .read_text(encoding="utf-8-sig"))
        self.assertEqual("previous_period=100", record["unit"])
        observation = record["observations"][0]
        self.assertEqual("成都", observation["city"])
        self.assertTrue(observation["source_url"].startswith("https://www.stats.gov.cn/"))
        self.assertIn("非行政区成交均价", observation["coverage_note"])


if __name__ == "__main__":
    unittest.main()
