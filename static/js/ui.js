// 各页面共用的文本显示、状态标记和浮层。

export function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function highlightText(text, query) {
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

export function toast(message, type = "info") {
  const box = document.querySelector("dialog[open] .toast-container") || document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

export function metric(label, value) {
  return `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`;
}

export function emptyRow(columns, message) {
  return `<tr><td colspan="${columns}" class="table-empty">${esc(message)}</td></tr>`;
}

export function openDrawer(title, html) {
  const drawer = document.getElementById("drawer-overlay");
  const heading = document.getElementById("drawer-title");
  const body = document.getElementById("drawer-body");
  // 保存后只刷新同一份档案时，继续停在刚编辑的位置。
  const scrollTop = drawer.open && heading.textContent === title ? body.scrollTop : 0;
  heading.textContent = title;
  body.innerHTML = html;
  if (!drawer.open) drawer.showModal();
  body.scrollTop = scrollTop;
}

export function closeDrawer() {
  document.getElementById("drawer-overlay").close();
}

export function openModal(title, html) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = html;
  const modal = document.getElementById("modal-overlay");
  if (!modal.open) modal.showModal();
}

export function closeModal() {
  document.getElementById("modal-overlay").close();
}

export function riskBadge(level, score) {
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

export function misconductBadge(sev) {
  if (!sev || sev === 0) return `<span class="badge badge-ok">无不良记录</span>`;
  if (sev === 1) return `<span class="badge badge-info">轻微</span>`;
  if (sev === 2) return `<span class="badge badge-warn">一般</span>`;
  return `<span class="badge badge-danger">严重</span>`;
}
