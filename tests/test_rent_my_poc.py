"""绵阳租金渠道（正结果）与四城待查（登记）测试。"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/POC_RENT_MIANYANG_ZZ_QD_XM_WZ_2026-12-19.md"


class RentMyPocTests(unittest.TestCase):
    def test_mianyang_positive_result(self):
        body = DOC.read_text(encoding="utf-8")
        for phrase in ["半年度", "1529", "zjw.my.gov.cn", "可导入",
                       "不作为定价标准和依据", "待逐街道转录"]:
            self.assertIn(phrase, body)

    def test_four_cities_not_overclaimed(self):
        body = DOC.read_text(encoding="utf-8")
        self.assertIn("待查", body)
        self.assertIn("不断言不存在", body)


if __name__ == "__main__":
    unittest.main()
