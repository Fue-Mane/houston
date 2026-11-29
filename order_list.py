"""One supplier's order list (Stock and orders > Order list): its products, their stock and sales, the prediction for
the next three months, the same three months last year, a suggested quantity, and the Order a person sets, in Houston
or in an Excel file that is downloaded, edited and uploaded again.

Rules (Stefan, Oct and Nov 2026, work log):
- Products: every product enabled on the website whose supplier (order_firms) is this supplier. A product with more
  than one supplier is on each list, marked "also from". One row per WinMENTOR product: a website pack (SKU/N) is
  ordered as WinMENTOR's single SKU. A website product WinMENTOR doesn't have is listed with no figures.
- Stock = Depozit central + VANZARI EN-GROS, newest stock photo (health_products, from the last pre-flight run).
- Sales = units on GetVanzariLuna lines (wm_sales_month) of sale documents (sales_docs: every channel but
  'Not a sale') with a price above 0. Returns (negative quantities) subtract. Samples, donations and free units
  (price 0) aren't sales; they still lower stock. Each month comes from the database that owns it, so nothing is
  counted twice. The Sales pages do count free units on invoices: 4 lines since Nov 2024 (measured 6 Nov 2026).
- Average per month = units sold in this year's full months / the number of those months (Stefan's mother's
  method). The current month isn't full, so it isn't counted. In January: last year's 12 months. A product first
  sold inside that period, with nothing sold in the 24 months before, is averaged from the month of its first sale.
- Predicted = 3 x average: the next three months (this month and the two after).
- Beside it, what the same three months sold last year, and how far that was above or below the prediction
  (Stefan, 6 Nov: compare 2025's next three months with the prediction from this year's average).
- Suggested = predicted - stock, rounded up, never below 0.
- Order: the suggestion unless a person set it. A person's Order and Note are kept per supplier, in its open list,
  until the list is started again.

Tables: order_lists (one open list per supplier; older ones kept as 'replaced'), order_list_lines (a person's Order and
Note per product of a list; products without a line follow the suggestion), order_list_events (uploads, restarts).
"""
import datetime
import io
import math
import re
from collections import defaultdict
from contextlib import closing

import core
import order_firms
import winmentor as wm

FACTOR = 3                  # months the prediction and the order cover
HISTORY = 24                # months read before the current one (to tell a new product)
NOT_SALE = "Not a sale"     # channels.NOT_SALE
SHEET = "Order list"
HEADER_ROW = 5

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS order_lists (list_id INTEGER PRIMARY KEY AUTOINCREMENT, firm TEXT NOT NULL,
        status TEXT NOT NULL, fill_with TEXT, created_at TEXT, updated_at TEXT, closed_at TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_order_lists_firm ON order_lists (firm, status)",
    """CREATE TABLE IF NOT EXISTS order_list_lines (list_id INTEGER, key TEXT, qty REAL, note TEXT, source TEXT,
        changed_at TEXT, PRIMARY KEY (list_id, key))""",
    "CREATE TABLE IF NOT EXISTS order_list_events (list_id INTEGER, at TEXT, what TEXT, detail TEXT)",
]
TABLE_NOTES = {
    "order_lists": "Ordering: order lists per supplier (Stock and orders > Order list); firm = supplier. status 'open' "
                   "= the list being worked on (one per supplier), 'replaced' = started again. fill_with is unused.",
    "order_list_lines": "Ordering: a person's Order (qty, units) and Note per product of an order list. key = "
                        "WinMENTOR SKU, or the website SKU for a product WinMENTOR doesn't have. qty NULL = only the "
                        "note was set. source: 'Houston' or 'Excel <file name>'. Products without a line follow "
                        "the suggestion.",
    "order_list_events": "Ordering: what happened to an order list (Excel uploads, starting again), with a summary.",
}


# --- tables ----------------------------------------------------------------------------------------
def connect():
    """Houston's database with the ordering tables (and the suppliers) ready."""
    c = order_firms.connect()
    if not core.READ_ONLY:
        for sql in SCHEMA:
            c.execute(sql)
        c.commit()
    return c


