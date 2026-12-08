"""Product Analysis, Phase C: how the blocks look on each product's page, and the eMAG Marketplace list on the
Overview. Data and rules: product_blocks.py.

The chain is one chart: a panel per step of the path, each with its own scale, this year's weeks as a green line
with the values written on it and the same weeks a year earlier as a grey dashed line. Above it, one card per step
with the period's total and the change against a year earlier. Every block names its period at the top."""
import datetime

import altair as alt
import pandas as pd
import streamlit as st

import analysis
import changes_reading as cr
import channels
import core
import product_blocks as pb
import product_card
import rules
import url_inspection as ui
import views
import views_triage
import winmentor as wm

N = "%,.0f"
GREEN, GREY = "#2fb36b", "#9aa0a6"
WIDTH = 1050
# (column, title, number format, lower is better)
STEPS = [("searched", "Searched on biomania.ro", ",.0f", False),
         ("impressions", "Shown in Google (impressions)", ",.0f", False),
         ("clicks", "Clicks from Google", ",.0f", False),
         ("ctr", "Clicks per 100 impressions (CTR %)", ".1f", False),
         ("position", "Position in Google (1 = top)", ".1f", True),
         ("viewed", "Viewed on biomania.ro", ",.0f", False),
         ("added", "Units added to cart", ",.0f", False),
         ("bought", "Units bought", ",.0f", False),
         ("units", "Units sold on the website (WinMENTOR)", ",.0f", False)]


def _num(label=None, fmt=N):
    return st.column_config.NumberColumn(label, format=fmt) if label else st.column_config.NumberColumn(format=fmt)


@st.cache_data(show_spinner=False, ttl=900, max_entries=16)
def _chain(prop, sku, version):
    return pb.chain(prop, sku)


@st.cache_data(show_spinner=False, ttl=900, max_entries=4)
def _marketplace(version):
    return pb.marketplace_only()


def _version():
    """Changes when new Google, catalogue or WinMENTOR data arrives."""
    with views.closing_conn() as c:
        parts = []
        for sql in ("SELECT MAX(pulled_at) FROM gsc_pulls", "SELECT MAX(pulled_at) FROM ga4_pulls",
                    "SELECT value FROM meta WHERE key = 'loaded_at'", "SELECT MAX(built_at) FROM sales_docs"):
            try:
                parts.append(str((c.execute(sql).fetchone() or [""])[0]))
            except Exception:                              # noqa: BLE001  (a table not built yet)
                parts.append("")
    return "|".join(parts)


def _day(d):
    return f"{d.day} {d:%b %Y}"


# --- 1. the chain ------------------------------------------------------------------------------------------------
def _totals(df):
    """The period's figure per step: sums for counts, CTR from the sums, position weighted by impressions."""
    out = {}
    for k in ("searched", "impressions", "clicks", "viewed", "added", "bought", "units"):
        out[k] = df[k].sum() if df[k].notna().any() else None
    both = df.dropna(subset=["impressions", "position"])
    out["ctr"] = out["clicks"] / out["impressions"] * 100 if out.get("impressions") else None
    out["position"] = (both["position"] * both["impressions"]).sum() / both["impressions"].sum() \
        if not both.empty and both["impressions"].sum() else None
    return out


def _card(col, title, now, before, fmt, lower_is_better):
    if now is None:
        col.metric(title, "—", help="Not held for these weeks yet.")
        return
    value = f"{now:{fmt}}" + (" %" if fmt == ".1f" and "CTR" in title else "")
    if before is None:
        col.metric(title, value, help="No figures for the same weeks a year earlier.")
        return
    diff = now - before
    if fmt == ".1f":
        delta = f"{diff:+.1f} against {before:.1f} a year earlier"
    else:
        delta = f"{diff:+,.0f} against {before:,.0f} a year earlier"
    col.metric(title, value, delta=delta, delta_color="off" if not diff else "inverse" if lower_is_better else "normal")


MARK_COLOURS = {"Our change": "#f5c542", "Google update": "#e45756", "Data": "#8ab4f8"}


