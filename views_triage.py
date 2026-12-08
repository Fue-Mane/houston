"""Product Analysis > Overview: the Triage tab (the period picker, the lines, the type × bucket grid and the
products of the clicked square), the Product page's triage lines and Data health's Page flags card. Data and
rules: triage.py.

The grid is a Streamlit custom component (st.components.v2, inline, like the rank table): types down, six buckets
across (Dead · Dead, sells · Medium not page 1 · Medium page 1 · High not page 1 · High page 1); every square is
split into one strip per product, best seller first, coloured by its units sold (blue none, white about 100, red
thousands); on the page-1 columns a hatched strip is a product clicked under the CTR line. Hover = the square's
totals; click = its products in the table below. Plain words everywhere (GLOSSARY, shown as column hovers).
"""
import datetime
import io
import json

import pandas as pd
import streamlit as st

import core
import product_card
import triage

GLOSSARY = {
    "Sold": "Units sold in the period's months, every channel (WinMENTOR, samples and donations left out). A pack counts its single's units.",
    "Sold online": "Units sold through the website in the period's months.",
    "Shown / month": "Search Console showings of the page per 30 days with figures.",
    "Shown": "How many times Google showed the page in the period (anonymised searches included).",
    "Clicks": "Clicks from Google in the period.",
    "CTR %": "Clicks per 100 showings.",
    "Place": "The page's average place in Google over the period, weighted by showings: the rank table's number.",
    "Main search": "The named search that showed this page most and names the product type.",
    "Per 100 showings": "Units sold per 100 showings: high means it sells without Google.",
    "Bucket": "Where the product sits in the grid: demand (Dead / Medium / High) and page 1 or not; „sells” and „clicked” as set above.",
    "Page problems": "What is missing or wrong on the page itself.",
    "Technical problems": "Indexing, Google's last visit, the address.",
    "Type": "The product type, from the first words of the name.",
}
N = "%,.0f"

_HTML = """
<div class="tg">
  <div class="scroller"><table><thead id="tg-head"></thead><tbody id="tg-body"></tbody></table></div>
  <div class="legend">
    <span><i class="cnt">7</i> = products in the square, one strip each, best seller first</span>
    <span>Strip colour = that product's units sold: <span class="ramp"></span> 0 · 100 · 1,000 · 10,000+</span>
    <span><i class="hatch"></i>hatched strip = on page 1 but clicked under the CTR line</span>
    <span>Rows ordered by units sold outside page 1. Hover a square for its totals; click it for its products.</span>
  </div>
  <div class="tip" id="tg-tip" hidden></div>
</div>
"""

_CSS = """
.tg { position: relative; font-family: var(--st-font, sans-serif); color: var(--st-text-color, #fafafa);
  --bg: var(--st-background-color, #0e1117); --panel: var(--st-secondary-background-color, #262730);
  --line: var(--st-border-color, rgba(127,127,127,.3));
  --muted: color-mix(in srgb, var(--st-text-color, #fafafa) 62%, transparent);
  --empty: color-mix(in srgb, var(--st-text-color, #fafafa) 7%, transparent);
  display: grid; gap: 10px; font-size: 14px; }
.scroller { overflow: auto; max-height: 76vh; }
table { border-collapse: separate; border-spacing: 4px; font-variant-numeric: tabular-nums; }
th { font-weight: 600; font-size: 12px; color: var(--muted); text-align: center; padding: 4px 6px; vertical-align: bottom;
  white-space: nowrap; }
thead th { position: sticky; top: 0; background: var(--bg); z-index: 2; }
th.row { text-align: left; color: var(--st-text-color, #fafafa); font-weight: 500; padding-right: 10px; position: sticky; left: 0;
  background: var(--bg); z-index: 1; }
thead th.row { z-index: 3; }
th.row span { color: var(--muted); font-weight: 400; margin-left: 6px; font-size: 12px; }
th.group { color: var(--st-text-color, #fafafa); border-bottom: 1px solid var(--line); }
td.cell { width: 118px; min-width: 118px; height: 46px; padding: 0; border-radius: 6px; cursor: pointer; position: relative;
  background: var(--empty); overflow: hidden; }
td.cell.empty { cursor: default; }
td.cell.on { outline: 2px solid var(--st-primary-color, #2fb36b); outline-offset: 1px; }
.strips { position: absolute; inset: 0; display: flex; gap: 1px; }
.strips i { flex: 1 1 0; min-width: 2px; display: block; }
.strips i.low { background-image: repeating-linear-gradient(135deg, rgba(0,0,0,.6) 0 4px, transparent 4px 8px); }
.count { position: absolute; top: 3px; left: 4px; font-weight: 700; font-size: 11px; line-height: 1; color: #0e1117;
  background: #f5c542; border-radius: 4px; padding: 2px 5px; pointer-events: none; }
.legend { display: flex; flex-wrap: wrap; gap: 8px 22px; align-items: center; font-size: 12px; color: var(--muted); }
.legend i.cnt { display: inline-block; font-style: normal; font-weight: 700; font-size: 11px; color: #0e1117; background: #f5c542;
  border-radius: 4px; padding: 2px 5px; margin-right: 4px; }
.ramp { display: inline-block; width: 150px; height: 12px; border-radius: 3px; vertical-align: middle; margin: 0 6px;
  background: linear-gradient(90deg, #2554ce, #8cb0f0 25%, #f3f3f3 50%, #f59646 62%, #de3728 75%, #aa1419 88%, #640514); }
.legend i.hatch { display: inline-block; width: 28px; height: 12px; border-radius: 2px; vertical-align: middle; margin-right: 6px;
  background-color: #e08a86; background-image: repeating-linear-gradient(135deg, rgba(0,0,0,.5) 0 4px, transparent 4px 8px); }
.tip { position: absolute; z-index: 10; pointer-events: none; background: var(--panel); color: var(--st-text-color, #fafafa);
  border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; font-size: 12.5px; line-height: 1.45;
  max-width: 360px; box-shadow: 0 6px 18px rgba(0,0,0,.25); }
.tip b { display: block; margin-bottom: 2px; }
.tip .m { color: var(--muted); }
"""

