"""Product Analysis > Overview: Google rank per product, two weeks at a time, as a table. Data: rank_heatmap.py.

Asked for on 29 Nov 2026, redone the same day to match the page Claude published first: a real table, not a Plotly
chart, so the product column lines up with its row, stays put while the weeks scroll, and every word can be selected.
- Rows: product (SKU and short name; a click opens the product window), its position in the last 8 weeks held, and
  the change against the same 8 weeks a year earlier (52 weeks back; ▲ = climbed). Then one square per two weeks.
- Squares: the Search Console position, green for 1, yellow around 5, bright red for 10, dark red turning black past
  10. Black: not shown in Google. Hatched: Search Console figures not held. Faded: few impressions (chosen above).
- Above it: find a product or SKU, sort, fade, and which products to list. Hovering a square gives its figures and
  the main search with its own position.
It is a Streamlit custom component (st.components.v2, inline), so it follows Houston's light or dark theme.
"""
import datetime

import streamlit as st

import product_card
import rank_heatmap as rh

RECENT = 4                 # periods in "the last 8 weeks"
YEAR = 26                  # periods in 52 weeks
MIN_CHANGE = 30            # impressions needed in both 8-week windows for a change to be shown

_HTML = """
<div class="rk">
  <div class="bar">
    <label class="f"><span>Find product or SKU</span><input id="rk-q" type="search" placeholder="e.g. cocos, 3039714"></label>
    <label class="f"><span>Sort by</span>
      <select id="rk-sort">
        <option value="imp">Most impressions</option>
        <option value="now">Best position, last 8 weeks</option>
        <option value="up">Climbed most vs a year ago</option>
        <option value="down">Dropped most vs a year ago</option>
        <option value="sku">SKU</option>
        <option value="name">Name</option>
      </select></label>
    <label class="f"><span>Fade squares with fewer than</span>
      <select id="rk-min">
        <option value="0">no fading</option>
        <option value="10">10 impressions</option>
        <option value="30">30 impressions</option>
        <option value="100">100 impressions</option>
      </select></label>
    <label class="f"><span>Products</span>
      <select id="rk-show">
        <option value="all">All live products</option>
        <option value="stock">In stock only</option>
        <option value="seen">Shown in Google, last 8 weeks</option>
      </select></label>
    <span class="count" id="rk-count"></span>
  </div>
  <div class="note" id="rk-note"></div>
  <div class="legend">
    <span class="ramp"><span class="rampbar" id="rk-ramp"></span><span class="ticks"><span>1</span><span>3</span><span>5</span><span>7</span><span>10</span><span>20</span><span>40+</span></span></span>
    <span class="sw"><i class="dead"></i>Not shown in Google</span>
    <span class="sw"><i class="nd"></i>Search Console figures not held</span>
    <span class="sw"><i class="faded"></i>Few impressions (faded)</span>
  </div>
  <div class="scroller" id="rk-scroll"><table><thead id="rk-head"></thead><tbody id="rk-body"></tbody></table></div>
  <div class="tip" id="rk-tip" hidden></div>
</div>
"""