def chain_marks(sku, notes):
    """Markers for the chain's weeks: this product's changes (site-wide ones included), Google updates and data
    notes (tracking). DataFrame week (label), day, kind, note."""
    first, last = notes["from"], notes["to"]
    rows = [(e["day"], "Our change", f"{e['types'] or 'Change'}: {e['what'][:120]}") for e in cr.events(sku)
            if first <= e["day"] <= last]
    try:
        import notes as chart_notes
        n = chart_notes.for_chart(first.isoformat(), last.isoformat(), ["Website"])
        rows += [(datetime.date.fromisoformat(d), k, txt) for d, k, txt in zip(n["day"], n["kind"], n["note"])
                 if k in ("Google update", "Data")]
    except Exception:                                      # noqa: BLE001  (no notes table yet)
        pass
    out = []
    for day, kind, txt in rows:
        monday = day - datetime.timedelta(days=day.weekday())
        out.append({"week": f"{monday.day} {monday:%b}", "day": _day(day), "kind": kind, "note": txt})
    return pd.DataFrame(out, columns=["week", "day", "kind", "note"])


def chain_chart(now, before, notes, marks=None):
    """The chain as one Altair chart (a panel per step), or None when there is nothing to draw."""
    labels = [f"{w.day} {w:%b}" for w in now["week"]]
    this_year = f"{notes['from'].day} {notes['from']:%b} – {notes['to'].day} {notes['to']:%b %Y}"
    a_year = f"Same weeks a year earlier ({notes['from_before'].day} {notes['from_before']:%b} – " \
             f"{notes['to_before'].day} {notes['to_before']:%b %Y})"
    rows = []
    for i, label in enumerate(labels):
        for series, df in ((this_year, now), (a_year, before)):
            r = df.iloc[i]
            for key, *_ in STEPS:
                v = r[key]
                if v is not None and not pd.isna(v):
                    rows.append({"step": key, "week": label, "series": series, "value": float(v),
                                 "day": _day(r["week"])})
    long = pd.DataFrame(rows, columns=["step", "week", "series", "value", "day"])
    colour = alt.Color("series:N", title=None, scale=alt.Scale(domain=[this_year, a_year], range=[GREEN, GREY]),
                       legend=alt.Legend(orient="top", labelFontSize=13, symbolStrokeWidth=3, labelLimit=700))
    dash = alt.StrokeDash("series:N", scale=alt.Scale(domain=[this_year, a_year], range=[[1, 0], [6, 4]]), legend=None)
    panels = []
    for key, title, fmt, lower in STEPS:
        d = long[long["step"] == key]
        if d.empty:
            continue
        top = float(d["value"].max())
        whole = fmt == ",.0f" and top <= 6                 # small counts: one tick per whole number
        axis = alt.Axis(format=fmt, labelFontSize=11, **({"values": list(range(0, int(top) + 2))} if whole else
                                                          {"tickCount": 4}))
        base = alt.Chart(d).encode(
            x=alt.X("week:N", sort=labels, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=12)),
            y=alt.Y("value:Q", title=None, axis=axis,
                    scale=alt.Scale(reverse=True, domain=[1, max(top * 1.15, 5)]) if lower else
                    alt.Scale(domain=[0, (int(top) + 1) if whole else top * 1.18])),
            color=colour, strokeDash=dash,
            tooltip=[alt.Tooltip("series:N", title="Period"), alt.Tooltip("day:N", title="Week from"),
                     alt.Tooltip("value:Q", title=title, format=fmt)])
        line = base.mark_line(strokeWidth=3, point=alt.OverlayMarkDef(size=60, filled=True))
        text = base.transform_filter(alt.datum.series == this_year).mark_text(      # better is up: labels below
            dy=16 if lower else -14, fontSize=13, fontWeight="bold").encode(text=alt.Text("value:Q", format=fmt))
        layers = [line, text]
        if marks is not None and not marks.empty:
            layers.insert(0, alt.Chart(marks).mark_rule(strokeWidth=2, strokeDash=[3, 3], opacity=0.9).encode(
                x=alt.X("week:N", sort=labels),
                color=alt.Color("kind:N", scale=alt.Scale(domain=list(MARK_COLOURS), range=list(MARK_COLOURS.values())),
                                legend=alt.Legend(title="Markers", orient="top", labelFontSize=13)),
                tooltip=[alt.Tooltip("day:N", title="Date"), alt.Tooltip("kind:N", title="What"),
                         alt.Tooltip("note:N", title="Note")]))
        panels.append(alt.layer(*layers).properties(
            width=WIDTH, height=130, title=alt.TitleParams(title, anchor="start", fontSize=15, dy=-4)))
    return alt.vconcat(*panels, spacing=26).resolve_scale(y="independent", color="independent") if panels else None


