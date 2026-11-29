"""Product Analysis, Phase C: the blocks on each product's page that use data Houston already has. Read-only.

- chain(): the path from a search to a sale, week by week (Monday to Sunday): searched on biomania.ro (GA4 site
  search for the product's main searches), shown and clicked in Google (Search Console, the product's page), viewed,
  added to cart and bought (GA4 per product, visitors in Romania only: ga4_items_ro), and website units (WinMENTOR).
- main_searches(): the product's top 3 Google searches by impressions, preferring those made only of words in its
  name; brand, weight and 'biomania' searches are left out.
- channels_compared() and marketplace_only(): website against eMAG Marketplace, units and the average invoice
  price without VAT.
- bought_together(): sales.bundles() for one product, from website and eMAG Marketplace orders.
- seasons(): website units per calendar month, year by year (sales_units).
WinMENTOR codes come from health_products (packs, SKU/N, are counted in WinMENTOR's singles). Search Console has no
data for 23 Jun - 8 Sep 2026, so the weekly chain starts on Monday 14 Sep 2026.
"""
import datetime
import re
import unicodedata
from contextlib import closing

import pandas as pd

import analysis
import channels
import core
import search_data as sd
import winmentor as wm

WEEKS_FROM = datetime.date(2026, 9, 14)       # the first Monday after the Search Console gap
YEAR = datetime.timedelta(days=364)           # 52 weeks: the same weekdays a year earlier
SALE_CHANNELS = (channels.WEBSITE, channels.MARKETPLACE)
STOP = {"de", "din", "cu", "si", "la", "pentru", "a", "al", "ale", "in", "pe", "bio", "eco", "the", "and"}
_UNIT = re.compile(r"^\d+([.,]\d+)?(g|gr|kg|ml|l|cl|buc|x)?$")


def fold(text):
    """Lower case without diacritics: 'Băutură de ovăz' -> 'bautura de ovaz'."""
    s = unicodedata.normalize("NFKD", str(text or "")).lower()
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def words(text):
    return re.findall(r"[a-z0-9%]+", fold(text))


def content(text, drop=()):
    """The words that say what a product or a search is: no linking words, weights or brand."""
    return [w for w in words(text) if w not in STOP and not _UNIT.match(w) and w not in drop]


# --- who is who -----------------------------------------------------------------------------------------------
def product_facts(sku):
    """(product_id, url_key, name, brand, wm_code, pack_of, ean) for a catalogue SKU."""
    with closing(core.connect()) as c:
        row = c.execute("SELECT product_id, url_key, name FROM products WHERE sku = ?", (sku,)).fetchone() or ("", "", "")
        brand = c.execute("SELECT value FROM product_values WHERE sku = ? AND code = 'c2c_length'", (sku,)).fetchone()
        try:
            h = c.execute("SELECT wm_code, pack_of, ean FROM health_products WHERE sku = ?", (sku.strip(),)).fetchone()
        except Exception as e:                            # noqa: BLE001  (no pre-flight run yet)
            if not core.missing_table(e):
                raise
            h = None
    wm_code, pack, ean = h or ("", 1, "")
    return {"product_id": row[0] or "", "url_key": row[1] or "", "name": row[2] or "", "brand": (brand or [""])[0] or "",
            "wm_code": (wm_code or "").strip(), "pack_of": pack or 1, "ean": ean or ""}


def sku_of_codes():
    """{WinMENTOR code: website SKU}, the single (pack of 1) when a code has packs too."""
    out = {}
    with closing(core.connect()) as c:
        try:
            rows = c.execute("SELECT wm_code, raw_sku, pack_of FROM health_products WHERE wm_code <> '' "
                             "ORDER BY pack_of DESC").fetchall()
        except Exception as e:                            # noqa: BLE001
            if not core.missing_table(e):
                raise
            rows = []
    for code, sku, _ in rows:                              # packs first, so the single wins
        out[(code or "").strip()] = sku
    return out


# --- Search Console --------------------------------------------------------------------------------------------
def _page_ids(c, url_key):
    return sd._page_ids(c, sd.page_urls(url_key)) or [-1]


