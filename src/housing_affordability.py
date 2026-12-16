"""房价收入比计算（宪法 V1.0.1 C 章）。

单价口径与总价口径不混用（C6）。家庭收入转换必须有同区域同年度的
家庭规模依据（C4），且依据必须能定位到家庭规模数值的原文位置——
来源名称、URL、原文定位、区域、年份、数值、单位七要素缺一不可；
仅凭非空来源名称不构成有效证据。

per_capita 模式只保留人均收入原始指标，不生成家庭房价收入比，
ratio 恒为 None，正式城市房价收入比不得混入人均口径结果。
"""
from dataclasses import dataclass
import math

CALIBER_AREAS = (70, 90, 120)  # C3：90 为主口径，70/120 为参考


@dataclass(frozen=True)
class HouseholdEvidence:
    """家庭规模依据（C4）。七要素缺一不可，缺一即拒绝家庭口径。"""
    source: str        # 来源名称（如统计年鉴名）
    source_url: str    # 来源 URL，可回溯
    locator: str       # 原文定位：页码、表号或条目名
    region: str        # 家庭规模统计区域
    year: int          # 家庭规模统计年份
    size_value: float  # 家庭规模数值
    size_unit: str     # 单位，如 "人/户"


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
    """七要素校验 + 数值合法性；任何一项缺失或无效即拒绝（C4）。"""
    if not isinstance(evidence, HouseholdEvidence):
        raise ValueError("household evidence must be a HouseholdEvidence object (C4)")
    for field_name in ("source", "source_url", "locator", "region"):
        value = getattr(evidence, field_name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"household evidence requires non-empty {field_name} (C4)")
    if (isinstance(evidence.year, bool) or not isinstance(evidence.year, int)
            or not 1949 <= evidence.year <= 2100):
        raise ValueError("household evidence requires a plausible year (C4)")
    if (isinstance(evidence.size_value, bool)
            or not isinstance(evidence.size_value, (int, float))
            or not math.isfinite(evidence.size_value) or evidence.size_value <= 0):
        raise ValueError("household evidence requires a plausible size_value (C4)")
    if not isinstance(evidence.size_unit, str) or not evidence.size_unit.strip():
        raise ValueError("household evidence requires a size_unit (C4)")


def housing_price_income_ratio(unit_price_sqm, area_sqm, annual_income_per_capita,
                               income_basis="per_capita",
                               household_size=None, household_evidence=None,
                               region=None, stat_year=None):
    """房价收入比 = 房屋总价 / 年收入。

    income_basis="per_capita"：不生成家庭房价收入比，ratio=None，
    结果仅保留人均口径原始指标。
    income_basis="household"：依据 household_evidence 将人均收入转换为
    家庭收入后计算。region/stat_year 提供研究区域与数据年份时，执行
    证据区域与年份匹配校验：不匹配直接报错，不静默降级。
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
    evidence = household_evidence
    if region is not None and evidence_region_mismatch(evidence.region, region):
        raise ValueError(
            f"证据区域不匹配：证据来自{evidence.region}，研究区域为{region}（C4）")
    if stat_year is not None and evidence.year != stat_year:
        raise ValueError(
            f"证据年份不匹配：证据为{evidence.year}年，研究数据年份为{stat_year}年（C4）")
    size = _positive_finite(household_size, "household_size")
    household_income = income * size
    return AffordabilityResult(
        ratio=total_price / household_income,
        income_basis="household", area_sqm=area,
        household_size=size, household_evidence=evidence,
        caliber="总价=单价×面积；家庭收入=人均收入×家庭规模"
                f"（{evidence.size_value}{evidence.size_unit}，{evidence.region} "
                f"{evidence.year}，{evidence.source} {evidence.locator}）")


def evidence_region_mismatch(evidence_region, study_region):
    """区域匹配：完全一致，或一方包含另一方（如"成都"与"成都市"）。"""
    a, b = evidence_region.strip(), study_region.strip()
    return a != b and a not in b and b not in a
