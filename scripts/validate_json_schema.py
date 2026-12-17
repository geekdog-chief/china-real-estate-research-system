"""Draft 2020-12 JSON Schema contract validation (CI and local).

两层校验保持独立：
- 本脚本：声明式契约层（jsonschema 库，Draft 2020-12）；
- scripts/validate_repository_data.py 与各模块：业务规则层（Python 自定义）。
两层独立运行、同时必须全绿，互不替代。

NBS 转录记录存在两种已确认的历史格式，按内容自动识别：
- legacy v1（2025-12 至 2026-10）：数据集级 reference_month/published_on，
  unit 为对象，source 仅含 url/table/transcription；
- current v2（2026-11 起）：观测行级 reference_month/published_on，
  unit 为字符串，source 含 published_on。
真实性要求（官方 URL、表2、manual 转录、基期说明、10 城观测）两种格式一致。
"""
import json
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:
    sys.exit("jsonschema 未安装：python -m pip install jsonschema")

ROOT = Path(__file__).resolve().parents[1]
NBS_SCHEMAS = {
    "legacy": ROOT / "data/schema/nbs-resale-price-index-legacy.schema.json",
    "current": ROOT / "data/schema/nbs-resale-price-index.schema.json",
}
ADMIN_SCHEMA = ROOT / "data/reference/administrative-areas.schema.json"
OBS_SCHEMA = ROOT / "data/schema/observation.schema.json"


def detect_nbs_format(payload):
    """按内容识别转录记录格式版本；无法识别返回 None。"""
    if not isinstance(payload, dict):
        return None
    unit = payload.get("unit")
    if isinstance(unit, dict) and isinstance(payload.get("reference_month"), str):
        return "legacy"
    if unit == "previous_period=100" and isinstance(payload.get("observations"), list):
        return "current"
    return None


def load_validator(path):
    schema = json.loads(path.read_text(encoding="utf-8-sig"))
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    # FormatChecker：日期等 format 断言实际执行（如 2026-02-31 无效日期拒绝），
    # 不改变字段业务语义，仅校验格式合法性。
    return validator_cls(schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)


def validate_nbs_payload(payload, validators):
    fmt = detect_nbs_format(payload)
    if fmt is None:
        raise ValueError("无法识别的转录记录格式（既非 legacy 也非 current）")
    validators[fmt].validate(payload)
    return fmt


def validate_nbs_file(path, validators):
    return validate_nbs_payload(
        json.loads(path.read_text(encoding="utf-8-sig")), validators)


def admin_area_data_files():
    """仓库中全部行政区数据文件（排除 Schema 文件本身）。"""
    reference = ROOT / "data/reference"
    if not reference.exists():
        return []
    return sorted(path for path in reference.glob("*.json")
                  if not path.name.endswith(".schema.json"))



def validate_observation_file(path, validator):
    """单对象文件验证单条；数组文件逐条验证（H-37）。

    规则：数组中出现非 object 元素→报错；空数组→报错（静默跳过不允许）。
    """
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    items = payload if isinstance(payload, list) else [payload]
    if not items:
        raise ValueError(f"{path.name}: 空数组，不符合数据契约")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{path.name}: 第 {index + 1} 项不是 object")
        validator.validate(item)


def main():
    validators = {name: load_validator(path) for name, path in NBS_SCHEMAS.items()}
    admin_validator = load_validator(ADMIN_SCHEMA)
    obs_validator = load_validator(OBS_SCHEMA)
    print(f"schema ok: {ADMIN_SCHEMA.relative_to(ROOT)}")
    print(f"schema ok: {OBS_SCHEMA.relative_to(ROOT)}")
    for path in NBS_SCHEMAS.values():
        print(f"schema ok: {path.relative_to(ROOT)}")

    nbs_files = sorted((ROOT / "data/auxiliary").glob("nbs-*.json"))
    if not nbs_files:
        raise ValueError("未发现 NBS 转录记录")
    for data_file in nbs_files:
        fmt = validate_nbs_file(data_file, validators)
        print(f"data ok [{fmt}]: {data_file.name}")

    area_files = admin_area_data_files()
    if not area_files:
        print("行政区数据文件：未发现（当前仅 Schema 与业务校验器就位）")
    for area_file in area_files:
        admin_validator.validate(json.loads(area_file.read_text(encoding="utf-8-sig")))
        print(f"area data ok (schema): {area_file.name}")
    standardized = ROOT / "data/standardized"
    if standardized.exists():
        for obs_file in sorted(standardized.glob("*.json")):
            validate_observation_file(obs_file, obs_validator)
            print(f"observation ok (schema): {obs_file.name}")
    print("JSON Schema contracts passed.")


if __name__ == "__main__":
    main()
