"""Google's view of each product page: Search Console's URL Inspection API (searchconsole v1, urlInspection.index.
inspect), one row per inspection in url_inspections, so the history of Google's visits builds up week by week.

- run(): inspects the product pages not inspected in the last 7 days (the weekly run), newest catalogue first, and
  stops cleanly at Google's limit. Google allows 2,000 inspections a day and 600 a minute per Search Console
  property (Search Central blog, 31 Jan 2022).
- inspect_one(): one page, now (the Inspect button on the product page).
- latest(), history(), first_visit_after(): what the product page and "did our changes work" read.
The address inspected is the one Magento serves (url_path), on the property Search Console data comes from.
lastCrawlTime is Google's latest visit at the time of the inspection; with a weekly run, a visit can be seen up to
a week late, and when Google visits twice between two runs only the second visit is seen.
"""
import datetime
import json
from contextlib import closing

import core
import google_auth
from google_auth import GoogleError  # noqa: F401

SITE = "https://www.biomania.ro/"
EVERY_DAYS = 7
DAY_LIMIT = 2000

SCHEMA = """
CREATE TABLE IF NOT EXISTS url_inspections (inspected_at TEXT, property TEXT, sku TEXT, url TEXT, verdict TEXT,
    coverage_state TEXT, indexing_state TEXT, robots_state TEXT, page_fetch_state TEXT, last_crawl TEXT,
    crawled_as TEXT, google_canonical TEXT, user_canonical TEXT, rich_verdict TEXT, rich_items TEXT, link TEXT,
    error TEXT, PRIMARY KEY (inspected_at, url));
CREATE INDEX IF NOT EXISTS ix_url_inspections_sku ON url_inspections (sku, inspected_at);
"""


def connect():
    c = core.connect()
    if not core.READ_ONLY:
        c.executescript(SCHEMA)
    return c


def _table_ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name = 'url_inspections'").fetchone())


def product_pages():
    """[(sku, address)] for every enabled product, the address Magento serves (url_path, else url_key + .html)."""
    with closing(core.connect()) as c:
        rows = c.execute(
            "SELECT p.sku, COALESCE(NULLIF(TRIM(v.value), ''), CASE WHEN TRIM(COALESCE(p.url_key, '')) <> '' "
            "THEN TRIM(p.url_key) || '.html' END) FROM products p LEFT JOIN product_values v ON v.sku = p.sku "
            "AND v.code = 'url_path' WHERE COALESCE(p.status, '1') IN ('1', 'Enabled', 'enabled')").fetchall()
    return [(sku, SITE + path.strip("/")) for sku, path in rows if path]


def _parse(resp):
    r = (resp or {}).get("inspectionResult") or {}
    idx = r.get("indexStatusResult") or {}
    rich = r.get("richResultsResult") or {}
    items = [{"type": d.get("richResultType", ""),
              "items": [{"name": i.get("name", ""),
                         "issues": [{"message": x.get("issueMessage", ""), "severity": x.get("severity", "")}
                                    for x in i.get("issues") or []]} for i in d.get("items") or []]}
             for d in rich.get("detectedItems") or []]
    return {"verdict": idx.get("verdict", ""), "coverage_state": idx.get("coverageState", ""),
            "indexing_state": idx.get("indexingState", ""), "robots_state": idx.get("robotsTxtState", ""),
            "page_fetch_state": idx.get("pageFetchState", ""), "last_crawl": idx.get("lastCrawlTime", ""),
            "crawled_as": idx.get("crawledAs", ""), "google_canonical": idx.get("googleCanonical", ""),
            "user_canonical": idx.get("userCanonical", ""), "rich_verdict": rich.get("verdict", ""),
            "rich_items": json.dumps(items, ensure_ascii=False), "link": r.get("inspectionResultLink", "")}


def _save(prop, sku, url, parsed, error=""):
    row = {k: "" for k in ("verdict", "coverage_state", "indexing_state", "robots_state", "page_fetch_state",
                           "last_crawl", "crawled_as", "google_canonical", "user_canonical", "rich_verdict",
                           "rich_items", "link")}
    row.update(parsed or {})
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:23]   # milliseconds: two inspections never clash
    with closing(connect()) as c, c:
        c.execute("INSERT OR REPLACE INTO url_inspections VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (stamp, prop, sku, url, row["verdict"], row["coverage_state"], row["indexing_state"],
                   row["robots_state"], row["page_fetch_state"], row["last_crawl"], row["crawled_as"],
                   row["google_canonical"], row["user_canonical"], row["rich_verdict"], row["rich_items"],
                   row["link"], error))


def _is_quota(err):
    text = str(err).lower()
    return "quota" in text or "rate limit" in text or "429" in text


def _call(svc, prop, url):
    req = svc.urlInspection().index().inspect(body={"inspectionUrl": url, "siteUrl": prop, "languageCode": "en-US"})
    return google_auth.execute(req, "Search Console URL Inspection", attempts=2, give_up=_is_quota)


