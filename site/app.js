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
    button.innerHTML = `<span class="city-name"></span><span class="city-tier"></span><span class="city-coverage"></span>`;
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

function observationFor(release, city) {
  return release.observations.find((item) => item.city === city);
}

function updateCityCoverage(cities, unknown = false) {
  document.querySelectorAll(".city-tile").forEach((tile) => {
    const coverage = tile.querySelector(".city-coverage");
    const hasIndex = cities.has(tile.dataset.city);
    coverage.textContent = unknown ? "状态未知" : (hasIndex ? "70 城指数" : "不在 70 城调查");
    coverage.classList.toggle("coverage-unavailable", !unknown && !hasIndex);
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
  const change = latest.observation.month_on_month_index - 100;
  byId("latest-mom").textContent = `${change > 0 ? "+" : ""}${change.toFixed(1)}%`;
  byId("latest-mom").classList.remove("muted-value");
  byId("latest-mom").classList.toggle("negative-value", change < 0);
  const publishedLabel = latest.release.published_on ? ` · ${latest.release.published_on} 发布` : "";
  byId("latest-period").textContent = `${latest.release.reference_month} 统计期${publishedLabel} · 官方二手住宅价格指数环比`;
  byId("nbs-source").href = latest.release.source.url;
  byId("nbs-source").setAttribute("aria-label", `查看${latest.release.reference_month}国家统计局原始发布`);
  byId("series-range").textContent = `${observations[0].release.reference_month} — ${latest.release.reference_month} · ${observations.length} 期`;
  byId("chart-note").textContent = `${latest.release.coverage_note || "国家统计局 70 城调查；不含县。"} 指数不是成交单价或逐笔成交记录；图中月度变化按环比指数减 100 计算。`;
  drawChart(observations);
}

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
  const line = points.map(([px, py], index) => `${index ? "L" : "M"}${px.toFixed(1)},${py.toFixed(1)}`).join(" ");
  const baseline = y(0);
  const area = `${line} L${points.at(-1)[0].toFixed(1)},${baseline.toFixed(1)} L${points[0][0].toFixed(1)},${baseline.toFixed(1)} Z`;
  const ticks = [max, (max + min) / 2, 0, min].filter((value, index, all) => all.findIndex((item) => Math.abs(item - value) < 0.001) === index);

  const grid = ticks.map((tick) => `<g><line class="${tick === 0 ? "chart-zero" : "chart-gridline"}" x1="${margin.left}" y1="${y(tick)}" x2="${width - margin.right}" y2="${y(tick)}"></line><text class="chart-label" x="${margin.left - 8}" y="${y(tick) + 3}" text-anchor="end">${tick > 0 ? "+" : ""}${tick.toFixed(1)}%</text></g>`).join("");
  const labels = rows.map(({ release }, index) => index % 2 === 0 || index === rows.length - 1
    ? `<text class="chart-label" x="${x(index)}" y="${height - 4}" text-anchor="middle">${monthLabel(release.reference_month)}</text>` : "").join("");
  const circles = points.map(([px, py], index) => `<circle class="chart-point" cx="${px}" cy="${py}" r="3.4"><title>${rows[index].release.reference_month}: ${values[index] > 0 ? "+" : ""}${values[index].toFixed(1)}%</title></circle>`).join("");

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "chart-svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${state.selectedCity} ${rows[0].release.reference_month} 至 ${rows[rows.length - 1].release.reference_month} 官方二手住宅价格指数环比变化折线图`);
  svg.innerHTML = `<defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="#62d6b4" stop-opacity=".17"></stop><stop offset="100%" stop-color="#62d6b4" stop-opacity="0"></stop></linearGradient></defs>${grid}<path class="chart-area" d="${area}"></path><path class="chart-line" d="${line}"></path>${circles}${labels}`;
  wrap.replaceChildren(svg);
}

async function loadReleases() {
  const response = await fetch("releases.json", { cache: "no-store" });
  if (!response.ok) throw new Error(`数据目录读取失败：${response.status}`);
  const catalog = await response.json();
  const loaded = await Promise.allSettled(catalog.releases.map(async (path) => {
    const result = await fetch(path, { cache: "no-store" });
    if (!result.ok) throw new Error(`${path}: ${result.status}`);
    return result.json();
  }));
  state.releases = loaded.filter((item) => item.status === "fulfilled").map((item) => item.value);
  if (state.releases.length) {
    const observedCities = new Set(state.releases.flatMap((release) => release.observations.map((item) => item.city)));
    byId("index-coverage").textContent = `${observedCities.size} / ${CITIES.length}`;
    byId("city-hint").textContent = `${state.releases.length} 期官方辅助指数 · 选择城市查看`;
    updateCityCoverage(observedCities);
    renderSelectedCity();
  } else {
    updateCityCoverage(new Set(), true);
    byId("index-coverage").textContent = "— / 11";
    byId("latest-mom").textContent = "暂不可用";
    byId("latest-mom").classList.add("muted-value");
    byId("latest-mom").classList.remove("negative-value");
    byId("latest-period").textContent = "已保存数据无法读取";
    byId("chart-wrap").innerHTML = '<div class="chart-empty">月度数据读取失败，请查看仓库数据检查记录</div>';
  }
  if (loaded.some((item) => item.status === "rejected")) {
    byId("city-hint").textContent += ` · ${loaded.filter((item) => item.status === "rejected").length} 份记录未能读取`;
  }
}

renderCityControls();
loadReleases().catch((error) => {
  updateCityCoverage(new Set(), true);
  byId("index-coverage").textContent = "— / 11";
  byId("latest-mom").textContent = "暂不可用";
  byId("latest-mom").classList.add("muted-value");
  byId("latest-mom").classList.remove("negative-value");
  byId("latest-period").textContent = "辅助指数目录无法读取";
  byId("chart-wrap").innerHTML = '<div class="chart-empty">数据目录读取失败，请确认页面由网站或本地服务器打开</div>';
  byId("city-hint").textContent = error.message;
});
