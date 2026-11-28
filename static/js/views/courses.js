// 课程列表、权重设置和新增课程。

import { Api, state, loadPage } from "../workspace.js";
import { esc, openModal, closeModal, toast } from "../ui.js";

function courseCard(course) {
  const id = esc(course.course_id);
  const teachers = course.teachers.map(t => `${esc(t.name)}（${t.evaluation_score} 分）`).join("、");
  return `
    <article class="inset-card stack">
      <div class="record-heading">
        <span class="record-key">${id} · ${course.credits} 学分</span>
        <span class="badge ${course.compliant ? "badge-ok" : "badge-warn"}">${course.teacher_count} 名教师 · ${course.student_count} 名学生</span>
      </div>
      <div class="stack-tight">
        <h3 class="item-title">${esc(course.name)}</h3>
        ${course.description ? `<p class="card-sub">${esc(course.description)}</p>` : ""}
        <p class="detail-text">任课教师 · ${teachers || "尚未分配"}</p>
      </div>
      <div class="toolbar section-block">
        <label for="w-input-${id}" class="field-label">平时权重</label>
        <input class="weight-input" type="number" min="0" max="1" step="0.05" value="${course.regular_weight}" id="w-input-${id}" />
        <span class="card-sub">期末权重 ${(1 - course.regular_weight).toFixed(2)}</span>
        <button class="btn btn-sm btn-primary btn-save-weight" data-cid="${id}">保存并重算</button>
      </div>
    </article>`;
}

export async function renderCourses() {
  const courses = await loadPage("courses", () => Api.getCourses());
  if (!courses) return;
  state.courses = courses;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">开设课程</h2>
          <div class="card-sub">保存平时成绩权重会重新计算本课程学生的总评和 GPA。</div>
        </div>
        <button class="btn btn-primary" id="btn-new-course">新增课程</button>
      </div>
      <div class="grid-2">
        ${courses.map(courseCard).join("") || '<p class="empty-state">尚未开设课程，可通过“新增课程”建立第一门课。</p>'}
      </div>
    </div>
  `;

  document.querySelectorAll(".btn-save-weight").forEach((btn) => {
    btn.onclick = async () => {
      const cid = btn.dataset.cid;
      const val = parseFloat(document.getElementById(`w-input-${cid}`).value);
      try {
        await Api.updateCourseWeights(cid, val);
        toast(`课程 ${cid} 权重已更新，并已联动重算全班总评与 GPA`, "success");
        renderCourses();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  });

  document.getElementById("btn-new-course").onclick = () => {
    openModal(
      "新增课程",
      `
      <form id="form-new-course" class="form-grid">
        <div class="form-field"><label for="form-new-course-course-id">课程号 *</label><input id="form-new-course-course-id" name="course_id" placeholder="如 CS305" required /></div>
        <div class="form-field"><label for="form-new-course-name">课程名称 *</label><input id="form-new-course-name" name="name" placeholder="如 算法竞赛实践" required /></div>
        <div class="form-field"><label for="form-new-course-credits">学分</label><input id="form-new-course-credits" name="credits" type="number" step="0.5" value="3.0" /></div>
        <div class="form-field"><label for="form-new-course-regular-weight">平时权重 (0~1)</label><input id="form-new-course-regular-weight" name="regular_weight" type="number" step="0.05" min="0" max="1" value="0.4" /></div>
        <div class="form-field field-wide"><label for="form-new-course-description">课程简介</label><textarea id="form-new-course-description" name="description" rows="2"></textarea></div>
        <div class="form-actions">
          <button type="submit" class="btn btn-primary">确认创建</button>
        </div>
      </form>
    `
    );
    document.getElementById("form-new-course").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await Api.addCourse(Object.fromEntries(fd.entries()));
        closeModal();
        toast("新课程创建成功", "success");
        renderCourses();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  };
}