_JS = """
const STOPS = [[0, [37, 84, 206]], [30, [140, 176, 240]], [100, [243, 243, 243]], [300, [245, 150, 70]],
               [1000, [222, 55, 40]], [3000, [170, 20, 25]], [10000, [100, 5, 20]]];
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
function colour(units) {
  const x = Math.log10(Math.min(units, 10000) + 1);
  for (let i = 1; i < STOPS.length; i++) {
    const [u0, c0] = STOPS[i - 1], [u1, c1] = STOPS[i];
    if (units <= u1) { const a = Math.log10(u0 + 1), b = Math.log10(u1 + 1); return `rgb(${mix(c0, c1, (x - a) / (b - a)).join(",")})`; }
  }
  return `rgb(${STOPS[STOPS.length - 1][1].join(",")})`;
}
const esc = s => String(s).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
const num = n => Math.round(n).toLocaleString("en-US");

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector(".tg");
  if (!root || !data || !data.rows) return;
  const $ = id => root.querySelector("#" + id);
  const head = $("tg-head"), body = $("tg-body"), tip = $("tg-tip");
  const COLS = data.cols, GROUPS = data.groups;
  head.innerHTML = `<tr><th class="row"></th>${GROUPS.map(g => `<th class="group" colspan="${g[1]}">${esc(g[0])}</th>`).join("")}</tr>` +
    `<tr><th class="row">Type</th>${COLS.map(c => `<th>${esc(c.replace(/^(Dead|Medium|High), /, ""))}</th>`).join("")}</tr>`;
  const out = [];
  for (const row of data.rows) {
    let h = `<tr><th class="row">${esc(row.type)}<span>${row.n}</span></th>`;
    row.cells.forEach((c, i) => {
      if (!c.n) { h += `<td class="cell empty"></td>`; return; }
      const page1 = i === 3 || i === 5;
      const on = data.picked === `${row.type}|${i}` ? " on" : "";
      const strips = c.p.map(p => `<i style="background-color:${colour(p[2])}"${page1 && !p[5] ? ' class="low"' : ""}></i>`).join("");
      h += `<td class="cell${on}" data-t="${esc(row.type)}" data-c="${i}"><span class="strips">${strips}</span><span class="count">${c.n}</span></td>`;
    });
    out.push(h + "</tr>");
  }
  body.innerHTML = out.join("");
  const rowOf = t => data.rows.find(r => r.type === t);
  body.onclick = e => {
    const td = e.target.closest("td.cell:not(.empty)");
    if (td) setTriggerValue("pick", `${td.dataset.t}|${td.dataset.c}`);
  };
  body.onmousemove = e => {
    const td = e.target.closest("td.cell:not(.empty)");
    if (!td) { tip.hidden = true; return; }
    const row = rowOf(td.dataset.t), i = +td.dataset.c, c = row.cells[i], page1 = i === 3 || i === 5;
    const top = c.p.slice(0, 3).map(p => `<div>${esc(p[1])}: ${num(p[2])} sold, ${p[3].toFixed(1)} showings a month${p[4] != null ? `, place ${p[4].toFixed(1)}` : ""}</div>`).join("");
    tip.innerHTML = `<b>${esc(row.type)} · ${esc(COLS[i])}</b>${c.n} products · ${num(c.units)} units sold · ${c.pm.toFixed(1)} showings a month together` +
      (page1 ? `<br>${c.low} of ${c.n} clicked under ${data.ctr}% CTR` : "") + `<div class="m" style="margin-top:4px">${top}${c.n > 3 ? "…" : ""}</div>`;
    tip.hidden = false;
    const box = root.getBoundingClientRect(), w = tip.offsetWidth, hgt = tip.offsetHeight;
    let x = e.clientX - box.left + 14, y = e.clientY - box.top + 14;
    if (x + w > box.width - 4) x = e.clientX - box.left - w - 14;
    if (e.clientY + 14 + hgt > window.innerHeight - 4) y = e.clientY - box.top - hgt - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  };
  body.onmouseleave = () => { tip.hidden = true; };
}
"""

