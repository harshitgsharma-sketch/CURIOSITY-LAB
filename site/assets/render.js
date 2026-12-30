// Shared site code for every Curiosity Lab page: sidebar shell, verdicts and evidence meters,
// glossary terms, freshness badges, the segment switch, and the dashboard-page template.
(function () {
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  window.esc = esc;

  // ------------------------------------------------------------ colours
  function hexToRgba(hex, a) {
    const h = hex.replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map(c => c + c).join("") : h, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  }
  function resolve(o) {
    if (typeof o === "string" && o.startsWith("--")) {
      const [tok, a] = o.split("@");
      const c = css(tok);
      return a ? hexToRgba(c, parseFloat(a)) : c;
    }
    if (Array.isArray(o)) return o.map(resolve);
    if (o && typeof o === "object") { const r = {}; for (const k in o) r[k] = resolve(o[k]); return r; }
    return o;
  }
  window.resolveColors = resolve;
  function baseLayout() {
    const grid = css("--line");
    return {
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: "-apple-system, BlinkMacSystemFont, Segoe UI, Inter, sans-serif", size: 12, color: css("--muted") },
      margin: { l: 52, r: 16, t: 8, b: 40 }, showlegend: true, barmode: "group",
      legend: { orientation: "h", y: 1.1, x: 0, font: { color: css("--ink") } },
      xaxis: { gridcolor: grid, zeroline: false, linecolor: grid, automargin: true },
      yaxis: { gridcolor: grid, zeroline: false, linecolor: grid, automargin: true },
      yaxis2: { overlaying: "y", side: "right", showgrid: false, zeroline: false, automargin: true },
      hoverlabel: { bgcolor: css("--card"), bordercolor: grid, font: { color: css("--ink") } },
    };
  }
  window.baseLayout = baseLayout;
  function merge(a, b) {
    const out = Object.assign({}, a);
    for (const k in b) out[k] = (b[k] && typeof b[k] === "object" && !Array.isArray(b[k]) && a[k]) ? merge(a[k], b[k]) : b[k];
    return out;
  }
  window.mergeLayout = merge;

  // ------------------------------------------------------------ verdicts
  const VERDICT = { "supported": "Holds up", "mixed": "Partly holds", "not supported": "Doesn't hold",
                    "descriptive": "Can't be tested", "method": "Method", "error": "Data error" };
  window.VERDICT = VERDICT;
  window.VERDICT_ORDER = ["supported", "mixed", "not supported", "descriptive"];
  const vcls = v => "v-" + String(v || "none").replace(/ /g, "-");
  window.vcls = vcls;
  window.vpill = v => `<span class="vpill ${vcls(v)}">${VERDICT[v] || esc(v)}</span>`;
  window.fmtP = p => p == null ? "–" : (p < 0.001 ? "p < 0.001" : p < 0.01 ? `p = ${p.toFixed(3)}` : `p = ${p.toFixed(2)}`);

  // Evidence meter: one visual for every kind of test. The tick marks the pass line.
  window.meter = function (m, v) {
    if (!m) return `<span class="meter ${vcls(v)}"><span class="cap">not testable</span></span>`;
    let fill = 0, tick = null, cap = "";
    if (m.kind === "strength") {
      fill = Math.min(m.value / m.bar / 2, 1); tick = 0.5;
      cap = `strength ${m.value.toFixed(2)} · bar ${m.bar.toFixed(2)}`;
    } else if (m.kind === "p") {
      const p = m.adj != null ? m.adj : m.value;
      fill = Math.min(-Math.log10(Math.max(p, 1e-4)) / 4, 1); tick = -Math.log10(0.05) / 4;
      cap = fmtP(m.value) + (m.adj != null && Math.abs(m.adj - m.value) > 1e-9 ? ` · adj ${fmtP(m.adj).replace("p ", "")}` : "");
    } else if (m.kind === "auroc") {
      fill = Math.max(0, Math.min((m.value - 0.5) / 0.5, 1)); tick = 0.4;
      cap = `AUROC ${m.value.toFixed(2)} · useful ≥ 0.70`;
    } else if (m.kind === "share") {
      fill = Math.max(0, Math.min(m.value, 1));
      cap = `${m.label || "share"} ${(m.value * 100).toFixed(0)}%` + (m.lo != null && m.hi != null ? ` (${(m.lo * 100).toFixed(0)}–${(m.hi * 100).toFixed(0)}%)` : "");
    } else if (m.kind === "corr") {
      fill = Math.max(0, Math.min(Math.abs(m.value), 1));
      cap = `correlation ${m.value.toFixed(2)}` + (m.lo != null && m.hi != null && m.lo !== m.hi ? ` (${m.lo.toFixed(2)} to ${m.hi.toFixed(2)})` : "");
    }
    return `<span class="meter ${vcls(v)}" title="${esc(cap)}"><span class="track"><span class="fill" style="width:${(fill * 100).toFixed(0)}%"></span>` +
      (tick != null ? `<span class="tick" style="left:${(tick * 100).toFixed(0)}%"></span>` : "") + `</span><span class="cap">${esc(cap)}</span></span>`;
  };

  // ------------------------------------------------------------ glossary
  const slug = t => String(t).toLowerCase().replace(/[^\p{L}\p{N}]/gu, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  window.slug = slug;
  let termRe = null, termMap = null;
  function buildTerms() {
    if (termRe || !window.GLOSSARY) return;
    termMap = new Map();
    const words = [];
    for (const g of GLOSSARY) for (const w of [g.term, ...g.aliases]) { termMap.set(w.toLowerCase(), g); words.push(w); }
    words.sort((a, b) => b.length - a.length);
    termRe = new RegExp("(?<![\\p{L}\\p{N}])(" + words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")(?![\\p{L}\\p{N}])", "giu");
  }
  const usedTerms = new Set();
  // Escape plain text and underline the first use of each glossary term on the page.
  // inLink: true when the text sits inside another link (links can't nest), so use a tooltip only.
  window.glossify = function (text, inLink) {
    buildTerms();
    const safe = esc(text);
    if (!termRe) return safe;
    return safe.replace(termRe, m => {
      const g = termMap.get(m.toLowerCase());
      if (!g || usedTerms.has(g.term)) return m;
      usedTerms.add(g.term);
      return inLink ? `<abbr class="term" title="${esc(g.def)}">${m}</abbr>`
                    : `<a class="term" href="glossary.html#${slug(g.term)}" title="${esc(g.def)}"><abbr class="term">${m}</abbr></a>`;
    });
  };

  // ------------------------------------------------------------ freshness
  const genDate = () => (window.HUB && HUB.generated ? new Date(HUB.generated.slice(0, 10) + "T00:00:00") : new Date());
  window.fmtMonth = s => s ? new Date(s.slice(0, 10) + "T00:00:00").toLocaleDateString("en-GB", { month: "short", year: "numeric" }) : "–";
  window.monthsOld = s => { const d = new Date(s.slice(0, 10) + "T00:00:00"), g = genDate(); return (g.getFullYear() - d.getFullYear()) * 12 + g.getMonth() - d.getMonth(); };
  window.isStale = s => monthsOld(s) > 15;
  function panelDataEnd(p) {
    const today = genDate().toISOString().slice(0, 10);
    let max = null;
    for (const t of p.traces || []) for (const x of t.x || []) {
      if (typeof x === "string" && /^\d{4}-\d\d-\d\d$/.test(x) && x <= today && (!max || x > max)) max = x;
    }
    return max;
  }
  window.dataBadge = end => end ? `<span class="badge ${isStale(end) ? "stale" : ""}" title="${isStale(end) ? "This data is more than 15 months old" : "Latest data point"}">` +
    `${isStale(end) ? "Old data · " : ""}Data to ${fmtMonth(end)}</span>` : "";

  // ------------------------------------------------------------ segment switch
  // A dashboard can split its panels into segments (e.g. cricket formats). The choice is remembered
  // per dashboard in localStorage (a convenience only; everything works without it).
  const skey = scope => "cl-seg-" + (scope || "site");
  window.getSegment = scope => { try { return localStorage.getItem(skey(scope)) || "all"; } catch (e) { return "all"; } };
  window.setSegment = (scope, v) => { try { localStorage.setItem(skey(scope), v); } catch (e) {} };
  window.segmentSwitch = function (el, scope, options, onChange, label) {
    let cur = getSegment(scope);
    if (cur !== "all" && !options.includes(cur)) { cur = "all"; setSegment(scope, "all"); }
    el.innerHTML = `<span class="seg" role="group" aria-label="${esc(label || "Segment")}">${[["all", "All"], ...options.map(o => [o, o])].map(([k, l]) =>
      `<button type="button" data-m="${esc(k)}" aria-pressed="${k === cur}">${esc(l)}</button>`).join("")}</span>`;
    el.querySelectorAll("button").forEach(b => b.onclick = () => {
      setSegment(scope, b.dataset.m);
      el.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b));
      onChange(b.dataset.m);
    });
  };
  window.segmentMatch = (item, sel) => sel === "all" || !item || item === sel;

  // ------------------------------------------------------------ sidebar shell
  window.shell = function (active) {
    const H = window.HUB || { projects: [], planned: [] };
    const side = document.getElementById("side");
    if (!side) return;
    const navItem = a => `<a class="nav ${vcls(a.status)}" href="${a.href}" ${a.id === active ? 'aria-current="page"' : ""} title="${esc(VERDICT[a.status] || a.status)}">
        <span><span class="n">${a.num}</span>${esc(a.title)}</span><span class="dot"></span></a>`;
    const link = (href, label, key) => `<a class="nav" href="${href}" ${key === active ? 'aria-current="page"' : ""}><span>${label}</span></a>`;
    side.innerHTML = `<a class="brand" href="index.html">Curiosity Lab</a><span class="place">Popular claims, tested. Read from Udaipur.</span>
      ${link("index.html", "Findings", "home")}
      ${link("now.html", "Udaipur today & latest readings", "now")}
      ${link("claims.html", "All claims", "claims")}
      ${link("quiz.html", "Guess first: test yourself", "quiz")}
      ${link("asked.html", "You asked, we tested", "asked")}
      ${link("hi.html", '<span lang="hi">हिंदी में पढ़ें</span>', "hi")}
      <h3>Dashboards</h3>
      ${H.projects.filter(a => a.kind !== "cross").map(navItem).join("")}
      ${H.projects.some(a => a.kind === "cross") ? `<h3>Across dashboards</h3>${H.projects.filter(a => a.kind === "cross").map(navItem).join("")}` : ""}
      ${(H.planned || []).map(p => `<span class="nav planned" title="Planned">${esc(p.title)}<span class="soon">soon</span></span>`).join("")}
      <h3>Reference</h3>
      ${link("glossary.html", "Glossary", "glossary")}
      ${link("changes.html", "What changed & data dates", "changes")}`;
    const btn = document.querySelector(".menu-btn");
    if (btn) btn.onclick = () => side.classList.toggle("open");
    side.addEventListener("click", e => { if (e.target === side) side.classList.remove("open"); });
  };

  // ------------------------------------------------------------ claims
  window.claimRow = function (c, opts = {}) {
    const meta = [opts.project === false ? null : c.project_title, c.segment].filter(Boolean).join(" · ");
    const local = (c.tags || []).some(t => t === "udaipur" || t === "rajasthan" || t === "india");
    return `<a class="claim ${vcls(c.verdict)}" href="${c.href}">
      <span class="t">${esc(c.claim)}</span>
      <span class="m">${opts.pill === false ? "" : vpill(c.verdict) + "<br>"}${meter(c.metric, c.verdict)}</span>
      <span class="s">${glossify(c.takeaway, true)} ${opts.evidence === false ? "" : `<span class="meta">${glossify(c.evidence, true)}</span>`}</span>
      <span class="meta">${local ? `<span class="local-flag">${(c.tags || []).includes("udaipur") ? "Udaipur" : (c.tags || []).includes("rajasthan") ? "Rajasthan" : "India"}</span> · ` : ""}${esc(meta)}${robustNote(c)}</span></a>` +
      (opts.more === false ? "" : `<a class="claim-more" href="claim.html?id=${encodeURIComponent(c.id)}">${c.null ? "Replay it against chance, share it" : "Details and share card"} →</a>`);
  };
  // Robustness annotation added by the multiverse page (agreement across reasonable analysis choices).
  window.robustNote = c => c.robust ? ` · <span class="rb rb-${slug(c.robust.label)}" title="${esc(`${Math.round(c.robust.agree * 100)}% of ${c.robust.n_specs} reasonable analysis versions agree`)}">${esc(c.robust.label)}</span>` : "";

  // ------------------------------------------------------------ panels
  function cell(v) {
    if (v && typeof v === "object" && "pill" in v) return `<span class="pill ${v.tone || "none"}">${esc(v.pill)}</span>`;
    if (typeof v === "number" && Number.isInteger(v) && v >= 1800 && v <= 2100) return String(v);   // years
    if (typeof v === "number") return Math.abs(v) >= 100 ? v.toLocaleString("en-GB", { maximumFractionDigits: 0 }) : (Math.round(v * 100) / 100).toString();
    return v == null ? "–" : esc(v);
  }
  function makeCard(p, num) {
    const card = document.createElement("section");
    card.className = "card" + (p.wide ? " wide" : "");
    card.id = slug(p.title);
    if (p.segment) card.dataset.segment = p.segment;
    const end = p.kind === "chart" ? panelDataEnd(p) : null;
    card.innerHTML = `<h2><span class="num">${num}</span>${esc(p.title)}<a class="anchor" href="#${card.id}" title="Link to this chart">#</a></h2>` +
      `<div>${p.segment ? `<span class="badge market">${esc(p.segment)}</span> ` : ""}${dataBadge(end)}</div>` +
      (p.help ? `<p class="help">${glossify(p.help)}</p>` : "");
    card.querySelector(".anchor").onclick = e => {
      e.preventDefault();
      const url = location.href.split("#")[0] + "#" + card.id;
      history.replaceState(null, "", url);
      try { navigator.clipboard.writeText(url); e.target.textContent = "copied"; setTimeout(() => e.target.textContent = "#", 1200); } catch (_) {}
    };
    let draw = () => {};
    if (p.kind === "chart") {
      const div = document.createElement("div");
      div.className = "chart"; div.style.height = (p.height || 320) + "px";
      card.appendChild(div);
      draw = () => {
        if (div.dataset.drawn) { Plotly.Plots.resize(div); return; }
        div.dataset.drawn = "1";
        Plotly.newPlot(div, resolve(p.traces), merge(baseLayout(), resolve(p.layout || {})), { displayModeBar: false, responsive: true });
      };
    } else if (p.kind === "table") {
      const head = p.columns.map(c => `<th>${esc(c)}</th>`).join("");
      const body = p.rows.map(r => `<tr>${r.map(v => `<td>${cell(v)}</td>`).join("")}</tr>`).join("");
      card.insertAdjacentHTML("beforeend", `<div class="tbl"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`);
    } else if (p.kind === "tiles") {
      card.insertAdjacentHTML("beforeend", `<div class="tiles">${p.items.map(t =>
        `<div class="tile"><b class="${t.tone || ""}">${esc(t.value)}</b><span>${glossify(t.label)}</span></div>`).join("")}</div>`);
    } else if (p.kind === "note") {
      card.insertAdjacentHTML("beforeend", `<div class="html">${p.html}</div>`);
    }
    return { card, draw };
  }

  // Dashboard page: story (question → finding → what it means in Udaipur) → close to home → now →
  // key evidence → supporting → method (collapsed) → sources.
  window.renderProject = function (A, root) {
    const roleOf = p => p.role || "support";
    const groups = [["local", "Close to home: Udaipur & Rajasthan"], ["now", "Where things stand now"], ["key", "The evidence that settles it"], ["support", "Supporting detail"]];
    const ordered = [...groups.map(g => g[0]), "method"].flatMap(r => A.panels.filter(p => roleOf(p) === r));
    const segs = A.segments || [...new Set(A.panels.map(p => p.segment).filter(Boolean))];
    const hasSegs = segs.length > 1;
    root.innerHTML = `
      <article class="story ${vcls(A.status)}">
        ${A.story && A.story.hook ? `<p class="hook">${glossify(A.story.hook)}</p>` : ""}
        <div class="finding">
          ${vpill(A.status)}
          <p class="take">${glossify(A.takeaway || "")}</p>
          <p class="ev">${glossify(A.evidence || "")}</p>
        </div>
        ${A.story && A.story.local ? `<div class="local-take"><h2>What it means if you live in Udaipur</h2>${A.story.local}</div>` : ""}
        <details class="more"><summary>Every claim on this page, in one list</summary><div>${A.headline || ""}</div></details>
      </article>
      ${hasSegs ? `<div class="toolbar"><label>${esc(A.segment_label || "Show")}</label><span id="mk"></span></div>` : ""}
      <details class="toc-fold" ${matchMedia("(max-width: 600px)").matches ? "" : "open"}><summary>On this page (${ordered.length})</summary>
        <nav class="toc" aria-label="On this page">${ordered.map(p => `<a href="#${slug(p.title)}">${esc(p.title)}</a>`).join("")}</nav></details>
      <div id="sections"></div>`;
    const sec = root.querySelector("#sections");
    let n = 0;
    const draws = [];
    for (const [r, label] of groups) {
      const ps = A.panels.filter(p => roleOf(p) === r);
      if (!ps.length) continue;
      sec.insertAdjacentHTML("beforeend", `<h2 class="section-title ${r === "local" ? "local" : ""}">${label}</h2>`);
      const grid = document.createElement("div"); grid.className = "grid" + (r === "local" ? " local" : ""); sec.appendChild(grid);
      for (const p of ps) { const m = makeCard(p, ++n); grid.appendChild(m.card); draws.push(m); }
    }
    const meth = A.panels.filter(p => roleOf(p) === "method");
    if (meth.length) {
      const d = document.createElement("details"); d.className = "method-group";
      d.innerHTML = `<summary>How we know: method and robustness checks (${meth.length})</summary>`;
      const grid = document.createElement("div"); grid.className = "grid"; d.appendChild(grid);
      const md = meth.map(p => { const m = makeCard(p, ++n); grid.appendChild(m.card); return m; });
      d.addEventListener("toggle", () => d.open && md.forEach(m => applySeg(m) && m.draw()));
      sec.appendChild(d);
      draws.push(...md.map(m => Object.assign(m, { lazy: d })));
    }
    function applySeg(m) {
      const sel = getSegment(A.id);
      const show = segmentMatch(m.card.dataset.segment, sel);
      m.card.style.display = show ? "" : "none";
      const tl = root.querySelector(`.toc a[href="#${m.card.id}"]`);
      if (tl) tl.style.display = show ? "" : "none";
      return show;
    }
    const redraw = () => draws.forEach(m => { if (applySeg(m) && (!m.lazy || m.lazy.open)) m.draw(); });
    if (hasSegs) segmentSwitch(root.querySelector("#mk"), A.id, segs, redraw, A.segment_label);
    redraw();
    // Open the method group and highlight if the URL points into it.
    if (location.hash) {
      const t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (t) {
        const det = t.closest("details"); if (det) det.open = true;
        if (t.style.display === "none") { setSegment(A.id, "all"); segmentSwitch(root.querySelector("#mk"), A.id, segs, redraw, A.segment_label); redraw(); }
        t.classList.add("target");
        setTimeout(() => t.scrollIntoView({ block: "start" }), 60);
      }
    }
    return redraw;
  };
})();