_CSS = """
.rk { position: relative; font-family: var(--st-font, sans-serif); color: var(--st-text-color, #fafafa);
  --bg: var(--st-background-color, #0e1117); --panel: var(--st-secondary-background-color, #262730);
  --line: var(--st-border-color, rgba(127,127,127,.3));
  --muted: color-mix(in srgb, var(--st-text-color, #fafafa) 62%, transparent);
  display: grid; gap: 10px; font-size: 14px; }
.bar { display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: end; }
.f { display: grid; gap: 4px; font-size: 13px; color: var(--muted); }
.f input, .f select { font: inherit; font-size: 14px; color: var(--st-text-color, #fafafa); background: var(--panel);
  border: 1px solid var(--st-widget-border-color, var(--line)); border-radius: var(--st-base-radius, 6px);
  padding: 6px 10px; min-width: 0; }
.f input { width: 230px; }
.f input:focus-visible, .f select:focus-visible { outline: 2px solid var(--st-primary-color, #2fb36b); outline-offset: 1px; }
.count { color: var(--muted); font-size: 13px; padding-bottom: 8px; font-variant-numeric: tabular-nums; }
.note { color: var(--muted); font-size: 13px; line-height: 1.45; max-width: 110ch; }
.legend { display: flex; flex-wrap: wrap; gap: 8px 20px; align-items: center; font-size: 12px; color: var(--muted); }
.ramp { display: inline-grid; gap: 2px; }
.rampbar { display: block; width: 280px; height: 12px; border-radius: 2px; }
.ticks { display: flex; justify-content: space-between; width: 280px; font-size: 10px; font-variant-numeric: tabular-nums; }
.sw { display: inline-flex; gap: 6px; align-items: center; }
.sw i { width: 16px; height: 12px; border-radius: 2px; display: inline-block; }
i.dead { background: #050505; box-shadow: inset 0 0 0 1px rgba(127,127,127,.35); }
i.nd { background: repeating-linear-gradient(135deg, var(--panel) 0 3px, var(--line) 3px 5px); }
i.faded { background: #e81e24; opacity: .4; }
.scroller { overflow: auto; max-height: 74vh; border: 1px solid var(--line); border-radius: var(--st-base-radius, 6px);
  background: var(--bg); }
table { border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
th, td { padding: 0; box-sizing: border-box; }
thead th { position: sticky; background: var(--bg); color: var(--muted); font-weight: 600; font-size: 11px;
  white-space: nowrap; z-index: 2; }
thead tr.m th { top: 0; height: 20px; text-align: left; padding-left: 3px; color: var(--st-text-color, #fafafa);
  border-left: 1px solid var(--line); }
thead tr.d th { top: 20px; height: 18px; text-align: center; font-weight: 400; border-bottom: 1px solid var(--line); }
.c0, .c1, .c2 { position: sticky; background: var(--bg); z-index: 1; }
thead .c0, thead .c1, thead .c2 { z-index: 3; top: 0; vertical-align: bottom; padding-bottom: 4px;
  border-bottom: 1px solid var(--line); color: var(--st-text-color, #fafafa); font-size: 12px; }
.c0 { left: 0; width: 340px; min-width: 340px; max-width: 340px; text-align: left; padding: 0 8px; }
.c1 { left: 340px; width: 48px; min-width: 48px; text-align: center; }
.c2 { left: 388px; width: 62px; min-width: 62px; text-align: center; border-right: 1px solid var(--line); }
thead .c1, thead .c2 { text-align: center; white-space: normal; line-height: 1.2; }
td.c0 { height: 24px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 13px; font-weight: 400; }
td.c0 .sku { font-family: var(--st-code-font, monospace); font-size: 11.5px; color: var(--muted); display: inline-block;
  width: 74px; }
td.c0 .nm { cursor: pointer; }
td.c0 .nm:hover { color: var(--st-primary-color, #2fb36b); text-decoration: underline; }
td.c0 .oos { font-size: 10.5px; color: var(--muted); border: 1px solid var(--line); border-radius: 3px; padding: 0 3px;
  margin-left: 6px; }
td.c1 { font-size: 12px; font-weight: 600; background-clip: content-box; padding: 1px 3px; }
td.c2 { font-size: 12px; }
td.c2.up { color: var(--st-green-text-color, #3dd56d); }
td.c2.dn { color: var(--st-red-text-color, #ff6c6c); }
td.c2.na, td.c1.na { color: var(--muted); font-weight: 400; }
td.h { width: 34px; min-width: 34px; height: 24px; padding: 1px; background-clip: content-box; text-align: center;
  font-size: 10.5px; cursor: default; }
td.h.nd { background: repeating-linear-gradient(135deg, var(--panel) 0 4px, var(--line) 4px 6px); background-clip: content-box; }
td.h.dead { background-color: #050505; color: #5c5c5c; box-shadow: inset 0 0 0 1px rgba(127,127,127,.18); }
td.h.low { opacity: .4; }
tbody tr:hover td.c0, tbody tr:hover td.c2 { background-color: var(--panel); }
.tip { position: absolute; z-index: 10; pointer-events: none; background: var(--panel); color: var(--st-text-color, #fafafa);
  border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; font-size: 12.5px; line-height: 1.45;
  max-width: 380px; box-shadow: 0 6px 18px rgba(0,0,0,.25); }
.tip b { display: block; margin-bottom: 2px; }
.tip .m { color: var(--muted); }
"""