_GRID = st.components.v2.component("houston_triage_grid", html=_HTML, css=_CSS, js=_JS)


def _num(label, fmt=N, help_=None):
    return st.column_config.NumberColumn(label, format=fmt, help=help_ or GLOSSARY.get(label))


def _txt(label, help_=None, width=None):
    return st.column_config.TextColumn(label, help=help_ or GLOSSARY.get(label), width=width)


def _version():
    with triage.closing(core.connect()) as c:
        parts = []
        for sql in ("SELECT MAX(pulled_at) FROM gsc_pulls", "SELECT value FROM meta WHERE key = 'loaded_at'",
                    "SELECT MAX(built_at) FROM sales_docs", "SELECT MAX(run_at) FROM health_runs",
                    "SELECT MAX(inspected_at) FROM url_inspections"):
            try:
                parts.append(str((c.execute(sql).fetchone() or [""])[0]))
            except Exception:                              # noqa: BLE001  (a table not built yet)
                parts.append("")
    return "|".join(parts)


@st.cache_data(show_spinner="Building the triage", ttl=1800, max_entries=6)
def _build(prop, settings_json, version):
    return triage.build(prop, json.loads(settings_json))


def data(prop, settings):
    return _build(prop, triage.settings_key(settings), _version())


# --- period and the lines ------------------------------------------------------------------------------------------
def _pick(label, options, default, key):
    try:
        got = st.segmented_control(label, options, default=default, key=key)
    except AttributeError:                                 # a Streamlit without segmented_control
        got = st.radio(label, options, index=options.index(default), horizontal=True, key=key)
    return got if got in options else default


def _settings():
    return st.session_state.get("tr_settings") or triage.load_settings()


def _keep(settings, changed):
    st.session_state["tr_settings"] = settings
    if changed:
        triage.save_settings(settings)


def period_picker(prop):
    """The shared period for the tabs below. Returns the settings (saved when changed)."""
    settings = _settings()
    left, right = st.columns([3, 2])
    with left:
        choice = _pick("Period", triage.PERIODS, settings.get("period", triage.PERIODS[0]), "tr_period")
    changed = choice != settings.get("period")
    settings["period"] = choice
    if choice == triage.PERIODS[3]:
        months = triage.months_held() or [f"{datetime.date.today().year}_01"]
        labels = {m: triage.month_label(m) for m in months}
        with right:
            a, b = st.columns(2)
            fm = a.selectbox("From", months, index=months.index(settings["from_month"]) if settings.get("from_month") in months else 0,
                             format_func=labels.get, key="tr_from")
            tm = b.selectbox("To", months, index=months.index(settings["to_month"]) if settings.get("to_month") in months else len(months) - 1,
                             format_func=labels.get, key="tr_to")
        if fm > tm:
            fm, tm = tm, fm
        changed = changed or (fm, tm) != (settings.get("from_month"), settings.get("to_month"))
        settings["from_month"], settings["to_month"] = fm, tm
    _keep(settings, changed)
    per = triage.period(prop, settings)
    if per:
        st.caption(f"{per['label']}: Search Console for these days ({per['days']} with figures; 23 Jun – 8 Sep 2026 holds none) "
                   f"and WinMENTOR for the months {triage.month_label(per['months'][0])} – {triage.month_label(per['months'][-1])}"
                   + (", the last one partial" if per['end'].day < 28 else "") + ".")
    return settings


