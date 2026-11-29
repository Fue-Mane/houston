"""Stock and orders pages: Order list (one supplier's products, prediction, suggestion and the Order, editable in
Houston or in an Excel file) and Suppliers (who each product is ordered from). Rules in order_list.py and
order_firms.py. Words (Stefan, 6 Nov 2026): brand <- producer <- supplier."""
import datetime
import hashlib
from collections import Counter
from contextlib import closing

import pandas as pd
import streamlit as st

import health
import order_firms
import order_list as ol
import winmentor as wm

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# --- shared ------------------------------------------------------------------------------------------
def _fresh():
    """The pages read the joined product list and the sales channels, which a pre-flight run rebuilds. Run one first
    when WinMENTOR or catalogue data arrived after the last run (as the Data pages do)."""
    try:
        run, newest = health.last_run(), health.newest_data()
    except Exception:                                    # noqa: BLE001  (the page still shows what it has)
        return
    if not run or (newest and newest > (run.get("run_at") or "")):
        with st.spinner("New WinMENTOR or catalogue data since the last pre-flight run: running the checks first"):
            health.rebuild_quietly("Order list")


def _age_warning(run_at):
    """As on the WinMENTOR page: warn when the newest delivery is more than a working day old."""
    if not run_at:
        return
    when = datetime.datetime.fromisoformat(run_at[:19])
    days = (datetime.date.today() - when.date()).days
    working = sum(1 for i in range(1, days + 1) if (when.date() + datetime.timedelta(days=i)).weekday() < 5)
    if working > 1:
        st.warning(f"The newest WinMENTOR delivery is from {when:%d %b %Y %H:%M}, {working} working days ago. "
                   "Check the courier on the office PC (C:\\ProgramData\\Houston\\export.log).")


def _version(c):
    a = c.execute("SELECT MAX(loaded_at) FROM wm_files WHERE status = 'loaded'").fetchone()[0] \
        if ol._has(c, "wm_files") else ""
    b = c.execute("SELECT MAX(built_at) FROM sales_docs").fetchone()[0] if ol._has(c, "sales_docs") else ""
    return f"{a}|{b}"


@st.cache_data(show_spinner=False, max_entries=4)
def _sales(version, first, last):
    """Units per WinMENTOR SKU and month, counted once per WinMENTOR load (version)."""
    with closing(ol.connect()) as c:
        return ol.sales_by_code(c, first, last)


def _flash(key):
    msg = st.session_state.pop(key, None)
    if msg:
        st.success(msg)


def _bump(key):
    st.session_state[key] = st.session_state.get(key, 0) + 1


def _load():
    with closing(ol.connect()) as c:
        return {"m": order_firms.load(c), "products": ol.live_products(c), "day": ol.stock_day(c),
                "version": _version(c)}


def _as_list(v):
    """A Supplier cell's value as a list of names (the editor can return a list, an array, None or NaN)."""
    if v is None:
        return []
    if hasattr(v, "tolist") and not isinstance(v, str):
        v = v.tolist()
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if x is not None and str(x).strip()]
    if isinstance(v, str):
        return [v.strip()] if v.strip() else []
    return []


# --- Order list ------------------------------------------------------------------------------------
def _pct(v):
    return "" if v is None else f"{v * 100:+.0f}%"


def _height(n, most=560):
    """A table's height: its rows, up to `most` pixels (then it scrolls)."""
    return min(most, 35 * (n + 1) + 3)


def _ticked(v):
    """A checkbox cell's value as True/False (the editor can return a bool, a numpy bool, None or NaN)."""
    try:
        return bool(v) and not pd.isna(v)
    except (TypeError, ValueError):
        return False


EDITABLE = ("open", "order", "note")         # the Open tick (opens the product window) and the two a person sets


