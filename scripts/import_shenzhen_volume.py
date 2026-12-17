"""深圳官方二手房成交量导入器（v2，按真实接口字段重写）。

数据源：深圳市政府数据开放平台「二手房成交信息（按日统计）」
数据集 ID 29200_01903513，数源单位深圳市住房和建设局，按日更新。
接口实测字段（2026-12-17 用户实测返回）：
  TJ_DATE(yyyy-MM-dd), CJ_NUM(套), CJ_AREA(㎡),
  ZONE(全市/南山/宝安/…), HOUSE_USAGE2(住宅/商业/办公/其他/全部)
鉴权：appKey 为请求参数（官方请求示例参数名 appKey，大小写敏感）。

口径纪律：
- 只取 HOUSE_USAGE2=「住宅」；
- ZONE=「全市」为市级汇总行，与各区分行平行存在，**不得跨 ZONE 求和**
  （双计陷阱），市级记录 district=null，区级记录 district=ZONE；
- 观测 Schema 月度粒度：按 (月, ZONE) 聚合求和，规则写入 notes 可复算。
输出 A 级 COMPLETE pending 观测记录。
"""
import hashlib
import json
import os
from datetime import date
from pathlib import Path
import time
import urllib.error
import urllib.request

DATASET_ID = "29200_01903513"
API_PATH = ("https://opendata.sz.gov.cn/api/29200_01903513/1/service.xhtml"
            "?page={page}&rows={rows}")
PAGE_SIZE = 1000  # 官方上限每页10000，取1000避免单次过大
ROOT = Path(__file__).resolve().parents[1]


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36",
    "Referer": "https://opendata.sz.gov.cn/",
    "Accept": "application/json",
}


def _open(url):
    """带浏览器 UA 与 Referer 请求；GET 被拒（400/403/405）时改 POST。"""
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code in (400, 403, 405):
            request = urllib.request.Request(url, headers=HEADERS, method="POST")
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        raise


def fetch_all_rows(api_key):
    if not api_key:
        raise SystemExit("缺少 SZ_OPEN_DATA_KEY 环境变量；平台个人中心获取 appKey")
    rows, page, total = [], 1, None
    while total is None or len(rows) < total:
        url = (API_PATH.format(page=page, rows=PAGE_SIZE)
               + "&appKey=" + api_key)
        payload = json.loads(_open(url).decode("utf-8"))
        data = payload.get("data") or []
        if total is None:
            total = payload.get("total", 0)
            if not total:
                raise SystemExit(f"接口返回 total=0：{payload}")
        rows.extend(data)
        page += 1
        time.sleep(0.2)  # 温和限速
    return rows


def rows_to_monthly_records(rows, collected_at=None):
    """官方按日行 → (月, ZONE) 聚合。只取住宅；全市行不跨 ZONE 求和。"""
    collected_at = collected_at or date.today().isoformat()
    monthly = {}
    for row in rows:
        if row.get("HOUSE_USAGE2") != "住宅":
            continue
        day = str(row.get("TJ_DATE") or "")
        month = day[:7]
        zone = row.get("ZONE") or "全市"
        count = int(row.get("CJ_NUM") or 0)
        monthly.setdefault((month, zone), 0)
        monthly[(month, zone)] += count
    records = []
    for (month, zone) in sorted(monthly):
        total = monthly[(month, zone)]
        record_id = hashlib.sha256(
            f"sz-residential-{month}-{zone}-{total}".encode("utf-8")
        ).hexdigest()[:16]
        records.append({
            "schema_version": "1.0",
            "record_id": record_id,
            "city": "深圳",
            "district": None if zone == "全市" else zone,
            "indicator": "secondhand_residential_deal_count_monthly",
            "value_raw": total, "value_std": float(total),
            "unit": "套", "stat_period": month,
            "published_at": None,
            "collected_at": collected_at,
            "source": {"name": "深圳市政府数据开放平台·二手房成交信息（按日统计）",
                       "url": "https://opendata.sz.gov.cn/data/dataSet/toDataDetails/29200_01903513",
                       "evidence": f"数据集 {DATASET_ID}；筛选 HOUSE_USAGE2=住宅；"
                                   f"ZONE={zone}；聚合规则=当月各日求和"},
            "trust_tier": "A", "coverage_type": "COMPLETE",
            "review_status": "pending",
            "review_log": [{"step": "import", "by": "shenzhen-importer",
                            "note": "A级官方接口直采；全市行与区行平行不跨区求和；"
                                    "人工核对样本后转 approved"}],
            "revision": 1, "supersedes": None,
            "notes": "住宅口径（已排除商业/办公/其他/全部）；"
                     "聚合规则=当月各日 CJ_NUM 求和，可复算；"
                     "官方量数据与任何 B/C 级价格数据不混算单价",
        })
    return records


def main():
    api_key = os.environ.get("SZ_OPEN_DATA_KEY", "")
    rows = fetch_all_rows(api_key)
    records = rows_to_monthly_records(rows)
    months = sorted({r["stat_period"] for r in records})
    out = ROOT / "data/standardized/shenzhen-residential-{0}.json".format(
        months[-1])
    out.parent.mkdir(parents=True, exist_ok=True)  # 首次运行目录可能不存在
    out.write_text(json.dumps(records, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"原始 {len(rows)} 行 → {len(records)} 条月度记录 "
          f"（{len(months)} 个月，{months[0]} 至 {months[-1]}）"
          f" → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
