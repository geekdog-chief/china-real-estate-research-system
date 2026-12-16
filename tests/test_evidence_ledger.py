"""证据台账测试：append-only、去重、修订事件、完整性校验（CI 检查逻辑）。"""
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parents[1] / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evidence = _load("nbs_evidence", "nbs_evidence.py")
checker = _load("check_evidence_ledger", "check_evidence_ledger.py")

NOW = "2026-12-17T00:00:00+00:00"


def make_release(tmp, name="nbs-test.json", city="成都", yoy=95.3):
    payload = {
        "metric": "existing_residential_sale_price_index",
        "series_type": "auxiliary_official_price_index",
        "unit": {"month_on_month": "previous_period=100",
                 "year_on_year": "previous_year_same_month=100"},
        "reference_month": "2026-11", "published_on": "2026-12-15",
        "base_period_note": "基期说明",
        "observations": [{"city": c, "month_on_month_index": 99.6,
                          "year_on_year_index": y} for c, y in
                         zip(["北京", "上海", "广州", "深圳", city, "重庆", "郑州",
                              "青岛", "厦门", "温州"], [99.4] * 5 + [95.3] + [97.5, 96.4, 95.9, 97.3, 96.0])],
        "source": {"url": "https://www.stats.gov.cn/x", "table": "表2",
                   "transcription": "manual"},
        "coverage_note": "调查口径",
    }
    path = tmp / name
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


