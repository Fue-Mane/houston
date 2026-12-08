"""Product Analysis > Keyword Research v2 (7 Dec 2026): the lean run of the keyword research, four steps instead of
the first page's twenty-six. Data: keyword_research_v2.py (which reads the same rows as the first page).

The first Keyword Research page (views_keywords.py) is not touched and keeps working: this is a second page next to
it. A type researched on either page shows on both, because both read the same stored rows.

The page is one Streamlit custom component (st.components.v2, inline), drawn like the first page, so it follows
Houston's light or dark theme. Five tabs: Overview (every type, its products, and where its four steps stand) and one
tab per step:
  1 Where we stand       the products, the starting words, and the Search Console table with three marks
                         (close to page 1, rarely clicked, two pages on one search)
  2 What people search   one list: every search, its monthly number, its best month, its label; the season
  3 What Google shows    Google's first page search by search (kind of page that wins, small shops, reach),
                         the websites that are on most of those pages, and what people ask
  4 The map              one page per main search, with its review, a clash check and the day it must be live

A step's state is worked out from its rows (nothing yet / started / done); Claude adds one short note per step.
There are no fetch buttons: the user asks in the chat, Claude fetches with its tools, the results show here.
What the page sends back: the type picked ("kwtype"), a label the user changed ("kwlabel": saved as the user's, and
Claude never replaces it), and a product whose window to open ("kwopen").
"""
import hashlib
import json

import pandas as pd
import streamlit as st

import analysis
import keyword_research as kw
import keyword_research_v2 as kw2
import product_card
import views
import views_triage

RESULT_KINDS = ["Article or recipe", "Product", "Shop listing", "Social or video", "Our page", "Something else"]
BAND = {"8–12": "the title and the snippet usually help", "13–20": "content and links usually help",
        "21–30": "probably the wrong kind of page"}
LABEL_STEPS = ("A5", "A6", "A8", "A8R", "C2", "C7", "P4")       # the labels the user can change on this page

_HTML = """<div class="kw2"></div>"""

