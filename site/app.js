const CITIES = [
  { name: "北京", tier: "一线城市" },
  { name: "上海", tier: "一线城市" },
  { name: "广州", tier: "一线城市" },
  { name: "深圳", tier: "一线城市" },
  { name: "成都", tier: "重点二线" },
  { name: "重庆", tier: "重点二线" },
  { name: "郑州", tier: "重点二线" },
  { name: "青岛", tier: "重点二线" },
  { name: "厦门", tier: "重点二线" },
  { name: "绵阳", tier: "三四线观察" },
  { name: "温州", tier: "三四线观察" },
];

const STANDARDIZED_URL = "../data/standardized/nbs-price-index.json";
const SUMMARY_URL = "../data/standardized/city-summary.json";

function tileSubtitle(summaryEntry) {
  if (!summaryEntry || summaryEntry.status !== "ok") return "";
  const yoy = summaryEntry.yoy_change_pct;
  if (yoy === null || yoy === undefined) return "";
  return `同比 ${yoy > 0 ? "+" : ""}${yoy}%`;
}
const state = { releases: [], selectedCity: "成都" };
const byId = (id) => document.getElementById(id);

function renderCityControls() {
  const select = byId("city-select");
  const grid = byId("city-grid");
  for (const city of CITIES) {
    const option = document.createElement("option");
    option.value = city.name;
    option.textContent = city.name;
    select.append(option);

    const button = document.createElement("button");
    button.type = "button";
    button.className = "city-tile";
    button.dataset.city = city.name;
    button.setAttribute("aria-pressed", String(city.name === state.selectedCity));
    button.innerHTML = `<span class="city-name"></span><span class="city-tier"></span><span class="city-coverage"></span><span class="city-sub"></span>`;
    button.querySelector(".city-name").textContent = city.name;
    button.querySelector(".city-tier").textContent = city.tier;
    button.querySelector(".city-coverage").textContent = "指数读取中";
    button.addEventListener("click", () => chooseCity(city.name));
    grid.append(button);
  }
  select.value = state.selectedCity;
  select.addEventListener("change", () => chooseCity(select.value));
}

function monthLabel(month) {
  const [year, monthNumber] = month.split("-");
  return `${year.slice(2)}.${monthNumber}`;
}

function comparisonBaseKey(release) {
  const note = release.base_period_note || release.index_base_note || "";
  const chineseBase = note.match(/(20\d{2})年起/);
  const englishBase = note.match(/(20\d{2})\s+survey comparison base/i);
  return chineseBase?.[1] || englishBase?.[1] || null;
}

function observationFor(release, city) {
  return release.observations.find((item) => item.city === city);
}

function updateCityCoverage(counts, expectedReleaseCount, unknown = false) {
  document.querySelectorAll(".city-tile").forEach((tile) => {
    const coverage = tile.querySelector(".city-coverage");
    const count = counts.get(tile.dataset.city) || 0;
    coverage.textContent = unknown ? "状态未知" : (count ? `${count}/${expectedReleaseCount} 期指数` : "不在 70 城调查");
    coverage.classList.toggle("coverage-unavailable", !unknown && !count);
  });
}

function chooseCity(city) {
  state.selectedCity = city;
  byId("city-select").value = city;
  document.querySelectorAll(".city-tile").forEach((tile) => {
    tile.setAttribute("aria-pressed", String(tile.dataset.city === city));
  });
  renderSelectedCity();
}

