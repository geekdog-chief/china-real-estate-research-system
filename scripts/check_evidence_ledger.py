"""CI 检查：NBS 证据台账完整性（链校验、状态机、哈希一致性、复核凭据）。

退出码非零即 CI 失败。允许官方快照哈希为 NULL；禁止伪造。
安全边界：哈希链保证已提交历史不可被静默修改；整份台账重生成须靠
Git 提交历史发现，本脚本不声称抵御该攻击。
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

    # 1) 哈希链：序号连续 + 前序哈希链接 + 当前哈希覆盖内容/序号/前序
    previous_hash = GENESIS
    for index, event in enumerate(events, 1):
        if event.get("event_sequence") != index:
            errors.append(f"事件序号不连续：第 {index} 行 sequence="
                          f"{event.get('event_sequence')}")
        if event.get("previous_event_hash") != previous_hash:
            errors.append(f"前序哈希失配：第 {index} 行（删除/插入/调换顺序嫌疑）")
        body = {k: v for k, v in event.items() if k != "event_chain_hash"}
        expected = hashlib.sha256(
            json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        if event.get("event_chain_hash") != expected:
            errors.append(f"当前哈希失配：第 {index} 行内容被篡改")
        previous_hash = event.get("event_chain_hash")

    # 2) registration 覆盖与确认凭据
    registered = {e["release_file"] for e in events
                  if e.get("type") == "registration"}
    revision_ids = {e["event_id"] for e in events if e.get("type") == "revision"}
    for event in events:
        if event.get("type") == "confirmation":
            if event.get("revision_event_id") not in revision_ids:
                errors.append(f"confirmation 引用了不存在的 revision："
                              f"{event.get('release_file')}")
            if not event.get("confirmer") or not event.get("confirmed_at")                     or not event.get("confirmation_basis"):
                errors.append(f"确认凭据缺失：{event.get('release_file')} "
                              f"确认人/时间/依据必须非空（未知确认人不得自动填充）")

    # 3) 当前文件哈希 == 已确认正式哈希（pending 修订不得让 CI 通过）
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import nbs_evidence
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    state = nbs_evidence.latest_state(events)
    for path in sorted(data_dir.glob("nbs-*.json")):
        key = f"data/auxiliary/{path.name}"
        current = hashlib.sha256(path.read_bytes()).hexdigest()
        if key not in registered:
            errors.append(f"缺失台账登记：{path.name}")
            continue
        confirmed = state.get(key, {}).get("sha256")
        if confirmed != current:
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