_CSS = r"""
.kw2 { --fg: var(--st-text-color, #fafafa); --bg: var(--st-background-color, #0e1117);
  --accent: var(--st-primary-color, #2fb36b); --line: var(--st-border-color, rgba(127,127,127,.3));
  --muted: color-mix(in srgb, var(--fg) 62%, transparent); --card: color-mix(in srgb, var(--fg) 3%, var(--bg));
  --soft: color-mix(in srgb, var(--fg) 8%, var(--bg)); --axis: color-mix(in srgb, var(--fg) 32%, var(--bg));
  --warn: #d99a3c; --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s4: #c98500; --s5: #d55181; --s0: #6b7280;
  --sx: color-mix(in srgb, var(--fg) 16%, var(--bg));
  position: relative; font-family: var(--st-font, sans-serif); color: var(--fg); font-size: 14px; line-height: 1.5; }
.kw2 [hidden] { display: none !important; }
.kw2 button, .kw2 select, .kw2 input { font: inherit; color: inherit; }
.kw2 :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px; }
.note { color: var(--muted); font-size: 13px; margin: 0 0 12px; max-width: 92ch; }
.tabs { display: flex; gap: 4px 22px; border-bottom: 1px solid var(--line); margin: 6px 0 16px; overflow-x: auto; }
.tabs button { background: none; border: 0; border-bottom: 2px solid transparent; padding: 8px 0 9px; color: var(--muted);
  font-weight: 500; white-space: nowrap; cursor: pointer; display: inline-flex; align-items: center; gap: 7px; }
.tabs button:hover { color: var(--fg); }
.tabs button[aria-selected="true"] { color: var(--accent); border-bottom-color: var(--accent); }
.typebar, .controls { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin: 0 0 14px; }
.typebar label, .controls label { font-size: 13px; color: var(--muted); }
.kw2 select, .kw2 input[type="text"] { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 8px;
  max-width: 100%; }
.kw2 option { background: var(--bg); color: var(--fg); }
.controls input { width: min(320px, 100%); }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 2px solid var(--muted); box-sizing: border-box; }
.dot.done { background: var(--accent); border-color: var(--accent); }
.dot.started { border-color: var(--warn); background: linear-gradient(90deg, var(--warn) 50%, transparent 50%); }

.block { margin: 0 0 8px; }
.bhead { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: baseline; }
.kw2 h2 { font-size: 17px; font-weight: 650; line-height: 1.3; margin: 0; padding: 0; }
.kw2 h2 .code { color: var(--accent); margin-right: 8px; }
.kw2 h3 { font-size: 14.5px; font-weight: 650; line-height: 1.3; margin: 22px 0 6px; padding: 0; }
.stat { font-size: 12px; font-weight: 650; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--line); color: var(--muted); }
.stat.done { color: var(--accent); border-color: var(--accent); }
.stat.started { color: var(--warn); border-color: var(--warn); }
.what { margin: 4px 0 6px; color: var(--muted); max-width: 92ch; }
.claude { margin: 0 0 6px; font-size: 13.5px; max-width: 92ch; }
.claude b { font-weight: 650; }
.was { margin: 0 0 4px; font-size: 12px; color: var(--muted); }
.empty { color: var(--muted); padding: 6px 0 2px; margin: 0; max-width: 92ch; }
.line { margin: 0 0 10px; max-width: 92ch; }
.after { margin-top: 8px; }

.scroller { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; background: var(--card); }
table.t { border-collapse: collapse; width: 100%; font-size: 13px; font-variant-numeric: tabular-nums; }
table.t th, table.t td { text-align: left; vertical-align: top; padding: 6px 10px; border-bottom: 1px solid var(--line); }
table.t th { color: var(--muted); font-weight: 650; font-size: 12px; background: var(--soft); white-space: nowrap; }
table.t tbody tr:last-child td { border-bottom: 0; }
table.t .n { text-align: right; white-space: nowrap; }
table.t td.wide { min-width: 220px; }
table.t td:first-child { min-width: 110px; }
table.t td.mid { min-width: 130px; }
table.t tr.sub td { background: var(--soft); color: var(--muted); }
.more { margin-top: 8px; background: transparent; border: 1px solid var(--line); border-radius: 6px; padding: 5px 10px; cursor: pointer;
  font-size: 13px; }
.more:hover { border-color: var(--accent); }
.linkish { background: none; border: 0; padding: 0; cursor: pointer; text-align: left; color: var(--fg); text-decoration: underline;
  text-decoration-color: var(--axis); text-underline-offset: 3px; }
.linkish:hover { text-decoration-color: var(--accent); }
.kind, .pill { display: inline-block; font-size: 11px; font-weight: 650; padding: 1px 7px; border-radius: 999px;
  border: 1px solid var(--line); color: var(--muted); white-space: nowrap; }
.kind { margin-right: 6px; }
.pill.good { color: var(--accent); border-color: var(--accent); }
.pill.warn { color: var(--warn); border-color: var(--warn); }
.path { color: var(--muted); overflow-wrap: anywhere; }
.flag { display: block; }
.flag + .flag { margin-top: 3px; }
.flag .path { margin-left: 6px; font-size: 12.5px; }
select.lab, input.lab { font-size: 12.5px; padding: 2px 6px; }
input.lab { width: 170px; }
select.lab.unset { color: var(--muted); }
.you { margin-left: 6px; font-size: 11px; color: var(--warn); white-space: nowrap; }

.filters { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px; }
.filters button { background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px; font-size: 12.5px;
  cursor: pointer; }
.filters button[aria-pressed="true"] { border-color: var(--accent); color: var(--accent); font-weight: 650; }

.charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; margin: 10px 0 12px; }
.chart { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; min-width: 0; }
.chart h3 { margin-top: 0; }
.hrow { display: grid; grid-template-columns: minmax(110px, 180px) minmax(0, 1fr) 64px; gap: 10px; align-items: center; padding: 5px 0;
  font-size: 13px; }
.htrack { display: block; height: 16px; border-left: 1px solid var(--axis); }
.htrack i { display: block; height: 100%; min-width: 2px; background: var(--s1); border-radius: 0 4px 4px 0; }
.hval { text-align: right; font-variant-numeric: tabular-nums; }
.cols { display: flex; gap: 6px; align-items: flex-end; border-bottom: 1px solid var(--axis); padding-top: 6px; }
.col { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 140px; }
.col i { display: block; width: min(24px, 100%); background: var(--s1); border-radius: 4px 4px 0 0; }
.colval { font-size: 12px; font-variant-numeric: tabular-nums; margin-bottom: 3px; }
.colnames { display: flex; gap: 6px; }
.colnames span { flex: 1 1 0; min-width: 0; text-align: center; font-size: 11.5px; color: var(--muted); padding-top: 4px; }
.stack { display: flex; gap: 2px; width: 150px; height: 14px; vertical-align: middle; }
.stack i { display: block; min-width: 3px; border-radius: 2px; }
.s1 { background: var(--s1); } .s2 { background: var(--s2); } .s3 { background: var(--s3); } .s4 { background: var(--s4); }
.s5 { background: var(--s5); } .s0 { background: var(--s0); } .sx { background: var(--sx); }
.key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--muted); margin: 0 0 8px; }
.key span { display: inline-flex; align-items: center; gap: 6px; }
.key i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; }
.tip { position: fixed; z-index: 1000; max-width: 300px; background: var(--bg); color: var(--fg); border: 1px solid var(--line);
  border-radius: 8px; padding: 7px 10px; font-size: 12.5px; line-height: 1.4; box-shadow: 0 6px 24px rgba(0,0,0,.3); pointer-events: none; }

.ovhead, .ovrow summary { display: grid; grid-template-columns: minmax(0, 1fr) repeat(4, 84px); gap: 10px; align-items: baseline; }
.ovhead { color: var(--muted); font-size: 12px; font-weight: 650; padding: 6px 10px; background: var(--soft);
  border: 1px solid var(--line); border-radius: 8px 8px 0 0; }
.ovhead span + span, .ovrow summary .part { text-align: center; }
.ovlist { border: 1px solid var(--line); border-top: 0; border-radius: 0 0 8px 8px; background: var(--card); }
.ovrow { padding: 5px 10px; border-bottom: 1px solid var(--line); }
.ovrow:last-child { border-bottom: 0; }
.ovrow summary { cursor: pointer; list-style: none; }
.ovrow summary::-webkit-details-marker { display: none; }
.ovrow summary .tname { font-weight: 500; }
.ovrow summary .tname::before { content: "▸"; display: inline-block; width: 16px; color: var(--muted); }
.ovrow details[open] summary .tname::before { content: "▾"; }
.ovrow summary .tcount { color: var(--muted); font-size: 12.5px; margin-left: 10px; }
.ovrow summary .part { font-size: 12px; color: var(--muted); }
.ovrow summary .part.done { color: var(--accent); font-weight: 650; }
.ovrow summary .part.started { color: var(--warn); font-weight: 650; }
.ovrow details[open] summary { margin-bottom: 8px; }
.ovrow details .scroller { margin: 0 0 6px 16px; }
.ovrow .open { margin: 0 0 8px 16px; }
.subline { margin: 2px 0; max-width: 110ch; }
.subline b { font-weight: 650; color: var(--fg); }
"""

