"""京沪租金渠道调查文档回归测试。"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/POC_RENT_BEIJING_SHANGHAI_2026-12-19.md"


class RentBjShPocTests(unittest.TestCase):
    def test_doc_exists_with_key_conclusions(self):
        body = DOC.read_text(encoding="utf-8")
        for phrase in ["租金监测和发布机制", "不可导入", "维持 C 级", "九折",
                       "caixin.com", "shanghai.gov.cn"]:
            self.assertIn(phrase, body)

    def test_negative_result_not_overclaimed(self):
        body = DOC.read_text(encoding="utf-8")
        self.assertIn("本轮调查", body)  # 不断言永久不存在
        self.assertNotIn("京沪均无官方租金", body.replace("本轮调查", ""))


if __name__ == "__main__":
    unittest.main()
