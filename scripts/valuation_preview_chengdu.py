"""成都保守估值研究预览（非正式，A2 纪律）。

端到端演示核心问题一的计算链，全部输出标记 research_preview：
- 分子：成都二手住宅成交均价 12,200 元/㎡（C级，2026-01，克而瑞转述）；
- 分母：年化租金 = 官方公示租金聚合（锦江/青羊/高新三区均值）× 12；
- 收益率：假设 4%（二线区间下限，RESEARCHED 假设，非批准参数）；
- 偏离度 = 成交价/保守估值 - 1。

禁止：本脚本的任何输出不得标记为正式估值（formal）。
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from conservative_valuation import conservative_unit_price  # noqa: E402

ASSUMED_YIELD = 0.04  # 研究假设，非批准参数


def build_preview():
    deal = json.loads(
        (ROOT / "data/standardized/deal-chengdu-2026-01.json")
        .read_text(encoding="utf-8"))[0]
    rents = json.loads(
        (ROOT / "data/standardized/rent-chengdu-district-2026q2.json")
        .read_text(encoding="utf-8"))
    # H-33：聚合输出已排除高新区，此处为法定区均值
    rent_avg = round(sum(r["value_std"] for r in rents) / len(rents), 2)
    estimate = conservative_unit_price(rent_avg, ASSUMED_YIELD, "RESEARCHED")
    deal_price = float(deal["value_raw"])
    deviation = round(deal_price / estimate.value - 1, 4)
    return {
        "schema_version": "1.0",
        "result_kind": "research_preview",
        "city": "成都",
        "inputs": {
            "deal_price_avg_sqm": {"value": deal_price, "tier": "C",
                                   "period": deal["stat_period"],
                                   "note": deal["source"]["name"],
                                   "record_ref": {"record_id": deal["record_id"],
                                                  "trust_tier": deal["trust_tier"],
                                                  "review_status": deal["review_status"],
                                                  "coverage_type": deal["coverage_type"]}},
            "monthly_rent_avg_sqm": {"value": rent_avg, "tier": "A",
                                     "note": f"官方公示法定区算术平均（{len(rents)}区，已排除功能区）",
                                     "record_ref": [{"record_id": r["record_id"],
                                                     "trust_tier": r["trust_tier"],
                                                     "review_status": r["review_status"],
                                                     "coverage_type": r["coverage_type"]}
                                                    for r in rents]},
            "assumed_gross_yield": {"value": ASSUMED_YIELD,
                                    "note": "研究假设（二线区间下限4%），未经批准"},
        },
        "annual_rent_per_sqm": round(rent_avg * 12, 2),
        "conservative_value_per_sqm": estimate.value,
        "deal_price_to_value_deviation": deviation,
        "interpretation": "成交均价比保守估值低" if deviation < 0 else "成交均价比保守估值高",
        "caveats": [
            "租金三区平均不代表全市12区",
            "官方公示租金为指导价位，或高于真实成交租金，估值偏乐观",
            "C级成交价监测口径非全量备案",
            "假设收益率未经批准，正式估值须等 A2 参数批准",
        ],
        "yield_sensitivity": [
            {"assumed_gross_yield": round(y / 1000, 3),
             "conservative_value_per_sqm": round(rent_avg * 12 / (y / 1000), 0),
             "deal_price_to_value_deviation": round(
                 deal_price / (rent_avg * 12 / (y / 1000)) - 1, 4)}
            for y in [30, 35, 40, 45, 50, 55, 60]  # 3.0%~6.0%，步长0.5pp（千分数）
        ],
        "question_one_answer": ("按研究假设，成都二手住宅成交均价较保守估值"
                                f"{'低' if deviation < 0 else '高'} {abs(deviation)*100:.1f}%"),
    }


def main():
    preview = build_preview()
    out = ROOT / "data/summary/valuation-preview-chengdu.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(preview, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(preview["question_one_answer"])


if __name__ == "__main__":
    main()
