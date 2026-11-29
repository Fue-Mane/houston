"""Read-only test, 3 Nov 2026: where do the per-page clicks go missing?

In both Search Console properties, the per-page clicks Houston stores add up to about a third of the site's total
clicks (Oct 2026: 137 against 412). Houston stores every row Google sends (checked: rows sent = rows stored), so the
difference is in what Google sends. Third-party reports (not Google's own documentation) say Google returns far
fewer clicks when the page is asked for together with another dimension; Houston's per-page table asks for page and
device together.

This asks Google for October 2026 in seven ways, for both properties, and prints rows, clicks and impressions for
each, next to what Houston holds. It writes nothing: not to Houston's database, not to Google.
Run from the Houston folder:   .\\.venv\\Scripts\\python.exe test_gsc_dimensions.py
Then paste everything it prints into the chat.
"""
import datetime
import sqlite3
from contextlib import closing
from pathlib import Path

import google_sc

START, END = datetime.date(2026, 10, 1), datetime.date(2026, 10, 31)
PROPERTIES = ["sc-domain:biomania.ro", "https://www.biomania.ro/"]
WAYS = [("site total, no dimension", []),
        ("per day (what gsc_totals holds)", ["date"]),
        ("per page", ["page"]),
        ("per day and page", ["date", "page"]),
        ("per day, page and device (what gsc_pages holds)", ["date", "page", "device"]),
        ("per day and search (what gsc_searches holds)", ["date", "query"]),
        ("per day, search, page and device (what gsc_queries holds)", ["date", "query", "page", "device"])]
DB = Path(__file__).resolve().parent / "data" / "houston.db"


def held(prop):
    """What Houston's database holds for October 2026 (opened read-only)."""
    if not DB.exists():
        return {}
    a, b = START.isoformat(), END.isoformat()
    with closing(sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)) as c:
        pid = c.execute("SELECT id FROM dict WHERE kind = 'property' AND value = ?", (prop,)).fetchone()
        out = {"gsc_totals": c.execute("SELECT SUM(clicks), SUM(impressions) FROM gsc_totals WHERE property = ? AND "
                                       "date BETWEEN ? AND ?", (prop, a, b)).fetchone()}
        for t in ("gsc_pages_c", "gsc_queries_c", "gsc_searches_c"):
            try:
                out[t.replace("_c", "")] = c.execute(f"SELECT SUM(clicks), SUM(impressions) FROM {t} WHERE prop = ? "
                                                     "AND date BETWEEN ? AND ?", (pid[0] if pid else -1, a, b)).fetchone()
            except sqlite3.OperationalError:
                pass
    return out


def main(svc=None):
    svc = svc or google_sc.service()
    for prop in PROPERTIES:
        print(f"\n{prop}, {START:%d %b} to {END:%d %b %Y}")
        for label, dims in WAYS:
            try:
                rows = google_sc._fetch(svc, prop, START, END, dims)
            except google_sc.GoogleError as e:
                print(f"  {label}: Google refused: {e}")
                continue
            clicks = sum(int(r.get("clicks", 0)) for r in rows)
            impressions = sum(int(r.get("impressions", 0)) for r in rows)
            print(f"  {label}: {len(rows):,} rows, {clicks:,} clicks, {impressions:,} impressions")
        for table, (clicks, impressions) in held(prop).items():
            print(f"  Houston holds in {table}: {clicks or 0:,} clicks, {impressions or 0:,} impressions")


if __name__ == "__main__":
    main()
