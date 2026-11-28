// 教师名册、教学工作量和活动登记。

import { Api, state, loadPage, ensureCourses, initRoleOptions } from "../workspace.js";
import { esc, openModal, closeModal, openDrawer, toast, metric, emptyRow } from "../ui.js";

export async function renderTeachers() {
  const f = state.teacherFilters;
  const data = await loadPage("teachers", async () => {
    await ensureCourses();
    return Api.getTeachers(f);
  });
  if (!data) return;
  const m = data.metrics;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">教师名册</h2>
          <div class="card-sub">可按课程、评价、教学工作量和批改答疑情况筛选排序。</div>
        </div>
        <button class="btn btn-primary" id="btn-new-teacher">新增教师</button>
      </div>

      <div class="filter-grid teacher-filters">
        <label class="form-field">
          <span>任教课程</span>
          <select id="t-course">
            <option value="">全部课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${f.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
        </label>
        <label class="form-field">
          <span>排序依据</span>
          <select id="t-sort">
            <option value="evaluation" ${f.sort_by === "evaluation" ? "selected" : ""}>按授课效果评价</option>
            <option value="course" ${f.sort_by === "course" ? "selected" : ""}>按任教课程分组</option>
            <option value="workload" ${f.sort_by === "workload" ? "selected" : ""}>按综合教学工作量</option>
            <option value="homework" ${f.sort_by === "homework" ? "selected" : ""}>按批改作业份数</option>
            <option value="qa" ${f.sort_by === "qa" ? "selected" : ""}>按答疑辅导人次</option>
            <option value="id" ${f.sort_by === "id" ? "selected" : ""}>按教师工号</option>
          </select>
        </label>
        <label class="form-field">
          <span>排列顺序</span>
          <select id="t-order">
            <option value="desc" ${f.order === "desc" ? "selected" : ""}>降序 (从高到低)</option>
            <option value="asc" ${f.order === "asc" ? "selected" : ""}>升序 (从低到高)</option>
          </select>
        </label>
        <label class="form-field">
          <span>排序算法</span>
          <select id="t-algo">
            <option value="merge" ${f.algorithm === "merge" ? "selected" : ""}>手写归并排序 (稳定)</option>
            <option value="quick" ${f.algorithm === "quick" ? "selected" : ""}>手写三路快排</option>
            <option value="heap" ${f.algorithm === "heap" ? "selected" : ""}>手写堆排序</option>
          </select>
        </label>
        <label class="form-field">
          <span>工号或姓名</span>
          <input id="t-kw" placeholder="输入工号或姓名" value="${esc(f.keyword)}" />
        </label>
        <button class="btn btn-primary" id="t-apply-btn">筛选并排序</button>
      </div>

      <dl class="metric-list">
        ${metric("排序算法", m.algorithm_label)}
        ${metric("顺序", f.order === "asc" ? "升序" : "降序")}
        ${metric("耗时", `${m.elapsed_ms} ms`)}
        ${metric("比较次数", m.comparisons)}
        ${metric("交换或移动", m.swaps)}
        ${metric("匹配教师", `${m.count} 人`)}
      </dl>

      <div class="table-wrap">
        <table class="table-wide">
          <thead>
            <tr>
              <th scope="col">工号</th>
              <th scope="col">姓名 / 职称</th>
              <th scope="col">任教课程</th>
              <th class="number-cell" scope="col">授课评价</th>
              <th class="number-cell" scope="col">授课学时</th>
              <th class="number-cell" scope="col">批改作业</th>
              <th class="number-cell" scope="col">答疑人次</th>
              <th class="number-cell" scope="col">所带学生</th>
              <th scope="col">操作</th>
            </tr>
          </thead>
          <tbody>
            ${data.items
              .map(
                (t) => `
              <tr>
                <td class="record-key">${esc(t.teacher_id)}</td>
                <td>${esc(t.name)}<div class="card-sub">${esc(t.title)}</div></td>
                <td>${t.course_names.map(esc).join("、") || "—"}</td>
                <td class="number-cell"><strong class="score-value">${t.evaluation_score}</strong> 分</td>
                <td class="number-cell">${t.teaching_hours} 学时</td>
                <td class="number-cell">${t.homework_graded_total} 份<div class="card-sub">${t.homework_batches} 批</div></td>
                <td class="number-cell">${t.qa_students_total} 人次<div class="card-sub">${t.qa_count} 次</div></td>
                <td class="number-cell">${t.student_count} 人</td>
                <td><button class="btn btn-sm btn-outline btn-open-teacher" data-tid="${esc(t.teacher_id)}">教学档案</button></td>
              </tr>
            `
              )
              .join("") || emptyRow(9, "没有符合筛选条件的教师。")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  const applyTeacherFilters = () => {
    f.course_id = document.getElementById("t-course").value;
    f.sort_by = document.getElementById("t-sort").value;
    f.order = document.getElementById("t-order").value;
    f.algorithm = document.getElementById("t-algo").value;
    f.keyword = document.getElementById("t-kw").value;
    renderTeachers();
  };
  document.getElementById("t-apply-btn").onclick = applyTeacherFilters;
  ["t-course", "t-sort", "t-order", "t-algo"].forEach((id) => {
    document.getElementById(id).onchange = applyTeacherFilters;
  });
  document.getElementById("t-kw").onkeydown = (e) => {
    if (e.key === "Enter") applyTeacherFilters();
  };

  document.querySelectorAll(".btn-open-teacher").forEach((btn) => {
    btn.onclick = () => openTeacherDrawer(btn.dataset.tid);
  });

  document.getElementById("btn-new-teacher").onclick = () => {
    openModal(
      "新增教师",
      `
      <form id="form-new-teacher" class="form-grid">
        <div class="form-field"><label for="form-new-teacher-teacher-id">工号 *</label><input id="form-new-teacher-teacher-id" name="teacher_id" placeholder="如 T1099" required /></div>
        <div class="form-field"><label for="form-new-teacher-name">姓名 *</label><input id="form-new-teacher-name" name="name" required /></div>
        <div class="form-field"><label for="form-new-teacher-title">职称</label><select id="form-new-teacher-title" name="title"><option>教授</option><option>副教授</option><option selected>讲师</option></select></div>
        <div class="form-field"><label for="form-new-teacher-course-id">主讲课程</label><select id="form-new-teacher-course-id" name="course_id">${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}</select></div>
        <div class="form-field"><label for="form-new-teacher-evaluation-score">授课评价初值</label><input id="form-new-teacher-evaluation-score" name="evaluation_score" type="number" step="0.1" value="89.5" /></div>
        <div class="form-actions"><button type="submit" class="btn btn-primary">创建教师</button></div>
      </form>
    `
    );
    document.getElementById("form-new-teacher").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const obj = Object.fromEntries(fd.entries());
      obj.course_ids = [obj.course_id];
      try {
        await Api.addTeacher(obj);
        closeModal();
        toast("教师添加成功", "success");
        renderTeachers();
        initRoleOptions();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  };
}

export async function openTeacherDrawer(tid) {
  try {
    const t = await Api.getTeacher(tid);
    const courseOpts = (t.course_ids || []).map((cid) => `<option value="${esc(cid)}">${esc(cid)}</option>`).join("");
    openDrawer(
      `教师工作台 · ${t.name} (${t.teacher_id})`,
      `
      <div class="card stack-tight">
        <div class="record-heading">
          <span class="item-title">${esc(t.title)} · ${esc(t.department)}</span>
          <span class="badge badge-info">授课效果 ${t.evaluation_score} 分</span>
        </div>
        <dl class="metric-list">
          ${metric("授课", `${t.teaching_hours} 学时`)}
          ${metric("作业批改", `${t.homework_graded_total} 份`)}
          ${metric("答疑", `${t.qa_students_total} 人次`)}
          ${metric("所带学生", `${t.student_count} 人`)}
        </dl>
        <p class="detail-text">邮箱 · ${esc(t.email)}　电话 · ${esc(t.phone)}</p>
      </div>

      <div class="card stack">
        <h3 class="item-title">登记授课记录</h3>
        <form id="form-teaching" class="form-grid">
          <div class="form-field"><label for="form-teaching-course-id">课程</label><select id="form-teaching-course-id" name="course_id">${courseOpts}</select></div>
          <div class="form-field"><label for="form-teaching-hours">学时</label><input id="form-teaching-hours" name="hours" type="number" min="1" max="8" value="2" /></div>
          <div class="form-field field-wide"><label for="form-teaching-topic">授课主题 *</label><input id="form-teaching-topic" name="topic" placeholder="如：手写平衡二叉树与红黑树剖析" required /></div>
          <div class="form-actions"><button type="submit" class="btn btn-sm btn-primary">保存授课记录</button></div>
        </form>
      </div>

      <div class="card stack">
        <h3 class="item-title">登记作业批改</h3>
        <form id="form-hw" class="form-grid">
          <div class="form-field"><label for="form-hw-course-id">课程</label><select id="form-hw-course-id" name="course_id">${courseOpts}</select></div>
          <div class="form-field"><label for="form-hw-graded-count">批改份数</label><input id="form-hw-graded-count" name="graded_count" type="number" min="1" value="24" /></div>
          <div class="form-field"><label for="form-hw-avg-score">本次均分</label><input id="form-hw-avg-score" name="avg_score" type="number" step="0.1" value="86.5" /></div>
          <div class="form-field"><label for="form-hw-title">作业名称 *</label><input id="form-hw-title" name="title" placeholder="如：第三次实验作业" required /></div>
          <div class="form-actions"><button type="submit" class="btn btn-sm btn-primary">保存批改记录</button></div>
        </form>
      </div>

      <div class="card stack">
        <h3 class="item-title">登记答疑 / 辅导记录</h3>
        <form id="form-qa" class="form-grid">
          <div class="form-field"><label for="form-qa-course-id">课程</label><select id="form-qa-course-id" name="course_id">${courseOpts}</select></div>
          <div class="form-field"><label for="form-qa-student-count">辅导人数</label><input id="form-qa-student-count" name="student_count" type="number" min="1" value="8" /></div>
          <div class="form-field"><label for="form-qa-duration-minutes">时长(分钟)</label><input id="form-qa-duration-minutes" name="duration_minutes" type="number" min="10" value="60" /></div>
          <div class="form-field"><label for="form-qa-topic">答疑主题 *</label><input id="form-qa-topic" name="topic" placeholder="如：KMP next数组与快排稳定性答疑" required /></div>
          <div class="form-actions"><button type="submit" class="btn btn-sm btn-primary">保存答疑记录</button></div>
        </form>
      </div>

      <div class="card stack">
        <h3 class="item-title">近期教学记录</h3>
        <div class="card-sub"><strong>授课记录 (${t.teaching_sessions.length})：</strong></div>
        ${t.teaching_sessions.slice(0, 5).map((s) => `<div class="record-row">[${esc(s.date)}] ${esc(s.course_id)} · ${esc(s.topic)} (${s.hours}学时)</div>`).join("")}
        <div class="card-sub history-heading"><strong>作业批改 (${t.homework_reviews.length})：</strong></div>
        ${t.homework_reviews.slice(0, 5).map((h) => `<div class="record-row">[${esc(h.date)}] ${esc(h.course_id)} · ${esc(h.title)} (${h.graded_count}份 · 均分${h.avg_score})</div>`).join("")}
        <div class="card-sub history-heading"><strong>答疑辅导 (${t.qa_sessions.length})：</strong></div>
        ${t.qa_sessions.slice(0, 5).map((q) => `<div class="record-row">[${esc(q.date)}] ${esc(q.course_id)} · ${esc(q.topic)} (${q.student_count}人 · ${q.duration_minutes}分钟)</div>`).join("")}
      </div>
    `
    );

    document.getElementById("form-teaching").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addTeachingSession(tid, Object.fromEntries(new FormData(e.target).entries()));
        toast("授课记录已登记", "success");
        openTeacherDrawer(tid);
        if (state.currentView === "teachers") renderTeachers();
      } catch (err) {
        toast(err.message, "error");
      }
    };
    document.getElementById("form-hw").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addHomeworkReview(tid, Object.fromEntries(new FormData(e.target).entries()));
        toast("作业批改记录已登记", "success");
        openTeacherDrawer(tid);
        if (state.currentView === "teachers") renderTeachers();
      } catch (err) {
        toast(err.message, "error");
      }
    };
    document.getElementById("form-qa").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addQaSession(tid, Object.fromEntries(new FormData(e.target).entries()));
        toast("答疑辅导记录已登记", "success");
        openTeacherDrawer(tid);
        if (state.currentView === "teachers") renderTeachers();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  } catch (err) {
    toast(err.message, "error");
  }
}
