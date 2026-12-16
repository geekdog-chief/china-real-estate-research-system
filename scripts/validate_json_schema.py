"""Draft 2020-12 JSON Schema contract validation (CI and local).

业务不变量仍由 scripts/validate_repository_data.py 与各模块的自定义
校验器负责；本脚本负责声明式契约层，两层独立运行、同时必须全绿。
"""
import json
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:
    sys.exit("jsonschema 未安装：python -m pip install jsonschema")

ROOT = Path(__file__).resolve().parents[1]
NBS_SCHEMA = ROOT / "data/schema/nbs-resale-price-index.schema.json"
ADMIN_SCHEMA = ROOT / "data/reference/administrative-areas.schema.json"


def main():
    for path in (NBS_SCHEMA, ADMIN_SCHEMA):
        schema = json.loads(path.read_text(encoding="utf-8-sig"))
        validator_cls = jsonschema.validators.validator_for(schema)
        validator_cls.check_schema(schema)  # Schema 自身必须是合法 Draft 2020-12
        print(f"schema ok: {path.relative_to(ROOT)}")

    nbs_schema = json.loads(NBS_SCHEMA.read_text(encoding="utf-8-sig"))
    for data_file in sorted((ROOT / "data/auxiliary").glob("nbs-*.json")):
        payload = json.loads(data_file.read_text(encoding="utf-8-sig"))
        jsonschema.Draft202012Validator(nbs_schema).validate(payload)
        print(f"data ok: {data_file.name}")
    print("JSON Schema contracts passed.")


if __name__ == "__main__":
    main()