def _frame(rows, p):
    """The table: an Open tick, then the columns in order_list.columns' order (the Excel file's, without the months)."""
    ids = [c[0] for c in ol.columns(p, months=False)]
    heads = {c[0]: c[2] for c in ol.columns(p, months=False)}
    values = {"vs": lambda r: _pct(r["vs_last_year"]), "order": lambda r: float(r["order"] or 0),
              "note": lambda r: r["note"] or "", "also": lambda r: r["also_from"] or "",
              "ean": lambda r: r["ean"] or "", "info": lambda r: r["info"] or ""}
    plain = {"sku": "sku", "name": "name", "total": "total", "avg": "avg", "predicted": "predicted",
             "cover_ly": "cover_ly", "stock": "stock", "suggested": "suggested"}
    df = pd.DataFrame([{"open": False, **{i: values[i](r) if i in values else r[plain[i]] for i in ids}}
                       for r in rows], columns=["open"] + ids)
    num, text = st.column_config.NumberColumn, st.column_config.TextColumn
    cfg = {"open": st.column_config.CheckboxColumn("Open", help="Tick to open the product's window", width=80,
                                                   pinned=True),
           "sku": text(heads["sku"], width=105, pinned=True),           # stay in view when the table scrolls
           "ean": text(heads["ean"], width=125, pinned=True),           # sideways, as SKU to Product do in the file
           "name": text(heads["name"], width=250, pinned=True),
           "total": num(heads["total"], format="%,.0f", help="Units sold in this year's full months"),
           "avg": num(heads["avg"], format="%,.1f", help=f"Sold {ol.span(p['avg'])} ÷ {len(p['avg'])}"),
           "predicted": num(heads["predicted"], format="%,.0f",
                            help=f"{ol.span(p['cover'])}: {ol.FACTOR} × Avg / month"),
           "cover_ly": num(heads["cover_ly"], format="%,.0f", help=f"Sold {ol.span(p['cover_ly'])}"),
           "vs": text(heads["vs"], help="How much more (+) or less (−) the same three months sold last year than "
                                        "the prediction"),
           "stock": num(heads["stock"], format="%,.0f", help="Depozit central + VANZARI EN-GROS"),
           "suggested": num(heads["suggested"], format="%,.0f", help="Predicted − stock, rounded up, never below 0"),
           "order": num(heads["order"], format="%,.0f", min_value=0, step=1, help="The units to order"),
           "note": text(heads["note"], width=180),
           "info": text(heads["info"], width=300),
           "also": text(heads["also"], help="The product's other suppliers: it is on their lists too")}
    return df, cfg


def _table(supplier, rows, p, list_id):
    """Like Catalogue > Products: always a table to edit, only Order and Note can change (the pencil in their
    column name), saved as they change. Ticking Open opens the product's window."""
    ver = st.session_state.get(f"ol_ver_{supplier}", 0)
    tab = st.session_state.get(f"ol_tab_{supplier}", 0)
    df, cfg = _frame(rows, p)
    edited = st.data_editor(df, column_config=cfg, hide_index=True, key=f"ol_ed_{supplier}_{list_id}_{ver}_{tab}",
                            disabled=[c for c in df.columns if c not in EDITABLE], height=_height(len(rows)))
    changes = {}
    for i, r in enumerate(rows):
        q, note = edited.iloc[i]["order"], edited.iloc[i]["note"]
        q = 0.0 if q is None or pd.isna(q) else float(q)
        note = "" if note is None or (not isinstance(note, str) and pd.isna(note)) else str(note).strip()
        ch = {}
        if abs(q - float(r["order"] or 0)) > 1e-9:
            ch["qty"] = q
        if note != (r["note"] or ""):
            ch["note"] = note
        if ch:
            changes[r["key"]] = ch
    if changes:
        ol.save_lines(supplier, changes, "Houston")
        st.rerun()
    ticked = [r for i, r in enumerate(rows) if _ticked(edited.iloc[i]["open"])]
    st.caption("Only Order and Note can be changed (the small icon in their column name); they are kept as you "
               "type. Tick Open to see a product's sales month by month.")
    if ticked:
        _bump(f"ol_tab_{supplier}")                      # a fresh table next time, so the tick doesn't stay
        import product_card
        product_card.show(ticked[0]["web_sku"])


