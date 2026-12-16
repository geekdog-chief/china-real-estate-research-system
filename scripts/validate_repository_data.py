"""Validate versioned research data files in the repository."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.admin_area_reference import load_dataset
from src.nbs_price_index import observations_from_release_file


def validate_repository(root: Path) -> list[str]:
    """Return validation errors without modifying repository data."""
    errors = []
    index_files = sorted((root / "data" / "auxiliary").glob("nbs-resale-price-index-*.json"))
    if not index_files:
        errors.append("no NBS resale price index release files found")

    seen_months = set()
    for path in index_files:
        try:
            observations = observations_from_release_file(path)
            months = {row.reference_month for row in observations}
            if len(months) != 1:
                errors.append(f"{path}: observations do not share one reference month")
                continue
            month = next(iter(months))
            expected_name = f"nbs-resale-price-index-{month}.json"
            if path.name != expected_name:
                errors.append(f"{path}: filename does not match reference month {month}")
            if month in seen_months:
                errors.append(f"{path}: duplicate reference month {month}")
            seen_months.add(month)
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
            errors.append(f"{path}: {error}")

    if seen_months:
        month_numbers = {month: int(month[:4]) * 12 + int(month[5:]) - 1
                         for month in seen_months}
        first, last = min(month_numbers.values()), max(month_numbers.values())
        expected_numbers = set(range(first, last + 1))
        missing_numbers = expected_numbers - set(month_numbers.values())
        if missing_numbers:
            missing_months = [f"{number // 12:04d}-{number % 12 + 1:02d}"
                              for number in sorted(missing_numbers)]
            errors.append("missing NBS reference month(s): " + ", ".join(missing_months))

    schema_path = root / "data" / "reference" / "administrative-areas.schema.json"
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
        if not isinstance(schema, dict) or schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            errors.append(f"{schema_path}: invalid or unsupported JSON Schema document")
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        errors.append(f"{schema_path}: {error}")

    for path in sorted((root / "data" / "reference").glob("administrative-areas*.json")):
        if path == schema_path:
            continue
        try:
            load_dataset(path)
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
            errors.append(f"{path}: {error}")
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate repository research data and provenance metadata.")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (defaults to this checkout)")
    args = parser.parse_args(argv)
    errors = validate_repository(args.root.resolve())
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    index_count = len(list((args.root / "data" / "auxiliary").glob("nbs-resale-price-index-*.json")))
    area_count = len([path for path in (args.root / "data" / "reference").glob("administrative-areas*.json")
                      if path.name != "administrative-areas.schema.json"])
    print(f"Validated {index_count} NBS monthly release(s), administrative-area schema, and {area_count} area dataset(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
