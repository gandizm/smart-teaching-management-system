/**
 * Canvas 图表。按容器的实际尺寸绘制，在投影或缩放窗口时重新取样。
 */
window.SmartCharts = (function () {
  const PALETTE = ["--chart-blue", "--chart-sky", "--chart-indigo", "--chart-amber", "--chart-orange", "--chart-red"];
  const AXIS_FONT = 14;
  const VALUE_FONT = 15;
  const LEGEND_FONT = 16;
  const chartRenderers = new WeakMap();
  const resize = new ResizeObserver((entries) => {
    for (const { target } of entries) {
      if (!target.isConnected) {
        resize.unobserve(target);
        chartRenderers.delete(target);
      } else {
        redraw(target);
      }
    }
  });

  function redraw(container) {
    if (container.clientWidth && container.clientHeight) chartRenderers.get(container)?.();
  }

  // Canvas 像素不会随 CSS 自动变色。复用绘图时保存的数据，避免再次请求或重跑实验。
  window.addEventListener("themechange", () => {
    document.querySelectorAll(".chart-box").forEach(redraw);
  });

  function watchChart(container, paint) {
    if (!container) return;
    chartRenderers.set(container, paint);
    resize.observe(container);
    redraw(container);
  }

  function setupCanvas(container) {
    const canvas = document.createElement("canvas");
    const tooltip = document.createElement("div");
    tooltip.className = "chart-tooltip hidden";
    const { width, height } = container.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(width * dpr));
    canvas.height = Math.max(1, Math.round(height * dpr));
    container.replaceChildren(canvas, tooltip);

    const ctx = canvas.getContext("2d");
    // 绘图仍使用 CSS 像素。缩放按取整后的画布计算，以适应 125% 等非整数倍率。
    ctx.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    const style = getComputedStyle(container);
    const unit = parseFloat(getComputedStyle(document.documentElement).fontSize) / 16;
    const font = (size, weight = 400) => `${weight} ${size * unit}px ${style.fontFamily}`;
    // 同时支持页面主题中的 CSS 变量和调用方给出的普通色值。
    const paintColor = (choice, index = 0) => {
      const color = choice || PALETTE[index % PALETTE.length];
      return color.startsWith("--") ? style.getPropertyValue(color).trim() : color;
    };
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", container.parentElement.querySelector("h2, h3, h4")?.textContent || "统计图");
    return {
      canvas, ctx, tooltip, width, height, font, paintColor,
      ink: style.getPropertyValue("--text-muted").trim(),
      grid: style.getPropertyValue("--border").trim(),
    };
  }

  function attachTooltip(canvas, tooltip, hitAreas) {
    function showTooltip(e) {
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
        const maxLeft = Math.max(0, rect.width - tooltip.offsetWidth - 4);
        tooltip.style.left = Math.min(maxLeft, mx + 10) + "px";
        tooltip.style.top = Math.max(6, my - 30) + "px";
      } else {
        tooltip.classList.add("hidden");
      }
    }
    canvas.onpointermove = showTooltip;
    canvas.onpointerdown = showTooltip;
    canvas.onpointerleave = function (e) {
      if (e.pointerType !== "touch") tooltip.classList.add("hidden");
    };
    canvas.onpointercancel = () => tooltip.classList.add("hidden");
  }

  function describeSeries(canvas, labels, seriesList, unit) {
    const title = canvas.getAttribute("aria-label");
    const values = seriesList.map(series => {
      const entries = labels.map((label, index) => `${label} ${formatNumber(series.data[index])}${unit}`);
      return `${series.name || "数值"}，${entries.join("，")}`;
    });
    canvas.setAttribute("aria-label", [title, ...values].join("。"));
  }

  function formatNumber(val) {
    if (val === null || val === undefined || isNaN(val)) return "-";
    if (Math.abs(val) >= 10000) return (val / 1000).toFixed(1) + "k";
    if (Number.isInteger(val)) return String(val);
    return Number(val).toFixed(2).replace(/\.?0+$/, "");
  }

  function axisMaximum(seriesList, limit) {
    let largest = 0;
    for (const series of seriesList) {
      for (const value of series.data) {
        if (value > largest) largest = value;
      }
    }
    if (limit && largest <= limit) return limit;
    if (!largest) return 10;
    // 四段等距刻度，向上取整到易读的数量级。
    const interval = 10 ** Math.floor(Math.log10(largest / 4));
    return Math.ceil(largest / (4 * interval)) * 4 * interval;
  }

  function fitLabel(ctx, value, maxWidth) {
    let label = String(value);
    if (ctx.measureText(label).width <= maxWidth) return label;
    while (label && ctx.measureText(label + "…").width > maxWidth) label = label.slice(0, -1);
    return label ? label + "…" : "";
  }

  function drawBarChart(container, labels, seriesList, options = {}) {
    const { canvas, ctx, tooltip, width, height, font, paintColor, ink, grid } = setupCanvas(container);
    if (!labels || labels.length === 0) {
      ctx.fillStyle = ink;
      ctx.font = font(LEGEND_FONT);
      ctx.textAlign = "center";
      ctx.fillText("暂无图表数据", width / 2, height / 2);
      return;
    }
    describeSeries(canvas, labels, seriesList, options.unit || "");

    const pad = { top: 44, right: 18, bottom: 48, left: 58 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const yMax = axisMaximum(seriesList, options.maxY);

    // Legend
    let lx = pad.left;
    ctx.font = font(LEGEND_FONT);
    seriesList.forEach((s, idx) => {
      const color = paintColor(s.color, idx);
      ctx.fillStyle = color;
      ctx.fillRect(lx, 10, 14, 14);
      ctx.fillStyle = ink;
      ctx.fillText(s.name || "数值", lx + 19, 23);
      lx += ctx.measureText(s.name || "数值").width + 38;
    });

    // Grid lines & Y axis
    const ticks = 4;
    ctx.strokeStyle = grid;
    ctx.fillStyle = ink;
    ctx.font = font(AXIS_FONT);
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
        const color = paintColor(s.colors?.[i] || s.color, sIdx);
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
          ctx.fillStyle = ink;
          ctx.font = font(VALUE_FONT, 600);
          ctx.textAlign = "center";
          const valueText = formatNumber(val) + (options.unit || "");
          // 空间不足时，完整数值仍可在指针提示中读取。
          if (ctx.measureText(valueText).width + 4 <= groupW / seriesCount) {
            ctx.fillText(valueText, x + maxBarW / 2, y - 5);
          }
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
      ctx.fillStyle = ink;
      ctx.font = font(AXIS_FONT);
      ctx.textAlign = "center";
      const shortLabel = fitLabel(ctx, label, groupW - 5);
      ctx.fillText(shortLabel, pad.left + i * groupW + groupW / 2, pad.top + plotH + 22);
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  function drawLineChart(container, labels, seriesList, options = {}) {
    const { canvas, ctx, tooltip, width, height, font, paintColor, ink, grid } = setupCanvas(container);
    if (!labels || labels.length === 0) return;
    describeSeries(canvas, labels, seriesList, options.unit || "");

    const pad = { top: 44, right: 20, bottom: 48, left: 58 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const yMax = axisMaximum(seriesList, options.maxY);

    let lx = pad.left;
    ctx.font = font(LEGEND_FONT);
    seriesList.forEach((s, idx) => {
      const color = paintColor(s.color, idx);
      ctx.fillStyle = color;
      ctx.fillRect(lx, 12, 14, 4);
      ctx.fillStyle = ink;
      ctx.fillText(s.name, lx + 18, 22);
      lx += ctx.measureText(s.name).width + 38;
    });

    ctx.strokeStyle = grid;
    ctx.fillStyle = ink;
    ctx.font = font(AXIS_FONT);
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
      const color = paintColor(s.color, sIdx);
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
        ctx.fillStyle = paintColor("--surface");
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
      ctx.fillStyle = ink;
      ctx.font = font(AXIS_FONT);
      ctx.textAlign = "center";
      ctx.fillText(String(label), x, pad.top + plotH + 22);
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  function drawDonutChart(container, items, options = {}) {
    const { canvas, ctx, tooltip, width, height, font, paintColor, ink } = setupCanvas(container);
    const total = items.reduce((acc, it) => acc + (it.value || 0), 0);
    if (total <= 0) {
      ctx.fillStyle = ink;
      ctx.font = font(LEGEND_FONT);
      ctx.textAlign = "center";
      ctx.fillText("暂无分布数据", width / 2, height / 2);
      return;
    }
    const breakdown = items.map(item => `${item.label} ${item.value}`).join("，");
    canvas.setAttribute("aria-label", `${canvas.getAttribute("aria-label")}。${breakdown}`);

    const narrow = width < 400;
    const legendRows = narrow ? Math.ceil(items.length / 2) : items.length;
    const legendLineHeight = 28;
    const legendHeight = legendRows * legendLineHeight;
    const plotHeight = narrow ? height - legendHeight - 12 : height;
    const cx = narrow ? width / 2 : Math.min(width * 0.36, 150);
    const cy = plotHeight / 2;
    const rOut = Math.max(1, Math.min(cx - 18, cy - 12));
    const rIn = rOut * 0.56;
    let start = -Math.PI / 2;
    const hitAreas = [];

    items.forEach((it, idx) => {
      const ratio = it.value / total;
      const sweep = ratio * Math.PI * 2;
      const end = start + sweep;
      const color = paintColor(it.color, idx);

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
    ctx.fillStyle = ink;
    ctx.font = font(26, 500);
    ctx.textAlign = "center";
    ctx.fillText(String(total), cx, cy + 4);
    ctx.fillStyle = ink;
    ctx.font = font(LEGEND_FONT);
    ctx.fillText(options.centerLabel || "总计", cx, cy + 25);

    // 宽屏把图例放右侧，窄屏分两列放在圆环下方。
    ctx.textAlign = "left";
    ctx.font = font(LEGEND_FONT);
    items.forEach((it, idx) => {
      const legX = narrow ? 8 + (idx % 2) * width / 2 : cx + rOut + 22;
      const legendTop = narrow ? plotHeight : Math.max(12, cy - legendHeight / 2);
      const legendRow = narrow ? Math.floor(idx / 2) : idx;
      const legY = legendTop + legendRow * legendLineHeight;
      const labelWidth = narrow ? width / 2 - 30 : width - legX - 22;
      const color = paintColor(it.color, idx);
      ctx.fillStyle = color;
      ctx.fillRect(legX, legY, 14, 14);
      ctx.fillStyle = ink;
      const pct = ((it.value / total) * 100).toFixed(1);
      ctx.fillText(fitLabel(ctx, `${it.label} ${it.value} (${pct}%)`, labelWidth), legX + 18, legY + 11);
    });

    attachTooltip(canvas, tooltip, hitAreas);
  }

  return {
    drawBarChart: (container, ...args) => watchChart(container, () => drawBarChart(container, ...args)),
    drawLineChart: (container, ...args) => watchChart(container, () => drawLineChart(container, ...args)),
    drawDonutChart: (container, ...args) => watchChart(container, () => drawDonutChart(container, ...args)),
  };
})();
