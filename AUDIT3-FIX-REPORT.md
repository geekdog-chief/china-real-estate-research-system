# 第三轮审计整改交付报告

- 整改人：Kimi（2026-12-17 00:35 +08）
- 审计基线：0c6969f
- 应用方式：解压到仓库根目录。不修改宪法原文，不删除历史数据，不降低
  数据质量要求，不扩大产品范围。

## 一、P1：JSON Schema 与历史数据兼容

根因：第二轮新增 Schema 要求 `source.name`/`source.published_on` 必填，
但 12 期数据**没有任何一期**含 `source.name`（历史格式 source 仅
url/table/transcription，发布日期在数据集级）。

修复：逐份核验全部 12 期实际字段后，建立**显式双格式契约**：
- `nbs-resale-price-index-legacy.schema.json`：legacy v1（2025-12 至
  2026-10，11 期）——数据集级 reference_month/published_on，unit 为对象，
  source 三字段；
- `nbs-resale-price-index.schema.json`：current v2（2026-11 起）——
  观测行级月份/发布日期，unit 为字符串，source 含 published_on；
- `validate_json_schema.py` 按内容自动识别格式，两种格式都无法匹配的
  文件直接报错（不猜）。真实性要求两格式一致：官方 URL 限定
  stats.gov.cn、`表2` 表名、transcription=manual、基期说明、恰好 10 城
  观测、数值范围 (0,200]。历史数据零改动，未补造任何字段。

## 二、P1：行政区 Schema 实际数据校验

`validate_json_schema.py` 新增：扫描 `data/reference/` 下全部行政区数据
文件（排除 *.schema.json），用 Draft202012Validator 逐份校验。当前仓库
**不存在**行政区数据文件，脚本如实报告"未发现"并继续（Schema 与业务
校验器就位）。业务校验层（src/admin_area_reference.py）完全保留。
两层独立，未合并。

## 三、P1：法拍成交率口径

ADR-0003 与提示词同步修订：
- `listing_count`/`deal_count` 为独立月度流量，明确不属于同一资产队列；
- `deal_rate` 只按来源公布口径记录（对象含 value/numerator/denominator/
  statistical_object/quote），来源未公布则 NULL，**禁止用当月成交量÷
  当月挂拍量自动生成**；
- 未来事件数据的"当月已结束有效事件成交率"预留口径：分母只含结果明确的
  有效结束事件，撤回/中止/暂缓/未知/未结束排除；
- 模型 B 审核提示词增加对 deal_rate 分子分母原文的强制核对。

## 四、P1：NBS 原始证据链

- 明确区分 `official.snapshot_sha256`（官方原始页面/文件快照哈希，未保存
  快照时为 null，**绝不把转录 JSON 哈希冒充为官方原始文件哈希**）与
  `transcription.sha256`（转录 JSON 哈希，可复算）；
- 新增持久化台账 `data/auxiliary/nbs-evidence-ledger.jsonl`（append-only，
  按 release_file 合并，已登记字段永不覆盖）；
- 台账字段：官方 URL/表名/发布时间/原文定位、转录人/转录时间（历史记录
  未知即 null）、复核人/复核时间/复核状态（默认 not_independently_reviewed）；
- 脚本检测台账登记后文件变更并警告；Schema 增加可选 review 对象作为
  记录机制。未编造任何历史证据。

## 五、P2：家庭房价收入比证据结构

HouseholdEvidence 扩展为七要素：source、source_url、locator（页码/表
号）、region、year、size_value、size_unit，缺一即拒绝（C4）。新增
region/stat_year 匹配校验：证据区域与年份不匹配直接报错（支持"成都"与
"成都市"式包含匹配）。人均模式 ratio=None 规则保留。校准口径字符串随
结果记录数值、单位、区域、年份、来源与定位。

## 六、P2：PENDING 输入校验纪律

conservative_valuation 全部四个函数改为**先全量输入校验、后状态分支**：
PENDING 只豁免估值生成，不豁免输入合法性——零值、负数、NaN、Infinity
在任何状态下都报错。公式未动。

## 七、P2：行政区历史关系数据复核

validate_dataset 新增（均基于第一遍登记的 area 有效期索引）：
- 父级引用必须指向存在的区域（unknown parent area）；
- 父级版本有效期必须完全落在父级自身有效期内；
- 父级版本有效期必须落在子区域自身有效期内；
- 名称版本、代码历史有效期必须落在区域自身有效期内。
现有循环检测、代码唯一性、映射重叠检查全部保留。仓库当前无行政区实际
数据文件，复核以 DEMO 固件与负向测试执行（如实声明，不冒充已复核真实
数据）。

## 八、测试结果（本地实测）

- `scripts/validate_json_schema.py`：3 个 Schema 自身合法；12 期 NBS 数据
  按各自格式契约全部通过（11 legacy + 1 current）。
- `scripts/nbs_evidence.py`：12 条台账生成成功，全部
  not_independently_reviewed。
- 单元测试：**Ran 70 tests, OK（0 failures, 0 errors）**——含整改后的
  5 个测试文件（估值/回撤/房价收入比/行政区/Schema 契约）。
- 本地未运行：仓库其余历史测试（test_nbs_price_index 等依赖完整仓库
  数据文件与 docs，已在 CI 既有通过基础上做最小改动，未触碰其断言）。
- **需在完整仓库执行**：`python scripts/check_all.py` 四步全绿后推送，
  并确认 GitHub Actions 在最新 SHA 通过（第 30 次运行失败的那一步）。

## 九、未完成/待办（明确列出）

1. 完整仓库回归 + Actions 验证需在你本地/CI 执行，我无法推送。
2. CSV 导出与宪法第八条的冲突裁决仍悬置（本轮未触碰）。
3. ADR-0002 批准依据追认仍待确认。

## 十、声明

- 未修改 DEVELOPMENT_CONSTITUTION_V1.0.1.md；
- 未改动 data/auxiliary/ 下任何已入库数据文件的数值与元数据；
- 未删除任何测试；
- 法拍口径变化属审计要求的口径修正，非产品范围扩张；
- 测试通过 ≠ 数据真实性得到证明：转录复核状态仍为
  not_independently_reviewed，如实展示。