def _has(c, name):
    return c.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone() is not None


# --- months ------------------------------------------------------------------------------------------
def plan(today):
    """The months every figure uses, for an order list made on `today`."""
    cur = f"{today.year:04d}_{today.month:02d}"
    if today.month > 1:
        avg = [f"{today.year:04d}_{m:02d}" for m in range(1, today.month)]
    else:
        avg = [f"{today.year - 1:04d}_{m:02d}" for m in range(1, 13)]
    cover = [cur, wm.month_add(cur, 1), wm.month_add(cur, 2)]
    return {"today": today, "cur": cur, "avg": avg, "cover": cover,
            "cover_ly": [wm.month_add(m, -12) for m in cover], "first": wm.month_add(cur, -HISTORY), "last": cur}


def span(months):
    """['2026_01', ..., '2026_10'] -> 'Jan–Oct 2026'; ['2025_11', '2025_12', '2026_01'] -> 'Nov 2025–Jan 2026'."""
    a, b = months[0], months[-1]
    if a == b:
        return wm.month_label(a)
    if a[:4] == b[:4]:
        return f"{wm.month_label(a)[:3]}–{wm.month_label(b)}"
    return f"{wm.month_label(a)}–{wm.month_label(b)}"


def about_text(p, run_at, day, made=None):
    """Where the list's figures come from, in one line (the page caption and the file's second row)."""
    made = made or datetime.datetime.now()
    when = (run_at or "")[:16].replace("T", " ") or "unknown"
    try:
        on = datetime.date.fromisoformat(day).strftime("%d %b %Y")
    except (TypeError, ValueError):
        on = "the newest one"
    return f"Made {made:%d %b %Y %H:%M} from WinMENTOR data of {when}; stock photo of {on}."


def formula_text(p):
    return (f"Avg / month = sold {span(p['avg'])} ÷ {len(p['avg'])}. Predicted {span(p['cover'])} = {FACTOR} × "
            f"Avg / month. Suggested = Predicted − stock.")


def method(p):
    """How each figure is worked out: (column, explanation), for the file's second sheet."""
    return [
        ("Sales (the month columns)", "Invoice lines with a price, every channel (website, eMAG, BEBETEI, B2B, people "
                                      "offline), returns subtracted. Samples, donations and free units are left out; "
                                      "they still lower stock."),
        ("Avg / month", f"Sold {span(p['avg'])} ÷ {len(p['avg'])}, this year's full months. A product first sold in "
                        "that time is averaged from the month of its first sale (Houston info says so)."),
        (f"Predicted {span(p['cover'])}", f"{FACTOR} × Avg / month."),
        (f"Sold {span(p['cover_ly'])}", "What the same three months sold last year."),
        ("Last year vs predicted", "How much more (+) or less (−) the same three months sold last year than the "
                                   "prediction."),
        ("Stock now", "Depozit central + VANZARI EN-GROS, newest stock photo."),
        ("Suggested", "Predicted − stock, rounded up, never below 0."),
        ("Order", "The units to order. Blank means none. Houston reads back Order and Note by SKU; a product taken "
                  "out of the file counts as Order 0, and rows with an SKU that isn't on this list are skipped."),
        ("Also from", "The product's other suppliers: it is on their order lists too."),
    ]


# --- reading -----------------------------------------------------------------------------------------
def sales_by_code(c, first, last):
    """{WinMENTOR SKU: {month: units}} for the months first..last (yyyy_MM), every channel, by the rules above."""
    if not _has(c, "sales_docs"):
        return {}
    out = defaultdict(lambda: defaultdict(float))
    owners = c.execute("SELECT DISTINCT company, month FROM sales_docs WHERE month BETWEEN ? AND ?",
                       (first, last)).fetchall()
    for company, month in owners:
        docs = {d for (d,) in c.execute("SELECT doc FROM sales_docs WHERE company = ? AND month = ? AND channel <> ?",
                                        (company, month, NOT_SALE))}
        for code, qty, price, doc in c.execute(
                "SELECT TRIM(c3), c5, c7, c15 FROM wm_sales_month WHERE company = ? AND period = ?", (company, month)):
            if code and doc in docs and wm.num(price) > 0:
                out[code][month] += wm.num(qty)
    return {code: dict(v) for code, v in out.items()}