_JS = r"""
const VIEW = new Map();
const TABS = [["ov", "Overview"], ["s1", "1 · Where we stand"], ["s2", "2 · What people search"],
              ["s3", "3 · What Google shows"], ["s4", "4 · The map"]];
const SEG = [["Article or recipe", "s1"], ["Product", "s2"], ["Shop listing", "s3"], ["Social or video", "s4"],
             ["Our page", "s5"], ["Something else", "s0"], ["Not sorted yet", "sx"]];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const STATE_WORD = { done: "Done", started: "Started", "": "—" };
const MATCH = { fits: ["good", "our kind of page"], differs: ["warn", "not our kind of page"],
                either: ["", "either kind can win"], none: ["", "not a search for us"] };
const nf = new Intl.NumberFormat("en-GB");
const n = v => (v == null ? "—" : nf.format(v));
const n1 = v => (v == null ? "—" : Number(v).toFixed(1));
const fold = s => String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

export default function (component) {
  const { data: D, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector(".kw2");
  if (!root || !D || !D.types) return;
  let view = VIEW.get(D.id);
  if (!view) {
    view = { tab: "ov", open: {}, list: {}, sub: {}, ov: {}, find: "" };
    try { view.tab = sessionStorage.getItem("kw2-tab") || "ov"; } catch (e) { /* the first tab then */ }
    if (!TABS.some(t => t[0] === view.tab)) view.tab = "ov";
    VIEW.set(D.id, view);
  }
  if (root.dataset.sig === D.sig) return;                 // this data is already drawn: keep the reader's place
  root.dataset.sig = D.sig;
  const hold = root.offsetHeight;                         // no jump of the page while the parts are redrawn
  if (hold) root.style.minHeight = hold + "px";
  const send = (name, value) => setTriggerValue(name, value);
  const setTab = k => { view.tab = k; try { sessionStorage.setItem("kw2-tab", k); } catch (e) { /* fine */ } };

  // --- small builders ---------------------------------------------------------------------------------------------
  function head(host, num) {                                 // a step's heading: number, name, what it answers, state, note
    const [name, what, was] = D.defs[num];
    const st = D.steps[num];
    const sec = el("section", "block");
    const top = el("div", "bhead");
    const h = el("h2");
    h.append(el("span", "code", String(num)), document.createTextNode(name));
    top.append(h, el("span", "stat " + st[0], st[1]));
    sec.append(top, el("p", "what", what));
    if (st[2]) {
      const p = el("p", "claude");
      p.append(el("b", null, "Claude's note: "), document.createTextNode(st[2]));
      sec.append(p);
    }
    sec.append(el("p", "was", "On the first Keyword Research page this was " + was + "."));
    host.append(sec);
    return sec;
  }
  const sub = (host, text) => host.append(el("h3", null, text));
  const after = (host, text) => host.append(el("p", "note after", text));

  function table(host, id, cols, rows, opt = {}) {
    const limit = opt.limit || 12;
    if (!rows.length) { host.append(el("p", "empty", opt.empty || "Nothing here yet.")); return; }
    const wrap = el("div", "scroller");
    const t = el("table", "t");
    const tr = el("tr");
    cols.forEach(c => { const th = el("th", c.n ? "n" : null, c.h); if (c.tip) th.title = c.tip; tr.append(th); });
    const thead = el("thead");
    thead.append(tr);
    const tb = el("tbody");
    t.append(thead, tb);
    wrap.append(t);
    host.append(wrap);
    const draw = () => {
      tb.replaceChildren();
      (view.open[id] ? rows : rows.slice(0, limit)).forEach((r, i) => {
        const row = el("tr");
        cols.forEach(c => {
          const td = el("td", c.n ? "n" : (c.cls || null));
          const v = c.w(r, i);
          if (v instanceof Node) td.append(v); else td.textContent = v == null ? "" : v;
          row.append(td);
        });
        tb.append(row);
        if (opt.row) opt.row(row, r, i, cols.length);
      });
    };
    draw();
    if (rows.length > limit) {
      const b = el("button", "more", view.open[id] ? "Show fewer" : `Show all ${n(rows.length)}`);
      b.type = "button";
      b.onclick = () => {
        view.open[id] = !view.open[id];
        b.textContent = view.open[id] ? "Show fewer" : `Show all ${n(rows.length)}`;
        draw();
      };
      host.append(b);
    }
  }

  // A label Claude chose and the user can change. ev = what to send when it changes.
  function pick(step, value, by, ev, unset) {
    const opts = (D.labels[step] || []).slice();
    if (value && !opts.includes(value)) opts.push(value);
    const s = el("select", "lab" + (value ? "" : " unset"));
    s.setAttribute("aria-label", "Label");
    if (!value) { const o = el("option", null, unset || "not sorted yet"); o.value = ""; o.selected = true; s.append(o); }
    opts.forEach(o => { const op = el("option", null, o); op.value = o; if (o === value) op.selected = true; s.append(op); });
    const w = el("span");
    const you = el("span", "you", "changed by you");
    you.hidden = by !== "user";
    s.onchange = () => {
      if (!s.value) return;
      you.hidden = false;
      s.classList.remove("unset");
      send("kwlabel", Object.assign({ step, label: s.value, at: Date.now() }, ev));
    };
    w.append(s, you);
    return w;
  }
  function typed(step, value, by, ev) {                     // a free-text label (the topic of a question)
    const i = el("input", "lab");
    i.type = "text";
    i.value = value || "";
    i.placeholder = "topic";
    i.setAttribute("aria-label", "Topic");
    const w = el("span");
    const you = el("span", "you", "changed by you");
    you.hidden = by !== "user";
    i.onchange = () => {
      you.hidden = false;
      send("kwlabel", Object.assign({ step, label: i.value.trim(), at: Date.now() }, ev));
    };
    w.append(i, you);
    return w;
  }
  const ourPage = (kind, label) => { const s = el("span"); s.append(el("span", "kind", kind), document.createTextNode(label)); return s; };
  const product = (sku, name) => {
    const x = el("button", "linkish", name);
    x.type = "button";
    x.title = "Opens the product window";
    x.onclick = () => send("kwopen", sku);
    return x;
  };
  function opener(id, closed) {                              // a link that opens the details under a row
    const x = el("button", "linkish", view.sub[id] ? "hide" : closed);
    x.type = "button";
    x.style.whiteSpace = "nowrap";
    x.onclick = () => { view.sub[id] = !view.sub[id]; root.dataset.sig = ""; draw(); };
    return x;
  }
  function under(row, span, lines) {                         // the details under a row: [bold start, text] pairs
    const tr = el("tr", "sub");
    const td = el("td");
    td.colSpan = span;
    lines.forEach(([lead, text]) => {
      if (!text) return;
      const d = el("div", "subline");
      if (lead) d.append(el("b", null, lead));
      d.append(document.createTextNode(text));
      td.append(d);
    });
    tr.append(td);
    row.after(tr);
    return td;
  }

  // --- Overview ---------------------------------------------------------------------------------------------------
  function overview(v) {
    const ctl = el("div", "controls");
    const lab = el("label", null, "Find");
    const find = el("input");
    find.type = "text";
    find.placeholder = "type, product or SKU";
    find.value = view.find;
    find.setAttribute("aria-label", "Find a type, a product or a SKU");
    ctl.append(lab, find);
    const top = el("div", "ovhead");
    const products = D.ov.reduce((a, t) => a + t.p.length, 0);
    top.append(el("span", null, `Type and its products · ${D.ov.length} types, ${n(products)} products`));
    [1, 2, 3, 4].forEach(k => { const s = el("span", null, "Step " + k); s.title = D.defs[k][0]; top.append(s); });
    const list = el("div", "ovlist");
    const rows = D.ov.map(t => {
      const row = el("div", "ovrow");
      const d = el("details");
      const sum = el("summary");
      const name = el("span");
      name.append(el("span", "tname", t.t), el("span", "tcount", `${t.p.length} product${t.p.length === 1 ? "" : "s"}`));
      sum.append(name);
      t.st.forEach(x => sum.append(el("span", "part " + x, STATE_WORD[x])));
      d.append(sum);
      const fill = () => {
        if (d.dataset.drawn) return;
        d.dataset.drawn = "1";
        const go = el("button", "linkish open", `Show ${t.t} in the four steps`);
        go.type = "button";
        go.onclick = () => { setTab("s1"); send("kwtype", t.t); if (t.t === D.type) show(); };
        d.append(go);
        table(d, "ov:" + t.t, [
          { h: "Product", cls: "wide", w: p => product(p[0], p[1]) },
          { h: "SKU", w: p => p[0] }, { h: "Sold", n: 1, w: p => n(p[2]), tip: "Units sold in the period, every channel" },
          { h: "Shown / month", n: 1, w: p => n1(p[3]), tip: "How often Google showed the page in 30 days" },
          { h: "Place", n: 1, w: p => n1(p[4]), tip: "The page's average place on Google" },
        ], t.p, { limit: 50 });
      };
      d.ontoggle = () => { view.ov[t.t] = d.open; if (d.open) fill(); };
      if (view.ov[t.t]) { d.open = true; fill(); }
      row.append(d);
      list.append(row);
      return { row, text: fold(t.t + " " + t.p.map(p => p[0] + " " + p[1]).join(" ")) };
    });
    const apply = () => { const q = fold(view.find.trim()); rows.forEach(r => { r.row.hidden = !!q && !r.text.includes(q); }); };
    find.oninput = () => { view.find = find.value; apply(); };
    apply();
    v.append(ctl, top, list);
    after(v, "Types are in the triage's order. Each step fills in by itself from what is stored: „Started” = something is " +
      "there and something is still open, „Done” = nothing is open. A click on a type shows its products; a click on a " +
      "product opens its window. Sold = units in the period, every channel. Shown / month = how often Google showed the " +
      "page in 30 days.");
  }

  // --- Step 1: where we stand --------------------------------------------------------------------------------------
  function step1(v) {
    const b = head(v, 1);
    const S = D.s1;
    sub(b, "The products of this type");
    table(b, "s1p", [
      { h: "Product, best seller first", cls: "wide", w: p => product(p[0], p[1]) },
      { h: "Sold", n: 1, w: p => n(p[2]), tip: "Units sold in the period, every channel" },
      { h: "Shown / month", n: 1, w: p => n1(p[3]), tip: "How often Google showed the page in 30 days" },
      { h: "Place", n: 1, w: p => n1(p[4]), tip: "The page's average place on Google" },
      { h: "Main search", w: p => p[5] || el("span", "pill", "none yet"), tip: "The one search the page is written for (step 4)" },
    ], S.prods, { limit: 12, empty: "This type has no live product." });

    sub(b, "The words we start from");
    table(b, "s1w", [{ h: "Starting word", w: r => r[0] }, { h: "Where it comes from", cls: "wide", w: r => r[1] }], S.words,
          { empty: "No starting words yet. Ask Claude in the chat to start this type: this step is free." });
    after(b, `Which Search Console searches count as this type: those that match ${D.rule[0]} ` +
      `(${D.rule[1] === "claude" ? "set by Claude" : "Houston's first guess, from the type's name"}).`);

    sub(b, "Where Google shows us today");
    if (S.pairs.length) {
      const c = S.counts;
      b.append(el("p", "line", `${n(S.pairs.length)} search-and-page pairs. Worth a look: ${n(c.close)} close to page 1, ` +
        `${n(c.rare)} on page 1 but rarely clicked, ${n(c.shared)} where two of our pages share the search.`));
    }
    table(b, "s1g", [
      { h: "Search", w: r => r[0] }, { h: "Our page", cls: "wide", w: r => ourPage(r[1], r[2]) },
      { h: "Shown", n: 1, w: r => n(r[3]) }, { h: "Clicks", n: 1, w: r => n(r[4]) }, { h: "Place", n: 1, w: r => n1(r[5]) },
      { h: "Worth a look", cls: "wide", w: r => {
        if (!r[6].length) return "";
        const box = el("span");
        r[6].forEach(f => { const x = el("span", "flag"); x.append(el("span", "pill warn", f[0]), el("span", "path", f[1])); box.append(x); });
        return box;
      } },
    ], S.pairs, { limit: 15, empty: `Search Console shows no search for ${D.type} at least 5 times in this period.` });
    after(b, `Read from Search Console each time the page opens (${D.period}); nothing is stored. Left out: ${n(S.left.few)} pairs ` +
      `seen fewer than 5 times (${n(S.left.shown_few)} showings in all) and ${n(S.left.ai)} AI Mode follow-up questions. ` +
      "Close to page 1 = places 8 to 30, shown 30 times or more. Rarely clicked = on page 1, shown 100 times or more, with " +
      "under half the clicks that place usually brings us. Two pages = each has at least a tenth of the showings.");
  }

  // --- Step 2: what people search ----------------------------------------------------------------------------------
  function step2(v) {
    const b = head(v, 2);
    const S = D.s2;
    if (!S.rows.length) {
      b.append(el("p", "empty", "No searches yet. Ask Claude in the chat to run step 2 for this type. It is the one paid step: " +
        "about $0.30, and Claude says the exact cost before sending anything."));
      return;
    }
    const charts = el("div", "charts");
    if (S.byLabel.length) {
      const c1 = el("div", "chart");
      c1.append(el("h3", null, "Searches a month, by label"));
      const max = Math.max(...S.byLabel.map(x => x[2]), 1);
      S.byLabel.forEach(([k, cnt, volume]) => {
        const row = el("div", "hrow");
        const tr = el("span", "htrack");
        const bar = el("i");
        bar.style.width = (volume / max * 100) + "%";
        bar.dataset.tip = `${k}: ${n(volume)} searches a month, across ${n(cnt)} different searches`;
        tr.append(bar);
        row.append(el("span", null, k), tr, el("span", "hval", n(volume)));
        c1.append(row);
      });
      charts.append(c1);
    }
    if (S.big) {
      const c2 = el("div", "chart");
      c2.append(el("h3", null, `The month each big search peaks (${S.big} searches with 50+ a month)`));
      const cols = el("div", "cols");
      const names = el("div", "colnames");
      const pmax = Math.max(...S.peaks, 1);
      S.peaks.forEach((x, i) => {
        const c = el("div", "col");
        const bar = el("i");
        bar.style.height = Math.round(x / pmax * 110) + "px";
        c.dataset.tip = `${MONTHS[i]}: ${x} search${x === 1 ? "" : "es"} peak in this month`;
        if (x) c.append(el("span", "colval", String(x)));
        c.append(bar);
        cols.append(c);
        names.append(el("span", null, MONTHS[i]));
      });
      c2.append(cols, names);
      charts.append(c2);
    }
    if (charts.children.length) b.append(charts);
    if (S.noise) b.append(el("p", "note", `Left out of the first chart, kept in the list below: ${S.noise}.`));
    if (S.season) b.append(el("p", "line", S.season));

    const counts = {};
    S.rows.forEach(r => { const k = r[6] || ""; counts[k] = (counts[k] || 0) + 1; });
    const usual = D.labels.A5 || [];
    const names = usual.filter(k => counts[k]).concat(Object.keys(counts).filter(k => k && !usual.includes(k)));
    const list = [["all", `All (${n(S.rows.length)})`]].concat(names.map(k => [k, `${k} (${n(counts[k])})`]));
    if (counts[""]) list.push(["none", `Not sorted yet (${n(counts[""])})`]);
    let cur = view.list[D.type];
    if (!list.some(x => x[0] === cur)) cur = counts.Buying ? "Buying" : "all";
    const filters = el("div", "filters");
    const holder = el("div");
    const cols = [
      { h: "Search", w: r => r[1] },
      { h: "Searches / month", n: 1, w: r => n(r[2]), tip: "How many times people make this search on Google in a month" },
      { h: "Best month", w: r => (r[3] == null ? "—" : (r[5] ? `${MONTHS[r[3]]} × ${Number(r[4]).toFixed(1)}` : (r[4] == null ? MONTHS[r[3]] : "steady"))),
        tip: "The month with the most searches, and how many times an average month it has. Steady = no month has 1.5 times an average one." },
      { h: "Label", w: r => pick("A5", r[6], r[7], { key: r[0], search: r[1] }) },
    ];
    if (S.hasGap) cols.push({ h: "Competitors on it", n: 1, w: r => (r[10] == null ? "" : n(r[10])),
                              tip: "From the gap call: how many of the competitor shops are in Google's top 20 for it" });
    cols.push({ h: "Shown", n: 1, w: r => (r[8] ? n(r[8]) : "—"), tip: "How often Google showed one of our pages for it in the period" },
              { h: "Place", n: 1, w: r => n1(r[9]) });
    const drawList = () => {
      holder.replaceChildren();
      const rows = cur === "all" ? S.rows : S.rows.filter(r => (r[6] || "") === (cur === "none" ? "" : cur));
      table(holder, "s2:" + cur, cols, rows, { limit: 15, empty: "No search with this label." });
      filters.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.k === cur)));
    };
    list.forEach(([k, text]) => {
      const f = el("button", null, text);
      f.type = "button";
      f.dataset.k = k;
      f.onclick = () => { cur = k; view.list[D.type] = k; drawList(); };
      filters.append(f);
    });
    sub(b, "Every search, most searched first");
    b.append(filters, holder);
    drawList();
    after(b, `${n(S.withVol)} of ${n(S.rows.length)} searches have a monthly number. The list holds what Claude fetched plus every ` +
      "Search Console search of this type. „Label” is Claude's sorting and you can change it; „Not sorted yet” = Claude hasn't " +
      "labelled it. Recipe = the search names a dish or a way of cooking; Question = it asks for a fact or a how-to.");
  }

  // --- Step 3: what Google shows -----------------------------------------------------------------------------------
  function step3(v) {
    const b = head(v, 3);
    const S = D.s3;
    sub(b, "Google's first page, search by search");
    if (S.checks.length) {
      const key = el("p", "key");
      SEG.forEach(([name, cls]) => { const s = el("span"); s.append(el("i", cls), document.createTextNode(name)); key.append(s); });
      b.append(key);
    }
    table(b, "s3c", [
      { h: "Search", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
      { h: "What is on the first page", w: r => {
        const vals = r[5], tot = vals.reduce((a, x) => a + x, 0);
        if (!tot) return "no results stored";
        const bar = el("span", "stack");
        bar.setAttribute("role", "img");
        bar.setAttribute("aria-label", vals.map((x, i) => (x ? `${SEG[i][0]} ${x}` : "")).filter(Boolean).join(", "));
        vals.forEach((x, i) => {
          if (!x) return;
          const s = el("i", SEG[i][1]);
          s.style.flex = x + " 1 0";
          s.dataset.tip = `${SEG[i][0]}: ${x} of ${tot} results`;
          bar.append(s);
        });
        return bar;
      } },
      { h: "Kind of page that wins", w: r => pick("A8", r[3], r[4], { key: r[0] }) },
      { h: "Small shops on it", cls: "mid", w: r => r[6] || "—",
        tip: "Shops on the first page that are not marketplaces, supermarkets, pharmacy chains, national media or the brand's own site" },
      { h: "Reach", w: r => pick("C2", r[7], r[8], { key: r[0], search: r[1] }, "not rated yet"), tip: "How hard page 1 is for us" },
      { h: "Are we on it?", cls: "mid", w: r => r[9] || "—" },
      { h: "", w: r => ((r[11].length || r[12].length) ? opener("s3:" + r[0], r[11].length ? `${r[11].length} results` : "more") : "") },
    ], S.checks, { limit: 30, empty: "No search looked at yet. Ask Claude in the chat to run step 3: Claude copies Google's first " +
      "page for the biggest searches in its own browser, free.", row: (row, r, i, span) => {
      if (!view.sub["s3:" + r[0]]) return;
      const td = under(row, span, [["Looked at: ", r[10]]].concat(r[12].map(x => [x[0] + ": ", x[1]])));
      if (r[11].length) table(td, "s3r:" + r[0], [
        { h: "Place", n: 1, w: x => n(x[2]) }, { h: "Seen on", w: x => (x[1] === "copy" ? "Claude's copy" : x[1]) },
        { h: "Website", w: x => x[3] }, { h: "Title", cls: "wide", w: x => x[4] },
        { h: "What it is", w: x => pick("A8R", x[5], x[6], { key: x[0], search: r[1], site: x[3], title: x[4] }) },
      ], r[11], { limit: 40 });
    } });
    if (S.checks.length) after(b, "Each bar is one search: the results on Google's first page, sorted by what they are. „Kind of " +
      "page that wins” and „Reach” are Claude's reading and you can change both. Reach: 3 or more small shops on the page = " +
      "Within reach, 1 or 2 = Possible, none = Hard.");

    sub(b, "Who is on those first pages most often");
    table(b, "s3s", [
      { h: "Website", w: r => r[0] }, { h: "Kind of site", w: r => r[1] || "—" },
      { h: `On how many of the ${n(S.checks.length)} first pages`, n: 1, w: r => n(r[2]) },
      { h: "Best place", n: 1, w: r => n(r[3]) }, { h: "Mostly with", w: r => r[4] || "—" },
    ], S.sites, { limit: 10, empty: "Nothing yet: this fills in from the first pages above." });

    sub(b, "What people ask");
    table(b, "s3q", [
      { h: "Question", cls: "wide", w: r => r[1] },
      { h: "Topic", w: r => typed("A6", r[2], r[3], { key: r[0], search: r[1] }) },
      { h: "Searches / month", n: 1, w: r => n(r[4]) },
      { h: "Where the answer fits", cls: "mid", w: r => r[5] || "—" },
      { h: "Where the question comes from", cls: "wide", w: r => r[6] || "—" },
    ], S.questions, { limit: 12, empty: "No questions yet." });
    if (S.questions.length) after(b, "Most searched first. Recipe ideas are not here: they have their own list below.");

    sub(b, "The recipes people look for");
    table(b, "s3x", [
      { h: "Recipe search", cls: "wide", w: r => r[0] },
      { h: "Searches / month", n: 1, w: r => n(r[1]) },
      { h: "Best month", w: r => (r[2] == null ? "—" : (r[4] ? `${MONTHS[r[2]]} × ${Number(r[3]).toFixed(1)}` : (r[3] == null ? MONTHS[r[2]] : "steady"))) },
    ], S.recipes, { limit: 12, empty: "No recipe searches yet: this fills in from the searches of step 2 that are marked Recipe." });
    if (S.recipes.length) after(b, "The searches of step 2 marked Recipe that have a monthly number, most searched first.");
  }

  // --- Step 4: the map ---------------------------------------------------------------------------------------------
  function step4(v) {
    const b = head(v, 4);
    const S = D.s4;
    if (S.rows.length) b.append(el("p", "line", `${n(S.searches)} main search${S.searches === 1 ? "" : "es"} on ${n(S.pages)} ` +
      `page${S.pages === 1 ? "" : "s"}; ${n(S.reviewed)} of ${n(S.rows.length)} rows reviewed by you. ` +
      (S.clashes ? `${n(S.clashes)} rows clash: see the orange marks.` : "No clash: every page has one main search, and no search has two pages.")));
    table(b, "s4m", [
      { h: "Main search", cls: "mid", w: r => r[2] }, { h: "Searches / month", n: 1, w: r => n(r[3]) },
      { h: "Our page for it", cls: "wide", w: r => {
        const box = el("span");
        box.append(ourPage(r[4], r[5]));
        if (r[16]) { const x = el("span", "flag"); x.append(el("span", "pill warn", r[16])); box.append(x); }
        return box;
      } },
      { h: "Google shows", cls: "mid", w: r => {
        if (!r[8]) return el("span", "pill", "not looked at");
        const box = el("span");
        box.append(document.createTextNode(r[8] + " "));
        const m = MATCH[r[9]];
        if (m) box.append(el("span", "pill " + m[0], m[1]));
        return box;
      }, tip: "The kind of page on Google's first page for the main search (step 3)" },
      { h: "Reach", w: r => (r[10] ? el("span", "pill" + (r[10] === "Within reach" ? " good" : ""), r[10]) : "—"), tip: "How hard page 1 is (step 3)" },
      { h: "Best month", w: r => (r[11] == null ? "—" : MONTHS[r[11]]) },
      { h: "Live by", w: r => {
        if (!r[12]) return "—";
        const at = r[12].indexOf(", for ");
        if (at < 0) return r[12];
        const box = el("span");
        const day = el("span", null, r[12].slice(0, at));
        day.style.whiteSpace = "nowrap";
        const what = el("span", "path", r[12].slice(at + 2));
        what.style.display = "block";
        what.style.whiteSpace = "nowrap";
        box.append(day, what);
        return box;
      }, tip: "For a seasonal search: 8 weeks before its best month starts" },
      { h: "Your review", w: r => pick(r[0], r[6], r[7], { key: r[1] }) },
      { h: "", w: r => {
        const cnt = r[13].length + r[14].length;
        if (!cnt && !r[15]) return "";
        return opener("s4:" + r[0] + r[1], cnt ? `${cnt} more searches` : "note");
      } },
    ], S.rows, { limit: 20, empty: "No map yet. Ask Claude in the chat to run step 4: Claude proposes one page per group of " +
      "searches, and you decide.", row: (row, r, i, span) => {
      if (!view.sub["s4:" + r[0] + r[1]]) return;
      const asked = r[14].map(q => (q[1] == null ? q[0] : `${q[0]} (${n(q[1])})`));
      under(row, span, [["Also fits this page: ", r[13].join(" · ")],
                        ["Questions for this page, most searched first (searches a month in brackets): ", asked.join(" · ")],
                        ["Claude's note: ", r[15]]]);
    } });
    if (S.rows.length) after(b, "Main search = the one search a page is written for. The order is the working order: pages " +
      "that sell first, then blog posts, bigger searches first. „Google shows” comes from step 3, „Live by” from the monthly " +
      "numbers of step 2. Your review is yours: Claude never changes it.");
    if (S.left.length) {
      sub(b, "Left out of the map");
      table(b, "s4x", [{ h: "Search", w: r => r[0] }, { h: "Searches / month", n: 1, w: r => n(r[1]) },
                       { h: "Why", cls: "wide", w: r => r[2] }], S.left, { limit: 10 });
    }
  }

  // --- the frame: tabs, the type picker, the five views ------------------------------------------------------------
  const views = {};
  let typebar;
  function show() {
    TABS.forEach(([k]) => { views[k].hidden = k !== view.tab; });
    root.querySelectorAll(".tabs button").forEach(t => t.setAttribute("aria-selected", String(t.dataset.k === view.tab)));
    typebar.hidden = view.tab === "ov";
  }
  function draw() {
    root.dataset.sig = D.sig;
    const top = el("p", "note", "The lean run: four steps per product type. There are no fetch buttons: you ask in the chat, " +
      `Claude fetches, and the results show here. Search Console numbers: ${D.period} (the period chosen on Product Analysis → ` +
      "Overview). The first Keyword Research page is unchanged and shows the same research in its 26 steps.");
    const tabs = el("div", "tabs");
    tabs.setAttribute("role", "tablist");
    TABS.forEach(([k, name], i) => {
      const t = el("button");
      t.type = "button";
      t.dataset.k = k;
      t.setAttribute("role", "tab");
      if (i) { const d = el("i", "dot " + D.steps[i][0]); d.title = STATE_WORD[D.steps[i][0]] === "—" ? "Nothing yet" : STATE_WORD[D.steps[i][0]]; t.append(d); }
      t.append(document.createTextNode(name));
      t.onclick = () => { setTab(k); show(); };
      tabs.append(t);
    });
    typebar = el("div", "typebar");
    const lab = el("label", null, "Type");
    const sel = el("select");
    sel.setAttribute("aria-label", "Product type");
    D.types.forEach(t => { const o = el("option", null, t); o.value = t; if (t === D.type) o.selected = true; sel.append(o); });
    sel.onchange = () => send("kwtype", sel.value);
    typebar.append(lab, sel);
    if (D.paid) typebar.append(el("span", "note", `Paid to DataForSEO for this type so far: $${Number(D.paid).toFixed(2)}`));
    const parts = [top, tabs, typebar];
    TABS.forEach(([k]) => { views[k] = el("section"); parts.push(views[k]); });
    overview(views.ov);
    step1(views.s1);
    step2(views.s2);
    step3(views.s3);
    step4(views.s4);
    const tip = el("div", "tip");
    tip.hidden = true;
    parts.push(tip);
    root.replaceChildren(...parts);
    show();
    root.onmouseover = e => {
      const t = e.target.closest ? e.target.closest("[data-tip]") : null;
      if (!t) { tip.hidden = true; return; }
      tip.textContent = t.dataset.tip;
      tip.hidden = false;
    };
    root.onmousemove = e => {
      if (tip.hidden) return;
      tip.style.left = Math.max(8, Math.min(e.clientX + 12, window.innerWidth - tip.offsetWidth - 8)) + "px";
      tip.style.top = Math.min(e.clientY + 14, window.innerHeight - tip.offsetHeight - 8) + "px";
    };
    root.onmouseleave = () => { tip.hidden = true; };
  }
  draw();
  requestAnimationFrame(() => { root.style.minHeight = ""; });
}
"""

