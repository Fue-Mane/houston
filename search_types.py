"""Search Console result types (search appearance) per product page: Product Analysis, Phase D, item 3.

For each result type Google reports for the site, which pages showed in it, day by day, with clicks, impressions
and position. The two that matter for a shop, in Google's words (Search Console Help, "Performance report: dimensions
and data groupings", read 4 Nov 2026):
- MERCHANT_LISTINGS: results with specific data about a product, such as price and availability, in every shopping
  feature except product snippets: Popular products, the Shopping knowledge panel and the like ("product boxes").
- PRODUCT_SNIPPETS: a visually enhanced search result for products, with reviews, ratings, price or availability.
A page's impressions not counted in any result type were plain results. One impression can count in more than one
type, so the types don't add up to the page's total.

How it is asked (Search Console API, searchanalytics.query): the list of result types per month (grouped by
searchAppearance alone), then, per type, the pages per day (grouped by date and page, filtered by that type). Google
allows a filter on any dimension even when results aren't grouped by it.
Pulled with the Search Console Update (views.page_google_search_console), from 3 days before the latest stored day,
or 16 months the first time. Days up to settings.gsc_www_history_until are asked of https://www.biomania.ro/ and
stored under sc-domain:biomania.ro, as for every other Search Console table.
"""
import datetime
from contextlib import closing

import core
import google_auth
from google_auth import GoogleError

SITE = "https://www.biomania.ro/"
TABLE = "gsc_appearance"
LABELS = {"MERCHANT_LISTINGS": "Product boxes (merchant listings)",
          "PRODUCT_SNIPPETS": "Result with price or rating (product snippets)",
          "REVIEW_SNIPPET": "Review snippets"}
BOXES, SNIPPETS = "MERCHANT_LISTINGS", "PRODUCT_SNIPPETS"

SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_appearance_c (prop INTEGER, date TEXT, page INTEGER, appearance INTEGER, clicks INTEGER,
    impressions INTEGER, position REAL, PRIMARY KEY (prop, date, page, appearance)) WITHOUT ROWID;
"""
VIEW = """CREATE VIEW gsc_appearance AS SELECT p.value AS property, t.date, g.value AS page, a.value AS appearance,
    t.clicks, t.impressions, CASE WHEN t.impressions > 0 THEN 1.0 * t.clicks / t.impressions ELSE 0 END AS ctr,
    t.position FROM gsc_appearance_c t JOIN dict p ON p.id = t.prop JOIN dict g ON g.id = t.page
    JOIN dict a ON a.id = t.appearance"""

TABLE_NOTES = {
    "gsc_appearance": "View. Search Console per day, page and result type (search appearance), web search: "
                      "MERCHANT_LISTINGS = product boxes (Popular products, Shopping knowledge panel and other "
                      "shopping features), PRODUCT_SNIPPETS = a result with price or rating, and any other type "
                      "Google reports. A page's impressions in no type were plain results; one impression can count "
                      "in several types. Pulled with the Search Console Update since 4 Nov 2026; days up to "
                      "settings.gsc_www_history_until came from https://www.biomania.ro/.",
    "gsc_appearance_c": "Internal compact storage behind the gsc_appearance view (ids instead of text).",
}


def connect():
    c = core.connect()
    if not core.READ_ONLY:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name = 'gsc_appearance'").fetchone():
            c.execute(VIEW)
        c.commit()
    return c


def _ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name = 'gsc_appearance_c'").fetchone())


def label(code):
    return LABELS.get(code) or (code or "").replace("_", " ").capitalize()


# --- pulling -----------------------------------------------------------------------------------------------------
def _fetch(svc, prop, start, end, dims, appearance=None):
    import google_sc
    rows, start_row = [], 0
    while True:
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": dims,
                "rowLimit": google_sc.ROW_LIMIT, "startRow": start_row, "dataState": "final", "type": "web"}
        if appearance:
            body["dimensionFilterGroups"] = [{"groupType": "and", "filters": [
                {"dimension": "searchAppearance", "operator": "equals", "expression": appearance}]}]
        resp = google_sc._execute(svc.searchanalytics().query(siteUrl=prop, body=body))
        batch = resp.get("rows", [])
        rows += batch
        if len(batch) < google_sc.ROW_LIMIT:
            return rows
        start_row += google_sc.ROW_LIMIT


def _resume(prop, today):
    import google_sc
    with closing(connect()) as c:
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        row = c.execute("SELECT MAX(date) FROM gsc_appearance_c WHERE prop = ?", pid).fetchone() if pid else None
    if row and row[0]:
        return datetime.date.fromisoformat(row[0]) - datetime.timedelta(days=3)
    return today - datetime.timedelta(days=google_sc.HISTORY_DAYS)


def _store(prop, start, end, rows, pulled_at):
    """rows: (date, page, appearance, clicks, impressions, position). Replaces the property's rows for the dates."""
    with closing(connect()) as c, c:
        pid = core.ids(c, "property", [prop])[prop]
        pages = core.ids(c, "gsc_page", [r[1] for r in rows])
        kinds = core.ids(c, "search_appearance", [r[2] for r in rows])
        c.execute("DELETE FROM gsc_appearance_c WHERE prop = ? AND date BETWEEN ? AND ?",
                  (pid, start.isoformat(), end.isoformat()))
        c.executemany("INSERT OR REPLACE INTO gsc_appearance_c VALUES (?, ?, ?, ?, ?, ?, ?)",
                      [(pid, d, pages[str(p)], kinds[str(a)], cl, im, po) for d, p, a, cl, im, po in rows])
        c.execute("INSERT INTO gsc_pulls VALUES (?, ?, ?, ?, ?, ?)",
                  (pulled_at, prop, TABLE, start.isoformat(), end.isoformat(), len(rows)))