def live_products(c):
    """The joined product list (health_products): one row per product enabled on the website."""
    if not _has(c, "health_products"):
        return []
    cur = c.execute("SELECT * FROM health_products ORDER BY name")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def stock_day(c):
    company = wm.live_company(c)
    if not company or not _has(c, "wm_stock"):
        return ""
    return c.execute("SELECT MAX(period) FROM wm_stock WHERE company = ?", (company,)).fetchone()[0] or ""


def groups(products, m):
    """{key: group}: one group per WinMENTOR product (key = its SKU), or per website product WinMENTOR doesn't have
    (key = the website SKU as stored). Each group has its website products and their suppliers."""
    out = {}
    for p in products:
        code = p.get("wm_code") or ""
        key = code or p["raw_sku"]
        g = out.setdefault(key, {"key": key, "code": code, "web": [], "firms": []})
        g["web"].append(p)
        for f in m.firms_for(p["raw_sku"], p.get("producer")):
            if f not in g["firms"]:
                g["firms"].append(f)
    return out


def supplier_counts(grps):
    counts = defaultdict(int)
    for g in grps.values():
        for f in g["firms"]:
            counts[f] += 1
    return dict(counts)


def without_supplier(grps):
    return [g for g in grps.values() if not g["firms"]]


# --- the list ----------------------------------------------------------------------------------------
def _ceil(x):
    return max(0, math.ceil(x - 1e-9))


def _row(supplier, g, sold, p, override):
    web = g["web"]
    singles = [w for w in web if (w.get("pack_of") or 1) == 1]
    lead = singles[0] if singles else web[0]
    code = g["code"]
    info = []
    if not code:
        info.append(f"Not in WinMENTOR (website SKU {lead['raw_sku'].strip()}): no stock or sales")
    for w in web:
        if (w.get("pack_of") or 1) > 1:
            info.append(f"On the website as a pack of {w['pack_of']} ({w['raw_sku'].strip()})")
    ean = (lead.get("ean") if singles else "") or next((w.get("wm_ean") for w in web if w.get("wm_ean")), "") \
        or lead.get("ean") or ""
    r = {"key": g["key"], "sku": code or lead["raw_sku"].strip(), "web_sku": lead.get("sku") or lead["raw_sku"],
         "ean": ean, "name": lead.get("name") or "", "also_from": ", ".join(f for f in g["firms"] if f != supplier),
         "stock": lead.get("stock") if code else None, "months": None, "total": None, "n": 0, "avg": None,
         "predicted": None, "cover_ly": None, "vs_last_year": None, "suggested": None}
    if code:
        sold = sold or {}
        hist = wm.month_range(p["first"], wm.month_add(p["cur"], -1))
        first_sale = next((mo for mo in hist if sold.get(mo, 0.0) > 0), None)
        used = p["avg"]
        if first_sale and first_sale > p["avg"][0]:
            used = [mo for mo in p["avg"] if mo >= first_sale]
            info.append(f"First sold {wm.month_label(first_sale)}: average over {len(used)} "
                        f"month{'s' if len(used) != 1 else ''}")
        elif not first_sale and sold.get(p["cur"], 0.0) > 0:
            info.append("First sold this month")
        units = lambda months: sum(sold.get(mo, 0.0) for mo in months)       # noqa: E731
        avg = units(used) / len(used) if used else 0.0
        predicted = FACTOR * avg
        last_year = units(p["cover_ly"])
        if r["stock"] is not None and r["stock"] < 0:
            info.append("Stock below zero in WinMENTOR")
        r.update(months=sold, total=units(p["avg"]), n=len(used), avg=avg, predicted=predicted, cover_ly=last_year,
                 vs_last_year=(last_year - predicted) / predicted if predicted > 0 else None,
                 suggested=_ceil(predicted - (r["stock"] or 0.0)))
    default = r["suggested"] or 0
    by_person = bool(override and override.get("qty") is not None)
    r.update(default=default, order=override["qty"] if by_person else default,
             set_by=(override.get("source") or "a person") if by_person else "suggestion",
             note=(override or {}).get("note") or "", info="; ".join(info))
    return r


