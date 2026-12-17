"""深圳官方二手房成交量导入器（阶段二首个 A 级管道）。

数据源：深圳市政府数据开放平台「二手房成交信息（按日统计）」
数据集 ID 29200_01903513，数源单位深圳市住房和建设局，按日更新，
无条件开放。API 需注册申请密钥——从环境变量 SZ_OPEN_DATA_KEY 读取，
禁止硬编码（宪法 E3）。

口径：观测 Schema 的 stat_period 为月度粒度（宪法 8.2），导入器将
官方按日行聚合为月度成交量（求和规则写入 notes，可复算）。
输出：data/standardized/shenzhen-volume-YYYY-MM.json，观测记录数组，
trust_tier=A，coverage=COMPLETE（全市口径），review_status=pending
（首批数据须人工核对样本后转 approved）。
"""
import hashlib
import json
import os
from datetime import date
from pathlib import Path
import sys
import urllib.request

DATASET_ID = "29200_01903513"
API_PATH = ("https://opendata.sz.gov.cn/api/29200_01903513/1/service.xhtml"
            "?page=1&rows=500")  # 官方请求示例参数名为 appKey（大写K），大小写敏感
ROOT = Path(__file__).resolve().parents[1]


def fetch_rows(api_key):
    """调用开放平台接口。需要合法注册密钥；无密钥直接报错退出。"""
    if not api_key:
        raise SystemExit("缺少 SZ_OPEN_DATA_KEY 环境变量；请到 "
                           "opendata.sz.gov.cn 注册申请数据集 API 密钥")
    url = API_PATH + "&appKey=" + api_key
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    rows = payload.get("data") or payload.get("rows") or []
    if not rows:
        raise SystemExit(f"接口返回空数据：{payload}")
    return rows


def _iso_day(row):
    day = str(row.get("日期") or row.get("date") or row.get("rq") or "")
    if len(day) == 8 and day.isdigit():
        return f"{day[:4]}-{day[4:6]}-{day[6:]}"
    return day


def rows_to_monthly_records(rows, collected_at=None):
    """官方按日行 → 月度聚合记录（求和规则，可复算）。"""
    collected_at = collected_at or date.today().isoformat()
    monthly = {}
    for row in rows:
        day = _iso_day(row)
        month = day[:7]
        count = row.get("套数") or row.get("count") or row.get("ts") or 0
        monthly.setdefault(month, {"total": 0, "days": 0})
        monthly[month]["total"] += int(count)
        monthly[month]["days"] += 1
    records = []
    for month in sorted(monthly):
        total = monthly[month]["total"]
        record_id = hashlib.sha256(
            f"sz-volume-{month}-{total}".encode("utf-8")).hexdigest()[:16]
        records.append({
            "schema_version": "1.0",
            "record_id": record_id,
            "city": "深圳", "district": None,
            "indicator": "secondhand_deal_count_monthly",
            "value_raw": total, "value_std": float(total),
            "unit": "套", "stat_period": month,
            "published_at": None,
            "collected_at": collected_at,
            "source": {"name": "深圳市政府数据开放平台·二手房成交信息（按日统计）",
                       "url": "https://opendata.sz.gov.cn/data/dataSet/toDataDetails/29200_01903513",
                       "evidence": f"数据集 {DATASET_ID}；聚合规则=当月各日套数求和"},
            "trust_tier": "A", "coverage_type": "COMPLETE",
            "review_status": "pending",
            "review_log": [{"step": "import", "by": "shenzhen-importer",
                            "note": "A级官方接口直采；按日聚合为月度；"
                                    "人工核对样本后转 approved"}],
            "revision": 1, "supersedes": None,
            "notes": "全市口径；聚合规则=当月各日套数求和，可复算；"
                     "官方量数据与任何 B/C 级价格数据不混算单价",
        })
    return records


def main():
    api_key = os.environ.get("SZ_OPEN_DATA_KEY", "")
    rows = fetch_rows(api_key)
    records = rows_to_monthly_records(rows)
    month = records[0]["stat_period"]
    out = ROOT / "data/standardized/shenzhen-volume-{0}.json".format(month)
    out.write_text(json.dumps(records, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"导入 {len(records)} 条月度记录 → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
