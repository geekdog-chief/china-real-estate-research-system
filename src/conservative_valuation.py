"""保守估值计算（宪法 V1.0.1 A 章）。

A2 租金口径：
    年化租金单价 = 月租金单价 × 12
    保守估值单价 = 年化租金单价 / 目标毛租金回报率
    标准住宅总估值 = 保守估值单价 × 标准住宅面积

参数状态纪律：PENDING 不生成数值；RESEARCHED 只生成研究预览
（result_kind="research_preview"，不得进入正式结果）；APPROVED 生成正式结果。
"""
from dataclasses import dataclass
import math

PARAM_STATUS = ("PENDING", "RESEARCHED", "APPROVED")


@dataclass(frozen=True)
class ValuationEstimate:
    value: float | None          # PENDING 时为 None
    status: str                  # PENDING / RESEARCHED / APPROVED
    result_kind: str           # "none" / "research_preview" / "formal"
    caliber: str                 # 口径说明，随结果展示，不得省略


def _finite_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be numeric")
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return float(value)


def _rate(value, label):
    rate = _finite_number(value, label)
    if not 0 < rate < 1:
        raise ValueError(f"{label} must be a rate between 0 and 1 (exclusive)")
    return rate


def _estimate(value, status, caliber):
    if status not in PARAM_STATUS:
        raise ValueError(f"unknown param status: {status}")
    if status == "PENDING":
        return ValuationEstimate(value=None, status=status,
                                 result_kind="none", caliber=caliber)
    kind = "formal" if status == "APPROVED" else "research_preview"
    return ValuationEstimate(value=value, status=status,
                             result_kind=kind, caliber=caliber)


def annual_rent_unit_price(monthly_rent_unit_price):
    """年化租金单价 = 月租金单价 × 12（A2）。租金必须为正有限数。"""
    monthly = _finite_number(monthly_rent_unit_price, "monthly_rent_unit_price")
    if monthly <= 0:
        raise ValueError("monthly_rent_unit_price must be positive")
    return monthly * 12


def conservative_unit_price(monthly_rent_unit_price, target_gross_yield, status,
                            caliber_note=""):
    """保守估值单价 = 年化租金单价 / 目标毛租金回报率（A2）。

    输入为月租金单价与目标毛租金回报率；成交价格不得传入本函数
    （成交价不是租金，二者混用是 A2 明确禁止的口径错误）。
    """
    _rate(target_gross_yield, "target_gross_yield")
    annual = annual_rent_unit_price(monthly_rent_unit_price)  # 输入校验先行
    caliber = caliber_note or "保守估值单价=月租金单价×12/目标毛租金回报率"
    if status == "PENDING":
        return _estimate(None, status, caliber)
    return _estimate(annual / target_gross_yield, status, caliber)


def standard_total_value(conservative_unit_price_value, standard_area_sqm, status,
                         caliber_note=""):
    """标准住宅总估值 = 保守估值单价 × 标准住宅面积（A2）。"""
    unit_price = _finite_number(conservative_unit_price_value,
                                "conservative_unit_price_value")
    area = _finite_number(standard_area_sqm, "standard_area_sqm")
    if unit_price <= 0 or area <= 0:
        raise ValueError("conservative_unit_price_value and standard_area_sqm must be positive")
    caliber = caliber_note or "标准住宅总估值=保守估值单价×标准住宅面积"
    if status == "PENDING":
        return _estimate(None, status, caliber)
    return _estimate(unit_price * area, status, caliber)


def gross_capitalization_value(annual_achievable_rent, target_gross_yield, status,
                               caliber_note=""):
    """租金资本化总估值 = 年度可实现市场租金 / 目标毛租金收益率。"""
    _rate(target_gross_yield, "target_gross_yield")
    rent = _finite_number(annual_achievable_rent, "annual_achievable_rent")
    if rent <= 0:
        raise ValueError("annual_achievable_rent must be positive")
    caliber = caliber_note or "租金资本化总估值=年度可实现市场租金/目标毛租金收益率"
    if status == "PENDING":
        return _estimate(None, status, caliber)
    return _estimate(rent / target_gross_yield, status, caliber)


def net_rental_yield(gross_yield, vacancy_rate, property_fee_ratio,
                     maintenance_ratio, capex_ratio, status, caliber_note=""):
    """净租金收益率 = 毛收益率 - 空置 - 物业费 - 维修 - 长期资本开支（3.2）。

    毛收益率必须大于零；四项成本比例允许为零；所有输入拒绝负数、
    NaN 和 Infinity；净收益率可以为负数，不得自动截断。
    """
    gross = _rate(gross_yield, "gross_yield")
    costs = []
    for value, label in ((vacancy_rate, "vacancy_rate"),
                         (property_fee_ratio, "property_fee_ratio"),
                         (maintenance_ratio, "maintenance_ratio"),
                         (capex_ratio, "capex_ratio")):
        number = _finite_number(value, label)
        if number < 0 or number >= 1:
            raise ValueError(f"{label} must be a rate between 0 and 1 (zero allowed)")
        costs.append(number)
    value = gross - sum(costs)  # 输入校验先行，净收益率可为负
    caliber = caliber_note or "净租金收益率=毛收益率-空置-物业费-维修-长期资本开支"
    if status == "PENDING":
        return _estimate(None, status, caliber)
    return _estimate(value, status, caliber)
