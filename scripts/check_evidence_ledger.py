"""CI 检查：NBS 证据台账完整性（缺失、篡改、哈希漂移、复核状态越权）。

退出码非零即 CI 失败。允许官方快照哈希为 NULL；禁止伪造。
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"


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
    # 事件完整性：event_id 必须等于内容重算哈希（防篡改/防覆盖）
    for event in events:
        body = {k: v for k, v in event.items() if k != "event_id"}
        canonical = json.dumps(body, sort_keys=True, ensure_ascii=False)
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if event.get("event_id") != expected:
            errors.append(f"历史事件损坏或被覆盖：{event.get('type')} "
                          f"{event.get('release_file')} event_id 失配")
    # 每份转录记录必须有登记事件
    registered = {e["release_file"] for e in events if e.get("type") == "registration"}
    for path in sorted(data_dir.glob("nbs-*.json")):
        key = f"data/auxiliary/{path.name}"
        if key not in registered:
            errors.append(f"缺失台账登记：{path.name}")
    # 当前文件哈希必须与台账最新状态一致
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import nbs_evidence
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    state = nbs_evidence.latest_state(events)
    for path in sorted(data_dir.glob("nbs-*.json")):
        key = f"data/auxiliary/{path.name}"
        if key not in state:
            continue
        current = hashlib.sha256(path.read_bytes()).hexdigest()
        if state[key]["sha256"] != current:
            errors.append(f"哈希不一致：{path.name} 自登记后已变更，"
                          f"请运行 nbs_evidence.py 追加修订事件")
    # 复核状态不得无凭据升级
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
