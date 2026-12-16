"""NBS 转录记录的持久化证据台账（事件化 append-only + 哈希链）。

事件模型：
- registration：首次登记（confirmed 即正式有效哈希）；
- revision：文件内容变更（confirmation=pending，绝不替换已确认版本；
  经 confirmation 事件人工确认后才更新正式哈希；rejection 事件拒绝）；
- confirmation：人工确认某条 pending revision（记录确认人、时间、依据）；
- rejection：人工拒绝某条 pending revision。

身份与完整性：
- event_id = sha256(事件内容)，稳定唯一，重复运行天然去重；
- 哈希链：event_sequence 连续递增，previous_event_hash 链接前序事件，
  event_chain_hash = sha256(内容 + event_id + 序号 + 前序哈希)。
  删除、插入、调换顺序、篡改任一历史事件均导致校验失败。
  安全边界：哈希链保证"已提交历史不可被静默修改"，但不能防止整份台账
  被重新生成并提交——防整份替换依赖 Git 提交历史作为外部证据。

哈希纪律：official.snapshot_sha256 是官方原始页面/文件快照的哈希，
未保存快照时为 null；transcription_sha256 是本仓库转录 JSON 的哈希；
转录 JSON 哈希绝不冒充官方原始文件哈希；未知转录人/复核人保持 NULL。
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"
GENESIS = "GENESIS"
CHAIN_FIELDS = ("event_id", "event_sequence", "previous_event_hash", "event_chain_hash")


def _canonical(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")


def canonical_id(event):
    """稳定唯一 ID：事件内容（不含链字段）的规范化哈希。"""
    body = {k: v for k, v in event.items() if k not in CHAIN_FIELDS}
    return hashlib.sha256(_canonical(body)).hexdigest()


def chain_hash(event, sequence, previous_hash):
    body = {k: v for k, v in event.items() if k not in CHAIN_FIELDS}
    body["event_id"] = canonical_id(event)
    body["event_sequence"] = sequence
    body["previous_event_hash"] = previous_hash
    return hashlib.sha256(_canonical(body)).hexdigest()


def load_events(path=LEDGER):
    events = []
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(json.loads(line))
    return events


def append_events(path, events):
    """真正的追加写入：分配序号与前序哈希；已存在的 event_id 跳过。"""
    existing = load_events(path)
    existing_ids = {event["event_id"] for event in existing}
    sequence = len(existing)
    previous_hash = existing[-1]["event_chain_hash"] if existing else GENESIS
    added = 0
    with Path(path).open("a", encoding="utf-8") as stream:
        for event in events:
            if event["event_id"] in existing_ids:
                continue
            sequence += 1
            event["event_sequence"] = sequence
            event["previous_event_hash"] = previous_hash
            event["event_chain_hash"] = chain_hash(event, sequence, previous_hash)
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
            existing_ids.add(event["event_id"])
            previous_hash = event["event_chain_hash"]
            added += 1
    return added


def latest_state(events):
    """按事件顺序重建状态：正式哈希只接受 registration 与已确认 revision。

    pending revision 只进入 pending 槽位，绝不更新正式哈希；
    rejected revision 清除 pending；confirmation 事件确认指定 revision。
    """
    state = {}
    confirmed_revisions = {}
    for event in events:
        if "type" not in event:
            continue  # 旧格式条目：不参与状态重建
        target = state.setdefault(event["release_file"],
                                  {"sha256": None, "pending": None, "review": None})
        etype = event["type"]
        if etype == "registration":
            target["sha256"] = event["transcription_sha256"]
            target["pending"] = None
        elif etype == "revision":
            if event.get("confirmation") == "rejected":
                target["pending"] = None
            else:
                target["pending"] = event["new_sha256"]
                target["pending_revision_id"] = event["event_id"]
        elif etype == "confirmation":
            rev_id = event.get("revision_event_id")
            for prior in events:
                if prior.get("event_id") == rev_id and prior.get("type") == "revision":
                    confirmed_revisions[rev_id] = event
                    break
            if rev_id in confirmed_revisions and target.get("pending_revision_id") == rev_id:
                target["sha256"] = target["pending"]
                target["pending"] = None
                target.pop("pending_revision_id", None)
        elif etype == "rejection":
            rev_id = event.get("revision_event_id")
            if target.get("pending_revision_id") == rev_id:
                target["pending"] = None
                target.pop("pending_revision_id", None)
        if "review" in event:
            target["review"] = event["review"]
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
        "confirmer": None,
        "confirmed_at": None,
        "confirmation_basis": None,
        "review": {"status": "not_independently_reviewed",
                   "reviewer": None, "reviewed_at": None},
    }
    event["event_id"] = canonical_id(event)
    return event


def build_confirmation(release_file, revision_event_id, confirmer, confirmed_at, basis):
    event = {
        "type": "confirmation",
        "release_file": release_file,
        "revision_event_id": revision_event_id,
        "confirmer": confirmer,
        "confirmed_at": confirmed_at,
        "confirmation_basis": basis,
    }
    event["event_id"] = canonical_id(event)
    return event


def build_rejection(release_file, revision_event_id, rejector, rejected_at, reason):
    event = {
        "type": "rejection",
        "release_file": release_file,
        "revision_event_id": revision_event_id,
        "rejector": rejector,
        "rejected_at": rejected_at,
        "reason": reason,
    }
    event["event_id"] = canonical_id(event)
    return event


def confirm_revision(path, release_file, revision_event_id, confirmer,
                     confirmed_at=None, basis="人工核对转录来源后确认"):
    """人工确认入口：追加 confirmation 事件，绝不修改历史事件。"""
    confirmed_at = confirmed_at or datetime.now(timezone.utc).isoformat()
    append_events(path, [build_confirmation(
        release_file, revision_event_id, confirmer, confirmed_at, basis)])


def reject_revision(path, release_file, revision_event_id, rejector, reason):
    """人工拒绝入口：追加 rejection 事件。"""
    append_events(path, [build_rejection(
        release_file, revision_event_id, rejector,
        datetime.now(timezone.utc).isoformat(), reason)])


def build_events(files, events, now):
    """对比磁盘文件与既有事件，生成待追加的 registration/revision 事件。

    规则：revision.old_sha256 必须等于当前已确认正式哈希；存在待确认
    修订期间文件再次变更时，不自动生成新修订，提示先人工处理。
    """
    state = latest_state(events)
    out = []
    for path in sorted(files):
        key = f"data/auxiliary/{path.name}"
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        known = state.get(key)
        if known is None or known["sha256"] is None:
            out.append(build_registration(path, (known or {}).get("review"), now))
            continue
        if sha == known["sha256"] or sha == known.get("pending"):
            continue
        if known.get("pending"):
            print(f"警告：{path.name} 在待确认修订期间再次变更，"
                  f"请先人工确认或拒绝既有修订", file=sys.stderr)
            continue
        out.append(build_revision(key, known["sha256"], sha, now))
    return out


def _legacy_or_incompatible(events):
    return [e for e in events if "type" not in e or "event_sequence" not in e]


def main():
    files = sorted((ROOT / "data/auxiliary").glob("nbs-*.json"))
    if not files:
        print("未发现 NBS 转录记录。")
        return
    events = load_events()
    legacy = _legacy_or_incompatible(events)
    if legacy:
        sys.exit("台账包含旧格式条目（缺 type/event_sequence 或链字段）。按不可覆盖原则，\n"
                 "请先归档：git mv data/auxiliary/nbs-evidence-ledger.jsonl "
                 "data/auxiliary/nbs-evidence-ledger-legacy.jsonl\n"
                 "再运行本脚本生成事件化台账（旧文件保留全部历史信息，不删除）。")
    now = datetime.now(timezone.utc).isoformat()
    new_events = build_events(files, events, now)
    added = append_events(LEDGER, new_events)
    for event in new_events:
        print(f"{event['type']}: {event['release_file']}")
    print(f"台账追加 {added} 条事件，共 {len(load_events())} 条（{LEDGER.relative_to(ROOT)}）")
    print("提示：pending 修订须经人工确认（confirmation 事件）后才成为正式数据；"
          "review.status 为 not_independently_reviewed 的记录不得标注为已复核。")


if __name__ == "__main__":
    main()
