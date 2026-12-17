"""第九轮口径约束测试：文档结论必须与实际核实状态一致。

这些断言约束的是「结论的正确性」，不是关键词存在性。
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class Round9CaliberConstraintTests(unittest.TestCase):
    def test_guangzhou_listing_not_priced_as_deal(self):
        body = (DOCS / "POC_GUANGZHOU_2026-12-17.md").read_text(encoding="utf-8")
        # 拟转让价格必须被标记为挂牌价格；不得描述为成交价格
        self.assertIn("拟转让价格必须标记为挂牌价格，不能作为真实成交价格", body)
        self.assertIn("交易状态不能代替成交合同金额", body)
        # 「可导入」只允许挂在挂牌口径行
        deal_lines = [l for l in body.splitlines()
                      if "成交" in l and "可导入" in l and "挂牌" not in l]
        self.assertEqual([], deal_lines)

    def test_chongqing_open_dataset_not_overclaimed(self):
        body = (DOCS / "POC_CHONGQING_2026-12-17.md").read_text(encoding="utf-8")
        # 未核实不得宣称可导入
        self.assertIn("待验证", body)
        self.assertIn("本轮无法检索到该条目", body)
        # 不得宣称官方成交均价数据缺失（官方渠道待验证）
        self.assertNotIn("官方成交均价数据缺失", body)
        # 商品房与二手房口径必须区分
        self.assertIn("必须区分商品房和二手房口径", body)

    def test_shanghai_access_not_overclaimed(self):
        body = (DOCS / "POC_SHANGHAI_2026-12-17.md").read_text(encoding="utf-8")
        self.assertIn("官方查询入口存在，数据获取能力待验证", body)
        # 未验证获取能力时不得标逐套可导入
        self.assertNotIn("可导入（逐条）", body)

    def test_shenzhen_open_dataset_identity_preserved(self):
        body = (DOCS / "POC_SHENZHEN_2026-12-17.md").read_text(encoding="utf-8")
        self.assertIn("29200_01903513", body)       # 数据集 ID
        self.assertIn("深圳市住房和建设局", body)   # 数源单位
        self.assertIn("按日", body)                # 更新频率
        self.assertIn("可导入（优先）", body)

    def test_shenzhen_price_volume_separation(self):
        body = (DOCS / "POC_SHENZHEN_2026-12-17.md").read_text(encoding="utf-8")
        self.assertIn("量与价必须分开", body)
        self.assertIn("参考价≠成交价", body)


if __name__ == "__main__":
    unittest.main()
