"""NBS 70城指数 → 观测记录标准化入库（宪法 D 章辅助序列）。

读取 data/auxiliary/nbs-*.json（legacy/current 双格式），按
docs/OBSERVATION-SCHEMA-NBS-MAPPING.md 映射为观测记录：
- trust_tier=A（官方调查指数），coverage_type=SAMPLE（调查样本）；
- 环比/同比/累计三类指标逐条成记录；
- 基期断点说明（2025基期 vs 2026基期）必须随记录保存，不得丢失；
- collected_at 取证据台账 registration 事件的 detected_at；
- review_status=pending（独立复核未声明）。

输出：data/standardized/nbs-price-index.json（记录数组，自动进 Schema 校验链）。
"""
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDICATORS = [("month_on_month_index", "resale_price_index_month_on_month",
               "index previous_period=100"),
              ("year_on_year_index", "resale_price_index_year_on_year",
               "index previous_year_same_month=100"),
              ("year_to_date_index", "resale_price_index_year_to_date",
               "index previous_year_same_period=100")]


def _ledger_dates():
    dates = {}
    ledger = ROOT / "data/auxiliary/nbs-evidence-ledger.jsonl"
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("type") == "registration":
                name = Path(event["release_file"]).name
                dates[name] = event.get("detected_at", "")[:10]
    return dates


def load_release(path):
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    dataset_month = payload.get("reference_month")
    dataset_published = payload.get("published_on")
    base_note = payload.get("base_period_note") or payload.get("index_base_note") or ""
    coverage = payload.get("coverage_note", "")
    source = payload.get("source", {})
    observations = []
    for row in payload["observations"]:
        month = row.get("reference_month") or dataset_month
        published = row.get("published_on") or dataset_published
        observations.append((month, published, row))
    return base_note, coverage, source, observations


def standardize_file(path, collected_at):
    fallback_note = ""
    if not collected_at:
        # H-09：台账日期缺失时不得伪装转录日期，用处理日期并标注
        collected_at = date.today().isoformat()
        fallback_note = "（台账缺失，采集时间为入库处理时间）"
    base_note, coverage, source, observations = load_release(path)
    records = []
    for month, published, row in observations:
        for field, indicator, unit in INDICATORS:
            if field not in row or row[field] is None:
                continue
            record_id = f"nbs-{month}-{row['city']}-{field}"
            records.append({
                "schema_version": "1.0",
                "record_id": record_id,
                "city": row["city"], "district": None,
                "indicator": indicator,
                "value_raw": row[field], "value_std": float(row[field]),
                "unit": unit, "stat_period": month,
                "published_at": published, "collected_at": collected_at,
                "source": {"name": source.get("name", "国家统计局"),
                           "url": source.get("url"),
                           "evidence": source.get("table", "表2")},
                "trust_tier": "A", "coverage_type": "SAMPLE",
                "review_status": "pending",
                "review_log": [{"step": "standardize", "by": "standardize_nbs",
                                "note": "双格式映射；独立复核未声明，保持 pending"
                                        + fallback_note}],
                "revision": 1, "supersedes": None,
                "notes": (coverage + "；" + base_note)[:400],
            })
    return records


def main():
    ledger_dates = _ledger_dates()
    all_records = []
    for path in sorted((ROOT / "data/auxiliary").glob("nbs-resale-price-index-*.json")):
        collected = ledger_dates.get(path.name)
        all_records.extend(standardize_file(path, collected))
    out = ROOT / "data/standardized/nbs-price-index.json"
    out.write_text(json.dumps(all_records, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"标准化 {len(all_records)} 条观测记录 → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
