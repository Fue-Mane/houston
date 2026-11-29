"""Google Search Console: sign-in, and pulls into data/houston.db.

Sign-in is shared with Google Analytics: see google_auth.py.

Four tables, all daily, all with the date each row was pulled:
- gsc_totals    whole site per day. Matches the Search Console graph.
- gsc_pages     per page, device left blank: asking Google for the device too loses about two thirds of the
                clicks (measured 3 Nov 2026). Includes anonymised queries, so it adds up to about the site total.
- gsc_queries   per query, page and device. Google leaves out anonymised queries here,
                so these sums are lower than gsc_totals. That is expected.
- gsc_searches  per query, without the page: Google counts each search once and gives the site's best
                position, as in Search Console's Queries tab. Also without anonymised queries.
One property since 3 Nov 2026, sc-domain:biomania.ro: see history_until().
"""
import datetime
import time
from contextlib import closing

import core

import google_auth
from google_auth import GoogleError, sign_in, sign_out  # noqa: F401  (used by the Search Console page)

SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
HISTORY_DAYS = 486          # Search Console keeps about 16 months
ROW_LIMIT = 25000           # the API's maximum per request

TABLES = {
    "gsc_totals": (["date"], ["date"]),
    "gsc_pages": (["date", "page"], ["date", "page"]),
    "gsc_queries": (["date", "query", "page", "device"], ["date", "query", "page", "device"]),
    "gsc_searches": (["date", "query"], ["date", "query"]),
}


def status():
    st = google_auth.status(SCOPE)
    return "not_signed_in" if st == "needs_permission" else st


def service():
    from googleapiclient.discovery import build
    return build("searchconsole", "v1", credentials=google_auth.credentials(), cache_discovery=False)


def _execute(request, attempts=6):
    return google_auth.execute(request, "Search Console", attempts, sleep=lambda s: time.sleep(s))


def properties(svc=None):
    svc = svc or service()
    entries = _execute(svc.sites().list()).get("siteEntry", [])
    return sorted((e["siteUrl"], e.get("permissionLevel", "")) for e in entries)


# --- pulling -------------------------------------------------------------------
def latest_date(prop):
    with closing(core.connect()) as c:
        row = c.execute("SELECT MAX(date) FROM gsc_totals WHERE property = ?", (prop,)).fetchone()
    return row[0] if row and row[0] else None


def _table_resume(prop, table, today):
    """3 days before the latest day stored in this table (Google can finalise late days later), or 16 months back.
    Each table resumes from its own data, so a pull that stopped after the totals still fetches the detail."""
    with closing(core.connect()) as c:
        if table == "gsc_totals":
            row = c.execute("SELECT MAX(date) FROM gsc_totals WHERE property = ?", (prop,)).fetchone()
        else:
            pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
            row = c.execute(f"SELECT MAX(date) FROM {table}_c WHERE prop = ?", pid).fetchone() if pid else None
    if row and row[0]:
        return datetime.date.fromisoformat(row[0]) - datetime.timedelta(days=3)
    return today - datetime.timedelta(days=HISTORY_DAYS)


def _fetch(svc, prop, start, end, dimensions):
    rows, start_row = [], 0
    while True:
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": dimensions,
                "rowLimit": ROW_LIMIT, "startRow": start_row, "dataState": "final", "type": "web"}
        resp = _execute(svc.searchanalytics().query(siteUrl=prop, body=body))
        batch = resp.get("rows", [])
        rows += batch
        if len(batch) < ROW_LIMIT:
            return rows
        start_row += ROW_LIMIT


# --- one property since 3 Nov 2026 -----------------------------------------------------------------
# Houston's Search Console is sc-domain:biomania.ro. Google sends that property only from 9 Sep 2026, so
# merge_search_console.py filed the older history, from https://www.biomania.ro/, under it and wrote the last
# day of that history in settings (gsc_www_history_until). Days up to then are still asked of the old property,
# so a table pulled for the first time (gsc_searches) gets its history the same way.
OLD_PROPERTY = "https://www.biomania.ro/"


def history_until():
    v = core.setting("gsc_www_history_until")
    return datetime.date.fromisoformat(v) if v else None