_PAGE = st.components.v2.component("houston_keyword_research_v2", html=_HTML, css=_CSS, js=_JS)


# --- data, kept for a while ---------------------------------------------------------------------------------------
def _version():
    with views.closing_conn() as c:
        row = c.execute("SELECT MAX(pulled_at) FROM gsc_pulls").fetchone()
    return (row or [""])[0] or ""


@st.cache_data(show_spinner="Reading Search Console for this type", ttl=900, max_entries=12)
def _pairs(prop, start, end, type_, rule, version):
    return kw.gsc_pairs(prop, start, end, type_)


@st.cache_data(show_spinner=False, ttl=1800, max_entries=4)
def _curve(prop, start, end, version):
    return kw.click_curve(prop, start, end)


def _f(x, digits=1):
    """A number for the page: None for missing, rounded otherwise."""
    try:
        if x is None or pd.isna(x):
            return None
        return round(float(x), digits) if digits else int(round(float(x)))
    except (TypeError, ValueError):
        return None


# --- what the page is drawn from ------------------------------------------------------------------------------------
def _overview(d):
    started = set(kw2.started_types())
    by_type = {t: g.sort_values("sold", ascending=False) for t, g in d["products"].groupby("type")}
    out = []
    for t in d["types"]["type"]:
        g = by_type.get(t)
        st_ = kw2.states(t) if t in started else {}
        out.append({"t": t, "st": [st_.get(n, {}).get("state", "") for n in kw2.STEPS],
                    "p": [] if g is None else [[s, nm, _f(sold, 0) or 0, _f(pm) or 0.0, _f(pl)] for s, nm, sold, pm, pl in
                                               zip(g["sku"], g["name"], g["sold"], g["per_month"], g["place"])]})
    return out


