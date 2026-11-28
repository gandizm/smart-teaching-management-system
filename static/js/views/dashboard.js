// 总览指标、课程规模和全院图表。

import { Api, loadPage } from "../workspace.js";
import { esc } from "../ui.js";

const Charts = window.SmartCharts;

function courseScaleCard(course) {
  const meetsRequirement = course.teacher_ok && course.student_ok;
  const average = course.student_count ? course.avg_score : "—";
  const attendance = course.student_count ? `${course.attendance_rate}%` : "—";
  return `
    <article class="course-check">
      <div class="course-check-heading">
        <strong>${esc(course.course_id)}</strong>
        <span class="badge ${meetsRequirement ? "badge-ok" : "badge-danger"}">${meetsRequirement ? "达标" : "未达标"}</span>
      </div>
      <h3 class="course-check-name">${esc(course.name)}</h3>
      <dl class="course-check-stats">
        <div><dt>任课教师</dt><dd>${course.teacher_count} 人</dd></div>
        <div><dt>选课学生</dt><dd>${course.student_count} 人</dd></div>
      </dl>
      <div class="card-sub course-check-summary"><span>均分 ${average}</span><span>出勤 ${attendance}</span></div>
    </article>
  `;
}

export async function renderDashboard() {
  const data = await loadPage("dashboard", () => Api.getOverview());
  if (!data) return;
  const kpi = data.kpi;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="grid-4">
      <div class="card kpi-card">
        <div class="kpi-label">课程与任课教师</div>
        <div class="kpi-value kpi-pair">
          <span>${kpi.course_count} <span class="kpi-unit">门</span></span>
          <span class="kpi-unit" aria-hidden="true">/</span>
          <span>${kpi.teacher_count} <span class="kpi-unit">人</span></span>
        </div>
        <div class="kpi-foot">${kpi.compliance_passed ? '<span class="badge badge-ok">课程规模全部达标</span>' : '<span class="badge badge-warn">待核查规模</span>'}</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">在籍学生总数</div>
        <div class="kpi-value">${kpi.student_count} <span class="kpi-unit">人</span></div>
        <div class="kpi-foot">平均 GPA <strong>${kpi.avg_gpa}</strong></div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">学业预警</div>
        <div class="kpi-value ${kpi.warning_count > 0 ? 'text-danger' : 'text-success'}">${kpi.warning_count} <span class="kpi-unit">人</span></div>
        <div class="kpi-foot">其中高危预警 <strong>${kpi.high_warning_count}</strong> 人（最大堆维护）</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">通知记录</div>
        <div class="kpi-value">${kpi.notification_count} <span class="kpi-unit">条</span></div>
        <div class="kpi-foot">哈希表碰撞 ${data.ds_stats.student_hash_table.collisions} 次 · 负载 ${(data.ds_stats.student_hash_table.load_factor * 100).toFixed(1)}%</div>
      </div>
    </div>

    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">课程规模检查</h2>
          <div class="card-sub">按任课和选课关系统计，每门课至少 3 名教师、70 名学生。</div>
        </div>
      </div>
      <div class="course-check-grid">
        ${data.course_compliance.map(courseScaleCard).join("") || '<p class="empty-state">尚无课程规模记录。</p>'}
      </div>
    </div>

    <div class="grid-2">
      <div class="card stack">
        <div class="card-header">
          <h2 class="card-title">总评成绩分布</h2>
          <span class="card-sub">按选课人次统计</span>
        </div>
        <div class="chart-box" id="chart-score-dist"></div>
      </div>
      <div class="card stack">
        <div class="card-header">
          <h2 class="card-title">授课评价前八名</h2>
          <span class="card-sub">按评价分归并排序</span>
        </div>
        <div class="chart-box" id="chart-teacher-eval"></div>
      </div>
      <div class="card stack">
        <div class="card-header">
          <h2 class="card-title">各课程出勤与总评</h2>
          <span class="card-sub">出勤率（%）和平均分</span>
        </div>
        <div class="chart-box" id="chart-course-stats"></div>
      </div>
      <div class="card stack">
        <div class="card-header">
          <h2 class="card-title">学生综合记录</h2>
          <span class="card-sub">获奖、竞赛、交流及不良记录</span>
        </div>
        <div class="chart-box" id="chart-ach-donut"></div>
      </div>
    </div>
  `;

  // 统计数据与图例按相同顺序传给画布。
  const sd = data.charts.score_distribution;
  Charts.drawBarChart(
    document.getElementById("chart-score-dist"),
    sd.map((x) => x.label),
    [{ name: "选课人次", data: sd.map((x) => x.value), colors: ["--chart-red", "--chart-amber", "--chart-sky", "--chart-blue", "--chart-indigo"] }]
  );

  const tc = data.charts.teacher_comparison;
  Charts.drawBarChart(
    document.getElementById("chart-teacher-eval"),
    tc.map((x) => x.name),
    [{ name: "授课评分", data: tc.map((x) => x.evaluation_score), color: "--chart-blue" }],
    { maxY: 100 }
  );

  // 课程规模卡片保留空课，成绩和出勤图只画有选课样本的课程。
  const enrolledCourses = new Set(
    data.course_compliance.filter((course) => course.student_count > 0).map((course) => course.course_id)
  );
  const cs = data.charts.course_stats.filter((course) => enrolledCourses.has(course.label));
  Charts.drawBarChart(
    document.getElementById("chart-course-stats"),
    cs.map((x) => x.label),
    [
      { name: "出勤率(%)", data: cs.map((x) => x.attendance_rate), color: "--chart-sky" },
      { name: "平均分", data: cs.map((x) => x.avg_score), color: "--chart-indigo" },
    ],
    { maxY: 100 }
  );

  const donutItems = [
    ...data.charts.achievement_breakdown.map((x, i) => ({
      label: x.label,
      value: x.value,
      color: ["--chart-blue", "--chart-sky", "--chart-indigo"][i % 3],
    })),
    ...data.charts.misconduct_breakdown.map((x, i) => ({
      label: x.label,
      value: x.value,
      color: ["--chart-amber", "--chart-orange", "--chart-red"][i % 3],
    })),
  ].filter((x) => x.value > 0);
  Charts.drawDonutChart(document.getElementById("chart-ach-donut"), donutItems, { centerLabel: "记录总数" });
}
