// 基本面页纯函数测试：node tests/test_fundamentals_logic.mjs
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../site/city-fundamentals.html", import.meta.url), "utf8");
const scriptMatch = source.match(/<script>([\s\S]*?)<\/script>/);
const sandbox = { console, globalThis: {} };
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(scriptMatch[1], sandbox);
const { latestByCity } = sandbox.__fundamentals;

let failures = 0;
const assert = (cond, msg) => { if (!cond) { failures++; console.error("FAIL:", msg); } else console.log("ok:", msg); };

const pop = [
  { city: "成都", district: null, indicator: "resident_population_year_end", stat_period: "2024", value_std: 2147.4 },
  { city: "成都", district: null, indicator: "resident_population_year_end", stat_period: "2023", value_std: 2140.3 },
  { city: "成都", district: "郫都区", indicator: "resident_population_year_end", stat_period: "2025", value_std: 140.49 },
];
assert(latestByCity(pop, "成都", "resident_population").stat_period === "2024", "取最新期（市级）");
assert(latestByCity(pop, "成都", null).stat_period === "2024", "无 indicator 过滤时最新期为2024");
assert(latestByCity(pop, "绵阳", null) === null, "无记录城市返回 null 不编造");
assert(latestByCity(pop, "成都", "income") === null, "指标前缀不匹配返回 null");

if (failures) process.exit(1);
console.log("基本面页逻辑测试全部通过");
