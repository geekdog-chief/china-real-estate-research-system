# HANDOFF — 2026-12-16 增量包说明（Kimi 接手开发后首个交付）

适用基线：仓库 HEAD `90ffe75`（Codex 最后任务）。本包为增量，解压后按下方
映射复制到仓库根目录，不产生覆盖冲突（全部为新增文件）。

## 文件映射

| 本包路径 | 仓库路径 |
|----------|----------|
| docs/adr/ADR-0003-法拍宏观降级路径.md | 同左（新增） |
| prompts/法拍宏观数据流水线.md | 同左（新增） |
| src/conservative_valuation.py | 同左（新增） |
| src/price_drawdown.py | 同左（新增） |
| src/housing_affordability.py | 同左（新增） |
| tests/test_conservative_valuation.py | 同左（新增） |
| tests/test_price_drawdown.py | 同左（新增） |
| tests/test_housing_affordability.py | 同左（新增） |

## 本包内容

1. **ADR-0003**（已批准）：法拍宏观降级路径，批准依据为 2026-12-16
   对话中用户明确决定。配套提示词入 prompts/。
2. **核心计算层三个模块**（宪法阶段三，纯函数、零依赖、与仓库
   hand-rolled 校验风格一致）：
   - conservative_valuation.py —— 保守估值（A1 两个公式 + 净租金收益率，
     A2 纪律：PENDING 参数一律返回 value=None 不生成正式估值）
   - price_drawdown.py —— 跌幅/最大回撤（D2：峰/谷/期间可核验；
     D4：缺失期不填补，只按输入点计算）
   - housing_affordability.py —— 房价收入比（C4：家庭收入转换无
     同区域同年度依据直接报错；C6：单价/总价口径分离）
3. **18 项新测试**，本地全绿（unittest 输出 OK）。

## 待用户裁决项（阻塞后续开发方向）

1. CSV 导出（site/app.js 的 exportSelectedSeriesCsv）与宪法第八条排除
   清单冲突：保留→登记 ADR 修订排除清单；移除→删按钮与测试。
2. ADR-0002 批准依据（"继续"视为同意）需追认。

## 下一步（本包之后）

- 阶段一收尾：行政区官方快照（成都先行，民政部/统计局来源核实后录入，
  严禁凭记忆填写）；观测记录统一 Schema 定稿（data/schema/）。
- 数据源人工推进：法拍月报首次录入试跑（提示词流水线已就位）。
