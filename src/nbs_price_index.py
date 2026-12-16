"""Parsing and validation for NBS 70-city resale price index observations.

This is an auxiliary index adapter. It does not produce transaction prices.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class NbsResalePriceIndex:
    city: str
    reference_month: str
    published_on: date
    month_on_month_index: float
    year_on_year_index: float
    year_to_date_index: float | None
    source_url: str
    metric: str = "existing_residential_sale_price_index"
    unit: str = "previous_period=100"
    series_type: str = "auxiliary_official_price_index"

    def __post_init__(self):
        if not self.city.strip():
            raise ValueError("city must not be empty")
        if len(self.reference_month) != 7 or self.reference_month[4] != "-":
            raise ValueError("reference_month must use YYYY-MM")
        try:
            year, month = (int(part) for part in self.reference_month.split("-"))
        except (TypeError, ValueError):
            raise ValueError("reference_month must use YYYY-MM") from None
        if not 1 <= month <= 12 or year < 1949:
            raise ValueError("reference_month must contain a valid month and year")
        if not self.source_url.startswith("https://www.stats.gov.cn/"):
            raise ValueError("source_url must be an official NBS HTTPS page")
        values = (self.month_on_month_index, self.year_on_year_index)
        if self.year_to_date_index is not None:
            values += (self.year_to_date_index,)
        if not all(0 < value < 200 for value in values):
            raise ValueError("index values must be positive and within a plausible range")


def observation_from_release(city: str, reference_month: str, published_on: date,
                             month_on_month_index: float, year_on_year_index: float,
                             year_to_date_index: float | None, source_url: str) -> NbsResalePriceIndex:
    """Create a typed observation from the NBS release's second table."""
    return NbsResalePriceIndex(
        city=city,
        reference_month=reference_month,
        published_on=published_on,
        month_on_month_index=float(month_on_month_index),
        year_on_year_index=float(year_on_year_index),
        year_to_date_index=(
            float(year_to_date_index) if year_to_date_index is not None else None
        ),
        source_url=source_url,
    )