def main_searches(prop, sku, start, end, n=3):
    """[(search, impressions)]: the product page's top searches in the window, those made only of words in the
    product's name first."""
    f = product_facts(sku)
    name_words = set(content(f["name"], drop=set(words(f["brand"]))))
    with closing(core.connect()) as c:
        ids = _page_ids(c, f["url_key"])
        rows = c.execute(f"SELECT q.value, SUM(t.impressions) FROM gsc_queries_c t JOIN dict q ON q.id = t.query "
                         f"WHERE t.prop = ? AND t.page IN ({','.join('?' * len(ids))}) AND t.date BETWEEN ? AND ? "
                         f"GROUP BY t.query", (sd._prop_id(c, prop), *ids, start.isoformat(), end.isoformat())).fetchall()
    ranked = []
    for query, impr in rows:
        if analysis.BRAND.search(query or ""):
            continue
        qw = content(query)
        if not qw:
            continue
        ranked.append((0 if set(qw) <= name_words else 1, -(impr or 0), query, impr or 0))
    return [(q, i) for _, _, q, i in sorted(ranked)[:n]]


def _weeks(start, end):
    """Mondays from start's week to the last week that ends by `end`."""
    first = start - datetime.timedelta(days=start.weekday())
    last = end - datetime.timedelta(days=(end.weekday() + 1) % 7)   # the Sunday on or before end
    out, d = [], first
    while d + datetime.timedelta(days=6) <= last:
        out.append(d)
        d += datetime.timedelta(days=7)
    return out


def _monday(day):
    d = datetime.date.fromisoformat(str(day)[:10])
    return d - datetime.timedelta(days=d.weekday())


