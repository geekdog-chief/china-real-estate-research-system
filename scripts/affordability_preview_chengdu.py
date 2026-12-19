"""成都人均收入购房年数预览（H-44/H-45，research_preview 纪律）。

数据来源（H-45）：按 record_id 从标准化层动态读取，校验统计期/审核状态/来源等级：
- 房价：record_id=deal-chengdu-2026-01-avg（C级监测成交价）
- 收入：成都市 resident_income_per_capita 最新期（A级公报）
任一输入 review_status=approved 之外不阻断（preview 性质），但须显式透传。
家庭口径缺证据（C4）→ household_ratio 恒 None。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CITY = "成都"
AREAS = (70, 90, 120)
DEAL_RECORD_ID = "deal-chengdu-2026-01-avg"
YIELD_ASSUMPTION = 0.04  # 研究假设（二线区间下限），未经批准


def _load(name):
    return json.loads(
        (ROOT / "data/standardized" / name).read_text(encoding="utf-8"))


def _validate(record, label):
    if record["trust_tier"] not in ("A", "B", "C"):
        raise ValueError(f"{label}: 非法 trust_tier（{record['record_id']}）")
    if not record["stat_period"]:
        raise ValueError(f"{label}: stat_period 为空（{record['record_id']}）")


def build():
    deal = next(r for r in (_load("deal-chengdu-2026-01.json")
                            + _load("deal-price-cities.json"))
                if r["record_id"] == DEAL_RECORD_ID)
    incomes = [r for r in _load("income-cities.json")
               if r["city"] == CITY
               and r["indicator"] == "resident_income_per_capita"]
    if not incomes:
        raise ValueError("成都全体收入记录缺失")
    income = sorted(incomes, key=lambda r: r["stat_period"])[-1]
    _validate(deal, "房价")
    _validate(income, "收入")
    unit_price, annual_income = float(deal["value_std"]), float(income["value_std"])
    results = []
    for area in AREAS:
        results.append({
            "area_sqm": area,
            "is_main_caliber": area == 90,
            "total_price": unit_price * area,
            "years_of_income_per_capita": round(unit_price * area / annual_income, 2),
            "household_ratio": None,  # C4：缺证据，保持 None
            "caliber_note": "总价/人均可支配收入（个人收入口径购房年数，非家庭房价收入比）",
        })
    main = next(r for r in results if r["is_main_caliber"])
    return {
        "schema_version": "1.0", "result_kind": "research_preview", "city": CITY,
        "inputs": {
            "unit_price_sqm": {"value": unit_price, "trust_tier": deal["trust_tier"],
                                 "stat_period": deal["stat_period"],
                                 "review_status": deal["review_status"],
                                 "coverage_type": deal["coverage_type"],
                                 "record_id": deal["record_id"]},
            "annual_income_per_capita": {"value": annual_income,
                                         "trust_tier": income["trust_tier"],
                                         "stat_period": income["stat_period"],
                                         "review_status": income["review_status"],
                                         "coverage_type": income["coverage_type"],
                                         "record_id": income["record_id"]},
            "assumed_gross_yield": {"value": YIELD_ASSUMPTION,
                                     "note": "研究假设（二线区间下限4%），未经批准"},
        },
        "calibers": results,
        "main_answer": f"成都人均收入购房年数（90㎡住宅）{main['years_of_income_per_capita']} 年"
                         "（家庭口径缺证据，C4）",
        "caveats": ["房价为C级监测口径，非全量备案",
                     "收入与房价存在时点差（见inputs统计期）",
                     "个人收入口径，显著低于家庭口径感受"],
    }


def main():
    out = ROOT / "data/summary/affordability-preview-chengdu.json"
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(build()["main_answer"])


if __name__ == "__main__":
    main()
