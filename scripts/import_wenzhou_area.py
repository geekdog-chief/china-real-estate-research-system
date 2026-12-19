"""温州官方二手房网签成交面积导入器（A 级管道，复制深圳模式）。

数据源：温州市数据开放平台「二手房销售网签成交面积每日信息」
（iid=6570，日期/行政区划编码/名称/值，分区面积口径）。
API 需注册密钥——环境变量 WZ_OPEN_DATA_KEY，禁止硬编码（E3）。

口径：官方按日分区面积 → 月度全市聚合（求和，notes 可复算）；
观测记录 A 级 COMPLETE pending。
"""
import hashlib
import json
import os
from datetime import date
from pathlib import Path
import sys
import urllib.request

DATASET_PAGE = "https://data.wenzhou.gov.cn/jdop_front/detail/data.do?iid=6570"
API_URL = "https://data.wenzhou.gov.cn/jdop_front/interfaces/cataPortal/getData.do"
ROOT = Path(__file__).resolve().parents[1]


def fetch_rows(api_key):
    if not api_key:
        raise SystemExit("缺少 WZ_OPEN_DATA_KEY 环境变量；请到 data.wenzhou.gov.cn "
                         "注册申请该数据集 API 密钥（iid=6570）")
    # 官方接口文档：appsecret 为请求参数；每页最多200条
    url = API_URL + "?iid=6570&page=1&rows=200&appsecret=" + api_key
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    rows = payload.get("data") or payload.get("rows") or []
    if not rows:
        raise SystemExit(f"接口返回空数据：{payload}")
    return rows


def rows_to_monthly_records(rows, collected_at=None):
    collected_at = collected_at or date.today().isoformat()
    monthly = {}
    for row in rows:
        day = str(row.get("日期") or row.get("date") or "")
        if len(day) == 8 and day.isdigit():
            day = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        month = day[:7]
        value = row.get("值") or row.get("value") or 0
        monthly.setdefault(month, {"total": 0.0, "days": 0})
        monthly[month]["total"] += float(value)
        monthly[month]["days"] += 1
    records = []
    for month in sorted(monthly):
        total = monthly[month]["total"]
        record_id = hashlib.sha256(
            f"wz-area-{month}-{total}".encode("utf-8")).hexdigest()[:16]
        records.append({
            "schema_version": "1.0",
            "record_id": record_id,
            "city": "温州", "district": None,
            "indicator": "secondhand_deal_area_monthly",
            "value_raw": round(total, 2), "value_std": round(total, 2),
            "unit": "平方米", "stat_period": month,
            "published_at": None,
            "collected_at": collected_at,
            "source": {"name": "温州市数据开放平台·二手房销售网签成交面积每日信息",
                       "url": DATASET_PAGE,
                       "evidence": "数据集 iid=6570；聚合规则=当月各日分区面积求和"},
            "trust_tier": "A", "coverage_type": "COMPLETE",
            "review_status": "pending",
            "review_log": [{"step": "import", "by": "wenzhou-importer",
                            "note": "A级官方接口直采；分区面积按日聚合为全市月度；"
                                    "「市区」口径边界按温州 POC 纪律人工核对"}],
            "revision": 1, "supersedes": None,
            "notes": "官方网签成交面积；聚合规则=当月各日分区面积求和，可复算；"
                     "套数字段待详情页核实（温州 POC 判定表）",
        })
    return records


def main():
    api_key = os.environ.get("WZ_OPEN_DATA_KEY", "")
    rows = fetch_rows(api_key)
    records = rows_to_monthly_records(rows)
    month = records[0]["stat_period"]
    out = ROOT / "data/standardized/wenzhou-area-{0}.json".format(month)
    out.write_text(json.dumps(records, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"导入 {len(records)} 条月度记录 → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