def lines(settings, thr):
    """The five lines, on one row, always visible. Points and the sells line start at this period's quartiles."""
    a, b, c, d, e, f = st.columns([1, 1, 1, 1, 1, 1])
    new = dict(settings)
    p1 = a.number_input("Point 1: low demand under", 0.0, 100000.0, float(thr["p1"]), 1.0, key="tr_l_p1",
                        help="Showings per month. Under it the product is Dead. Q1 of all products by default.")
    p2 = b.number_input("Point 2: high demand from", 0.0, 100000.0, float(thr["p2"]), 1.0, key="tr_l_p2",
                        help="Showings per month. From it the product is High demand. Q3 of all products by default.")
    sells = c.number_input("„Sells” line (units)", 0.0, 1000000.0, float(thr["sells"]), 10.0, key="tr_l_sells",
                           help="A Dead product that sold at least this many units is „Dead, sells”. The median by default.")
    page1 = d.number_input("Page 1 = place up to", 1.0, 50.0, float(thr["page1"]), 1.0, key="tr_l_page1",
                           help="The page's weighted place, as in the rank table.")
    ctr = e.number_input("Clicked = CTR at least (%)", 0.0, 100.0, float(thr["ctr"]), 0.1, key="tr_l_ctr",
                         help="Page-1 products under it are drawn hatched.")
    with f:
        st.markdown("<div style='height:1.9em'></div>", unsafe_allow_html=True)
        if st.button("Reset to quartiles", key="tr_l_reset", help="Points back to Q1 and Q3, the sells line to the median, page 1 to 10, CTR to 1%."):
            new.update(p1=None, p2=None, sells=None, page1=10, ctr=1.0)
            for k in ("tr_l_p1", "tr_l_p2", "tr_l_sells", "tr_l_page1", "tr_l_ctr"):
                st.session_state.pop(k, None)
            _keep(new, True)
            st.rerun()
    new["p1"] = None if thr["auto"]["p1"] and p1 == float(thr["p1"]) else p1
    new["p2"] = None if thr["auto"]["p2"] and p2 == float(thr["p2"]) else p2
    new["sells"] = None if thr["auto"]["sells"] and sells == float(thr["sells"]) else sells
    new["page1"], new["ctr"] = page1, ctr
    if new != settings:
        _keep(new, True)
        st.rerun()
    auto = [k for k in ("p1", "p2", "sells") if thr["auto"][k]]
    st.caption("Demand = showings per 30 days with figures. " +
               (f"Quartiles of this period: {', '.join({'p1': 'Point 1', 'p2': 'Point 2', 'sells': 'sells line'}[k] for k in auto)}. "
                if auto else "Every line set by hand. ") + f"Page 1 = place ≤ {thr['page1']:.0f}; clicked = CTR ≥ {thr['ctr']:g}%.")
    return settings


# --- the grid and its table ----------------------------------------------------------------------------------------
def _payload(d, picked):
    rows = []
    prods = d["products"]
    for t in d["types"].itertuples(index=False):
        part = prods[prods["type"] == t.type]
        cells = []
        for i in range(len(triage.BUCKETS)):
            sub = part[part["bucket"] == i].sort_values("sold", ascending=False)
            cells.append({"n": int(len(sub)), "units": float(sub["sold"].sum()), "pm": float(sub["per_month"].sum()),
                          "low": int((~sub["clicked"]).sum()) if i in (3, 5) else 0,
                          "p": [[r.sku, r.name, float(r.sold), float(r.per_month), (None if pd.isna(r.place) else float(r.place)),
                                 bool(r.clicked)] for r in sub.itertuples(index=False)]})
        rows.append({"type": t.type, "n": int(t.products), "cells": cells})
    return {"cols": triage.BUCKETS, "groups": [["Dead", 2], ["Medium demand", 2], ["High demand", 2]],
            "rows": rows, "picked": picked or "", "ctr": f"{d['thresholds']['ctr']:g}"}


