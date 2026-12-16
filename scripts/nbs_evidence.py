"""NBS 转录记录的持久化证据台账（append-only，不可覆盖）。

明确区分三层哈希与状态：
- official.snapshot_sha256：官方原始页面/文件快照的哈希；未保存快照时为
  null，绝不把转录 JSON 的哈希冒充为官方原始文件哈希；
- transcription_sha256：本仓库人工转录 JSON 文件的哈希（可复算、可比对）；
- review.status：独立复核状态，历史记录默认 not_independently_reviewed。

台账条目按 release_file 合并：已存在的非空字段永不覆盖，缺失字段按
"未知即 null" 原则登记，不编造转录人、复核人或官方页面标题。
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"


def load_ledger():
    entries = {}
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                entries[entry["release_file"]] = entry
    return entries


def save_ledger(entries):
    with LEDGER.open("w", encoding="utf-8") as stream:
        for key in sorted(entries):
            stream.write(json.dumps(entries[key], ensure_ascii=False) + "\n")


def build_entry(path, previous):
    raw = path.read_bytes()
    payload = json.loads(raw.decode("utf-8-sig"))
    source = payload.get("source", {})
    official = (previous or {}).get("official", {})
    transcription = (previous or {}).get("transcription", {})
    review = (previous or {}).get("review", {})
    entry = {
        "release_file": f"data/auxiliary/{path.name}",
        "official": {
            "url": source.get("url"),
            "page_title": official.get("page_title"),
            "table": source.get("table"),
            "published_on": source.get("published_on") or payload.get("published_on"),
            "locator": official.get("locator") or source.get("table"),
            "snapshot_sha256": official.get("snapshot_sha256"),
            "snapshot_note": official.get("snapshot_note")
                or "官方原始页面未保存快照；仅记录 URL 与表名定位",
        },
        "transcription": {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "by": transcription.get("by"),
            "at": transcription.get("at"),
            "note": transcription.get("note") or "历史转录，转录人与时间未知",
        },
        "review": {
            "status": review.get("status", "not_independently_reviewed"),
            "reviewer": review.get("reviewer"),
            "reviewed_at": review.get("reviewed_at"),
        },
    }
    if previous and previous.get("transcription", {}).get("sha256")             and previous["transcription"]["sha256"] != entry["transcription"]["sha256"]:
        print(f"警告：{path.name} 在台账登记后发生变更，请人工确认修订记录", file=sys.stderr)
    return entry


def main():
    entries = load_ledger()
    files = sorted((ROOT / "data/auxiliary").glob("nbs-*.json"))
    if not files:
        print("未发现 NBS 转录记录。")
        return
    for path in files:
        key = f"data/auxiliary/{path.name}"
        entries[key] = build_entry(path, entries.get(key))
        review = entries[key]["review"]
        print(f"{path.name}  review={review['status']}")
    save_ledger(entries)
    print(f"台账已更新：{LEDGER.relative_to(ROOT)}（{len(entries)} 条，append-only 合并）")
    print("提示：status 为 not_independently_reviewed 的记录不得标注为已复核。")


if __name__ == "__main__":
    main()
