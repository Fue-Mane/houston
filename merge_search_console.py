"""One-off, 3 Nov 2026: Houston's Search Console data becomes one property, sc-domain:biomania.ro.

Google sends sc-domain:biomania.ro data only from 9 Sep 2026 (pull of 3 Nov). Everything older exists only under
the old property, https://www.biomania.ro/. On the days both hold (9 Sep - 22 Oct 2026), sc-domain has 0.9% more
clicks and 1.6% more impressions, because it also counts http:// and biomania.ro without www.

What it does:
1. a backup copy of the database in data/backups/ first;
2. the old property's rows dated before sc-domain's first day are filed under sc-domain (the history);
3. every other row of the old property is deleted (those days come from sc-domain now);
4. the last day of that history is written in Houston's settings (gsc_www_history_until): pulls for days up to
   then still ask the old property, so the per-search table gets its year-earlier figures the same way.
Only gsc_totals, gsc_pages and gsc_queries change; gsc_pulls keeps its record of past pulls.
Checked against the code of 3 Nov 2026 18:33 (pulls resume per table; same tables and columns).
Safe to run twice: the second time there is nothing left to move.

Close Houston first. Run from the Houston folder:   .\\.venv\\Scripts\\python.exe merge_search_console.py
"""
import datetime
import sqlite3
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE / "data" / "houston.db"
BACKUPS = HERE / "data" / "backups"
OLD, NEW = "https://www.biomania.ro/", "sc-domain:biomania.ro"
COMPACT = ("gsc_pages_c", "gsc_queries_c")


def _days(c, prop):
    return c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM gsc_totals WHERE property = ?", (prop,)).fetchone()


def main():
    if not DB.exists():
        print(f"No database at {DB}. Nothing changed.")
        return 1
    with closing(sqlite3.connect(str(DB), timeout=30)) as c:
        old_n, old_first, old_last = _days(c, OLD)
        new_n, new_first, new_last = _days(c, NEW)
        ids = dict(c.execute("SELECT value, id FROM dict WHERE kind = 'property' AND value IN (?, ?)", (OLD, NEW)))
    if not old_n:
        print(f"Nothing to do: Houston holds no rows for {OLD}. Search Console is {NEW} only.")
        return 0
    if not new_n or NEW not in ids:
        print(f"Houston holds nothing for {NEW} yet. Press Update on the Google Search Console page with that "
              "property chosen, then run this again. Nothing changed.")
        return 1
    print(f"Before: {OLD} {old_n} days ({old_first} to {old_last}); {NEW} {new_n} days ({new_first} to {new_last}).")

    BACKUPS.mkdir(parents=True, exist_ok=True)
    target = BACKUPS / f"houston-before-search-console-merge-{datetime.datetime.now():%Y%m%d-%H%M%S}.db"
    with closing(sqlite3.connect(str(DB), timeout=30)) as src, closing(sqlite3.connect(str(target))) as dst:
        src.backup(dst)
    print(f"Backup: {target}")

    until = (datetime.date.fromisoformat(new_first) - datetime.timedelta(days=1)).isoformat()
    with closing(sqlite3.connect(str(DB), timeout=30)) as c, c:
        moved = {"gsc_totals": c.execute(
            "INSERT OR IGNORE INTO gsc_totals (property, date, clicks, impressions, ctr, position, pulled_at) "
            "SELECT ?, date, clicks, impressions, ctr, position, pulled_at FROM gsc_totals "
            "WHERE property = ? AND date < ?", (NEW, OLD, new_first)).rowcount}
        dropped = {"gsc_totals": c.execute("DELETE FROM gsc_totals WHERE property = ?", (OLD,)).rowcount}
        for table in COMPACT:
            moved[table] = c.execute(f"UPDATE OR IGNORE {table} SET prop = ? WHERE prop = ? AND date < ?",
                                     (ids[NEW], ids[OLD], new_first)).rowcount
            dropped[table] = c.execute(f"DELETE FROM {table} WHERE prop = ?", (ids[OLD],)).rowcount
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('gsc_www_history_until', ?)", (until,))
    for table in ("gsc_totals",) + COMPACT:
        name = table.replace("_c", "") if table != "gsc_totals" else table
        print(f"{name}: {moved[table]:,} rows of history filed under {NEW}, {dropped[table]:,} rows of {OLD} deleted")
    with closing(sqlite3.connect(str(DB), timeout=30)) as c:
        n, first, last = _days(c, NEW)
    print(f"After: {NEW} {n} days, {first} to {last}. History up to {until} comes from {OLD}.")
    print("Done. Start Houston again.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