def _table(df, key):
    show = df[["name", "sold", "sold_online", "per_month", "place", "ctr", "main_search", "per_100_shown", "state",
               "page_problems", "technical_problems"]].copy()
    for col in ("place", "per_100_shown", "sold", "sold_online", "per_month", "ctr"):
        show[col] = pd.to_numeric(show[col], errors="coerce")
    show = show.rename(columns={"name": "Product", "sold": "Sold", "sold_online": "Sold online", "per_month": "Shown / month",
                                "place": "Place", "ctr": "CTR %", "main_search": "Main search", "per_100_shown": "Per 100 showings",
                                "state": "Bucket", "page_problems": "Page problems", "technical_problems": "Technical problems"})
    product_card.clickable_table(show, list(df["sku"]), key=key, hide_index=True, column_config={
        "Product": _txt("Product", "A click opens the product window.", "large"), "Sold": _num("Sold"), "Sold online": _num("Sold online"),
        "Shown / month": _num("Shown / month", "%.1f"), "Place": _num("Place", "%.1f"), "CTR %": _num("CTR %", "%.1f"),
        "Main search": _txt("Main search"), "Per 100 showings": _num("Per 100 showings", "%.1f"), "Bucket": _txt("Bucket"),
        "Page problems": _txt("Page problems", width="medium"), "Technical problems": _txt("Technical problems", width="medium")})


def _xlsx(d):
    buf = io.BytesIO()
    per, thr = d["period"], d["thresholds"]
    readme = pd.DataFrame({"Triage": [
        f"Period {per['label']}: Search Console ({per['days']} days with figures) and WinMENTOR months {per['months'][0]} .. {per['months'][-1]}.",
        f"Lines: Point 1 = {thr['p1']} showings a month, Point 2 = {thr['p2']}, sells = {thr['sells']} units, page 1 = place ≤ {thr['page1']:.0f}, "
        f"clicked = CTR ≥ {thr['ctr']}%.",
        "Buckets: " + " · ".join(triage.BUCKETS) + "; page-1 products carry „clicked” or „not clicked”.",
        "No money in this workbook. Built by Houston (triage.py) on " + datetime.date.today().isoformat() + "."]})
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        readme.to_excel(xw, sheet_name="README", index=False)
        d["products"].to_excel(xw, sheet_name="Products", index=False)
        d["types"].to_excel(xw, sheet_name="Types", index=False)
        d["flags"].drop(columns=["details"]).assign(skus=lambda x: x["skus"].map(" ".join)).to_excel(xw, sheet_name="Flags", index=False)
    return buf.getvalue()


