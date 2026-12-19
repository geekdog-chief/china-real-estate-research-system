# 绵阳官方租金转录模板（2026-12-19）

数据源：绵阳市住建委三期公示 PDF（链接见 docs/POC_RENT_MIANYANG_*）。
操作：下载 PDF → 逐街道抄录下表 → 存 data/standardized/rent-mianyang-YYYY-H1.json
→ 跑 python scripts/check_all.py。

| 字段 | 填法 |
|------|------|
| record_id | rent-my-{街道拼音}-{YYYYH1}，如 rent-my-fuchengjie-2024H1 |
| city | 绵阳 |
| district | 涪城区/游仙区/安州区/高新区/经开区/科技城新区（功能区按ADR-0002标注） |
| indicator | official_rent_residential_street |
| value_raw / value_std | PDF 中住宅类租金（元/㎡·月），数字 |
| stat_period | 2023-H2 / 2024-H1 / 2024-H2 |
| published_at | 公示发布日期（2023-12-21 / 2024-06-27 / 2025-03-20） |
| source.url | 对应期公示链接（见 POC 文档） |
| source.evidence | 照抄 PDF 行：街道名+数值+页码 |
| trust_tier | A（官网原文） |
| coverage_type | SAMPLE |
| notes | 官方声明"仅供参考不作为定价依据"随记录保留 |

禁止：跨功能区与法定区混算；公寓/宿舍类入住宅口径。
