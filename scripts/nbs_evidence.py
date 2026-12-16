"""NBS 转录记录的持久化证据台账（事件化 append-only）。

事件模型：
- registration：某转录文件首次登记（transcription_sha256 + 官方定位信息
  + 复核状态）。event_id 由事件内容哈希导出，重复运行天然去重。
- revision：已登记文件内容发生变更时追加（旧哈希、新哈希、检测时间、
  修订原因，confirmation="pending" 保持待人工确认，绝不替换历史事件）。

完整性：event_id = sha256(事件内容规范化序列化)，任何对历史事件的
篡改都会使 event_id 失配（scripts/check_evidence_ledger.py 在 CI 中
逐条重算）。

哈希纪律：official.snapshot_sha256 是官方原始页面/文件快照的哈希，
未保存快照时为 null；transcription_sha256 是本仓库转录 JSON 的哈希。
转录 JSON 哈希绝不冒充官方原始文件哈希。
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"


def canonical_id(event):
    """事件稳定唯一 ID：对事件内容（不含 event_id）规范化哈希。"""
    body = {key: value for key, value in event.items() if key != "event_id"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_events(path=LEDGER):
    events = []
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(json.loads(line))
    return events


def append_events(path, events):
    """真正的追加写入；已存在的 event_id 跳过（重复运行无重复事件）。"""
    existing = {event["event_id"] for event in load_events(path)}
    added = 0
    with Path(path).open("a", encoding="utf-8") as stream:
        for event in events:
            if event["event_id"] in existing:
                continue
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
            existing.add(event["event_id"])
            added += 1
    return added


def latest_state(events):
    """按事件顺序重建每个 release_file 的当前哈希与复核状态。"""
    state = {}
    for event in events:
        if "type" not in event:
            continue  # 旧格式台账条目：不参与状态重建
        target = state.setdefault(event["release_file"], {})
        if event["type"] == "registration":
            target["sha256"] = event["transcription_sha256"]
        elif event["type"] == "revision":
            target["sha256"] = event["new_sha256"]
        if "review" in event:
            target["review"] = event["review"]
        target["confirmation"] = event.get("confirmation", "confirmed")
    return state


def build_registration(path, previous_review, now):
    payload = json.loads(path.read_bytes().decode("utf-8-sig"))
    source = payload.get("source", {})
    event = {
        "type": "registration",
        "release_file": f"data/auxiliary/{path.name}",
        "detected_at": now,
        "transcription_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "official": {
            "url": source.get("url"),
            "page_title": None,
            "table": source.get("table"),
            "published_on": source.get("published_on") or payload.get("published_on"),
            "locator": source.get("table"),
            "snapshot_sha256": None,
            "snapshot_note": "官方原始页面未保存快照；仅记录 URL 与表名定位",
        },
        "transcription": {"by": None, "at": None,
                          "note": "历史转录，转录人与时间未知"},
        "review": previous_review or {
            "status": "not_independently_reviewed",
            "reviewer": None,
            "reviewed_at": None,
        },
    }
    event["event_id"] = canonical_id(event)
    return event


def build_revision(release_file, old_sha, new_sha, now):
    event = {
        "type": "revision",
        "release_file": release_file,
        "detected_at": now,
        "old_sha256": old_sha,
        "new_sha256": new_sha,
        "reason": "transcription file content changed after registration",
        "confirmation": "pending",
        "review": {"status": "not_independently_reviewed",
                   "reviewer": None, "reviewed_at": None},
    }
    event["event_id"] = canonical_id(event)
    return event


def build_events(files, events, now):
    """对比磁盘文件与既有事件，生成需要追加的 registration/revision 事件。"""
    state = latest_state(events)
    out = []
    for path in sorted(files):
        key = f"data/auxiliary/{path.name}"
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        known = state.get(key)
        if known is None:
            out.append(build_registration(path, None, now))
        elif known["sha256"] != sha:
            out.append(build_revision(key, known["sha256"], sha, now))
    return out


def main():
    files = sorted((ROOT / "data/auxiliary").glob("nbs-*.json"))
    if not files:
        print("未发现 NBS 转录记录。")
        return
    legacy = [e for e in load_events() if "type" not in e]
    if legacy:
        sys.exit("台账包含旧格式条目（无 type/event_id）。按不可覆盖原则，\n"
                 "请先归档：git mv data/auxiliary/nbs-evidence-ledger.jsonl "
                 "data/auxiliary/nbs-evidence-ledger-legacy.jsonl\n"
                 "再运行本脚本生成事件化台账（旧文件保留全部历史信息，不删除）。")
    now = datetime.now(timezone.utc).isoformat()
    events = load_events()
    new_events = build_events(files, events, now)
    added = append_events(LEDGER, new_events)
    for event in new_events:
        print(f"{event['type']}: {event['release_file']}")
    print(f"台账追加 {added} 条事件，共 {len(load_events())} 条（{LEDGER.relative_to(ROOT)}）")
    print("提示：review.status 为 not_independently_reviewed 的记录不得标注为已复核。")


if __name__ == "__main__":
    main()
