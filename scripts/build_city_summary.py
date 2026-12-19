"""城市摘要聚合：标准化观测记录 → data/standardized/city-summary.json。

为每个研究城市输出：
- 最新统计期及其环比/同比变化（指数−100）；
- 观测覆盖（期数、最近期）；
- 各可信等级记录数；
- 缺失保持缺失：无记录城市输出 null，不填造。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CITIES = ["北京", "上海", "广州", "深圳", "成都", "重庆", "郑州", "青岛", "厦门",
          "绵阳", "温州"]
MOM = "resale_price_index_month_on_month"
YOY = "resale_price_index_year_on_year"


def build_summary(records):
    by_city = {}
    for city in CITIES:
        city_records = [r for r in records if r["city"] == city]
        by_month = {}
        for record in city_records:
            by_month.setdefault(record["stat_period"], {})[
                record["indicator"]] = record
        months = sorted(by_month)
        if not months:
            by_city[city] = {"city": city, "status": "no_data"}
            continue
        latest = months[-1]
        latest_records = by_month[latest]

        def change(indicator):
            record = latest_records.get(indicator)
            if not record or record["value_raw"] is None:
                return None
            return round(float(record["value_raw"]) - 100, 2)

        tier_counts = {}
        for record in city_records:
            tier_counts[record["trust_tier"]] = tier_counts.get(
                record["trust_tier"], 0) + 1
        by_city[city] = {
            "city": city,
            "status": "ok",
            "latest_period": latest,
            "mom_change_pct": change(MOM),
            "yoy_change_pct": change(YOY),
            "periods": len(months),
            "first_period": months[0],
            "trust_tier_counts": tier_counts,
            "review_pending": sum(
                1 for r in city_records if r["review_status"] == "pending"),
        }
    return {"schema_version": "1.0", "cities": by_city}


def main():
    records = json.loads(
        (ROOT / "data/standardized/nbs-price-index.json")
        .read_text(encoding="utf-8"))
    summary = build_summary(records)
    out = ROOT / "data/summary/city-summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    ok = sum(1 for c in summary["cities"].values() if c["status"] == "ok")
    print(f"城市摘要 {ok}/{len(CITIES)} → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