def _step1(type_, pairs, curve, prods, map_rows):
    b = kw.part_b(pairs, curve)
    flags = {}
    for p in b["b3"]:
        flags.setdefault((p["key"], p["page"]), []).append(["close to page 1", BAND[p["band"]]])
    for p in b["b4"]:
        flags.setdefault((p["key"], p["page"]), []).append(
            ["rarely clicked", f"{p['clicks']} clicks; that place usually brings about {p['expected']:g}"])
    for r in b["b5"]:
        for p in r["pages"]:
            flags.setdefault((p["key"], p["page"]), []).append(["two pages, one search", f"this page has {p['share']}% of the showings"])
    mains = {a["owner"]: a["search"] for a in reversed(map_rows) if a["kind"] == "product"}
    return {
        "prods": [[r.sku, r.name, _f(r.sold, 0) or 0, _f(r.per_month) or 0.0, _f(r.place), mains.get(r.sku, "")]
                  for r in prods.itertuples(index=False)],
        "words": [[r["data"].get("word") or r["key"], str(r["data"].get("from") or "")] for r in kw.rows(type_, "A1")],
        "pairs": [[p["search"], p["kind"], p["label"], p["shown"], p["clicks"], _f(p["place"]), flags.get((p["key"], p["page"]), [])]
                  for p in b["b1"]],
        "counts": {"close": len(b["b3"]), "rare": len(b["b4"]), "shared": len(b["b5"])},
        "left": {k: b["b2"][k] for k in ("few", "shown_few", "ai")},
    }