def triage_tab(prop, settings):
    d = data(prop, settings)
    if d is None:
        st.info("Search Console holds nothing yet. Press Update on Google → Google Search Console.")
        return
    settings = lines(settings, d["thresholds"])
    picked = st.session_state.get("tr_picked", "")
    result = _GRID(key="tr_grid", data=_payload(d, picked), on_pick_change=lambda: None)
    got = getattr(result, "pick", None)
    if got and got != picked:
        st.session_state["tr_picked"] = got
        picked = got
        st.rerun()
    per = d["period"]
    st.caption(f"{len(d['products']):,} live products (toys, bottles and the grinder left out), {per['label']}. "
               "Dead = demand under Point 1; „sells” = units at or above the sells line; Medium / High = demand between the "
               "points / from Point 2; page 1 by the page's weighted place.")
    if picked and "|" in picked:
        t, col = picked.rsplit("|", 1)
        sub = d["products"][(d["products"]["type"] == t) & (d["products"]["bucket"] == int(col))].sort_values("sold", ascending=False)
        st.markdown(f"#### {t} · {triage.BUCKETS[int(col)]}: {len(sub)} product{'' if len(sub) == 1 else 's'}")
        _table(sub, "tr_table")
        st.caption("Sold = units in the period's months, every channel. Shown / month = showings per 30 days with figures. "
                   "Place = the page's weighted average place. A click on a product opens its window.")
    else:
        st.caption("Click a square for its products.")
    with st.expander("Every product in the period"):
        a, b = st.columns([2, 3])
        types = ["All types"] + list(d["types"]["type"])
        t_pick = a.selectbox("Type", types, key="tr_all_type")
        search = b.text_input("Find", key="tr_all_find", placeholder="name or SKU")
        df = d["products"]
        if t_pick != "All types":
            df = df[df["type"] == t_pick]
        if search.strip():
            q = triage.fold(search)
            df = df[df["name"].map(triage.fold).str.contains(q, regex=False) | df["sku"].str.lower().str.contains(q, regex=False)]
        _table(df, "tr_all_table")
    st.download_button("Download the triage (xlsx)", _xlsx(d), file_name=f"triage_{per['start']:%Y%m%d}-{per['end']:%Y%m%d}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="tr_xlsx")


# --- the Product page: the product's triage lines on SEO quality --------------------------------------------------------
def product_lines(sku):
    """The product's bucket, demand and problems, for the SEO quality part. Quiet when nothing can be computed."""
    try:
        import analysis
        prop = analysis.default_property()
        if not prop:
            return
        d = data(prop, _settings())
        row = triage.product_summary(d, sku)
    except Exception:                                      # noqa: BLE001  (never break the product page)
        return
    if not row:
        return
    per = d["period"]
    place = "—" if row["place"] is None or pd.isna(row["place"]) else f"{row['place']:.1f}"
    st.markdown(f"#### Triage, {per['label']}")
    st.markdown(
        f"- Bucket: **{row['state']}** · shown {row['per_month']:.1f} times a month ({row['times_shown']:,} in the period), place {place}, "
        f"CTR {row['ctr']:.1f}%" + (f" · main search „{row['main_search']}”" if row["main_search"] else "") + "  \n"
        f"- Type **{row['type']}**" + (f" ({row['variant']})" if row['variant'] else "") + f", #{int(row['rank_in_type'])} by units in its type · "
        f"Sold {row['sold']:,.0f} (online {row['sold_online']:,.0f})  \n"
        f"- Page problems: {row['page_problems'] or 'none'}  \n"
        f"- Technical problems: {row['technical_problems'] or 'none'}")


# --- Data health: the Page flags card ---------------------------------------------------------------------------------
def flags_tab():
    """One row per flag with its count and the products behind it, in the Data health card's look."""
    import analysis
    import html as _html
    import views_health
    prop = analysis.default_property()
    if not prop:
        st.info("Connect Search Console first.")
        return
    d = data(prop, _settings())
    if d is None:
        st.info("Nothing to check yet.")
        return
    flags = d["flags"]
    names = dict(zip(d["products"]["sku"], d["products"]["name"]))
    c = views_health.PALETTE[views_health.current_theme()]
    rows = []
    for grp in flags["group"].drop_duplicates():
        rows.append(f'<div class="pf-sec">{_html.escape(grp)}</div>')
        for r in flags[flags["group"] == grp].itertuples(index=False):
            n = int(r.products)
            color = c["red"]
            tip = _html.escape(triage.FLAG_TEXT.get(r.flag, ""), quote=True)
            line = (f'<span class="pf-led" style="background:{color};box-shadow:0 0 5px {color}"></span>'
                    f'<span class="pf-name">{_html.escape(r.flag)}</span><span class="pf-lead"></span>'
                    f'<span class="pf-val" style="color:{color}">{n:,}</span>')
            items = "".join(f"<tr><td>{_html.escape(str(s))}</td><td>{_html.escape(str(names.get(s, '')))}</td>"
                            f"<td>{_html.escape(str(r.details.get(s, '')))}</td></tr>" for s in r.skus)
            rows.append(f'<details class="pf-d"><summary class="pf-row" title="{tip}">{line}<span class="pf-chev">&#8250;</span></summary>'
                        f'<div class="pf-body">' + (f'<div class="pf-note">{_html.escape(triage.FLAG_TEXT.get(r.flag, ""))}</div>' if triage.FLAG_TEXT.get(r.flag) else "") +
                        f'<div class="pf-scroll"><table><thead><tr><th>SKU</th><th>Product</th><th>What was found</th></tr></thead>'
                        f'<tbody>{items}</tbody></table></div></div></details>')
    per = d["period"]
    style = views_health.card_style() if hasattr(views_health, "card_style") else \
        views_health._checklist_html(None, {}, {}).split("<div class=\"pf-card\">")[0]
    st.markdown(views_health._flat(style + f"""<div class="pf-card">
  <div class="pf-head"><b>Page flags</b><span class="pf-muted">{len(d['products']):,} products, catalogue copy and URL Inspection as held; period for the main search: {_html.escape(per['label'])}</span></div>
  {''.join(rows)}
</div>"""), unsafe_allow_html=True)
    st.caption("The same flags as the Triage tab's Page problems and Technical problems, counted per flag. Click a row to see its "
               "products. Text rules are rules.py's broken rules (the „no lapte” rule is not shown).")
