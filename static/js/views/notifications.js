// 模拟邮件和短信的编辑、预览、发送记录及个人收件箱。

import { Api, state, loadPage, ensureCourses, refreshInboxBadge } from "../workspace.js";
import { esc, toast, emptyRow } from "../ui.js";

const channelNames = { both: "邮件与短信", email: "邮件", sms: "短信" };
const priorityNames = { urgent: "紧急", high: "重要", normal: "普通" };

export async function renderNotifications() {
  const actor = Api.getActor();
  const data = await loadPage("notifications", async () => {
    await ensureCourses();
    return Promise.all([Api.getNotifications(), Api.getInbox(actor.user_id, actor.role)]);
  });
  if (!data) return;
  const [history, inbox] = data;
  const main = document.getElementById("main-content");

  main.innerHTML = `
    <div class="card stack">
      <div class="tabs">
        <button class="tab-btn ${state.notifTab === "send" ? "active" : ""}" id="nt-tab-send" aria-pressed="${state.notifTab === 'send'}">编写通知</button>
        <button class="tab-btn ${state.notifTab === "inbox" ? "active" : ""}" id="nt-tab-inbox" aria-pressed="${state.notifTab === 'inbox'}">我的收件箱（${inbox.unread_count} 条未读）</button>
      </div>

      ${
        state.notifTab === "send"
          ? `
        <div class="grid-2">
          <div class="stack">
            <h2 class="card-title">通知内容</h2>
            <form id="form-notif" class="form-grid">
              <div class="form-field">
                <label for="nf-channel">通知渠道</label>
                <select name="channel" id="nf-channel">
                  <option value="both">邮件 + 手机短信双通道</option>
                  <option value="email">仅学院邮件模拟</option>
                  <option value="sms">仅手机短信模拟</option>
                </select>
              </div>
              <div class="form-field">
                <label for="nf-priority">发送优先级（最大堆调度）</label>
                <select name="priority" id="nf-priority">
                  <option value="urgent">紧急 (优先级 100)</option>
                  <option value="high" selected>重要 (优先级 70)</option>
                  <option value="normal">普通 (优先级 30)</option>
                </select>
              </div>
              <div class="form-field">
                <label for="nf-scope">定向群发范围</label>
                <select name="target_scope" id="nf-scope">
                  <option value="all">全院师生</option>
                  <option value="all_teachers">全体教师</option>
                  <option value="all_students">全体学生</option>
                  <option value="course">指定课程师生</option>
                  <option value="warning_students">学业预警名单及任课教师</option>
                  <option value="single">指定单人 (学号/工号)</option>
                </select>
              </div>
              <div class="form-field" id="nf-extra-wrap">
                <label for="nf-course">附加对象 (按范围选填)</label>
                <select name="course_id" id="nf-course">
                  ${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
                </select>
                <input name="recipient_id" id="nf-rid" class="hidden" placeholder="输入学号或工号，如 S2024001" />
              </div>
              <div class="form-field field-wide">
                <label for="nf-title">通知标题 *</label>
                <input name="title" id="nf-title" value="关于开展《数据结构与算法基础》实验答辩与答疑的通知" required />
              </div>
              <div class="form-field field-wide">
                <label for="nf-content">通知正文 *</label>
                <textarea name="content" id="nf-content" rows="4" required>各位老师、同学：本周五下午 14:00 将开展课程算法实验答辩与集中答疑辅导，请各位任课教师提前核对平时成绩与考勤记录，请同学们准时参加。</textarea>
              </div>
              <div class="form-actions">
                <button type="submit" class="btn btn-primary">模拟发送</button>
                <button type="button" class="btn btn-outline" id="nf-tpl-warn">使用预警模板</button>
              </div>
            </form>
          </div>

          <div class="preview-stack">
            <div class="sim-email" id="preview-email-card">
              <div class="sim-email-head">
                <div><strong>邮件预览</strong></div>
                <div class="card-sub">发件人：smartteach-noreply@edu.cn · 收件范围：<span id="pv-target">全院师生</span></div>
                <div>主题：<strong id="pv-email-title"></strong></div>
              </div>
              <div class="sim-email-body" id="pv-email-body"></div>
            </div>

            <div class="sim-phone" id="preview-phone-card">
              <div class="sim-phone-bar">短信预览</div>
              <div class="sim-phone-screen">
                <div class="sms-sender">智慧教学</div>
                <div class="sms-bubble" id="pv-sms-body"></div>
              </div>
            </div>
          </div>
        </div>

        <div class="section-block stack">
          <h3 class="item-title">发送记录</h3>
          <div class="table-wrap">
            <table class="table-details">
              <thead><tr><th scope="col">时间</th><th scope="col">渠道 / 优先级</th><th scope="col">定向范围</th><th scope="col">标题</th><th class="number-cell" scope="col">送达 / 已读</th></tr></thead>
              <tbody>
                ${history
                  .map(
                    (n) => `
                  <tr>
                    <td>${esc(n.created_at)}</td>
                    <td><span class="badge badge-info">${esc(channelNames[n.channel] || n.channel)}</span> <span class="badge ${n.priority === "urgent" ? "badge-danger" : "badge-muted"}">${esc(priorityNames[n.priority] || n.priority)}</span></td>
                    <td>${esc(n.target_label)}</td>
                    <td><strong>${esc(n.title)}</strong><div class="card-sub">${esc(n.content.slice(0, 60))}${n.content.length > 60 ? "…" : ""}</div></td>
                    <td class="number-cell">${n.total_recipients} 人送达 / <strong>${n.read_count}</strong> 已读</td>
                  </tr>
                `
                  )
                  .join("") || emptyRow(5, "暂无发送记录。")}
              </tbody>
            </table>
          </div>
        </div>
      `
          : `
        <div class="record-list">
          ${
            inbox.items.length === 0
              ? `<div class="empty-state">该身份暂无消息。可从顶栏切换身份，查看对应的收件箱。</div>`
              : inbox.items
                  .map(
                    (item) => `
                <div class="inset-card stack-tight inbox-message ${item.read ? "" : "unread"}">
                  <div class="record-heading">
                    <div>
                      ${item.read ? '<span class="badge badge-muted">已读</span>' : '<span class="badge badge-info">未读</span>'}
                      <span class="badge badge-muted">${esc(channelNames[item.channel] || item.channel)}</span>
                      <strong>${esc(item.title)}</strong>
                    </div>
                    <div class="toolbar">
                      <span class="card-sub">${esc(item.created_at)}</span>
                      ${!item.read ? `<button class="btn btn-sm btn-primary btn-mark-read" data-nid="${esc(item.notification_id)}">标记已读</button>` : ""}
                    </div>
                  </div>
                  <div class="message-text">${esc(item.content)}</div>
                  <div class="card-sub">来自：${esc(item.sender_name)} · 目标范围：${esc(item.target_label)}</div>
                </div>
              `
                  )
                  .join("")
          }
        </div>
      `
      }
    </div>
  `;

  document.getElementById("nt-tab-send").onclick = () => {
    state.notifTab = "send";
    renderNotifications();
  };
  document.getElementById("nt-tab-inbox").onclick = () => {
    state.notifTab = "inbox";
    renderNotifications();
  };

  if (state.notifTab === "send") {
    const syncPreview = () => {
      const ch = document.getElementById("nf-channel").value;
      const sc = document.getElementById("nf-scope");
      const title = document.getElementById("nf-title").value;
      const content = document.getElementById("nf-content").value;
      document.getElementById("pv-target").textContent = sc.options[sc.selectedIndex].text;
      document.getElementById("pv-email-title").textContent = title;
      document.getElementById("pv-email-body").textContent = content;
      document.getElementById("pv-sms-body").textContent = `【智慧教学】${title}：${content}`;
      document.getElementById("preview-email-card").classList.toggle("hidden", ch === "sms");
      document.getElementById("preview-phone-card").classList.toggle("hidden", ch === "email");
      document.getElementById("nf-course").classList.toggle("hidden", sc.value !== "course");
      document.getElementById("nf-rid").classList.toggle("hidden", sc.value !== "single");
      const targetField = document.getElementById("nf-extra-wrap");
      targetField.classList.toggle("hidden", sc.value !== "course" && sc.value !== "single");
      const label = targetField.querySelector("label");
      label.htmlFor = sc.value === "single" ? "nf-rid" : "nf-course";
      label.textContent = sc.value === "single" ? "收件人学号或工号" : "接收课程";
    };
    ["nf-channel", "nf-scope", "nf-title", "nf-content"].forEach((id) => {
      document.getElementById(id).addEventListener("input", syncPreview);
      document.getElementById(id).addEventListener("change", syncPreview);
    });
    syncPreview();

    document.getElementById("nf-tpl-warn").onclick = () => {
      document.getElementById("nf-priority").value = "urgent";
      document.getElementById("nf-scope").value = "warning_students";
      document.getElementById("nf-title").value = "【紧急学业提醒】请于本周内预约课程答疑与考勤确认";
      document.getElementById("nf-content").value = "你本学期部分课程总评或考勤已触发学业预警阈值，请尽快前往学院答疑室联系任课教师制定复习计划。";
      syncPreview();
    };

    document.getElementById("form-notif").onsubmit = async (e) => {
      e.preventDefault();
      const obj = Object.fromEntries(new FormData(e.target).entries());
      try {
        const res = await Api.sendNotification(obj);
        toast(`模拟通知已发送至 ${res.total_recipients} 名师生！`, "success");
        refreshInboxBadge();
        renderNotifications();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  } else {
    document.querySelectorAll(".btn-mark-read").forEach((btn) => {
      btn.onclick = async () => {
        await Api.markRead(btn.dataset.nid, actor.user_id);
        toast("已标记为已读", "success");
        refreshInboxBadge();
        renderNotifications();
      };
    });
  }
}