def _step2(type_, pairs):
    slist = kw.search_list(type_, pairs)
    gap = {}
    for r in kw.rows(type_, "A3"):
        sites = r["data"].get("sites") or {}
        gap[r["key"]] = sum(1 for v in sites.values() if isinstance(v, (int, float)) and v <= 20)
    rows, by_label, with_vol, noise = [], {}, 0, {}
    whats = kw2.whats(type_)                                # „Question or recipe” shows as Question or as Recipe
    for r in slist:
        s = kw2.season(r["peak"], r["peak_ratio"])
        what, what_by = whats.get(r["key"], ("", ""))
        label = kw2.shown(r["label"], what)
        rows.append([r["key"], r["search"], r["volume"], s["month"], s["ratio"], s["seasonal"], label,
                     "user" if label in kw2.WHAT and what_by == "user" else r["label_by"],
                     r["shown"], _f(r["place"]), gap.get(r["key"])])
        if r["volume"]:
            with_vol += 1
            if label.startswith("Unrelated"):               # what a tool brought that has nothing to do with the type:
                noise[label] = noise.get(label, 0) + 1      # kept in the list, left out of the chart
                continue
            got = by_label.setdefault(label or "Not sorted yet", [0, 0])
            got[0] += 1
            got[1] += r["volume"]
    big = [r for r in rows if r[6] == "Buying" and (r[2] or 0) >= 50 and r[3] is not None] or \
          [r for r in rows if (r[2] or 0) >= 50 and r[3] is not None]
    peaks = [0] * 12
    for r in big:
        peaks[r[3]] += 1
    season = ""
    if big:
        top = max(range(12), key=lambda m: peaks[m])
        seasonal = sum(1 for r in big if r[3] == top and r[5])
        if seasonal:
            day, start, missed = kw.live_by(top + 1)
            season = (f"{peaks[top]} of the {len(big)} big searches have their best month in {kw2.MONTH_NAMES[top]}, and "
                      f"{seasonal} of them are seasonal (that month has at least 1.5 times an average month).")
            if day:
                season += (f" A change must be live by {day.day} {kw2.MONTHS[day.month - 1]} {day.year} to count for "
                           f"{kw2.MONTH_NAMES[start.month - 1]} {start.year}: 8 weeks before the month starts.")
        else:
            season = f"The big searches are steady through the year: no month has 1.5 times an average month, so any time is fine."
    return {"rows": rows, "byLabel": [[k, c, v] for k, (c, v) in sorted(by_label.items(), key=lambda kv: -kv[1][1])],
            "peaks": peaks, "big": len(big), "season": season, "hasGap": bool(gap), "withVol": with_vol,
            "noise": "; ".join(f"{k} ({c:,} searches)" for k, c in noise.items())}