_JS = """
const VIEW = new Map();
const STOPS = [[1,[22,128,60]],[3,[110,190,70]],[5,[240,210,50]],[7,[245,150,40]],[10,[232,30,36]],
               [15,[150,18,22]],[25,[75,10,12]],[40,[22,6,6]]];
const MN = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];

function colour(p) {
  if (p <= 1) return STOPS[0][1];
  for (let i = 1; i < STOPS.length; i++) {
    if (p <= STOPS[i][0]) {
      const [a, ca] = STOPS[i - 1], [b, cb] = STOPS[i], t = (p - a) / (b - a);
      return ca.map((v, j) => Math.round(v + (cb[j] - v) * t));
    }
  }
  return STOPS[STOPS.length - 1][1];
}
const rgb = c => `rgb(${c[0]},${c[1]},${c[2]})`;
const ink = c => (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) > 150 ? "#161616" : "#f5f5f5";
const esc = s => String(s).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
const day = iso => { const [y, m, d] = iso.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d)); };
const fmt = (dt, year) => `${dt.getUTCDate()} ${MN[dt.getUTCMonth()]}` + (year ? ` ${dt.getUTCFullYear()}` : "");
const shown = p => p < 10 ? p.toFixed(1) : String(Math.round(p));
const num = n => n.toLocaleString("ro-RO");

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector(".rk");
  if (!root || !data || !data.p) return;
  let view = VIEW.get(data.id);
  if (!view) { view = { q: "", sort: "imp", min: "10", show: "all", left: null }; VIEW.set(data.id, view); }
  if (root.dataset.sig === data.sig) return;           // this data is already drawn: keep the reader's place
  root.dataset.sig = data.sig;
  const $ = id => root.querySelector("#" + id);
  const scroller = $("rk-scroll"), head = $("rk-head"), body = $("rk-body"), tip = $("rk-tip");

  // ramp in the legend: equal steps for 1, 3, 5, 7, 10, 20, 40+
  const ticks = [1, 3, 5, 7, 10, 20, 40], parts = [];
  for (let i = 0; i < ticks.length - 1; i++)
    for (let s = 0; s <= 8; s++) {
      const p = ticks[i] + (ticks[i + 1] - ticks[i]) * s / 8;
      parts.push(`${rgb(colour(p))} ${((i + s / 8) / (ticks.length - 1) * 100).toFixed(1)}%`);
    }
  $("rk-ramp").style.background = `linear-gradient(90deg, ${parts.join(",")})`;

  const cols = data.cols.map(c => {
    const a = day(c.s), b = new Date(a.getTime() + (data.step - 1) * 864e5);
    return { a, b, held: c.d, label: `${fmt(a, a.getUTCFullYear() !== b.getUTCFullYear())} – ${fmt(b, true)}` +
             (c.d > 0 && c.d < data.step ? ` (${c.d} of ${data.step} days held)` : "") };
  });

  // header: months across the top, the first day of each two weeks under them
  let m1 = `<tr class="m"><th class="c0" rowspan="2">Product · SKU</th>` +
           `<th class="c1" rowspan="2" title="Position in the last 8 weeks held, ${esc(data.nowLabel)}">Last<br>8 wk</th>` +
           `<th class="c2" rowspan="2" title="Last 8 weeks against the same 8 weeks a year earlier (${esc(data.agoLabel)}). ▲ climbed, ▼ dropped, in positions.">vs year<br>ago</th>`;
  let i = 0;
  while (i < cols.length) {
    const key = cols[i].a.getUTCFullYear() * 12 + cols[i].a.getUTCMonth();
    let n = 1;
    while (i + n < cols.length && cols[i + n].a.getUTCFullYear() * 12 + cols[i + n].a.getUTCMonth() === key) n++;
    const a = cols[i].a;
    m1 += `<th colspan="${n}">${MN[a.getUTCMonth()]}${n > 1 || a.getUTCMonth() === 0 ? " " + a.getUTCFullYear() : ""}</th>`;
    i += n;
  }
  head.innerHTML = m1 + "</tr><tr class=\\"d\\">" + cols.map(c => `<th>${c.a.getUTCDate()}</th>`).join("") + "</tr>";

  // per product: position in the last 8 weeks, a year earlier, and the change
  const agg = (cells, idx) => {
    let imp = 0, px = 0;
    for (const j of idx) { const v = cells[j]; if (v) { imp += v[0]; px += v[0] * v[2]; } }
    return { imp, pos: imp ? px / imp : null };
  };
  const P = data.p.map(([sku, short, name, stock, total, cells]) => {
    const now = agg(cells, data.now), ago = agg(cells, data.ago);
    const change = data.ago.length && now.imp >= data.minChange && ago.imp >= data.minChange ? ago.pos - now.pos : null;
    return { sku, short, name, stock, total, cells, now, ago, change };
  });

  const NOTES = {
    imp: "Most impressions first: the products Google showed most, over everything Houston holds.",
    now: `Best average position first, over the last 8 weeks held (${data.nowLabel}). Products not shown then come last.`,
    up: `Biggest climb first: the position in the last 8 weeks (${data.nowLabel}) against the same 8 weeks a year ` +
        `earlier (${data.agoLabel}), as in the „vs year ago” column. ▲ 3.0 means 3 places higher than a year ago. ` +
        `Only products with ${data.minChange}+ impressions in both; the rest come last.`,
    down: `Biggest drop first: the position in the last 8 weeks (${data.nowLabel}) against the same 8 weeks a year ` +
          `earlier (${data.agoLabel}), as in the „vs year ago” column. ▼ 3.0 means 3 places lower than a year ago. ` +
          `Only products with ${data.minChange}+ impressions in both; the rest come last.`,
    sku: "By SKU.", name: "By name, A to Z.",
  };

  function render() {
    const q = view.q.trim().toLowerCase(), min = +view.min;
    let rows = P.filter(r => (!q || r.sku.toLowerCase().includes(q) || r.name.toLowerCase().includes(q) ||
                              r.short.toLowerCase().includes(q))
                          && (view.show !== "stock" || r.stock) && (view.show !== "seen" || r.now.imp > 0));
    const last = (v, dir) => v == null ? Infinity : dir * v;
    const by = {
      imp: (a, b) => b.total - a.total || a.short.localeCompare(b.short, "ro"),
      now: (a, b) => last(a.now.pos, 1) - last(b.now.pos, 1),
      up: (a, b) => last(a.change, -1) - last(b.change, -1),
      down: (a, b) => last(a.change, 1) - last(b.change, 1),
      sku: (a, b) => a.sku.localeCompare(b.sku),
      name: (a, b) => a.short.localeCompare(b.short, "ro"),
    }[view.sort] || ((a, b) => b.total - a.total);
    rows = rows.slice().sort(by);
    $("rk-count").textContent = `${rows.length} of ${P.length} products`;
    $("rk-note").textContent = NOTES[view.sort] || "";
    const out = [];
    for (const r of rows) {
      let h = `<tr data-s="${esc(r.sku)}"><td class="c0" title="${esc(r.name)}"><span class="sku">${esc(r.sku.trim())}</span>` +
              `<span class="nm">${esc(r.short)}</span>${r.stock ? "" : '<span class="oos">out of stock</span>'}</td>`;
      if (r.now.pos == null) h += `<td class="c1 na">–</td>`;
      else { const c = colour(r.now.pos); h += `<td class="c1" style="background-color:${rgb(c)};color:${ink(c)}">${shown(r.now.pos)}</td>`; }
      if (r.change == null) h += `<td class="c2 na">–</td>`;
      else if (Math.abs(r.change) < 0.05) h += `<td class="c2">0.0</td>`;
      else h += `<td class="c2 ${r.change > 0 ? "up" : "dn"}">${r.change > 0 ? "▲" : "▼"} ${Math.abs(r.change).toFixed(1)}</td>`;
      for (let j = 0; j < cols.length; j++) {
        if (!cols[j].held) { h += `<td class="h nd" data-j="${j}"></td>`; continue; }
        const v = r.cells[j];
        if (!v) { h += `<td class="h dead" data-j="${j}">–</td>`; continue; }
        const c = colour(v[2]);
        h += `<td class="h${min && v[0] < min ? " low" : ""}" data-j="${j}" style="background-color:${rgb(c)};color:${ink(c)}">${shown(v[2])}</td>`;
      }
      out.push(h + "</tr>");
    }
    body.innerHTML = out.join("");
  }

  const bind = (id, key) => {
    const el = $(id);
    el.value = view[key];
    el.oninput = () => { view[key] = el.value; render(); };
  };
  bind("rk-q", "q"); bind("rk-sort", "sort"); bind("rk-min", "min"); bind("rk-show", "show");

  const bySku = new Map(P.map(r => [r.sku, r]));
  body.onclick = e => {
    const nm = e.target.closest(".nm");
    if (!nm) return;
    const sel = (root.getRootNode().getSelection ? root.getRootNode().getSelection() : window.getSelection());
    if (sel && String(sel).length) return;               // selecting text, not opening the product
    setTriggerValue("open", nm.closest("tr").dataset.s);
  };
  body.onmousemove = e => {
    const td = e.target.closest("td.h");
    if (!td) { tip.hidden = true; return; }
    const r = bySku.get(td.parentElement.dataset.s), j = +td.dataset.j, c = cols[j], v = r.cells[j];
    let t = `<b>${esc(r.short)}</b><div class="m">${esc(r.sku.trim())} · ${esc(c.label)}</div>`;
    if (!c.held) t += "Search Console figures not held for these dates.";
    else if (!v) t += "Not shown in Google in these two weeks.";
    else {
      t += `Position ${v[2].toFixed(1)} · ${num(v[0])} impressions · ${num(v[1])} click${v[1] === 1 ? "" : "s"}`;
      t += v.length > 3 ? `<br>Main search: „${esc(data.q[v[3]])}”, position ${v[5].toFixed(1)} (${num(v[4])} impressions)`
                        : "<br>Main search: none named by Google";
    }
    tip.innerHTML = t;
    tip.hidden = false;
    const box = root.getBoundingClientRect(), w = tip.offsetWidth, hgt = tip.offsetHeight;
    let x = e.clientX - box.left + 14, y = e.clientY - box.top + 14;
    if (x + w > box.width - 4) x = e.clientX - box.left - w - 14;
    if (e.clientY + 14 + hgt > window.innerHeight - 4) y = e.clientY - box.top - hgt - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  };
  body.onmouseleave = () => { tip.hidden = true; };
  scroller.onscroll = () => { view.left = scroller.scrollLeft; };

  render();
  requestAnimationFrame(() => { scroller.scrollLeft = view.left == null ? scroller.scrollWidth : view.left; });
}
"""

