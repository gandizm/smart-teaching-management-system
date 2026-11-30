// 学生名册、成绩录入、考勤和综合档案。

import { Api, state, loadPage, ensureCourses, initRoleOptions } from "../workspace.js";
import { esc, openModal, closeModal, openDrawer, toast, riskBadge, misconductBadge, metric, emptyRow } from "../ui.js";

const secondaryLabels = { gpa: "GPA", achievement: "成果分", misconduct: "不良等级" };

export async function renderStudents() {
  const f = state.studentFilters;
  const data = await loadPage("students", async () => {
    await ensureCourses();
    return Api.getStudents(f);
  });
  if (!data) return;
  const m = data.metrics;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">学生名册</h2>
          <div class="card-sub">按主、次关键字排序。从成绩档案可录入分数、登记考勤和维护综合记录。</div>
        </div>
        <div class="toolbar">
          ${f.teacher_id ? `<button class="btn btn-sm btn-outline" id="s-clear-tid">清除教师筛选 (${esc(f.teacher_id)})</button>` : ""}
          <button class="btn btn-primary" id="btn-new-student">新增学生</button>
        </div>
      </div>

      <div class="filter-grid">
        <label class="form-field">
          <span>选修课程</span>
          <select id="s-course">
            <option value="">全部课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${f.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
        </label>
        <label class="form-field">
          <span>主排序</span>
          <select id="s-sort">
            <option value="gpa" ${f.sort_by === "gpa" ? "selected" : ""}>学习绩点 (GPA)</option>
            <option value="course_score" ${f.sort_by === "course_score" ? "selected" : ""}>课程总评成绩</option>
            <option value="misconduct" ${f.sort_by === "misconduct" ? "selected" : ""}>不良记录严重程度</option>
            <option value="achievement" ${f.sort_by === "achievement" ? "selected" : ""}>获奖竞赛加权分</option>
            <option value="attendance" ${f.sort_by === "attendance" ? "selected" : ""}>出勤率</option>
            <option value="warning" ${f.sort_by === "warning" ? "selected" : ""}>学业预警风险分</option>
            <option value="course" ${f.sort_by === "course" ? "selected" : ""}>按课程分组</option>
            <option value="id" ${f.sort_by === "id" ? "selected" : ""}>学号</option>
          </select>
        </label>
        <label class="form-field">
          <span>次关键字</span>
          <select id="s-sort2" title="当主排序数值相同时，按次关键字作为第二排序条件">
            <option value="none" ${f.secondary_sort === "none" ? "selected" : ""}>按学号</option>
            <option value="gpa" ${f.secondary_sort === "gpa" ? "selected" : ""}>GPA</option>
            <option value="achievement" ${f.secondary_sort === "achievement" ? "selected" : ""}>成果分</option>
            <option value="misconduct" ${f.secondary_sort === "misconduct" ? "selected" : ""}>不良等级</option>
          </select>
        </label>
        <label class="form-field">
          <span>排列顺序</span>
          <select id="s-order">
            <option value="desc" ${f.order === "desc" ? "selected" : ""}>降序</option>
            <option value="asc" ${f.order === "asc" ? "selected" : ""}>升序</option>
          </select>
        </label>
        <label class="form-field">
          <span>排序算法</span>
          <select id="s-algo">
            <option value="merge" ${f.algorithm === "merge" ? "selected" : ""}>归并排序 (稳定)</option>
            <option value="quick" ${f.algorithm === "quick" ? "selected" : ""}>迭代三路快排</option>
            <option value="heap" ${f.algorithm === "heap" ? "selected" : ""}>原地堆排序</option>
          </select>
        </label>
        <label class="form-field">
          <span>不良记录</span>
          <select id="s-mc">
            <option value="" ${f.has_misconduct === "" ? "selected" : ""}>不良记录：全部</option>
            <option value="true" ${f.has_misconduct === "true" ? "selected" : ""}>仅看有不良记录</option>
            <option value="false" ${f.has_misconduct === "false" ? "selected" : ""}>仅看无不良记录</option>
          </select>
        </label>
        <label class="form-field">
          <span>关键词</span>
          <input id="s-kw" placeholder="输入姓名、学号或奖项" value="${esc(f.keyword)}" />
        </label>
        <button class="btn btn-primary" id="s-apply-btn">应用排序</button>
      </div>

      <dl class="metric-list">
        ${metric("排序算法", m.algorithm_label)}
        ${metric("顺序", f.order === "asc" ? "升序" : "降序")}
        ${f.secondary_sort !== "none" ? metric("次关键字", secondaryLabels[f.secondary_sort]) : ""}
        ${metric("耗时", `${m.elapsed_ms} ms`)}
        ${metric("比较次数", m.comparisons)}
        ${metric("交换或移动", m.swaps)}
        ${metric("匹配学生", `${m.count} 人`)}
      </dl>

      <div class="table-wrap">
        <table class="table-wide">
          <thead>
            <tr>
              <th scope="col">学号</th>
              <th scope="col">姓名 / 班级</th>
              <th scope="col">选修课程</th>
              <th class="number-cell" scope="col">GPA</th>
              <th class="number-cell" scope="col">均分</th>
              <th class="number-cell" scope="col">出勤率</th>
              <th scope="col">不良记录等级</th>
              <th class="number-cell" scope="col">获奖竞赛分</th>
              <th scope="col">预警状态</th>
              <th scope="col">操作</th>
            </tr>
          </thead>
          <tbody>
            ${data.items
              .map(
                (s) => `
              <tr>
                <td class="record-key">${esc(s.student_id)}</td>
                <td>${esc(s.name)}<div class="card-sub">${esc(s.class_name)}</div></td>
                <td><div class="tag-list">${s.enrollments.map(e => `<span class="badge badge-muted" title="${esc(e.course_name)}">${esc(e.course_id)} · ${e.final_score}</span>`).join("")}</div></td>
                <td class="number-cell"><strong class="score-value">${Number(s.gpa).toFixed(2)}</strong></td>
                <td class="number-cell">${s.avg_score}</td>
                <td class="number-cell">${s.attendance_rate}%</td>
                <td>${misconductBadge(s.max_misconduct_severity)}</td>
                <td class="number-cell">${s.achievement_score > 0 ? `<span class="badge badge-ok">+${s.achievement_score} (${s.achievement_count}项)</span>` : "-"}</td>
                <td>${riskBadge(s.warning_level, s.warning_score)}</td>
                <td><button class="btn btn-sm btn-outline btn-open-student" data-sid="${esc(s.student_id)}">成绩档案</button></td>
              </tr>
            `
              )
              .join("") || emptyRow(10, "没有符合筛选条件的学生。")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  if (document.getElementById("s-clear-tid")) {
    document.getElementById("s-clear-tid").onclick = () => {
      f.teacher_id = "";
      renderStudents();
    };
  }

  const applyStudentFilters = () => {
    f.course_id = document.getElementById("s-course").value;
    f.sort_by = document.getElementById("s-sort").value;
    f.secondary_sort = document.getElementById("s-sort2").value;
    f.order = document.getElementById("s-order").value;
    f.algorithm = document.getElementById("s-algo").value;
    f.has_misconduct = document.getElementById("s-mc").value;
    f.keyword = document.getElementById("s-kw").value;
    renderStudents();
  };
  document.getElementById("s-apply-btn").onclick = applyStudentFilters;
  ["s-course", "s-sort", "s-sort2", "s-order", "s-algo", "s-mc"].forEach((id) => {
    document.getElementById(id).onchange = applyStudentFilters;
  });
  document.getElementById("s-kw").onkeydown = (e) => {
    if (e.key === "Enter") applyStudentFilters();
  };

  document.querySelectorAll(".btn-open-student").forEach((btn) => {
    btn.onclick = () => openStudentDrawer(btn.dataset.sid);
  });

  document.getElementById("btn-new-student").onclick = () => {
    openModal(
      "新增学生档案",
      `
      <form id="form-new-student" class="form-grid">
        <div class="form-field"><label for="form-new-student-student-id">学号 *</label><input id="form-new-student-student-id" name="student_id" placeholder="如 S2024999" required /></div>
        <div class="form-field"><label for="form-new-student-name">姓名 *</label><input id="form-new-student-name" name="name" required /></div>
        <div class="form-field"><label for="form-new-student-class-name">班级</label><input id="form-new-student-class-name" name="class_name" value="计科2401" /></div>
        <div class="form-field"><label for="form-new-student-course-id">初始选修课程</label><select id="form-new-student-course-id" name="course_id">${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}</select></div>
        <div class="form-actions"><button type="submit" class="btn btn-primary">创建学生</button></div>
      </form>
    `
    );
    document.getElementById("form-new-student").onsubmit = async (e) => {
      e.preventDefault();
      const obj = Object.fromEntries(new FormData(e.target).entries());
      obj.course_ids = [obj.course_id];
      try {
        await Api.addStudent(obj);
        closeModal();
        toast("学生档案已添加", "success");
        renderStudents();
        initRoleOptions();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  };
}

export async function openStudentDrawer(sid) {
  try {
    const s = await Api.getStudent(sid);
    const courseOpts = s.enrollments.map((e) => `<option value="${esc(e.course_id)}">${esc(e.course_id)} ${esc(e.course_name)}</option>`).join("");
    openDrawer(
      `学生档案 · ${s.name} (${s.student_id})`,
      `
      <div class="card stack-tight">
        <div class="record-heading">
          <span class="item-title">${esc(s.class_name)} · ${esc(s.major)}</span>
          <div>${riskBadge(s.warning_level, s.warning_score)}</div>
        </div>
        <dl class="metric-list">
          ${metric("GPA", Number(s.gpa).toFixed(2))}
          ${metric("平均总评", s.avg_score)}
          ${metric("出勤率", `${s.attendance_rate}%`)}
        </dl>
        <p class="detail-text">邮箱 · ${esc(s.email)}</p>
        ${s.warning_reasons.length ? `<div class="detail-text text-danger">预警触发原因：${s.warning_reasons.map(esc).join("；")}</div>` : ""}
      </div>

      <div class="card stack">
        <h3 class="item-title">成绩录入与总评</h3>
        <p class="card-sub">按课程修改作业和期末分数，保存后同步重算总评与 GPA。</p>
        <div class="table-wrap">
          <table class="table-details">
            <thead><tr><th scope="col">课程</th><th class="number-cell" scope="col">考勤</th><th class="number-cell" scope="col">作业</th><th class="number-cell" scope="col">平时</th><th class="number-cell" scope="col">期末</th><th class="number-cell" scope="col">总评</th><th scope="col">操作</th></tr></thead>
            <tbody>
              ${s.enrollments
                .map(
                  (e) => `
                <tr>
                  <td><strong>${esc(e.course_id)}</strong><div class="card-sub">${esc(e.course_name)} (${esc(e.teacher_name)})</div></td>
                  <td class="number-cell">${e.attendance_score}</td>
                  <td class="number-cell"><input class="score-input" name="homework_score" aria-label="${esc(e.course_id)} 作业分" type="number" min="0" max="100" step="0.1" value="${e.homework_score}" id="g-hw-${esc(e.course_id)}" /></td>
                  <td class="number-cell"><strong>${e.regular_score}</strong></td>
                  <td class="number-cell"><input class="score-input" name="exam_score" aria-label="${esc(e.course_id)} 期末分" type="number" min="0" max="100" step="0.1" value="${e.exam_score}" id="g-ex-${esc(e.course_id)}" /></td>
                  <td class="number-cell"><strong>${e.final_score}</strong><div class="card-sub">GP ${e.grade_point}</div></td>
                  <td><button class="btn btn-sm btn-primary btn-save-grade" data-cid="${esc(e.course_id)}">保存</button></td>
                </tr>
              `
                )
                .join("") || emptyRow(7, "该学生尚无选课成绩。")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card stack">
        <h3 class="item-title">考勤登记</h3>
        <form id="form-att" class="form-grid">
          <div class="form-field"><label for="form-att-course-id">课程</label><select id="form-att-course-id" name="course_id">${courseOpts}</select></div>
          <div class="form-field"><label for="form-att-status">状态</label><select id="form-att-status" name="status"><option>出勤</option><option>迟到</option><option>请假</option><option>缺勤</option></select></div>
          <div class="form-field"><label for="form-att-remark">备注</label><input id="form-att-remark" name="remark" value="课堂随堂点名" /></div>
          <div class="toolbar"><button type="submit" class="btn btn-sm btn-primary">登记考勤</button></div>
        </form>
        <div class="attendance-history">
          ${s.attendance_records.slice(0, 8).map((a) => `<span class="badge ${a.status === "缺勤" ? "badge-danger" : a.status === "迟到" ? "badge-warn" : "badge-muted"}">${esc(a.date)} ${esc(a.course_id)} ${esc(a.status)}</span>`).join("")}
        </div>
      </div>

      <div class="grid-2">
        <div class="card stack">
          <h3 class="item-title">不良记录管理</h3>
          <form id="form-mc" class="form-grid">
            <div class="form-field"><label for="form-mc-severity">严重等级</label><select id="form-mc-severity" name="severity"><option value="1">1 - 轻微</option><option value="2">2 - 一般</option><option value="3">3 - 严重</option></select></div>
            <div class="form-field"><label for="form-mc-description">说明 *</label><input id="form-mc-description" name="description" placeholder="违纪/缺勤说明" required /></div>
            <div><button type="submit" class="btn btn-sm btn-danger">登记不良记录</button></div>
          </form>
          <div class="record-list">
            ${s.misconduct_records.length === 0 ? '<div class="card-sub">暂无不良记录</div>' : s.misconduct_records.map((m) => `<div class="record-row"><span>${misconductBadge(m.severity, m.severity_label)} ${esc(m.description)}</span><button class="btn btn-sm btn-outline btn-del-mc" data-rid="${esc(m.record_id)}">撤销</button></div>`).join("")}
          </div>
        </div>

        <div class="card stack">
          <h3 class="item-title">获奖、竞赛与交流</h3>
          <form id="form-ach" class="form-grid">
            <div class="form-field"><label for="form-ach-category">类别</label><select id="form-ach-category" name="category"><option>竞赛</option><option>获奖</option><option>学术交流</option></select></div>
            <div class="form-field"><label for="form-ach-level">级别</label><select id="form-ach-level" name="level"><option>校级</option><option>省级</option><option>国家级</option><option>国际级</option></select></div>
            <div class="form-field field-wide"><label for="form-ach-title">成果名称 *</label><input id="form-ach-title" name="title" placeholder="如：蓝桥杯省一等奖" required /></div>
            <div><button type="submit" class="btn btn-sm btn-primary">添加成果</button></div>
          </form>
          <div class="record-list">
            ${s.achievements.length === 0 ? '<div class="card-sub">暂无成果记录</div>' : s.achievements.map((a) => `<div class="record-row"><span><span class="badge badge-ok">${esc(a.level)}·${esc(a.category)}</span> ${esc(a.title)}</span><button class="btn btn-sm btn-outline btn-del-ach" data-rid="${esc(a.record_id)}">删除</button></div>`).join("")}
          </div>
        </div>
      </div>
    `
    );

    document.querySelectorAll(".btn-save-grade").forEach((btn) => {
      btn.onclick = async () => {
        const cid = btn.dataset.cid;
        const updates = {};
        for (const input of btn.closest("tr").querySelectorAll(".score-input")) {
          if (!input.reportValidity()) return;
          // 只提交修改过的分项，单独改期末时保留已有的手工平时分。
          if (input.value !== "" && input.valueAsNumber !== Number(input.defaultValue)) {
            updates[input.name] = input.valueAsNumber;
          }
        }
        if (!Object.keys(updates).length) return toast("没有需要保存的成绩改动");
        btn.disabled = true;
        try {
          await Api.updateGrade(sid, cid, updates);
          toast("成绩已保存并重算 GPA", "success");
          if (btn.isConnected && btn.closest("dialog").open) await openStudentDrawer(sid);
          if (state.currentView === "students") renderStudents();
        } catch (err) {
          toast(err.message, "error");
        } finally {
          btn.disabled = false;
        }
      };
    });

    document.getElementById("form-att").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addAttendance(sid, Object.fromEntries(new FormData(e.target).entries()));
        toast("考勤记录已登记，总评与 GPA 已联动更新", "success");
        openStudentDrawer(sid);
        if (state.currentView === "students") renderStudents();
      } catch (err) {
        toast(err.message, "error");
      }
    };

    document.getElementById("form-mc").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addMisconduct(sid, Object.fromEntries(new FormData(e.target).entries()));
        toast("不良记录已登记", "success");
        openStudentDrawer(sid);
        if (state.currentView === "students") renderStudents();
      } catch (err) {
        toast(err.message, "error");
      }
    };

    document.querySelectorAll(".btn-del-mc").forEach((btn) => {
      btn.onclick = async () => {
        await Api.deleteMisconduct(sid, btn.dataset.rid);
        toast("已撤销不良记录", "success");
        openStudentDrawer(sid);
      };
    });

    document.getElementById("form-ach").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.addAchievement(sid, Object.fromEntries(new FormData(e.target).entries()));
        toast("成果记录已添加", "success");
        openStudentDrawer(sid);
        if (state.currentView === "students") renderStudents();
      } catch (err) {
        toast(err.message, "error");
      }
    };

    document.querySelectorAll(".btn-del-ach").forEach((btn) => {
      btn.onclick = async () => {
        await Api.deleteAchievement(sid, btn.dataset.rid);
        toast("已删除成果记录", "success");
        openStudentDrawer(sid);
      };
    });
  } catch (err) {
    toast(err.message, "error");
  }
}
