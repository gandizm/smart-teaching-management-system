/**
 * REST API client with actor/role context headers.
 */
window.ApiClient = (function () {
  const state = {
    actor: {
      user_id: "admin",
      role: "admin",
      name: "教务管理员",
    },
  };

  function setActor(actor) {
    state.actor = {
      user_id: actor.user_id || "admin",
      role: actor.role || "admin",
      name: actor.name || actor.user_id || "教务管理员",
    };
  }

  function getActor() {
    return state.actor;
  }

  async function request(url, options = {}) {
    const headers = Object.assign(
      {
        "X-Actor-Id": encodeURIComponent(state.actor.user_id),
        "X-Actor-Name": encodeURIComponent(state.actor.name),
      },
      options.headers || {}
    );
    // Keep ASCII-safe header values when possible
    headers["X-Actor-Id"] = state.actor.user_id;
    delete headers["X-Actor-Name"];

    if (options.body && !(options.body instanceof FormData) && typeof options.body === "object") {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(options.body);
    }

    const res = await fetch(url, Object.assign({}, options, { headers }));
    const payload = await res.json();
    if (!res.ok || !payload.ok) {
      throw new Error(payload.error || `请求失败 (${res.status})`);
    }
    return payload.data;
  }

  function qs(params) {
    const sp = new URLSearchParams();
    Object.keys(params).forEach((k) => {
      const v = params[k];
      if (v !== undefined && v !== null && v !== "") {
        sp.set(k, String(v));
      }
    });
    const str = sp.toString();
    return str ? `?${str}` : "";
  }

  return {
    setActor,
    getActor,
    getOverview: () => request("/api/overview"),
    getRoleOptions: () => request("/api/roles/options"),
    login: (user_id, password) => request("/api/auth/login", { method: "POST", body: { user_id, password } }),
    getCourses: () => request("/api/courses"),
    addCourse: (data) => request("/api/courses", { method: "POST", body: data }),
    updateCourseWeights: (courseId, regular_weight) =>
      request(`/api/courses/${encodeURIComponent(courseId)}/weights`, {
        method: "PUT",
        body: { regular_weight },
      }),
    getTeachers: (params = {}) => request("/api/teachers" + qs(params)),
    getTeacher: (id) => request(`/api/teachers/${encodeURIComponent(id)}`),
    addTeacher: (data) => request("/api/teachers", { method: "POST", body: data }),
    addTeachingSession: (id, data) =>
      request(`/api/teachers/${encodeURIComponent(id)}/teaching`, { method: "POST", body: data }),
    addHomeworkReview: (id, data) =>
      request(`/api/teachers/${encodeURIComponent(id)}/homework`, { method: "POST", body: data }),
    addQaSession: (id, data) =>
      request(`/api/teachers/${encodeURIComponent(id)}/qa`, { method: "POST", body: data }),
    getStudents: (params = {}) => request("/api/students" + qs(params)),
    getStudent: (id) => request(`/api/students/${encodeURIComponent(id)}`),
    addStudent: (data) => request("/api/students", { method: "POST", body: data }),
    addAttendance: (id, data) =>
      request(`/api/students/${encodeURIComponent(id)}/attendance`, { method: "POST", body: data }),
    updateGrade: (sid, cid, data) =>
      request(`/api/students/${encodeURIComponent(sid)}/grades/${encodeURIComponent(cid)}`, {
        method: "PUT",
        body: data,
      }),
    addMisconduct: (id, data) =>
      request(`/api/students/${encodeURIComponent(id)}/misconduct`, { method: "POST", body: data }),
    deleteMisconduct: (sid, rid) =>
      request(`/api/students/${encodeURIComponent(sid)}/misconduct/${encodeURIComponent(rid)}`, {
        method: "DELETE",
      }),
    addAchievement: (id, data) =>
      request(`/api/students/${encodeURIComponent(id)}/achievements`, { method: "POST", body: data }),
    deleteAchievement: (sid, rid) =>
      request(`/api/students/${encodeURIComponent(sid)}/achievements/${encodeURIComponent(rid)}`, {
        method: "DELETE",
      }),
    search: (params = {}) => request("/api/search" + qs(params)),
    getWarnings: (params = {}) => request("/api/warnings" + qs(params)),
    getNotifications: () => request("/api/notifications"),
    sendNotification: (data) => request("/api/notifications/send", { method: "POST", body: data }),
    getInbox: (user_id, role) => request("/api/notifications/inbox" + qs({ user_id, role })),
    markRead: (nid, user_id) =>
      request(`/api/notifications/${encodeURIComponent(nid)}/read`, { method: "POST", body: { user_id } }),
    runBenchmark: (data) => request("/api/benchmark/run", { method: "POST", body: data }),
    importJsonFile: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/io/import/json", { method: "POST", body: fd });
    },
    importCsvFile: (entity, file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request(`/api/io/import/csv/${encodeURIComponent(entity)}`, { method: "POST", body: fd });
    },
    resetDemo: () => request("/api/io/reset", { method: "POST" }),
    getLogs: () => request("/api/logs"),
  };
})();