def ga4_property():
    with closing(core.connect()) as c:
        row = c.execute("SELECT property FROM ga4_totals GROUP BY property ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    return row[0] if row else None


def _pulled(c, table):
    """(first day, last day) Google Analytics pulls have covered for a table, as ISO text, or (None, None). A day with
    nothing to report has no rows, so coverage comes from the pulls, not from the rows."""
    gp = c.execute("SELECT property FROM ga4_totals GROUP BY property ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    if not gp:
        return (None, None)
    row = c.execute("SELECT MIN(start_date), MAX(end_date) FROM ga4_pulls WHERE property = ? AND table_name = ?",
                    (gp[0], table)).fetchone()
    return (row[0], row[1]) if row and row[0] else (None, None)


def _ro_items_held(c):
    return _pulled(c, "ga4_items_ro")


def site_search_last_day():
    """The newest day Google Analytics site-search pulls have covered."""
    with closing(core.connect()) as c:
        d = _pulled(c, "ga4_site_search")[1]
    return datetime.date.fromisoformat(d) if d else None


def items_by_sku(start, end):
    """{catalogue SKU: (viewed, added to cart, bought)} from ga4_items_ro, and the last day its pulls cover."""
    with closing(core.connect()) as c:
        try:
            first, last = _ro_items_held(c)
        except Exception as e:                            # noqa: BLE001  (no Analytics pull yet)
            if not core.missing_table(e):
                raise
            return {}, None
        if not last:
            return {}, None
        rows = c.execute("SELECT p.sku, SUM(i.items_viewed), SUM(i.items_added_to_cart), SUM(i.items_purchased) "
                         "FROM ga4_items_ro i JOIN products p ON p.product_id = i.item_id "
                         "WHERE i.date BETWEEN ? AND ? GROUP BY p.sku", (start.isoformat(), end.isoformat())).fetchall()
    return {s: (v or 0, a or 0, b or 0) for s, v, a, b in rows}, datetime.date.fromisoformat(last)


def sales_last_day():
    """The newest day of WinMENTOR sales Houston holds."""
    with closing(wm.connect()) as c:
        try:
            d = c.execute("SELECT MAX(doc_date) FROM sales_docs WHERE channel <> ?", (channels.NOT_SALE,)).fetchone()[0]
        except Exception as e:                            # noqa: BLE001  (channels not built yet)
            if not core.missing_table(e):
                raise
            return None
    return datetime.date.fromisoformat(d) if d else None


def _website_units_by_day(c, code, start, end):
    if not code:
        return {}
    months = wm.month_range(f"{start:%Y_%m}", f"{end:%Y_%m}")
    rows = c.execute(
        f"SELECT d.doc_date, SUM(CAST(REPLACE(l.c5, ',', '.') AS REAL)) FROM wm_sales_month l JOIN sales_docs d "
        f"ON d.company = l.company AND d.month = l.period AND d.doc = l.c15 WHERE d.channel = ? AND "
        f"d.month IN ({','.join('?' * len(months))}) AND TRIM(l.c3) = ? AND d.doc_date BETWEEN ? AND ? "
        f"GROUP BY d.doc_date", (channels.WEBSITE, *months, code, start.isoformat(), end.isoformat())).fetchall()
    return {d: q or 0 for d, q in rows}


def _gsc_days(c, prop, start, stop):
    return {d for (d,) in c.execute("SELECT date FROM gsc_totals WHERE property = ? AND date BETWEEN ? AND ?",
                                    (prop, start.isoformat(), stop.isoformat()))}


def chain(prop, sku, end=None):
    """The chain week by week since 14 Sep 2026, and the same weeks 52 weeks earlier.
    Returns (now DataFrame, a year earlier DataFrame, notes). Both have one row per week, in the same order:
    week, searched, impressions, clicks, ctr, position, viewed, added, bought, units. A value is None when its source
    doesn't hold that whole week. viewed / added / bought are Google Analytics item counts: added and bought count
    units (quantities), not visits."""
    end = end or analysis.latest_day(prop)
    weeks = _weeks(WEEKS_FROM, end) if end else []
    f = product_facts(sku)
    notes = {"weeks": weeks, "end": end, "facts": f}
    if not weeks:
        return pd.DataFrame(), pd.DataFrame(), notes
    a, b = weeks[0], weeks[-1] + datetime.timedelta(days=6)
    mains = main_searches(prop, sku, a, b)
    notes["main_searches"] = mains
    wanted = [set(content(q)) for q, _ in mains]
    gp = ga4_property()

    def links(start, stop):
        out = {}
        with closing(wm.connect()) as c:
            ids = _page_ids(c, f["url_key"])
            gsc_days = _gsc_days(c, prop, start, stop)
            for day, impr, clicks, px in c.execute(
                    f"SELECT date, SUM(impressions), SUM(clicks), SUM(position * impressions) FROM gsc_pages_c "
                    f"WHERE prop = ? AND page IN ({','.join('?' * len(ids))}) AND date BETWEEN ? AND ? GROUP BY date",
                    (sd._prop_id(c, prop), *ids, start.isoformat(), stop.isoformat())):
                w = out.setdefault(_monday(day), {})
                w["impressions"] = w.get("impressions", 0) + (impr or 0)
                w["clicks"] = w.get("clicks", 0) + (clicks or 0)
                w["px"] = w.get("px", 0.0) + (px or 0.0)
            search_days = _pulled(c, "ga4_site_search")
            if gp:
                if wanted:
                    for day, term, n in c.execute("SELECT date, search_term, SUM(searches) FROM ga4_site_search WHERE "
                                                  "property = ? AND date BETWEEN ? AND ? GROUP BY date, search_term",
                                                  (gp, start.isoformat(), stop.isoformat())):
                        tw = set(content(term))
                        if any(ws and ws <= tw for ws in wanted):
                            w = out.setdefault(_monday(day), {})
                            w["searched"] = w.get("searched", 0) + (n or 0)
            held = _ro_items_held(c)
            if held[1] and f["product_id"]:
                for day, v, ad, bo in c.execute(
                        "SELECT date, SUM(items_viewed), SUM(items_added_to_cart), SUM(items_purchased) FROM ga4_items_ro "
                        "WHERE item_id = ? AND date BETWEEN ? AND ? GROUP BY date",
                        (f["product_id"], start.isoformat(), stop.isoformat())):
                    w = out.setdefault(_monday(day), {})
                    for k, x in (("viewed", v), ("added", ad), ("bought", bo)):
                        w[k] = w.get(k, 0) + (x or 0)
            for day, q in _website_units_by_day(c, f["wm_code"], start, stop).items():
                w = out.setdefault(_monday(day), {})
                w["units"] = w.get("units", 0) + q
        return out, held, gsc_days, search_days

    def rows(mondays, got, held, gsc_days, search_days, wm_to):
        ga4_from = datetime.date.fromisoformat(held[0]) if held[0] else None
        ga4_to = datetime.date.fromisoformat(held[1]) if held[1] else None
        out = []
        for w in mondays:
            x, sunday = got.get(w, {}), w + datetime.timedelta(days=6)
            days = {(w + datetime.timedelta(days=i)).isoformat() for i in range(7)}
            has_gsc = days <= gsc_days
            has_ga4 = bool(ga4_from and ga4_to and ga4_from <= w and sunday <= ga4_to)
            has_search = bool(search_days[0] and search_days[0] <= w.isoformat() and sunday.isoformat() <= search_days[1])
            has_wm = bool(wm_to and sunday <= wm_to)
            impr, clicks = x.get("impressions", 0), x.get("clicks", 0)
            out.append({"week": w, "searched": x.get("searched", 0) if has_search else None,
                        "impressions": impr if has_gsc else None, "clicks": clicks if has_gsc else None,
                        "ctr": clicks / impr * 100 if has_gsc and impr else None,
                        "position": x["px"] / impr if has_gsc and impr else None,
                        "viewed": x.get("viewed", 0) if has_ga4 else None, "added": x.get("added", 0) if has_ga4 else None,
                        "bought": x.get("bought", 0) if has_ga4 else None, "units": x.get("units", 0) if has_wm else None})
        return pd.DataFrame(out)

    wm_to = sales_last_day()
    got, held, gsc_days, search_days = links(a, b)
    now = rows(weeks, got, held, gsc_days, search_days, wm_to)
    got0, _, gsc0, search0 = links(a - YEAR, b - YEAR)
    before = rows([w - YEAR for w in weeks], got0, held, gsc0, search0, wm_to)
    notes.update({"ga4_items_ro": held, "sales_to": wm_to, "site_search_to": site_search_last_day(),
                  "from": a, "to": b, "from_before": a - YEAR, "to_before": b - YEAR})
    return now, before, notes


# --- website against eMAG Marketplace ----------------------------------------------------------------------------
def last_months(n=12):
    """The newest n complete months of WinMENTOR sales ('yyyy_MM'), oldest first: the month of the newest sale
    counts only if that sale is on its last day."""
    day = sales_last_day()
    if not day:
        return []
    nxt = day + datetime.timedelta(days=1)
    last = f"{day:%Y_%m}" if nxt.month != day.month else wm.month_add(f"{day:%Y_%m}", -1)
    return wm.month_range(wm.month_add(last, -(n - 1)), last)


def months_text(months):
    if not months:
        return ""
    a, b = months[0], months[-1]
    return f"{wm.month_label(a)} – {wm.month_label(b)}" if a != b else wm.month_label(a)


def _by_channel(c, months, code=None):
    """{(code, channel): (units, value)} for website and eMAG Marketplace lines in the months."""
    if not months:
        return {}
    where = "AND TRIM(l.c3) = ?" if code else "AND TRIM(COALESCE(l.c3, '')) <> ''"
    rows = c.execute(
        f"SELECT TRIM(l.c3), d.channel, SUM(CAST(REPLACE(l.c5, ',', '.') AS REAL)), "
        f"SUM(CAST(REPLACE(l.c5, ',', '.') AS REAL) * CAST(REPLACE(l.c7, ',', '.') AS REAL)) "
        f"FROM wm_sales_month l JOIN sales_docs d ON d.company = l.company AND d.month = l.period AND d.doc = l.c15 "
        f"WHERE d.channel IN (?, ?) AND d.month IN ({','.join('?' * len(months))}) {where} "
        f"GROUP BY TRIM(l.c3), d.channel", (*SALE_CHANNELS, *months, *([code] if code else []))).fetchall()
    return {(k, ch): (q or 0, v or 0) for k, ch, q, v in rows}


def all_channels(code, months):
    """{channel: units} for one WinMENTOR code over the months, every channel (samples and donations excluded)."""
    if not code or not months:
        return {}
    with closing(wm.connect()) as c:
        try:
            rows = c.execute(f"SELECT channel, SUM(qty) FROM sales_units WHERE code = ? AND month IN "
                             f"({','.join('?' * len(months))}) GROUP BY channel", (code, *months)).fetchall()
        except Exception as e:                            # noqa: BLE001  (channels not built yet)
            if not core.missing_table(e):
                raise
            rows = []
    return {ch: q or 0 for ch, q in rows if q}


def last_sale(code, channel):
    """The date of the newest invoice line for this code in this channel, or None."""
    if not code:
        return None
    with closing(wm.connect()) as c:
        row = c.execute("SELECT MAX(d.doc_date) FROM wm_sales_month l JOIN sales_docs d ON d.company = l.company AND "
                        "d.month = l.period AND d.doc = l.c15 WHERE d.channel = ? AND TRIM(l.c3) = ? AND "
                        "CAST(REPLACE(l.c5, ',', '.') AS REAL) > 0", (channel, code)).fetchone()
    return datetime.date.fromisoformat(row[0]) if row and row[0] else None


def channels_compared(sku, n=12):
    """This product on the website and on eMAG Marketplace over the newest n complete months: (per month DataFrame
    month/website/marketplace units, {channel: (units, average price without VAT)}, months)."""
    code = product_facts(sku)["wm_code"]
    months = last_months(n)
    if not code or not months:
        return pd.DataFrame(), {}, months
    with closing(wm.connect()) as c:
        rows = c.execute(
            f"SELECT d.month, d.channel, SUM(CAST(REPLACE(l.c5, ',', '.') AS REAL)) FROM wm_sales_month l "
            f"JOIN sales_docs d ON d.company = l.company AND d.month = l.period AND d.doc = l.c15 "
            f"WHERE d.channel IN (?, ?) AND d.month IN ({','.join('?' * len(months))}) AND TRIM(l.c3) = ? "
            f"GROUP BY d.month, d.channel", (*SALE_CHANNELS, *months, code)).fetchall()
        totals = _by_channel(c, months, code)
    per = {(m, ch): q or 0 for m, ch, q in rows}
    df = pd.DataFrame([{"month": m, "Website": per.get((m, channels.WEBSITE), 0),
                        "eMAG Marketplace": per.get((m, channels.MARKETPLACE), 0)} for m in months])
    prices = {ch: (u, v / u if u else None) for (k, ch), (u, v) in totals.items()}
    return df, prices, months


def marketplace_only(n=12, min_units=10, share=0.25, top=20):
    """Products that sold at least min_units on eMAG Marketplace in the newest n months, with website units at most
    `share` of that. DataFrame: sku, SKU, Product, marketplace, website, price_marketplace, price_website."""
    months = last_months(n)
    if not months:
        return pd.DataFrame(), months
    with closing(wm.connect()) as c:
        got = _by_channel(c, months)
        names = {s.strip(): n for s, n in c.execute("SELECT sku, name FROM products")}
    skus = sku_of_codes()
    rows = []
    for code in {k for k, _ in got}:
        mu, mv = got.get((code, channels.MARKETPLACE), (0, 0))
        wu, wv = got.get((code, channels.WEBSITE), (0, 0))
        if mu >= min_units and wu <= mu * share:
            sku = skus.get(code, "")
            rows.append({"sku": sku, "SKU": (sku or code).strip(), "Product": names.get((sku or "").strip(), "") or code,
                         "marketplace": mu, "website": wu, "price_marketplace": mv / mu if mu else None,
                         "price_website": wv / wu if wu else None})
    df = pd.DataFrame(rows, columns=["sku", "SKU", "Product", "marketplace", "website", "price_marketplace",
                                     "price_website"])
    return df.sort_values(["marketplace", "website"], ascending=[False, True]).head(top).reset_index(drop=True), months


# --- bought together ---------------------------------------------------------------------------------------------
def bought_together(sku, n=12, top=15):
    """sales.bundles() for this product over the newest n months, website and eMAG Marketplace orders.
    Returns (DataFrame with also_sku, orders with this product, months)."""
    import sales
    code = product_facts(sku)["wm_code"]
    months = last_months(n)
    if not code or not months:
        return pd.DataFrame(), 0, months
    df, _ = sales.bundles(months[0], months[-1], list(SALE_CHANNELS), min_orders=2, top=top, only_code=code)
    skus = sku_of_codes()
    df = df.assign(also_sku=[skus.get(k, "") for k in df["also_code"]]) if not df.empty else df.assign(also_sku=[])
    return df, df.attrs.get("product_orders", 0), months


# --- seasons -----------------------------------------------------------------------------------------------------
# Bottom to top in the stacked chart; any other channel goes on top in its own colour.
CHANNEL_ORDER = [channels.BEBETEI, channels.WHOLESALE, channels.B2B, channels.MARKETPLACE, channels.WEBSITE,
                 channels.OFFLINE, channels.UNKNOWN]


def monthly_by_channel(sku, n=36):
    """Units per full month and sales channel, every channel (samples and donations are not sales), for the newest
    n full months, starting at the product's first sale in them. Returns (DataFrame month, channel, units; months)."""
    code = product_facts(sku)["wm_code"]
    months = last_months(n)
    empty = pd.DataFrame(columns=["month", "channel", "units"])
    if not code or not months:
        return empty, months
    with closing(wm.connect()) as c:
        try:
            rows = c.execute(f"SELECT month, channel, SUM(qty) FROM sales_units WHERE code = ? AND month IN "
                             f"({','.join('?' * len(months))}) GROUP BY month, channel", (code, *months)).fetchall()
        except Exception as e:                            # noqa: BLE001  (channels not built yet)
            if not core.missing_table(e):
                raise
            rows = []
    df = pd.DataFrame([r for r in rows if r[2]], columns=["month", "channel", "units"])
    if df.empty:
        return empty, months
    months = [m for m in months if m >= df["month"].min()]
    return df.sort_values(["month", "channel"]).reset_index(drop=True), months
