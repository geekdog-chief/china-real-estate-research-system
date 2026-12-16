"""房价收入比计算（宪法 V1.0.1 C 章）。

单价口径与总价口径不混用（C6）；家庭收入转换必须有同区域同年度的
家庭规模依据，否则返回 None 只展示人均口径（C4）。
"""
from dataclasses import dataclass

CALIBER_AREAS = (70, 90, 120)  # C3：90 为主口径，70/120 为参考


@dataclass(frozen=True)
class AffordabilityResult:
    ratio: float | None
    income_basis: str            # "per_capita" 或 "household"
    area_sqm: int
    household_size: float | None
    household_size_source: str | None
    caliber: str


def _check_positive_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError(f"{label} must be a positive number")


def housing_price_income_ratio(unit_price_sqm, area_sqm, annual_income,
                               income_basis="per_capita",
                               household_size=None, household_size_source=None):
    """房价收入比 = 房屋总价 / 年收入。

    income_basis="household" 时，household_size 与 household_size_source
    必须同时提供，否则按 C4 拒绝家庭口径（返回 ratio=None 的人均可比结果
    由调用方决定展示策略，本函数直接报错要求调用方明确选择）。
    """
    _check_positive_number(unit_price_sqm, "unit_price_sqm")
    _check_positive_number(area_sqm, "area_sqm")
    _check_positive_number(annual_income, "annual_income")
    total_price = unit_price_sqm * area_sqm
    if income_basis == "household":
        if household_size is None or not household_size_source:
            raise ValueError(
                "household income conversion requires household_size and "
                "household_size_source from the same region and year (C4)")
        _check_positive_number(household_size, "household_size")
        household_income = annual_income * household_size
        return AffordabilityResult(
            ratio=total_price / household_income,
            income_basis="household", area_sqm=area_sqm,
            household_size=household_size,
            household_size_source=household_size_source,
            caliber="总价=单价×面积；家庭收入=人均收入×有依据的家庭规模")
    if income_basis != "per_capita":
        raise ValueError(f"unknown income_basis: {income_basis}")
    return AffordabilityResult(
        ratio=total_price / annual_income,
        income_basis="per_capita", area_sqm=area_sqm,
        household_size=None, household_size_source=None,
        caliber="总价=单价×面积；人均口径")
