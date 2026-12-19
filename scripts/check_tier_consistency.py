"""来源等级一致性检查（H-30/H-43）。

扫描标准化层全部记录，找出"trust_tier=A 但来源链含转述/转载/汇总站痕迹"
的候选矛盾项。规则：
- 命中词：转述、转载、汇总、合集、整理（出现在 source.url 域名白名单外，
  或 review_log/notes 中声明转述路径）；
- 只标记不擅改：输出 data/summary/tier-review-queue.json 待审计裁决；
- 官方域名（gov.cn/stats.gov.cn/caixin.com 等）直接引用不命中。

用法：python scripts/check_tier_consistency.py
"""
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
TRANSFER_WORDS = ("转述", "转载", "汇总站", "汇总", "整理自", "转载公报")
# A级来源定义（H-56）：官方机构域名直引，或A级媒体对官方数据的直引；
# 媒体转载不自动等同官方原始来源——转载判定以 review_log/notes 声明为准。
KNOWN_OFFICIAL_MEDIA = ("caixin.com", "thepaper.cn", "xinhuanet.com",
                        "people.com.cn", "gov.cn", "shobserver.com", "cqnews.net")  # A级媒体直引不视为转述；cqnews.net为华龙网（重庆市委宣传部主管官方媒体）


def _host_matches(host, domain):
    """严格后缀匹配：host == domain 或 host 是 domain 的子域（H-56）。

    子串匹配会把 fakedstats.gov.cn.evil.com 误判为官方域名，必须杜绝。
    """
    host = host.lower().lstrip(".")
    return host == domain or host.endswith("." + domain)


def _is_official_host(host):
    return any(_host_matches(host, d) for d in KNOWN_OFFICIAL_MEDIA)


def flag_reason(record):
    """返回命中描述或 None。"""
    if record["trust_tier"] != "A":
        return None
    url = (record["source"].get("url") or "").lower()
    host = urlparse(url).netloc if url else ""
    transfer_note = any(w in json.dumps(record.get("review_log", []),
                                        ensure_ascii=False)
                        or w in (record.get("notes") or "")
                        for w in TRANSFER_WORDS)
    unofficial_host = bool(host) and not _is_official_host(host)
    if transfer_note and unofficial_host:
        return f"来源链声明转述且载体非官方域名（{host}）"
    if transfer_note and not host:
        return "review_log/notes 声明转述路径但无原始URL"
    if unofficial_host and any(w in (record["source"].get("evidence") or "")
                               for w in ("公报", "统计局")):
        return f"引用公报口径但载体为非官方域名（{host}）"
    return None


def main():
    findings = []
    for path in sorted((ROOT / "data/standardized").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        for record in (payload if isinstance(payload, list) else [payload]):
            reason = flag_reason(record)
            if reason:
                findings.append({
                    "record_id": record["record_id"],
                    "city": record["city"],
                    "indicator": record["indicator"],
                    "trust_tier": record["trust_tier"],
                    "reason": reason,
                    "source_url": record["source"].get("url"),
                    "disposition": "待审计裁决：降C级或补官方原文链接",
                })
    out = ROOT / "data/summary/tier-review-queue.json"
    out.write_text(json.dumps({"schema_version": "1.0",
                               "generated": "check_tier_consistency",
                               "findings": findings}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"待复核 {len(findings)} 条 → {out.relative_to(ROOT)}")
    for f in findings:
        print(f"  {f['record_id']}: {f['reason']}")


if __name__ == "__main__":
    main()