function renderSelectedCity() {
  const city = state.selectedCity;
  const observations = state.releases
    .map((release) => ({ release, observation: observationFor(release, city) }))
    .filter((item) => item.observation)
    .sort((a, b) => a.release.reference_month.localeCompare(b.release.reference_month));

  byId("trend-city").textContent = city;
  if (observations.length === 0) {
    byId("export-csv").disabled = true;
    byId("trace-jump").hidden = true;
    byId("source-trace").hidden = true;
    byId("latest-mom").textContent = "未纳入调查";
    byId("latest-mom").classList.add("muted-value");
    byId("latest-mom").classList.remove("negative-value");
    byId("latest-period").textContent = "该城市没有国家统计局 70 城指数记录";
    byId("chart-wrap").innerHTML = '<div class="chart-empty">当前没有可核验的辅助指数记录</div>';
    byId("nbs-source").href = "https://www.stats.gov.cn/";
    byId("series-range").textContent = "该城市未列入 70 城调查";
    byId("chart-note").textContent = "绵阳不在国家统计局 70 城住宅价格调查范围内；不以其他城市或新建商品房数据替代。";
    return;
  }

  const latest = observations[observations.length - 1];
  byId("export-csv").disabled = false;
  byId("trace-jump").hidden = false;
  byId("source-trace").hidden = false;
  const change = latest.observation.month_on_month_index - 100;
  byId("latest-mom").textContent = `${change > 0 ? "+" : ""}${change.toFixed(1)}%`;
  byId("latest-mom").classList.remove("muted-value");
  byId("latest-mom").classList.toggle("negative-value", change < 0);
  const publishedLabel = latest.release.published_on ? ` · ${latest.release.published_on} 发布` : "";
  byId("latest-period").textContent = `${latest.release.reference_month} 统计期${publishedLabel} · 官方二手住宅价格指数环比`;
  byId("nbs-source").href = latest.release.source.url;
  byId("nbs-source").setAttribute("aria-label", `查看${latest.release.reference_month}国家统计局原始发布`);
  byId("series-range").textContent = `${observations[0].release.reference_month} — ${latest.release.reference_month} · ${observations.length} 期`;
  const baseBreak = observations.some((item, index) => index > 0
    && comparisonBaseKey(item.release)
    && comparisonBaseKey(item.release) !== comparisonBaseKey(observations[index - 1].release));
  byId("chart-note").textContent = `${latest.release.coverage_note || "国家统计局 70 城调查；不含县。"} 指数不是成交单价或逐笔成交记录；图中月度变化按环比指数减 100 计算${baseBreak ? "；比较基期切换处断开显示" : ""}。`;
  renderTrace(latest.release, latest.observation);
  drawChart(observations);
}

function renderTrace(release, observation) {
  const referenceMonth = observation.reference_month || release.reference_month || "UNKNOWN / 未记录";
  state.selectedTraceMonth = referenceMonth;
  byId("trace-period-label").textContent = `${state.selectedTraceMonth} `;
  const publishedOn = observation.published_on || release.published_on || "UNKNOWN / 未记录";
  const change = observation.month_on_month_index - 100;
  const optionalRawValue = (value) => value === undefined || value === null ? "未发布" : String(value);
  const fields = [
    ["原始观测", `${observation.city} · ${referenceMonth}`],
    ["环比指数原始值", `${observation.month_on_month_index} (${release.unit})`],
    ["同比指数原始值", optionalRawValue(observation.year_on_year_index)],
    ["年内累计指数原始值", optionalRawValue(observation.year_to_date_index)],
    ["页面换算", `${change > 0 ? "+" : ""}${change.toFixed(1)}% · 指数减 100`],
    ["数据指标", "existing_residential_sale_price_index"],
    ["统计时间", referenceMonth],
    ["发布时间", publishedOn],
    ["采集时间", observation.collected_at || "UNKNOWN / 未记录"],
    ["来源机构", "国家统计局"],
    ["来源表名", release.source.table || "UNKNOWN / 未记录"],
    ["可信等级", "A · 国家统计局官方发布"],
    ["覆盖类型", "SAMPLE · 调查指数，非全量逐笔成交记录"],
    ["覆盖范围", release.coverage_note || "UNKNOWN / 未记录"],
    ["对比基期说明", release.base_period_note || "UNKNOWN / 未记录"],
    ["审核状态", "pending · 程序校验通过，独立复核未声明"],
    ["记录修订号", String(observation.revision ?? 1)],
    ["仓库原始文件", release.repository_path || "UNKNOWN / 未记录"],
  ];
  const list = document.createElement("dl");
  list.className = "trace-fields";
  for (const [label, value] of fields) {
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = label;
    description.textContent = value;
    list.append(term, description);
  }
  const sourceLink = document.createElement("a");
  sourceLink.href = release.source.url;
  sourceLink.target = "_blank";
  sourceLink.rel = "noopener noreferrer";
  sourceLink.textContent = "打开官方原始发布 ↗";
  byId("trace-content").replaceChildren(list, sourceLink);
}

