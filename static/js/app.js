// 从导航进入对应模块。各模块负责自己的界面、字段和按钮。

import { Api, state, initRoleOptions, updateRoleBanner, refreshInboxBadge } from "./workspace.js";
import { esc, toast, openModal, closeModal, closeDrawer } from "./ui.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderCourses } from "./views/courses.js";
import { renderTeachers, openTeacherDrawer } from "./views/teachers.js";
import { renderStudents, openStudentDrawer } from "./views/students.js";
import { renderSearch } from "./views/search.js";
import { renderWarnings } from "./views/warnings.js";
import { renderNotifications } from "./views/notifications.js";
import { renderBenchmark } from "./views/benchmark.js";
import { renderIO } from "./views/data.js";

const pages = {
  dashboard: renderDashboard,
  courses: renderCourses,
  teachers: renderTeachers,
  students: renderStudents,
  search: renderSearch,
  warnings: renderWarnings,
  notifications: renderNotifications,
  benchmark: renderBenchmark,
  io: renderIO,
};

async function switchView(view) {
  state.currentView = view;
  const content = document.getElementById("main-content");
  const navigation = document.getElementById("nav-menu");
  navigation.querySelectorAll(".nav-item").forEach(button => {
    button.setAttribute("aria-current", button.dataset.view === view ? "page" : "false");
  });
  const title = navigation.querySelector('[aria-current="page"] .nav-label').textContent;
  document.getElementById("page-title").textContent = title;
  document.title = `${title} · 智慧教学管理系统`;
  content.innerHTML = '<div class="loading-box" role="status">正在加载…</div>';
  window.scrollTo(0, 0);
  try {
    await pages[view]();
  } catch (error) {
    if (state.currentView === view) {
      content.innerHTML = `<div class="empty-state">${esc(error.message)}</div>`;
      toast(error.message, "error");
    }
  }
}

function bindGlobalEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.onclick = () => switchView(btn.dataset.view);
  });

  document.getElementById("drawer-close-btn").onclick = closeDrawer;
  document.getElementById("drawer-overlay").onclick = (e) => {
    if (e.target.id === "drawer-overlay") closeDrawer();
  };
  document.getElementById("modal-close-btn").onclick = closeModal;
  document.getElementById("modal-overlay").onclick = (e) => {
    if (e.target.id === "modal-overlay") closeModal();
  };

  document.getElementById("banner-my-teacher-btn").onclick = () => openTeacherDrawer(Api.getActor().user_id);
  document.getElementById("banner-my-student-btn").onclick = () => openStudentDrawer(Api.getActor().user_id);
  document.getElementById("banner-my-students-btn").onclick = () => {
    state.studentFilters.teacher_id = Api.getActor().user_id;
    switchView("students");
  };

  document.getElementById("role-select").onchange = (e) => {
    const { role, userId, name } = e.target.selectedOptions[0].dataset;
    Api.setActor({ role, user_id: userId, name });
    updateRoleBanner();
    refreshInboxBadge();
    toast(`当前身份已切换为${name}`, "success");
    if (state.currentView === "notifications") renderNotifications();
  };

  function openInbox() {
    state.notifTab = "inbox";
    switchView("notifications");
  }
  for (const id of ["open-inbox-btn", "banner-my-inbox-btn", "banner-stu-inbox-btn"]) {
    document.getElementById(id).onclick = openInbox;
  }

  document.getElementById("global-search").onsubmit = (event) => {
    event.preventDefault();
    const q = document.getElementById("topbar-search-input").value.trim();
    state.searchState.query = q;
    state.searchState.mode = /^[STC]\d+/i.test(q) ? "exact" : "fuzzy";
    switchView("search");
  };

  document.getElementById("open-login-btn").onclick = () => {
    openModal(
      "账号登录",
      `
      <form id="form-login" class="form-grid">
        <p class="card-sub field-wide">演示管理员用 admin / admin123 登录。教师和学生用工号或学号，初始密码为 123456。</p>
        <div class="form-field field-wide">
          <label for="form-login-user-id">账号</label>
          <input id="form-login-user-id" name="user_id" value="admin" required />
        </div>
        <div class="form-field field-wide">
          <label for="form-login-password">密码</label>
          <input id="form-login-password" name="password" type="password" value="admin123" required />
        </div>
        <div class="form-actions">
          <button type="submit" class="btn btn-primary">登录</button>
        </div>
      </form>
    `
    );
    document.getElementById("form-login").onsubmit = async (e) => {
      e.preventDefault();
      const obj = Object.fromEntries(new FormData(e.target).entries());
      try {
        const user = await Api.login(obj.user_id, obj.password);
        Api.setActor(user);
        document.getElementById("role-select").value = `${user.role}|${user.user_id}|${user.name}`;
        updateRoleBanner();
        refreshInboxBadge();
        closeModal();
        toast(`登录成功，欢迎 ${user.name}`, "success");
        if (state.currentView === "notifications") renderNotifications();
      } catch (err) {
        toast(err.message, "error");
      }
    };
  };
}

async function bootstrap() {
  bindGlobalEvents();
  await Promise.all([switchView("dashboard"), initRoleOptions(), refreshInboxBadge()]);
}

window.addEventListener("DOMContentLoaded", () => bootstrap().catch(error => toast(error.message, "error")));
