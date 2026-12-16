"""Validation for the versioned administrative-area reference format."""
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

SCHEMA_VERSION = "1.0.0"
KINDS = {"statutory_area", "functional_area"}
LEVELS = {"province", "prefecture", "county", "township", "functional"}
FIELD_CONTRACTS = {
    "dataset": (
        frozenset({"schema_version", "dataset_kind", "as_of_date", "sources", "areas", "source_mappings"}),
        ("schema_version", "dataset_kind", "as_of_date", "sources", "areas", "source_mappings"),
    ),
    "source": (
        frozenset({"source_id", "authority", "url", "published_on", "retrieved_on", "version", "notes"}),
        ("source_id", "authority", "url", "retrieved_on", "version"),
    ),
    "area": (
        frozenset({"area_id", "kind", "level", "valid_from", "valid_to", "names", "parents",
                   "administrative_codes", "source_ids", "notes"}),
        ("area_id", "kind", "level", "valid_from", "valid_to", "names", "parents",
         "administrative_codes", "source_ids"),
    ),
    "name_version": (
        frozenset({"name", "valid_from", "valid_to", "source_ids"}),
        ("name", "valid_from", "valid_to", "source_ids"),
    ),
    "parent_version": (
        frozenset({"parent_area_id", "valid_from", "valid_to", "source_ids"}),
        ("parent_area_id", "valid_from", "valid_to", "source_ids"),
    ),
    "code_version": (
        frozenset({"code", "valid_from", "valid_to", "source_id"}),
        ("code", "valid_from", "valid_to", "source_id"),
    ),
    "source_mapping": (
        frozenset({"source_id", "source_area_code", "area_id", "valid_from", "valid_to", "label", "notes"}),
        ("source_id", "source_area_code", "area_id", "valid_from", "valid_to", "label"),
    ),
}


def _date(value, field, nullable=False):
    if value is None and nullable:
        return
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO date" + (" or null" if nullable else ""))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{field} must use YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{field} must be an ISO date") from None


def _required_fields(row, fields, label):
    if not isinstance(row, dict):
        raise ValueError(f"{label} must be an object")
    missing = [field for field in fields if field not in row]
    if missing:
        raise ValueError(f"{label} is missing required fields: {', '.join(missing)}")


def _reject_unknown_fields(row, fields, label):
    unknown = sorted(set(row) - set(fields))
    if unknown:
        raise ValueError(f"{label} contains unknown field(s): {', '.join(unknown)}")


def _valid_period(row, label):
    if not isinstance(row, dict):
        raise ValueError(f"{label} must be an object")
    start, end = row.get("valid_from"), row.get("valid_to")
    _date(start, f"{label}.valid_from", nullable=True)
    _date(end, f"{label}.valid_to", nullable=True)
    if start and end and start > end:
        raise ValueError(f"{label} valid_from must not be after valid_to")


def _periods_overlap(left, right):
    left_start = date.fromisoformat(left["valid_from"]) if left["valid_from"] else date.min
    left_end = date.fromisoformat(left["valid_to"]) if left["valid_to"] else date.max
    right_start = date.fromisoformat(right["valid_from"]) if right["valid_from"] else date.min
    right_end = date.fromisoformat(right["valid_to"]) if right["valid_to"] else date.max
    return left_start <= right_end and right_start <= left_end


def _source_refs(value, label, source_by_id):
    if (not isinstance(value, list) or not value
            or any(not isinstance(ref, str) or not ref for ref in value)
            or len(set(value)) != len(value)):
        raise ValueError(f"{label} must be a non-empty unique array")
    if any(ref not in source_by_id for ref in value):
        raise ValueError(f"{label} references an unknown source")


