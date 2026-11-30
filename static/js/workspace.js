// 当前身份、筛选条件和异步页面加载。

import { esc, toast } from "./ui.js";

export const Api = window.ApiClient;

export const state = {
  currentView: "dashboard",
  courses: [],
  teacherFilters: { course_id: "", sort_by: "evaluation", order: "desc", algorithm: "merge", keyword: "" },
  studentFilters: {
    course_id: "",
    teacher_id: "",
    sort_by: "gpa",
    secondary_sort: "none",
    order: "desc",
    algorithm: "merge",
    has_misconduct: "",
    has_achievement: "",
    keyword: "",
  },
  searchState: { mode: "fuzzy", target: "all", query: "算法", min_gpa: "0", max_gpa: "4.0", course_id: "", min_severity: "" },
  notifTab: "send", // 'send' | 'inbox'
  benchmarkType: "sort",
  benchmarkScale: 1000,
  benchmarkKeyword: "算法",
  benchmarkCache: null,
};

let latestLoad;

// 只把最新请求的数据交给当前页面，慢请求不会盖住刚切换的页面或筛选结果。
export async function loadPage(view, readData) {
  if (state.currentView !== view) return null;
  const request = Symbol(view);
  latestLoad = request;
  try {
    const result = await readData();
    return state.currentView === view && latestLoad === request ? result : null;
  } catch (error) {
    if (state.currentView === view && latestLoad === request) {
      document.getElementById("main-content").innerHTML = `<div class="empty-state">${esc(error.message)}</div>`;
      toast(error.message, "error");
    }
    return null;
  }
}

export async function ensureCourses() {
  if (!state.courses.length) {
    state.courses = await Api.getCourses();
  }
}

export async function refreshInboxBadge() {
  try {
    const actor = Api.getActor();
    const inbox = await Api.getInbox(actor.user_id, actor.role);
    if (actor !== Api.getActor()) return;
    const count = inbox.unread_count || 0;
    for (const id of ["nav-unread-badge", "topbar-unread-badge"]) {
      const badge = document.getElementById(id);
      badge.textContent = count;
      badge.classList.toggle("hidden", count === 0);
    }
  } catch (_) {
    // 角标刷新失败时，用户仍可打开收件箱获取消息。
  }
}

function roleGroup(title, role, people, displayName) {
  const group = document.createElement("optgroup");
  group.label = title;
  for (const person of people) {
    const option = new Option(displayName(person), `${role}|${person.user_id}|${person.name}`);
    option.dataset.role = role;
    option.dataset.userId = person.user_id;
    option.dataset.name = person.name;
    group.append(option);
  }
  return group;
}

export async function initRoleOptions() {
  const options = await Api.getRoleOptions();
  const select = document.getElementById("role-select");
  select.replaceChildren(
    roleGroup("教务管理员", "admin", options.admin, user => `${user.name}（${user.user_id}）`),
    roleGroup("任课教师", "teacher", options.teachers, user => `教师 · ${user.name}（${user.user_id} · ${(user.course_ids || []).join("、")}）`),
    roleGroup("学生", "student", options.students, user => `学生 · ${user.name}（${user.user_id} · GPA ${user.gpa}）`)
  );
  const actor = Api.getActor();
  select.value = `${actor.role}|${actor.user_id}|${actor.name}`;
  updateRoleBanner();
}

export function updateRoleBanner() {
  const { role, name, user_id } = Api.getActor();
  const banner = document.getElementById("role-banner");
  banner.classList.toggle("hidden", role === "admin");
  document.getElementById("role-banner-name").textContent = `${role === "teacher" ? "教师" : "学生"} · ${name}（${user_id}）`;
  document.getElementById("teacher-shortcuts").classList.toggle("hidden", role !== "teacher");
  document.getElementById("student-shortcuts").classList.toggle("hidden", role !== "student");
}