def _check_property(prop, until):
    if until and prop == OLD_PROPERTY:
        raise GoogleError(f"{OLD_PROPERTY} was merged into sc-domain:biomania.ro: choose that property.")
    if not until and prop.startswith("sc-domain:") and latest_date(OLD_PROPERTY):
        raise GoogleError("Run merge_search_console.py first (close Houston, run it, start Houston again), so the "
                          f"history from {OLD_PROPERTY} is kept under the domain property.")


def _history_fetched(prop, table, until):
    """True once the table holds days up to `until` (the merged history), or a pull of them has completed."""
    day = until.isoformat()
    with closing(core.connect()) as c:
        if c.execute("SELECT 1 FROM gsc_pulls WHERE property = ? AND table_name = ? AND start_date <= ? LIMIT 1",
                     (prop, table, day)).fetchone():
            return True
        if table == "gsc_totals":
            return c.execute("SELECT 1 FROM gsc_totals WHERE property = ? AND date <= ? LIMIT 1",
                             (prop, day)).fetchone() is not None
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        return bool(pid) and c.execute(f"SELECT 1 FROM {table}_c WHERE prop = ? AND date <= ? LIMIT 1",
                                       (pid[0], day)).fetchone() is not None


PAGES_LAYOUT = "date,page"     # settings.gsc_pages_layout once gsc_pages holds per day and page only


def _finish_pages_layout(prop, first):
    """gsc_pages now holds per day and page from `first` on. Older days, which Google no longer holds, are deleted
    rather than left in the old per-device kind (a third of the clicks)."""
    with closing(core.connect()) as c, c:
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        if pid:
            c.execute("DELETE FROM gsc_pages_c WHERE prop = ? AND date < ?", (pid[0], first.isoformat()))
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('gsc_pages_layout', ?)", (PAGES_LAYOUT,))


def _short(e):
    s = str(e)
    return "no permission for it" if "sufficient permission" in s else s[:160]


def _split(start, end, until):
    """A month cut at the last day of the old property's history."""
    if until and start <= until < end:
        return [(start, until), (until + datetime.timedelta(days=1), end)]
    return [(start, end)]


def pull(prop, start=None, end=None, progress=lambda f, t: None, svc=None):
    """Pull [start, end] into every table, replacing any rows already stored for those dates.
    Default: the full 16 months the first time; afterwards each table from 3 days before its own latest stored date.
    Days up to history_until() are asked of the old property and stored under prop."""
    svc = svc or service()
    until = history_until()
    _check_property(prop, until)
    today = datetime.date.today()
    end = end or today - datetime.timedelta(days=1)
    starts = {t: start or _table_resume(prop, t, today) for t in TABLES}
    relayout = not start and core.setting("gsc_pages_layout") != PAGES_LAYOUT
    if relayout:                                     # pages were stored per device: fetch all 16 months again
        starts["gsc_pages"] = today - datetime.timedelta(days=HISTORY_DAYS)
    order = list(TABLES)
    jobs = [(a, order.index(t), b, t) for t in TABLES
            for m_start, m_end in google_auth.month_chunks(starts[t], end)
            for a, b in _split(m_start, m_end, until)]
    if until and not start:                          # a table whose history was never fetched gets it again
        first = today - datetime.timedelta(days=HISTORY_DAYS)
        for t in TABLES:
            if starts[t] > until and not _history_fetched(prop, t, until):
                jobs += [(a, order.index(t), b, t) for a, b in google_auth.month_chunks(first, until)]
    jobs.sort()
    pulled_at, counts = core.now(), {t: 0 for t in TABLES}
    refused, missed = None, set()
    for step, (m_start, _, m_end, table) in enumerate(jobs, 1):
        dims, cols = TABLES[table]
        progress(step / max(len(jobs), 1), f"{table}: {m_start:%b %Y}")
        source = OLD_PROPERTY if until and m_end <= until else prop
        if source == OLD_PROPERTY and refused:
            missed.add(table)
            continue
        try:
            rows = _fetch(svc, source, m_start, m_end, dims)
        except GoogleError as e:
            if source != OLD_PROPERTY:
                raise
            refused = e                              # the old property: skip its history, keep pulling the rest
            missed.add(table)
            continue
        with closing(core.connect()) as c, c:
            if table == "gsc_totals":
                records = [(prop, *r["keys"], int(r.get("clicks", 0)), int(r.get("impressions", 0)),
                            float(r.get("ctr", 0)), float(r.get("position", 0)), pulled_at) for r in rows]
                c.execute("DELETE FROM gsc_totals WHERE property = ? AND date BETWEEN ? AND ?",
                          (prop, m_start.isoformat(), m_end.isoformat()))
                c.executemany(f"INSERT OR REPLACE INTO gsc_totals VALUES ({', '.join('?' * 7)})", records)
            else:  # compact storage: see core.write_compact
                records = [dict({"device": ""}, **dict(zip(dims, r["keys"])), clicks=int(r.get("clicks", 0)),
                                impressions=int(r.get("impressions", 0)), position=float(r.get("position", 0)))
                           for r in rows]
                core.write_compact(c, table, prop, m_start.isoformat(), m_end.isoformat(), records)
            c.execute("INSERT INTO gsc_pulls VALUES (?, ?, ?, ?, ?, ?)",
                      (pulled_at, prop, table, m_start.isoformat(), m_end.isoformat(), len(records)))
        counts[table] += len(records)
    if relayout and "gsc_pages" not in missed:
        _finish_pages_layout(prop, starts["gsc_pages"])
    if refused:
        raise GoogleError(
            f"Pulled the newer days ({', '.join(f'{n:,} rows into {t}' for t, n in counts.items())}), but not the "
            f"history up to {until:%d %b %Y} for {', '.join(sorted(missed))}: Google refused {OLD_PROPERTY} "
            f"({_short(refused)}). In Search Console, signed in with the Google account Houston uses, add the "
            f"property {OLD_PROPERTY} (Add property, URL prefix); it should verify on its own, since the domain is "
            "verified. Then press Update again: the missing history is fetched then.")
    return {"start": min(min(starts.values()), end).isoformat(), "end": end.isoformat(), "rows": counts}


