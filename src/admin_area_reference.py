"""Validate the versioned administrative-area reference dataset.

The JSON Schema remains the declarative contract; this module enforces the
same field contracts plus business invariants (history overlap, code
uniqueness, hierarchy cycles) without third-party runtime dependencies.
"""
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
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(f"{field} must use YYYY-MM-DD")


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
    _date(row.get("valid_from"), f"{label}.valid_from", nullable=True)
    _date(row.get("valid_to"), f"{label}.valid_to", nullable=True)
    if (row.get("valid_from") is not None and row.get("valid_to") is not None
            and row["valid_from"] > row["valid_to"]):
        raise ValueError(f"{label}.valid_from must not be after valid_to")


def _periods_overlap(first, second):
    """两个有效期是否重叠；None 表示开放端点。"""
    first_start = first.get("valid_from") or ""
    first_end = first.get("valid_to") or "9999-12-31"
    second_start = second.get("valid_from") or ""
    second_end = second.get("valid_to") or "9999-12-31"
    return first_start <= second_end and second_start <= first_end


def _period_contains(outer, inner):
    """inner 有效期是否完全落在 outer 内；None 为开放端点。"""
    outer_start = outer.get("valid_from") or ""
    outer_end = outer.get("valid_to") or "9999-12-31"
    inner_start = inner.get("valid_from") or ""
    inner_end = inner.get("valid_to") or "9999-12-31"
    return outer_start <= inner_start and inner_end <= outer_end


def _source_refs(source_ids, label, source_by_id):
    if not isinstance(source_ids, list) or not source_ids:
        raise ValueError(f"{label} is required")
    for source_id in source_ids:
        if not isinstance(source_id, str) or source_id not in source_by_id:
            raise ValueError(f"{label} references an unknown source")


