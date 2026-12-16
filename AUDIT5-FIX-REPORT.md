# 第五轮复审整改交付报告

- 整改人：Kimi（2026-12-17 01:05 +08）
- 审计基线：6704d5b
- 范围：仅修复 P1-01/02/03 与 P2-04。未修改宪法，未扩大功能，无无关重构。

## 一、P1-01 生成并提交实际台账——本环境的硬性限制（如实声明）

**我无法推送 GitHub，且无法读取你仓库的真实文件字节。** 台账的
registration 事件包含转录 JSON 的 SHA256，该哈希必须对真实仓库字节
计算——任何远程预生成（基于我重建的副本）必然哈希不符，CI 会以更
隐蔽的方式失败。**因此台账文件只能由你在仓库内一条命令生成：**

```bash
python scripts/nbs_evidence.py        # 生成 12 条 registration 事件
python scripts/check_all.py         # 全绿
git add data/auxiliary/nbs-evidence-ledger.jsonl   # 台账必须入库
git commit -m "Add NBS evidence ledger"
git push
```

若仓库已存在旧格式台账（无链字段），脚本会拒绝并给出 git mv 归档指令
（归档不删除）。脚本保证：未知转录人/复核人保持 NULL；官方快照不存在时
snapshot_sha256 保持 NULL；不伪造官方原始文件哈希。

## 二、P1-02 修订状态机

- `latest_state()` 重写：正式哈希只接受 `registration` 与经 confirmation
  事件确认的 `revision`；`confirmation="pending"` 的修订只进挂起槽位，
  **绝不更新正式哈希**；`rejection` 事件清除挂起。
- 状态机完整路径：registration → revision(pending) → confirmation
  （追加 confirmation 事件，记录确认人/确认时间/确认依据）→ 正式更新；
  或 rejection → 拒绝。
- 人工入口：`nbs_evidence.confirm_revision(...)` / `reject_revision(...)`
  ——均为追加事件，绝不修改历史。
- CI 在"当前文件哈希 ≠ 已确认正式哈希"时失败（pending 修订无法让 CI
  通过；新文件被隔离在待确认状态）。
- 确认凭据校验：confirmation 事件的确认人/时间/依据任一为空即失败
  ——**未知确认人不得自动填充**。

## 三、P1-03 事件链完整性

- 每个事件携带 `event_sequence`（连续递增）、`previous_event_hash`
  （首条为 `GENESIS`）、`event_chain_hash`（覆盖内容+event_id+序号+
  前序哈希）。
- CI 三重校验：序号连续性、前序哈希链接、当前哈希重算——删除、
  插入（未重算链）、调换顺序、篡改任一历史事件均失败。
- **安全边界（不夸大）**：哈希链保证"已提交历史不可被静默修改"；
  对整条链完整重算的伪造历史，链本身无法区分，须依赖 Git 提交历史
  作为外部证据。本报告与代码注释均明示此边界。
- 不允许重新生成整份台账静默重置历史：脚本的 legacy/缺链字段检测
  会拒绝向旧格式台账写入，并要求归档。

## 四、P2-04 家庭口径强制区域匹配

- household 模式 `region` 与 `area_code` **两者都缺失直接拒绝**（C4）；
- 任一方提供行政区代码：必须双方提供且严格一致；
- 双方都无代码：区域名称严格相等（字符串包含匹配已整体删除）；
- 市级证据不能用于区级研究（新增负向测试：成都市证据 + 锦江区研究
  拒绝；锦江区证据 + 武侯区代码拒绝）。

## 五、修改文件清单

| 文件 | 动作 |
|------|------|
| scripts/nbs_evidence.py | 覆盖（状态机+哈希链+确认/拒绝入口） |
| scripts/check_evidence_ledger.py | 覆盖（链校验+状态机校验+确认凭据） |
| src/housing_affordability.py | 覆盖（双缺失拒绝） |
| tests/test_evidence_ledger.py | 覆盖（+7 项状态机/链测试，改写 2 项） |
| tests/test_housing_affordability.py | 覆盖（+1 项，4 处调用补区域参数） |

## 六、新增测试及目的

- test_pending_revision_never_updates_confirmed_hash：挂起修订不更新正式哈希；
- test_pending_revision_blocks_ci：挂起修订无法让 CI 通过；
- test_confirmed_revision_updates_hash_and_passes_ci：确认后正式哈希更新、CI 通过；
- test_confirmed_without_confirmer_fails：无确认人的伪造确认被 CI 拒绝；
- test_rejected_revision_excluded_from_formal_data：拒绝的修订不进入正式数据；
- test_genesis_first_event / test_delete_middle_event_fails /
  test_reorder_events_fails / test_naive_insert_event_fails：链完整性四负向测试
  （插入测试明确安全边界：完整重算的伪造历史依赖 Git 历史发现）；
- test_region_and_area_code_both_missing_rejected：区域参数双缺失拒绝；
- 重复运行不重复产生修订事件：既有去重测试继续覆盖。

## 七、实际测试结果（本地实测）

- `python -m unittest discover -s tests`：**Ran 95 tests, OK**
  （含全部历史测试，未删除任何测试）；
- `python scripts/nbs_evidence.py`：12 条 registration 追加成功（本地等义数据树）；
- `python scripts/check_evidence_ledger.py`：NBS evidence ledger verified；
- `python scripts/validate_json_schema.py`：通过。

## 八、必须在你侧完成（如实声明，不声称全部完成）

1. 应用本包后在你**完整仓库**执行：`python scripts/nbs_evidence.py` 生成
   真实台账 → `python scripts/check_all.py` 四步全绿；
2. **提交实际台账文件**（P1-01 的核心交付物，缺它 Actions 必败）并推送；
3. 确认最新 main SHA 中 `git ls-tree` 能看到
   `data/auxiliary/nbs-evidence-ledger.jsonl`；
4. 确认 GitHub Actions 完整通过。

## 九、禁项确认

未覆盖历史证据；未伪造官方原始文件或人工复核记录；未放松任何校验
规则（全部为加严）；未修改宪法；未删除历史数据与测试；哈希链安全边界
如实声明，未声称抵御整份台账重生成。