def pull(prop, start=None, end=None, progress=lambda f, t: None, svc=None, today=None):
    """Pull result types per page and day. Returns {'start', 'end', 'rows', 'types' (codes seen), 'missed'}:
    'missed' says why some history wasn't pulled (the old property refused), else None."""
    import google_sc
    svc = svc or google_sc.service()
    until = google_sc.history_until()
    google_sc._check_property(prop, until)             # the same rule as the other Search Console tables
    today = today or datetime.date.today()
    end = end or today - datetime.timedelta(days=1)
    start = start or _resume(prop, today)
    jobs = [(a, b) for m_start, m_end in google_auth.month_chunks(start, end)
            for a, b in google_sc._split(m_start, m_end, until)]
    pulled_at, total, seen, missed = core.now(), 0, set(), None
    for i, (a, b) in enumerate(jobs, 1):
        source = google_sc.OLD_PROPERTY if until and b <= until else prop
        progress(i / max(len(jobs), 1), f"{a:%b %Y}")
        if source == google_sc.OLD_PROPERTY and missed:
            continue
        try:
            kinds = [r["keys"][0] for r in _fetch(svc, source, a, b, ["searchAppearance"]) if r.get("keys")]
            rows = []
            for kind in kinds:
                for r in _fetch(svc, source, a, b, ["date", "page"], appearance=kind):
                    d, page = r["keys"]
                    rows.append((d, page, kind, int(r.get("clicks", 0)), int(r.get("impressions", 0)),
                                 float(r.get("position", 0))))
        except GoogleError as e:
            if source != google_sc.OLD_PROPERTY:
                raise
            missed = (f"Google refused {google_sc.OLD_PROPERTY} ({str(e)[:160]}), so result types up to "
                      f"{until:%d %b %Y} weren't pulled; the newer days were.")
            continue
        seen.update(kinds)
        _store(prop, a, b, rows, pulled_at)
        total += len(rows)
    return {"start": start.isoformat(), "end": end.isoformat(), "rows": total, "types": sorted(seen),
            "missed": missed}


def result_text(res):
    kinds = ", ".join(label(k) for k in res["types"]) or "none"
    return (f"Result types: {res['rows']:,} rows for {res['start']} to {res['end']} ({kinds})."
            + (f" {res['missed']}" if res.get("missed") else ""))


# --- reading -----------------------------------------------------------------------------------------------------
def _page_ids(c, urls):
    urls = [u for u in dict.fromkeys(urls) if u]
    if not urls:
        return [-1]
    return [r[0] for r in c.execute(f"SELECT id FROM dict WHERE kind = 'gsc_page' AND value IN "
                                    f"({','.join('?' * len(urls))})", urls)] or [-1]


def page_urls(rec):
    """The addresses Search Console may hold for a product: the one Magento serves (url_path) and url_key + .html."""
    out = []
    path = (rec.get("url_path") or "").strip().strip("/")
    key = (rec.get("url_key") or "").strip()
    if path:
        out.append(SITE + path)
    if key:
        out += [f"{SITE}{key}.html", f"{SITE}{key}"]
    return out


