"""Google rank per product, two weeks at a time: the data behind Product Analysis > Overview's rank table.
Read-only, from Houston's database. views_rank.py draws it.

- Rows: live products (status 1, read without error). A product's page is https://www.biomania.ro/ + url_path,
  the address it is served at (url_key + .html misses products served elsewhere).
- Columns: two weeks, Monday to Sunday. The first starts on Monday 30 Dec 2024, so the chart opens on January 2025
  and the periods never move when new days arrive.
- A cell: the page's Search Console position for those two weeks, averaged over days and devices and weighted by
  impressions (gsc_pages_c, which includes anonymised searches, so it adds up to about the site totals).
- Main search: the search that showed the page most in those two weeks, with its own position (gsc_queries_c,
  named searches only: Google leaves anonymised searches out of the per-search figures).
- Two weeks with no per-page rows at all are "not held": before 5 Jul 2025 and 23 Jun - 8 Sep 2026 (Search
  Console's gap). A product with no impressions in two weeks that are held was not shown in Google.
"""
import datetime
import re
from contextlib import closing

import pandas as pd

import core
import search_data as sd

FIRST = datetime.date(2024, 12, 30)       # a Monday: the first two weeks are 30 Dec 2024 - 12 Jan 2025
STEP = 14
MIN_IMPRESSIONS = 10                      # below this a position is mostly noise: drawn faded

_SIZE = re.compile(r"(\d+(?:[.,]\d+)?\s?(?:x\s?\d+\s?)?(?:kg|g|ml|l|buc|capsule|plicuri|tablete))\b", re.I)
_BIO = re.compile(r"\bbio\b\s?", re.I)

_LIVE = "SELECT sku, name, is_in_stock FROM products WHERE status = '1' AND COALESCE(read_error, '') = ''"
# The dictionary id of each live product's page; a page that never showed in Google has none. MATERIALIZED and inner
# joins keep SQLite from re-reading this for every Search Console row (a LEFT JOIN version timed out, 29 Nov 2026).
_PAGES = """
SELECT p.sku, d.id AS page
FROM products p
JOIN product_values v ON v.sku = p.sku AND v.code = 'url_path'
JOIN dict d ON d.kind = 'gsc_page' AND d.value = ? || v.value
WHERE p.status = '1' AND COALESCE(p.read_error, '') = ''
"""
_PERIOD = "CAST((julianday(date) - julianday(?)) / 14 AS INTEGER)"

# Days held per period, from the per-page table (the one the cells come from).
_HELD = f"SELECT {_PERIOD} AS per, COUNT(DISTINCT date) FROM gsc_pages_c WHERE prop = ? AND date >= ? GROUP BY per"

_CELLS = f"""
WITH pg AS MATERIALIZED ({_PAGES})
SELECT pg.sku, {_PERIOD.replace('date', 't.date')} AS per, SUM(t.impressions), SUM(t.clicks),
       SUM(t.position * t.impressions)
FROM gsc_pages_c t JOIN pg ON pg.page = t.page
WHERE t.prop = ? AND t.date >= ?
GROUP BY pg.sku, per
"""

_MAIN = f"""
WITH pg AS MATERIALIZED ({_PAGES}),
agg AS (
  SELECT pg.sku, {_PERIOD.replace('date', 'q.date')} AS per, q.query, SUM(q.impressions) AS imp,
         SUM(q.position * q.impressions) AS px
  FROM gsc_queries_c q JOIN pg ON pg.page = q.page
  WHERE q.prop = ? AND q.date >= ?
  GROUP BY pg.sku, per, q.query),
ranked AS (
  SELECT sku, per, query, imp, px, ROW_NUMBER() OVER (PARTITION BY sku, per ORDER BY imp DESC, px, query) AS rn
  FROM agg)
SELECT r.sku, r.per, d.value, r.imp, r.px FROM ranked r JOIN dict d ON d.id = r.query WHERE r.rn = 1
"""


def short_name(name):
    """A short title for the chart's rows: the name up to its first comma, without „bio”, plus the size."""
    name = re.sub(r"\s+", " ", name or "").strip()
    first = _BIO.sub("", name.split(",")[0]).replace("  ", " ").strip() or name
    if len(first) > 50:
        first = first[:48].rstrip() + "…"
    sizes = _SIZE.findall(name)
    size = sizes[-1].replace(" ", "") if sizes else ""
    if size and size.lower() not in first.lower().replace(" ", ""):
        first += " " + size
    return first


def period_start(per):
    return FIRST + datetime.timedelta(days=STEP * int(per))


def load(prop):
    """Everything the heatmap needs, as a dict:
    products: DataFrame sku, name, in_stock, short, impressions (all periods), most impressions first;
    cells: DataFrame sku, per, impressions, clicks, position;
    main: DataFrame sku, per, query, impressions, position (empty before the first per-search Update);
    held: {period: days held}; periods: every period from the first to the one holding the newest day;
    last: the newest day held (date) or None."""
    first = FIRST.isoformat()
    with closing(core.connect()) as c:
        pid = sd._prop_id(c, prop)
        prods = pd.DataFrame(c.execute(_LIVE).fetchall(), columns=["sku", "name", "in_stock"])
        held = {int(p): n for p, n in c.execute(_HELD, (first, pid, first)) if p is not None and p >= 0}
        last = c.execute("SELECT MAX(date) FROM gsc_pages_c WHERE prop = ?", (pid,)).fetchone()[0]
        cells = pd.DataFrame(c.execute(_CELLS, (sd.SITE, first, pid, first)).fetchall(),
                             columns=["sku", "per", "impressions", "clicks", "px"])
        try:
            main = pd.DataFrame(c.execute(_MAIN, (sd.SITE, first, pid, first)).fetchall(),
                                columns=["sku", "per", "query", "impressions", "px"])
        except Exception as e:                            # noqa: BLE001  (no per-search table yet)
            if not core.missing_table(e):
                raise
            main = pd.DataFrame(columns=["sku", "per", "query", "impressions", "px"])
    cells = cells[cells["impressions"] > 0].copy()
    cells["position"] = cells["px"] / cells["impressions"]
    main = main[main["impressions"] > 0].copy()
    main["position"] = main["px"] / main["impressions"]
    prods = prods.drop_duplicates("sku")
    prods["in_stock"] = prods["in_stock"].astype(str).str.strip() == "1"
    prods["short"] = prods["name"].map(short_name)
    total = cells.groupby("sku")["impressions"].sum()
    prods["impressions"] = prods["sku"].map(total).fillna(0).astype(int)
    prods = prods.sort_values(["impressions", "short"], ascending=[False, True]).reset_index(drop=True)
    last = datetime.date.fromisoformat(last) if last else None
    n = (last - FIRST).days // STEP + 1 if last else 0
    return {"products": prods, "cells": cells.drop(columns="px").reset_index(drop=True),
            "main": main.drop(columns="px").reset_index(drop=True), "held": held, "periods": list(range(n)),
            "last": last}
