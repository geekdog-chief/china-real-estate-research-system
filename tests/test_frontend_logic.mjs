// 前端纯逻辑 Node 测试：不依赖浏览器，直接加载 app.js 的适配器与工具函数。
// 运行：node tests/test_frontend_logic.mjs
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../site/app.js", import.meta.url), "utf8");

// --- 最小 DOM stub：app.js 顶层会执行 renderCityControls/loadReleases，全部 noop 化 ---
const noop = () => {};
const stubEl = () => ({
  append: noop, addEventListener: noop, setAttribute: noop, remove: noop,
  appendChild: noop, replaceChildren: noop, querySelector: () => stubEl(),
  querySelectorAll: () => [], dataset: {}, classList: { add: noop, remove: noop, toggle: noop },
  textContent: "", innerHTML: "", value: "", hidden: false, open: false, href: "",
});
const sandbox = {
  document: {
    getElementById: stubEl,
    createElement: stubEl,
    createElementNS: () => stubEl(),
    querySelectorAll: () => [],
    body: stubEl(),
  },
  URL: { createObjectURL: () => "", revokeObjectURL: noop },
  Blob: class {},
  fetch: () => Promise.reject(new Error("测试环境不触网")),
  setTimeout: noop,
  console,
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(source + `
;globalThis.__exports = {
  standardizedToReleases, comparisonBaseKey, csvCell, monthLabel, tileSubtitle,
};`, sandbox);
const { standardizedToReleases, comparisonBaseKey, csvCell, tileSubtitle } = sandbox.__exports;

let failures = 0;
function assert(cond, msg) {
  if (!cond) { failures += 1; console.error("FAIL:", msg); }
  else { console.log("ok:", msg); }
}

// 固件：三个时期（含一期缺 ytd、含基期断点）
const records = [];
const mk = (month, city, mom, yoy, ytd, baseNote, published) => records.push({
  schema_version: "1.0", record_id: `t-${month}-${city}-${mom}`,
  city, district: null, indicator: "resale_price_index_month_on_month",
  value_raw: mom, value_std: mom, unit: "index previous_period=100",
  stat_period: month, published_at: published, collected_at: "2026-12-16",
  source: { name: "国家统计局", url: "https://www.stats.gov.cn/x", evidence: "表2" },
  trust_tier: "A", coverage_type: "SAMPLE", review_status: "pending",
  revision: 1, supersedes: null, notes: baseNote,
  review_log: [],
});
mk("2025-12", "成都", 98.9, 91.5, 96.6, "2025 survey comparison base", "2026-01-19");
mk("2026-01", "成都", 99.6, 91.3, null, "2026年起以2025年为基期", "2026-02-13");
mk("2026-02", "成都", 99.8, 91.6, 91.4, "2026年起以2025年为基期", "2026-03-16");

const releases = standardizedToReleases(records);
assert(releases.length === 3, "按统计期聚合为 3 个虚拟 release");
assert(releases[0].observations.length === 1, "每期 1 城（固件范围）");
const obs = Object.fromEntries(releases[0].observations.map((o) => [o.indicator, o]));
assert(releases[0].observations[0].month_on_month_index === 98.9, "环比值映射正确");
assert(releases[1].observations[0].year_to_date_index === null, "缺 ytd 如实为 null");
assert(releases[1].observations[0].collected_at === "2026-12-16", "采集时间透传");
assert(comparisonBaseKey(releases[0]) === "2025", "英文基期注释解析 2025");
assert(comparisonBaseKey(releases[1]) === "2026", "中文基期注释解析 2026");
assert(comparisonBaseKey(releases[0]) !== comparisonBaseKey(releases[1]), "基期断点可检测");
assert(csvCell('=1+1').startsWith('"') && csvCell('=1+1').includes("'=1+1"), "CSV 公式注入防护（= 前缀）");
assert(csvCell("正常文本") === "\"正常文本\"", "普通文本不加前缀");

assert(tileSubtitle({ status: "ok", yoy_change_pct: -4.7 }) === "同比 -4.7%", "瓦片副标题：负同比");
assert(tileSubtitle({ status: "ok", yoy_change_pct: 1.2 }) === "同比 +1.2%", "瓦片副标题：正同比带+号");
assert(tileSubtitle({ status: "no_data" }) === "", "无数据城市无副标题");
assert(tileSubtitle({ status: "ok", yoy_change_pct: null }) === "", "同比缺失无副标题");

if (failures) { console.error(`${failures} 项失败`); process.exit(1); }
console.log("前端逻辑测试全部通过");
