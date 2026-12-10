(function () {
  "use strict";

  var DATA = [];
  var firstKey, lastKey, startLabel, lastLabel;
  var START_CASH = 10000;
  var MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];

  var wrap = document.getElementById("chart");
  var tip = document.getElementById("tip");
  var live = document.getElementById("live");
  var subtitle = document.getElementById("subtitle");
  var asofEl = document.getElementById("asof");
  var buttons = Array.prototype.slice.call(document.querySelectorAll(".scale button"));
  var SVG_NS = "http://www.w3.org/2000/svg";

  var state = { scale: "log", idx: -1, geom: null };
  var fmtMoney = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  var fmtMult = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

  function parseCsv(text) {
    var lines = text.replace(/\r/g, "").split("\n");
    var rows = [];
    for (var i = 1; i < lines.length; i++) {
      if (!lines[i]) continue;
      var c = lines[i].split(",");
      rows.push([c[0], parseFloat(c[2]), parseFloat(c[1])]);
    }
    return rows;
  }

  function dateParts(key) {
    var p = key.split("-");
    return { y: parseInt(p[0], 10), m: parseInt(p[1], 10) };
  }
  function monthIndex(key) { var p = dateParts(key); return p.y * 12 + p.m - 1; }
  function parseDateKey(key) { return dateParts(key); }

  function compactMoney(v) {
    if (v >= 1e9) return "$" + trim(v / 1e9) + "B";
    if (v >= 1e6) return "$" + trim(v / 1e6) + "M";
    if (v >= 1e3) return "$" + trim(v / 1e3) + "k";
    return "$" + trim(v);
  }
  function trim(n) {
    return (Math.abs(n) >= 100 ? Math.round(n) : Math.round(n * 10) / 10).toString();
  }
  function shortDate(key) {
    var p = parseDateKey(key);
    return MONTHS[p.m - 1] + " " + p.y;
  }
  function el(name, attrs) {
    var node = document.createElementNS(SVG_NS, name);
    for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) node.setAttribute(k, attrs[k]);
    return node;
  }
  function logTicks(min, max) {
    var out = [], lo = Math.floor(Math.log10(min)), hi = Math.ceil(Math.log10(max));
    for (var e = lo; e <= hi; e++) {
      [1, 2, 5].forEach(function (m) {
        var v = m * Math.pow(10, e);
        if (v >= min * 0.999 && v <= max * 1.001) out.push(v);
      });
    }
    return out;
  }
  function niceTicks(min, max, target) {
    var raw = (max - min) / target;
    if (raw <= 0) return [min];
    var mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var norm = raw / mag;
    var step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10) * mag;
    var out = [];
    for (var v = Math.ceil(min / step) * step; v <= max + step * 1e-9; v += step) out.push(v);
    return out;
  }

  function draw() {
    var width = Math.max(320, wrap.clientWidth);
    var height = Math.round(Math.max(360, Math.min(560, width * 0.52)));
    var m = width < 560
      ? { top: 18, right: 16, bottom: 38, left: 58 }
      : { top: 22, right: 24, bottom: 44, left: 78 };
    var pw = width - m.left - m.right;
    var ph = height - m.top - m.bottom;

    var n = DATA.length;
    var values = new Array(n), realMin = Infinity, realMax = -Infinity;
    for (var i = 0; i < n; i++) {
      var v = DATA[i][1] * START_CASH;
      values[i] = v;
      if (v < realMin) realMin = v;
      if (v > realMax) realMax = v;
    }

    var yMin, yMax, yScale;
    if (state.scale === "log") {
      yMin = realMin * 0.6;
      yMax = realMax * 1.12;
      yScale = function (v) { return m.top + (Math.log10(yMax) - Math.log10(v)) / (Math.log10(yMax) - Math.log10(yMin)) * ph; };
    } else {
      yMin = 0;
      yMax = realMax * 1.04;
      yScale = function (v) { return m.top + (1 - (v - yMin) / (yMax - yMin)) * ph; };
    }
    var xScale = function (idx) { return m.left + (idx / (n - 1)) * pw; };

    var svg = el("svg", { viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": "S&P 500 real total return from " + startLabel + " to " + lastLabel });

    var defs = el("defs", {});
    var grad = el("linearGradient", { id: "area", x1: "0", y1: "0", x2: "0", y2: "1" });
    grad.appendChild(el("stop", { offset: "0%", "stop-color": "rgba(194,65,12,0.16)" }));
    grad.appendChild(el("stop", { offset: "100%", "stop-color": "rgba(194,65,12,0)" }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    var grid = el("g", { class: "grid" });
    var axis = el("g", { class: "axis" });

    // Horizontal grid + y labels
    var yTicks = state.scale === "log" ? logTicks(yMin, yMax) : niceTicks(yMin, yMax, width < 560 ? 5 : 6);
    yTicks.forEach(function (t) {
      var y = yScale(t);
      if (y < m.top - 0.5 || y > m.top + ph + 0.5) return;
      grid.appendChild(el("line", { x1: m.left, x2: m.left + pw, y1: y, y2: y }));
      var label = el("text", { x: m.left - 12, y: y + 4, "text-anchor": "end" });
      label.textContent = compactMoney(t);
      axis.appendChild(label);
    });

    // Vertical grid + year labels
    var firstYear = parseDateKey(firstKey).y;
    var lastYear = parseDateKey(lastKey).y;
    var stepYears = width < 560 ? 30 : width < 820 ? 20 : 10;
    var startYear = Math.ceil(firstYear / stepYears) * stepYears;
    for (var yr = startYear; yr <= lastYear; yr += stepYears) {
      var idx = (yr - firstYear) * 12;
      if (idx < 0 || idx >= n) continue;
      var x = xScale(idx);
      grid.appendChild(el("line", { x1: x, x2: x, y1: m.top, y2: m.top + ph }));
      var xt = el("text", { x: x, y: m.top + ph + 24, "text-anchor": "middle" });
      xt.textContent = yr;
      axis.appendChild(xt);
    }

    axis.appendChild(el("line", { class: "domain", x1: m.left, x2: m.left + pw, y1: m.top + ph, y2: m.top + ph }));

    // Series path and soft area fill
    var line = "", area = "";
    for (var j = 0; j < n; j++) {
      var px = xScale(j), py = yScale(values[j]);
      line += (j ? "L" : "M") + px.toFixed(2) + " " + py.toFixed(2);
      area += (j ? "L" : "M") + px.toFixed(2) + " " + py.toFixed(2);
    }
    area += "L" + xScale(n - 1).toFixed(2) + " " + (m.top + ph) + "L" + xScale(0).toFixed(2) + " " + (m.top + ph) + "Z";

    svg.appendChild(el("path", { d: area, fill: "url(#area)" }));
    if (state.scale === "log") {
      var baseY = yScale(START_CASH);
      svg.appendChild(el("line", {
        x1: m.left, x2: m.left + pw, y1: baseY, y2: baseY,
        stroke: "#c9c2b4", "stroke-width": "1", "stroke-dasharray": "2 4"
      }));
    }
    svg.appendChild(el("path", { d: line, fill: "none", stroke: "#c2410c", "stroke-width": "2", "stroke-linejoin": "round", "stroke-linecap": "round" }));

    svg.appendChild(grid);
    svg.appendChild(axis);

    // Interaction layer
    var overlay = el("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "transparent", style: "cursor: crosshair" });
    overlay.setAttribute("tabindex", "0");
    svg.appendChild(overlay);

    var guide = el("line", { class: "guide", x1: 0, x2: 0, y1: m.top, y2: m.top + ph, visibility: "hidden" });
    var dot = el("circle", { r: "4.5", fill: "#c2410c", stroke: "#fff", "stroke-width": "2", visibility: "hidden" });
    svg.appendChild(guide);
    svg.appendChild(dot);

    wrap.querySelectorAll("svg").forEach(function (node) { node.remove(); });
    wrap.insertBefore(svg, tip);

    state.geom = { m: m, pw: pw, ph: ph, xScale: xScale, yScale: yScale, n: n };

    function pick(clientX) {
      var rect = svg.getBoundingClientRect();
      var scaleX = width / rect.width;
      var local = (clientX - rect.left) * scaleX;
      var ratio = (local - m.left) / pw;
      ratio = Math.max(0, Math.min(1, ratio));
      return Math.round(ratio * (n - 1));
    }

    function show(idx, clientX, clientY) {
      state.idx = idx;
      var d = DATA[idx], real = d[1] * START_CASH, nominal = d[2] * START_CASH;
      var x = xScale(idx), y = yScale(real);
      guide.setAttribute("x1", x); guide.setAttribute("x2", x);
      guide.setAttribute("visibility", "visible");
      dot.setAttribute("cx", x); dot.setAttribute("cy", y);
      dot.setAttribute("visibility", "visible");

      tip.innerHTML =
        '<div class="d">' + shortDate(d[0]) + '</div>' +
        '<div class="row real"><span>Real value</span><span>' + fmtMoney.format(real) + '</span></div>' +
        '<div class="row"><span>Nominal value</span><span>' + fmtMoney.format(nominal) + '</span></div>' +
        '<hr>' +
        '<div class="row"><span>Real return</span><span>' + fmtMult.format(d[1]) + '&times;</span></div>';
      tip.classList.add("show");
      tip.setAttribute("aria-hidden", "false");

      var rect = svg.getBoundingClientRect();
      var wrapRect = wrap.getBoundingClientRect();
      var cssX = (rect.left - wrapRect.left) + x / width * rect.width;
      var cssY = (rect.top - wrapRect.top) + y / height * rect.height;
      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var left = cssX + 16;
      if (left + tw > rect.width - 4) left = cssX - tw - 16;
      left = Math.max(4, Math.min(left, rect.width - tw - 4));
      var top = cssY - th - 14;
      if (top < 0) top = cssY + 18;
      tip.style.left = left + "px";
      tip.style.top = top + "px";

      live.textContent = shortDate(d[0]) + ": " + fmtMoney.format(real) + " in real terms, " +
        fmtMult.format(d[1]) + " times the initial investment.";
    }

    function hide() {
      tip.classList.remove("show");
      tip.setAttribute("aria-hidden", "true");
      guide.setAttribute("visibility", "hidden");
      dot.setAttribute("visibility", "hidden");
      state.idx = -1;
    }

    overlay.addEventListener("pointermove", function (ev) { show(pick(ev.clientX), ev.clientX, ev.clientY); });
    overlay.addEventListener("pointerdown", function (ev) { show(pick(ev.clientX), ev.clientX, ev.clientY); });
    overlay.addEventListener("pointerleave", hide);
    overlay.addEventListener("blur", hide);
    overlay.addEventListener("keydown", function (ev) {
      if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight" && ev.key !== "Home" && ev.key !== "End") return;
      ev.preventDefault();
      var idx = state.idx < 0 ? n - 1 : state.idx;
      if (ev.key === "ArrowLeft") idx = Math.max(0, idx - 1);
      if (ev.key === "ArrowRight") idx = Math.min(n - 1, idx + 1);
      if (ev.key === "Home") idx = 0;
      if (ev.key === "End") idx = n - 1;
      show(idx);
    });
  }

  function start() {
    firstKey = DATA[0][0];
    lastKey = DATA[DATA.length - 1][0];
    var lastParts = dateParts(lastKey);
    lastLabel = MONTHS[lastParts.m - 1] + " " + lastParts.y;
    startLabel = MONTHS[dateParts(firstKey).m - 1] + " " + dateParts(firstKey).y;
    subtitle.textContent = "$10,000 invested in " + startLabel +
      ", dividends reinvested, in " + lastLabel + " dollars.";
    asofEl.textContent = lastLabel;

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var next = btn.getAttribute("data-scale");
        if (next === state.scale) return;
        state.scale = next;
        buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(b === btn)); });
        draw();
      });
    });

    draw();

    if ("ResizeObserver" in window) {
      var ro = new ResizeObserver(function () {
        var w = wrap.clientWidth;
        if (state.lastWidth && Math.abs(state.lastWidth - w) < 2) return;
        state.lastWidth = w;
        draw();
      });
      ro.observe(wrap);
    } else {
      window.addEventListener("resize", draw);
    }
  }

  fetch("data/sp500tr-real-monthly.csv")
    .then(function (res) {
      if (!res.ok) throw new Error(res.status);
      return res.text();
    })
    .then(function (text) {
      DATA = parseCsv(text);
      if (!DATA.length) throw new Error("empty");
      start();
    })
    .catch(function () {
      wrap.innerHTML = '<p class="notes">Data failed to load. Run <code>python3 scripts/build_data.py</code> and reload.</p>';
    });
})();