def validate_dataset(dataset):
    """Validate core invariants without third-party runtime dependencies."""
    if not isinstance(dataset, dict):
        raise ValueError("dataset must be an object")
    _reject_unknown_fields(dataset, FIELD_CONTRACTS["dataset"][0], "dataset")
    if dataset.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported schema_version")
    if dataset.get("dataset_kind") != "administrative_area_reference":
        raise ValueError("unsupported dataset_kind")
    _date(dataset.get("as_of_date"), "as_of_date")

    sources = dataset.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources is required")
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

    areas = dataset.get("areas")
    if not isinstance(areas, list) or not areas:
        raise ValueError("areas is required")
    # 第一遍：登记全部 area_id 与自身有效期，供父级包含检查使用
    area_validity = {}
    for index, area in enumerate(areas):
        if isinstance(area, dict) and isinstance(area.get("area_id"), str):
            if area["area_id"] in area_validity:
                raise ValueError(f"duplicate area_id: {area['area_id']}")
            area_validity[area["area_id"]] = area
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
        if area.get("kind") not in KINDS:
            raise ValueError(f"{label}.kind is unsupported")
        if area.get("level") not in LEVELS:
            raise ValueError(f"{label}.level is unsupported")
        kind = area.get("kind")
        if (kind == "functional_area") != (area["level"] == "functional"):
            raise ValueError(f"{label} kind and level do not match")
        _valid_period(area, label)
        _source_refs(area.get("source_ids"), f"{label}.source_ids", source_by_id)
        if not area["names"] or not area["parents"]:
            raise ValueError(f"{label} must have name and parent history")
        for name_version in area["names"]:
            name_label = f"{label}.names"
            _required_fields(name_version, FIELD_CONTRACTS["name_version"][1], name_label)
            _reject_unknown_fields(name_version, FIELD_CONTRACTS["name_version"][0], name_label)
            if not isinstance(name_version.get("name"), str) or not name_version["name"].strip():
                raise ValueError(f"{label}.names contains an invalid name")
            _valid_period(name_version, f"{label}.names")
            if not _period_contains(area, name_version):
                raise ValueError(f"{label}.names period is outside the area's own validity")
            _source_refs(name_version.get("source_ids"), f"{label}.names.source_ids", source_by_id)
        for left_index in range(len(area["names"])):
            for right_index in range(left_index + 1, len(area["names"])):
                left, right = area["names"][left_index], area["names"][right_index]
                if (left.get("name") != right.get("name")
                        and _periods_overlap(left, right)):
                    raise ValueError(f"{label} has overlapping name history with different names")
        for parent_version in area["parents"]:
            parent_label = f"{label}.parents"
            _required_fields(parent_version, FIELD_CONTRACTS["parent_version"][1], parent_label)
            _reject_unknown_fields(parent_version, FIELD_CONTRACTS["parent_version"][0], parent_label)
            _valid_period(parent_version, f"{label}.parents")
            parent_id = parent_version.get("parent_area_id")
            if parent_id is not None and (not isinstance(parent_id, str) or not parent_id):
                raise ValueError(f"{label}.parents contains an invalid parent reference")
            if parent_id is not None:
                parent_area = area_validity.get(parent_id)
                if parent_area is None:
                    raise ValueError(f"{label}.parents references unknown parent area: {parent_id}")
                if not _period_contains(parent_area, parent_version):
                    raise ValueError(
                        f"{label}.parents period is outside the parent area's own validity")
            if not _period_contains(area, parent_version):
                raise ValueError(
                    f"{label}.parents period is outside the area's own validity")
            _source_refs(parent_version.get("source_ids"), f"{label}.parents.source_ids", source_by_id)
        for left_index in range(len(area["parents"])):
            for right_index in range(left_index + 1, len(area["parents"])):
                left, right = area["parents"][left_index], area["parents"][right_index]
                if (left.get("parent_area_id") != right.get("parent_area_id")
                        and _periods_overlap(left, right)):
                    raise ValueError(f"{label} has overlapping parent relationships with different parents")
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
            if not _period_contains(area, code_version):
                raise ValueError(f"{label}.administrative_codes period is outside the area's own validity")
            if code_version.get("source_id") not in source_by_id:
                raise ValueError(f"{label}.administrative_codes references an unknown source")
            if kind == "statutory_area" and code in statutory_code_owner:
                raise ValueError(f"administrative code {code} is assigned to multiple areas")
            statutory_code_owner[code] = area_id
        area_by_id[area_id] = area

    for area_id, area in area_by_id.items():
        visited = set()
        pending = [area_id]
        while pending:
            node = pending.pop()
            if node in visited:
                if node == area_id:
                    raise ValueError("cyclic parent hierarchy")
                continue
            visited.add(node)
            parents = area_by_id.get(node, {}).get("parents", [])
            pending.extend(parent.get("parent_area_id") for parent in parents
                           if parent.get("parent_area_id") is not None)

    mappings = dataset.get("source_mappings")
    if not isinstance(mappings, list):
        raise ValueError("source_mappings must be a list")
    mapping_signatures = set()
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
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"{label}.source_area_code is required")
        if not isinstance(mapping.get("label"), str) or not mapping["label"].strip():
            raise ValueError(f"{label}.label is required")
        _valid_period(mapping, label)
        signature = (source_id, code, mapping.get("valid_from"), mapping.get("valid_to"))
        if signature in mapping_signatures:
            raise ValueError(f"duplicate source mapping: {signature}")
        mapping_signatures.add(signature)
        mappings_by_source_code.setdefault((source_id, code), []).append(mapping)

    for (source_id, code), records in mappings_by_source_code.items():
        for left_index in range(len(records)):
            for right_index in range(left_index + 1, len(records)):
                left, right = records[left_index], records[right_index]
                if left["area_id"] != right["area_id"] and _periods_overlap(left, right):
                    raise ValueError(f"source code {code} has overlapping mappings to multiple areas")

    return dataset


def load_dataset(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        dataset = json.load(stream)
    validate_dataset(dataset)
    return dataset
