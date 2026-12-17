"""四城数据源 POC 文档回归测试（1C 第二批：郑州/青岛/厦门/温州）。"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

POCS = {
    "POC_ZHENGZHOU_2026-12-17.md": [
        "待核实",
        "缺失：标 NULL",
        "郑好房",
        "不得把「可交易」当作「数据可导入」",
    ],
    "POC_QINGDAO_2026-12-17.md": [
        "zhufang.qingdao.gov.cn:8081",
        "可导入",
        "非成交价中位数",
        "西海岸新区",
    ],
    "POC_XIAMEN_2026-12-17.md": [
        "待核实",
        "不得据本文件声称",
        "仅参考",
    ],
    "POC_WENZHOU_2026-12-17.md": [
        "data.wenzhou.gov.cn",
        "可导入",
        "已隐藏",
        "市区",
    ],
}


class Batch2PocRegressionTests(unittest.TestCase):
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

    def test_each_doc_has_judgment_table(self):
        for name in POCS:
            body = (DOCS / name).read_text(encoding="utf-8")
            self.assertIn("判定表", body)
            self.assertTrue("可导入" in body or "待核实" in body or "不可导入" in body)


if __name__ == "__main__":
    unittest.main()
