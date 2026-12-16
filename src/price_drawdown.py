"""房价跌幅与回撤计算（宪法 V1.0.1 D 章）。

样本均价序列与同质化序列由调用方分开传入，本模块不混合（D1）。
缺失期不填补，只按输入点计算（F4）；覆盖缺口在结果中显式标注。
输入校验：价格为严格正的有限数；统计期为 YYYY-MM 且严格升序、
不允许重复；不自动排序，输入错误直接报错。
"""
from dataclasses import dataclass
import math
import re

MONTH_PATTERN = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


@dataclass(frozen=True)
class DrawdownResult:
    series_start: str | None
    series_end: str | None
    point_count: int
    history_peak_value: float | None
    history_peak_period: str | None
    current_value: float | None
    current_drawdown_pct: float | None      # 当前值低于历史峰值的百分比
    max_drawdown_pct: float | None          # 历史最大峰谷跌幅（百分比）
    max_drawdown_peak_period: str | None
    max_drawdown_trough_period: str | None
    missing_periods_not_filled: bool        # 恒为 True：缺失期从未填补


def _clean_points(points):
    if not isinstance(points, list) or not points:
        raise ValueError("points must be a non-empty list")
    clean = []
    for item in points:
        try:
            period, value = item
        except (TypeError, ValueError):
            raise ValueError("each point must be a (period, value) pair") from None
        if not isinstance(period, str) or not MONTH_PATTERN.fullmatch(period):
            raise ValueError(f"period must use YYYY-MM: {period!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"value must be numeric: {value!r}")
        if not math.isfinite(value):
            raise ValueError(f"value must be finite: {value!r}")
        if value <= 0:
            raise ValueError(f"value must be strictly positive: {value!r}")
        clean.append((period, float(value)))
    for index in range(1, len(clean)):
        if clean[index][0] <= clean[index - 1][0]:
            raise ValueError(
                "periods must be strictly increasing without duplicates: "
                f"{clean[index - 1][0]} then {clean[index][0]}")
    return clean


def drawdown_metrics(points):
    """points: 按时间严格升序的 (period, value) 序列，允许缺月。

    当前跌幅 = (历史峰值 - 当前值) / 历史峰值 × 100（当前值创新高时为 0）。
    最大回撤 = max((峰值 - 后续谷值) / 峰值 × 100)，峰值取回撤开始前的历史峰值。
    """
    clean = _clean_points(points)

    peak_value = clean[0][1]
    peak_period = clean[0][0]
    max_dd = 0.0
    max_dd_peak_period = clean[0][0]
    max_dd_trough_period = clean[0][0]

    for period, value in clean[1:]:
        if value < peak_value:
            dd = (peak_value - value) / peak_value * 100
            if dd > max_dd:
                max_dd = dd
                max_dd_peak_period = peak_period
                max_dd_trough_period = period
        else:
            peak_value = value
            peak_period = period

    current_value = clean[-1][1]
    current_dd = 0.0 if current_value >= peak_value else (peak_value - current_value) / peak_value * 100

    return DrawdownResult(
        series_start=clean[0][0],
        series_end=clean[-1][0],
        point_count=len(clean),
        history_peak_value=peak_value,
        history_peak_period=peak_period,
        current_value=current_value,
        current_drawdown_pct=current_dd,
        max_drawdown_pct=max_dd,
        max_drawdown_peak_period=max_dd_peak_period,
        max_drawdown_trough_period=max_dd_trough_period,
        missing_periods_not_filled=True,
    )
