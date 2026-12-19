"""来源等级一致性检查器测试。"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_tier_consistency as ctc  # noqa: E402


def make_record(**kw):
    base = {
        "schema_version": "1.0", "record_id": "t-001", "city": "测试",
        "district": None, "indicator": "demo", "value_raw": 1,
        "value_std": 1.0, "unit": "元", "stat_period": "2024",
        "published_at": None, "collected_at": "2026-12-19",
        "source": {"name": "demo", "url": None, "evidence": "demo"},
        "trust_tier": "A", "coverage_type": "COMPLETE",
        "review_status": "pending",
        "review_log": [{"step": "x", "note": "官方公报原文照抄"}],
        "revision": 1, "supersedes": None, "notes": "",
    }
    base.update(kw)
    return base


class TierConsistencyTests(unittest.TestCase):
    def test_transfer_with_unofficial_host_flagged(self):
        r = make_record(source={"name": "x", "url": "https://tjgb.hongheiku.com/a",
                                "evidence": "公报数据"},
                        review_log=[{"step": "x", "note": "转述公报"}])
        self.assertIsNotNone(ctc.flag_reason(r))

    def test_cqnews_whitelisted(self):
        # 华龙网（重庆官方媒体）直引公报不视为转述
        r = make_record(source={"name": "x", "url": "https://www.cqnews.net/a",
                                "evidence": "公报数据"})
        self.assertIsNone(ctc.flag_reason(r))

    def test_official_host_not_flagged(self):
        r = make_record(source={"name": "x", "url": "https://tjj.gz.gov.cn/a",
                                "evidence": "公报数据"})
        self.assertIsNone(ctc.flag_reason(r))

    def test_known_a_media_not_flagged(self):
        r = make_record(source={"name": "x", "url": "https://www.caixin.com/a",
                                "evidence": "公报数据"})
        self.assertIsNone(ctc.flag_reason(r))

    def test_spoofed_domain_not_whitelisted(self):
        # H-56：伪造官方域名不得通过子串匹配洗白
        r = make_record(source={"name": "x",
                                "url": "https://fakedstats.gov.cn.evil.com/a",
                                "evidence": "公报数据"})
        reason = ctc.flag_reason(r)
        self.assertIsNotNone(reason)
        self.assertIn("非官方域名", reason)

    def test_subdomain_of_official_ok(self):
        r = make_record(source={"name": "x",
                                "url": "https://tjj.gz.gov.cn/a",
                                "evidence": "公报数据"})
        self.assertIsNone(ctc.flag_reason(r))

    def test_gov_evil_spoof_rejected(self):
        r = make_record(source={"name": "x",
                                "url": "https://gov.cn.evil.com/a",
                                "evidence": "公报数据"})
        self.assertIsNotNone(ctc.flag_reason(r))

    def test_fake_dash_gov_rejected(self):
        r = make_record(source={"name": "x",
                                "url": "https://fake-gov.cn/a",
                                "evidence": "公报数据"})
        self.assertIsNotNone(ctc.flag_reason(r))

    def test_caixin_spoof_not_whitelisted(self):
        r = make_record(source={"name": "x",
                                "url": "https://caixin.com.evil.com/a",
                                "evidence": "公报数据"})
        self.assertIsNotNone(ctc.flag_reason(r))

    def test_non_a_tier_never_flagged(self):
        r = make_record(trust_tier="C",
                        source={"name": "x", "url": "https://example.com/a",
                                "evidence": "转述"})
        self.assertIsNone(ctc.flag_reason(r))

    def test_live_queue_written(self):
        r = subprocess_run()
        self.assertIn("findings", r)
        for f in r["findings"]:
            self.assertEqual("A", f["trust_tier"])
            self.assertIn("待审计裁决", f["disposition"])


def subprocess_run():
    import subprocess
    subprocess.run([sys.executable, "scripts/check_tier_consistency.py"],
                   cwd=ROOT, capture_output=True)
    return json.loads((ROOT / "data/summary/tier-review-queue.json")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
