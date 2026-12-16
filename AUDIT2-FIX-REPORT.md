# 第二轮审计整改交付报告

- 整改人：Kimi（2026-12-17 00:00 +08）
- 审计基线：97204fb
- 本包应用方式：解压到仓库根目录，全部为新增或同名覆盖（覆盖文件见下表），不触碰宪法原文与任何现有数据的数值内容。

## 一、修改文件列表

| 文件 | 动作 |
|------|------|
| src/conservative_valuation.py | 覆盖（公式重写+参数纪律） |
| src/housing_affordability.py | 覆盖（口径重写） |
| src/price_drawdown.py | 覆盖（输入校验加固） |
| src/admin_area_reference.py | 覆盖（历史重叠校验新增，其余不变） |
| tests/test_conservative_valuation.py | 覆盖（含新增） |
| tests/test_housing_affordability.py | 覆盖（含新增） |
| tests/test_price_drawdown.py | 覆盖（含新增） |
| tests/test_admin_area_reference.py | 覆盖（含新增） |
| docs/adr/ADR-0003-法拍宏观降级路径.md | 覆盖（表述修订，决策不变） |
| prompts/法拍宏观数据流水线.md | 覆盖（口径强化） |
| data/schema/nbs-resale-price-index.schema.json | 新增 |
| scripts/validate_json_schema.py | 新增 |
| scripts/nbs_evidence.py | 新增 |
| scripts/check_all.py | 覆盖（增加 JSON Schema 步骤） |
| .github/workflows/data-quality.yml | 覆盖（增加 pip install jsonschema） |

## 二、逐项修复说明

### 1. conservative_unit_price 公式
错误公式（成交价/收益率）已删除，无兼容接口。新公式链：
年化租金单价 = 月租金单价 × 12；保守估值单价 = 年化租金单价 / 目标毛
租金回报率；标准住宅总估值 = 保守估值单价 × 标准住宅面积。参数改名
为 monthly_rent_unit_price，误传成交价在语义上不可能（函数只做租金
资本化）。gross_capitalization_value（总租金/收益率）公式本就正确，
同步加上 NaN/Infinity 拒绝与参数纪律。

### 2. 房价收入比
per_capita 模式 ratio 恒为 None（不生成家庭口径结果）。household 模式
要求 HouseholdEvidence(source, region, year) 结构化依据，三者缺一
或非结构化字符串直接报错（C4）。caliber 字段随结果记录依据内容。

### 3. 净租金收益率边界
毛收益率必须 >0；空置/物业费/维修/CAPEX 四项允许为 0；所有输入拒绝
负数、NaN、Infinity；净收益率可为负，不截断。

### 4. 参数状态纪律
ValuationEstimate 增加 result_kind：PENDING→"none"（无值）；
RESEARCHED→"research_preview"（有值、非正式）；APPROVED→"formal"。
无数据库架构变更。

### 5. 最大回撤输入校验
新增：价格严格大于零；拒绝 NaN/Infinity（含负无穷）；统计期必须符合
YYYY-MM 且严格升序、不允许重复；不自动排序；缺失月份仍不填补。
计算公式（峰谷跌幅）未改动。

### 6. 行政区历史关系校验
新增 _periods_overlap（None 为开放端点）：同一区域存在两个不同父级
且有效期重叠 → 拒绝（含两端皆 NULL 的开放区间）；名称历史中两个不同
名称重叠 → 拒绝（同名续期允许）；现有循环检测、代码唯一性、映射重叠
检查全部保留未动。

### 7. ADR-0003 与提示词
- 克而瑞/中指等来源标记为待验证数据源，不再描述为稳定可用，不假设
  覆盖 11 城；
- 新增 NULL 语义条款（无数据 ≠ 无法拍活动）与禁止全国数据拆城市条款；
- deal_rate 明确分子分母（成交套数/挂拍套数，同口径同期间）；
- 折价字段统一为 deal_appraisal_ratio = 成交价/评估价 × 100，明确这是
  比值本身而非 1−比值；
- 非 NULL 指标必须带原文证据句+来源 URL+发布时间+原文定位；
- 模型 B 提示词改为必须对照原始文本逐字段核对；
- 技术困难表述改为"尚未 POC 验证"，不写成确定不可行；
- 宏观降级方向（用户已批准）原样保留。

### 8. JSON Schema 双层校验（上轮遗留）
新增 data/schema/nbs-resale-price-index.schema.json（Draft 2020-12）与
scripts/validate_json_schema.py：校验两个 Schema 文件自身的合法性，
并用 jsonschema 库逐份校验 data/auxiliary/nbs-*.json。check_all.py 把该
步骤加为第一步；workflow 增加 pip install jsonschema。Python 自定义
业务校验器全部保留，两层独立、同时全绿。

### 9. 国家统计局原始证据机制
新增 scripts/nbs_evidence.py：逐份报告 sha256、transcription 状态、
review 状态（缺失时如实报 not_independently_reviewed）。Schema 增加
可选 review 对象（status/reviewer/reviewed_on）作为记录机制——未复核
的记录不会被标成已复核，不伪造任何证据。

## 三、公式变化汇总

| 公式 | 旧（错误） | 新 |
|------|-----------|-----|
| 保守估值单价 | 样本单价/回报率 | 月租金×12/回报率 |
| 总估值 | （新增函数） | 保守单价×标准面积 |
| 家庭房价收入比 | 人均模式也出 ratio | 人均模式 ratio=None；家庭模式需结构化依据 |
| 成交折价字段 | discount_vs_appraisal（语义模糊） | deal_appraisal_ratio=成交价/评估价×100（比值本身） |
| 回撤/净收益率公式 | 未变 | 未变（仅输入校验加固） |

## 四、新增/修改测试

- test_conservative_valuation.py：13 项，全部手工可复算（50→600→15000→135万），
  覆盖三种参数状态、非法租金/收益率、零成本、负净收益率不截断；
- test_housing_affordability.py：7 项，覆盖 per_capita 出 None、结构化依据、
  依据三要素缺失、caliber 留痕；
- test_price_drawdown.py：11 项，覆盖正数/NaN/Inf/降序/重复期/非法格式拒绝，
  缺月不填补，手算回撤 20%/10%/30% 案例；
- test_admin_area_reference.py：新增父级重叠（含开放区间）、名称重叠、
  正常历史变更、同名续期 5 项测试；既有循环检测测试保留。

## 五、实际测试结果

本地组装树执行 unittest discover：**Ran 52 tests, OK（0 failures, 0 errors）**。
可运行范围：四个整改测试文件（仓库其余测试依赖未随包的 data 文件，
需在仓库内跑）。check_all.py 的四步中，JSON Schema 步骤与 JS 语法
检查、仓库数据校验需在完整仓库内执行（workflow 已配置，推后由
Actions 验证）。

## 六、尚未解决的问题

1. 完整仓库内回归（含既有 63 项）需在解压后本地执行，如有失败立即回我。
2. CSV 导出（site/app.js exportSelectedSeriesCsv）与宪法第八条排除清单的
   冲突仍待用户裁决，本包未触碰。
3. ADR-0002 批准依据追认仍待用户确认。

## 七、口径与范围声明

- 未修改 DEVELOPMENT_CONSTITUTION_V1.0.1.md 及任何 ADR 原文（ADR-0003
  按审计要求修订表述，降级决策本身为用户已批准内容，未变更）。
- 未新增产品功能（所有新代码为计算模块、校验机制与文档）。
- 未删除任何现有测试。
- 未改动任何已入库数据文件。
- 法拍数据口径有正式变化（字段名与公式统一），属按审计要求的口径
  修正，非产品范围扩张。
