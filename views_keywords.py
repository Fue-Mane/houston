"""Product Analysis > Keyword Research: the page, redrawn on 2 Dec 2026 to look like the mock the user approved.
Data, storage and fetching: keyword_research.py.

The whole page is one Streamlit custom component (st.components.v2, inline, like the triage grid and the rank table),
so it follows Houston's light or dark theme. It draws five tabs: Overview (every type with its products and four
columns A, P, B, C that fill in by themselves) and one tab per part of the keyword playbook (A searches we don't show
up for, P products, B searches we show up for, C decide). A part tab shows the part's steps as a strip with their
state, then one block per step: code and name, one plain sentence, its state, and its table or chart. Every step has
its block (since 5 Dec 2026 also C1 to C6; before, part C drew only the map and the hand-over). In part C, C1, C2 and
C6 show the rows Claude saved; C3, C4 and C5 hold no rows: they are worked out here from A8's labels, the best month
in the volumes and the products' sales.

There are no fetch buttons: the user asks in the chat, Claude fetches with its tools, the results show here.
What the page sends back: the type picked ("kwtype"), a label the user changed ("kwlabel": it is saved as the user's, and
Claude never replaces it), and a product whose window to open ("kwopen"). Tabs, filters and „Show all” live in the page
itself and survive a redraw. Search Console numbers use the period chosen on Product Analysis > Overview.
"""
import datetime
import hashlib
import json

import pandas as pd
import streamlit as st

import analysis
import keyword_research as kw
import product_card
import views
import views_triage

RESULT_KINDS = ["Article or recipe", "Product", "Shop listing", "Social or video", "Our page", "Something else"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]
WANTS = {"Product page": "product", "Category page": "category", "Article": "blog post"}   # A8's label -> our page kind

_HTML = """<div class="kw"></div>"""

_CSS = r"""
.kw { --fg: var(--st-text-color, #fafafa); --bg: var(--st-background-color, #0e1117);
  --accent: var(--st-primary-color, #2fb36b); --line: var(--st-border-color, rgba(127,127,127,.3));
  --muted: color-mix(in srgb, var(--fg) 62%, transparent); --card: color-mix(in srgb, var(--fg) 3%, var(--bg));
  --soft: color-mix(in srgb, var(--fg) 8%, var(--bg)); --axis: color-mix(in srgb, var(--fg) 32%, var(--bg));
  --warn: #d99a3c; --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s4: #c98500; --s5: #d55181; --s0: #6b7280;
  --sx: color-mix(in srgb, var(--fg) 16%, var(--bg));
  position: relative; font-family: var(--st-font, sans-serif); color: var(--fg); font-size: 14px; line-height: 1.5; }
.kw [hidden] { display: none !important; }
.kw button, .kw select, .kw input { font: inherit; color: inherit; }
.kw :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px; }
.note { color: var(--muted); font-size: 13px; margin: 0 0 12px; max-width: 92ch; }
.tabs { display: flex; gap: 4px 22px; border-bottom: 1px solid var(--line); margin: 6px 0 16px; overflow-x: auto; }
.tabs button { background: none; border: 0; border-bottom: 2px solid transparent; padding: 8px 0 9px; color: var(--muted);
  font-weight: 500; white-space: nowrap; cursor: pointer; }
.tabs button:hover { color: var(--fg); }
.tabs button[aria-selected="true"] { color: var(--accent); border-bottom-color: var(--accent); }
.typebar, .controls { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin: 0 0 14px; }
.typebar label, .controls label { font-size: 13px; color: var(--muted); }
.kw select, .kw input[type="text"] { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 8px;
  max-width: 100%; }
.kw option { background: var(--bg); color: var(--fg); }
.controls input { width: min(320px, 100%); }

.strip { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 6px; }
.chip { display: inline-flex; align-items: center; gap: 6px; background: var(--card); border: 1px solid var(--line);
  border-radius: 999px; padding: 4px 10px 4px 8px; font-size: 12.5px; cursor: pointer; }
.chip:hover { border-color: var(--accent); }
.chip b { font-weight: 650; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 2px solid var(--muted); box-sizing: border-box; }
.dot.done { background: var(--accent); border-color: var(--accent); }
.dot.shortened { border-color: var(--warn); background: linear-gradient(90deg, var(--warn) 50%, transparent 50%); }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; align-items: center; color: var(--muted); font-size: 12px; margin: 0 0 18px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }

.block { margin: 0 0 26px; scroll-margin-top: 70px; }
.bhead { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: baseline; }
.kw h2 { font-size: 17px; font-weight: 650; line-height: 1.3; margin: 0; padding: 0; }
.kw h2 .code { color: var(--accent); margin-right: 6px; }
.kw h3 { font-size: 14px; font-weight: 650; line-height: 1.3; margin: 0 0 6px; padding: 0; }
.stat { font-size: 12px; font-weight: 650; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--line); color: var(--muted); }
.stat.done { color: var(--accent); border-color: var(--accent); }
.stat.shortened { color: var(--warn); border-color: var(--warn); }
.what { margin: 4px 0 10px; color: var(--muted); max-width: 92ch; }
.claude { margin: -4px 0 10px; font-size: 13px; max-width: 92ch; }
.claude b { font-weight: 650; }
.empty { color: var(--muted); padding: 6px 0 2px; margin: 0; }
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
table.t tr.on td { background: var(--soft); }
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
select.lab, input.lab { font-size: 12.5px; padding: 2px 6px; }
input.lab { width: 170px; }
select.lab.unset { color: var(--muted); }
.you { margin-left: 6px; font-size: 11px; color: var(--warn); white-space: nowrap; }

.filters { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px; }
.filters button { background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px; font-size: 12.5px;
  cursor: pointer; }
.filters button[aria-pressed="true"] { border-color: var(--accent); color: var(--accent); font-weight: 650; }

.charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; }
.chart { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; min-width: 0; }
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
.stack { display: flex; gap: 2px; width: 170px; height: 14px; vertical-align: middle; }
.stack i { display: block; min-width: 3px; border-radius: 2px; }
.s1 { background: var(--s1); } .s2 { background: var(--s2); } .s3 { background: var(--s3); } .s4 { background: var(--s4); }
.s5 { background: var(--s5); } .s0 { background: var(--s0); } .sx { background: var(--sx); }
.key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--muted); margin: 0 0 8px; }
.key span { display: inline-flex; align-items: center; gap: 6px; }
.key i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; }
.placecell { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; }
.track { position: relative; display: inline-block; width: 120px; height: 8px; border-radius: 4px; border: 1px solid var(--line);
  background: linear-gradient(90deg, color-mix(in srgb, var(--accent) 35%, var(--card)) 0 31%, var(--soft) 31% 100%); }
.track i { position: absolute; top: 50%; width: 10px; height: 10px; border-radius: 50%; background: var(--fg);
  border: 2px solid var(--card); transform: translate(-50%, -50%); box-sizing: content-box; }
.tip { position: fixed; z-index: 1000; max-width: 300px; background: var(--bg); color: var(--fg); border: 1px solid var(--line);
  border-radius: 8px; padding: 7px 10px; font-size: 12.5px; line-height: 1.4; box-shadow: 0 6px 24px rgba(0,0,0,.3); pointer-events: none; }

.ovhead, .ovrow summary { display: grid; grid-template-columns: minmax(0, 1fr) repeat(4, 74px); gap: 10px; align-items: baseline; }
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
.ovrow summary .part { font-size: 12px; }
.ovrow summary .part.done { color: var(--accent); font-weight: 650; }
.ovrow details[open] summary { margin-bottom: 8px; }
.ovrow details .scroller { margin: 0 0 6px 16px; }
.ovrow .open { margin: 0 0 8px 16px; }

.detail { margin-top: 14px; border: 1px solid var(--line); border-radius: 8px; background: var(--card); padding: 12px 14px; }
.grid3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 16px; margin-top: 10px; }
.grid3 > div { min-width: 0; }
.kw h3 .stat { margin-left: 8px; }
.claude.tight { margin: 0 0 10px; }
.charts.one { max-width: 760px; margin-bottom: 12px; }
.grp b { font-weight: 650; }
.grp span { display: block; color: var(--muted); font-size: 12.5px; }
.subline { margin: 2px 0; max-width: 110ch; }
.subline b { font-weight: 650; color: var(--fg); }
"""

