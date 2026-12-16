from pathlib import Path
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
        self.assertGreaterEqual(self.text.count("https://"), 5)

    def test_no_market_values_are_added_to_the_data_directory(self):
        data_files = [p for p in (ROOT / "data").rglob("*") if p.is_file() and p.name != "README.md"]
        self.assertEqual([], data_files)

    def test_readme_points_to_the_current_poc(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("DATA_SOURCE_POC_CHENGDU_2026-12-16.md", readme)
        self.assertNotIn("数据源 POC：尚未开始", readme)


if __name__ == "__main__":
    unittest.main()
