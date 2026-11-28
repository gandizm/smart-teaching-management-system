// 备份、表格交换、数据结构状态与操作日志。

import { Api, loadPage, initRoleOptions, refreshInboxBadge, state } from "../workspace.js";
import { esc, toast, emptyRow } from "../ui.js";

async function refreshAfterImport() {
  state.courses = [];
  await Promise.all([initRoleOptions(), refreshInboxBadge(), renderIO()]);
}

export async function renderIO() {
  const data = await loadPage("io", () => Api.getLogs());
  if (!data) return;
  const ds = data.ds_stats;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="grid-2">
      <div class="card stack">
        <h2 class="card-title">导入与导出</h2>
        <div class="card-sub">JSON 用于完整备份与恢复。CSV 以 UTF-8-SIG 编码，可用 Excel 打开。</div>
        <div class="toolbar">
          <a class="btn btn-primary" href="/api/io/export/json" download>导出 JSON 备份</a>
          <a class="btn btn-outline" href="/api/io/export/csv/students" download>学生 CSV</a>
          <a class="btn btn-outline" href="/api/io/export/csv/teachers" download>教师 CSV</a>
          <a class="btn btn-outline" href="/api/io/export/csv/grades" download>成绩 CSV</a>
        </div>

        <div class="section-block stack-tight">
          <h3 class="item-title">恢复备份</h3>
          <div class="file-actions">
            <input type="file" id="io-json-file" aria-label="选择 JSON 备份" accept=".json" />
            <button class="btn btn-sm btn-primary" id="io-json-btn">恢复 JSON 备份</button>
          </div>
        </div>
        <div class="section-block stack-tight">
          <h3 class="item-title">CSV 增量导入</h3>
          <div class="toolbar">
            <label for="io-csv-type" class="field-label">导入对象</label>
            <select id="io-csv-type">
              <option value="students">学生档案 CSV</option>
              <option value="grades">课程成绩 CSV</option>
            </select>
          </div>
          <div class="file-actions">
            <input type="file" id="io-csv-file" aria-label="选择 CSV 文件" accept=".csv" />
            <button class="btn btn-sm btn-primary" id="io-csv-btn">导入 CSV</button>
          </div>
        </div>

        <div class="section-block">
          <button class="btn btn-danger" id="io-reset-btn">恢复初始演示数据</button>
        </div>
      </div>

      <div class="card stack">
        <h2 class="card-title">数据结构运行状态</h2>
        <div class="structure-grid">
          <div class="inset-card stack-tight">
            <h3 class="item-title">学生哈希表</h3>
            <span class="structure-type">HashTable</span>
            <div class="card-sub">元素 ${ds.student_hash_table.size} / 桶容量 ${ds.student_hash_table.capacity}</div>
            <div class="card-sub">负载因子 ${ds.student_hash_table.load_factor} · 碰撞 ${ds.student_hash_table.collisions} · 最长链 ${ds.student_hash_table.max_chain_length}</div>
          </div>
          <div class="inset-card stack-tight">
            <h3 class="item-title">前缀树</h3>
            <span class="structure-type">Trie</span>
            <div class="card-sub">树节点 ${ds.search_trie.node_count} 个</div>
            <div class="card-sub">索引词条 ${ds.search_trie.word_count} · 最大深度 ${ds.search_trie.max_depth}</div>
          </div>
          <div class="inset-card stack-tight">
            <h3 class="item-title">邻接表</h3>
            <span class="structure-type">AdjacencyGraphIndex</span>
            <div class="card-sub">课程↔教师边 ${ds.graph_index.teacher_course_edges} 条</div>
            <div class="card-sub">课程↔学生边 ${ds.graph_index.student_course_edges} 条 · 有向边 ${ds.graph_index.total_directed_edges}</div>
          </div>
          <div class="inset-card stack-tight">
            <h3 class="item-title">审计链表</h3>
            <span class="structure-type">DoublyLinkedList</span>
            <div class="card-sub">当前日志节点 ${ds.audit_linked_list.size} / ${ds.audit_linked_list.max_size}</div>
            <div class="card-sub">头尾哨兵 O(1) 写入与淘汰</div>
          </div>
        </div>
      </div>
    </div>

    <div class="card stack">
      <div class="card-header">
        <div><h2 class="card-title">操作日志</h2><p class="card-sub">按双向链表从最新记录向前读取。</p></div>
      </div>
      <div class="table-wrap">
        <table class="table-details">
          <thead><tr><th scope="col">时间</th><th scope="col">操作者</th><th scope="col">动作类型</th><th scope="col">详细描述</th></tr></thead>
          <tbody>
            ${data.logs
              .map(
                (l) => `
              <tr>
                <td>${esc(l.timestamp)}</td>
                <td><strong>${esc(l.actor)}</strong></td>
                <td><span class="badge badge-info">${esc(l.action)}</span></td>
                <td>${esc(l.detail)}</td>
              </tr>
            `
              )
              .join("") || emptyRow(4, "暂无操作日志。")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("io-json-btn").onclick = async () => {
    const f = document.getElementById("io-json-file").files[0];
    if (!f) return toast("请先选择 JSON 文件", "error");
    try {
      await Api.importJsonFile(f);
      toast("JSON 数据恢复成功", "success");
      await refreshAfterImport();
    } catch (err) {
      toast(err.message, "error");
    }
  };

  document.getElementById("io-csv-btn").onclick = async () => {
    const f = document.getElementById("io-csv-file").files[0];
    const entity = document.getElementById("io-csv-type").value;
    if (!f) return toast("请先选择 CSV 文件", "error");
    try {
      const res = await Api.importCsvFile(entity, f);
      toast(`CSV 导入完成：新增 ${res.created} 条，更新 ${res.updated} 条`, "success");
      await refreshAfterImport();
    } catch (err) {
      toast(err.message, "error");
    }
  };

  document.getElementById("io-reset-btn").onclick = async () => {
    try {
      await Api.resetDemo();
      toast("已恢复初始演示数据", "success");
      await refreshAfterImport();
    } catch (err) {
      toast(err.message, "error");
    }
  };
}