def _upload(supplier, up, rows):
    try:
        parsed = ol.read_excel(up.getvalue())
    except ValueError as e:
        st.error(str(e))
        return
    if supplier.lower() not in (parsed["title"] or "").lower():
        st.warning(f"The file's title is “{parsed['title'] or '(empty)'}”, not the {supplier} list. Check it is the "
                   "right file before saving.")
    diff = ol.compare(parsed, rows)
    st.markdown(f"**{up.name}:** " + ol.summary(diff) + ".")
    if diff["orders"]:
        st.dataframe(pd.DataFrame(diff["orders"])[["sku", "name", "before", "after"]], hide_index=True,
                     column_config={"sku": "SKU", "name": "Product",
                                    "before": st.column_config.NumberColumn("Order now", format="%,.0f"),
                                    "after": st.column_config.NumberColumn("In the file", format="%,.0f")})
    if diff["notes"]:
        st.dataframe(pd.DataFrame(diff["notes"])[["sku", "name", "before", "after"]], hide_index=True,
                     column_config={"sku": "SKU", "name": "Product", "before": "Note now", "after": "In the file"})
    for msg in diff["problems"]:
        st.warning(msg)
    if diff["unknown"]:
        st.caption("Skipped, not on this list: " + "; ".join(f"row {x['row']} SKU {x['sku']}"
                                                            for x in diff["unknown"][:20]) +
                   (" …" if len(diff["unknown"]) > 20 else ""))
    if diff["missing"]:
        st.caption("Not in the file, so their Order becomes 0: " +
                   "; ".join(f"{r['sku']} {r['name']}" for r in diff["missing"][:20]) +
                   (" …" if len(diff["missing"]) > 20 else ""))
    if st.button("Save the file's Order and Note", type="primary", key=f"ol_save_up_{supplier}"):
        ol.save_lines(supplier, diff["changes"], f"Excel {up.name}",
                      event=("Excel upload", f"{up.name}: {ol.summary(diff)}"))
        _bump(f"ol_ver_{supplier}")
        st.session_state["ol_flash"] = f"Saved from {up.name}: {ol.summary(diff)}."
        st.rerun()


def page_order_list():
    st.header("Order list")
    _flash("ol_flash")
    _fresh()
    last = (wm.status() or {}).get("last_delivery")
    if not last:
        st.info("No WinMENTOR data yet. Open **WinMENTOR** in the menu and press Update from the bucket.")
        return
    d = _load()
    m, products = d["m"], d["products"]
    if not products:
        st.info("The product list is empty. Run the pre-flight checks on **Data health** first.")
        return
    p = ol.plan(wm.today())
    grps = ol.groups(products, m)
    counts = ol.supplier_counts(grps)
    suppliers = sorted((f for f in counts if counts[f]), key=lambda f: (-counts[f], f.lower()))
    if not suppliers:
        st.info("No product has a supplier yet. Set them on **Suppliers**.")
        return
    supplier = st.selectbox("Supplier", suppliers, key="ol_firm",
                            format_func=lambda f: f"{f} · {counts[f]} product{'' if counts[f] == 1 else 's'}")
    st.caption(ol.about_text(p, last["run_at"], d["day"]) + " " + ol.formula_text(p))
    _age_warning(last["run_at"])
    nofirm = ol.without_supplier(grps)
    if nofirm:
        st.caption(f"{len(nofirm)} product{' has' if len(nofirm) == 1 else 's have'} no supplier, so "
                   f"{'it is' if len(nofirm) == 1 else 'they are'} on no list: set "
                   f"{'it' if len(nofirm) == 1 else 'them'} on **Suppliers**.")

    with closing(ol.connect()) as c:
        lst = ol.open_list(c, supplier)
        over = ol.overrides(c, supplier)
    list_id = lst["list_id"] if lst else 0
    rows = ol.build(supplier, grps, _sales(d["version"], p["first"], p["last"]), p, over)
    to_order = [r for r in rows if (r["order"] or 0) > 0]
    a, b, c3 = st.columns(3)
    a.metric("Products", len(rows))
    b.metric("To order", len(to_order))
    c3.metric("Units to order", f"{sum(r['order'] for r in to_order):,.0f}")

    _table(supplier, rows, p, list_id)

    st.subheader("Excel, to edit outside Houston")
    data = ol.to_excel(supplier, rows, p, ol.about_text(p, last["run_at"], d["day"]))
    st.download_button("Download the order list", data, file_name=ol.file_name(supplier, wm.today()), mime=XLSX,
                       type="primary", key=f"ol_dl_{supplier}")
    up = st.file_uploader("Upload the edited file: Houston shows what changed before keeping it", type=["xlsx"],
                          key=f"ol_up_{supplier}_{st.session_state.get(f'ol_ver_{supplier}', 0)}")
    if up:
        _upload(supplier, up, rows)
    with st.expander("Start the list again"):
        st.caption("Clears every Order and Note set for this supplier, so the list follows the suggestions again.")
        if st.button("Start again", disabled=not lst, key=f"ol_restart_{supplier}"):
            ol.start_again(supplier)
            _bump(f"ol_ver_{supplier}")
            st.session_state["ol_flash"] = f"The {supplier} list starts again from the suggestions."
            st.rerun()


