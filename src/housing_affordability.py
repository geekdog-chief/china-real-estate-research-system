"""房价收入比计算（宪法 V1.0.1 C 章）。

单价口径与总价口径不混用（C6）。家庭收入转换必须有同区域同年度的
家庭规模依据（C4）；依据以结构化 HouseholdEvidence 记录，来源、区域、
年份三者缺一不可——仅凭非空字符串不构成有效依据。

per_capita 模式只保留人均收入原始指标，不生成家庭房价收入比，
ratio 恒为 None，正式城市房价收入比不得混入人均口径结果。
"""
from dataclasses import dataclass
import math

CALIBER_AREAS = (70, 90, 120)  # C3：90 为主口径，70/120 为参考


@dataclass(frozen=True)
class HouseholdEvidence:
    """家庭规模依据：来源、区域、年份三者缺一不可（C4）。"""
    source: str
    region: str
    year: int


@dataclass(frozen=True)
class AffordabilityResult:
    ratio: float | None          # per_capita 模式恒为 None
    income_basis: str            # "per_capita" 或 "household"
    area_sqm: int
    household_size: float | None
    household_evidence: HouseholdEvidence | None
    caliber: str


def _positive_finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a positive number")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be a positive finite number")
    return float(value)


def _check_evidence(evidence):
    if not isinstance(evidence, HouseholdEvidence):
        raise ValueError("household evidence must be a HouseholdEvidence object (C4)")
    if (not isinstance(evidence.source, str) or not evidence.source.strip()
            or not isinstance(evidence.region, str) or not evidence.region.strip()):
        raise ValueError("household evidence requires non-empty source and region (C4)")
    if (isinstance(evidence.year, bool) or not isinstance(evidence.year, int)
            or not 1949 <= evidence.year <= 2100):
        raise ValueError("household evidence requires a plausible year (C4)")


def housing_price_income_ratio(unit_price_sqm, area_sqm, annual_income_per_capita,
                               income_basis="per_capita",
                               household_size=None, household_evidence=None):
    """房价收入比 = 房屋总价 / 年收入。

    income_basis="per_capita"：不生成家庭房价收入比，ratio=None，
    结果仅保留人均口径原始指标。
    income_basis="household"：依据 household_evidence 将人均收入转换为
    家庭收入后计算；依据缺失或结构不完整直接报错，不静默降级。
    """
    price = _positive_finite(unit_price_sqm, "unit_price_sqm")
    area = _positive_finite(area_sqm, "area_sqm")
    income = _positive_finite(annual_income_per_capita, "annual_income_per_capita")
    total_price = price * area

    if income_basis == "per_capita":
        return AffordabilityResult(
            ratio=None,
            income_basis="per_capita", area_sqm=area,
            household_size=None, household_evidence=None,
            caliber="人均口径：只保留人均收入原始指标，不生成家庭房价收入比（C4）")
    if income_basis != "household":
        raise ValueError(f"unknown income_basis: {income_basis}")

    _check_evidence(household_evidence)
    size = _positive_finite(household_size, "household_size")
    household_income = income * size
    return AffordabilityResult(
        ratio=total_price / household_income,
        income_basis="household", area_sqm=area,
        household_size=size, household_evidence=household_evidence,
        caliber="总价=单价×面积；家庭收入=人均收入×家庭规模"
                f"（{household_evidence.region} {household_evidence.year}，"
                f"{household_evidence.source}）")
