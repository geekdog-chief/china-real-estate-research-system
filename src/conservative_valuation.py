"""保守估值计算（宪法 V1.0.1 A 章）。

租金资本化方法。参数状态遵循 A2：PENDING 的参数不生成正式估值，
只返回 None，由前端展示"待研究"。
"""
from dataclasses import dataclass

PARAM_STATUS = ("PENDING", "RESEARCHED", "APPROVED")


@dataclass(frozen=True)
class ValuationEstimate:
    value: float | None          # None 表示参数 PENDING，不生成正式估值
    status: str                  # PENDING / RESEARCHED / APPROVED
    caliber: str                 # 口径说明，随结果展示，不得省略


def _check_rate(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be numeric")
    if not 0 < value < 1:
        raise ValueError(f"{label} must be a rate between 0 and 1")


def gross_capitalization_value(annual_achievable_rent, target_gross_yield, status,
                               caliber_note=""):
    """保守估值 = 年度可实现市场租金 / 目标毛租金收益率（宪法 3.1 A1）。

    分母为零或负数直接报错；缺失租金不得传入 0（由调用方按 8.5 标 NULL）。
    status 为 PENDING 时返回 value=None，符合 A2。
    """
    _check_rate(target_gross_yield, "target_gross_yield")
    if status not in PARAM_STATUS:
        raise ValueError(f"unknown param status: {status}")
    caliber = caliber_note or "保守估值=年度可实现市场租金/目标毛租金收益率"
    if status == "PENDING":
        return ValuationEstimate(value=None, status=status, caliber=caliber)
    if isinstance(annual_achievable_rent, bool) or not isinstance(annual_achievable_rent, (int, float)):
        raise ValueError("annual_achievable_rent must be numeric")
    if annual_achievable_rent <= 0:
        raise ValueError("annual_achievable_rent must be positive")
    return ValuationEstimate(value=annual_achievable_rent / target_gross_yield,
                             status=status, caliber=caliber)


def conservative_unit_price(comparable_sample_price, target_gross_yield, status,
                              caliber_note=""):
    """A1：保守估值单价 = 可比住宅样本平均单价 / 目标毛租金回报率。

    样本分组要求（类型/面积段/房龄段）由调用方的数据层保证，本函数
    只负责计算与参数状态纪律。
    """
    _check_rate(target_gross_yield, "target_gross_yield")
    if status not in PARAM_STATUS:
        raise ValueError(f"unknown param status: {status}")
    caliber = caliber_note or "保守估值单价=可比住宅样本平均单价/目标毛租金回报率"
    if status == "PENDING":
        return ValuationEstimate(value=None, status=status, caliber=caliber)
    if isinstance(comparable_sample_price, bool) or not isinstance(comparable_sample_price, (int, float)):
        raise ValueError("comparable_sample_price must be numeric")
    if comparable_sample_price <= 0:
        raise ValueError("comparable_sample_price must be positive")
    return ValuationEstimate(value=comparable_sample_price / target_gross_yield,
                             status=status, caliber=caliber)


def net_rental_yield(gross_yield, vacancy_rate, property_fee_ratio,
                     maintenance_ratio, capex_ratio, status, caliber_note=""):
    """净租金收益率 = 毛收益率 - 空置 - 物业费 - 维修 - 长期资本开支（3.2）。

    任一输入缺失时由调用方标 NULL，不得按零处理（8.5）。
    """
    _check_rate(gross_yield, "gross_yield")
    for value, label in ((vacancy_rate, "vacancy_rate"),
                         (property_fee_ratio, "property_fee_ratio"),
                         (maintenance_ratio, "maintenance_ratio"),
                         (capex_ratio, "capex_ratio")):
        _check_rate(value, label)
    if status not in PARAM_STATUS:
        raise ValueError(f"unknown param status: {status}")
    caliber = caliber_note or "净租金收益率=毛收益率-空置-物业费-维修-长期资本开支"
    if status == "PENDING":
        return ValuationEstimate(value=None, status=status, caliber=caliber)
    value = gross_yield - vacancy_rate - property_fee_ratio - maintenance_ratio - capex_ratio
    return ValuationEstimate(value=value, status=status, caliber=caliber)
