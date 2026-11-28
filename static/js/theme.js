// 在样式加载前恢复配色，避免夜间打开时先闪一下白色页面。
(() => {
  const storageKey = "smartTeaching.theme";
  const root = document.documentElement;

  function applyTheme(value) {
    const theme = value === "night" ? "night" : "classic";
    const select = document.getElementById("theme-select");
    if (select) select.value = theme;
    if (root.dataset.theme === theme) return;
    root.dataset.theme = theme;
    window.dispatchEvent(new Event("themechange"));
  }

  try {
    applyTheme(localStorage.getItem(storageKey));
  } catch {
    // 浏览器禁用本地存储时，首屏使用 HTML 的默认配色。
  }

  document.addEventListener("DOMContentLoaded", () => {
    const select = document.getElementById("theme-select");
    select.value = root.dataset.theme;
    select.addEventListener("change", () => {
      applyTheme(select.value);
      try {
        localStorage.setItem(storageKey, select.value);
      } catch {
        // 无法记住偏好时，当前页面仍能正常切换。
      }
    });
  });

  window.addEventListener("storage", event => {
    if (event.key === storageKey || event.key === null) applyTheme(event.newValue);
  });
})();
