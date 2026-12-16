"""房价收入比计算（宪法 V1.0.1 C 章）。

单价口径与总价口径不混用（C6）。家庭收入转换必须有同区域同年度的
家庭规模依据（C4），七要素缺一不可；计算必须使用证据数值本身，
独立传入的 household_size 只允许与证据数值完全一致，否则拒绝。

区域匹配纪律：优先使用稳定的行政区代码；任何一方提供行政区代码时
必须双方一致；都无代码时区域名称严格相等——字符串包含关系不构成
匹配（市级数据不得用于区级计算）。

per_capita 模式只保留人均收入原始指标，ratio 恒为 None。
"""
from dataclasses import dataclass
import math

CALIBER_AREAS = (70, 90, 120)  # C3：90 为主口径，70/120 为参考

# 区域名称标准映射：仅在代码一致的前提下，用于消除全称/简称差异。
# 条目必须来自官方区划来源；新增条目须注明出处。
STANDARD_REGION_ALIASES = {
    "成都市": "成都",
}


@dataclass(frozen=True)
class HouseholdEvidence:
    """家庭规模依据（C4）。七要素缺一不可，缺一即拒绝家庭口径。

    area_code：证据的行政区代码（优先匹配键）；未知时 None。
    """
    source: str        # 来源名称（如统计年鉴名）
    source_url: str    # 来源 URL，可回溯
    locator: str       # 原文定位：页码、表号或条目名
    region: str        # 家庭规模统计区域
    year: int          # 家庭规模统计年份
    size_value: float  # 家庭规模数值
    size_unit: str     # 单位，如 "人/户"
    area_code: str | None = None  # 行政区代码（可选，优先匹配键）


@dataclass(frozen=True)
class AffordabilityResult:
    ratio: float | None          # per_capita 模式恒为 None
    income_basis: str            # "per_capita" 或 "household"
    area_sqm: int
    household_size: float | None  # 实际参与计算的数值（证据数值）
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
    if evidence.area_code is not None and not str(evidence.area_code).strip():
        raise ValueError("household evidence area_code must be non-empty when provided (C4)")


def _resolve_region(name):
    return STANDARD_REGION_ALIASES.get(name, name)


def _check_region_match(evidence, region, study_area_code):
    """区域匹配：行政区代码优先，严格一致；代码一致时名称也必须一致
    （或经标准映射确认一致）；无代码时名称严格相等。

    禁止字符串包含匹配——"成都市"不得用于"成都市锦江区"的计算。
    """
    if study_area_code is not None or evidence.area_code is not None:
        if (evidence.area_code is None or study_area_code is None
                or evidence.area_code != study_area_code):
            raise ValueError(
                "证据区域不匹配：行政区代码不一致"
                f"（证据 {evidence.area_code}，研究 {study_area_code}）（C4）")
        if region is not None and _resolve_region(evidence.region) != _resolve_region(region):
            raise ValueError(
                "证据区域不匹配：行政区代码一致但区域名称矛盾"
                f"（证据 {evidence.region}，研究 {region}）（C4）")
        return
    if region is not None and evidence.region != region:
        raise ValueError(
            f"证据区域不匹配：证据来自{evidence.region}，"
            f"研究区域为{region}（C4）")


def housing_price_income_ratio(unit_price_sqm, area_sqm, annual_income_per_capita,
                               income_basis="per_capita",
                               household_size=None, household_evidence=None,
                               region=None, stat_year=None, area_code=None):
    """房价收入比 = 房屋总价 / 年收入。

    income_basis="per_capita"：不生成家庭房价收入比，ratio=None。
    income_basis="household"：家庭规模必须使用证据数值本身；如额外
    传入 household_size，必须与 evidence.size_value 完全一致，否则拒绝。
    region/area_code 提供时执行区域匹配（代码优先，名称严格相等）；
    stat_year 提供时要求证据年份与其一致。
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
    if region is None and area_code is None:
        raise ValueError("household 模式必须提供 region 或 area_code 之一（C4）")
    evidence = household_evidence
    if household_size is not None:
        stated = _positive_finite(household_size, "household_size")
        if stated != evidence.size_value:
            raise ValueError(
                "household_size 与证据数值不一致："
                f"参数 {stated}，证据 {evidence.size_value}（C4）")
    _check_region_match(evidence, region, area_code)
    if stat_year is not None and evidence.year != stat_year:
        raise ValueError(
            f"证据年份不匹配：证据为{evidence.year}年，研究数据年份为{stat_year}年（C4）")
    size = _positive_finite(evidence.size_value, "household evidence size_value")
    household_income = income * size
    return AffordabilityResult(
        ratio=total_price / household_income,
        income_basis="household", area_sqm=area,
        household_size=size, household_evidence=evidence,
        caliber="总价=单价×面积；家庭收入=人均收入×家庭规模"
                f"（{evidence.size_value}{evidence.size_unit}，{evidence.region} "
                f"{evidence.year}，{evidence.source} {evidence.locator}）")
