"""穗深渝租金渠道调查文档回归测试。"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/POC_RENT_SHENZHEN_GUANGZHOU_CHONGQING_2026-12-19.md"


class RentSzGzCqPocTests(unittest.TestCase):
    def test_key_conclusions_present(self):
        body = DOC.read_text(encoding="utf-8")
        for phrase in ["第二十九条", "2025-09-15", "指导租金", "政策价非市场价",
                       "不可导入（本轮调查）", "成都格式入库"]:
            self.assertIn(phrase, body)

    def test_policy_rent_not_market_rent(self):
        body = DOC.read_text(encoding="utf-8")
        self.assertIn("不得混用", body)


if __name__ == "__main__":
    unittest.main()
