/**
 * Zero-dependency high-DPI Canvas chart engine for Smart Teaching System.
 */
window.SmartCharts = (function () {
  const PALETTE = ["#3b5bdb", "#0ca678", "#f59f00", "#e03131", "#0c8599", "#7950f2"];

  function setupCanvas(container) {
    container.innerHTML = "";
    const canvas = document.createElement("canvas");
    const tooltip = document.createElement("div");
    tooltip.className = "chart-tooltip hidden";
    container.appendChild(canvas);
    container.appendChild(tooltip);

    const rect = container.getBoundingClientRect();
    const width = Math.max(280, Math.floor(rect.width || 480));
    const height = Math.max(220, Math.floor(rect.height || 280));
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";

    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    return { canvas, ctx, tooltip, width, height };
  }

  function attachTooltip(canvas, tooltip, hitAreas) {
    canvas.onmousemove = function (e) {
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      let hit = null;
      for (let i = 0; i < hitAreas.length; i++) {
        const a = hitAreas[i];
        if (a.type === "rect") {
          if (mx >= a.x && mx <= a.x + a.w && my >= a.y && my <= a.y + a.h) {
            hit = a;
            break;
          }
        } else if (a.type === "circle") {
          const dx = mx - a.cx;
          const dy = my - a.cy;
          if (dx * dx + dy * dy <= a.r * a.r) {
            hit = a;
            break;
          }
        } else if (a.type === "donut") {
          const dx = mx - a.cx;
          const dy = my - a.cy;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist >= a.rIn && dist <= a.rOut) {
            let ang = Math.atan2(dy, dx);
            if (ang < -Math.PI / 2) ang += Math.PI * 2;
            if (ang >= a.start && ang <= a.end) {
              hit = a;
              break;
            }
          }
        }
      }
      if (hit) {
        tooltip.textContent = hit.text;
        tooltip.classList.remove("hidden");
        tooltip.style.left = Math.min(rect.width - 140, Math.max(8, mx + 10)) + "px";
        tooltip.style.top = Math.max(6, my - 30) + "px";
      } else {
        tooltip.classList.add("hidden");
      }
    };
    canvas.onmouseleave = function () {
      tooltip.classList.add("hidden");
    };
  }

  function formatNumber(val) {
    if (val === null || val === undefined || isNaN(val)) return "-";
    if (Math.abs(val) >= 10000) return (val / 1000).toFixed(1) + "k";
    if (Number.isInteger(val)) return String(val);
    return Number(val).toFixed(2).replace(/\.?0+$/, "");
  }

  function drawBarChart(container, labels, seriesList, options = {}) {
    if (!container) return;
    const { canvas, ctx, tooltip, width, height } = setupCanvas(container);
    if (!labels || labels.length === 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "13px sans-serif";
      ctx.fillText("暂无图表数据", width / 2 - 40, height / 2);
      return;
    }

    const pad = { top: 34, right: 18, bottom: 44, left: 52 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let maxVal = 0;
    seriesList.forEach((s) => {
      s.data.forEach((v) => {
        if (v !== null && v !== undefined && v > maxVal) maxVal = v;
      });
    });
    if (options.maxY) maxVal = Math.max(maxVal, options.maxY);
    if (maxVal <= 0) maxVal = 10;
    const yMax = maxVal * 1.15;

    // Legend
    let lx = pad.left;
    ctx.font = "12px sans-serif";
    seriesList.forEach((s, idx) => {
      const color = s.color || PALETTE[idx % PALETTE.length];
      ctx.fillStyle = color;
      ctx.fillRect(lx, 10, 12, 12);
      ctx.fillStyle = "#334155";
      ctx.fillText(s.name || "数值", lx + 16, 20);
      lx += ctx.measureText(s.name || "数值").width + 36;
    });

    // Grid lines & Y axis
    const ticks = 4;
    ctx.strokeStyle = "#e2e8f0";
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    for (let t = 0; t <= ticks; t++) {
      const yVal = (yMax / ticks) * t;
      const y = pad.top + plotH - (plotH * t) / ticks;
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(pad.left + plotW, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(formatNumber(yVal), pad.left - 6, y + 4);
    }

    const groupW = plotW / labels.length;
    const barGap = 4;
    const seriesCount = seriesList.length;
    const maxBarW = Math.min(34, (groupW * 0.72) / seriesCount);
    const totalGroupBarsW = seriesCount * maxBarW + (seriesCount - 1) * barGap;
    const hitAreas = [];

    labels.forEach((label, i) => {
      const groupStart = pad.left + i * groupW + (groupW - totalGroupBarsW) / 2;
      seriesList.forEach((s, sIdx) => {
        const val = s.data[i];
        if (val === null || val === undefined) return;
        const color = (s.colors && s.colors[i]) || s.color || PALETTE[sIdx % PALETTE.length];
        const barH = Math.max(2, (val / yMax) * plotH);
        const x = groupStart + sIdx * (maxBarW + barGap);
        const y = pad.top + plotH - barH;

        ctx.fillStyle = color;
        ctx.beginPath();
        const r = Math.min(4, maxBarW / 2, barH / 2);
        ctx.moveTo(x, y + r);
        ctx.arcTo(x, y, x + r, y, r);
        ctx.arcTo(x + maxBarW, y, x + maxBarW, y + r, r);
        ctx.lineTo(x + maxBarW, pad.top + plotH);
        ctx.lineTo(x, pad.top + plotH);
        ctx.closePath();
        ctx.fill();

        if (seriesCount <= 2) {
          ctx.fillStyle = "#334155";
          ctx.font = "11px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(formatNumber(val) + (options.unit || ""), x + maxBarW / 2, y - 5);
        }

        hitAreas.push({
          type: "rect",
          x,
          y,
          w: maxBarW,
          h: barH,
          text: `${label} · ${s.name}: ${formatNumber(val)}${options.unit || ""}`,
        });
      });

      // X axis label
      ctx.fillStyle = "#475569";
      ctx.font = "11.5px sans-serif";
      ctx.textAlign = "center";
      const shortLabel = String(label).length > 10 ? String(label).slice(0, 9) + "…" : String(label);
      ctx.fillText(shortLabel, pad.left + i * groupW + groupW / 2, pad.top + plotH + 18);
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  function drawLineChart(container, labels, seriesList, options = {}) {
    if (!container) return;
    const { canvas, ctx, tooltip, width, height } = setupCanvas(container);
    if (!labels || labels.length === 0) return;

    const pad = { top: 34, right: 20, bottom: 42, left: 52 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let maxVal = 0;
    seriesList.forEach((s) => {
      s.data.forEach((v) => {
        if (v !== null && v !== undefined && v > maxVal) maxVal = v;
      });
    });
    if (options.maxY) maxVal = Math.max(maxVal, options.maxY);
    if (maxVal <= 0) maxVal = 100;
    const yMax = maxVal * 1.12;

    let lx = pad.left;
    ctx.font = "12px sans-serif";
    seriesList.forEach((s, idx) => {
      const color = s.color || PALETTE[idx % PALETTE.length];
      ctx.fillStyle = color;
      ctx.fillRect(lx, 12, 14, 4);
      ctx.fillStyle = "#334155";
      ctx.fillText(s.name, lx + 18, 19);
      lx += ctx.measureText(s.name).width + 38;
    });

    ctx.strokeStyle = "#e2e8f0";
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    for (let t = 0; t <= 4; t++) {
      const y = pad.top + plotH - (plotH * t) / 4;
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(pad.left + plotW, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(formatNumber((yMax / 4) * t), pad.left - 6, y + 4);
    }

    const stepX = labels.length > 1 ? plotW / (labels.length - 1) : plotW / 2;
    const hitAreas = [];

    seriesList.forEach((s, sIdx) => {
      const color = s.color || PALETTE[sIdx % PALETTE.length];
      ctx.strokeStyle = color;
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      const pts = [];
      labels.forEach((label, i) => {
        const val = s.data[i];
        const x = labels.length > 1 ? pad.left + i * stepX : pad.left + plotW / 2;
        const y = pad.top + plotH - (val / yMax) * plotH;
        pts.push({ x, y, val, label });
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();

      pts.forEach((p) => {
        ctx.fillStyle = "#fff";
        ctx.beginPath();
        ctx.arc(p.x, p.y, 4.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.stroke();
        hitAreas.push({
          type: "circle",
          cx: p.x,
          cy: p.y,
          r: 8,
          text: `${p.label} · ${s.name}: ${formatNumber(p.val)}${options.unit || ""}`,
        });
      });
    });

    labels.forEach((label, i) => {
      const x = labels.length > 1 ? pad.left + i * stepX : pad.left + plotW / 2;
      ctx.fillStyle = "#475569";
      ctx.font = "11.5px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(label), x, pad.top + plotH + 18);
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  function drawDonutChart(container, items, options = {}) {
    if (!container) return;
    const { canvas, ctx, tooltip, width, height } = setupCanvas(container);
    const total = items.reduce((acc, it) => acc + (it.value || 0), 0);
    if (total <= 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "13px sans-serif";
      ctx.fillText("暂无分布数据", width / 2 - 40, height / 2);
      return;
    }

    const cx = Math.min(width * 0.36, 150);
    const cy = height / 2;
    const rOut = Math.min(cx - 18, height / 2 - 18);
    const rIn = rOut * 0.56;
    let start = -Math.PI / 2;
    const hitAreas = [];

    items.forEach((it, idx) => {
      const ratio = it.value / total;
      const sweep = ratio * Math.PI * 2;
      const end = start + sweep;
      const color = it.color || PALETTE[idx % PALETTE.length];

      ctx.beginPath();
      ctx.arc(cx, cy, rOut, start, end);
      ctx.arc(cx, cy, rIn, end, start, true);
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.fill();

      hitAreas.push({
        type: "donut",
        cx,
        cy,
        rIn,
        rOut,
        start,
        end,
        text: `${it.label}: ${it.value} (${(ratio * 100).toFixed(1)}%)`,
      });
      start = end;
    });

    // Center label
    ctx.fillStyle = "#1e293b";
    ctx.font = "bold 20px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(String(total), cx, cy + 4);
    ctx.fillStyle = "#64748b";
    ctx.font = "11.5px sans-serif";
    ctx.fillText(options.centerLabel || "总计", cx, cy + 20);

    // Legend on right
    const legX = cx + rOut + 26;
    let legY = Math.max(30, cy - (items.length * 26) / 2);
    ctx.textAlign = "left";
    items.forEach((it, idx) => {
      const color = it.color || PALETTE[idx % PALETTE.length];
      ctx.fillStyle = color;
      ctx.fillRect(legX, legY, 12, 12);
      ctx.fillStyle = "#334155";
      ctx.font = "12.5px sans-serif";
      const pct = ((it.value / total) * 100).toFixed(1);
      ctx.fillText(`${it.label}: ${it.value} (${pct}%)`, legX + 18, legY + 10);
      legY += 26;
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  return {
    drawBarChart,
    drawLineChart,
    drawDonutChart,
  };
})();