def inspect_one(prop, sku, url, svc=None):
    """Inspect one page now and store the answer. Returns the parsed answer."""
    import google_sc
    svc = svc or google_sc.service()
    parsed = _parse(_call(svc, prop, url))
    _save(prop, sku, url, parsed)
    return parsed


def used_today(prop):
    with closing(connect()) as c:
        return c.execute("SELECT COUNT(*) FROM url_inspections WHERE property = ? AND substr(inspected_at, 1, 10) = ?",
                         (prop, datetime.date.today().isoformat())).fetchone()[0]


def due(prop, days=EVERY_DAYS):
    """[(sku, address)] not inspected in the last `days` days, never-inspected first, then the oldest."""
    pages = product_pages()
    with closing(connect()) as c:
        last = dict(c.execute("SELECT url, MAX(inspected_at) FROM url_inspections WHERE property = ? AND error = '' "
                              "GROUP BY url", (prop,)).fetchall())
    cut = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    todo = [(last.get(url) or "", sku, url) for sku, url in pages if (last.get(url) or "") < cut]
    return [(sku, url) for _, sku, url in sorted(todo)]


def run(prop, progress=lambda f, t: None, svc=None, limit=None):
    """The weekly run: inspect every due product page, within today's allowance. Returns {'inspected', 'errors',
    'left', 'stopped'}: 'stopped' says why it ended early (Google's limit), else None."""
    import google_sc
    todo = due(prop)
    room = DAY_LIMIT - used_today(prop)
    if limit is not None:
        room = min(room, limit)
    if room <= 0:
        return {"inspected": 0, "errors": 0, "left": len(todo),
                "stopped": "Today's 2,000 inspections are used up. Press again tomorrow: Houston continues."}
    svc = svc or google_sc.service()
    done = errors = in_a_row = 0
    stopped = None
    for i, (sku, url) in enumerate(todo[:room]):
        progress((i + 1) / max(min(len(todo), room), 1), f"{i + 1} of {min(len(todo), room)}: {url[len(SITE):]}")
        try:
            _save(prop, sku, url, _parse(_call(svc, prop, url)))
            done += 1
            in_a_row = 0
        except GoogleError as e:
            if _is_quota(e):
                stopped = f"Google's limit was reached ({e}). Press again later: Houston continues where it stopped."
                break
            _save(prop, sku, url, {}, error=str(e)[:500])
            errors += 1
            in_a_row += 1
            if in_a_row >= 3:                          # the same refusal on every page: stop and say why
                stopped = f"Google refused three pages in a row, so the run stopped. Google said: {e}"
                break
    left = len(due(prop))
    if not stopped and left and limit is None and room < len(todo):
        stopped = "Today's 2,000 inspections are used up. Press again tomorrow: Houston continues."
    return {"inspected": done, "errors": errors, "left": left, "stopped": stopped}


def status(prop):
    """{'pages', 'fresh' (inspected in the last 7 days), 'last' (newest inspection), 'today'}."""
    pages = product_pages()
    with closing(connect()) as c:
        last = c.execute("SELECT MAX(inspected_at) FROM url_inspections WHERE property = ?", (prop,)).fetchone()[0]
    return {"pages": len(pages), "fresh": len(pages) - len(due(prop)), "last": last, "today": used_today(prop)}


def _rows(c, sku, newest_first=True):
    if not _table_ready(c):
        return []
    c.row_factory = None
    cols = [r[1] for r in c.execute("PRAGMA table_info(url_inspections)")]
    rows = c.execute(f"SELECT * FROM url_inspections WHERE TRIM(sku) = ? ORDER BY inspected_at "
                     f"{'DESC' if newest_first else 'ASC'}", (sku.strip(),)).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def latest(sku):
    """The newest inspection of a product's page without an error, or None."""
    with closing(core.connect()) as c:
        rows = [r for r in _rows(c, sku) if not r["error"]]
    return rows[0] if rows else None


def history(sku):
    """Every inspection of a product's page, newest first."""
    with closing(core.connect()) as c:
        return _rows(c, sku)


def crawl_local(text):
    """Google's lastCrawlTime ('2026-10-30T08:39:51Z') as a naive local datetime, or None."""
    if not text:
        return None
    try:
        return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


def visits(sku):
    """Google's visits seen so far, as local datetimes, oldest first (one per distinct lastCrawlTime)."""
    with closing(core.connect()) as c:
        seen = sorted({r["last_crawl"] for r in _rows(c, sku, newest_first=False) if r["last_crawl"] and not r["error"]})
    return [d for d in (crawl_local(s) for s in seen) if d]


def first_visit_after(sku, when):
    """The first of Google's visits seen after `when` (a local datetime), or None if none seen yet."""
    later = [v for v in visits(sku) if v > when]
    return later[0] if later else None
