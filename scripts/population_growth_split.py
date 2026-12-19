"""人口增长拆分：常住变化 = 自然增长 + 推算机械增长（残差，H-31/H-55/H-54）。

数据来源（H-54）：全部输入按 record 从标准化层动态读取，不再硬编码：
- 常住人口：data/standardized/population-cities.json（市级记录）
- 自然增长率：data/standardized/population-natural-growth.json
配对规则：相邻年度 + 自然率期=区间基期；任一输入缺失则该城对跳过（不编造）。
校验：trust_tier ∈ {A,B}、stat_period 非空；review_status 原样透传。
推算机械增长（残差）= 常住变化 - 自然率×期初常住/1000，不等于已核实净流入。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_records(name):
    return json.loads(
        (ROOT / "data/standardized" / name).read_text(encoding="utf-8"))


def validate(record, label):
    if record["trust_tier"] not in ("A", "B"):
        raise ValueError(f"{label}: trust_tier {record['trust_tier']} 低于B级，"
                         f"拒绝用于拆分（{record['record_id']}）")
    if not record["stat_period"]:
        raise ValueError(f"{label}: stat_period 为空（{record['record_id']}）")


def find_pairs(pop, nat):
    """从市级人口记录推导相邻年度对；自然率必须落在基期。"""
    by_city = {}
    for r in pop:
        # 只取常住人口总量指标：外来人口/区级记录不得混入市级配对
        if r["district"] is None and r["indicator"] == "resident_population_year_end":
            by_city.setdefault(r["city"], {})[r["stat_period"]] = r
    nat_by = {}
    for r in nat:
        nat_by[(r["city"], r["stat_period"])] = r
    pairs = []
    for city, periods in by_city.items():
        years = sorted(periods)
        for p0, p1 in zip(years, years[1:]):
            y0, y1 = int(p0), int(p1)
            if y1 - y0 != 1:
                continue  # 只拆相邻年度
            # 自然率取期末期，缺失时退回基期（H-52：跨期近似必须显式标记）
            nat = nat_by.get((city, p1))
            rate_period = "期末期"
            if not nat:
                nat = nat_by.get((city, p0))
                rate_period = "基期（跨期近似）"
            if not nat:
                continue  # 两期自然率均缺失，跳过不编造
            pairs.append((city, p0, p1, periods[p0], periods[p1], nat, rate_period))
    return pairs


def split(city, p0, p1, r0, r1, nat, rate_period="期末期"):
    validate(r0, "期初人口")
    validate(r1, "期末人口")
    validate(nat, "自然率")
    v0, v1 = float(r0["value_std"]), float(r1["value_std"])
    rate = float(nat["value_std"])
    total = round(v1 - v0, 2)
    natural = round(rate * v0 / 1000, 2)
    mechanical = round(total - natural, 2)
    return {"city": city, "period": f"{p0}→{p1}",
            "population_change": total, "natural_growth": natural,
            "mechanical_growth_residual": mechanical,
            "natural_rate_per_mille": rate,
            "reading": ("推算机械增长为正（残差，非核实净流入）" if mechanical > 0
                        else "推算机械增长为负（残差，非核实净流出）"),
            "natural_rate_period": rate_period,
            "input_refs": {
                "population_start": _ref(r0), "population_end": _ref(r1),
                "natural_rate": _ref(nat)}}


def _ref(r):
    return {"record_id": r["record_id"], "trust_tier": r["trust_tier"],
            "review_status": r["review_status"],
            "coverage_type": r["coverage_type"], "stat_period": r["stat_period"]}


def build():
    pop = load_records("population-cities.json")
    nat = load_records("population-natural-growth.json")
    return {"schema_version": "1.0", "result_kind": "research_preview",
            "method": "推算机械增长=常住变化-自然率×期初常住/1000（残差，线性近似）",
            "cities": [split(c, p0, p1, r0, r1, n, rp)
                       for c, p0, p1, r0, r1, n, rp in find_pairs(pop, nat)]}


def main():
    out = build()
    target = ROOT / "data/summary/population-growth-split.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    for c in out["cities"]:
        print(c["city"], c["reading"])


if __name__ == "__main__":
    main()