def for_page(prop, rec, start, end):
    """{'total': {...}, 'types': {code: {...}}, 'held': bool} for a product page between two dates. Each part has
    clicks, impressions and position (weighted by impressions). total comes from gsc_pages (all impressions)."""
    with closing(core.connect()) as c:
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        pid = pid[0] if pid else -1
        ids = _page_ids(c, page_urls(rec))
        marks = ",".join("?" * len(ids))
        t = c.execute(f"SELECT SUM(clicks), SUM(impressions), SUM(position * impressions) FROM gsc_pages_c WHERE "
                      f"prop = ? AND page IN ({marks}) AND date BETWEEN ? AND ?",
                      (pid, *ids, start.isoformat(), end.isoformat())).fetchone()
        types, held = {}, False
        if _ready(c):
            held = c.execute("SELECT 1 FROM gsc_pulls WHERE property = ? AND table_name = ? AND start_date <= ? AND "
                             "end_date >= ? LIMIT 1", (prop, TABLE, end.isoformat(), start.isoformat())).fetchone() \
                is not None
            for code, cl, im, px in c.execute(
                    f"SELECT d.value, SUM(t.clicks), SUM(t.impressions), SUM(t.position * t.impressions) FROM "
                    f"gsc_appearance_c t JOIN dict d ON d.id = t.appearance WHERE t.prop = ? AND t.page IN ({marks}) "
                    f"AND t.date BETWEEN ? AND ? GROUP BY d.value", (pid, *ids, start.isoformat(), end.isoformat())):
                types[code] = {"clicks": cl or 0, "impressions": im or 0, "position": px / im if im else None}
    total = {"clicks": t[0] or 0, "impressions": t[1] or 0, "position": t[2] / t[1] if t[1] else None}
    return {"total": total, "types": types, "held": held}


def overview(prop, start, end, top=15):
    """Live product pages with the most impressions in product boxes in the window: [{sku, name, impressions,
    boxes, boxes_clicks, snippets, clicks}], most boxes first."""
    with closing(core.connect()) as c:
        if not _ready(c):
            return []
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        if not pid:
            return []
        pid = pid[0]
        cat = c.execute("SELECT p.sku, p.name, p.url_key, v.value FROM products p LEFT JOIN product_values v ON "
                        "v.sku = p.sku AND v.code = 'url_path' WHERE p.status = '1'").fetchall()
        url_sku = {}
        for sku, name, key, path in cat:
            for u in page_urls({"url_key": key, "url_path": path}):
                url_sku.setdefault(u, (sku, name))
        id_sku = {i: url_sku[v] for i, v in c.execute("SELECT id, value FROM dict WHERE kind = 'gsc_page'")
                  if v in url_sku}
        kinds = dict(c.execute("SELECT value, id FROM dict WHERE kind = 'search_appearance'"))
        out = {}
        for page, kind, cl, im in c.execute(
                "SELECT page, appearance, SUM(clicks), SUM(impressions) FROM gsc_appearance_c WHERE prop = ? AND "
                "date BETWEEN ? AND ? GROUP BY page, appearance", (pid, start.isoformat(), end.isoformat())):
            if page not in id_sku:
                continue
            o = out.setdefault(id_sku[page], {"boxes": 0, "boxes_clicks": 0, "snippets": 0})
            if kind == kinds.get(BOXES):
                o["boxes"] += im or 0
                o["boxes_clicks"] += cl or 0
            elif kind == kinds.get(SNIPPETS):
                o["snippets"] += im or 0
        totals = {}
        for page, cl, im in c.execute("SELECT page, SUM(clicks), SUM(impressions) FROM gsc_pages_c WHERE prop = ? AND "
                                      "date BETWEEN ? AND ? GROUP BY page", (pid, start.isoformat(), end.isoformat())):
            if page in id_sku:
                t = totals.setdefault(id_sku[page], [0, 0])
                t[0] += cl or 0
                t[1] += im or 0
    rows = [{"sku": sku, "name": name, "impressions": totals.get((sku, name), [0, 0])[1],
             "clicks": totals.get((sku, name), [0, 0])[0], **o} for (sku, name), o in out.items() if o["boxes"]]
    return sorted(rows, key=lambda r: -r["boxes"])[:top]