# --- Suppliers -----------------------------------------------------------------------------------------
def _supplier_cell(m, help_text):
    return st.column_config.MultiselectColumn("Supplier", options=m.names(), accept_new_options=True,
                                              help=help_text, width=230)


NO_PRODUCER, NO_SUPPLIER = "No producer", "No supplier"


def _filtered(rows, now):
    """Catalogue's search bars: name, SKU or EAN; one producer; one supplier. Returns the rows and their suppliers
    that pass, and a short fingerprint of which rows those are (for the table's key)."""
    producers = sorted({r.get("producer") or "" for r in rows}, key=lambda x: (not x, x.lower()))
    suppliers = sorted({f for fs in now for f in fs}, key=str.lower)
    f = st.columns(3)
    q = f[0].text_input("Search name, SKU or EAN", key="sp_q").strip().lower()
    producer = f[1].selectbox("Producer", [None] + producers, key="sp_producer",
                              format_func=lambda x: "Any" if x is None else (x or NO_PRODUCER))
    supplier = f[2].selectbox("Supplier", [None] + suppliers + ([""] if any(not fs for fs in now) else []),
                              key="sp_supplier", format_func=lambda x: "Any" if x is None else (x or NO_SUPPLIER))
    out_rows, out_now = [], []
    for r, fs in zip(rows, now):
        if q and not any(q in (r.get(k) or "").lower() for k in ("sku", "raw_sku", "name", "ean")):
            continue
        if producer is not None and (r.get("producer") or "") != producer:
            continue
        if supplier is not None and (supplier not in fs if supplier else fs):
            continue
        out_rows.append(r)
        out_now.append(fs)
    shown = hashlib.sha1("\n".join(r["raw_sku"] for r in out_rows).encode("utf-8")).hexdigest()[:10]
    return out_rows, out_now, shown