function csvCell(value) {
  let text = value === undefined || value === null ? "" : String(value);
  if (typeof value === "string" && /^[\t\r\n ]*[=+\-@]/.test(text)) {
    text = `'${text}`;
  }
  return `"${text.replaceAll('"', '""')}"`;
}

function exportSelectedSeriesCsv() {
  const headers = ["城市", "统计期", "指标", "序列类型", "环比指数原始值", "环比指数单位", "环比变化(%)",
    "同比指数原始值", "年内累计指数原始值", "发布时间", "采集时间", "来源机构", "来源表", "来源URL",
    "可信等级", "覆盖类型", "覆盖范围说明", "基期说明", "审核状态", "修订号", "口径说明", "仓库文件"];
  const releases = state.releases
    .map((release) => ({ release, observation: observationFor(release, state.selectedCity) }))
    .filter((item) => item.observation)
    .sort((a, b) => a.release.reference_month.localeCompare(b.release.reference_month));
  if (!releases.length) return;

  const rows = releases.map(({ release, observation }) => {
    const month = observation.reference_month || release.reference_month || "UNKNOWN";
    const publishedOn = observation.published_on || release.published_on || "UNKNOWN";
    return [
      observation.city, month, release.metric, release.series_type,
      observation.month_on_month_index, release.unit,
      (observation.month_on_month_index - 100).toFixed(1),
      observation.year_on_year_index, observation.year_to_date_index,
      publishedOn, observation.collected_at || "UNKNOWN", "国家统计局", release.source.table, release.source.url,
      "A", "SAMPLE", release.coverage_note || "UNKNOWN",
      release.base_period_note || "UNKNOWN",
      "pending · 独立复核未声明",
      String(observation.revision ?? 1),
      "官方调查价格指数；非逐笔成交价或元/平方米均价；环比变化=环比指数−100",
      release.repository_path || "UNKNOWN",
    ];
  });
  const csv = [headers, ...rows].map((row) => row.map(csvCell).join(",")).join("\r\n");
  const blob = new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" });
  const downloadUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = downloadUrl;
  link.download = `nbs-resale-price-index-${state.selectedCity}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
}

byId("trace-jump").addEventListener("click", () => {
  byId("source-trace").open = true;
});
byId("export-csv").addEventListener("click", exportSelectedSeriesCsv);

function drawChart(rows) {
  const wrap = byId("chart-wrap");
  const width = 760;
  const height = 188;
  const margin = { top: 18, right: 16, bottom: 25, left: 37 };
  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;
  const values = rows.map(({ observation }) => observation.month_on_month_index - 100);
  const min = Math.min(-1.5, Math.floor(Math.min(...values) * 2) / 2);
  const max = Math.max(1.5, Math.ceil(Math.max(...values) * 2) / 2);
  const x = (index) => margin.left + (rows.length === 1 ? innerWidth / 2 : index * innerWidth / (rows.length - 1));
  const y = (value) => margin.top + ((max - value) / (max - min)) * innerHeight;
  const points = values.map((value, index) => [x(index), y(value)]);
  const baseline = y(0);
  const segments = [];
  let segmentStart = 0;
  let activeBase = comparisonBaseKey(rows[0].release);
  for (let index = 1; index < rows.length; index += 1) {
    const nextBase = comparisonBaseKey(rows[index].release);
    if (nextBase && activeBase && nextBase !== activeBase) {
      segments.push(points.slice(segmentStart, index));
      segmentStart = index;
    }
    if (nextBase) activeBase = nextBase;
  }
  segments.push(points.slice(segmentStart));
  const linePaths = segments.map((segment) => segment
    .map(([px, py], index) => `${index ? "L" : "M"}${px.toFixed(1)},${py.toFixed(1)}`).join(" "));
  const areaPaths = segments.map((segment, index) => {
    const line = linePaths[index];
    return `${line} L${segment.at(-1)[0].toFixed(1)},${baseline.toFixed(1)} L${segment[0][0].toFixed(1)},${baseline.toFixed(1)} Z`;
  });
  const ticks = [max, (max + min) / 2, 0, min].filter((value, index, all) => all.findIndex((item) => Math.abs(item - value) < 0.001) === index);

  const grid = ticks.map((tick) => `<g><line class="${tick === 0 ? "chart-zero" : "chart-gridline"}" x1="${margin.left}" y1="${y(tick)}" x2="${width - margin.right}" y2="${y(tick)}"></line><text class="chart-label" x="${margin.left - 8}" y="${y(tick) + 3}" text-anchor="end">${tick > 0 ? "+" : ""}${tick.toFixed(1)}%</text></g>`).join("");
  const labels = rows.map(({ release }, index) => index % 2 === 0 || index === rows.length - 1
    ? `<text class="chart-label" x="${x(index)}" y="${height - 4}" text-anchor="middle">${monthLabel(release.reference_month)}</text>` : "").join("");
  const circles = points.map(([px, py], index) => {
    const selected = rows[index].release.reference_month === state.selectedTraceMonth;
    const label = `${state.selectedCity} ${rows[index].release.reference_month}: 查看原始指数记录`;
    return `<circle class="chart-point${selected ? " is-selected" : ""}" cx="${px}" cy="${py}" r="3.4" tabindex="0" role="button" aria-pressed="${selected}" aria-label="${label}" data-row-index="${index}"><title>${rows[index].release.reference_month}: ${values[index] > 0 ? "+" : ""}${values[index].toFixed(1)}%</title></circle>`;
  }).join("");

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "chart-svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("role", "group");
  svg.setAttribute("aria-roledescription", "交互式折线图");
  svg.setAttribute("aria-label", `${state.selectedCity} ${rows[0].release.reference_month} 至 ${rows[rows.length - 1].release.reference_month} 官方二手住宅价格指数环比变化折线图`);
  svg.innerHTML = `<defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="#62d6b4" stop-opacity=".17"></stop><stop offset="100%" stop-color="#62d6b4" stop-opacity="0"></stop></linearGradient></defs>${grid}${areaPaths.map((area) => `<path class="chart-area" d="${area}"></path>`).join("")}${linePaths.map((line) => `<path class="chart-line" d="${line}"></path>`).join("")}${circles}${labels}`;
  wrap.replaceChildren(svg);
  svg.querySelectorAll(".chart-point").forEach((point) => {
    const selectPoint = () => {
      const row = rows[Number(point.dataset.rowIndex)];
      renderTrace(row.release, row.observation);
      svg.querySelectorAll(".chart-point").forEach((item) => {
        const selected = item === point;
        item.classList.toggle("is-selected", selected);
        item.setAttribute("aria-pressed", String(selected));
      });
      byId("source-trace").open = true;
    };
    point.addEventListener("click", selectPoint);
    point.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectPoint();
      }
    });
  });
}

// 标准化层 → 原 releases 结构适配器：
// 观测记录（A级，月度）按统计期聚合为"虚拟 release"，下游渲染逻辑零改动。
function standardizedToReleases(records) {
  const periods = new Map();
  for (const record of records) {
    const key = record.stat_period;
    if (!periods.has(key)) {
      periods.set(key, {
        reference_month: key,
        published_on: record.published_at || null,
        source: { url: record.source.url, table: record.source.evidence, name: record.source.name },
        unit: "previous_period=100",
        metric: "existing_residential_sale_price_index",
        series_type: "auxiliary_official_price_index",
        base_period_note: record.notes,      // 含基期断点说明，comparisonBaseKey 直接可用
        index_base_note: null,
        coverage_note: record.notes,
        repository_path: "data/standardized/nbs-price-index.json",
        observations: [],
      });
    }
    const release = periods.get(key);
    let observation = release.observations.find((item) => item.city === record.city);
    if (!observation) {
      observation = {
        city: record.city, reference_month: key,
        published_on: record.published_at || null,
        collected_at: record.collected_at || null,
        revision: record.revision,
        month_on_month_index: null, year_on_year_index: null, year_to_date_index: null,
      };
      release.observations.push(observation);
    }
    if (record.indicator === "resale_price_index_month_on_month") observation.month_on_month_index = record.value_raw;
    if (record.indicator === "resale_price_index_year_on_year") observation.year_on_year_index = record.value_raw;
    if (record.indicator === "resale_price_index_year_to_date") observation.year_to_date_index = record.value_raw;
  }
  return [...periods.values()].sort((a, b) => a.reference_month.localeCompare(b.reference_month));
}

async function loadReleases() {
  const response = await fetch(STANDARDIZED_URL, { cache: "no-store" });
  if (!response.ok) throw new Error(`标准化数据读取失败：${response.status}`);
  const records = await response.json();
  state.releases = standardizedToReleases(records);
  const expectedReleaseCount = state.releases.length;
  if (state.releases.length) {
    const observationCounts = new Map();
    for (const release of state.releases) {
      for (const observation of release.observations) {
        observationCounts.set(observation.city, (observationCounts.get(observation.city) || 0) + 1);
      }
    }
    const observedCities = new Set(observationCounts.keys());
    byId("index-coverage").textContent = `${observedCities.size} / ${CITIES.length}`;
    byId("city-hint").textContent = `${records.length} 条标准化观测记录 · 选择城市查看`;
    updateCityCoverage(observationCounts, expectedReleaseCount);
    renderSelectedCity();
    fetch(SUMMARY_URL, { cache: "no-store" }).then((r) => r.ok ? r.json() : null)
      .then((summary) => {
        if (!summary) return;
        document.querySelectorAll(".city-tile").forEach((tile) => {
          const sub = tileSubtitle(summary.cities?.[tile.dataset.city]);
          const node = tile.querySelector(".city-sub");
          if (node && sub) {
            node.textContent = sub;
            node.style.cssText = "display:block;font-size:11px;color:#8b949e;margin-top:2px;";
          }
        });
      })
      .catch(() => {});
  } else {
    updateCityCoverage(new Map(), expectedReleaseCount, true);
    byId("index-coverage").textContent = "— / 11";
    byId("latest-mom").textContent = "暂不可用";
    byId("latest-mom").classList.add("muted-value");
    byId("latest-mom").classList.remove("negative-value");
    byId("latest-period").textContent = "已保存数据无法读取";
    byId("chart-wrap").innerHTML = '<div class="chart-empty">标准化数据为空，请先运行 scripts/standardize_nbs.py</div>';
  }
}

renderCityControls();
loadReleases().catch((error) => {
  updateCityCoverage(new Map(), 0, true);
  byId("index-coverage").textContent = "— / 11";
  byId("latest-mom").textContent = "暂不可用";
  byId("latest-mom").classList.add("muted-value");
  byId("latest-mom").classList.remove("negative-value");
  byId("latest-period").textContent = "标准化数据无法读取";
  byId("chart-wrap").innerHTML = '<div class="chart-empty">数据读取失败，请确认已运行标准化入库且页面由网站或本地服务器打开</div>';
  byId("city-hint").textContent = error.message;
});
