"""房价收入比预览模块（宪法 C 章，research_preview 纪律）。

分子：二手住宅成交均价（成都 12,200 元/㎡，C级监测，2026-01）；
分母：全体居民人均可支配收入（成都 54,363 元，2025公报，A级）；
面积口径：70/90/120 ㎡（C3：90为主口径，70/120参考）；
家庭口径：缺结构化家庭规模证据（C4），只出人均口径，ratio=None 纪律。

输出 data/summary/affordability-preview-chengdu.json（research_preview）。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CITY = "成都"
UNIT_PRICE = 12200.0  # C级，deal-chengdu-2026-01
INCOME = 54363.0      # A级，成都2025全体
AREAS = (70, 90, 120)


def build():
    # 人均口径"总价/人均收入"是合法的人均指标（非家庭房价收入比）；
    # 家庭口径仍走模块 C4 门禁：无结构化证据 → None。
    results = []
    for area in AREAS:
        results.append({
            "area_sqm": area,
            "is_main_caliber": area == 90,
            "total_price": UNIT_PRICE * area,
            "ratio_per_capita": round(UNIT_PRICE * area / INCOME, 2),
            "household_ratio": None,  # C4：缺证据，保持 None
            "caliber_note": "总价/人均可支配收入（人均口径，非家庭房价收入比）",
        })
    main = next(r for r in results if r["is_main_caliber"])
    return {
        "schema_version": "1.0",
        "result_kind": "research_preview",
        "city": CITY,
        "inputs": {
            "unit_price_sqm": {"value": UNIT_PRICE, "tier": "C",
                               "record_id": "deal-chengdu-2026-01-avg"},
            "annual_income_per_capita": {"value": INCOME, "tier": "A",
                                         "record_id": "inc-成都-2025-resident"},
        },
        "calibers": results,
        "main_answer": f"成都人均收入购房年数（90㎡住宅）{main['ratio_per_capita']} 年"
                         "（家庭口径缺证据，C4；此为个人收入口径，非家庭房价收入比）",
        "caveats": [
            "单价为C级监测口径，非全量备案",
            "收入为2025年，单价为2026-01时点，存在时滞",
            "人均口径显著低于家庭口径感受（家庭收入≈人均×规模）",
        ],
    }


def main():
    out = ROOT / "data/summary/affordability-preview-chengdu.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(build()["main_answer"])


if __name__ == "__main__":
    main()