_TABLE = st.components.v2.component("houston_rank_table", html=_HTML, css=_CSS, js=_JS)


def _label(a, b):
    """'5 Oct – 26 Nov 2026', with the first year too when the two differ."""
    return f"{a.day} {a:%b}" + (f" {a.year}" if a.year != b.year else "") + f" – {b.day} {b:%b %Y}"


def payload(data, sig):
    """What the table needs, small enough to send on every run: one list per product, figures rounded."""
    periods, held = data["periods"], data["held"]
    col_of = {p: j for j, p in enumerate(periods)}
    held_cols = [j for j, p in enumerate(periods) if held.get(p)]
    now = held_cols[-RECENT:]
    ago = [j - YEAR for j in now] if now and all(j - YEAR >= 0 and held.get(periods[j - YEAR]) for j in now) else []
    step = datetime.timedelta(days=rh.STEP - 1)
    last = data["last"]
    now_label = _label(rh.period_start(periods[now[0]]), min(rh.period_start(periods[now[-1]]) + step, last)) if now \
        else ""
    ago_label = _label(rh.period_start(periods[ago[0]]), rh.period_start(periods[ago[-1]]) + step) if ago else ""
    main = {(r.sku, r.per): r for r in data["main"].itertuples(index=False)}
    queries, qlist, cells = {}, [], {}
    for r in data["cells"].itertuples(index=False):
        j = col_of.get(r.per)
        if j is None or not held.get(r.per):
            continue
        v = [int(r.impressions), int(r.clicks), round(float(r.position), 1)]
        m = main.get((r.sku, r.per))
        if m is not None:
            if m.query not in queries:
                queries[m.query] = len(qlist)
                qlist.append(m.query)
            v += [queries[m.query], int(m.impressions), round(float(m.position), 1)]
        cells.setdefault(r.sku, {})[str(j)] = v
    rows = [[p.sku, p.short, p.name, bool(p.in_stock), int(p.impressions), cells.get(p.sku, {})]
            for p in data["products"].itertuples(index=False)]
    return {"id": "pa_rank", "sig": sig, "step": rh.STEP,
            "cols": [{"s": rh.period_start(p).isoformat(), "d": int(held.get(p, 0))} for p in periods],
            "now": now, "ago": ago, "nowLabel": now_label, "agoLabel": ago_label, "minChange": MIN_CHANGE,
            "q": qlist, "p": rows}