class LedgerAppendOnlyTests(unittest.TestCase):
    def test_registration_creates_stable_event_and_rerun_dedups(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release = make_release(tmp)
            ledger = tmp / "ledger.jsonl"
            first = evidence.build_events([release], [], NOW)
            self.assertEqual(1, len(first))
            self.assertEqual(1, evidence.append_events(ledger, first))
            self.assertEqual(0, evidence.append_events(ledger, first))  # 去重
            self.assertEqual(1, len(ledger.read_text(encoding="utf-8").splitlines()))

    def test_event_id_is_content_hash(self):
        with tempfile.TemporaryDirectory() as td:
            release = make_release(Path(td))
            event = evidence.build_events([release], [], NOW)[0]
            body = {k: v for k, v in event.items() if k != "event_id"}
            expected = hashlib.sha256(
                json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            self.assertEqual(expected, event["event_id"])

    def test_hash_change_appends_revision_with_pending_confirmation(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release = make_release(tmp)
            ledger = tmp / "ledger.jsonl"
            evidence.append_events(ledger, evidence.build_events([release], [], NOW))
            old_sha = hashlib.sha256(release.read_bytes()).hexdigest()
            data = json.loads(release.read_text(encoding="utf-8"))
            data["observations"][0]["year_on_year_index"] = 99.9
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            new_sha = hashlib.sha256(release.read_bytes()).hexdigest()
            events = evidence.load_events(ledger)
            revision = evidence.build_events([release], events, NOW)
            self.assertEqual(1, len(revision))
            rev = revision[0]
            self.assertEqual("revision", rev["type"])
            self.assertEqual(old_sha, rev["old_sha256"])
            self.assertEqual(new_sha, rev["new_sha256"])
            self.assertEqual("pending", rev["confirmation"])
            evidence.append_events(ledger, revision)
            # 历史 registration 事件未被修改
            self.assertEqual("registration", evidence.load_events(ledger)[0]["type"])
            # 重复运行不再追加
            self.assertEqual(0, len(evidence.build_events(
                [release], evidence.load_events(ledger), NOW)))

    def test_unknown_transcriber_and_reviewer_stay_null(self):
        with tempfile.TemporaryDirectory() as td:
            release = make_release(Path(td))
            event = evidence.build_events([release], [], NOW)[0]
            self.assertIsNone(event["transcription"]["by"])
            self.assertIsNone(event["review"]["reviewer"])
            self.assertIsNone(event["official"]["snapshot_sha256"])
            self.assertEqual("not_independently_reviewed", event["review"]["status"])


class RevisionStateMachineTests(unittest.TestCase):
    def _registered(self, tmp):
        release = make_release(tmp)
        ledger = tmp / "ledger.jsonl"
        evidence.append_events(ledger, evidence.build_events([release], [], NOW))
        return release, ledger

    def test_pending_revision_never_updates_confirmed_hash(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            registered_sha = hashlib.sha256(release.read_bytes()).hexdigest()
            data = json.loads(release.read_text(encoding="utf-8"))
            data["published_on"] = "2026-12-16"
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            events = evidence.load_events(ledger)
            evidence.append_events(ledger, evidence.build_events([release], events, NOW))
            state = evidence.latest_state(evidence.load_events(ledger))
            key = f"data/auxiliary/{release.name}"
            self.assertEqual(registered_sha, state[key]["sha256"])   # 正式哈希未变
            self.assertEqual(hashlib.sha256(release.read_bytes()).hexdigest(),
                             state[key]["pending"])                  # 挂起槽位记录新版本

    def test_pending_revision_blocks_ci(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            data = json.loads(release.read_text(encoding="utf-8"))
            data["published_on"] = "2026-12-16"
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            evidence.append_events(ledger,
                                   evidence.build_events([release], evidence.load_events(ledger), NOW))
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("不一致" in e or "未确认" in e for e in errors))

    def test_confirmed_revision_updates_hash_and_passes_ci(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            data = json.loads(release.read_text(encoding="utf-8"))
            data["observations"][0]["year_on_year_index"] = 99.9
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            events = evidence.load_events(ledger)
            evidence.append_events(ledger, evidence.build_events([release], events, NOW))
            revision = [e for e in evidence.load_events(ledger) if e["type"] == "revision"][0]
            evidence.confirm_revision(ledger, revision["release_file"],
                                      revision["event_id"], confirmer="user",
                                      confirmed_at="2026-12-17T01:00:00+00:00",
                                      basis="人工核对统计局官网后确认")
            state = evidence.latest_state(evidence.load_events(ledger))
            self.assertEqual(hashlib.sha256(release.read_bytes()).hexdigest(),
                             state[revision["release_file"]]["sha256"])
            self.assertEqual([], checker.verify_ledger(ledger, tmp))

    def test_confirmed_without_confirmer_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            data = json.loads(release.read_text(encoding="utf-8"))
            data["published_on"] = "2026-12-16"
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            evidence.append_events(ledger,
                                   evidence.build_events([release], evidence.load_events(ledger), NOW))
            revision = [e for e in evidence.load_events(ledger) if e["type"] == "revision"][0]
            # 伪造无确认人的 confirmation（未知确认人不得自动填充）
            bad_confirm = evidence.build_confirmation(
                revision["release_file"], revision["event_id"],
                confirmer=None, confirmed_at="2026-12-17T01:00:00+00:00",
                basis="人工核对")
            evidence.append_events(ledger, [bad_confirm])
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("确认凭据缺失" in e for e in errors))

    def test_rejected_revision_excluded_from_formal_data(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            registered_sha = hashlib.sha256(release.read_bytes()).hexdigest()
            data = json.loads(release.read_text(encoding="utf-8"))
            data["published_on"] = "2026-12-16"
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            evidence.append_events(ledger,
                                   evidence.build_events([release], evidence.load_events(ledger), NOW))
            revision = [e for e in evidence.load_events(ledger) if e["type"] == "revision"][0]
            evidence.reject_revision(ledger, revision["release_file"],
                                     revision["event_id"], rejector="user",
                                     reason="误操作回滚")
            state = evidence.latest_state(evidence.load_events(ledger))
            self.assertEqual(registered_sha,
                             state[revision["release_file"]]["sha256"])
            self.assertIsNone(state[revision["release_file"]]["pending"])


class EventChainTests(unittest.TestCase):
    def _healthy(self, tmp):
        release = make_release(tmp)
        ledger = tmp / "ledger.jsonl"
        evidence.append_events(ledger, evidence.build_events([release], [], NOW))
        return release, ledger

    def test_genesis_first_event(self):
        with tempfile.TemporaryDirectory() as td:
            _, ledger = self._healthy(Path(td))
            first = evidence.load_events(ledger)[0]
            self.assertEqual("GENESIS", first["previous_event_hash"])
            self.assertEqual(1, first["event_sequence"])

    def test_delete_middle_event_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._healthy(tmp)
            for name in ("nbs-test-2.json", "nbs-test-3.json"):
                r = make_release(tmp, name)
                evidence.append_events(
                    ledger, evidence.build_events([r], evidence.load_events(ledger), NOW))
            lines = ledger.read_text(encoding="utf-8").splitlines()
            ledger.write_text("\n".join([lines[0], lines[2]]) + "\n",
                                encoding="utf-8")  # 删除中间事件
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("序号不连续" in e or "前序哈希" in e for e in errors))

    def test_reorder_events_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, ledger = self._healthy(tmp)
            release2 = make_release(tmp, "nbs-test-2.json")
            evidence.append_events(ledger, evidence.build_events([release2], evidence.load_events(ledger), NOW))
            lines = ledger.read_text(encoding="utf-8").splitlines()
            ledger.write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("前序哈希失配" in e for e in errors))

    def test_naive_insert_event_fails(self):
        """插入未重算链字段的事件必须失败。

        安全边界：哈希链可检测未重算链的插入/删除/调换/篡改；
        对整条链完整重算的伪造历史，仅靠链无法区分，须依赖 Git
        提交历史作为外部证据（本测试不声称防御该攻击）。
        """
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, ledger = self._healthy(tmp)
            release2 = make_release(tmp, "nbs-test-2.json")
            evidence.append_events(
                ledger, evidence.build_events([release2], evidence.load_events(ledger), NOW))
            lines = ledger.read_text(encoding="utf-8").splitlines()
            naive_copy = json.dumps(json.loads(lines[0]), ensure_ascii=False)  # 原样复制
            lines.insert(1, naive_copy)  # 未重算序号与前序哈希
            ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("序号不连续" in e or "前序哈希失配" in e for e in errors))


class StrictStateMachineTests(unittest.TestCase):
    """P1-02：严格状态机约束的正向与负向测试。"""

    def _registered(self, tmp):
        release = make_release(tmp)
        ledger = tmp / "ledger.jsonl"
        evidence.append_events(ledger, evidence.build_events([release], [], NOW))
        return release, ledger

    def _change_file(self, release):
        data = json.loads(release.read_text(encoding="utf-8"))
        data["published_on"] = "2026-12-16"
        release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_forged_second_registration_rejected(self):
        """伪造第二条 registration 试图替换已确认正式哈希，必须失败。"""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            self._change_file(release)
            forged = evidence.build_registration(release, None, NOW)
            evidence.append_events(ledger, [forged])
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("重复 registration" in e for e in errors))

    def test_revision_old_sha_must_equal_confirmed(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            self._change_file(release)
            events = evidence.load_events(ledger)
            evidence.append_events(ledger, evidence.build_events([release], events, NOW))
            good = evidence.load_events(ledger)
            rev = [e for e in good if e["type"] == "revision"][0]
            self.assertEqual(good[0]["transcription_sha256"], rev["old_sha256"])
            # 篡改 old_sha256（链字段同步重算）→ 状态机必须失败
            bad_rev = evidence.build_revision(
                rev["release_file"], "0" * 64, rev["new_sha256"], NOW)
            # 删除原 revision 事件，替换为篡改版，保持链连续
            lines = ledger.read_text(encoding="utf-8").splitlines()
            lines[1] = json.dumps(bad_rev, ensure_ascii=False)
            ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
            # 手工修复链字段（模拟攻击者具备重算能力）
            events = evidence.load_events(ledger)
            ledger.unlink()
            for i, event in enumerate(events, 1):
                event["event_sequence"] = i
                event["previous_event_hash"] = events[i - 2]["event_chain_hash"] if i > 1 else "GENESIS"
                body = {k: v for k, v in event.items() if k != "event_chain_hash"}
                body["event_id"] = evidence.canonical_id(event)
                event["event_id"] = body["event_id"]
                event["event_chain_hash"] = hashlib.sha256(
                    json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
            ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n",
                              encoding="utf-8")
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("old_sha256 与已确认正式哈希不符" in e for e in errors))

    def test_duplicate_confirmation_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            self._change_file(release)
            evidence.append_events(ledger,
                                   evidence.build_events([release], evidence.load_events(ledger), NOW))
            rev = [e for e in evidence.load_events(ledger) if e["type"] == "revision"][0]
            evidence.confirm_revision(ledger, rev["release_file"], rev["event_id"],
                                    confirmer="user", confirmed_at="T1", basis="核对")
            evidence.confirm_revision(ledger, rev["release_file"], rev["event_id"],
                                      confirmer="user", confirmed_at="T2", basis="重复确认")
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("不允许重复确认" in e or "非 pending" in e for e in errors))

    def test_cross_file_confirmation_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            release2 = make_release(tmp, "nbs-test-2.json")
            evidence.append_events(ledger,
                                   evidence.build_events([release2], evidence.load_events(ledger), NOW))
            self._change_file(release2)
            evidence.append_events(ledger,
                                   evidence.build_events([release2], evidence.load_events(ledger), NOW))
            rev2 = [e for e in evidence.load_events(ledger)
                    if e["type"] == "revision" and "nbs-test-2" in e["release_file"]][0]
            evidence.confirm_revision(ledger, "data/auxiliary/nbs-test.json",
                                      rev2["event_id"], confirmer="user",
                                      confirmed_at="T1", basis="跨文件")
            errors = checker.verify_ledger(ledger, tmp)
            self.assertTrue(any("跨文件引用" in e for e in errors))

    def test_revision_while_pending_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            release, ledger = self._registered(tmp)
            self._change_file(release)
            evidence.append_events(ledger,
                                   evidence.build_events([release], evidence.load_events(ledger), NOW))
            self._change_file(release)
            # 待确认期间再次变更：build_events 不应生成新修订
            self.assertEqual([], evidence.build_events(
                [release], evidence.load_events(ledger), NOW))


