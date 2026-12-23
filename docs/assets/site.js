/* Theme toggle, card preview, ascension chart. */
(function () {
  "use strict";

  const root = document.documentElement;
  const storageKey = (root.dataset.storageKey || "sts2-guides") + "-theme";

  function setTheme(theme) {
    const next = theme === "light" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    document.querySelectorAll("[data-theme-set]").forEach((btn) => {
      const on = btn.getAttribute("data-theme-set") === next;
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    try {
      localStorage.setItem(storageKey, next);
    } catch (_) {}
  }

  let initial = "dark";
  try {
    initial = localStorage.getItem(storageKey) || "dark";
  } catch (_) {}
  setTheme(initial);
  document.querySelectorAll("[data-theme-set]").forEach((btn) => {
    btn.addEventListener("click", () => setTheme(btn.getAttribute("data-theme-set")));
  });

  /* Card / relic preview */
  const prev = document.getElementById("prev");
  if (prev) {
    const prevImg = prev.querySelector("img");
    const prevLabel = prev.querySelector(".pl");
    const prevDesc = prev.querySelector(".pd");
    let tapOpen = false;

    function hidePrev() {
      prev.style.display = "none";
      prev.hidden = true;
      prev.classList.remove("tap-mode");
      prevImg.removeAttribute("src");
      tapOpen = false;
    }

    function showAt(src, name, desc, stats, e, tap) {
      if (!src) return;
      prev.hidden = false;
      prev.style.display = "block";
      prevImg.src = src;
      prevLabel.textContent = name + (stats ? " · " + stats : "");
      prevDesc.textContent = desc || "";
      if (tap) {
        prev.classList.add("tap-mode");
        tapOpen = true;
        return;
      }
      prev.classList.remove("tap-mode");
      const x = (e.clientX || 0) + 16;
      const y = (e.clientY || 0) + 16;
      const w = prev.offsetWidth || 220;
      const h = prev.offsetHeight || 300;
      prev.style.left = Math.min(x, window.innerWidth - w - 8) + "px";
      prev.style.top = Math.min(y, window.innerHeight - h - 8) + "px";
    }

    function wire(a) {
      const name = a.dataset.cname || "";
      const src = a.dataset.normal || "";
      const desc = a.dataset.desc || "";
      const stats = a.dataset.stats || "";
      a.addEventListener("mouseenter", (e) => {
        if (window.matchMedia("(hover: hover)").matches) showAt(src, name, desc, stats, e, false);
      });
      a.addEventListener("mousemove", (e) => {
        if (!prev.classList.contains("tap-mode") && prev.style.display === "block") {
          const x = e.clientX + 16;
          const y = e.clientY + 16;
          const w = prev.offsetWidth || 220;
          const h = prev.offsetHeight || 300;
          prev.style.left = Math.min(x, window.innerWidth - w - 8) + "px";
          prev.style.top = Math.min(y, window.innerHeight - h - 8) + "px";
        }
      });
      a.addEventListener("mouseleave", () => {
        if (!tapOpen) hidePrev();
      });
      a.addEventListener("click", (e) => {
        if (window.matchMedia("(hover: hover)").matches) return;
        if (!src) return;
        e.preventDefault();
        if (tapOpen && prevImg.getAttribute("src") === src) {
          hidePrev();
          window.open(a.href, "_blank", "noopener");
          return;
        }
        showAt(src, name, desc, stats, e, true);
      });
    }

    document.querySelectorAll("a.card-tilt, a.relic-art").forEach(wire);
    document.addEventListener("click", (e) => {
      if (
        tapOpen &&
        !prev.contains(e.target) &&
        !e.target.closest("a.card-tilt, a.relic-art")
      ) {
        hidePrev();
      }
    });
  }

  /* In-page Ascension view switcher (character pages). Separate from site nav. */
  const ascRoot = document.getElementById("ascension-strategy");
  if (ascRoot) {
    const tabs = Array.from(ascRoot.querySelectorAll("[data-ascension-view]"));
    const panels = Array.from(ascRoot.querySelectorAll("[data-ascension-panel]"));

    function selectView(id) {
      tabs.forEach((tab) => {
        const on = tab.getAttribute("data-ascension-view") === id;
        tab.setAttribute("aria-selected", on ? "true" : "false");
      });
      panels.forEach((panel) => {
        const on = panel.getAttribute("data-ascension-panel") === id;
        if (on) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "");
      });
    }

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        selectView(tab.getAttribute("data-ascension-view"));
      });
      tab.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        const idx = tabs.indexOf(tab);
        const next =
          e.key === "ArrowRight"
            ? tabs[(idx + 1) % tabs.length]
            : tabs[(idx - 1 + tabs.length) % tabs.length];
        next.focus();
        selectView(next.getAttribute("data-ascension-view"));
      });
    });
  }

  /* Ascension win-rate chart */
  const host = document.getElementById("ascension-chart");
  if (!host) return;

  let payload = null;
  try {
    payload = JSON.parse(host.getAttribute("data-chart") || "null");
  } catch (_) {
    payload = null;
  }
  if (!payload || !payload.series) return;

  const COLORS = {
    ALL: "#8a9bb0",
    IRONCLAD: "#ef6f5a",
    SILENT: "#5ecf8a",
    REGENT: "#f2b85a",
    NECROBINDER: "#b388ff",
    DEFECT: "#4fd0e0",
  };

  const series = payload.series.filter((s) => s && s.points && s.points.length);
  const W = 720;
  const H = 360;
  const ml = 48;
  const mr = 18;
  const mt = 24;
  const mb = 56;
  const iw = W - ml - mr;
  const ih = H - mt - mb;

  let minY = Infinity;
  let maxY = -Infinity;
  series.forEach((s) => {
    s.points.forEach((p) => {
      minY = Math.min(minY, p.y);
      maxY = Math.max(maxY, p.y);
    });
  });
  const pad = Math.max(2, (maxY - minY) * 0.12);
  minY = Math.max(0, minY - pad);
  maxY = maxY + pad;

  function xScale(x) {
    return ml + (x / 10) * iw;
  }
  function yScale(y) {
    return mt + ((maxY - y) / (maxY - minY || 1)) * ih;
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const wrap = document.createElement("div");
  wrap.style.position = "relative";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("class", "asc-chart-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute(
    "aria-label",
    "Character win rates across Ascensions 0 through 10"
  );

  function el(name, attrs, text) {
    const node = document.createElementNS(svgNS, name);
    Object.entries(attrs || {}).forEach(([k, v]) => node.setAttribute(k, String(v)));
    if (text != null) node.textContent = text;
    return node;
  }

  for (let i = 0; i <= 4; i++) {
    const y = mt + (ih * i) / 4;
    svg.appendChild(el("line", { x1: ml, y1: y, x2: ml + iw, y2: y, class: "grid" }));
    const val = maxY - ((maxY - minY) * i) / 4;
    svg.appendChild(
      el("text", { x: ml - 8, y: y + 3, class: "tick", "text-anchor": "end" }, val.toFixed(0) + "%")
    );
  }

  svg.appendChild(el("line", { x1: ml, y1: mt + ih, x2: ml + iw, y2: mt + ih, class: "axis" }));
  svg.appendChild(el("line", { x1: ml, y1: mt, x2: ml, y2: mt + ih, class: "axis" }));
  svg.appendChild(
    el("text", { x: ml + iw / 2, y: H - 28, class: "axis-title", "text-anchor": "middle" }, "Ascension")
  );
  svg.appendChild(
    el(
      "text",
      {
        x: 14,
        y: mt + ih / 2,
        class: "axis-title",
        "text-anchor": "middle",
        transform: `rotate(-90 14 ${mt + ih / 2})`,
      },
      "Win rate"
    )
  );

  for (let a = 0; a <= 10; a++) {
    svg.appendChild(
      el("text", { x: xScale(a), y: mt + ih + 16, class: "tick", "text-anchor": "middle" }, "A" + a)
    );
  }

  const tip = document.createElement("div");
  tip.className = "asc-tooltip";
  tip.hidden = true;

  series.forEach((s, idx) => {
    const color = COLORS[s.id] || COLORS.ALL;
    const d = s.points
      .map((p, i) => `${i ? "L" : "M"}${xScale(p.x).toFixed(1)},${yScale(p.y).toFixed(1)}`)
      .join(" ");
    svg.appendChild(el("path", { d: d, class: "series-line", stroke: color }));

    s.points.forEach((p) => {
      const c = el("circle", {
        cx: xScale(p.x),
        cy: yScale(p.y),
        r: 3.5,
        fill: color,
        tabindex: "0",
      });
      const label = `${s.label || s.id}: A${p.x} · ${p.y.toFixed(1)}% · ${Number(p.n || 0).toLocaleString()} runs`;
      c.setAttribute("aria-label", label);
      function show(evt) {
        tip.hidden = false;
        tip.textContent = label;
        const rect = wrap.getBoundingClientRect();
        tip.style.left = Math.min((evt.clientX || 0) - rect.left + 10, rect.width - 180) + "px";
        tip.style.top = Math.min((evt.clientY || 0) - rect.top + 10, rect.height - 48) + "px";
      }
      c.addEventListener("mouseenter", show);
      c.addEventListener("mousemove", show);
      c.addEventListener("mouseleave", () => {
        tip.hidden = true;
      });
      c.addEventListener("focus", (e) => show(e));
      c.addEventListener("blur", () => {
        tip.hidden = true;
      });
      svg.appendChild(c);
    });

    const lx = ml + idx * 110;
    const ly = H - 8;
    svg.appendChild(el("circle", { cx: lx, cy: ly - 3, r: 4, fill: color }));
    svg.appendChild(
      el("text", { x: lx + 8, y: ly, class: "legend-label" }, s.label || s.id)
    );
  });

  wrap.appendChild(svg);
  wrap.appendChild(tip);
  host.innerHTML = "";
  host.appendChild(wrap);
})();
