"""四城数据源 POC 文档回归测试（1C 第一批：上海/广州/深圳/重庆）。

目的：防止未来编辑丢失已核实的来源链接与口径纪律结论。
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

POCS = {
    "POC_SHANGHAI_2026-12-17.md": [
        "https://www.fangdi.com.cn/",
        "便民查询",
        "2025-08-14",          # 链家隐藏成交价时点
        "待验证",
        "仅参考",
    ],
    "POC_GUANGZHOU_2026-12-17.md": [
        "https://zfcj.gz.gov.cn/zfcj/fyxx/surplusHouseDetail/",
        "不得用作二手房成交依据",
        "拟转让价格",
        "挂牌价格",
    ],
    "POC_SHENZHEN_2026-12-17.md": [
        "opendata.sz.gov.cn",
        "量与价必须分开",
        "参考价≠成交价",
        "可导入（优先）",
    ],
    "POC_CHONGQING_2026-12-17.md": [
        "已隐藏",
        "不断言缺失",
        "待验证",
        "data.cq.gov.cn",
    ],
}


class FourCityPocRegressionTests(unittest.TestCase):
    def test_all_four_poc_documents_exist(self):
        for name in POCS:
            with self.subTest(name=name):
                self.assertTrue((DOCS / name).exists(), f"缺少 {name}")

    def test_key_evidence_and_discipline_preserved(self):
        for name, phrases in POCS.items():
            body = (DOCS / name).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(name=name, phrase=phrase):
                    self.assertIn(phrase, body)

    def test_shanghai_doc_records_beike_hiding(self):
        body = (DOCS / "POC_SHANGHAI_2026-12-17.md").read_text(encoding="utf-8")
        self.assertIn("隐藏", body)
        self.assertIn("仅参考", body)

    def test_no_city_claims_importable_without_source(self):
        # 每份文档必须有判定表且至少一条"可导入"或明确缺失声明
        for name in POCS:
            body = (DOCS / name).read_text(encoding="utf-8")
            self.assertIn("判定表", body)
            self.assertTrue("可导入" in body or "不可导入" in body or "缺失" in body)


if __name__ == "__main__":
    unittest.main()