def _step3(type_, searches):
    google = kw2.google_rows(type_)
    # the recipes people look for: step 2's searches marked Recipe that have a monthly number (already most searched first)
    recipes = [[r[1], r[2], r[3], r[4], r[5]] for r in searches if r[6] == "Recipe" and r[2]]
    checks = []
    for g in google:
        counts = [sum(1 for x in g["results"] if (x["label"] or "Not sorted yet") == k) for k in RESULT_KINDS + ["Not sorted yet"]]
        checks.append([g["key"], g["search"], g["volume"], g["label"], g["label_by"], counts, g["small_shops"], g["reach"],
                       g["reach_by"], g["ours"], g["checked"],
                       [[x["key"], x["on"], x["rank"], x["site"], x["title"], x["label"], x["label_by"]] for x in g["results"]],
                       g["extras"]])
    return {"checks": checks, "recipes": recipes,
            "sites": [[s["site"], s["kind"], s["searches"], s["best"], s["with"]] for s in kw2.who_wins(type_, google)[:15]],
            "questions": [[q["key"], q["question"], q["topic"], q["topic_by"], q["volume"], q["fit"], q["source"]]
                          for q in kw2.questions(type_)]}


def _step4(type_, map_rows):
    rows = [[a["step"], a["key"], a["search"], a["volume"], a["kind"], a["page"], a["review"], a["review_by"], a["google"],
             a["fit"], a["reach"], a["season"]["month"], a["season"]["live_by"], a["also"], a["questions"], a["note"], a["check"]]
            for a in map_rows]
    return {"rows": rows, "left": kw2.left_out(type_), "searches": len({kw.fold(a["search"]) for a in map_rows}),
            "pages": len({a["owner"] for a in map_rows}), "clashes": sum(1 for a in map_rows if a["check"]),
            "reviewed": sum(1 for a in map_rows if a["review"] in kw2.REVIEWED)}