def build(supplier, grps, sales, p, overrides=None):
    """The supplier's order list: one dict per product, sorted by name."""
    overrides = overrides or {}
    rows = [_row(supplier, g, sales.get(g["code"]) if g["code"] else None, p, overrides.get(g["key"]))
            for g in grps.values() if supplier in g["firms"]]
    return sorted(rows, key=lambda r: (r["name"].lower(), r["sku"]))


# --- what a person set ---------------------------------------------------------------------------------
def open_list(c, supplier):
    if not _has(c, "order_lists"):
        return None
    row = c.execute("SELECT list_id, created_at, updated_at FROM order_lists WHERE firm = ? AND status = 'open' "
                    "ORDER BY list_id DESC LIMIT 1", (supplier,)).fetchone()
    return {"list_id": row[0], "created_at": row[1], "updated_at": row[2]} if row else None


def _open_or_create(c, supplier):
    lst = open_list(c, supplier)
    if lst:
        return lst["list_id"]
    now = core.now()
    return c.execute("INSERT INTO order_lists (firm, status, created_at, updated_at) VALUES (?, 'open', ?, ?)",
                     (supplier, now, now)).lastrowid


def overrides(c, supplier):
    """{key: {'qty', 'note', 'source', 'changed_at'}}: what a person set in the supplier's open list."""
    lst = open_list(c, supplier)
    if not lst:
        return {}
    return {k: {"qty": q, "note": n or "", "source": s or "", "changed_at": t} for k, q, n, s, t in c.execute(
        "SELECT key, qty, note, source, changed_at FROM order_list_lines WHERE list_id = ?", (lst["list_id"],))}


def save_lines(supplier, changes, source, event=None):
    """Keep a person's values: changes = {key: {'qty': units, 'note': text}}, either part optional (a missing part
    keeps what was there). source names where they came from; event = (what, detail) for the list's history."""
    with closing(connect()) as c, c:
        lid = _open_or_create(c, supplier)
        now = core.now()
        for key, ch in changes.items():
            old = c.execute("SELECT qty, note, source FROM order_list_lines WHERE list_id = ? AND key = ?",
                            (lid, key)).fetchone() or (None, None, None)
            qty = float(ch["qty"]) if "qty" in ch and ch["qty"] is not None else old[0]
            note = ch["note"] if "note" in ch and ch["note"] is not None else old[1]
            src = source if "qty" in ch and ch["qty"] is not None else old[2]
            c.execute("INSERT OR REPLACE INTO order_list_lines VALUES (?, ?, ?, ?, ?, ?)",
                      (lid, key, qty, note, src, now))
        c.execute("UPDATE order_lists SET updated_at = ? WHERE list_id = ?", (now, lid))
        if event:
            c.execute("INSERT INTO order_list_events VALUES (?, ?, ?, ?)", (lid, now, event[0], event[1]))


def start_again(supplier):
    """Close the supplier's open list (its values are kept as 'replaced'); the next one starts from the suggestions."""
    with closing(connect()) as c, c:
        lst = open_list(c, supplier)
        if not lst:
            return False
        n = c.execute("SELECT COUNT(*) FROM order_list_lines WHERE list_id = ?", (lst["list_id"],)).fetchone()[0]
        now = core.now()
        c.execute("UPDATE order_lists SET status = 'replaced', closed_at = ? WHERE list_id = ?", (now, lst["list_id"]))
        c.execute("INSERT INTO order_list_events VALUES (?, ?, ?, ?)",
                  (lst["list_id"], now, "Started again", f"{n} values set by a person were put aside"))
    return True


