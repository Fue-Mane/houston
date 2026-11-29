"""URL Analysis (Product Analysis): Data health's pre-flight design over Search Console's URL Inspection data.

A checklist card with a light per check, red when at least one product page fails it or its data is missing; a
click on a red check lists its pages. The weekly inspection run lives here, beside the checklist. Data and checks:
url_checks.py and url_inspection.py. The colours, theme and card layout are Data health's (views_health.py).
"""
import datetime
import html
from collections import defaultdict

import streamlit as st

import analysis
import core
import url_checks
import url_inspection as ui
import views
import views_health

TITLE = "URL Analysis"


def _when(stamp):
    try:
        return datetime.datetime.strptime(stamp[:19], "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y, %H:%M")
    except (TypeError, ValueError):
        return "never"


def _checklist_html(checks, counts, by, last):
    """Data health's checklist card, for the URL checks."""
    c = views_health.PALETTE[views_health.current_theme()]
    cleared = sum(1 for k in checks if not counts.get(k["id"]))
    bar = "".join(f'<i style="background:{c["green"] if not counts.get(k["id"]) else c["red"]}"></i>' for k in checks)
    rows = []
    for g in url_checks.GROUPS:
        rows.append(f'<div class="pf-sec">{html.escape(g)}</div>')
        for k in (x for x in checks if x["group"] == g):
            n = counts.get(k["id"], 0)
            color = c["green"] if not n else c["red"]
            line = (f'<span class="pf-led" style="background:{color};box-shadow:0 0 5px {color}"></span>'
                    f'<span class="pf-name">{html.escape(k["title"])}</span><span class="pf-lead"></span>'
                    f'<span class="pf-val" style="color:{color}">{"OK" if not n else f"{n:,}"}</span>')
            tip = html.escape(k["how"], quote=True)
            if not n:
                rows.append(f'<div class="pf-row" title="{tip}">{line}<span class="pf-chev"></span></div>')
                continue
            items = "".join(f"<tr><td>{html.escape(str(s))}</td><td>{html.escape(str(pn))}</td>"
                            f"<td>{html.escape(str(d))}</td></tr>" for s, pn, d in by.get(k["id"], []))
            rows.append(f'<details class="pf-d"><summary class="pf-row" title="{tip}">{line}'
                        f'<span class="pf-chev">&#8250;</span></summary>'
                        f'<div class="pf-body"><div class="pf-note">{html.escape(k["how"])} Why it matters: '
                        f'{html.escape(k["why"])} Who fixes: {html.escape(k["fixer"])}.</div>'
                        f'<div class="pf-scroll"><table><thead><tr><th>SKU</th><th>Product</th><th>What\'s wrong</th>'
                        f'</tr></thead><tbody>{items}</tbody></table></div></div></details>')
    return f"""<style>
.pf-card {{ background:{c["card"]}; border:1px solid {c["border"]}; border-radius:10px; padding:16px 20px 12px;
           color:{c["text"]}; }}
.pf-head {{ display:flex; justify-content:space-between; align-items:baseline; gap:12px; flex-wrap:wrap; }}
.pf-head b {{ font-size:1.15rem; }}
.pf-muted {{ color:{c["muted"]}; font-size:.9rem; }}
.pf-bar {{ display:flex; gap:3px; margin:8px 0 6px; }}
.pf-bar i {{ flex:1; height:5px; border-radius:2px; }}
.pf-sec {{ color:{c["muted"]}; font-size:.8rem; margin:12px 0 2px; }}
.pf-row {{ display:flex; align-items:center; gap:10px; padding:3px 4px; border-radius:6px; }}
.pf-d > summary {{ list-style:none; cursor:pointer; }}
.pf-d > summary::-webkit-details-marker {{ display:none; }}
.pf-d > summary:hover {{ background:{c["border"]}55; }}
.pf-d[open] > summary {{ background:{c["border"]}77; }}
.pf-led {{ width:10px; height:10px; border-radius:50%; flex:0 0 10px; }}
.pf-name {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.pf-lead {{ flex:1; border-bottom:1px dotted {c["leader"]}; transform:translateY(-4px); min-width:20px; }}
.pf-val {{ min-width:48px; text-align:right; font-weight:600; font-variant-numeric:tabular-nums; }}
.pf-chev {{ width:12px; color:{c["muted"]}; display:inline-block; transition:transform .15s; }}
.pf-d[open] .pf-chev {{ transform:rotate(90deg); }}
.pf-body {{ margin:4px 0 10px 24px; }}
.pf-note {{ color:{c["muted"]}; font-size:.85rem; margin:4px 0 6px; }}
.pf-scroll {{ max-height:320px; overflow:auto; border:1px solid {c["border"]}; border-radius:6px; }}
.pf-scroll table {{ width:100%; border-collapse:collapse; font-size:.88rem; margin:0; }}
.pf-scroll th {{ position:sticky; top:0; background:{c["card"]}; color:{c["muted"]}; text-align:left; font-weight:600;
                padding:6px 10px; border-bottom:1px solid {c["border"]}; }}
.pf-scroll td {{ padding:5px 10px; border-bottom:1px solid {c["border"]}; vertical-align:top; }}
@media (prefers-reduced-motion:reduce) {{ .pf-chev {{ transition:none; }} }}
</style>
<div class="pf-card">
  <div class="pf-head"><b>Pre-flight checklist</b>
    <span class="pf-muted">{cleared} of {len(checks)} clear, last inspection {html.escape(_when(last))}</span></div>
  <div class="pf-bar">{bar}</div>
  {''.join(rows)}
</div>"""