def chain(sku, rec, r):
    prop = analysis.default_property()
    if not prop:
        st.markdown(f"Connect {views.google_label('search_console')} first.", unsafe_allow_html=True)
        return
    now, before, notes = _chain(prop, sku, _version())
    if now.empty:
        st.info("No complete week since Monday 14 Sep 2026 yet.")
        return
    st.markdown(f"#### {_day(notes['from'])} – {_day(notes['to'])}, against the same weeks a year earlier "
                f"({_day(notes['from_before'])} – {_day(notes['to_before'])})")
    mains = notes.get("main_searches") or []
    st.markdown("**Main searches:** " + (", ".join(f"„{q}” ({i:,} impressions)" for q, i in mains) if mains else
                                         "no Google search showed this page in these weeks."))
    stock = r.get("stock")
    f = notes["facts"]
    st.markdown((f"**Stock now:** {stock:,.0f}" if stock is not None else "**Stock now:** not found in WinMENTOR") +
                (" (WinMENTOR's singles: this is a pack)" if (f.get("pack_of") or 1) > 1 else "") +
                (", in stock online" if r.get("online_in_stock") else ", out of stock online" if r else ""))
    t_now, t_before = _totals(now), _totals(before)
    for row in (STEPS[:5], STEPS[5:]):
        cols = st.columns(len(row))
        for col, (key, title, fmt, lower) in zip(cols, row):
            _card(col, title, t_now.get(key), t_before.get(key), fmt, lower)
    import views_types
    views_types.in_chain(rec, notes)
    marks = chain_marks(sku, notes)
    chart = chain_chart(now, before, notes, marks)
    if chart is not None:
        st.altair_chart(chart, width="content")
    if not marks.empty:
        st.caption("Markers, dotted lines on the week they fall in: " + "; ".join(
            f"{m['day']}, {m['kind'].lower()}: {m['note']}" for m in marks.to_dict("records")) + ".")
    with st.expander("The same figures week by week, in numbers"):
        table = now.assign(Week=[f"{w.day} {w:%b %Y}" for w in now["week"]]).drop(columns=["week"])
        table_before = before.assign(Week=[f"{w.day} {w:%b %Y}" for w in before["week"]]).drop(columns=["week"])
        config = {"Week": st.column_config.TextColumn("Week from"),
                  **{k: _num(t, "%.1f" if f_ == ".1f" else N) for k, t, f_, _ in STEPS}}
        cols = ["Week"] + [k for k, *_ in STEPS]
        st.dataframe(table[cols], hide_index=True, column_config=config)
        st.dataframe(table_before[cols], hide_index=True, column_config=config)
    held = notes.get("ga4_items_ro") or (None, None)
    st.caption(
        "Searched on biomania.ro: Google Analytics site searches whose words include all the words of a main search. "
        "Shown, clicks, CTR and position: Search Console, this product's page. Viewed, units added to cart and units "
        "bought: Google Analytics, visitors in Romania only" +
        (f", to {_day(datetime.date.fromisoformat(held[1]))}" if held[1] else ", after the next Analytics Update") +
        "; added and bought count units, so one visitor adding six bottles counts six. Units sold on the website: "
        "WinMENTOR invoices" + (f", to {_day(notes['sales_to'])}" if notes.get("sales_to") else "") +
        ". A step with no line for a week isn't held for that whole week. Search Console has nothing for "
        "23 Jun – 8 Sep 2026, so the weeks start on 14 Sep.")