# --- Excel ---------------------------------------------------------------------------------------------
def columns(p, months=True):
    """The list's columns, in the one order Houston's table and the Excel file both use (Stefan, 6 Nov 2026: the
    same order in both, figures that are compared side by side, Also from last):
    (id, header in the file, header in Houston, width in the file, value of a row, number format in the file).
    Houston leaves out the month columns (months=False); the product window has them."""
    def month_value(mo):
        return lambda r: (r["months"] or {}).get(mo, 0.0) if r["months"] is not None else None
    short = "–".join(wm.month_label(x)[:3] for x in (p["cover"][0], p["cover"][-1]))          # 'Nov–Jan'
    cols = [("sku", "SKU", "SKU", 12, lambda r: r["sku"], "@"),
            ("ean", "EAN", "EAN", 15, lambda r: r["ean"], "@"),
            ("name", "Product", "Product", 46, lambda r: r["name"], None)]
    if months:
        cols += [(f"m{mo}", wm.month_label(mo), wm.month_label(mo), 9, month_value(mo), "#,##0") for mo in p["avg"]]
    cols += [("total", f"Sold {span(p['avg'])}", f"Sold {span(p['avg'])}", 11, lambda r: r["total"], "#,##0"),
             ("avg", "Avg / month", "Avg / month", 9, lambda r: r["avg"], "#,##0.0"),
             ("predicted", f"Predicted {span(p['cover'])}", f"Predicted {short}", 13, lambda r: r["predicted"],
              "#,##0"),
             ("cover_ly", f"Sold {span(p['cover_ly'])}", f"Last year {short}", 13, lambda r: r["cover_ly"], "#,##0"),
             ("vs", "Last year vs predicted", "vs predicted", 11, lambda r: r["vs_last_year"], "+0%;-0%;0%"),
             ("stock", "Stock now", "Stock now", 9, lambda r: r["stock"], "#,##0"),
             ("suggested", "Suggested", "Suggested", 10, lambda r: r["suggested"], "#,##0"),
             ("order", "Order (units)", "Order", 11, lambda r: r["order"] or None, "#,##0"),
             ("note", "Note", "Note", 30, lambda r: r["note"] or None, None),
             ("info", "Houston info", "Houston info", 50, lambda r: r["info"] or None, None),
             ("also", "Also from", "Also from", 16, lambda r: r["also_from"] or None, None)]
    return cols


def file_name(supplier, day):
    safe = re.sub(r'[\\/:*?"<>|]+', " ", supplier).strip()
    return f"Order list {safe} {day:%Y-%m-%d}.xlsx"


