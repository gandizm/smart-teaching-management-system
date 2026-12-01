// 检索条件、匹配结果和关联档案入口。

import { Api, state, loadPage, ensureCourses } from "../workspace.js";
import { esc, highlightText, metric } from "../ui.js";
import { openStudentDrawer } from "./students.js";
import { openTeacherDrawer } from "./teachers.js";

function resultCard(item, q) {
  const r = item.record;
  if (item.entity_type === "student") {
    const achs = (r.achievements || []).map((a) => `${a.level}${a.category}:${a.title}`).join("；");
    const mcs = (r.misconduct_records || []).map((x) => `${x.severity_label}:${x.description}`).join("；");
    return `
      <div class="inset-card stack-tight">
        <div class="record-heading">
          <div><span class="badge badge-info">学生</span> <strong>${highlightText(r.student_id, q)}</strong> · ${highlightText(r.name, q)} (${highlightText(r.class_name, q)})</div>
          <button class="btn btn-sm btn-outline btn-open-stu-search" data-sid="${esc(r.student_id)}">查看详情</button>
        </div>
        <div class="card-sub">GPA <strong>${r.gpa}</strong> · 均分 ${r.avg_score} · 出勤率 ${r.attendance_rate}% · ${esc(item.matched_field)}</div>
        ${achs ? `<div class="detail-text">成果 · ${highlightText(achs, q)}</div>` : ""}
        ${mcs ? `<div class="detail-text text-danger">不良记录 · ${highlightText(mcs, q)}</div>` : ""}
      </div>
    `;
  }
  if (item.entity_type === "teacher") {
    return `
      <div class="inset-card stack-tight">
        <div class="record-heading">
          <div><span class="badge badge-ok">教师</span> <strong>${highlightText(r.teacher_id, q)}</strong> · ${highlightText(r.name, q)} (${highlightText(r.title, q)})</div>
          <button class="btn btn-sm btn-outline btn-open-tea-search" data-tid="${esc(r.teacher_id)}">查看详情</button>
        </div>
        <div class="card-sub">任课 ${highlightText((r.course_names || []).join(" / "), q)} · 授课评价 <strong>${r.evaluation_score}</strong> 分 · ${esc(item.matched_field)}</div>
      </div>
    `;
  }
  return `
    <div class="inset-card stack-tight">
      <div><span class="badge badge-info">课程</span> <strong>${highlightText(r.course_id, q)}</strong> · ${highlightText(r.name, q)}</div>
      <div class="card-sub">${highlightText(r.description || "", q)}</div>
    </div>
  `;
}

export async function renderSearch() {
  const sf = state.searchState;
  const res = await loadPage("search", async () => {
    await ensureCourses();
    return Api.search(sf);
  });
  if (!res) return;
  const m = res.metrics;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">档案检索</h2>
          <div class="card-sub">精确查询使用哈希表，模糊查询使用 Trie 和 KMP，GPA 区间使用二分边界查找。</div>
        </div>
      </div>

      <div class="tabs">
        <button class="tab-btn ${sf.mode === "fuzzy" ? "active" : ""}" data-mode="fuzzy" aria-pressed="${sf.mode === 'fuzzy'}">模糊查找</button>
        <button class="tab-btn ${sf.mode === "exact" ? "active" : ""}" data-mode="exact" aria-pressed="${sf.mode === 'exact'}">精确查找</button>
        <button class="tab-btn ${sf.mode === "range" ? "active" : ""}" data-mode="range" aria-pressed="${sf.mode === 'range'}">GPA 区间</button>
      </div>

      <div class="filter-grid">
        ${
          sf.mode === "range"
            ? `
          <label class="form-field"><span>GPA 下限</span><input id="q-min-gpa" type="number" step="0.1" min="0" max="4" value="${esc(sf.min_gpa)}" /></label>
          <label class="form-field"><span>GPA 上限</span><input id="q-max-gpa" type="number" step="0.1" min="0" max="4" value="${esc(sf.max_gpa)}" /></label>
        `
            : `
          <label class="form-field">
            <span>检索词</span>
            <input id="q-text" aria-label="检索词" placeholder="${sf.mode === "exact" ? "学号、工号或课程号" : "姓名、课程或成果关键词"}" value="${esc(sf.query)}" />
          </label>
          <label class="form-field">
            <span>查询对象</span>
            <select id="q-target">
              <option value="all" ${sf.target === "all" ? "selected" : ""}>全部类型</option>
              <option value="student" ${sf.target === "student" ? "selected" : ""}>仅学生</option>
              <option value="teacher" ${sf.target === "teacher" ? "selected" : ""}>仅教师</option>
              <option value="course" ${sf.target === "course" ? "selected" : ""}>仅课程</option>
            </select>
          </label>
        `
        }
        <label class="form-field">
          <span>所属课程</span>
          <select id="q-course">
            <option value="">不限课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${sf.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
        </label>
        <button class="btn btn-primary" id="q-run-btn">查询</button>
      </div>

    </div>
    <div class="card stack">
      <div class="card-header">
        <h2 class="card-title">查找结果</h2>
        ${res.results.length > 40 ? '<span class="card-sub">显示前 40 条</span>' : ""}
      </div>
      <dl class="metric-list">
        ${metric("查找方法", m.algorithm)}
        ${metric("命中结果", `${m.hit_count} 条`)}
        ${metric("比较或访问", m.comparisons)}
        ${metric("耗时", `${m.elapsed_ms} ms`)}
      </dl>

      <div class="grid-2">
        ${
          res.results.length === 0
            ? `<div class="empty-state">没有匹配记录，可更换关键词、编号或 GPA 区间。</div>`
            : res.results
                .slice(0, 40)
                .map(item => resultCard(item, sf.mode === "fuzzy" ? sf.query : ""))
                .join("")
        }
      </div>
    </div>
  `;

  document.querySelectorAll(".tab-btn[data-mode]").forEach((btn) => {
    btn.onclick = () => {
      sf.mode = btn.dataset.mode;
      if (sf.mode === "exact" && sf.query === "算法") sf.query = "S2024001";
      renderSearch();
    };
  });

  document.getElementById("q-run-btn").onclick = () => {
    if (sf.mode === "range") {
      sf.min_gpa = document.getElementById("q-min-gpa").value;
      sf.max_gpa = document.getElementById("q-max-gpa").value;
    } else {
      sf.query = document.getElementById("q-text").value;
      sf.target = document.getElementById("q-target").value;
    }
    sf.course_id = document.getElementById("q-course").value;
    renderSearch();
  };

  document.querySelectorAll(".btn-open-stu-search").forEach((b) => (b.onclick = () => openStudentDrawer(b.dataset.sid)));
  document.querySelectorAll(".btn-open-tea-search").forEach((b) => (b.onclick = () => openTeacherDrawer(b.dataset.tid)));
}
