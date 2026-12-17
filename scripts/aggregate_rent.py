"""成都全区租金聚合：街道级官方公示 → 行政区级。

聚合规则（v1，可复算）：
- 全区平均租金 = 区内街道样本的简单算术平均（元/㎡·月）；
- 未加权原因：街道建筑面积权重无公开来源，加权会引入编造；
- 样本少于 2 个街道的区不生成聚合记录（小样本误导，宪法 F 纪律）；
- 记录标注 SAMPLE，聚合规则写 notes，原始街道记录不改动。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


FUNCTIONAL_DISTRICTS = {"高新区"}  # H-33：功能区不与法定区混合统计


def aggregate(rows):
    by_district = {}
    for record in rows:
        if record["district"] in FUNCTIONAL_DISTRICTS:
            continue  # 高新区单独观察，不进法定区均值
        by_district.setdefault(record["district"], []).append(record)
    out = []
    for district in sorted(by_district):
        samples = by_district[district]
        if len(samples) < 2:
            continue
        value = round(sum(r["value_std"] for r in samples) / len(samples), 2)
        out.append({
            "schema_version": "1.0",
            "record_id": f"rent-cd-dist-2026q2-{district}",
            "city": "成都", "district": district,
            "indicator": "official_rent_residential_district_avg",
            "value_raw": value, "value_std": value,
            "unit": "元每平方米每月", "stat_period": "2026-Q2",
            "published_at": "2026-07-15",
            "collected_at": "2026-12-17",
            "source": {"name": "成都市住建局季度公示（街道级）经算术平均聚合",
                       "url": "http://cd.bendibao.com/fangchan/2026716/211299.shtm",
                       "evidence": f"聚合自 {len(samples)} 个街道样本："
                                   + "、".join(r["source"]["evidence"].split("：")[1]
                                              for r in samples)},
            "trust_tier": "A", "coverage_type": "SAMPLE",
            "review_status": "pending",
            "review_log": [{"step": "aggregate", "by": "aggregate_rent",
                            "note": "简单算术平均规则 v1；街道权重无公开来源不加权"}],
            "revision": 1, "supersedes": None,
            "notes": "聚合规则=街道样本算术平均，可复算；官方公示指导价性质；"
                     "不作正式估值输入，待租金口径裁决与收益率参数",
        })
    return out


def main():
    rows = json.loads(
        (ROOT / "data/standardized/rent-chengdu-2026q2.json")
        .read_text(encoding="utf-8"))
    out = aggregate(rows)
    target = ROOT / "data/standardized/rent-chengdu-district-2026q2.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print(f"聚合 {len(out)} 区 → {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