def _run_button(prop):
    s = ui.status(prop)
    due = s["pages"] - s["fresh"]
    pressed = st.button(f"Inspect the {due:,} pages due" if due else "Every page is inspected", key="url_run",
                        type="primary", disabled=not due or core.READ_ONLY)
    if pressed:
        bar = st.progress(0.0, text="Starting")
        try:
            res = ui.run(prop, progress=lambda f, txt: bar.progress(min(max(f, 0.0), 1.0), text=txt))
        except Exception as e:                             # noqa: BLE001  (shown on the page)
            st.session_state["url_ran"] = ("error", f"Google's answer: {e}")
        else:
            text = (f"Inspected {res['inspected']:,} pages" + (f", {res['errors']} refused" if res["errors"] else "")
                    + f". {res['left']:,} still due.")
            st.session_state["url_ran"] = ("warning", f"{text} {res['stopped']}") if res["stopped"] else ("success", text)
        st.rerun()
    st.caption(f"{s['fresh']:,} of {s['pages']:,} product pages inspected in the last 7 days. Used today: "
               f"{s['today']:,} of {ui.DAY_LIMIT:,}. Last inspection: {_when(s['last'])}.")
    st.caption("Press once a week. Google allows 2,000 inspections a day and 600 a minute; Houston asks once per "
               "page, so all pages take some minutes. Leaving the page stops the run, and the next press carries on "
               "with the pages still due. Point at a check to see what it looks at. Click a red check to see its "
               "pages.")


def _check_explanations(checks):
    for group in url_checks.GROUPS:
        st.markdown(f"<h3><u>{group}</u></h3>", unsafe_allow_html=True)
        for check in (item for item in checks if item["group"] == group):
            st.markdown(f"##### {check['title']}")
            st.markdown(check["how"])
            st.caption(f"Why it matters: {check['why']} · Who fixes it: {check['fixer']}")


def page_url_analysis():
    st.header(TITLE)
    st.caption("Pre-flight checks on Google's view of every product page, from Search Console's URL Inspection. A "
               "green light means nothing was found; a red light means at least one page has the problem, or its "
               "data is missing. Houston fixes nothing itself: a problem disappears once it is fixed and the page is "
               "inspected again.")
    prop = analysis.default_property()
    if not prop:
        st.markdown(f"Connect {views.google_label('search_console')} first: Google → "
                    f"{views.google_label('search_console')}.", unsafe_allow_html=True)
        return
    ran = st.session_state.pop("url_ran", None)
    if ran:
        getattr(st, ran[0])(ran[1])
    checks, found = url_checks.checklist(prop)
    by = defaultdict(list)
    for cid, sku, product, detail in found:
        by[cid].append((sku, product, detail))
    counts = url_checks.counts(checks, found)
    last = ui.status(prop)["last"]
    tab_check, tab_how = st.tabs(["Pre-flight", "How each check works"])
    with tab_check:
        left, right = st.columns([3, 1])
        with left:
            st.markdown(views_health._flat(_checklist_html(checks, counts, by, last)), unsafe_allow_html=True)
        with right:
            _run_button(prop)
    with tab_how:
        st.caption("What each check looks at, in plain words. Data Houston holds says whether Houston has a fresh "
                   "answer from Google for each page; the other groups are what Google decided, read from the newest "
                   "answer. Rich results get one row per field Google says is missing, so each problem is counted "
                   "once. Canonical and rich-result checks look only at pages in the index.")
        _check_explanations(checks)
