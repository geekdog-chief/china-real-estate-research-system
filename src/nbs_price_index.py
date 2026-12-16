"""Parsing and validation for NBS 70-city resale price index observations.

This is an auxiliary index adapter. It does not produce transaction prices.
"""

from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


FOCUS_CITIES = frozenset({"北京", "上海", "广州", "深圳", "成都", "重庆",
                          "郑州", "青岛", "厦门", "温州"})
MONTHLY_UNIT = "previous_period=100"
YEARLY_UNIT = "previous_year_same_month=100"
YEAR_TO_DATE_UNIT = "previous_year_same_period=100"


def _is_official_nbs_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == "https"
                and parsed.hostname == "www.stats.gov.cn"
                and parsed.username is None
                and parsed.password is None
                and parsed.port in (None, 443))
    except ValueError:
        return False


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
        if not isinstance(self.city, str) or not self.city.strip():
            raise ValueError("city must be a non-empty string")
        if (not isinstance(self.reference_month, str)
                or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", self.reference_month)):
            raise ValueError("reference_month must use YYYY-MM")
        year, month = (int(part) for part in self.reference_month.split("-"))
        if not 1 <= month <= 12 or year < 1949:
            raise ValueError("reference_month must contain a valid month and year")
        if not isinstance(self.published_on, date):
            raise ValueError("published_on must be a date")
        if not _is_official_nbs_url(self.source_url):
            raise ValueError("source_url must be an official NBS HTTPS page")
        if (self.metric != "existing_residential_sale_price_index"
                or self.unit != MONTHLY_UNIT
                or self.series_type != "auxiliary_official_price_index"):
            raise ValueError("metric, unit, and series_type must identify the auxiliary NBS resale index")
        values = (self.month_on_month_index, self.year_on_year_index)
        if self.year_to_date_index is not None:
            values += (self.year_to_date_index,)
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
            raise ValueError("index values must be numeric")
        if not all(0 < value < 200 for value in values):
            raise ValueError("index values must be positive and within a plausible range")


def observation_from_release(city: str, reference_month: str, published_on: date,
                             month_on_month_index: float, year_on_year_index: float,
                             year_to_date_index: float | None, source_url: str) -> NbsResalePriceIndex:
    """Create a typed observation from the NBS release's second table."""
    raw_values = (month_on_month_index, year_on_year_index)
    if year_to_date_index is not None:
        raw_values += (year_to_date_index,)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in raw_values):
        raise ValueError("index values must be numeric")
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


def observations_from_release_file(path: str | Path) -> list[NbsResalePriceIndex]:
    """Load and validate one manually transcribed NBS monthly release JSON.

    Supports the dataset-level metadata used by earlier records and the
    observation-level month/date metadata used by later records.
    """
    with Path(path).open(encoding="utf-8-sig") as stream:
        payload = json.load(stream)
    if not isinstance(payload, dict):
        raise ValueError("release must be a JSON object")
    if payload.get("metric") != "existing_residential_sale_price_index":
        raise ValueError("release metric is not the existing-residential price index")
    if payload.get("series_type") != "auxiliary_official_price_index":
        raise ValueError("release must remain an auxiliary official index")
    if not isinstance(payload.get("source"), dict):
        raise ValueError("release source metadata is required")
    source = payload["source"]
    source_url = source.get("url")
    if not _is_official_nbs_url(source_url):
        raise ValueError("source must be an official NBS HTTPS page")
    if not isinstance(source.get("table"), str) or "表2" not in source["table"] or "二手住宅销售价格指数" not in source["table"]:
        raise ValueError("source must identify the NBS resale-index table 2")
    if source.get("transcription") != "manual":
        raise ValueError("release transcription status must be explicit as manual")

    units = payload.get("unit")
    if units == MONTHLY_UNIT:
        pass
    elif isinstance(units, dict):
        if units.get("month_on_month") != MONTHLY_UNIT or units.get("year_on_year") != YEARLY_UNIT:
            raise ValueError("release index units are missing or unsupported")
        if "year_to_date" in units and units["year_to_date"] != YEAR_TO_DATE_UNIT:
            raise ValueError("release year-to-date unit is unsupported")
    else:
        raise ValueError("release unit metadata is missing or unsupported")
    if not isinstance(payload.get("coverage_note"), str) or not payload["coverage_note"].strip():
        raise ValueError("release coverage note is required")
    if not (payload.get("base_period_note") or payload.get("index_base_note")):
        raise ValueError("release base-period note is required")

    rows = payload.get("observations")
    if not isinstance(rows, list) or len(rows) != len(FOCUS_CITIES):
        raise ValueError("release must contain exactly ten focus-city observations")
    cities = [row.get("city") for row in rows if isinstance(row, dict)]
    if len(cities) != len(rows) or set(cities) != FOCUS_CITIES or len(set(cities)) != len(cities):
        raise ValueError("release city coverage must match the ten focus cities exactly")

    output = []
    for row in rows:
        month = row.get("reference_month", payload.get("reference_month"))
        published = row.get("published_on", payload.get("published_on", source.get("published_on")))
        if payload.get("reference_month") and row.get("reference_month") not in (None, payload["reference_month"]):
            raise ValueError("observation reference_month conflicts with release metadata")
        if payload.get("published_on") and row.get("published_on") not in (None, payload["published_on"]):
            raise ValueError("observation published_on conflicts with release metadata")
        try:
            published_date = date.fromisoformat(published)
        except (TypeError, ValueError):
            raise ValueError("published_on must use YYYY-MM-DD") from None
        if len(published) != 10:
            raise ValueError("published_on must use YYYY-MM-DD")
        try:
            output.append(observation_from_release(
                city=row["city"],
                reference_month=month,
                published_on=published_date,
                month_on_month_index=row.get("month_on_month_index"),
                year_on_year_index=row.get("year_on_year_index"),
                year_to_date_index=row.get("year_to_date_index"),
                source_url=source_url,
            ))
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"invalid index observation for {row['city']}: {error}") from None
    return output