_JS = r"""
const VIEW = new Map();
const TABS = [["overview", "Overview"], ["a", "A · Searches we don't show up for"], ["p", "P · Products"],
              ["b", "B · Searches we show up for"], ["c", "C · Decide"]];
const STEPS = {
  a: [["A1", "Starting words", "The words we and our customers use for the type."],
      ["A2", "Competitors", "Which websites show up on Google for those words."],
      ["A3", "Gap", "Searches where competitors show up and we don't."],
      ["A4", "Winning pages", "Which competitor pages win those searches: a product, a category or an article."],
      ["A5", "More searches", "The other ways people type the same thing, each with a label."],
      ["A6", "Questions", "What people ask about the type. Good material for FAQs and blog posts."],
      ["A7", "Volumes", "How many people make these searches in a month, and when they peak."],
      ["A8", "Google check", "A look at Google's first page for the biggest searches, to see which kind of page wins."]],
  p: [["P1", "What it shows up for", "The searches Google already shows each product page for."],
      ["P2", "Ways to search for it", "The ways people could search for the product, with how many do."],
      ["P3", "Competitors' pages", "Competitors' pages for the same product, and what they show up for."],
      ["P4", "Main search", "The one search each product page is written for."],
      ["P5", "No clash", "Check that it isn't already the main search of the category or another page."]],
  b: [["B1", "Every search and its page", "Every search Google showed us for, and the page it showed."],
      ["B2", "Noise removed", "Searches seen fewer than 5 times and AI Mode follow-up questions are left out."],
      ["B3", "Close to page 1", "Searches where we are at places 8 to 30. The cheapest wins."],
      ["B4", "Rarely clicked", "Searches where we are on page 1 but get far fewer clicks than that place usually brings."],
      ["B5", "Two pages, one search", "Searches where Google switches between two or more of our pages."]],
  c: [["C1", "Score", "What each search is worth to us."], ["C2", "Reach", "How hard it is to get to page 1."],
      ["C3", "Kind of page", "The kind of page Google wants, from A8."], ["C4", "Seasons", "The month the search peaks."],
      ["C5", "Best sellers first", "Products that sell most come first."],
      ["C6", "Owner page", "One page meant to show up for each search."],
      ["C7", "Keyword map", "The list of main searches and their owner pages."],
      ["C8", "Hand over", "You review the map, then the copy is written."]],
};
const STATE_WORD = { done: "Done", shortened: "Shortened", "": "Not done yet" };
const SEG = [["Article or recipe", "s1"], ["Product", "s2"], ["Shop listing", "s3"], ["Social or video", "s4"],
             ["Our page", "s5"], ["Something else", "s0"], ["Not sorted yet", "sx"]];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const BAND = { "8–12": "8–12: title and snippet", "13–20": "13–20: content and links",
               "21–30": "21–30: probably the wrong kind of page" };
const nf = new Intl.NumberFormat("en-GB");
const n = v => (v == null ? "—" : nf.format(v));
const n1 = v => (v == null ? "—" : Number(v).toFixed(1));
const fold = s => String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
const noteLead = st => (st[0] !== "shortened" ? "Claude's note: " : (/^shortened/i.test(st[2]) ? "" : "Shortened: "));
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

export default function (component) {
  const { data: D, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector(".kw");
  if (!root || !D || !D.types) return;
  let view = VIEW.get(D.id);
  if (!view) {
    view = { tab: "overview", open: {}, a5: "all", sku: {}, sub: {}, ov: {}, find: "" };
    try { view.tab = sessionStorage.getItem("kw-tab") || "overview"; } catch (e) { /* the first tab then */ }
    if (!TABS.some(t => t[0] === view.tab)) view.tab = "overview";
    VIEW.set(D.id, view);
  }
  if (root.dataset.sig === D.sig) return;                 // this data is already drawn: keep the reader's place
  root.dataset.sig = D.sig;
  const hold = root.offsetHeight;                         // no jump of the page while the parts are redrawn
  if (hold) root.style.minHeight = hold + "px";
  const send = (name, value) => setTriggerValue(name, value);

  // --- small builders ---------------------------------------------------------------------------------------------
  function strip(host, part) {
    const box = el("div", "strip");
    STEPS[part].forEach(([code, name]) => {
      const st = D.steps[code] || ["", "Not done yet", ""];
      const b = el("button", "chip");
      b.type = "button";
      b.title = STATE_WORD[st[0]] || "";
      b.append(el("i", "dot " + st[0]), el("b", null, code), document.createTextNode(name));
      b.onclick = () => {
        const t = host.querySelector("[data-step='" + code + "']") || host.querySelector(".block");
        if (t) t.scrollIntoView({ behavior: "smooth", block: "start" });
      };
      box.append(b);
    });
    const lg = el("p", "legend");
    [["done", "done"], ["shortened", "shortened"], ["", "not done yet"]].forEach(([c, t]) => {
      const s = el("span");
      s.append(el("i", "dot " + c), document.createTextNode(t));
      lg.append(s);
    });
    host.append(box, lg);
  }

  function block(host, step) {
    const [code, name, what] = step;
    const st = D.steps[code] || ["", "Not done yet", ""];
    const sec = el("section", "block");
    sec.dataset.step = code;
    const head = el("div", "bhead");
    const h = el("h2");
    h.append(el("span", "code", code), document.createTextNode(name));
    head.append(h, el("span", "stat " + st[0], st[1]));
    sec.append(head, el("p", "what", what));
    if (st[2]) {
      const p = el("p", "claude");
      p.append(el("b", null, noteLead(st)), document.createTextNode(st[2]));
      sec.append(p);
    }
    host.append(sec);
    return sec;
  }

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
  function pick(step, value, by, ev) {
    const opts = (D.labels[step] || []).slice();
    if (value && !opts.includes(value)) opts.push(value);
    const s = el("select", "lab" + (value ? "" : " unset"));
    s.setAttribute("aria-label", "Label");
    if (!value) { const o = el("option", null, "not sorted yet"); o.value = ""; o.selected = true; s.append(o); }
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
  const after = (host, text) => host.append(el("p", "note after", text));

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
    const head = el("div", "ovhead");
    const products = D.ov.reduce((a, t) => a + t.p.length, 0);
    head.append(el("span", null, `Type and its products · ${D.ov.length} types, ${n(products)} products`));
    ["A", "P", "B", "C"].forEach(p => { const s = el("span", null, p); s.title = `Part ${p}: ${D.parts[p]}`; head.append(s); });
    const list = el("div", "ovlist");
    const rows = D.ov.map(t => {
      const row = el("div", "ovrow");
      const d = el("details");
      const sum = el("summary");
      const name = el("span");
      name.append(el("span", "tname", t.t), el("span", "tcount", `${t.p.length} product${t.p.length === 1 ? "" : "s"}`));
      sum.append(name);
      t.parts.forEach(x => sum.append(el("span", "part" + (x === "Done" ? " done" : ""), x || "—")));
      d.append(sum);
      const fill = () => {
        if (d.dataset.drawn) return;
        d.dataset.drawn = "1";
        const go = el("button", "linkish open", `Show ${t.t} in the tabs A, P, B, C`);
        go.type = "button";
        go.onclick = () => { view.tab = "a"; try { sessionStorage.setItem("kw-tab", "a"); } catch (e) { /* fine */ } send("kwtype", t.t); if (t.t === D.type) show(); };
        d.append(go);
        table(d, "ov:" + t.t, [
          { h: "Product", cls: "wide", w: p => { const x = el("button", "linkish", p[1]); x.type = "button"; x.title = "Opens the product window"; x.onclick = () => send("kwopen", p[0]); return x; } },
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
    v.append(ctl, head, list);
    after(v, "Types are in the triage's order. A, P, B and C fill in by themselves: „Done” when every step of the part is done, " +
      "otherwise how many are. A click on a type shows its products; a click on a product opens its window. Sold = units in the " +
      "period, every channel. Shown / month = how often Google showed the page in 30 days. Place = the page's average place on Google.");
  }

  // --- Part A -------------------------------------------------------------------------------------------------------
  function partA(v) {
    strip(v, "a");
    const S = STEPS.a;
    let b = block(v, S[0]);
    table(b, "a1", [{ h: "Starting word", w: r => r[0] }, { h: "Where it comes from", w: r => r[1] }], D.a1,
          { empty: "No starting words yet." });
    after(b, `Which Search Console searches count as this type: those that match ${D.rule[0]} ` +
      `(${D.rule[1] === "claude" ? "set by Claude" : "Houston's first guess, from the type's name"}).`);

    b = block(v, S[1]);
    table(b, "a2", [{ h: "Website", w: r => r[1] }, { h: "Kind", w: r => pick("A2", r[2], r[3], { key: r[0] }) },
                    { h: "Searches it shows up for", n: 1, w: r => n(r[4]), tip: "Out of the searches Claude sent" },
                    { h: "Typical place", n: 1, w: r => n(r[5]) }], D.a2, { empty: "Not fetched yet." });
    if (D.a2.length) after(b, "„Kind” is Claude's label; you can change it.");

    b = block(v, S[2]);
    table(b, "a3", [{ h: "Search", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
                    { h: "Competitors in the top 20", n: 1, w: r => n(r[3]) }, { h: "Best competitor", w: r => r[4] },
                    { h: "Label", w: r => pick("A3", r[5], r[6], { key: r[0] }) }], D.a3, { empty: "Not fetched yet." });

    b = block(v, S[3]);
    table(b, "a4", [{ h: "Search", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
                    { h: "Competitor page", cls: "wide", w: r => { const s = el("span"); s.append(document.createTextNode(r[3] + " "), el("span", "path", r[4])); return s; } },
                    { h: "Kind of page", w: r => pick("A4", r[5], r[6], { key: r[0] }) },
                    { h: "Place", n: 1, w: r => n(r[7]) }], D.a4, { empty: "Not fetched yet." });

    b = block(v, S[4]);
    if (D.a5.length) {
      const counts = {};
      D.a5.forEach(r => { const k = r[3] || ""; counts[k] = (counts[k] || 0) + 1; });
      const names = (D.labels.A5 || []).filter(k => counts[k]).concat(Object.keys(counts).filter(k => k && !(D.labels.A5 || []).includes(k)));
      const filters = el("div", "filters");
      const holder = el("div");
      const drawA5 = () => {
        holder.replaceChildren();
        const rows = view.a5 === "all" ? D.a5 : D.a5.filter(r => (r[3] || "") === (view.a5 === "none" ? "" : view.a5));
        table(holder, "a5:" + view.a5, [
          { h: "Search", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]), tip: "How many times people make this search on Google in a month" },
          { h: "Label", w: r => pick("A5", r[3], r[4], { key: r[0], search: r[1] }) },
          { h: "Shown", n: 1, w: r => (r[5] ? n(r[5]) : "—"), tip: "How often Google showed one of our pages for it in the period" },
          { h: "Place", n: 1, w: r => n1(r[6]) }], rows, { limit: 15, empty: "No search with this label." });
        filters.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.k === view.a5)));
      };
      const list = [["all", `All (${n(D.a5.length)})`]].concat(names.map(k => [k, `${k} (${n(counts[k])})`]));
      if (counts[""]) list.push(["none", `Not sorted yet (${n(counts[""])})`]);
      if (!list.some(x => x[0] === view.a5)) view.a5 = "all";
      list.forEach(([k, text]) => {
        const f = el("button", null, text);
        f.type = "button";
        f.dataset.k = k;
        f.onclick = () => { view.a5 = k; drawA5(); };
        filters.append(f);
      });
      b.append(filters, holder);
      drawA5();
      after(b, "The fetched lists plus every Search Console search of this type. „Not sorted yet” means Claude hasn't labelled it.");
    } else b.append(el("p", "empty", "No searches yet."));

    b = block(v, S[5]);
    table(b, "a6", [{ h: "Search", w: r => r[1] }, { h: "Topic", w: r => typed("A6", r[2], r[3], { key: r[0], search: r[1] }) },
                    { h: "Searches / month", n: 1, w: r => n(r[4]) }, { h: "Shown", n: 1, w: r => (r[5] ? n(r[5]) : "—") }], D.a6,
          { empty: "No search is labelled „Question or recipe” yet." });

    b = block(v, S[6]);
    if (D.a7.labels.length) {
      const charts = el("div", "charts");
      const c1 = el("div", "chart");
      c1.append(el("h3", null, "Searches a month, by label"));
      const max = Math.max(...D.a7.labels.map(x => x[2]), 1);
      D.a7.labels.forEach(([k, cnt, volume]) => {
        const row = el("div", "hrow");
        const tr = el("span", "htrack");
        const bar = el("i");
        bar.style.width = (volume / max * 100) + "%";
        bar.dataset.tip = `${k}: ${n(volume)} searches a month, across ${n(cnt)} different searches`;
        tr.append(bar);
        row.append(el("span", null, k), tr, el("span", "hval", n(volume)));
        c1.append(row);
      });
      const c2 = el("div", "chart");
      c2.append(el("h3", null, `The month each big search peaks (${D.a7.big} searches with 50+ a month)`));
      const cols = el("div", "cols");
      const names = el("div", "colnames");
      const pmax = Math.max(...D.a7.peaks, 1);
      D.a7.peaks.forEach((x, i) => {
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
      charts.append(c1, c2);
      b.append(charts);
      after(b, `${n(D.a7.withVol)} of ${n(D.a7.all)} searches have a monthly figure.`);
    } else b.append(el("p", "empty", "No volumes yet."));

    b = block(v, S[7]);
    if (D.a8.length) {
      const key = el("p", "key");
      SEG.forEach(([name, cls]) => { const s = el("span"); s.append(el("i", cls), document.createTextNode(name)); key.append(s); });
      b.append(key);
      table(b, "a8", [
        { h: "Search", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
        { h: "Google's first page, phone and computer", w: r => {
          const vals = r[8], tot = vals.reduce((a, x) => a + x, 0);
          if (!tot) return "no check stored";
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
        { h: "Our place, phone", n: 1, w: r => n(r[5]), tip: "Counted the way Search Console counts. A dash = not on page 1." },
        { h: "Our place, computer", n: 1, w: r => n(r[6]) },
        { h: "", w: r => {
          if (!r[9].length) return "";
          const x = el("button", "linkish", view.sub["a8:" + r[0]] ? "hide results" : `${r[9].length} results`);
          x.type = "button";
          x.onclick = () => { view.sub["a8:" + r[0]] = !view.sub["a8:" + r[0]]; root.dataset.sig = ""; draw(); };
          return x;
        } },
      ], D.a8, { limit: 30, row: (row, r, i, span) => {
        if (!view.sub["a8:" + r[0]]) return;
        const sub = el("tr", "sub");
        const td = el("td");
        td.colSpan = span;
        table(td, "a8r:" + r[0], [
          { h: "On", w: x => (x[1] === "mobile" ? "phone" : "computer") }, { h: "Place", n: 1, w: x => n(x[2]) },
          { h: "Website", w: x => x[3] }, { h: "Title", cls: "wide", w: x => x[4] },
          { h: "What it is", w: x => pick("A8R", x[5], x[6], { key: x[0], search: r[1], site: x[3], title: x[4] }) },
        ], r[9], { limit: 40 });
        sub.append(td);
        row.after(sub);
      } });
      after(b, "Each bar is one search: the results on Google's first page, sorted by what they are. „Kind of page that wins” is " +
        "Claude's reading of those results; you can change it. A dash means we are not on page 1.");
    } else b.append(el("p", "empty", "No search checked yet."));
  }

  // --- Part P -------------------------------------------------------------------------------------------------------
  function partP(v) {
    strip(v, "p");
    const S = STEPS.p;
    const b = block(v, S[3]);
    if (!D.prods.length) { b.append(el("p", "empty", "This type has no live product.")); return; }
    b.append(el("p", "line", "Main search = the one search a product page is written for. A click on a product shows its details below."));
    const panel = (code, title) => {                         // a step inside the product's details: its state and Claude's note
      const box = el("div");
      box.dataset.step = code;
      const st = D.steps[code] || ["", "Not done yet", ""];
      const h = el("h3", null, title);
      h.append(el("span", "stat " + st[0], st[1]));
      box.append(h);
      if (st[2]) {
        const p = el("p", "claude tight");
        p.append(el("b", null, noteLead(st)), document.createTextNode(st[2]));
        box.append(p);
      }
      return box;
    };
    const detail = el("div", "detail");
    let picked = D.prods.find(p => p[0] === view.sku[D.type]) || D.prods[0];
    const drawDetail = () => {
      detail.replaceChildren();
      const p = picked;
      const title = el("h3");
      const open = el("button", "linkish", `${p[1]} (${p[0]})`);
      open.type = "button";
      open.title = "Opens the product window";
      open.onclick = () => send("kwopen", p[0]);
      title.append(open);
      detail.append(title);
      const g = el("div", "grid3");
      const one = panel("P1", "P1 · What Google shows this page for now");
      table(one, "p1", [{ h: "Search", cls: "mid", w: r => r[0] }, { h: "Shown", n: 1, w: r => n(r[1]) }, { h: "Clicks", n: 1, w: r => n(r[2]) },
                        { h: "Place", n: 1, w: r => n1(r[3]) }], p[9], { empty: "No search shown at least 5 times in the period." });
      const two = panel("P2", "P2 · Ways people search for it");
      table(two, "p2", [{ h: "Search", cls: "mid", w: r => r[0] }, { h: "Searches / month", n: 1, w: r => n(r[1]) },
                        { h: "", w: r => (r[2] === "main" ? el("span", "pill good", "main search") : "also fits") }], p[10],
            { empty: "Nothing yet for this product." });
      const three = panel("P3", "P3 · Competitors' pages for this product");
      table(three, "p3", [{ h: "Competitor page", cls: "wide", w: r => el("span", "path", r[0]) }, { h: "Search", w: r => r[1] },
                          { h: "Place", n: 1, w: r => n(r[2]) }, { h: "Searches / month", n: 1, w: r => n(r[3]) }], p[11],
            { empty: "Not run for this product." });
      g.append(one, two, three);
      detail.append(g);
    };
    const mark = () => b.querySelectorAll("tbody tr[data-sku]").forEach(r => r.classList.toggle("on", r.dataset.sku === picked[0]));
    table(b, "p4", [
      { h: "Product", cls: "wide", w: p => { const x = el("button", "linkish", p[1]); x.type = "button"; x.onclick = () => { picked = p; view.sku[D.type] = p[0]; mark(); drawDetail(); }; return x; } },
      { h: "Sold", n: 1, w: p => n(p[2]) }, { h: "Shown / month", n: 1, w: p => n1(p[3]) }, { h: "Place", n: 1, w: p => n1(p[4]) },
      { h: "Main search", w: p => p[5] || el("span", "pill warn", "none yet") },
      { h: "Searches / month", n: 1, w: p => (p[5] ? n(p[6]) : ""), tip: "A dash = Google reports no figure for that wording" },
      { h: "Your review", w: p => (p[5] ? pick("P4", p[7], p[8], { key: p[0] }) : "") },
    ], D.prods, { limit: 60, row: (row, p) => { row.dataset.sku = p[0]; } });
    mark();
    b.append(detail);
    drawDetail();
    const five = block(v, S[4]);
    if (D.p5.clash.length) {
      five.append(el("p", "line", "The same main search is on more than one page:"));
      D.p5.clash.forEach(([s, owners]) => five.append(el("p", "line", `„${s}”: ${owners.join("; ")}`)));
    } else five.append(el("p", "empty", D.p5.any ? "No clash: every main search belongs to one page." : "Nothing to check yet."));
  }

  // --- Part B -------------------------------------------------------------------------------------------------------
  function track(pos) {
    const box = el("span", "placecell");
    const t = el("span", "track");
    const d = el("i");
    d.style.left = ((Math.min(pos, 30) - 1) / 29 * 100) + "%";
    t.append(d);
    t.dataset.tip = `Place ${n1(pos)}. The shaded part is page 1.`;
    box.append(t, el("span", null, n1(pos)));
    return box;
  }
  function partB(v) {
    strip(v, "b");
    const S = STEPS.b;
    v.append(el("p", "note", "This part needs no fetch: it reads Search Console, so it is always up to date. A step is „done” once " +
      "Claude has gone through it with you."));
    if (!D.b.b1.length && !D.b.b2.few) { v.append(el("p", "empty", `Search Console shows no search for ${D.type} in this period.`)); return; }
    let b = block(v, S[0]);
    table(b, "b1", [{ h: "Search", w: r => r[0] }, { h: "Our page", cls: "wide", w: r => ourPage(r[1], r[2]) },
                    { h: "Shown", n: 1, w: r => n(r[3]) }, { h: "Clicks", n: 1, w: r => n(r[4]) }, { h: "Place", n: 1, w: r => n1(r[5]) }], D.b.b1);
    b = block(v, S[1]);
    const x = D.b.b2;
    b.append(el("p", "line", `Kept: ${n(x.kept)} search-and-page pairs (shown ${n(x.shown_kept)} times). Left out: ${n(x.few)} pairs seen ` +
      `fewer than 5 times (${n(x.shown_few)} showings in all), and ${n(x.ai)} AI Mode follow-up questions.`));
    b = block(v, S[2]);
    table(b, "b3", [{ h: "Search", w: r => r[0] }, { h: "Our page", cls: "wide", w: r => ourPage(r[1], r[2]) },
                    { h: "Shown", n: 1, w: r => n(r[3]) }, { h: "Place (1 to 30)", w: r => track(r[4]) },
                    { h: "What usually helps", w: r => BAND[r[5]] }], D.b.b3, { empty: "No search at places 8 to 30 shown at least 30 times." });
    b = block(v, S[3]);
    table(b, "b4", [{ h: "Search", w: r => r[0] }, { h: "Our page", cls: "wide", w: r => ourPage(r[1], r[2]) },
                    { h: "Shown", n: 1, w: r => n(r[3]) }, { h: "Clicks", n: 1, w: r => n(r[4]) }, { h: "Place", n: 1, w: r => n1(r[5]) },
                    { h: "Clicks that place usually brings", n: 1, w: r => n1(r[6]), tip: "From our own click rate at that place, all pages, this period" }],
          D.b.b4, { empty: "No page-1 search shown 100+ times with far fewer clicks than usual." });
    b = block(v, S[4]);
    table(b, "b5", [{ h: "Search", w: r => r[0] }, { h: "Shown", n: 1, w: r => n(r[1]) },
                    { h: "Our pages Google showed", cls: "wide", w: r => {
                      const box = el("span");
                      r[2].forEach((p, i) => {
                        if (i) box.append(el("br"));
                        box.append(ourPage(p[0], p[1]), el("span", "path", ` · ${p[2]}% of showings, place ${n1(p[3])}`));
                      });
                      return box;
                    } }], D.b.b5, { empty: "No search where two of our pages share the showings." });
  }

  // --- Part C -------------------------------------------------------------------------------------------------------
  const EFFORT = { 1: "edit a page we have", 2: "add a section, an FAQ or links", 3: "write a new blog post", 4: "build a new category" };
  const MATCH = { fits: ["good", "yes"], differs: ["warn", "no: Google shows another kind"],
                  either: ["", "mixed page: either kind can win"], none: ["", "not a search for us"] };
  const NEEDS_MAIN = "No main search yet. This step needs the scores (C1), the owner pages (C6) or the products' main searches (P4).";
  function opener(id, closed) {                              // a link that opens the details under a row
    const x = el("button", "linkish", view.sub[id] ? "hide" : closed);
    x.type = "button";
    x.onclick = () => { view.sub[id] = !view.sub[id]; root.dataset.sig = ""; draw(); };
    return x;
  }
  function under(row, span, lines) {                         // the details under a row: [bold start, text] pairs
    const sub = el("tr", "sub");
    const td = el("td");
    td.colSpan = span;
    lines.forEach(([lead, text]) => {
      if (!text) return;
      const d = el("div", "subline");
      if (lead) d.append(el("b", null, lead));
      d.append(document.createTextNode(text));
      td.append(d);
    });
    sub.append(td);
    row.after(sub);
  }
  function partC(v) {
    strip(v, "c");
    const S = STEPS.c;
    v.append(el("p", "note", "Main search = the one search a page is written for. C1, C2 and C6 show what Claude worked out with " +
      "you in the chat. C3, C4 and C5 need no fetch: Houston reads them from the Google check, the monthly numbers and the sales, " +
      "so they are always up to date. A step is „done” once Claude has gone through it with you."));

    // C1: the score
    let b = block(v, S[0]);
    if (D.c1.length) {
      b.append(el("p", "line", "Each row is a group of searches that one page can answer. Extra clicks = the visits a month we could " +
        "gain if the page reached the place we aim for. Score = those clicks, weighed by how much the searcher wants to buy, how " +
        "well the product sells and how much work the page needs. The highest score comes first."));
      const top = D.c1.filter(r => r[4] > 0).sort((x, y) => y[4] - x[4]).slice(0, 10);
      if (top.length > 1) {
        const c = el("div", "chart");
        c.append(el("h3", null, "Extra clicks a month, by group of searches"));
        const max = Math.max(...top.map(r => r[4]), 1);
        top.forEach(r => {
          const row = el("div", "hrow");
          const tr = el("span", "htrack");
          const bar = el("i");
          bar.style.width = (r[4] / max * 100) + "%";
          bar.dataset.tip = `${r[2] || r[1]}: about ${n1(r[4])} extra clicks a month, out of ${n(r[3])} searches a month`;
          tr.append(bar);
          row.append(el("span", null, r[2] || r[1]), tr, el("span", "hval", n1(r[4])));
          c.append(row);
        });
        const charts = el("div", "charts one");
        charts.append(c);
        b.append(charts);
      }
      table(b, "c1", [
        { h: "Group of searches", cls: "wide", w: r => {
          if (!r[2]) return r[1];
          const s = el("span", "grp");
          s.append(el("b", null, r[2]), el("span", null, "main search: " + r[1]));
          return s;
        } },
        { h: "Searches / month", n: 1, w: r => n(r[3]), tip: "All the group's searches together" },
        { h: "Extra clicks / month", n: 1, w: r => n1(r[4]), tip: "The visits a month we could gain at the place we aim for" },
        { h: "Score", n: 1, w: r => (r[5] == null ? "—" : Number(r[5]).toFixed(2)) },
        { h: "Page it could go to", cls: "wide", w: r => r[8] },
        { h: "", w: r => opener("c1:" + r[0], "how it was scored") },
      ], D.c1, { limit: 15, row: (row, r, i, span) => {
        if (!view.sub["c1:" + r[0]]) return;
        const f = r[7] || {}, bits = [];
        if (f.target_place != null) bits.push(`aiming for place ${f.target_place}`);
        if (f.intent != null) bits.push(`wants to buy ${f.intent}`);
        if (f.fit != null) bits.push(`right kind of page ${f.fit}`);
        if (f.gain != null) bits.push(`extra click rate ${f.gain}`);
        if (f.demand != null) bits.push(`sales weight ${f.demand}`);
        if (f.effort != null) bits.push(`effort ${f.effort}` + (EFFORT[f.effort] ? ` (${EFFORT[f.effort]})` : ""));
        under(row, span, [["Searches in the group: ", r[6]], ["The score's parts: ", bits.join(" · ")], ["Claude's note: ", r[9]]]);
      } });
      after(b, "Score = searches a month × wants to buy × right kind of page × extra click rate × sales weight ÷ effort. " +
        "Wants to buy: 1 = ready to buy, 0.3 = only looking for information. Right kind of page: 1 = Google shows a kind of page " +
        "we have or can write, 0 = a kind we won't make. Extra click rate = the share of searchers who would click us at the place " +
        "we aim for, minus today's. Sales weight: 1 = nothing sold yet, about 2 at 100 units a year. Effort: 1 = edit a page, " +
        "2 = add a section or an FAQ, 3 = a new blog post, 4 = a new category.");
    } else b.append(el("p", "empty", "No scores yet. When this step is done, each group of searches shows how many clicks a month it " +
      "could bring, and its score."));

    // C2: reach
    b = block(v, S[1]);
    table(b, "c2", [
      { h: "Main search", cls: "mid", w: r => r[1] },
      { h: "Small shops on page 1", w: r => (r[2] == null || r[2] === "" ? "—" : r[2]),
        tip: "Shops on Google's first page that are not marketplaces, supermarkets, national media or the brand's own site" },
      { h: "Our place now", n: 1, w: r => n1(r[4]), tip: "From Search Console, in the period. A dash = Google didn't show us for it." },
      { h: "Reach", w: r => pick("C2", r[5], r[6], { key: r[0], search: r[1] }) },
      { h: "Place to aim for", n: 1, w: r => (D.reach[r[5]] == null ? "—" : D.reach[r[5]]) },
      { h: "What the Google check showed", cls: "wide", w: r => [r[3], r[7]].filter(Boolean).join(". ") },
    ], D.c2, { limit: 15, empty: "Nothing here yet. When this step is done, each main search shows how many small shops are on " +
      "Google's first page, our place, and the place to aim for." });
    if (D.c2.length) after(b, "Small shops = shops on Google's first page that are not marketplaces, supermarkets, national media " +
      "or the brand's own site: the more of them, the easier for us. „Reach” is Claude's reading and you can change it: Within " +
      "reach = aim for place 3, Possible = place 6, Hard = place 10.");

    // C3: the kind of page Google wants (read from A8)
    b = block(v, S[2]);
    table(b, "c3", [
      { h: "Main search", cls: "mid", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
      { h: "Kind of page Google shows", w: r => (r[3] ? pick("A8", r[4], r[5], { key: r[0] }) : el("span", "pill warn", "not checked on Google")) },
      { h: "Checked", w: r => r[6] },
      { h: "Our page for it", cls: "wide", w: r => (r[7] ? ourPage(r[7], r[8]) : (r[8] ? "idea: " + r[8] : "none chosen yet")) },
      { h: "Right kind of page?", w: r => { const m = MATCH[r[9]]; return m ? el("span", "pill " + m[0], m[1]) : ""; } },
    ], D.c3, { limit: 15, empty: NEEDS_MAIN });
    if (D.c3.length) after(b, "Google's first page decides which kind of page can win a search; how many people search never does. " +
      "The kind comes from the Google check (step A8): a change here changes it there too.");

    // C4: seasons (read from the monthly numbers)
    b = block(v, S[3]);
    table(b, "c4", [
      { h: "Main search", cls: "mid", w: r => r[0] }, { h: "Searches / month", n: 1, w: r => n(r[1]) },
      { h: "Best month", w: r => (r[2] == null ? "—" : MONTHS[r[2]]) },
      { h: "Best month against an average one", n: 1, w: r => (r[3] == null ? "—" : "× " + Number(r[3]).toFixed(1)) },
      { h: "Seasonal?", w: r => (r[3] == null ? "" : el("span", "pill" + (r[4] ? " warn" : ""), r[4] ? "seasonal" : "steady all year")) },
      { h: "Changes live by", cls: "wide", w: r => (r[3] == null ? "" : (r[4] ? r[5] : "any time")) },
    ], D.c4, { limit: 15, empty: NEEDS_MAIN });
    if (D.c4.length) after(b, "Seasonal = the best month has at least 1.5 times the searches of an average month. For a seasonal " +
      "search the change must be live 8 weeks before that month starts, so Google has time to re-read the page. A dash = Google " +
      "gives no month-by-month numbers for that search.");

    // C5: best sellers first (read from the sales and Search Console)
    b = block(v, S[4]);
    table(b, "c5", [
      { h: "Product, in working order", cls: "wide", w: (r, i) => {
        const s = el("span");
        const x = el("button", "linkish", r[1]);
        x.type = "button";
        x.title = "Opens the product window";
        x.onclick = () => send("kwopen", r[0]);
        s.append(document.createTextNode((i + 1) + ". "), x);
        return s;
      } },
      { h: "Sold", n: 1, w: r => n(r[2]), tip: "Units sold in the period, every channel" },
      { h: "Shown / month", n: 1, w: r => n1(r[3]), tip: "How often Google showed the page in 30 days" },
      { h: "Main search", w: r => r[4] || el("span", "pill warn", "none yet") },
      { h: "Why here", w: r => (r[5] ? el("span", "pill warn", "sells, but Google rarely shows it") : "Google already shows it") },
    ], D.c5.rows, { limit: 60, empty: "This type has no live product." });
    if (D.c5.rows.length) after(b, `First the products Google shows fewer than ${D.c5.bar} times a month (the playbook's bar: under 50 ` +
      "showings in 12 weeks), best seller on top. Then the others, best seller on top. A click on a product opens its window.");

    // C6: one owner page per main search
    b = block(v, S[5]);
    if (D.c6.rows.length) b.append(el("p", "line", `${n(D.c6.searches)} main search${D.c6.searches === 1 ? "" : "es"} on ${n(D.c6.pages)} ` +
      `page${D.c6.pages === 1 ? "" : "s"}. ` + (D.c6.clashes ? `${n(D.c6.clashes)} rows to sort out: see „Check”.`
        : "No clash: every page has one main search, and no search has two pages.")));
    table(b, "c6", [
      { h: "Main search", cls: "mid", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
      { h: "Owner page", cls: "wide", w: r => ourPage(r[3], r[4]) },
      { h: "Why this page", cls: "wide", w: r => r[5] },
      { h: "Check", w: r => el("span", "pill " + (r[6] ? "warn" : "good"), r[6] || "fine") },
    ], D.c6.rows, { limit: 15, empty: "No owner page yet. When this step is done, each main search shows the one page meant to show " +
      "up for it." });
    if (D.c6.rows.length) after(b, "Owner page = the one page meant to show up for a search. Broad searches go to a category, specific " +
      "ones to a product, questions to a blog post or the page's FAQ. " + D.c6.from);

    // C7: the keyword map
    b = block(v, S[6]);
    b.append(el("p", "line", "Main search = the one search a page is written for. Owner page = the page meant to show up for it. " +
      "The most valuable searches are first."));
    table(b, "c7", [
      { h: "Main search", cls: "mid", w: r => r[1] }, { h: "Searches / month", n: 1, w: r => n(r[2]) },
      { h: "Owner page", cls: "wide", w: r => ourPage(r[3], r[4]) },
      { h: "Your review", w: r => pick("C7", r[5], r[6], { key: r[0] }) },
      { h: "Our place now", n: 1, w: r => n1(r[7]) },
      { h: "Reach", w: r => (r[8] ? el("span", "pill" + (r[8] === "Within reach" ? " good" : ""), r[8]) : ""), tip: "How hard it is to get to page 1" },
      { h: "Peaks in", w: r => r[9] },
      { h: "More", w: r => {
        const cnt = r[10].length + r[11].length + (r[12] ? 1 : 0);
        if (!cnt) return "";
        return opener("c7:" + r[0], r[10].length + r[11].length ? `${r[10].length + r[11].length} more searches` : "note");
      } },
    ], D.c7, { limit: 15, empty: "No keyword map yet.", row: (row, r, i, span) => {
      if (!view.sub["c7:" + r[0]]) return;
      under(row, span, [["", r[12] ? "Claude's note: " + r[12] : ""], ["", r[10].length ? "Also fits this page: " + r[10].join(" · ") : ""],
                        ["", r[11].length ? "Questions for this page: " + r[11].join(" · ") : ""]]);
    } });
    if (D.cx.length) {
      const out = el("section", "block");
      out.append(el("h2", null, "Left out"), el("p", "what", "Searches the map leaves out, and why."));
      table(out, "cx", [{ h: "Search", w: r => r[0] }, { h: "Searches / month", n: 1, w: r => n(r[1]) }, { h: "Why", w: r => r[2] }], D.cx);
      v.append(out);
    }

    // C8: hand over
    const hand = block(v, S[7]);
    if (D.c8.of) hand.append(el("p", "line", `${n(D.c8.approved)} of the map's ${n(D.c8.of)} rows are approved by you.`));
    hand.append(el("p", "empty", "After your review, the approved rows go to the copy step (Phase 3)."));
  }

  // --- the frame: tabs, the type picker, the five views ------------------------------------------------------------
  const views = {};
  function show() {
    TABS.forEach(([k]) => { views[k].hidden = k !== view.tab; });
    root.querySelectorAll(".tabs button").forEach(t => t.setAttribute("aria-selected", String(t.dataset.k === view.tab)));
    typebar.hidden = view.tab === "overview";
  }
  let typebar;
  function draw() {
    root.dataset.sig = D.sig;
    const top = el("p", "note", "One product type at a time, by the keyword playbook's steps. There are no fetch buttons: you ask " +
      `in the chat, Claude fetches, and the results show here. Search Console numbers: ${D.period} (the period chosen on Product ` +
      "Analysis → Overview).");
    const tabs = el("div", "tabs");
    tabs.setAttribute("role", "tablist");
    TABS.forEach(([k, name]) => {
      const t = el("button", null, name);
      t.type = "button";
      t.dataset.k = k;
      t.setAttribute("role", "tab");
      t.onclick = () => { view.tab = k; try { sessionStorage.setItem("kw-tab", k); } catch (e) { /* fine */ } show(); };
      tabs.append(t);
    });
    typebar = el("div", "typebar");
    const lab = el("label", null, "Type");
    const sel = el("select");
    sel.setAttribute("aria-label", "Product type");
    D.types.forEach(t => { const o = el("option", null, t); o.value = t; if (t === D.type) o.selected = true; sel.append(o); });
    sel.onchange = () => send("kwtype", sel.value);
    typebar.append(lab, sel);
    const parts = [top, tabs, typebar];
    TABS.forEach(([k]) => { views[k] = el("section"); parts.push(views[k]); });
    overview(views.overview);
    [["a", partA, "A"], ["p", partP, "P"], ["b", partB, "B"], ["c", partC, "C"]].forEach(([k, fn]) => fn(views[k]));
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

_PAGE = st.components.v2.component("houston_keyword_research", html=_HTML, css=_CSS, js=_JS)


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


def _date(text):
    """'2026-12-01 22:42:00' -> '1 Dec 2026'."""
    try:
        d = pd.Timestamp(text)
        return f"{d.day} {d:%b %Y}"
    except (ValueError, TypeError):
        return ""


def _f(x, digits=1):
    """A number for the page: None for missing, rounded otherwise."""
    try:
        if x is None or pd.isna(x):
            return None
        return round(float(x), digits) if digits else int(round(float(x)))
    except (TypeError, ValueError):
        return None


def _owner(owner, names):
    """The owner page in words: a product's name, a new page's working title, or our page's short label."""
    if owner in names:
        return names[owner]
    if owner.upper().startswith("NEW:"):
        return owner[4:].strip()
    return kw.page_label(owner)[1] if owner else ""