# --- 3. eMAG Marketplace against the website ---------------------------------------------------------------------
def emag_and_website(sku, rec, r):
    df, prices, months = pb.channels_compared(sku)
    f = pb.product_facts(sku)
    if not months:
        st.info("No WinMENTOR sales yet.")
        return
    period = pb.months_text(months)
    st.markdown(f"#### {period}: the 12 full months to the newest WinMENTOR load")
    if not f["wm_code"]:
        st.info("This product has no WinMENTOR code, so its sales can't be looked up.")
        return
    a, b, c = st.columns(3)
    for col, ch in ((a, channels.WEBSITE), (b, channels.MARKETPLACE)):
        units, price = prices.get(ch, (0, None))
        col.metric(f"{ch}, units sold", f"{units:,.0f}",
                   help="Average price on the invoices, without VAT" if price else None)
        col.markdown(f"Average invoice price: **{price:,.2f} lei** without VAT" if price else "No sale in these months.")
    last = pb.last_sale(f["wm_code"], channels.WEBSITE)
    c.metric("Last sale on the website", _day(last) if last else "never")
    every = pb.all_channels(f["wm_code"], months)
    if every:
        total = sum(every.values())
        chan = pd.DataFrame([{"Channel": k, "Units": v, "Share": v / total} for k, v in
                             sorted(every.items(), key=lambda kv: -kv[1])])
        st.markdown(f"**Every channel, {period}: {total:,.0f} units**")
        bars = alt.Chart(chan).encode(
            y=alt.Y("Channel:N", sort="-x", title=None, axis=alt.Axis(labelFontSize=13)),
            x=alt.X("Units:Q", title=None, axis=alt.Axis(format=",.0f")),
            color=alt.condition(alt.FieldOneOfPredicate("Channel", [channels.WEBSITE, channels.MARKETPLACE]),
                                alt.value(GREEN), alt.value(GREY)),
            tooltip=["Channel", alt.Tooltip("Units:Q", format=",.0f"), alt.Tooltip("Share:Q", format=".0%")])
        st.altair_chart(alt.layer(bars.mark_bar(), bars.mark_text(align="left", dx=4, fontSize=13).encode(
            text=alt.Text("Units:Q", format=",.0f"))).properties(width=WIDTH, height=34 * len(chan) + 10),
            width="content")
    if not df.empty:
        long = df.melt(id_vars="month", var_name="Channel", value_name="Units")
        long["Month"] = [wm.month_label(m) for m in long["month"]]
        order = [wm.month_label(m) for m in df["month"]]
        st.markdown(f"**Website and eMAG Marketplace, month by month, {period}**")
        grouped = alt.Chart(long).mark_bar().encode(
            x=alt.X("Month:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=12)),
            xOffset=alt.XOffset("Channel:N"),
            y=alt.Y("Units:Q", title=None, axis=alt.Axis(format=",.0f")),
            color=alt.Color("Channel:N", title=None, scale=alt.Scale(domain=[channels.WEBSITE, channels.MARKETPLACE],
                                                                      range=[GREEN, "#f58518"]),
                            legend=alt.Legend(orient="top", labelFontSize=13)),
            tooltip=["Month", "Channel", alt.Tooltip("Units:Q", format=",.0f")])
        st.altair_chart(grouped.properties(width=WIDTH, height=260), width="content")
    st.caption("WinMENTOR invoices, without samples and donations. Website and eMAG Marketplace are the same kind of "
               "buyer, people shopping online. For a pack, units are WinMENTOR's singles.")


def marketplace_only():
    """For the Overview: products that sell on eMAG Marketplace but hardly on the website."""
    df, months = _marketplace(_version())
    st.subheader(f"Sold on eMAG Marketplace, hardly on the website ({pb.months_text(months)})" if months else
                 "Sold on eMAG Marketplace, hardly on the website")
    if df.empty:
        st.caption("None in these months." if months else "No WinMENTOR sales yet.")
        return
    shown = df[["SKU", "Product", "marketplace", "website", "price_marketplace", "price_website"]]
    product_card.clickable_table(shown, list(df["sku"]), key="pa_marketplace", hide_index=True, column_config={
        "marketplace": _num("eMAG Marketplace units"), "website": _num("Website units"),
        "price_marketplace": _num("Price on eMAG Marketplace", "%.2f"), "price_website": _num("Price on the website", "%.2f")})
    st.caption("At least 10 units on eMAG Marketplace and at most a quarter of that on the website, in the 12 full "
               "months named above. Average prices on the invoices, lei without VAT. A click opens the product's window.")


# --- 4. bought together ------------------------------------------------------------------------------------------
THIN = 5          # fewer orders with both than this: coincidence rather than a pattern (a rule of thumb)


def bought_together(sku, rec, r):
    df, orders, months = pb.bought_together(sku)
    if not months:
        st.info("No WinMENTOR sales yet.")
        return
    st.markdown(f"#### {pb.months_text(months)}: {orders:,} website and eMAG Marketplace orders had this product")
    if df.empty:
        st.info("No other product was in two or more of those orders.")
        return
    top = int(df["Orders with both"].max())
    first = df.iloc[0]
    share = first["% of the product's orders"]
    st.markdown(f"How to read it: of the {orders:,} orders with this product, **{int(first['Orders with both'])}** also "
                f"had **{first['Also bought']}**, which is {share:.0f}%. Each row is one other product, counted the "
                "same way.")
    if top < THIN:
        st.info(f"Too few to call a pattern: no product was in more than {top} of these {orders:,} orders. Pairs that "
                f"show up in {THIN} orders or more are worth a bundle or a related-product link.")
    shown = df[["Also bought", "Orders with both", "% of the product's orders"]]
    product_card.clickable_table(shown, list(df["also_sku"]), key=f"pa_together_{sku}", hide_index=True,
                                 column_config={"Orders with both": _num("Orders with both products"),
                                                "% of the product's orders": _num("% of this product's orders", "%.0f")})
    st.caption("Website and eMAG Marketplace orders only: those are baskets of people shopping online. BEBETEI and B2B "
               "invoices are shops restocking, not baskets. The same count as Sales > Website, Bought together, for "
               "this product only; orders with more than 30 products are left out. To act on a strong pair: Edit in "
               "Catalogue, tab Related, or build a bundle. A click on a product opens its window.")


# --- 5. seasons --------------------------------------------------------------------------------------------------
CHANNEL_COLOURS = {channels.BEBETEI: "#b279a2", channels.WHOLESALE: "#e45756", channels.B2B: "#72b7b2",
                   channels.MARKETPLACE: "#f58518", channels.WEBSITE: GREEN, channels.OFFLINE: "#bab0ac",
                   channels.UNKNOWN: "#79706e"}


def seasons(sku, rec, r):
    df, months = pb.monthly_by_channel(sku)
    if df.empty:
        st.info("No sales of this product in WinMENTOR in the last three years." if months else "No WinMENTOR sales yet.")
        return
    total = df["units"].sum()
    st.markdown(f"#### Units sold per month, every channel, {pb.months_text(months)}: {total:,.0f} in all")
    labels = {m: f"{wm.month_label(m)}" for m in months}
    order = [labels[m] for m in months]
    present = [ch for ch in pb.CHANNEL_ORDER if ch in set(df["channel"])] + \
        sorted(set(df["channel"]) - set(pb.CHANNEL_ORDER))
    long = df.assign(Month=df["month"].map(labels), rank=df["channel"].map({ch: i for i, ch in enumerate(present)}))
    totals = long.groupby("Month", as_index=False)["units"].sum()
    colour = alt.Color("channel:N", title=None, sort=present,
                       scale=alt.Scale(domain=present, range=[CHANNEL_COLOURS.get(ch, GREY) for ch in present]),
                       legend=alt.Legend(orient="top", labelFontSize=13, columns=len(present)))
    x = alt.X("Month:N", sort=order, title=None, axis=alt.Axis(labelAngle=-45, labelFontSize=11))
    bars = alt.Chart(long).mark_bar().encode(
        x=x, y=alt.Y("units:Q", stack="zero", title="Units", axis=alt.Axis(format=",.0f")), color=colour,
        order=alt.Order("rank:Q", sort="ascending"),
        tooltip=[alt.Tooltip("Month:N"), alt.Tooltip("channel:N", title="Channel"),
                 alt.Tooltip("units:Q", title="Units", format=",.0f")])
    tops = alt.Chart(totals).mark_text(dy=-8, fontSize=11, fontWeight="bold").encode(
        x=x, y=alt.Y("units:Q"), text=alt.Text("units:Q", format=",.0f"))
    st.altair_chart(alt.layer(bars, tops).properties(width=WIDTH, height=380), width="content")
    st.caption("WinMENTOR invoices, without samples and donations; the newest 36 full months, from the product's first "
               "sale in them. BEBETEI, eMAG wholesale and B2B are shops' orders, which can come before the season "
               "itself; eMAG Marketplace and the website are people buying. The number on a bar is the month's total.")


# --- 7. SEO quality: our rules and Google's view -----------------------------------------------------------------
def _when(dt):
    return f"{dt.day} {dt:%b %Y}, {dt:%H:%M}" if dt else "not seen"


def seo_quality(sku, rec, r):
    views_triage.product_lines(sku)
    rows = rules.check(sku, rec)
    broken = [x for x in rows if x["status"] == rules.BREAKS]
    to_check = [x for x in rows if x["status"] == rules.CHECK]
    kept = [x for x in rows if x["status"] == rules.OK]
    st.markdown(f"#### Our rules: {len(broken)} broken, {len(to_check)} to check, {len(kept)} kept")
    config = {"status": st.column_config.TextColumn("Status"), "rule": st.column_config.TextColumn("Rule"),
              "detail": st.column_config.TextColumn("What Houston found", width="large"),
              "source": st.column_config.TextColumn("Where the rule comes from")}
    if broken or to_check:
        st.dataframe(pd.DataFrame(broken + to_check)[["status", "rule", "detail", "source"]], hide_index=True,
                     column_config=config)
    else:
        st.success("This product keeps every rule Houston checks.")
    if kept:
        with st.expander(f"The {len(kept)} rules it keeps"):
            st.dataframe(pd.DataFrame(kept)[["rule", "detail", "source"]], hide_index=True, column_config=config)
    st.caption("The naming and meta rules of the 27 and 30 Sep session logs, the claim rules of work plan 5.1 and the "
               "content audit's checks. Name and meta fields are read as they stand in the catalogue copy. Fix them "
               "with Edit (above) or Edit in Catalogue.")

    st.markdown("#### Google's view (URL Inspection)")
    prop = analysis.default_property()
    path = (rec.get("url_path") or (f"{rec['url_key']}.html" if rec.get("url_key") else "")).strip("/")
    url = ui.SITE + path if path else ""
    last = ui.latest(sku)
    if url and not core.READ_ONLY and st.button("Inspect this page now", key=f"pa_inspect_{sku}"):
        try:
            with st.spinner("Asking Google"):
                ui.inspect_one(prop, sku, url)
            last = ui.latest(sku)
        except Exception as e:                             # noqa: BLE001  (shown on the page)
            st.error(f"Google's answer: {e}")
    if not last:
        st.info("Not inspected yet. Press Inspect this page now, or run the weekly inspection on Product Analysis > "
                "URL Analysis.")
        return
    a, b, c, d = st.columns(4)
    a.metric("In Google's index", "Yes" if last["verdict"] == "PASS" else "No" if last["verdict"] else "—",
             help=last["coverage_state"] or None)
    a.caption(last["coverage_state"] or "")
    visit = ui.crawl_local(last["last_crawl"])
    b.metric("Google's last visit", f"{visit.day} {visit:%b %Y}" if visit else "—")
    b.caption((f"{visit:%H:%M}, " if visit else "") + (last["crawled_as"] or "").lower().replace("mobile", "as a phone")
              .replace("desktop", "as a computer"))
    same = (last["google_canonical"] or "").rstrip("/") == (last["user_canonical"] or "").rstrip("/")
    c.metric("Canonical", "Same as ours" if same and last["google_canonical"] else
             "Google chose another" if last["google_canonical"] else "—")
    if last["google_canonical"] and not same:
        c.caption(f"Google: {last['google_canonical']}; ours: {last['user_canonical'] or 'none declared'}")
    items = []
    try:
        import json
        items = json.loads(last["rich_items"] or "[]")
    except ValueError:
        items = []
    issues = [(i["type"], x["severity"], x["message"]) for i in items for it in i.get("items", [])
              for x in it.get("issues", [])]
    d.metric("Rich results", ", ".join(dict.fromkeys(i["type"] for i in items)) or "None found")
    d.caption(f"{len(issues)} issue{'s' if len(issues) != 1 else ''}" if items else "")
    if issues:
        st.dataframe(pd.DataFrame(sorted(set(issues)), columns=["Rich result", "Severity", "What Google says"]),
                     hide_index=True)
    st.caption(f"Inspected {last['inspected_at'][:16]}. " +
               (f"[The same inspection in Search Console]({last['link']}). " if last["link"] else "") +
               "Google's last visit is the latest one at the time of the inspection; the weekly run builds the "
               "history that Did our changes work reads.")
    seen = ui.visits(sku)
    if seen:
        with st.expander(f"Google's visits seen so far ({len(seen)})"):
            st.markdown("\n".join(f"- {_when(v)}" for v in reversed(seen)))


def inspection_box():
    """Moved to Product Analysis > URL Analysis (views_url.py). Kept so an older views_analysis.py still runs."""
    return


# --- 9. did our changes work ---------------------------------------------------------------------------------------
def _fmt(v, kind):
    if v is None:
        return "—"
    return f"{v:.1f}" if kind in ("ctr", "position") else f"{v:,.1f}" if v < 100 else f"{v:,.0f}"


MARK_TEXT = {"Win": "✓ Win", "No win": "No win", "Not judged": "Not judged"}


def changes_worked(sku, rec, r):
    prop = analysis.default_property()
    st.markdown("#### Did our changes work")
    if not prop:
        st.caption("Connect Search Console first.")
        return
    events = cr.events(sku)
    if not events:
        st.info("No change recorded for this product yet. Pushes from Review and push and entries in Change log > "
                "Made by hand appear here, whole-site entries included.")
        return
    for e in events[:12]:
        rd = cr.reading(prop, sku, e, events)
        with st.container(border=True):
            st.markdown(f"**{_day(e['day'])}** · {e['sources']} · {e['types'] or 'Change'}: {e['what'][:240]}")
            if e["prediction"]:
                st.markdown(f"Prediction: _{e['prediction']}_")
            if not rd["visit"]:
                last = ui.latest(sku)
                st.warning("Waiting for Google's first visit after this change, which starts the clock. " +
                           (f"The last inspection, on {last['inspected_at'][:10]}, saw Google's last visit on "
                            f"{_when(ui.crawl_local(last['last_crawl']))}." if last else
                            "This page hasn't been inspected yet: run the weekly inspection on Product Analysis > "
                            "URL Analysis."))
            else:
                n = rd["after"]["weeks"]
                st.markdown(f"Google's first visit seen after it: **{_when(rd['visit'])}**. "
                            + (f"Result weeks held so far: **{n} of {cr.WEEKS}**" + (" (provisional)" if n < cr.WEEKS else "")
                               if n else "No result week is in Search Console yet."))
            b, a, by, ay = rd["before"], rd["after"], rd["before_year"], rd["after_year"]
            marks = rd["marks"] or {}
            so_far = " (so far)" if marks.get("provisional") else ""
            main = f"Position on „{rd['main']}”" if rd["main"] else "Position on the main search"
            rows = []
            for key, label in (("impressions", "Impressions a week"), ("clicks", "Clicks a week"), ("ctr", "CTR %"),
                               ("position", main)):
                rows.append({"": label, "Before": _fmt(b.get(key), key),
                             "After": _fmt(a.get(key), key) if rd["after_weeks"] else "—",
                             "Mark": (MARK_TEXT.get(marks.get(key), "—") + (so_far if marks.get(key) in MARK_TEXT and
                                                                              marks.get(key) != "Not judged" else ""))
                             if key != "clicks" else "",
                             "Same weeks a year earlier": f"{_fmt(by.get(key), key)} → {_fmt(ay.get(key), key)}"
                             if rd["after_weeks"] else _fmt(by.get(key), key)})
            base = rd["base_weeks"]
            before_label = f"Before: {b['weeks']} of {cr.WEEKS} weeks, {_day(base[0])} – " \
                           f"{_day(base[-1] + datetime.timedelta(days=6))}"
            after_label = (f"After: {a['weeks']} of {cr.WEEKS} weeks, from {_day(rd['after_weeks'][0])}"
                           if rd["after_weeks"] else "After")
            st.dataframe(pd.DataFrame(rows).rename(columns={"Before": before_label, "After": after_label}),
                         hide_index=True)
            notes_ = []
            if b["weeks"] < cr.WEEKS:
                notes_.append(f"Only {b['weeks']} of the {cr.WEEKS} weeks before are held (Search Console has nothing "
                              "for 23 Jun – 8 Sep 2026).")
            if rd["mixed"]:
                notes_.append("Mixed: other changes in these weeks, " + "; ".join(
                    f"{_day(m['day'])} ({m['types'] or 'change'})" for m in rd["mixed"][:6]) + ".")
            if notes_:
                st.caption(" ".join(notes_))
    st.caption(f"The clock starts at Google's first visit seen after the change, not at the change: a new name or "
               f"description shows only once Google has re-read the page. The visit comes from the weekly URL "
               f"Inspection run, so it can be seen up to a week late. Before: the {cr.WEEKS} full weeks before the "
               f"week of the change. After: the {cr.WEEKS} full weeks after the week of the visit. A win: impressions "
               f"+1,000 over the 8 weeks for a product with more than {cr.BIG} a week before (doubled for the rest); "
               f"CTR {cr.CTR_GAIN:.0f} points better, judged only with {cr.CTR_MIN} impressions or more in each "
               f"period; {cr.POSITION_GAIN:.0f} places better on the main search. Small effects won't show: the A/A "
               "test of 30 Oct put the noise at about +33%.")