def page_suppliers():
    st.header("Suppliers")
    st.caption("Brand ← producer ← supplier. The producer is the official one, as on the website; the supplier is the "
               "company that delivers the product and that we order from. A product can have more than one supplier: "
               "it is then on each one's order list.")
    _flash("sp_flash")
    _fresh()
    d = _load()
    m, products = d["m"], d["products"]
    if not products:
        st.info("The product list is empty. Run the pre-flight checks on **Data health** first.")
        return
    ver = st.session_state.get("sp_ver", 0)

    every = sorted(products, key=lambda r: ((r.get("producer") or "~").lower(), (r.get("name") or "").lower()))
    every_now = [m.firms_for(r["raw_sku"], r.get("producer")) for r in every]
    rows, now, shown = _filtered(every, every_now)
    st.caption(f"{len(rows)} product{'' if len(rows) == 1 else 's'}" +
               (f" of {len(every)}" if len(rows) != len(every) else ""))
    df = pd.DataFrame({"sku": [r["sku"] for r in rows], "ean": [r.get("ean") or "" for r in rows],
                       "name": [r["name"] for r in rows], "producer": [r.get("producer") or "" for r in rows],
                       "supplier": now}, columns=["sku", "ean", "name", "producer", "supplier"])
    edited = st.data_editor(       # a new table whenever the rows shown change, so an edit can't land on another row
        df, hide_index=True, key=f"sp_tab_{ver}_{shown}", disabled=["sku", "ean", "name", "producer"],
        height=_height(len(rows)),
        column_config={"sku": st.column_config.TextColumn("SKU", width=120),
                       "ean": st.column_config.TextColumn("EAN", width=125),
                       "name": st.column_config.TextColumn("Name", width=320),
                       "producer": st.column_config.TextColumn("Producer", width=230),
                       "supplier": _supplier_cell(m, "One or more. The companies that delivered products in WinMENTOR "
                                                     "(Probios and BiotoBio count as Healtion), or type a new "
                                                     "name.")})
    changes = {}
    for i, r in enumerate(rows):
        new = _as_list(edited.iloc[i]["supplier"])
        if sorted(new) != sorted(now[i]):
            changes[r["raw_sku"]] = (new, r.get("producer") or "")
    if changes:
        order_firms.set_product_suppliers(changes)
        st.rerun()
    st.caption("Click a Supplier cell to change it. Saved as you go.")

    st.subheader("Supplier by producer (bulk edit)")
    live = Counter(r.get("producer") or "" for r in products)
    producers = sorted((x for x in live if x), key=lambda x: (-live[x], x.lower()))
    now_text = []
    for x in producers:                      # the suppliers its products have now, most used first, with counts
        c = Counter(f for r in products if (r.get("producer") or "") == x for f in m.firms_for(r["raw_sku"], x) or [""])
        now_text.append(", ".join(f"{f or 'no supplier'} ({n})" for f, n in c.most_common()))
    bulk = pd.DataFrame({"producer": producers, "products": [live[x] for x in producers], "now": now_text,
                         "set_to": [[] for _ in producers]})
    edited_b = st.data_editor(
        bulk, hide_index=True, key=f"sp_bulk_{ver}", disabled=["producer", "products", "now"],
        column_config={"producer": st.column_config.TextColumn("Producer", width="large"),
                       "products": st.column_config.NumberColumn("Products"),
                       "now": st.column_config.TextColumn("Suppliers now", width="medium"),
                       "set_to": st.column_config.MultiselectColumn(
                           "Set to", options=m.names(), accept_new_options=True, width="medium",
                           help="Leave empty to keep. Fill in and press Apply: every product of the producer gets "
                                "exactly these suppliers, and so do its new products later.")})
    bulk_changes = {x: _as_list(edited_b.iloc[i]["set_to"]) for i, x in enumerate(producers)
                    if _as_list(edited_b.iloc[i]["set_to"])}
    n = sum(live[x] for x in bulk_changes)
    if st.button(f"Apply to all their products ({n})" if bulk_changes else "Apply to all their products",
                 type="primary", disabled=not bulk_changes, key="sp_bulk_apply"):
        moved = order_firms.set_producer_suppliers(bulk_changes, products)
        _bump("sp_ver")
        st.session_state["sp_flash"] = "Supplier changed for {} products: {}.".format(moved, "; ".join(
            f"{x} → {', '.join(s) or 'no supplier'}" for x, s in bulk_changes.items()))
        st.rerun()
    st.caption("Pick a producer's new supplier in Set to, then Apply: all its products get it, and so do its new "
               "products later.")