def _num(x):
    """A stored number, also when it was saved as text ('13.21'); None when it isn't one."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return None if pd.isna(x) else x
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return None


def _assign(owner_rows, p4, names):
    """C6: one line per main search and the page meant to show up for it: the owner rows (C6's, or the keyword map's
    while C6 has none) plus every product's main search (P4). 'check' says when two pages have the same main search
    or one page has two (the playbook's C6 rule: one main search per page, and no search on two pages)."""
    out, seen = [], set()
    for r in owner_rows:
        x = r["data"]
        owner = str(x.get("owner") or "").strip()
        if not owner:
            continue
        kind = str(x.get("kind") or ("product" if owner in names else "new page" if owner.upper().startswith("NEW:")
                                     else kw.page_label(owner)[0]))
        out.append({"key": r["key"], "search": x.get("search") or r["key"], "owner": owner, "kind": kind,
                    "label": _owner(owner, names), "why": str(x.get("why") or x.get("note") or "")})
        seen.add((r["key"], owner))
    for sku, r in p4.items():
        main = str(r["data"].get("main") or "")
        if main and r["label"] != "Not this search" and (kw.fold(main), sku) not in seen:
            out.append({"key": kw.fold(main), "search": main, "owner": sku, "kind": "product", "label": names.get(sku, sku),
                        "why": "The product's main search (step P4)."})
    pages, searches = {}, {}
    for a in out:
        pages.setdefault(a["owner"], set()).add(a["key"])
        searches.setdefault(a["key"], set()).add(a["owner"])
    for a in out:
        a["check"] = ("another page has this main search too" if len(searches[a["key"]]) > 1 else
                      "this page has more than one main search" if len(pages[a["owner"]]) > 1 else "")
    return out


def _fit(label, kind):
    """C3: does the kind of page Google shows (A8's label) match the kind of page that owns the search?
    'fits', 'differs', 'either' (a mixed first page), 'none' (not a search for us), or '' when it can't be told."""
    if not label or not kind:
        return ""
    if label == "Mixed":
        return "either"
    if label == "Not ours":
        return "none"
    want = WANTS.get(label)
    if not want or kind not in WANTS.values():
        return ""
    return "fits" if want == kind else "differs"


# --- what the page is drawn from ------------------------------------------------------------------------------------
def _overview(d):
    done, of = kw.parts_done()
    by_type = {t: g.sort_values("sold", ascending=False) for t, g in d["products"].groupby("type")}
    out = []
    for t in d["types"]["type"]:
        g = by_type.get(t)
        cells = []
        for p in kw.PARTS:
            got = done.get(t, {}).get(p, (0, of[p]))[0]
            cells.append("Done" if got == of[p] else (f"{got} of {of[p]}" if got else ""))
        out.append({"t": t, "parts": cells,
                    "p": [] if g is None else [[s, nm, _f(sold, 0) or 0, _f(pm) or 0.0, _f(pl)] for s, nm, sold, pm, pl in
                                               zip(g["sku"], g["name"], g["sold"], g["per_month"], g["place"])]})
    return out


def _steps(type_, extra):
    out = {}
    for code, s in kw.steps(type_).items():
        bits = [kw.STATE_WORDS[s["state"]]]
        if s["fetched"]:
            bits.append(f"fetched {_date(s['fetched'])}")
        if s["cost"]:
            bits.append(f"${s['cost']:.2f}")
        if extra.get(code):
            bits.append(extra[code])
        out[code] = [s["state"], " · ".join(bits), s["note"]]
    return out


def _payload(prop, d, type_, types):
    per = d["period"]
    start, end = per["start"].isoformat(), per["end"].isoformat()
    version = _version()
    pattern, rule_by = kw.rule(type_)
    pairs = _pairs(prop, start, end, type_, pattern, version)
    vols = kw.volumes(type_)
    vol = lambda key: vols.get(key, {}).get("volume")          # noqa: E731
    slist = kw.search_list(type_, pairs)
    ours = kw.by_search(pairs)
    prods = d["products"][d["products"]["type"] == type_].sort_values("sold", ascending=False)
    names = dict(zip(d["products"]["sku"], d["products"]["name"]))

    # A
    a2 = sorted(kw.rows(type_, "A2"), key=lambda r: (-(r["data"].get("searches") or 0), r["data"].get("typical_place") or 99))
    a3 = []
    for r in kw.rows(type_, "A3"):
        sites = r["data"].get("sites") or {}
        best = min(sites.items(), key=lambda kv: kv[1]) if sites else None
        a3.append([r["key"], r["data"].get("search") or r["key"], vol(r["key"]), sum(1 for v in sites.values() if v <= 20),
                   f"{best[0]}, place {best[1]}" if best else "", r["label"], r["label_by"]])
    a3.sort(key=lambda r: -(r[2] or 0))
    a4 = [[r["key"], r["data"].get("search", ""), r["data"].get("volume"), r["data"].get("site", ""),
           "/" + str(r["data"].get("url") or "").split("/", 3)[-1][:90] if "//" in str(r["data"].get("url") or "") else "",
           r["label"], r["label_by"], r["data"].get("place")] for r in kw.rows(type_, "A4")]
    a4.sort(key=lambda r: (-(r[2] or 0), r[7] or 99))
    a5 = [[r["key"], r["search"], r["volume"], r["label"], r["label_by"], r["shown"], _f(r["place"])] for r in slist]
    topics = {r["key"]: r for r in kw.rows(type_, "A6")}
    a6 = [[r["key"], r["search"], topics.get(r["key"], {}).get("label", ""), topics.get(r["key"], {}).get("label_by", ""),
           r["volume"], r["shown"]] for r in slist if r["label"] == kw.QUESTION]
    with_vol = [r for r in slist if r["volume"]]
    by_label = {}
    for r in with_vol:
        got = by_label.setdefault(r["label"] or "Not sorted yet", [0, 0])
        got[0] += 1
        got[1] += r["volume"]
    big = [r for r in with_vol if r["label"] == "Buying" and r["volume"] >= 50 and r["peak"]] or \
          [r for r in with_vol if r["volume"] >= 50 and r["peak"]]
    peaks = [0] * 12
    for r in big:
        if len(r["peak"]) >= 7 and r["peak"][5:7].isdigit():
            peaks[int(r["peak"][5:7]) - 1] += 1
    a7 = {"labels": [[k, c, v] for k, (c, v) in sorted(by_label.items(), key=lambda kv: -kv[1][1])], "peaks": peaks,
          "big": len(big), "withVol": len(with_vol), "all": len(slist)}
    a8 = []
    for r in kw.google_table(type_):
        counts = [sum(1 for x in r["results"] if (x["label"] or "Not sorted yet") == k) for k in RESULT_KINDS + ["Not sorted yet"]]
        a8.append([r["key"], r["search"], r["volume"], r["label"], r["label_by"], r["phone"], r["computer"], _date(r["checked"]),
                   counts, [[x["key"], x["device"], x["rank"], x["site"], x["title"], x["label"], x["label_by"]] for x in r["results"]]])

    # P
    p4 = {r["key"]: r for r in kw.rows(type_, "P4")}
    p2_rows, p3_rows = kw.rows(type_, "P2"), kw.rows(type_, "P3")
    products = []
    for r in prods.itertuples(index=False):
        m = p4.get(r.sku, {"data": {}, "label": "", "label_by": ""})
        main = m["data"].get("main") or ""
        ways, seen = ([[main, vol(kw.fold(main)), "main"]] if main else []), {kw.fold(main)}
        for s in list(m["data"].get("also") or []) + [x["data"].get("search") for x in p2_rows if x["data"].get("sku") == r.sku]:
            if s and kw.fold(s) not in seen:
                seen.add(kw.fold(s))
                ways.append([s, vol(kw.fold(s)), "also"])
        p3 = sorted(([x["data"].get("url", ""), x["data"].get("search", ""), x["data"].get("place"), x["data"].get("volume")]
                     for x in p3_rows if x["data"].get("sku") == r.sku), key=lambda x: -(x[3] or 0))
        products.append([r.sku, r.name, _f(r.sold, 0) or 0, _f(r.per_month) or 0.0, _f(r.place), main,
                         vol(kw.fold(main)) if main else None, (m["label"] or "To review") if main else "", m["label_by"],
                         [[p["search"], p["shown"], p["clicks"], _f(p["place"])] for p in pairs if p["sku"] == r.sku and p["shown"] >= 5][:20],
                         ways, p3])
    # the owner page of each main search: C6's rows (the keyword map's while C6 has none) plus the products' main
    # searches. P5 and C6 both read this list, so they can't disagree.
    c7_rows, c6_rows = kw.rows(type_, "C7"), kw.rows(type_, "C6")
    assign = _assign(c6_rows or c7_rows, p4, names)
    owners = {}
    for a in assign:
        owners.setdefault(a["key"], [a["search"], []])[1].append(f"{a['kind']}: {a['label']}")
    p5 = {"clash": [v for v in owners.values() if len(v[1]) > 1], "any": bool(assign)}

    # B
    b = kw.part_b(pairs, _curve(prop, start, end, version))
    cell = lambda p: [p["search"], p["kind"], p["label"], p["shown"]]          # noqa: E731
    part_b = {"b1": [cell(p) + [p["clicks"], _f(p["place"])] for p in b["b1"]],
              "b2": {k: b["b2"][k] for k in ("kept", "shown_kept", "few", "shown_few", "ai")},
              "b3": [cell(p) + [_f(p["place"]), p["band"]] for p in b["b3"]],
              "b4": [cell(p) + [p["clicks"], _f(p["place"]), p["expected"]] for p in b["b4"]],
              "b5": [[r["search"], r["shown"], [[p["kind"], p["label"], p["share"], _f(p["place"])] for p in r["pages"]]] for r in b["b5"]]}

    # C
    c2_rows = {r["key"]: r for r in kw.rows(type_, "C2")}
    c7_rows.sort(key=lambda r: (r["data"].get("order") if isinstance(r["data"].get("order"), (int, float)) else 1e9,
                                -(vol(r["key"]) or 0)))
    c7 = []
    for r in c7_rows:
        x = r["data"]
        peak = vols.get(r["key"], {}).get("peak") or str(x.get("peak") or "")
        c7.append([r["key"], x.get("search") or r["key"], vol(r["key"]), x.get("kind") or "page", _owner(str(x.get("owner") or ""), names),
                   r["label"] or "To review", r["label_by"], _f((ours.get(r["key"]) or {}).get("place")),
                   (c2_rows.get(r["key"]) or {}).get("label") or x.get("reach", ""),
                   MONTHS[int(peak[5:7]) - 1] if len(peak) >= 7 and peak[5:7].isdigit() else "",
                   [str(s) for s in (x.get("also") or [])], [str(s) for s in (x.get("questions") or [])], x.get("note", "")])
    cx = sorted(([r["data"].get("search") or r["key"], vol(r["key"]), r["data"].get("why", "")] for r in kw.rows(type_, "CX")),
                key=lambda r: -(r[1] or 0))

    # C1: the score of each group of searches (Claude's rows), highest first
    c1, ideas = [], {}
    for r in kw.rows(type_, "C1"):
        x = r["data"]
        members = x.get("searches")
        if isinstance(members, list):
            members = "; ".join(str(s) for s in members)
        volume = _num(x.get("volume"))
        ideas[r["key"]] = str(x.get("idea") or "")
        c1.append([r["key"], x.get("search") or r["key"], str(x.get("group") or ""), vol(r["key"]) if volume is None else volume,
                   _num(x.get("extra_clicks")), _num(x.get("score")), str(members or ""),
                   {k: x[k] for k in ("target_place", "intent", "fit", "gain", "demand", "effort") if x.get(k) not in (None, "")},
                   ideas[r["key"]], str(x.get("note") or "")])
    c1.sort(key=lambda r: (-(r[5] if r[5] is not None else -1.0), -(r[3] or 0)))

    # C6: the owner page of each main search (the list made for P5 above)
    owner_of = {}
    for a in assign:
        owner_of.setdefault(a["key"], a)
    c6 = {"rows": [[a["key"], a["search"], vol(a["key"]), a["kind"], a["label"], a["why"], a["check"]]
                   for a in sorted(assign, key=lambda a: (not a["check"], -(vol(a["key"]) or 0)))],
          "searches": len({a["key"] for a in assign}), "pages": len({a["owner"] for a in assign}),
          "clashes": sum(1 for a in assign if a["check"]),
          "from": ("Read from step C6 and the products' main searches (P4)." if c6_rows else
                   "Read from the keyword map (C7) and the products' main searches (P4)." if c7_rows else
                   "Read from the products' main searches (P4).")}

    # the main searches, in C1's order and then by volume: what C2, C3 and C4 list
    mains, seen = [], set()
    for key, search in [(r[0], r[1]) for r in c1] + [(a["key"], a["search"])
                                                     for a in sorted(assign, key=lambda a: -(vol(a["key"]) or 0))]:
        if key not in seen:
            seen.add(key)
            mains.append((key, search))
    place_in = {key: i for i, (key, _) in enumerate(mains)}

    # C2: how hard page 1 is (Claude's rows; the label is the reach, and the user can change it)
    c2 = sorted(([r["key"], r["data"].get("search") or r["key"], r["data"].get("small_shops"), str(r["data"].get("our_place") or ""),
                  _f((ours.get(r["key"]) or {}).get("place")), r["label"], r["label_by"], str(r["data"].get("note") or "")]
                 for r in c2_rows.values()), key=lambda r: (place_in.get(r[0], 1e9), -(vol(r[0]) or 0)))

    # C3: the kind of page Google shows for each main search (A8's label), against the kind of page that owns it
    a8_rows = {r["key"]: r for r in kw.rows(type_, "A8")}
    a8_dates = {r[0]: r[7] for r in a8}
    c3 = []
    for key, search in mains:
        g, a = a8_rows.get(key), owner_of.get(key)
        how = str(g["data"].get("checked") or g["data"].get("how") or a8_dates.get(key) or "") if g else ""
        label = g["label"] if g else ""
        c3.append([key, search, vol(key), bool(g), label, g["label_by"] if g else "", how[:70] + ("…" if len(how) > 70 else ""),
                   a["kind"] if a else "", a["label"] if a else ideas.get(key, ""), _fit(label, a["kind"] if a else "")])

    # C4: the month each main search peaks, and the day a change must be live for it
    today = datetime.date.today()
    c4 = []
    for key, search in mains:
        v = vols.get(key, {})
        peak, ratio = str(v.get("peak") or ""), _num(v.get("peak_ratio"))
        month = int(peak[5:7]) - 1 if len(peak) >= 7 and peak[5:7].isdigit() and 1 <= int(peak[5:7]) <= 12 else None
        if month is None:
            ratio = None
        seasonal = ratio is not None and ratio >= kw.SEASONAL
        when, order = "", 9e9
        if seasonal:
            day, start, missed = kw.live_by(peak, today)
            if day:
                when, order = f"{day.day} {MONTHS[day.month - 1]} {day.year}, for the {MONTH_NAMES[start.month - 1]} {start.year} peak", day.toordinal()
            if missed:
                when += f" (too late for {MONTH_NAMES[missed.month - 1]} {missed.year})"
        c4.append([search, vol(key), month, ratio, seasonal, when, order])
    c4.sort(key=lambda r: (r[6], r[3] is None, -(r[1] or 0)))
    c4 = [r[:6] for r in c4]

    # C5: the order to work the products in: the ones Google rarely shows first, best seller on top
    c5 = {"rows": [[p[0], p[1], p[2], p[3], p[5], p[3] < kw.RARELY_SHOWN]
                   for p in sorted(products, key=lambda p: (p[3] >= kw.RARELY_SHOWN, -p[2]))],
          "bar": round(kw.RARELY_SHOWN)}

    with_main = sum(1 for p in products if p[5])
    approved = sum(1 for r in c7 if r[5] == "Approved")
    extra = {"P4": f"{with_main} of {len(products)} products" if products else "",
             "C1": f"{len(c1)} group{'' if len(c1) == 1 else 's'} of searches" if c1 else "",
             "C2": f"{len(c2)} main search{'' if len(c2) == 1 else 'es'}" if c2 else "",
             "C7": f"{approved} of {len(c7)} approved by you" if c7 else ""}
    out = {
        "id": "kw", "type": type_, "types": types, "period": per["label"], "parts": kw.PARTS, "ov": _overview(d),
        "steps": _steps(type_, extra), "labels": {s: kw.label_options(type_, s) for s in kw.LABELS}, "rule": [pattern, rule_by],
        "a1": [[r["data"].get("word") or r["key"], r["data"].get("from", "")] for r in kw.rows(type_, "A1")],
        "a2": [[r["key"], r["data"].get("site") or r["key"], r["label"], r["label_by"], r["data"].get("searches"),
                r["data"].get("typical_place")] for r in a2],
        "a3": a3, "a4": a4, "a5": a5, "a6": a6, "a7": a7, "a8": a8, "prods": products, "p5": p5, "b": part_b,
        "c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5, "c6": c6, "c7": c7, "cx": cx,
        "c8": {"approved": approved, "of": len(c7)}, "reach": kw.REACH,
    }
    out["sig"] = hashlib.md5(json.dumps(out, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    return out


def _save_label(type_, ev):
    """A label the user changed on the page: saved as theirs."""
    step, key = str(ev.get("step") or ""), str(ev.get("key") or "")
    if step not in kw.ROW_STEPS or not key:
        return
    data = {k: str(ev[k]) for k in ("search", "site", "title") if ev.get(k)}
    kw.save_rows(type_, step, [{"key": key, "data": data, "label": str(ev.get("label") or "")}], "user")


# --- the page ---------------------------------------------------------------------------------------------------------
def page():
    st.header("Keyword Research")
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
    if st.session_state.get("kw_type") not in types:
        st.session_state["kw_type"] = types[0]
    type_ = st.session_state["kw_type"]
    result = _PAGE(key="kw_page", data=_payload(prop, d, type_, types), on_kwtype_change=lambda: None,
                   on_kwlabel_change=lambda: None, on_kwopen_change=lambda: None)
    picked = getattr(result, "kwtype", None)
    if picked in types and picked != type_:
        st.session_state["kw_type"] = picked
        st.rerun()
    ev = getattr(result, "kwlabel", None)
    if isinstance(ev, dict) and ev.get("at") != st.session_state.get("kw_label_at"):
        st.session_state["kw_label_at"] = ev.get("at")
        try:
            _save_label(type_, ev)
        except kw.KwError as e:
            st.error(str(e))
        else:
            st.rerun()
    sku = getattr(result, "kwopen", None)
    if sku:
        product_card.show(sku)