def to_excel(supplier, rows, p, about):
    """The order list as an Excel file to edit freely. Only Order (units) and Note are read back, by SKU."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.pagebreak import Break
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    cols = columns(p)
    ws.cell(1, 1, f"Order list · {supplier}").font = Font(bold=True, size=14)
    ws.cell(2, 1, about)
    ws.cell(3, 1, "Change Order (units) and Note as you like; sort, filter, colour or add columns too. Houston "
                  "reads back only Order and Note, by SKU. How each column is worked out: the second sheet."
            ).font = Font(italic=True)
    for r, height in ((2, 30), (3, 45)):                   # kept inside SKU to Product, so print pages stay clean
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
        ws.cell(r, 1).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = height
    head_fill = PatternFill("solid", fgColor="E7E6E6")
    order_fill = PatternFill("solid", fgColor="FFF2CC")
    for j, (cid, head, _, width, _, _) in enumerate(cols, 1):
        cell = ws.cell(HEADER_ROW, j, head)
        cell.font = Font(bold=True)
        cell.fill = order_fill if cid == "order" else head_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[HEADER_ROW].height = 45
    for i, r in enumerate(rows, HEADER_ROW + 1):
        for j, (cid, _, _, _, value, fmt) in enumerate(cols, 1):
            v = value(r)
            if isinstance(v, float) and v.is_integer() and cid not in ("avg", "vs"):
                v = int(v)
            cell = ws.cell(i, j, v)
            if fmt:
                cell.number_format = fmt
            if cid == "order":
                cell.fill = order_fill
    last = HEADER_ROW + len(rows)
    ids = [c[0] for c in cols]
    ws.cell(last + 1, ids.index("name") + 1, "Total").font = Font(bold=True)
    for cid in ("suggested", "order"):
        letter = get_column_letter(ids.index(cid) + 1)
        cell = ws.cell(last + 1, ids.index(cid) + 1, f"=SUM({letter}{HEADER_ROW + 1}:{letter}{max(last, HEADER_ROW + 1)})")
        cell.font = Font(bold=True)
        cell.number_format = "#,##0"
    ws.freeze_panes = ws.cell(HEADER_ROW + 1, 4)
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(cols))}{max(last, HEADER_ROW + 1)}"
    ws.page_setup.orientation = "landscape"               # printed: SKU to Product and the header repeated on
    ws.page_setup.paperSize = ws.PAPERSIZE_A4              # every page; pages: the months / the figures up to Order /
    ws.page_setup.scale = 80                               # Note to Also from, so figures compared print together
    for cid in ("total", "note"):
        ws.col_breaks.append(Break(id=ids.index(cid)))
    ws.print_title_rows = f"{HEADER_ROW}:{HEADER_ROW}"
    ws.print_title_cols = "A:C"
    ws.page_margins.left = ws.page_margins.right = 0.3
    how = wb.create_sheet("How it is worked out")
    how.cell(1, 1, f"How the {supplier} order list is worked out").font = Font(bold=True, size=14)
    how.cell(2, 1, about)
    for i, (name, text) in enumerate(method(p), 4):
        how.cell(i, 1, name).font = Font(bold=True)
        how.cell(i, 2, text).alignment = Alignment(wrap_text=True, vertical="top")
        how.cell(i, 1).alignment = Alignment(vertical="top", wrap_text=True)
    how.column_dimensions["A"].width, how.column_dimensions["B"].width = 26, 100
    how.page_setup.orientation = "landscape"
    how.page_setup.paperSize = how.PAPERSIZE_A4
    how.page_setup.fitToWidth, how.page_setup.fitToHeight = 1, 0
    how.sheet_properties.pageSetUpPr.fitToPage = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_excel(data):
    """SKU, EAN, Order and Note of every row of an order list file. Raises ValueError when it isn't one."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True)
    except Exception as e:                                # noqa: BLE001
        raise ValueError(f"Houston can't open this file as Excel ({type(e).__name__}).") from None
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
    found = None
    for r in range(1, min(ws.max_row, 40) + 1):
        heads = {}
        for cell in ws[r]:
            if cell.value not in (None, ""):
                heads.setdefault(str(cell.value).strip().lower(), cell.column)
        orders = [col for h, col in heads.items() if h.startswith("order")]
        if "sku" in heads and orders:
            found = (r, heads["sku"], heads.get("ean"), heads.get("order (units)") or orders[0], heads.get("note"))
            break
    if not found:
        raise ValueError("This file has no header row with SKU and Order, so it isn't an order list from Houston.")
    hr, c_sku, c_ean, c_order, c_note = found
    lines = []
    for r in range(hr + 1, ws.max_row + 1):
        sku = _text(ws.cell(r, c_sku).value)
        if not sku:
            continue
        lines.append({"row": r, "sku": sku, "ean": _text(ws.cell(r, c_ean).value) if c_ean else "",
                      "order": ws.cell(r, c_order).value, "note": ws.cell(r, c_note).value if c_note else None})
    return {"title": _text(ws.cell(1, 1).value), "rows": lines, "has_note": bool(c_note)}