@st.cache_data(show_spinner=False, ttl=900, max_entries=2)
def _payload(prop, version):
    data = rh.load(prop)
    if data["products"].empty:
        return None, None, "no products"
    if not data["periods"]:
        return None, None, "no figures"
    return payload(data, str(version)), data["last"], "ok"


def section(prop, version):
    st.subheader("Google rank per product")
    with st.spinner("Reading Search Console figures"):
        data, last, state = _payload(prop, version)
    if state == "no products":
        st.info("No live products in the catalogue copy. Load the catalogue first.")
        return
    if state == "no figures":
        st.info("No per-page Search Console figures yet: press Update on Google → Google Search Console.")
        return
    result = _TABLE(key="pa_rank_table", data=data, on_open_change=lambda: None)
    sku = getattr(result, "open", None)
    if sku:
        product_card.show(sku)
    st.caption(
        f"Search Console position of each live product's page, two weeks at a time (Monday to Sunday), averaged over "
        f"days and devices and weighted by impressions, to {last:%d %b %Y}, the latest day Houston holds. The page's "
        "position averages every search it showed for; the main search in the hover is the one that showed it most, "
        "with its own position (named searches only). Hatched: Search Console figures not held (before 5 Jul 2025, "
        "and 23 Jun – 8 Sep 2026). Pages are matched on each product's current address, so a product whose address "
        "changed shows black before the change. A click on a product's name opens its window.")
