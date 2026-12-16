# 第四轮复审整改交付报告

- 整改人：Kimi（2026-12-17 00:50 +08）
- 审计基线：1b4c967
- 范围：仅修复 P1-01/02/03 与 P2-04。未修改宪法，未扩大功能，无无关重构。

## 一、实际修改文件清单

| 文件 | 动作 | 对应问题 |
|------|------|----------|
| scripts/nbs_evidence.py | 覆盖（事件化重写） | P1-01 |
| scripts/check_evidence_ledger.py | 新增 | P2-04 |
| scripts/check_all.py | 覆盖（加一步） | P2-04 |
| src/housing_affordability.py | 覆盖 | P1-02、P1-03 |
| tests/test_housing_affordability.py | 覆盖（加 6 项） | P1-02、P1-03 |
| tests/test_evidence_ledger.py | 新增（10 项） | P1-01、P2-04 |

## 二、逐项修复说明

### P1-01 证据台账 append-only（不是把 "w" 改成 "a"）

事件模型重写：
- `registration` 事件：首次登记，含转录 SHA256、官方定位（URL/表名/
  发布日期/原文定位，snapshot_sha256=null 如实标注）、复核状态；
- `revision` 事件：已登记文件内容变更时**追加**（绝不替换），记录旧
  哈希、新哈希、检测时间、原因，`confirmation="pending"` 保持待人工确认；
- `event_id = sha256(事件内容规范化序列化)`——稳定唯一，重复运行天然
  去重（注册事件的 ID 不含时间戳，重跑零新增；修订事件按 old→new 去重）；
- 转录人/复核人未知保持 NULL，未编造任何历史证据；
- 官方原始文件哈希与转录 JSON 哈希字段严格分离，未保存快照即为 null。

**迁移要求**：若仓库已提交第三轮格式的台账（无 type/event_id 条目），
脚本会拒绝追加并指示：`git mv data/auxiliary/nbs-evidence-ledger.jsonl
data/auxiliary/nbs-evidence-ledger-legacy.jsonl`（归档不删除），再运行
脚本生成事件化台账。旧台账的全部历史信息保留在归档文件中。

### P1-02 家庭规模证据与计算参数一致

- 家庭口径计算**优先且默认使用 evidence.size_value**；
- 保留 household_size 参数仅作显式校验：与证据数值不完全一致即抛
  "household_size 与证据数值不一致"（C4），不允许继续计算；
- 结果 caliber 使用实际参与计算的证据数值（测试断言 "3.1人/户"）。

### P1-03 区域匹配严格化

- HouseholdEvidence 新增可选 `area_code`（行政区代码，优先匹配键）；
- 任何一方提供行政区代码时，必须双方提供且严格相等，否则拒绝；
- 双方都无代码时，区域名称**严格相等**——字符串包含逻辑整体删除：
  "成都市"不得用于"成都市锦江区"的计算（市级数据不得用于区级研究）；
- 保留合法的同区域（同代码或同名）同年份匹配路径。

### P2-04 台账纳入 CI

`scripts/check_evidence_ledger.py`（check_all 第 4 步）：
1. 每份 nbs-*.json 必须有 registration 事件（缺失→失败）；
2. 当前文件 SHA256 必须等于台账最新状态（漂移→失败，提示追加修订事件）；
3. 逐条重算 event_id，篡改/覆盖历史事件→失败；
4. `independently_reviewed` 必须携带复核人与复核时间，否则按越权失败；
5. snapshot_sha256 为 null 允许通过（不伪造）。

## 三、新增测试及目的

test_evidence_ledger.py（10 项）：
- 注册事件稳定 ID + 重跑去重（目的：重复执行不产生重复事件）；
- 事件 ID 即内容哈希（目的：可验证的去重与完整性机制）；
- 哈希变更追加修订事件（旧/新哈希、pending 确认、历史事件未改、
  二次运行零新增）；
- 未知转录人/复核人保持 NULL；
- 健康台账通过完整性检查；
- 缺失登记失败 / 哈希漂移失败 / 篡改历史事件失败 / 无凭据复核升级失败
  （目的：CI 四个失败条件各有负向测试）。

test_housing_affordability.py 新增 6 项：
- 3.1/3.1 通过、3.1/2.5 拒绝（参数-证据一致性）；
- 无参数时默认用证据数值且 caliber 记录之；
- 市级证据+区级代码研究拒绝、代码不匹配拒绝、代码匹配通过；
- "成都市"vs"成都市锦江区"包含关系拒绝（严格化负向测试）。

## 四、本地实测结果

- `python -m unittest discover -s tests`：**Ran 85 tests, OK**
  （含全部历史测试，未删除任何测试）；
- `python scripts/nbs_evidence.py`：12 期登记事件追加成功；
- `python scripts/check_evidence_ledger.py`：NBS evidence ledger verified；
- `python scripts/validate_json_schema.py`：通过（第三轮修复保持）；
- 完整四步 check_all（含 node --check 与仓库数据校验）需在完整仓库执行。

## 五、应用步骤（顺序不可乱）

1. 解压到仓库根目录；
2. 若存在第三轮格式的 `nbs-evidence-ledger.jsonl`：按脚本提示 git mv
   归档为 `nbs-evidence-ledger-legacy.jsonl`；
3. `python scripts/nbs_evidence.py` 生成事件化台账；
4. `python scripts/check_all.py` 全绿；
5. 提交（**台账文件必须入库**）并推送，记录最新 main SHA；
6. 确认 GitHub Actions 在该 SHA 完整通过。

## 六、无法在本环境完成的事项（如实声明）

- 推送 GitHub、确认远程 SHA 与 Actions 结果需在你侧执行；
- 完整仓库的 node --check 与 validate_repository_data 依赖完整仓库，
  本地以等义数据树验证了 Schema 与台账链路。

## 七、禁项确认

未覆盖历史证据；未伪造官方原始文件；未伪造复核记录；未放松任何校验
规则（新增检查全部为加严）；未修改宪法；未删除历史数据与测试。
