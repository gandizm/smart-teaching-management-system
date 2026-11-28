// 按风险值排列的学业预警名单与通知入口。

import { Api, loadPage, refreshInboxBadge } from "../workspace.js";
import { esc, riskBadge, misconductBadge, toast, metric, emptyRow } from "../ui.js";
import { openStudentDrawer } from "./students.js";

export async function renderWarnings() {
  const data = await loadPage("warnings", () => Api.getWarnings({ top_k: 60, min_risk: 15 }));
  if (!data) return;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="card-header">
        <div>
          <h2 class="card-title">风险名单</h2>
          <div class="card-sub">综合挂科、绩点、缺勤和不良记录计算风险值，由最大堆取出风险最高的学生。</div>
        </div>
        <button class="btn btn-primary" id="btn-warn-notify">发送模拟预警（${data.total_flagged} 人）</button>
      </div>

      <dl class="metric-list">
        ${metric("提取算法", data.metrics.algorithm)}
        ${metric("预警人数", `${data.total_flagged} 人`)}
        ${metric("耗时", `${data.metrics.elapsed_ms} ms`)}
      </dl>

      <div class="table-wrap">
        <table class="table-wide">
          <thead>
            <tr>
              <th class="number-cell" scope="col">风险排名</th>
              <th scope="col">学号 / 姓名</th>
              <th scope="col">预警等级</th>
              <th class="number-cell" scope="col">GPA / 挂科数</th>
              <th class="number-cell" scope="col">缺勤率</th>
              <th scope="col">不良记录</th>
              <th scope="col">触发原因</th>
              <th scope="col">操作</th>
            </tr>
          </thead>
          <tbody>
            ${data.items
              .map(
                (s, idx) => `
              <tr>
                <td class="number-cell"><strong>#${idx + 1}</strong></td>
                <td><strong>${esc(s.student_id)}</strong> · ${esc(s.name)}<div class="card-sub">${esc(s.class_name)}</div></td>
                <td>${riskBadge(s.warning_level, s.warning_score)}</td>
                <td class="number-cell"><strong>${s.gpa}</strong> / ${s.failed_count} 科挂科</td>
                <td class="number-cell">${s.attendance_summary.absence_rate}%</td>
                <td>${misconductBadge(s.max_misconduct_severity)}</td>
                <td><ul class="reason-list">${s.warning_reasons.map(reason => `<li>${esc(reason)}</li>`).join("")}</ul></td>
                <td><button class="btn btn-sm btn-outline btn-warn-stu" data-sid="${esc(s.student_id)}">查看档案</button></td>
              </tr>
            `
              )
              .join("") || emptyRow(8, "当前没有达到阈值的预警记录。")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.querySelectorAll(".btn-warn-stu").forEach((b) => (b.onclick = () => openStudentDrawer(b.dataset.sid)));
  document.getElementById("btn-warn-notify").onclick = async () => {
    try {
      const res = await Api.sendNotification({
        title: "【学业预警提醒】请及时核查考勤与课程学业状态",
        content: "系统监测到近期存在挂科风险、低绩点或缺勤偏高情况，请同学尽快联系对应任课教师参加答疑辅导，请各位老师协助跟进帮扶。",
        channel: "both",
        priority: "urgent",
        target_scope: "warning_students",
      });
      toast(`已通过优先队列模拟群发学业预警通知至 ${res.total_recipients} 位师生！`, "success");
      refreshInboxBadge();
    } catch (err) {
      toast(err.message, "error");
    }
  };
}
