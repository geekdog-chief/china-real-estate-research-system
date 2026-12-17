"""保守估值执行器：租金 + 目标回报率 → 估值（A2 纪律强制）。

参数 PENDING → 输出 research_preview=None，reason 写明缺什么；
RESEARCHED → research_preview 有值但 result_kind=research_preview；
APPROVED → formal。
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from conservative_valuation import conservative_unit_price  # noqa: E402


def run(city, district):
    rent_records = json.loads(
        (ROOT / "data/standardized/rent-chengdu-district-2026q2.json")
        .read_text(encoding="utf-8"))
    rent = next((r for r in rent_records
                 if r["city"] == city and r["district"] == district), None)
    params = json.loads(
        (ROOT / "data/param/target-yield.json").read_text(encoding="utf-8"))
    param = params["cities"][city]["districts"].get(district, {})
    status = param.get("status", "PENDING")
    yield_rate = param.get("target_gross_yield")
    if not rent:
        return {"city": city, "district": district,
                "research_preview": None, "reason": "租金缺失"}
    if status == "PENDING" or yield_rate is None:
        return {"city": city, "district": district,
                "monthly_rent_per_sqm": rent["value_std"],
                "research_preview": None,
                "reason": f"目标毛租金回报率 {status}，按 A2 不生成估值"}
    estimate = conservative_unit_price(
        rent["value_std"], yield_rate, status)
    return {"city": city, "district": district,
            "monthly_rent_per_sqm": rent["value_std"],
            "annual_rent_per_sqm": estimate.value and rent["value_std"] * 12,
            "research_preview": estimate.value,
            "result_kind": estimate.result_kind,
            "caliber": estimate.caliber}


if __name__ == "__main__":
    print(json.dumps(run("成都", "锦江区"), ensure_ascii=False, indent=1))
