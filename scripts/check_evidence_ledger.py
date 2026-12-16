"""CI 检查：NBS 证据台账（哈希链 + 状态机重放 + 哈希一致性 + 复核凭据）。

状态机（按事件顺序重放）：
- 每个 release_file 仅允许一条 registration（不允许重复登记重置）；
- revision.old_sha256 必须等于当前已确认正式哈希；
- 同一文件存在待确认修订时不允许产生新 revision；
- confirmation/rejection 只能引用本文件处于 pending 的 revision，
  不允许重复确认、不允许确认已处理修订、不允许跨文件引用；
- confirmation 确认人/时间/依据必须非空（未知确认人不得自动填充）。

安全边界：哈希链保证已提交历史不可被静默修改；整条链重算的伪造历史
须依赖 Git 提交历史发现，本脚本不声称抵御该攻击。
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"
GENESIS = "GENESIS"


def verify_ledger(ledger_path=LEDGER, data_dir=None):
    data_dir = Path(data_dir) if data_dir else ROOT / "data/auxiliary"
    errors = []
    ledger_path = Path(ledger_path)
    if not ledger_path.exists():
        return [f"台账文件缺失：{ledger_path}"
                f"（请先运行 python scripts/nbs_evidence.py 并提交台账）"]
    events = []
    for number, line in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            errors.append(f"台账第 {number} 行不是合法 JSON（历史事件损坏）")

    # 1) 哈希链：序号连续 + 前序哈希 + 当前哈希（删除/插入/调换/篡改检测）
    previous_hash = GENESIS
    for index, event in enumerate(events, 1):
        if event.get("event_sequence") != index:
            errors.append(f"事件序号不连续：第 {index} 行")
        if event.get("previous_event_hash") != previous_hash:
            errors.append(f"前序哈希失配：第 {index} 行")
        body = {k: v for k, v in event.items() if k != "event_chain_hash"}
        expected = hashlib.sha256(
            json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        if event.get("event_chain_hash") != expected:
            errors.append(f"当前哈希失配：第 {index} 行内容被篡改")
        previous_hash = event.get("event_chain_hash")

    # 2) 状态机重放（非法事件序列 → 失败）
    formal = {}          # release_file -> 已确认正式哈希
    pending = {}         # release_file -> (revision_event_id, new_sha)
    revisions = {}       # revision_event_id -> (release_file, status)
    confirmations = {}   # revision_event_id -> 次数
    for event in events:
        etype = event.get("type")
        release_file = event.get("release_file")
        if etype == "registration":
            if release_file in formal:
                errors.append(f"重复 registration：{release_file} 已有登记，"
                              f"不允许重复登记重置正式哈希")
                continue
            formal[release_file] = event["transcription_sha256"]
        elif etype == "revision":
            if release_file in pending:
                errors.append(f"{release_file} 存在未确认修订时产生新 revision，"
                              f"非法事件顺序")
                continue
            rid = event.get("event_id")
            if rid in revisions and revisions[rid][1] != "pending":
                errors.append(f"revision {rid[:8]} 已被处理，不允许再次处理")
            if event.get("old_sha256") != formal.get(release_file):
                errors.append(f"{release_file} revision.old_sha256 与已确认正式"
                              f"哈希不符，非法事件序列")
                continue
            revisions[rid] = (release_file, "pending")
            pending[release_file] = (rid, event["new_sha256"])
        elif etype == "confirmation":
            rid = event.get("revision_event_id")
            if rid not in revisions:
                errors.append(f"confirmation 引用不存在的 revision：{release_file}")
                continue
            if revisions[rid][0] != release_file:
                errors.append(f"confirmation 跨文件引用 revision：{release_file}")
                continue
            if revisions[rid][1] != "pending":
                errors.append(f"revision {rid[:8]} 非 pending 状态"
                              f"（{revisions[rid][1]}），不允许重复确认")
                continue
            if not event.get("confirmer") or not event.get("confirmed_at") \
                    or not event.get("confirmation_basis"):
                errors.append(f"确认凭据缺失：{release_file} "
                              f"确认人/时间/依据必须非空")
                continue
            confirmations[rid] = confirmations.get(rid, 0) + 1
            revisions[rid] = (release_file, "confirmed")
            formal[release_file] = pending.pop(release_file)[1]
        elif etype == "rejection":
            rid = event.get("revision_event_id")
            if rid not in revisions:
                errors.append(f"rejection 引用不存在的 revision：{release_file}")
                continue
            if revisions[rid][0] != release_file:
                errors.append(f"rejection 跨文件引用 revision：{release_file}")
                continue
            if revisions[rid][1] != "pending":
                errors.append(f"revision {rid[:8]} 非 pending 状态，"
                              f"不允许重复拒绝")
                continue
            revisions[rid] = (release_file, "rejected")
            pending.pop(release_file, None)

    # 3) 当前文件哈希 == 已确认正式哈希（pending 修订不得让 CI 通过）
    registered = {e["release_file"] for e in events if e.get("type") == "registration"}
    for path in sorted(data_dir.glob("nbs-*.json")):
        key = f"data/auxiliary/{path.name}"
        current = hashlib.sha256(path.read_bytes()).hexdigest()
        if key not in registered:
            errors.append(f"缺失台账登记：{path.name}")
            continue
        if formal.get(key) != current:
            errors.append(f"文件与已确认版本不一致：{path.name}"
                          f"（存在未确认修订，须人工确认或还原后重试）")

    # 4) 复核状态不得无凭据升级
    for event in events:
        review = event.get("review", {})
        if review.get("status") == "independently_reviewed" and (
                not review.get("reviewer") or not review.get("reviewed_at")):
            errors.append(f"复核状态越权：{event.get('release_file')} 声称已复核"
                          f"但缺少复核人或复核时间")
    return errors


def main():
    errors = verify_ledger()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
    print("NBS evidence ledger verified.")


if __name__ == "__main__":
    main()