def _payload(prop, d, type_, types):
    per = d["period"]
    start, end = per["start"].isoformat(), per["end"].isoformat()
    version = _version()
    pattern, rule_by = kw.rule(type_)
    pairs = _pairs(prop, start, end, type_, pattern, version)
    prods = d["products"][d["products"]["type"] == type_].sort_values("sold", ascending=False)
    map_rows = kw2.the_map(type_)
    states, notes, paid = kw2.states(type_, map_rows), kw2.notes(type_), kw2.costs(type_)
    steps = {}
    for n in kw2.STEPS:
        bits = [kw2.STATE_WORDS[states[n]["state"]]]
        if states[n]["shows"]:
            bits.append(states[n]["shows"])
        if paid[n]:
            bits.append(f"${paid[n]:.2f}")
        steps[n] = [states[n]["state"], " · ".join(bits), notes[n]["note"]]
    s2 = _step2(type_, pairs)
    labels = {s: kw.label_options(type_, s) for s in LABEL_STEPS}
    labels["A5"] = kw2.search_labels(type_)
    out = {
        "id": "kw2", "type": type_, "types": types, "period": per["label"], "ov": _overview(d),
        "defs": {n: [name, what, kw2.REPLACES[n]] for n, (name, what) in kw2.STEPS.items()}, "steps": steps,
        "labels": labels, "rule": [pattern, rule_by],
        "paid": round(sum(paid.values()), 2),
        "s1": _step1(type_, pairs, _curve(prop, start, end, version), prods, map_rows),
        "s2": s2, "s3": _step3(type_, s2["rows"]), "s4": _step4(type_, map_rows),
    }
    out["sig"] = hashlib.md5(json.dumps(out, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    return out


def _save_label(type_, ev):
    """A label the user changed on the page: saved as theirs."""
    step, key = str(ev.get("step") or ""), str(ev.get("key") or "")
    if step not in LABEL_STEPS or not key:
        return
    data = {k: str(ev[k]) for k in ("search", "site", "title") if ev.get(k)}
    label = str(ev.get("label") or "")
    if step == "A5" and label in kw2.WHAT:                  # Question or Recipe: the stored label stays the first page's
        data.update(what=label, what_by="user")
        label = kw2.QR
    kw.save_rows(type_, step, [{"key": key, "data": data, "label": label}], "user")


# --- the page ---------------------------------------------------------------------------------------------------------
def page():
    st.header("Keyword Research v2")
    views.need_cache()
    prop = analysis.default_property()
    if not prop:
        st.markdown(f"Connect {views.google_label('search_console')} first: Google → {views.google_label('search_console')}.",
                    unsafe_allow_html=True)
        return
    kw.ensure_tables()
    d = views_triage.data(prop, views_triage._settings())
    if d is None:
        st.info("Search Console holds nothing yet. Press Update on Google → Google Search Console.")
        return
    types = list(d["types"]["type"])
    if st.session_state.get("kw2_type") not in types:
        st.session_state["kw2_type"] = st.session_state.get("kw_type") if st.session_state.get("kw_type") in types else types[0]
    type_ = st.session_state["kw2_type"]
    result = _PAGE(key="kw2_page", data=_payload(prop, d, type_, types), on_kwtype_change=lambda: None,
                   on_kwlabel_change=lambda: None, on_kwopen_change=lambda: None)
    picked = getattr(result, "kwtype", None)
    if picked in types and picked != type_:
        st.session_state["kw2_type"] = picked
        st.rerun()
    ev = getattr(result, "kwlabel", None)
    if isinstance(ev, dict) and ev.get("at") != st.session_state.get("kw2_label_at"):
        st.session_state["kw2_label_at"] = ev.get("at")
        try:
            _save_label(type_, ev)
        except kw.KwError as e:
            st.error(str(e))
        else:
            st.rerun()
    sku = getattr(result, "kwopen", None)
    if sku:
        product_card.show(sku)
