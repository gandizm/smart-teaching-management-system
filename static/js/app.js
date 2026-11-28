/**
 * Main interactive frontend controller for Smart Teaching Management System.
 */
(function () {
  const Api = window.ApiClient;
  const Charts = window.SmartCharts;

  const VIEW_TITLES = {
    dashboard: "总览数据大屏",
    courses: "教务与课程管理",
    teachers: "教师与教学活动",
    students: "学生档案与成绩考勤",
    search: "智能查找中心",
    warnings: "智慧学业预警",
    notifications: "多通道通知中心",
    benchmark: "算法性能基准实验室",
    io: "数据 I/O 与审计日志",
  };

  const state = {
    currentView: "dashboard",
    courses: [],
    roleOptions: { admin: [], teachers: [], students: [] },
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
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function highlightText(text, query) {
    const raw = String(text ?? "");
    const q = (query || "").trim();
    if (!q) return esc(raw);
    const lowRaw = raw.toLowerCase();
    const lowQ = q.toLowerCase();
    let idx = 0;
    let out = "";
    while (idx < raw.length) {
      const hit = lowRaw.indexOf(lowQ, idx);
      if (hit === -1) {
        out += esc(raw.slice(idx));
        break;
      }
      out += esc(raw.slice(idx, hit));
      out += `<mark class="hl">${esc(raw.slice(hit, hit + q.length))}</mark>`;
      idx = hit + q.length;
    }
    return out;
  }

  function toast(message, type = "info") {
    const box = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => el.remove(), 3400);
  }

  function openDrawer(title, html) {
    document.getElementById("drawer-title").textContent = title;
    document.getElementById("drawer-body").innerHTML = html;
    document.getElementById("drawer-overlay").classList.remove("hidden");
  }

  function closeDrawer() {
    document.getElementById("drawer-overlay").classList.add("hidden");
  }

  function openModal(title, html) {
    document.getElementById("modal-title").textContent = title;
    document.getElementById("modal-body").innerHTML = html;
    document.getElementById("modal-overlay").classList.remove("hidden");
  }

  function closeModal() {
    document.getElementById("modal-overlay").classList.add("hidden");
  }

  function riskBadge(level, score) {
    const map = {
      高危: "badge-danger",
      中危: "badge-warn",
      关注: "badge-info",
      正常: "badge-ok",
    };
    const cls = map[level] || "badge-muted";
    const suffix = score !== undefined ? ` (${score})` : "";
    return `<span class="badge ${cls}">${esc(level)}${suffix}</span>`;
  }

  function misconductBadge(sev, label) {
    if (!sev || sev === 0) return `<span class="badge badge-ok">无不良记录</span>`;
    if (sev === 1) return `<span class="badge badge-info">轻微</span>`;
    if (sev === 2) return `<span class="badge badge-warn">一般</span>`;
    return `<span class="badge badge-danger">严重</span>`;
  }

  function refreshSidebarStats(dsStats) {
    if (!dsStats) return;
    const h = dsStats.student_hash_table;
    const t = dsStats.search_trie;
    const g = dsStats.graph_index;
    document.getElementById("side-hash-load").textContent = `${h.size}/${h.capacity} (${(h.load_factor * 100).toFixed(0)}%)`;
    document.getElementById("side-trie-nodes").textContent = `${t.node_count} 节点`;
    document.getElementById("side-graph-edges").textContent = `${g.total_directed_edges} 条`;
  }

  async function refreshInboxBadge() {
    try {
      const actor = Api.getActor();
      const inbox = await Api.getInbox(actor.user_id, actor.role);
      const count = inbox.unread_count || 0;
      const b1 = document.getElementById("nav-unread-badge");
      const b2 = document.getElementById("topbar-unread-badge");
      if (count > 0) {
        b1.textContent = count;
        b2.textContent = count;
        b1.classList.remove("hidden");
        b2.classList.remove("hidden");
      } else {
        b1.classList.add("hidden");
        b2.classList.add("hidden");
      }
    } catch (_) {
      // ignore badge error
    }
  }

  async function initRoleOptions() {
    const opts = await Api.getRoleOptions();
    state.roleOptions = opts;
    const sel = document.getElementById("role-select");
    const actor = Api.getActor();
    let html = `<optgroup label="教务管理员">`;
    opts.admin.forEach((u) => {
      html += `<option value="admin|${esc(u.user_id)}|${esc(u.name)}">管理员: ${esc(u.name)} (${esc(u.user_id)})</option>`;
    });
    html += `</optgroup><optgroup label="任课教师 (可查看班级/登记教学)">`;
    opts.teachers.forEach((t) => {
      html += `<option value="teacher|${esc(t.user_id)}|${esc(t.name)}">教师: ${esc(t.name)} (${esc(t.user_id)} · ${(t.course_ids || []).join(",")})</option>`;
    });
    html += `</optgroup><optgroup label="学生 (个人档案与收件箱)">`;
    opts.students.forEach((s) => {
      html += `<option value="student|${esc(s.user_id)}|${esc(s.name)}">学生: ${esc(s.name)} (${esc(s.user_id)} · GPA ${s.gpa})</option>`;
    });
    html += `</optgroup>`;
    sel.innerHTML = html;
    sel.value = `${actor.role}|${actor.user_id}|${actor.name}`;
    updateRoleBanner();
  }

  function updateRoleBanner() {
    const actor = Api.getActor();
    const roleLabel = actor.role === "admin" ? "教务管理员" : actor.role === "teacher" ? "任课教师" : "学生";
    document.getElementById("current-role-pill").textContent = `${roleLabel} · ${actor.name} (${actor.user_id})`;

    const banner = document.getElementById("role-banner");
    if (actor.role === "admin") {
      banner.classList.add("hidden");
      return;
    }
    banner.classList.remove("hidden");
    if (actor.role === "teacher") {
      banner.innerHTML = `
        <div>
          <strong>👨‍🏫 当前处于教师视角：${esc(actor.name)} (${esc(actor.user_id)})</strong>
          <span class="card-sub"> · 可快捷进入自己的授课档案登记授课/批改/答疑，或管理所带学生考勤与成绩。</span>
        </div>
        <div class="toolbar">
          <button class="btn btn-sm btn-primary" id="banner-my-teacher-btn">我的教学工作台</button>
          <button class="btn btn-sm btn-outline" id="banner-my-students-btn">我带的学生</button>
          <button class="btn btn-sm btn-outline" id="banner-my-inbox-btn">我的收件箱</button>
        </div>
      `;
      document.getElementById("banner-my-teacher-btn").onclick = () => openTeacherDrawer(actor.user_id);
      document.getElementById("banner-my-students-btn").onclick = () => {
        state.studentFilters.teacher_id = actor.user_id;
        switchView("students");
      };
      document.getElementById("banner-my-inbox-btn").onclick = () => {
        state.notifTab = "inbox";
        switchView("notifications");
      };
    } else {
      banner.innerHTML = `
        <div>
          <strong>🎓 当前处于学生视角：${esc(actor.name)} (${esc(actor.user_id)})</strong>
          <span class="card-sub"> · 可查看个人全部成绩、考勤、获奖成果与学业消息通知。</span>
        </div>
        <div class="toolbar">
          <button class="btn btn-sm btn-primary" id="banner-my-student-btn">我的 360° 档案</button>
          <button class="btn btn-sm btn-outline" id="banner-stu-inbox-btn">我的收件箱</button>
        </div>
      `;
      document.getElementById("banner-my-student-btn").onclick = () => openStudentDrawer(actor.user_id);
      document.getElementById("banner-stu-inbox-btn").onclick = () => {
        state.notifTab = "inbox";
        switchView("notifications");
      };
    }
  }

  async function switchView(view) {
    state.currentView = view;
    document.getElementById("page-title").textContent = VIEW_TITLES[view] || view;
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === view);
    });
    const content = document.getElementById("main-content");
    content.innerHTML = `<div class="loading-box">正在加载数据...</div>`;
    try {
      if (view === "dashboard") await renderDashboard();
      else if (view === "courses") await renderCourses();
      else if (view === "teachers") await renderTeachers();
      else if (view === "students") await renderStudents();
      else if (view === "search") await renderSearch();
      else if (view === "warnings") await renderWarnings();
      else if (view === "notifications") await renderNotifications();
      else if (view === "benchmark") await renderBenchmark();
      else if (view === "io") await renderIO();
    } catch (err) {
      content.innerHTML = `<div class="card"><span class="badge badge-danger">加载失败</span> ${esc(err.message)}</div>`;
      toast(err.message, "error");
    }
  }

  // =========================================================================
  // 1. Dashboard View
  // =========================================================================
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

  async function renderDashboard() {
    const data = await Api.getOverview();
    refreshSidebarStats(data.ds_stats);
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
          <div class="kpi-foot">${kpi.compliance_passed ? '<span class="badge badge-ok">全部课程 ≥3教师 & ≥70学生</span>' : '<span class="badge badge-warn">待核查规模</span>'}</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">在籍学生总数</div>
          <div class="kpi-value">${kpi.student_count} <span class="kpi-unit">人</span></div>
          <div class="kpi-foot">全院平均绩点 GPA <strong>${kpi.avg_gpa}</strong></div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">学业预警监测</div>
          <div class="kpi-value" style="color:${kpi.warning_count > 0 ? 'var(--rose)' : 'var(--emerald)'}">${kpi.warning_count} <span class="kpi-unit">人</span></div>
          <div class="kpi-foot">其中高危预警 <strong>${kpi.high_warning_count}</strong> 人（最大堆维护）</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">通知记录 & 引擎状态</div>
          <div class="kpi-value">${kpi.notification_count} <span class="kpi-unit">条</span></div>
          <div class="kpi-foot">哈希表碰撞 ${data.ds_stats.student_hash_table.collisions} 次 · 负载 ${(data.ds_stats.student_hash_table.load_factor * 100).toFixed(1)}%</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">课程规模检查</h2>
            <div class="card-sub">按任课和选课关系统计，每门课至少 3 名教师、70 名学生。</div>
          </div>
        </div>
        <div class="course-check-grid">
          ${data.course_compliance.map(courseScaleCard).join("")}
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">全院课程总评成绩分布直方图</h3>
            <span class="card-sub">按全部选课成绩区间统计</span>
          </div>
          <div class="chart-box" id="chart-score-dist"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">教师授课效果评价 Top 8 对比</h3>
            <span class="card-sub">归并排序实时提取</span>
          </div>
          <div class="chart-box" id="chart-teacher-eval"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">各课程出勤率与平均总评对比</h3>
            <span class="card-sub">出勤率(%) 与平均分</span>
          </div>
          <div class="chart-box" id="chart-course-stats"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">获奖、竞赛、学术交流与不良记录分布</h3>
            <span class="card-sub">学生综合素质结构占比</span>
          </div>
          <div class="chart-box" id="chart-ach-donut"></div>
        </div>
      </div>
    `;

    // Render 4 charts
    const sd = data.charts.score_distribution;
    Charts.drawBarChart(
      document.getElementById("chart-score-dist"),
      sd.map((x) => x.label),
      [{ name: "选课人次", data: sd.map((x) => x.value), colors: ["#b62930", "#bf7515", "#147889", "#254f88", "#087b58"] }]
    );

    const tc = data.charts.teacher_comparison;
    Charts.drawBarChart(
      document.getElementById("chart-teacher-eval"),
      tc.map((x) => x.name),
      [{ name: "授课评分", data: tc.map((x) => x.evaluation_score), color: "#254f88" }],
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
        { name: "出勤率(%)", data: cs.map((x) => x.attendance_rate), color: "#087b58" },
        { name: "平均分", data: cs.map((x) => x.avg_score), color: "#254f88" },
      ],
      { maxY: 100 }
    );

    const donutItems = [
      ...data.charts.achievement_breakdown.map((x, i) => ({
        label: x.label,
        value: x.value,
        color: ["#3b5bdb", "#0ca678", "#0c8599"][i % 3],
      })),
      ...data.charts.misconduct_breakdown.map((x, i) => ({
        label: x.label,
        value: x.value,
        color: ["#f59f00", "#fd7e14", "#e03131"][i % 3],
      })),
    ].filter((x) => x.value > 0);
    Charts.drawDonutChart(document.getElementById("chart-ach-donut"), donutItems, { centerLabel: "记录总数" });
  }

  // =========================================================================
  // 2. Courses View
  // =========================================================================
  async function renderCourses() {
    const courses = await Api.getCourses();
    state.courses = courses;
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">课程与平时成绩权重管理</h3>
            <div class="card-sub">调整平时分占比后，系统自动联动重算该课程所有选课学生的总评成绩与 GPA</div>
          </div>
          <button class="btn btn-primary" id="btn-new-course">+ 新增课程</button>
        </div>
        <div class="grid-2">
          ${courses
            .map(
              (c) => `
            <div class="card" style="box-shadow:none;background:#f8fafc;">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
                <div>
                  <span class="badge badge-info">${esc(c.course_id)}</span>
                  <span class="badge badge-muted">${c.credits} 学分</span>
                  <h4 style="margin:6px 0 4px;">${esc(c.name)}</h4>
                  <div class="card-sub">${esc(c.description || "")}</div>
                </div>
                <span class="badge ${c.compliant ? "badge-ok" : "badge-warn"}">${c.teacher_count} 教师 / ${c.student_count} 学生</span>
              </div>
              <div style="margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0;">
                <div style="font-size:var(--font-secondary);color:#475569;margin-bottom:6px;">
                  <strong>任课教师团：</strong>
                  ${c.teachers.map((t) => `${esc(t.name)}(${t.evaluation_score}分)`).join(" · ")}
                </div>
                <div class="toolbar" style="margin-top:8px;">
                  <label style="font-size:var(--font-secondary);font-weight:600;">平时权重:</label>
                  <input type="number" min="0" max="1" step="0.05" value="${c.regular_weight}" id="w-input-${esc(c.course_id)}" style="width:82px;" />
                  <span class="card-sub">期末权重: ${(1 - c.regular_weight).toFixed(2)}</span>
                  <button class="btn btn-sm btn-emerald btn-save-weight" data-cid="${esc(c.course_id)}">保存权重并重算 GPA</button>
                </div>
              </div>
            </div>
          `
            )
            .join("")}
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
          <div class="form-field"><label>课程号 *</label><input name="course_id" placeholder="如 CS305" required /></div>
          <div class="form-field"><label>课程名称 *</label><input name="name" placeholder="如 算法竞赛实践" required /></div>
          <div class="form-field"><label>学分</label><input name="credits" type="number" step="0.5" value="3.0" /></div>
          <div class="form-field"><label>平时权重 (0~1)</label><input name="regular_weight" type="number" step="0.05" min="0" max="1" value="0.4" /></div>
          <div class="form-field" style="grid-column:1/-1;"><label>课程简介</label><textarea name="description" rows="2"></textarea></div>
          <div style="grid-column:1/-1;display:flex;justify-content:flex-end;gap:8px;">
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

  // =========================================================================
  // 3. Teachers View
  // =========================================================================
  async function ensureCourses() {
    if (!state.courses.length) {
      state.courses = await Api.getCourses();
    }
  }

  async function renderTeachers() {
    await ensureCourses();
    const f = state.teacherFilters;
    const data = await Api.getTeachers(f);
    const m = data.metrics;
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">教师管理与多维度排序</h3>
            <div class="card-sub">支持按课程、授课效果评价、工作量、批改份数、答疑人次排序，实时展示手写排序算法性能</div>
          </div>
          <button class="btn btn-primary" id="btn-new-teacher">+ 新增教师</button>
        </div>

        <div class="toolbar" style="margin-bottom:12px;">
          <select id="t-course">
            <option value="">全部课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${f.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
          <select id="t-sort">
            <option value="evaluation" ${f.sort_by === "evaluation" ? "selected" : ""}>按授课效果评价</option>
            <option value="course" ${f.sort_by === "course" ? "selected" : ""}>按任教课程分组</option>
            <option value="workload" ${f.sort_by === "workload" ? "selected" : ""}>按综合教学工作量</option>
            <option value="homework" ${f.sort_by === "homework" ? "selected" : ""}>按批改作业份数</option>
            <option value="qa" ${f.sort_by === "qa" ? "selected" : ""}>按答疑辅导人次</option>
            <option value="id" ${f.sort_by === "id" ? "selected" : ""}>按教师工号</option>
          </select>
          <select id="t-order">
            <option value="desc" ${f.order === "desc" ? "selected" : ""}>降序 (从高到低)</option>
            <option value="asc" ${f.order === "asc" ? "selected" : ""}>升序 (从低到高)</option>
          </select>
          <select id="t-algo">
            <option value="merge" ${f.algorithm === "merge" ? "selected" : ""}>手写归并排序 (稳定)</option>
            <option value="quick" ${f.algorithm === "quick" ? "selected" : ""}>手写三路快排</option>
            <option value="heap" ${f.algorithm === "heap" ? "selected" : ""}>手写堆排序</option>
          </select>
          <input id="t-kw" placeholder="KMP 筛选工号/姓名..." value="${esc(f.keyword)}" />
          <button class="btn btn-primary" id="t-apply-btn">筛选并排序</button>
        </div>

        <div class="algo-pill" style="margin-bottom:14px;">
          <span><strong>排序算法：</strong>${esc(m.algorithm_label)}</span>
          <span><strong>方向：</strong>${f.order === "asc" ? "升序 ↑" : "降序 ↓"}</span>
          <span><strong>耗时：</strong>${m.elapsed_ms} ms</span>
          <span><strong>比较次数：</strong>${m.comparisons} 次</span>
          <span><strong>交换/移动：</strong>${m.swaps} 次</span>
          <span><strong>共：</strong>${m.count} 名教师</span>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>工号</th>
                <th>姓名 / 职称</th>
                <th>任教课程</th>
                <th>授课评价</th>
                <th>授课学时</th>
                <th>批改作业</th>
                <th>答疑人次</th>
                <th>所带学生</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              ${data.items
                .map(
                  (t) => `
                <tr>
                  <td><strong>${esc(t.teacher_id)}</strong></td>
                  <td>${esc(t.name)} <span class="badge badge-muted">${esc(t.title)}</span></td>
                  <td>${t.course_names.map((cn) => `<span class="badge badge-info">${esc(cn)}</span>`).join(" ")}</td>
                  <td><strong style="color:var(--primary)">${t.evaluation_score}</strong> 分</td>
                  <td>${t.teaching_hours} 学时</td>
                  <td>${t.homework_graded_total} 份 (${t.homework_batches}批)</td>
                  <td>${t.qa_students_total} 人次 (${t.qa_count}次)</td>
                  <td>${t.student_count} 人</td>
                  <td><button class="btn btn-sm btn-outline btn-open-teacher" data-tid="${esc(t.teacher_id)}">授课/批改/答疑</button></td>
                </tr>
              `
                )
                .join("")}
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
          <div class="form-field"><label>工号 *</label><input name="teacher_id" placeholder="如 T1099" required /></div>
          <div class="form-field"><label>姓名 *</label><input name="name" required /></div>
          <div class="form-field"><label>职称</label><select name="title"><option>教授</option><option>副教授</option><option selected>讲师</option></select></div>
          <div class="form-field"><label>主讲课程</label><select name="course_id">${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}</select></div>
          <div class="form-field"><label>授课评价初值</label><input name="evaluation_score" type="number" step="0.1" value="89.5" /></div>
          <div style="grid-column:1/-1;display:flex;justify-content:flex-end;"><button type="submit" class="btn btn-primary">创建教师</button></div>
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

  async function openTeacherDrawer(tid) {
    try {
      const t = await Api.getTeacher(tid);
      const courseOpts = (t.course_ids || []).map((cid) => `<option value="${esc(cid)}">${esc(cid)}</option>`).join("");
      openDrawer(
        `教师工作台 · ${t.name} (${t.teacher_id})`,
        `
        <div class="card" style="box-shadow:none;background:#f8fafc;">
          <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;">
            <div><strong>${esc(t.name)}</strong> · ${esc(t.title)} · ${esc(t.department)}</div>
            <span class="badge badge-info">授课效果 ${t.evaluation_score} 分</span>
          </div>
          <div class="card-sub" style="margin-top:6px;">邮箱：${esc(t.email)} · 手机：${esc(t.phone)} · 所带学生：${t.student_count} 人</div>
          <div class="card-sub" style="margin-top:4px;">授课 ${t.teaching_hours} 学时 · 批改 ${t.homework_graded_total} 份 · 答疑 ${t.qa_students_total} 人次</div>
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 10px;">登记授课记录</h4>
          <form id="form-teaching" class="form-grid">
            <div class="form-field"><label>课程</label><select name="course_id">${courseOpts}</select></div>
            <div class="form-field"><label>学时</label><input name="hours" type="number" min="1" max="8" value="2" /></div>
            <div class="form-field" style="grid-column:1/-1;"><label>授课主题 *</label><input name="topic" placeholder="如：手写平衡二叉树与红黑树剖析" required /></div>
            <div style="grid-column:1/-1;"><button type="submit" class="btn btn-sm btn-primary">提交授课记录</button></div>
          </form>
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 10px;">登记作业批改</h4>
          <form id="form-hw" class="form-grid">
            <div class="form-field"><label>课程</label><select name="course_id">${courseOpts}</select></div>
            <div class="form-field"><label>批改份数</label><input name="graded_count" type="number" min="1" value="24" /></div>
            <div class="form-field"><label>本次均分</label><input name="avg_score" type="number" step="0.1" value="86.5" /></div>
            <div class="form-field"><label>作业名称 *</label><input name="title" placeholder="如：第三次实验作业" required /></div>
            <div style="grid-column:1/-1;"><button type="submit" class="btn btn-sm btn-emerald">提交批改记录</button></div>
          </form>
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 10px;">登记答疑 / 辅导记录</h4>
          <form id="form-qa" class="form-grid">
            <div class="form-field"><label>课程</label><select name="course_id">${courseOpts}</select></div>
            <div class="form-field"><label>辅导人数</label><input name="student_count" type="number" min="1" value="8" /></div>
            <div class="form-field"><label>时长(分钟)</label><input name="duration_minutes" type="number" min="10" value="60" /></div>
            <div class="form-field"><label>答疑主题 *</label><input name="topic" placeholder="如：KMP next数组与快排稳定性答疑" required /></div>
            <div style="grid-column:1/-1;"><button type="submit" class="btn btn-sm btn-amber">提交答疑记录</button></div>
          </form>
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 8px;">历史活动流水</h4>
          <div class="card-sub"><strong>授课记录 (${t.teaching_sessions.length})：</strong></div>
          ${t.teaching_sessions.slice(0, 5).map((s) => `<div style="font-size:var(--font-secondary);padding:4px 0;border-bottom:1px solid #f1f5f9;">[${esc(s.date)}] ${esc(s.course_id)} · ${esc(s.topic)} (${s.hours}学时)</div>`).join("")}
          <div class="card-sub" style="margin-top:10px;"><strong>作业批改 (${t.homework_reviews.length})：</strong></div>
          ${t.homework_reviews.slice(0, 5).map((h) => `<div style="font-size:var(--font-secondary);padding:4px 0;border-bottom:1px solid #f1f5f9;">[${esc(h.date)}] ${esc(h.course_id)} · ${esc(h.title)} (${h.graded_count}份 · 均分${h.avg_score})</div>`).join("")}
          <div class="card-sub" style="margin-top:10px;"><strong>答疑辅导 (${t.qa_sessions.length})：</strong></div>
          ${t.qa_sessions.slice(0, 5).map((q) => `<div style="font-size:var(--font-secondary);padding:4px 0;border-bottom:1px solid #f1f5f9;">[${esc(q.date)}] ${esc(q.course_id)} · ${esc(q.topic)} (${q.student_count}人 · ${q.duration_minutes}分钟)</div>`).join("")}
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

  // =========================================================================
  // 4. Students View
  // =========================================================================
  async function renderStudents() {
    await ensureCourses();
    const f = state.studentFilters;
    const data = await Api.getStudents(f);
    const m = data.metrics;
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">学生综合档案、成绩考勤与多关键字有序排列</h3>
            <div class="card-sub">支持按 GPA、单科成绩、不良记录严重程度、获奖加权分、出勤率、课程分组等多维度排序</div>
          </div>
          <div class="toolbar">
            ${f.teacher_id ? `<button class="btn btn-sm btn-outline" id="s-clear-tid">清除教师筛选 (${esc(f.teacher_id)})</button>` : ""}
            <button class="btn btn-primary" id="btn-new-student">+ 新增学生</button>
          </div>
        </div>

        <div class="toolbar" style="margin-bottom:12px;">
          <select id="s-course">
            <option value="">全部课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${f.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
          <select id="s-sort">
            <option value="gpa" ${f.sort_by === "gpa" ? "selected" : ""}>主排序：学习绩点 (GPA)</option>
            <option value="course_score" ${f.sort_by === "course_score" ? "selected" : ""}>主排序：课程总评成绩</option>
            <option value="misconduct" ${f.sort_by === "misconduct" ? "selected" : ""}>主排序：不良记录严重程度</option>
            <option value="achievement" ${f.sort_by === "achievement" ? "selected" : ""}>主排序：获奖竞赛加权分</option>
            <option value="attendance" ${f.sort_by === "attendance" ? "selected" : ""}>主排序：出勤率</option>
            <option value="warning" ${f.sort_by === "warning" ? "selected" : ""}>主排序：学业预警风险分</option>
            <option value="course" ${f.sort_by === "course" ? "selected" : ""}>主排序：按课程分组</option>
            <option value="id" ${f.sort_by === "id" ? "selected" : ""}>主排序：学号</option>
          </select>
          <select id="s-sort2" title="当主排序数值相同时，按次关键字作为第二排序条件">
            <option value="none" ${f.secondary_sort === "none" ? "selected" : ""}>无次关键字（按学号兜底）</option>
            <option value="gpa" ${f.secondary_sort === "gpa" ? "selected" : ""}>次关键字：GPA（同值时高分在前）</option>
            <option value="achievement" ${f.secondary_sort === "achievement" ? "selected" : ""}>次关键字：成果分（同值时高分在前）</option>
            <option value="misconduct" ${f.secondary_sort === "misconduct" ? "selected" : ""}>次关键字：不良等级（同值时严重在前）</option>
          </select>
          <select id="s-order">
            <option value="desc" ${f.order === "desc" ? "selected" : ""}>降序</option>
            <option value="asc" ${f.order === "asc" ? "selected" : ""}>升序</option>
          </select>
          <select id="s-algo">
            <option value="merge" ${f.algorithm === "merge" ? "selected" : ""}>归并排序 (稳定)</option>
            <option value="quick" ${f.algorithm === "quick" ? "selected" : ""}>迭代三路快排</option>
            <option value="heap" ${f.algorithm === "heap" ? "selected" : ""}>原地堆排序</option>
          </select>
          <select id="s-mc">
            <option value="" ${f.has_misconduct === "" ? "selected" : ""}>不良记录：全部</option>
            <option value="true" ${f.has_misconduct === "true" ? "selected" : ""}>仅看有不良记录</option>
            <option value="false" ${f.has_misconduct === "false" ? "selected" : ""}>仅看无不良记录</option>
          </select>
          <input id="s-kw" placeholder="KMP 筛选姓名/学号/奖项..." value="${esc(f.keyword)}" style="width:180px;" />
          <button class="btn btn-primary" id="s-apply-btn">应用排序</button>
        </div>

        <div class="algo-pill" style="margin-bottom:14px;">
          <span><strong>排序算法：</strong>${esc(m.algorithm_label)}</span>
          <span><strong>方向：</strong>${f.order === "asc" ? "升序 ↑" : "降序 ↓"}${f.secondary_sort !== "none" ? ` · 次关键字: ${esc(f.secondary_sort.toUpperCase())}` : ""}</span>
          <span><strong>耗时：</strong>${m.elapsed_ms} ms</span>
          <span><strong>比较次数：</strong>${m.comparisons} 次</span>
          <span><strong>交换/移动：</strong>${m.swaps} 次</span>
          <span><strong>匹配人数：</strong>${m.count} 名</span>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>学号</th>
                <th>姓名 / 班级</th>
                <th>选修课程</th>
                <th>GPA</th>
                <th>均分</th>
                <th>出勤率</th>
                <th>不良记录等级</th>
                <th>获奖竞赛分</th>
                <th>预警状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              ${data.items
                .map(
                  (s) => `
                <tr>
                  <td><strong>${esc(s.student_id)}</strong></td>
                  <td>${esc(s.name)} <span class="badge badge-muted">${esc(s.class_name)}</span></td>
                  <td>${s.enrollments.map((e) => `<span class="badge badge-info" title="${esc(e.course_name)}">${esc(e.course_id)}:${e.final_score}</span>`).join(" ")}</td>
                  <td><strong style="color:var(--primary)">${Number(s.gpa).toFixed(2)}</strong></td>
                  <td>${s.avg_score}</td>
                  <td>${s.attendance_rate}%</td>
                  <td>${misconductBadge(s.max_misconduct_severity, s.max_misconduct_label)}</td>
                  <td>${s.achievement_score > 0 ? `<span class="badge badge-ok">+${s.achievement_score} (${s.achievement_count}项)</span>` : "-"}</td>
                  <td>${riskBadge(s.warning_level, s.warning_score)}</td>
                  <td><button class="btn btn-sm btn-outline btn-open-student" data-sid="${esc(s.student_id)}">360° 档案</button></td>
                </tr>
              `
                )
                .join("")}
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
          <div class="form-field"><label>学号 *</label><input name="student_id" placeholder="如 S2024999" required /></div>
          <div class="form-field"><label>姓名 *</label><input name="name" required /></div>
          <div class="form-field"><label>班级</label><input name="class_name" value="计科2401" /></div>
          <div class="form-field"><label>初始选修课程</label><select name="course_id">${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}</select></div>
          <div style="grid-column:1/-1;display:flex;justify-content:flex-end;"><button type="submit" class="btn btn-primary">创建学生</button></div>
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

  async function openStudentDrawer(sid) {
    try {
      const s = await Api.getStudent(sid);
      const courseOpts = s.enrollments.map((e) => `<option value="${esc(e.course_id)}">${esc(e.course_id)} ${esc(e.course_name)}</option>`).join("");
      openDrawer(
        `学生 360° 档案 · ${s.name} (${s.student_id})`,
        `
        <div class="card" style="box-shadow:none;background:#f8fafc;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <div><strong>${esc(s.name)}</strong> · ${esc(s.class_name)} · ${esc(s.major)}</div>
            <div>${riskBadge(s.warning_level, s.warning_score)}</div>
          </div>
          <div class="toolbar" style="margin-top:8px;">
            <span class="badge badge-info">综合 GPA: ${Number(s.gpa).toFixed(2)}</span>
            <span class="badge badge-muted">平均总评: ${s.avg_score}</span>
            <span class="badge badge-ok">出勤率: ${s.attendance_rate}%</span>
            <span class="badge badge-muted">邮箱: ${esc(s.email)}</span>
          </div>
          ${s.warning_reasons.length ? `<div style="margin-top:8px;color:#c92a2a;font-size:var(--font-secondary);">预警触发原因：${s.warning_reasons.map(esc).join("；")}</div>` : ""}
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 10px;">各科平时/期末成绩与 GPA 明细（可实时修改重算）</h4>
          <div class="table-wrap">
            <table>
              <thead><tr><th>课程</th><th>考勤</th><th>作业</th><th>平时</th><th>期末</th><th>总评</th><th>操作</th></tr></thead>
              <tbody>
                ${s.enrollments
                  .map(
                    (e) => `
                  <tr>
                    <td><strong>${esc(e.course_id)}</strong><div class="card-sub">${esc(e.course_name)} (${esc(e.teacher_name)})</div></td>
                    <td>${e.attendance_score}</td>
                    <td><input class="score-input" aria-label="${esc(e.course_id)} 作业分" type="number" min="0" max="100" step="0.5" value="${e.homework_score}" id="g-hw-${esc(e.course_id)}" /></td>
                    <td><strong>${e.regular_score}</strong></td>
                    <td><input class="score-input" aria-label="${esc(e.course_id)} 期末分" type="number" min="0" max="100" step="0.5" value="${e.exam_score}" id="g-ex-${esc(e.course_id)}" /></td>
                    <td><strong>${e.final_score}</strong><div class="card-sub">GP ${e.grade_point}</div></td>
                    <td><button class="btn btn-sm btn-primary btn-save-grade" data-cid="${esc(e.course_id)}">保存</button></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card" style="box-shadow:none;">
          <h4 style="margin:0 0 10px;">课堂考勤点名登记（联动更新考勤分与总评）</h4>
          <form id="form-att" class="form-grid">
            <div class="form-field"><label>课程</label><select name="course_id">${courseOpts}</select></div>
            <div class="form-field"><label>状态</label><select name="status"><option>出勤</option><option>迟到</option><option>请假</option><option>缺勤</option></select></div>
            <div class="form-field"><label>备注</label><input name="remark" value="课堂随堂点名" /></div>
            <div style="display:flex;align-items:flex-end;"><button type="submit" class="btn btn-sm btn-emerald">登记考勤</button></div>
          </form>
          <div style="margin-top:8px;max-height:110px;overflow:auto;">
            ${s.attendance_records.slice(0, 8).map((a) => `<span class="badge ${a.status === "缺勤" ? "badge-danger" : a.status === "迟到" ? "badge-warn" : "badge-muted"}" style="margin:2px;">${esc(a.date)} ${esc(a.course_id)} ${esc(a.status)}</span>`).join("")}
          </div>
        </div>

        <div class="grid-2">
          <div class="card" style="box-shadow:none;">
            <h4 style="margin:0 0 8px;">不良记录管理</h4>
            <form id="form-mc" class="form-grid">
              <div class="form-field"><label>严重等级</label><select name="severity"><option value="1">1 - 轻微</option><option value="2">2 - 一般</option><option value="3">3 - 严重</option></select></div>
              <div class="form-field"><label>说明 *</label><input name="description" placeholder="违纪/缺勤说明" required /></div>
              <div><button type="submit" class="btn btn-sm btn-rose">登记不良记录</button></div>
            </form>
            <div style="margin-top:8px;">
              ${s.misconduct_records.length === 0 ? '<div class="card-sub">暂无不良记录</div>' : s.misconduct_records.map((m) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #f1f5f9;font-size:var(--font-secondary);"><span>${misconductBadge(m.severity, m.severity_label)} ${esc(m.description)}</span><button class="btn btn-sm btn-outline btn-del-mc" data-rid="${esc(m.record_id)}">撤销</button></div>`).join("")}
            </div>
          </div>

          <div class="card" style="box-shadow:none;">
            <h4 style="margin:0 0 8px;">获奖 / 竞赛 / 学术交流</h4>
            <form id="form-ach" class="form-grid">
              <div class="form-field"><label>类别</label><select name="category"><option>竞赛</option><option>获奖</option><option>学术交流</option></select></div>
              <div class="form-field"><label>级别</label><select name="level"><option>校级</option><option>省级</option><option>国家级</option><option>国际级</option></select></div>
              <div class="form-field" style="grid-column:1/-1;"><label>成果名称 *</label><input name="title" placeholder="如：蓝桥杯省一等奖" required /></div>
              <div><button type="submit" class="btn btn-sm btn-primary">添加成果</button></div>
            </form>
            <div style="margin-top:8px;">
              ${s.achievements.length === 0 ? '<div class="card-sub">暂无成果记录</div>' : s.achievements.map((a) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #f1f5f9;font-size:var(--font-secondary);"><span><span class="badge badge-ok">${esc(a.level)}·${esc(a.category)}</span> ${esc(a.title)}</span><button class="btn btn-sm btn-outline btn-del-ach" data-rid="${esc(a.record_id)}">删除</button></div>`).join("")}
            </div>
          </div>
        </div>
      `
      );

      document.querySelectorAll(".btn-save-grade").forEach((btn) => {
        btn.onclick = async () => {
          const cid = btn.dataset.cid;
          const hw = parseFloat(document.getElementById(`g-hw-${cid}`).value);
          const ex = parseFloat(document.getElementById(`g-ex-${cid}`).value);
          try {
            await Api.updateGrade(sid, cid, { homework_score: hw, exam_score: ex });
            toast("成绩已保存并重算 GPA", "success");
            openStudentDrawer(sid);
            if (state.currentView === "students") renderStudents();
          } catch (err) {
            toast(err.message, "error");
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

  // =========================================================================
  // 5. Smart Search View
  // =========================================================================
  async function renderSearch() {
    await ensureCourses();
    const sf = state.searchState;
    const res = await Api.search(sf);
    const m = res.metrics;
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">精确查找 / 模糊查找 / 区间查找引擎</h3>
            <div class="card-sub">精确查找直连手写 HashTable O(1)；模糊查找使用 Trie 前缀索引 + KMP 模式匹配并高亮命中关键词；区间查找使用二分边界检索</div>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${sf.mode === "fuzzy" ? "active" : ""}" data-mode="fuzzy">🔍 模糊查找 (Trie + KMP 高亮)</button>
          <button class="tab-btn ${sf.mode === "exact" ? "active" : ""}" data-mode="exact">🎯 精确查找 (HashTable O(1))</button>
          <button class="tab-btn ${sf.mode === "range" ? "active" : ""}" data-mode="range">📏 GPA 区间查找 (二分上下界)</button>
        </div>

        <div class="toolbar" style="margin-bottom:12px;">
          ${
            sf.mode === "range"
              ? `
            <label>GPA 下限:</label><input id="q-min-gpa" type="number" step="0.1" min="0" max="4" value="${esc(sf.min_gpa)}" style="width:90px;" />
            <label>GPA 上限:</label><input id="q-max-gpa" type="number" step="0.1" min="0" max="4" value="${esc(sf.max_gpa)}" style="width:90px;" />
          `
              : `
            <input class="query-input" id="q-text" aria-label="检索词" placeholder="${sf.mode === "exact" ? "输入精确学号/工号/课程号，如 S2024001、T1001、CS101" : "输入姓名、课程、奖项、竞赛或不良关键词，如 蓝桥杯、缺席、算法"}" value="${esc(sf.query)}" />
            <select id="q-target">
              <option value="all" ${sf.target === "all" ? "selected" : ""}>全部实体</option>
              <option value="student" ${sf.target === "student" ? "selected" : ""}>仅学生</option>
              <option value="teacher" ${sf.target === "teacher" ? "selected" : ""}>仅教师</option>
              <option value="course" ${sf.target === "course" ? "selected" : ""}>仅课程</option>
            </select>
          `
          }
          <select id="q-course">
            <option value="">不限课程</option>
            ${state.courses.map((c) => `<option value="${esc(c.course_id)}" ${sf.course_id === c.course_id ? "selected" : ""}>${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
          </select>
          <button class="btn btn-primary" id="q-run-btn">执行查找</button>
        </div>

        <div class="algo-pill" style="margin-bottom:14px;">
          <span><strong>执行路径：</strong>${esc(m.algorithm)}</span>
          <span><strong>命中结果：</strong>${m.hit_count} 条</span>
          <span><strong>比较/步数：</strong>${m.comparisons} 次</span>
          <span><strong>检索耗时：</strong>${m.elapsed_ms} ms</span>
        </div>

        <div class="grid-2">
          ${
            res.results.length === 0
              ? `<div class="card-sub">未找到匹配记录，请尝试输入如 <strong>S2024001</strong>、<strong>T1001</strong>、<strong>蓝桥杯</strong>、<strong>算法</strong> 或调整区间。</div>`
              : res.results
                  .slice(0, 40)
                  .map((item) => {
                    const r = item.record;
                    const q = sf.mode === "fuzzy" ? sf.query : "";
                    if (item.entity_type === "student") {
                      const achs = (r.achievements || []).map((a) => `${a.level}${a.category}:${a.title}`).join("；");
                      const mcs = (r.misconduct_records || []).map((x) => `${x.severity_label}:${x.description}`).join("；");
                      return `
                        <div class="card" style="box-shadow:none;background:#f8fafc;">
                          <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div><span class="badge badge-info">学生</span> <strong>${highlightText(r.student_id, q)}</strong> · ${highlightText(r.name, q)} (${highlightText(r.class_name, q)})</div>
                            <button class="btn btn-sm btn-outline btn-open-stu-search" data-sid="${esc(r.student_id)}">查看详情</button>
                          </div>
                          <div class="card-sub" style="margin-top:6px;">GPA: <strong>${r.gpa}</strong> · 平均分: ${r.avg_score} · 出勤率: ${r.attendance_rate}% · ${esc(item.matched_field)}</div>
                          ${achs ? `<div style="font-size:var(--font-secondary);margin-top:4px;">🏆 成果：${highlightText(achs, q)}</div>` : ""}
                          ${mcs ? `<div style="font-size:var(--font-secondary);margin-top:4px;color:#c92a2a;">⚠️ 不良：${highlightText(mcs, q)}</div>` : ""}
                        </div>
                      `;
                    }
                    if (item.entity_type === "teacher") {
                      return `
                        <div class="card" style="box-shadow:none;background:#f8fafc;">
                          <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div><span class="badge badge-emerald badge-ok">教师</span> <strong>${highlightText(r.teacher_id, q)}</strong> · ${highlightText(r.name, q)} (${highlightText(r.title, q)})</div>
                            <button class="btn btn-sm btn-outline btn-open-tea-search" data-tid="${esc(r.teacher_id)}">查看详情</button>
                          </div>
                          <div class="card-sub" style="margin-top:6px;">课程: ${highlightText((r.course_names || []).join(" / "), q)} · 授课评价: <strong>${r.evaluation_score}</strong> 分 · ${esc(item.matched_field)}</div>
                        </div>
                      `;
                    }
                    return `
                      <div class="card" style="box-shadow:none;background:#f8fafc;">
                        <div><span class="badge badge-warn">课程</span> <strong>${highlightText(r.course_id, q)}</strong> · ${highlightText(r.name, q)}</div>
                        <div class="card-sub" style="margin-top:6px;">${highlightText(r.description || "", q)}</div>
                      </div>
                    `;
                  })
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

  // =========================================================================
  // 6. Academic Warnings View
  // =========================================================================
  async function renderWarnings() {
    const data = await Api.getWarnings({ top_k: 60, min_risk: 15 });
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">智慧学业预警中心（手写最大堆 BinaryHeap Top-K 实时排序）</h3>
            <div class="card-sub">综合挂科课程数、低 GPA、高缺勤率与不良记录严重度计算风险值，支持一键通知预警学生及任课教师</div>
          </div>
          <button class="btn btn-rose" id="btn-warn-notify">🚨 一键群发模拟预警通知（${data.total_flagged} 人）</button>
        </div>

        <div class="algo-pill" style="margin-bottom:14px;">
          <span><strong>调度数据结构：</strong>${esc(data.metrics.algorithm)}</span>
          <span><strong>预警人数：</strong>${data.total_flagged} 人</span>
          <span><strong>提取耗时：</strong>${data.metrics.elapsed_ms} ms</span>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>风险排名</th>
                <th>学号 / 姓名</th>
                <th>预警等级</th>
                <th>GPA / 挂科数</th>
                <th>缺勤率</th>
                <th>不良记录</th>
                <th>触发原因</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              ${data.items
                .map(
                  (s, idx) => `
                <tr>
                  <td><strong>#${idx + 1}</strong></td>
                  <td><strong>${esc(s.student_id)}</strong> · ${esc(s.name)}<div class="card-sub">${esc(s.class_name)}</div></td>
                  <td>${riskBadge(s.warning_level, s.warning_score)}</td>
                  <td><strong>${s.gpa}</strong> / ${s.failed_count} 科挂科</td>
                  <td>${s.attendance_summary.absence_rate}%</td>
                  <td>${misconductBadge(s.max_misconduct_severity, s.max_misconduct_label)}</td>
                  <td>${s.warning_reasons.map((r) => `<span class="badge badge-warn" style="margin:2px;">${esc(r)}</span>`).join("")}</td>
                  <td><button class="btn btn-sm btn-outline btn-warn-stu" data-sid="${esc(s.student_id)}">档案处理</button></td>
                </tr>
              `
                )
                .join("")}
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

  // =========================================================================
  // 7. Notifications & Inbox View
  // =========================================================================
  async function renderNotifications() {
    await ensureCourses();
    const actor = Api.getActor();
    const [history, inbox] = await Promise.all([
      Api.getNotifications(),
      Api.getInbox(actor.user_id, actor.role),
    ]);
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="card">
        <div class="tabs">
          <button class="tab-btn ${state.notifTab === "send" ? "active" : ""}" id="nt-tab-send">📤 模拟多通道群发台</button>
          <button class="tab-btn ${state.notifTab === "inbox" ? "active" : ""}" id="nt-tab-inbox">📥 我的收件箱 (${esc(actor.name)} · 未读 ${inbox.unread_count})</button>
        </div>

        ${
          state.notifTab === "send"
            ? `
          <div class="grid-2">
            <div>
              <h4 style="margin:0 0 10px;">编辑并调度模拟通知（手写最大堆优先队列派发）</h4>
              <form id="form-notif" class="form-grid">
                <div class="form-field">
                  <label>通知渠道</label>
                  <select name="channel" id="nf-channel">
                    <option value="both">邮件 + 手机短信双通道</option>
                    <option value="email">仅学院邮件模拟</option>
                    <option value="sms">仅手机短信模拟</option>
                  </select>
                </div>
                <div class="form-field">
                  <label>优先级（决定最大堆出队顺序）</label>
                  <select name="priority" id="nf-priority">
                    <option value="urgent">紧急 (优先级 100)</option>
                    <option value="high" selected>重要 (优先级 70)</option>
                    <option value="normal">普通 (优先级 30)</option>
                  </select>
                </div>
                <div class="form-field">
                  <label>定向群发范围</label>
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
                  <label>附加对象 (按范围选填)</label>
                  <select name="course_id" id="nf-course">
                    ${state.courses.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} ${esc(c.name)}</option>`).join("")}
                  </select>
                  <input name="recipient_id" id="nf-rid" class="hidden" placeholder="输入学号或工号，如 S2024001" />
                </div>
                <div class="form-field" style="grid-column:1/-1;">
                  <label>通知标题 *</label>
                  <input name="title" id="nf-title" value="关于开展《数据结构与算法基础》实验答辩与答疑的通知" required />
                </div>
                <div class="form-field" style="grid-column:1/-1;">
                  <label>通知正文 *</label>
                  <textarea name="content" id="nf-content" rows="4" required>各位老师、同学：本周五下午 14:00 将开展课程算法实验答辩与集中答疑辅导，请各位任课教师提前核对平时成绩与考勤记录，请同学们准时参加。</textarea>
                </div>
                <div style="grid-column:1/-1;" class="toolbar">
                  <button type="submit" class="btn btn-primary">🚀 立即模拟发送</button>
                  <button type="button" class="btn btn-outline" id="nf-tpl-warn">填充学业预警模板</button>
                </div>
              </form>
            </div>

            <div class="preview-stack">
              <div class="sim-email" id="preview-email-card">
                <div class="sim-email-head">
                  <div><strong>📧 模拟校园邮件预览</strong></div>
                  <div class="card-sub">发件人：smartteach-noreply@edu.cn · 收件范围：<span id="pv-target">全院师生</span></div>
                  <div style="margin-top:4px;">主题：<strong id="pv-email-title"></strong></div>
                </div>
                <div class="sim-email-body" id="pv-email-body"></div>
              </div>

              <div class="sim-phone" id="preview-phone-card">
                <div class="sim-phone-bar"><span>中国教育网 5G</span><span>22:45</span></div>
                <div class="sim-phone-screen">
                  <div class="sms-sender">📱 智慧教学短信网关 · 模拟弹窗</div>
                  <div class="sms-bubble" id="pv-sms-body"></div>
                </div>
              </div>
            </div>
          </div>

          <div style="margin-top:22px;">
            <h4 style="margin:0 0 10px;">模拟网关发送历史日志</h4>
            <div class="table-wrap">
              <table>
                <thead><tr><th>时间</th><th>渠道 / 优先级</th><th>定向范围</th><th>标题</th><th>送达 / 已读</th></tr></thead>
                <tbody>
                  ${history
                    .map(
                      (n) => `
                    <tr>
                      <td>${esc(n.created_at)}</td>
                      <td><span class="badge badge-info">${esc(n.channel)}</span> <span class="badge ${n.priority === "urgent" ? "badge-danger" : "badge-muted"}">${esc(n.priority)}</span></td>
                      <td>${esc(n.target_label)}</td>
                      <td><strong>${esc(n.title)}</strong><div class="card-sub">${esc(n.content.slice(0, 60))}...</div></td>
                      <td>${n.total_recipients} 人送达 / <strong>${n.read_count}</strong> 已读</td>
                    </tr>
                  `
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `
            : `
          <div>
            <div class="card-sub" style="margin-bottom:12px;">切换顶栏角色到任意教师或学生后，可在此验证“定向通知已送达”及“标记已读”闭环效果。</div>
            ${
              inbox.items.length === 0
                ? `<div class="card-sub">当前角色收件箱暂无消息。</div>`
                : inbox.items
                    .map(
                      (item) => `
                  <div class="card" style="box-shadow:none;background:${item.read ? "#f8fafc" : "#fff"};border-left:4px solid ${item.read ? "#cbd5e1" : "#3b5bdb"};margin-bottom:10px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                      <div>
                        ${item.read ? '<span class="badge badge-muted">已读</span>' : '<span class="badge badge-danger">未读</span>'}
                        <span class="badge badge-info">${esc(item.channel)}</span>
                        <strong>${esc(item.title)}</strong>
                      </div>
                      <div class="toolbar">
                        <span class="card-sub">${esc(item.created_at)}</span>
                        ${!item.read ? `<button class="btn btn-sm btn-primary btn-mark-read" data-nid="${esc(item.notification_id)}">标记已读</button>` : ""}
                      </div>
                    </div>
                    <div style="margin-top:8px;font-size:var(--font-body);">${esc(item.content)}</div>
                    <div class="card-sub" style="margin-top:6px;">来自：${esc(item.sender_name)} · 目标范围：${esc(item.target_label)}</div>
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

  // =========================================================================
  // 8. Algorithm Benchmark Lab View
  // =========================================================================
  async function renderBenchmark(existingData = null) {
    const main = document.getElementById("main-content");
    const res = existingData || (await Api.runBenchmark({ type: state.benchmarkType, scale: state.benchmarkScale, keyword: state.benchmarkKeyword }));

    main.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">⚡ 算法性能基准实验室（现场跑分与复杂度对比）</h3>
            <div class="card-sub">使用同一份仿真数据现场运行多种手写数据结构与算法，直观验证 O(n²) 与 O(n log n) / O(log n) / O(1) 的性能差距</div>
          </div>
        </div>

        <div class="toolbar" style="margin-bottom:14px;">
          <select id="bm-type">
            <option value="sort" ${state.benchmarkType === "sort" ? "selected" : ""}>实验一：排序算法对比 (快排 vs 归并 vs 堆排 vs 插入 vs 冒泡)</option>
            <option value="exact_search" ${state.benchmarkType === "exact_search" ? "selected" : ""}>实验二：精确查找对比 (顺序查找 vs 二分查找 vs 手写哈希表)</option>
            <option value="fuzzy_search" ${state.benchmarkType === "fuzzy_search" ? "selected" : ""}>实验三：模糊匹配对比 (暴力匹配 vs KMP vs Trie 前缀树)</option>
          </select>
          <select id="bm-scale">
            ${[100, 500, 1000, 2500, 5000].map((n) => `<option value="${n}" ${state.benchmarkScale === n ? "selected" : ""}>数据规模 N = ${n}</option>`).join("")}
          </select>
          <input id="bm-kw" placeholder="模糊匹配关键词" value="${esc(state.benchmarkKeyword)}" class="${state.benchmarkType === "fuzzy_search" ? "" : "hidden"}" style="width:140px;" />
          <button class="btn btn-primary" id="bm-run-btn">▶ 运行基准测试</button>
        </div>

        <div class="algo-pill" style="margin-bottom:16px;">
          <span><strong>测试任务：</strong>${esc(res.target_description)}</span>
          ${res.hash_stats ? `<span><strong>哈希表状态：</strong>桶数 ${res.hash_stats.capacity} / 负载因子 ${res.hash_stats.load_factor} / 最大链长 ${res.hash_stats.max_chain_length}</span>` : ""}
          ${res.trie_stats ? `<span><strong>Trie 索引状态：</strong>总节点 ${res.trie_stats.node_count} / 词条 ${res.trie_stats.word_count} / 最大深度 ${res.trie_stats.max_depth}</span>` : ""}
        </div>

        <div class="grid-2" style="margin-bottom:16px;">
          <div class="card" style="box-shadow:none;background:#f8fafc;">
            <h4 style="margin:0 0 8px;">实测耗时对比 (ms，越低越快)</h4>
            <div class="chart-box" id="bm-chart-time"></div>
          </div>
          <div class="card" style="box-shadow:none;background:#f8fafc;">
            <h4 style="margin:0 0 8px;">核心比较/访问次数对比 (越低越优)</h4>
            <div class="chart-box" id="bm-chart-cmp"></div>
          </div>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>算法名称</th>
                <th>时间复杂度</th>
                <th>耗时</th>
                <th>比较/步数</th>
                <th>附加指标 / 说明</th>
              </tr>
            </thead>
            <tbody>
              ${res.results
                .map((r) => {
                  const timeVal = r.elapsed_ms !== undefined ? (r.elapsed_ms === null ? "已跳过" : `${r.elapsed_ms} ms`) : `${r.total_ms} ms (均 ${r.avg_us} μs)`;
                  const cmpVal = r.comparisons !== undefined ? (r.comparisons === null ? "-" : r.comparisons.toLocaleString()) : `${r.avg_comparisons} 次/查`;
                  const extra =
                    r.skipped
                      ? `<span class="badge badge-warn">${esc(r.note)}</span>`
                      : r.swaps !== undefined
                      ? `交换/移动 ${r.swaps.toLocaleString()} 次 · ${r.stable ? '<span class="badge badge-ok">稳定</span>' : '<span class="badge badge-muted">不稳定</span>'} · 空间 ${esc(r.space_complexity)}`
                      : r.hits !== undefined
                      ? `命中 ${r.hits} 条记录`
                      : `样本查询 ${res.queries} 次`;
                  return `
                    <tr>
                      <td><strong>${esc(r.label)}</strong></td>
                      <td><span class="badge badge-info">${esc(r.time_complexity)}</span></td>
                      <td><strong>${esc(timeVal)}</strong></td>
                      <td>${esc(cmpVal)}</td>
                      <td>${extra}</td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    const activeItems = res.results.filter((r) => !r.skipped);
    const labels = activeItems.map((r) => r.label.split(" ")[0]);
    const times = activeItems.map((r) => (r.elapsed_ms !== undefined ? r.elapsed_ms : r.total_ms));
    const cmps = activeItems.map((r) => (r.comparisons !== undefined ? r.comparisons : r.avg_comparisons));

    Charts.drawBarChart(
      document.getElementById("bm-chart-time"),
      labels,
      [{ name: "耗时 (ms)", data: times, color: "#3b5bdb" }],
      { unit: " ms" }
    );
    Charts.drawBarChart(
      document.getElementById("bm-chart-cmp"),
      labels,
      [{ name: res.benchmark_type === "exact_search" ? "平均比较次数" : "总比较次数", data: cmps, color: "#0ca678" }]
    );

    document.getElementById("bm-type").onchange = (e) => {
      state.benchmarkType = e.target.value;
      document.getElementById("bm-kw").classList.toggle("hidden", state.benchmarkType !== "fuzzy_search");
    };

    document.getElementById("bm-run-btn").onclick = async () => {
      state.benchmarkType = document.getElementById("bm-type").value;
      state.benchmarkScale = parseInt(document.getElementById("bm-scale").value, 10);
      state.benchmarkKeyword = document.getElementById("bm-kw").value || "算法";
      const fresh = await Api.runBenchmark({
        type: state.benchmarkType,
        scale: state.benchmarkScale,
        keyword: state.benchmarkKeyword,
      });
      toast("基准测试运行完成", "success");
      renderBenchmark(fresh);
    };
  }

  // =========================================================================
  // 9. Data I/O & Audit Logs View
  // =========================================================================
  async function renderIO() {
    const data = await Api.getLogs();
    refreshSidebarStats(data.ds_stats);
    const ds = data.ds_stats;
    const main = document.getElementById("main-content");

    main.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <h3 class="card-title" style="margin-bottom:10px;">数据结构输入 / 输出 (JSON & CSV)</h3>
          <div class="card-sub" style="margin-bottom:12px;">CSV 导出采用 UTF-8-SIG 编码，Windows Excel 可直接双击打开无乱码。</div>
          <div class="toolbar" style="margin-bottom:14px;">
            <a class="btn btn-primary" href="/api/io/export/json" download>⬇ 导出全量 JSON</a>
            <a class="btn btn-outline" href="/api/io/export/csv/students" download>⬇ 导出学生汇总 CSV</a>
            <a class="btn btn-outline" href="/api/io/export/csv/teachers" download>⬇ 导出教师汇总 CSV</a>
            <a class="btn btn-outline" href="/api/io/export/csv/grades" download>⬇ 导出成绩明细 CSV</a>
          </div>

          <div class="form-grid" style="border-top:1px solid #e2e8f0;padding-top:12px;">
            <div class="form-field">
              <label>导入 JSON 备份恢复</label>
              <input type="file" id="io-json-file" accept=".json" />
              <button class="btn btn-sm btn-emerald" id="io-json-btn">上传并恢复 JSON</button>
            </div>
            <div class="form-field">
              <label>导入 CSV 增量更新 (支持学生表或成绩表)</label>
              <select id="io-csv-type">
                <option value="students">学生档案 CSV</option>
                <option value="grades">课程成绩 CSV</option>
              </select>
              <input type="file" id="io-csv-file" accept=".csv" />
              <button class="btn btn-sm btn-emerald" id="io-csv-btn">上传并导入 CSV</button>
            </div>
          </div>

          <div style="margin-top:14px;padding-top:12px;border-top:1px solid #e2e8f0;">
            <button class="btn btn-rose" id="io-reset-btn">🔄 一键重置为默认教学仿真数据</button>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title" style="margin-bottom:10px;">手写数据结构实时运行状态面板</h3>
          <div class="grid-2" style="gap:10px;">
            <div class="card" style="box-shadow:none;background:#f8fafc;padding:12px;">
              <strong>学生 HashTable</strong>
              <div class="card-sub">元素 ${ds.student_hash_table.size} / 桶容量 ${ds.student_hash_table.capacity}</div>
              <div class="card-sub">负载因子 ${ds.student_hash_table.load_factor} · 碰撞 ${ds.student_hash_table.collisions} · 最长链 ${ds.student_hash_table.max_chain_length}</div>
            </div>
            <div class="card" style="box-shadow:none;background:#f8fafc;padding:12px;">
              <strong>Trie 前缀树索引</strong>
              <div class="card-sub">树节点 ${ds.search_trie.node_count} 个</div>
              <div class="card-sub">索引词条 ${ds.search_trie.word_count} · 最大深度 ${ds.search_trie.max_depth}</div>
            </div>
            <div class="card" style="box-shadow:none;background:#f8fafc;padding:12px;">
              <strong>AdjacencyGraphIndex 邻接表</strong>
              <div class="card-sub">课程↔教师边 ${ds.graph_index.teacher_course_edges} 条</div>
              <div class="card-sub">课程↔学生边 ${ds.graph_index.student_course_edges} 条 · 有向边 ${ds.graph_index.total_directed_edges}</div>
            </div>
            <div class="card" style="box-shadow:none;background:#f8fafc;padding:12px;">
              <strong>DoublyLinkedList 审计链表</strong>
              <div class="card-sub">当前日志节点 ${ds.audit_linked_list.size} / ${ds.audit_linked_list.max_size}</div>
              <div class="card-sub">头尾哨兵 O(1) 写入与淘汰</div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">系统操作审计日志（手写双向链表逆序输出）</h3>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>时间</th><th>操作者</th><th>动作类型</th><th>详细描述</th></tr></thead>
            <tbody>
              ${data.logs
                .map(
                  (l) => `
                <tr>
                  <td>${esc(l.timestamp)}</td>
                  <td><strong>${esc(l.actor)}</strong></td>
                  <td><span class="badge badge-info">${esc(l.action)}</span></td>
                  <td>${esc(l.detail)}</td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("io-json-btn").onclick = async () => {
      const f = document.getElementById("io-json-file").files[0];
      if (!f) return toast("请先选择 JSON 文件", "error");
      try {
        await Api.importJsonFile(f);
        toast("JSON 数据恢复成功", "success");
        initRoleOptions();
        renderIO();
      } catch (err) {
        toast(err.message, "error");
      }
    };

    document.getElementById("io-csv-btn").onclick = async () => {
      const f = document.getElementById("io-csv-file").files[0];
      const entity = document.getElementById("io-csv-type").value;
      if (!f) return toast("请先选择 CSV 文件", "error");
      try {
        const res = await Api.importCsvFile(entity, f);
        toast(`CSV 导入完成：新增 ${res.created} 条，更新 ${res.updated} 条`, "success");
        renderIO();
      } catch (err) {
        toast(err.message, "error");
      }
    };

    document.getElementById("io-reset-btn").onclick = async () => {
      await Api.resetDemo();
      toast("已重置为默认教学仿真数据", "success");
      initRoleOptions();
      renderIO();
    };
  }

  // =========================================================================
  // Global Event Bindings
  // =========================================================================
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

    document.getElementById("role-select").onchange = (e) => {
      const [role, user_id, name] = e.target.value.split("|");
      Api.setActor({ role, user_id, name });
      updateRoleBanner();
      refreshInboxBadge();
      toast(`已切换视角为：${name} (${role})`, "success");
      if (state.currentView === "notifications") renderNotifications();
    };

    document.getElementById("open-inbox-btn").onclick = () => {
      state.notifTab = "inbox";
      switchView("notifications");
    };

    document.getElementById("topbar-search-btn").onclick = () => {
      const q = document.getElementById("topbar-search-input").value.trim();
      state.searchState.query = q;
      state.searchState.mode = /^[STC]\d+/i.test(q) ? "exact" : "fuzzy";
      switchView("search");
    };
    document.getElementById("topbar-search-input").onkeydown = (e) => {
      if (e.key === "Enter") document.getElementById("topbar-search-btn").click();
    };

    document.getElementById("open-login-btn").onclick = () => {
      openModal(
        "账号密码登录（加盐 PBKDF2-SHA256 验证）",
        `
        <form id="form-login" class="form-grid">
          <div class="form-field" style="grid-column:1/-1;">
            <label>账号 (如 admin / T1001 / S2024001)</label>
            <input name="user_id" value="admin" required />
          </div>
          <div class="form-field" style="grid-column:1/-1;">
            <label>密码 (默认管理员 admin123，教师/学生 123456)</label>
            <input name="password" type="password" value="admin123" required />
          </div>
          <div style="grid-column:1/-1;display:flex;justify-content:flex-end;">
            <button type="submit" class="btn btn-primary">验证并登录</button>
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
    await initRoleOptions();
    await refreshInboxBadge();
    await switchView("dashboard");
  }

  window.addEventListener("DOMContentLoaded", bootstrap);
})();