def _loose(sku):
    """SKU compared loosely: letters and digits only, upper case, no leading zeros ('0036185' = '36185')."""
    return re.sub(r"[^0-9A-Z/]", "", (sku or "").upper()).lstrip("0")


def _qty(v):
    """(units, problem) from an Order cell. Blank = 0."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return 0.0, None
    if isinstance(v, bool):
        return None, f"'{v}' isn't a number"
    if isinstance(v, (int, float)):
        q = float(v)
    else:
        s = str(v).strip().replace(" ", "")
        if "," in s and "." not in s:
            s = s.replace(",", ".")
        try:
            q = float(s)
        except ValueError:
            return None, f"'{str(v).strip()}' isn't a number"
    if q != q or q in (float("inf"), float("-inf")):
        return None, f"'{v}' isn't a number"
    if q < 0:
        return None, f"{q:g} is below zero"
    return q, None


def compare(parsed, rows):
    """What an uploaded file changes against the list as it is now. Every product found in the file gets its file
    values (they become a person's values); a product of the list that isn't in the file gets Order 0."""
    by_key = {r["key"]: r for r in rows}
    exact = {r["sku"]: r["key"] for r in rows}
    loose, by_ean = {}, {}
    for r in rows:
        k = _loose(r["sku"])
        loose[k] = None if k in loose else r["key"]       # two products the same loosely: no loose match
        if r["ean"]:
            by_ean[r["ean"]] = None if r["ean"] in by_ean else r["key"]
    changes, orders, notes, problems, unknown, seen = {}, [], [], [], [], set()
    for line in parsed["rows"]:
        key = exact.get(line["sku"]) or loose.get(_loose(line["sku"])) or by_ean.get(wm.ean(line["ean"]))
        if not key:
            unknown.append(line)
            continue
        r = by_key[key]
        if key in seen:
            problems.append(f"Row {line['row']}: {r['sku']} is in the file twice; the first row counts")
            continue
        seen.add(key)
        ch = {}
        qty, err = _qty(line["order"])
        if err:
            problems.append(f"Row {line['row']} ({r['sku']} {r['name']}): Order {err}, so it is left as it was")
        else:
            ch["qty"] = qty
            if abs(qty - (r["order"] or 0)) > 1e-9:
                orders.append({"key": key, "sku": r["sku"], "name": r["name"], "before": r["order"] or 0,
                               "after": qty, "row": line["row"]})
            if not float(qty).is_integer():
                problems.append(f"Row {line['row']} ({r['sku']} {r['name']}): Order {qty:g} isn't a whole number "
                                "(kept as it is)")
        if parsed.get("has_note"):
            note = _text(line["note"])
            ch["note"] = note
            if note != (r["note"] or ""):
                notes.append({"key": key, "sku": r["sku"], "name": r["name"], "before": r["note"] or "",
                              "after": note, "row": line["row"]})
        changes[key] = ch
    missing = [r for r in rows if r["key"] not in seen]
    for r in missing:
        changes[r["key"]] = {"qty": 0.0}
        if (r["order"] or 0) != 0:
            orders.append({"key": r["key"], "sku": r["sku"], "name": r["name"], "before": r["order"] or 0,
                           "after": 0.0, "row": None})
    return {"changes": changes, "orders": orders, "notes": notes, "problems": problems, "unknown": unknown,
            "missing": missing, "matched": len(seen)}


def summary(diff):
    parts = [f"{diff['matched']} products read", f"{len(diff['orders'])} orders changed",
             f"{len(diff['notes'])} notes changed"]
    if diff["missing"]:
        parts.append(f"{len(diff['missing'])} products not in the file set to 0")
    if diff["unknown"]:
        parts.append(f"{len(diff['unknown'])} rows with an SKU not on this list skipped")
    if diff["problems"]:
        parts.append(f"{len(diff['problems'])} problems")
    return ", ".join(parts)