class LedgerIntegrityCheckTests(unittest.TestCase):
    def _setup(self, tmp):
        release = make_release(tmp)
        ledger = tmp / "ledger.jsonl"
        evidence.append_events(ledger, evidence.build_events([release], [], NOW))
        return release, ledger

    def test_verify_passes_on_healthy_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            release, ledger = self._setup(Path(td))
            errors = checker.verify_ledger(ledger, Path(td))
            self.assertEqual([], errors)

    def test_missing_registration_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            make_release(tmp)
            errors = checker.verify_ledger(tmp / "ledger.jsonl", tmp)
            self.assertTrue(any("缺失" in e or "台账文件缺失" in e for e in errors))

    def test_hash_drift_fails(self):
        with tempfile.TemporaryDirectory() as td:
            release, ledger = self._setup(Path(td))
            data = json.loads(release.read_text(encoding="utf-8"))
            data["published_on"] = "2026-12-16"
            release.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            errors = checker.verify_ledger(ledger, Path(td))
            self.assertTrue(any("不一致" in e for e in errors))

    def test_tampered_history_event_fails(self):
        with tempfile.TemporaryDirectory() as td:
            release, ledger = self._setup(Path(td))
            lines = ledger.read_text(encoding="utf-8").splitlines()
            event = json.loads(lines[0])
            event["review"]["status"] = "independently_reviewed"  # 篡改
            lines[0] = json.dumps(event, ensure_ascii=False)
            ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
            errors = checker.verify_ledger(ledger, Path(td))
            self.assertTrue(any("损坏" in e or "越权" in e for e in errors))

    def test_unearned_review_upgrade_fails(self):
        with tempfile.TemporaryDirectory() as td:
            release, ledger = self._setup(Path(td))
            lines = ledger.read_text(encoding="utf-8").splitlines()
            event = json.loads(lines[0])
            event["review"] = {"status": "independently_reviewed",
                               "reviewer": None, "reviewed_at": None}
            body = {k: v for k, v in event.items() if k != "event_id"}
            event["event_id"] = hashlib.sha256(
                json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            lines[0] = json.dumps(event, ensure_ascii=False)
            ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
            errors = checker.verify_ledger(ledger, Path(td))
            self.assertTrue(any("越权" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