def missing_ranges(prop):
    """Runs of dates with no stored rows, between the first and last stored day."""
    return google_auth.missing_ranges("gsc_totals", prop)


def incomplete_ranges(prop):
    """Runs of days that have site totals but whose page or query detail was never pulled successfully
    (a pull that stopped partway). Judged from gsc_pulls, which records only completed fetches; days before a
    table's first recorded pull aren't judged. [(from, to, days)]."""
    with closing(core.connect()) as c:
        days = [r[0] for r in c.execute("SELECT date FROM gsc_totals WHERE property = ? ORDER BY date", (prop,))]
        spans = {t: c.execute("SELECT start_date, end_date FROM gsc_pulls WHERE property = ? AND table_name = ?",
                              (prop, t)).fetchall() for t in ("gsc_pages", "gsc_queries")}
    covered, first = {}, {}
    for t, rows in spans.items():
        if not rows:
            continue
        first[t] = min(a for a, _ in rows)
        cov = covered[t] = set()
        for a, b in rows:
            d, stop = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
            while d <= stop:
                cov.add(d.isoformat())
                d += datetime.timedelta(days=1)
    bad = [datetime.date.fromisoformat(d) for d in days
           if any(d >= first[t] and d not in covered[t] for t in covered)]
    runs = []
    for d in bad:
        if runs and (d - runs[-1][1]).days == 1:
            runs[-1][1] = d
        else:
            runs.append([d, d])
    return [(a, b, (b - a).days + 1) for a, b in runs]


def totals(prop, start, end):
    """Sums for a date range, from gsc_totals, to compare with the Search Console graph."""
    with closing(core.connect()) as c:
        clicks, impr, pos_x_impr, days = c.execute(
            "SELECT SUM(clicks), SUM(impressions), SUM(position * impressions), COUNT(*) FROM gsc_totals "
            "WHERE property = ? AND date BETWEEN ? AND ?", (prop, start, end)).fetchone()
    if not days:
        return None
    return {"days": days, "clicks": clicks or 0, "impressions": impr or 0,
            "ctr": (clicks or 0) / impr if impr else 0.0, "position": pos_x_impr / impr if impr else 0.0}
