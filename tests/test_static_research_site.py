import json
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class IdCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        self.ids.extend(value for name, value in attrs if name == "id")


class StaticResearchSiteTests(unittest.TestCase):
    def test_catalog_matches_all_provenanced_monthly_releases(self):
        catalog = json.loads((SITE / "releases.json").read_text(encoding="utf-8"))
        paths = catalog["releases"]
        expected = sorted((ROOT / "data/auxiliary").glob("nbs-resale-price-index-*.json"))
        actual_paths = sorted((SITE / path).resolve() for path in paths)
        self.assertEqual(expected, actual_paths)
        self.assertEqual(12, len(paths))

    def test_dashboard_keeps_transaction_price_and_official_index_separate(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        app = (SITE / "app.js").read_text(encoding="utf-8")
        self.assertIn("二手住宅成交均价", html)
        self.assertIn("待接入", html)
        self.assertIn("国家统计局 70 城调查", html)
        self.assertIn("不是成交单价、逐笔成交记录或行政区价格", html)
        self.assertIn("月度变化按环比指数减 100 计算", app)
        self.assertIn("latest.release.published_on", app)
        self.assertIn("rows[0].release.reference_month", app)
        for field_label in ("原始观测", "环比指数原始值", "同比指数原始值", "年内累计指数原始值",
                            "对比基期说明", "采集时间", "可信等级", "覆盖类型", "转录与审核", "记录修订号"):
            with self.subTest(field_label=field_label):
                self.assertIn(field_label, app)
        self.assertIn("source-trace", html)
        self.assertIn('role="button"', app)
        self.assertIn('svg.setAttribute("role", "group")', app)
        self.assertIn('svg.setAttribute("aria-roledescription", "交互式折线图")', app)
        self.assertIn('tabindex="0"', app)
        self.assertIn('event.key === "Enter"', app)
        self.assertIn('event.key === " "', app)
        for csv_label in ("导出本市辅助指数 CSV", "统计期", "来源URL", "UNKNOWN", "非逐笔成交价"):
            with self.subTest(csv_label=csv_label):
                self.assertIn(csv_label, html + app)

    def test_chart_breaks_when_official_comparison_base_changes(self):
        app = (SITE / "app.js").read_text(encoding="utf-8")
        december = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2025-12.json")
                              .read_text(encoding="utf-8"))
        january = json.loads((ROOT / "data/auxiliary/nbs-resale-price-index-2026-01.json")
                             .read_text(encoding="utf-8"))
        self.assertIn("2025 survey comparison base", december["base_period_note"])
        self.assertIn("2026年起", january["base_period_note"])
        self.assertIn("function comparisonBaseKey(release)", app)
        self.assertIn("segments.push(points.slice(segmentStart, index))", app)
        self.assertIn("比较基期切换处断开显示", app)

    def test_csv_export_neutralizes_formula_like_text_fields(self):
        app = (SITE / "app.js").read_text(encoding="utf-8")
        self.assertIn('typeof value === "string"', app)
        self.assertIn(r"/^[\t\r\n ]*[=+\-@]/.test(text)", app)
        self.assertIn("text = `'${text}`", app)

    def test_dashboard_covers_exact_eleven_research_cities_and_explains_mianyang(self):
        app = (SITE / "app.js").read_text(encoding="utf-8")
        html = (SITE / "index.html").read_text(encoding="utf-8")
        expected = {"北京", "上海", "广州", "深圳", "成都", "重庆", "郑州", "青岛", "厦门", "绵阳", "温州"}
        city_names = set(__import__("re").findall(r'name: "([^" ]+)"', app))
        self.assertEqual(expected, city_names)
        self.assertIn("不以其他城市或新建商品房数据替代", app)
        self.assertIn("不在 70 城调查", app)
        self.assertIn("期指数", app)
        self.assertIn("catalog.releases.length", app)
        self.assertIn("11 个研究城市", html)

    def test_site_has_no_external_script_or_secret_reference(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        app = (SITE / "app.js").read_text(encoding="utf-8")
        css = (SITE / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("<script src=\"http", html)
        self.assertNotIn("@import url('http", css)
        self.assertNotIn("api_key", app.lower())
        self.assertNotIn("access_token", app.lower())

    def test_javascript_dom_references_resolve_to_unique_page_ids(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        app = (SITE / "app.js").read_text(encoding="utf-8")
        parser = IdCollector()
        parser.feed(html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)), "HTML id attributes must be unique")
        referenced_ids = set(re.findall(r'byId\("([^"]+)"\)', app))
        self.assertEqual(set(parser.ids) & referenced_ids, referenced_ids)


if __name__ == "__main__":
    unittest.main()
