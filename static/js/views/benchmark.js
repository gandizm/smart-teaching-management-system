// 算法实验的参数、图表与实测数据。

import { Api, state } from "../workspace.js";
import { esc, toast, metric, emptyRow } from "../ui.js";

const Charts = window.SmartCharts;
const experimentNames = {
  sort: "排序算法对比",
  exact_search: "精确查找对比",
  fuzzy_search: "模糊匹配对比",
};

function resultRow(result, report) {
  let elapsed = `${result.elapsed_ms} ms`;
  let comparisons = result.comparisons?.toLocaleString() ?? "—";
  let detail;
  if (result.skipped) {
    elapsed = "已跳过";
    detail = `<span class="detail-text">${esc(result.note)}</span>`;
  } else if (report.benchmark_type === "exact_search") {
    elapsed = `${result.total_ms} ms（均 ${result.avg_us} μs）`;
    comparisons = `${result.avg_comparisons} 次/查`;
    const prep = result.build_ms > 0 ? ` · 预处理 ${result.build_ms} ms` : "";
    detail = `样本查询 ${report.queries} 次${prep}`;
  } else if (report.benchmark_type === "sort") {
    const stability = result.stable ? "稳定" : "不稳定";
    detail = `交换或移动 ${result.swaps.toLocaleString()} 次 · ${stability} · 空间 ${esc(result.space_complexity)}`;
  } else {
    const prep = result.build_ms > 0 ? ` · 建索引/预处理 ${result.build_ms} ms` : "";
    detail = `命中 ${result.hits} 条记录${prep}`;
  }
  return `
    <tr>
      <td class="record-key">${esc(result.label)}</td>
      <td><span class="badge badge-info">${esc(result.time_complexity)}</span></td>
      <td class="number-cell">${esc(elapsed)}</td>
      <td class="number-cell">${esc(comparisons)}</td>
      <td>${detail}</td>
    </tr>`;
}

export async function renderBenchmark() {
  const main = document.getElementById("main-content");
  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">实验参数</h2>
          <div class="card-sub">同一组样本用于比较各算法的耗时、比较次数和理论复杂度。</div>
        </div>
      </div>

      <div class="filter-grid experiment-filters">
        <label class="form-field">
          <span>实验类型</span>
          <select id="bm-type">
            ${Object.entries(experimentNames).map(([value, label]) =>
              `<option value="${value}" ${state.benchmarkType === value ? "selected" : ""}>${label}</option>`
            ).join("")}
          </select>
        </label>
        <label class="form-field">
          <span>样本规模</span>
          <select id="bm-scale">
            ${[100, 500, 1000, 2500, 5000].map((n) => `<option value="${n}" ${state.benchmarkScale === n ? "selected" : ""}>数据规模 N = ${n}</option>`).join("")}
          </select>
        </label>
        <label id="bm-keyword-field" class="form-field ${state.benchmarkType === "fuzzy_search" ? "" : "hidden"}">
          <span>匹配词</span>
          <input id="bm-kw" placeholder="模糊匹配关键词" value="${esc(state.benchmarkKeyword)}" />
        </label>
        <button class="btn btn-primary" id="bm-run-btn">运行实验</button>
      </div>
      <p class="hidden" id="bm-status" role="status"></p>
    </div>
    <section class="stack" id="bm-results" aria-label="实验结果"></section>
  `;

  const type = main.querySelector("#bm-type");
  const scale = main.querySelector("#bm-scale");
  const word = main.querySelector("#bm-kw");
  const wordField = main.querySelector("#bm-keyword-field");
  const runButton = main.querySelector("#bm-run-btn");
  const status = main.querySelector("#bm-status");
  const results = main.querySelector("#bm-results");
  type.onchange = () => {
    state.benchmarkType = type.value;
    wordField.classList.toggle("hidden", type.value !== "fuzzy_search");
  };
  scale.onchange = () => { state.benchmarkScale = Number(scale.value); };
  word.oninput = () => { state.benchmarkKeyword = word.value; };

  async function runExperiment(announceCompletion = true) {
    // 固定这次请求的参数，等结果时仍可编辑下一次实验。
    const params = { type: type.value, scale: Number(scale.value), keyword: word.value.trim() || "算法" };
    runButton.disabled = true;
    runButton.textContent = "运行中…";
    status.classList.add("hidden");
    try {
      const report = await Api.runBenchmark(params);
      if (!results.isConnected) return;
      renderResult(results, report);
      state.benchmarkCache = report;
      if (announceCompletion) toast("实验已完成", "success");
    } catch (error) {
      if (!results.isConnected) return;
      status.textContent = `实验失败：${error.message}`;
      status.classList.remove("hidden");
      status.classList.add("text-danger");
    } finally {
      // 旧页面的请求只影响旧按钮，切页后不会改动新的运行状态。
      runButton.disabled = false;
      runButton.textContent = "运行实验";
    }
  }

  runButton.onclick = () => runExperiment();
  if (state.benchmarkCache) renderResult(results, state.benchmarkCache);
  else await runExperiment(false);
}

function renderResult(results, res) {
  results.innerHTML = `
    <div class="card stack">
      <h2 class="card-title">${esc(experimentNames[res.benchmark_type])}结果</h2>
      <dl class="metric-list">
        ${metric("测试任务", res.target_description)}
        ${res.hash_stats ? metric("哈希表", `${res.hash_stats.capacity} 个桶 · 负载 ${res.hash_stats.load_factor} · 最长链 ${res.hash_stats.max_chain_length}`) : ""}
        ${res.trie_stats ? metric("Trie", `${res.trie_stats.node_count} 个节点 · ${res.trie_stats.word_count} 个词条 · 最大深度 ${res.trie_stats.max_depth}`) : ""}
      </dl>

    </div>

    <div class="grid-2">
      <div class="card stack">
        <h2 class="card-title">实测耗时（ms）</h2>
        <div class="chart-box" id="bm-chart-time"></div>
      </div>
      <div class="card stack">
        <h2 class="card-title">比较与访问次数</h2>
        <div class="chart-box" id="bm-chart-cmp"></div>
      </div>
    </div>


    <div class="card stack">
      <h2 class="card-title">算法明细</h2>
      <div class="table-wrap">
        <table class="table-details">
          <thead>
            <tr>
              <th scope="col">算法名称</th>
              <th scope="col">时间复杂度</th>
              <th class="number-cell" scope="col">耗时</th>
              <th class="number-cell" scope="col">比较/步数</th>
              <th scope="col">附加指标 / 说明</th>
            </tr>
          </thead>
          <tbody>
            ${res.results.map(result => resultRow(result, res)).join("") || emptyRow(5, "该实验暂无结果。")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  const activeItems = res.results.filter((r) => !r.skipped);
  const labels = activeItems.map((r) => r.label.split(" ")[0]);
  const times = activeItems.map((r) => (r.elapsed_ms !== undefined ? r.elapsed_ms : r.total_ms));
  const cmps = activeItems.map((r) => (r.comparisons !== undefined ? r.comparisons : r.avg_comparisons));

  Charts.drawBarChart(
    results.querySelector("#bm-chart-time"),
    labels,
    [{ name: "耗时 (ms)", data: times, color: "--chart-blue" }],
    { unit: " ms" }
  );
  Charts.drawBarChart(
    results.querySelector("#bm-chart-cmp"),
    labels,
    [{ name: res.benchmark_type === "exact_search" ? "平均比较次数" : "总比较次数", data: cmps, color: "--chart-sky" }]
  );

}
