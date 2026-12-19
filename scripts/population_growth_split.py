"""人口增长拆分：常住变化 = 自然增长 + 推算机械增长（残差，H-31/H-55）。

推算机械增长（残差）= 期末常住 - 期初常住 - 自然增长率×期初常住/1000。
它是推算残差，不等于已核实的净迁入人口（H-55）；自然率按期初人口线性
近似，未含统计修订误差，输出标记 research_preview。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAIRS = [  # (城市, 期初期, 期末期, 期初值万, 期末值万, 自然率‰, 自然率期)
    # H-52：自然率期与区间基期一致（同年年报口径）；若跨期使用须在notes显式标注
    ("北京", "2024", "2025", 2183.2, 2180.0, -0.73, "2025"),
    ("上海", "2024", "2025", 2480.26, 2485.41, -2.3, "2025"),
    ("郑州", "2023", "2024", 1300.8, 1308.6, 2.64, "2023"),
    ("重庆", "2023", "2024", 3191.43, 3190.47, -3.32, "2023"),
    ("深圳", "2023", "2024", 1779.01, 1798.95, 7.3, "2023"),
]


def split(city, p0, p1, v0, v1, natural_rate):
    total = round(v1 - v0, 2)
    natural = round(natural_rate * v0 / 1000, 2)
    mechanical = round(total - natural, 2)
    return {"city": city, "period": f"{p0}→{p1}",
            "population_change": total, "natural_growth": natural,
            "mechanical_growth": mechanical,
            "natural_rate_per_mille": natural_rate,
            "reading": ("推算机械增长为正（残差，非核实净流入）" if mechanical > 0
                        else "推算机械增长为负（残差，非核实净流出）")
                        + f" {abs(mechanical)} 万（自然{'增长' if natural > 0 else '减少'}"
                        + f" {abs(natural)} 万，常住{'增加' if total > 0 else '减少'} {abs(total)} 万）"}


def main():
    out = {"schema_version": "1.0", "result_kind": "research_preview",
           "method": "机械增长=常住变化-自然率×期初常住/1000（线性近似，未含统计修订）",
           "cities": [split(*row[:5], row[5]) for row in PAIRS]}
    target = ROOT / "data/summary/population-growth-split.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    for c in out["cities"]:
        print(c["city"], c["reading"])


if __name__ == "__main__":
    main()