def validate_dataset(dataset):
    """Validate core invariants without third-party runtime dependencies."""
    if not isinstance(dataset, dict):
        raise ValueError("dataset must be an object")
    _reject_unknown_fields(dataset, FIELD_CONTRACTS["dataset"][0], "dataset")
    if dataset.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported schema_version")
    if dataset.get("dataset_kind") != "administrative_area_reference":
        raise ValueError("dataset_kind must be administrative_area_reference")
    _date(dataset.get("as_of_date"), "as_of_date")
    sources = dataset.get("sources")
    areas = dataset.get("areas")
    mappings = dataset.get("source_mappings")
    if not all(isinstance(value, list) for value in (sources, areas, mappings)):
        raise ValueError("sources, areas, and source_mappings must be arrays")

    source_by_id = {}
    for index, source in enumerate(sources):
        label = f"sources[{index}]"
        _required_fields(source, FIELD_CONTRACTS["source"][1], label)
        _reject_unknown_fields(source, FIELD_CONTRACTS["source"][0], label)
        source_id = source.get("source_id")
        if not isinstance(source_id, str) or not source_id:
            raise ValueError(f"{label}.source_id is required")
        if source_id in source_by_id:
            raise ValueError(f"duplicate source_id: {source_id}")
        if not isinstance(source.get("authority"), str) or not source["authority"].strip():
            raise ValueError(f"{label}.authority is required")
        url = source.get("url")
        if not isinstance(url, str) or any(character.isspace() for character in url):
            raise ValueError(f"{label}.url must use HTTPS")
        try:
            parsed_url = urlsplit(url)
            if (parsed_url.scheme != "https" or not parsed_url.hostname
                    or parsed_url.username is not None or parsed_url.password is not None):
                raise ValueError(f"{label}.url must use HTTPS")
            parsed_url.port
        except ValueError:
            raise ValueError(f"{label}.url must use HTTPS") from None
        _date(source.get("published_on"), f"{label}.published_on", nullable=True)
        _date(source.get("retrieved_on"), f"{label}.retrieved_on")
        if not isinstance(source.get("version"), str) or not source["version"].strip():
            raise ValueError(f"{label}.version is required")
        if "notes" in source and not isinstance(source["notes"], str):
            raise ValueError(f"{label}.notes must be a string")
        source_by_id[source_id] = source

    area_by_id = {}
    statutory_code_owner = {}
    for index, area in enumerate(areas):
        label = f"areas[{index}]"
        _required_fields(area, FIELD_CONTRACTS["area"][1], label)
        _reject_unknown_fields(area, FIELD_CONTRACTS["area"][0], label)
        if "notes" in area and not isinstance(area["notes"], str):
            raise ValueError(f"{label}.notes must be a string")
        area_id = area.get("area_id")
        if not isinstance(area_id, str) or not area_id:
            raise ValueError(f"{label}.area_id is required")
        if area_id in area_by_id:
            raise ValueError(f"duplicate area_id: {area_id}")
        kind, level = area.get("kind"), area.get("level")
        if not isinstance(kind, str) or not isinstance(level, str) or kind not in KINDS or level not in LEVELS:
            raise ValueError(f"{label} has an invalid kind or level")
        if (kind == "functional_area") != (level == "functional"):
            raise ValueError(f"{label} kind and level do not match")
        _valid_period(area, label)
        _source_refs(area.get("source_ids"), f"{label}.source_ids", source_by_id)
        for section in ("names", "parents", "administrative_codes"):
            if not isinstance(area.get(section), list):
                raise ValueError(f"{label}.{section} must be an array")
        if not area["names"] or not area["parents"]:
            raise ValueError(f"{label} must have name and parent history")
        for name_version in area["names"]:
            name_label = f"{label}.names"
            _required_fields(name_version, FIELD_CONTRACTS["name_version"][1], name_label)
            _reject_unknown_fields(name_version, FIELD_CONTRACTS["name_version"][0], name_label)
            if not isinstance(name_version.get("name"), str) or not name_version["name"].strip():
                raise ValueError(f"{label}.names contains an invalid name")
            _valid_period(name_version, f"{label}.names")
            _source_refs(name_version.get("source_ids"), f"{label}.names.source_ids", source_by_id)
        for parent_version in area["parents"]:
            parent_label = f"{label}.parents"
            _required_fields(parent_version, FIELD_CONTRACTS["parent_version"][1], parent_label)
            _reject_unknown_fields(parent_version, FIELD_CONTRACTS["parent_version"][0], parent_label)
            _valid_period(parent_version, f"{label}.parents")
            parent_id = parent_version.get("parent_area_id")
            if parent_id is not None and (not isinstance(parent_id, str) or not parent_id):
                raise ValueError(f"{label}.parents has an invalid parent_area_id")
            if parent_id == area_id:
                raise ValueError(f"{label} cannot be its own parent")
            _source_refs(parent_version.get("source_ids"), f"{label}.parents.source_ids", source_by_id)
        if kind == "functional_area" and area["administrative_codes"]:
            raise ValueError(f"{label} functional areas cannot carry statutory administrative codes")
        for code_version in area["administrative_codes"]:
            code_label = f"{label}.administrative_codes"
            _required_fields(code_version, FIELD_CONTRACTS["code_version"][1], code_label)
            _reject_unknown_fields(code_version, FIELD_CONTRACTS["code_version"][0], code_label)
            code = code_version.get("code")
            if not isinstance(code, str) or not re.fullmatch(r"[0-9]+", code):
                raise ValueError(f"{label}.administrative_codes code must be a digit string")
            _valid_period(code_version, f"{label}.administrative_codes")
            if code_version.get("source_id") not in source_by_id:
                raise ValueError(f"{label}.administrative_codes references an unknown source")
            owner = statutory_code_owner.get(code)
            if owner is not None and owner != area_id:
                raise ValueError(
                    f"administrative code {code} is assigned to multiple areas: {owner}, {area_id}"
                )
            statutory_code_owner[code] = area_id
        area_by_id[area_id] = area

    parent_edges = []
    for area_id, area in area_by_id.items():
        for version in area["parents"]:
            parent_id = version["parent_area_id"]
            if parent_id is not None:
                if parent_id not in area_by_id:
                    raise ValueError(f"{area_id} references an unknown parent area")
                start = date.fromisoformat(version["valid_from"]) if version["valid_from"] else date.min
                end = date.fromisoformat(version["valid_to"]) if version["valid_to"] else date.max
                parent_edges.append((area_id, parent_id, start, end))

    time_points = {date.min, date.max}
    for _, _, start, end in parent_edges:
        time_points.update((start, end))
    for as_of in sorted(time_points):
        parent_graph = {area_id: set() for area_id in area_by_id}
        for child_id, parent_id, start, end in parent_edges:
            if start <= as_of <= end:
                parent_graph[child_id].add(parent_id)

        visiting = set()
        visited = set()

        def has_cycle(area_id):
            if area_id in visiting:
                return True
            if area_id in visited:
                return False
            visiting.add(area_id)
            if any(has_cycle(parent_id) for parent_id in parent_graph[area_id]):
                return True
            visiting.remove(area_id)
            visited.add(area_id)
            return False

        for area_id in area_by_id:
            if has_cycle(area_id):
                raise ValueError(f"cyclic parent hierarchy at {area_id} on {as_of.isoformat()}")

    seen_mappings = set()
    mappings_by_source_code = {}
    for index, mapping in enumerate(mappings):
        label = f"source_mappings[{index}]"
        _required_fields(mapping, FIELD_CONTRACTS["source_mapping"][1], label)
        _reject_unknown_fields(mapping, FIELD_CONTRACTS["source_mapping"][0], label)
        if "notes" in mapping and not isinstance(mapping["notes"], str):
            raise ValueError(f"{label}.notes must be a string")
        source_id = mapping.get("source_id")
        area_id = mapping.get("area_id")
        code = mapping.get("source_area_code")
        if (not isinstance(source_id, str) or source_id not in source_by_id
                or not isinstance(area_id, str) or area_id not in area_by_id):
            raise ValueError(f"{label} references an unknown source or area")
        if not isinstance(code, str) or not code:
            raise ValueError(f"{label}.source_area_code must be a string")
        if not isinstance(mapping.get("label"), str) or not mapping["label"].strip():
            raise ValueError(f"{label}.label is required")
        _valid_period(mapping, label)
        signature = (source_id, code, mapping.get("valid_from"), mapping.get("valid_to"))
        if signature in seen_mappings:
            raise ValueError(f"duplicate source mapping: {signature}")
        for prior in mappings_by_source_code.get((source_id, code), []):
            if prior["area_id"] != area_id and _periods_overlap(prior, mapping):
                raise ValueError(
                    f"source area code {code} has overlapping mappings to multiple areas: "
                    f"{prior['area_id']}, {area_id}"
                )
        seen_mappings.add(signature)
        mappings_by_source_code.setdefault((source_id, code), []).append(mapping)


def load_dataset(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        dataset = json.load(stream)
    validate_dataset(dataset)
    return dataset
