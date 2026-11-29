"""One-off: removes the Merchant Center build (Phase D item 13), as Stefan asked on 4 Nov 2026.

Close Houston first, then run once from the Houston folder:   .\\.venv\\Scripts\\python.exe remove_merchant.py
- app.py: the page Marketing > Google Merchant Center goes.
- google_auth.py: the sign-in stops asking for Merchant Center's permission (from the next sign-in; the current
  sign-in keeps working as it is).
- mcp_server.py: the notes about the mc_ tables go.
- data/houston.db: the tables mc_pulls, mc_products, mc_prices and mc_competitors are dropped, with the two
  Merchant Center settings.
- merchant.py and views_merchant.py are deleted.
Copy the new views_compare.py (same zip) into the Houston folder first: it no longer has the Shopping section.
Each changed file keeps a .bak copy. Nothing changes unless every place is found; safe to run twice.
"""
import datetime
import shutil
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M")

EDITS = {
    "app.py": [("import views_merchant  # noqa: E402\n", ""),
               ("        st.Page(views_merchant.page_merchant, title=\"Google Merchant Center\", "
                "url_path=\"google-merchant-center\"),\n", "")],
    "google_auth.py": [
        ("Read-only permissions: Search Console, Google Analytics and Cloud Storage (the WinMENTOR bucket), plus Merchant\n"
         "Center's, which Google offers only with write access (Houston only reads it and registers once).\n",
         "Read-only permissions: Search Console, Google Analytics and Cloud Storage (the WinMENTOR bucket).\n"),
        ("          \"https://www.googleapis.com/auth/devstorage.read_only\",\n"
         "          \"https://www.googleapis.com/auth/content\"]\n",
         "          \"https://www.googleapis.com/auth/devstorage.read_only\"]\n")],
    "mcp_server.py": [
        ("try:  # Merchant Center (Marketing > Google Merchant Center): what its tables hold\n"
         "    from merchant import TABLE_NOTES as _MC_NOTES; TABLE_NOTES.update(_MC_NOTES)\n"
         "except Exception:  # noqa: BLE001  (a description must never stop the server)\n"
         "    pass\n", "")],
}
MARKERS = {"app.py": "views_merchant", "google_auth.py": "auth/content", "mcp_server.py": "from merchant import"}
TABLES = ["mc_pulls", "mc_products", "mc_prices", "mc_competitors"]
SETTINGS = ["merchant_registered_at", "merchant_account"]
DELETE = ["merchant.py", "views_merchant.py"]


def _read(name):
    raw = (HERE / name).read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), newline


def main():
    compare = HERE / "views_compare.py"
    if not compare.exists() or "import merchant" in compare.read_text(encoding="utf-8"):
        print("Copy the new views_compare.py from the zip into the Houston folder first. Nothing changed.")
        return 1
    ready, problems = [], []
    for name, edits in EDITS.items():
        if not (HERE / name).exists():
            problems.append(f"{name}: file not found")
            continue
        text, newline = _read(name)
        if MARKERS[name] not in text:
            print(f"{name}: nothing of Merchant Center in it, nothing changed")
            continue
        for find, new in edits:
            if text.count(find) != 1:
                problems.append(f"{name}: couldn't find the place to change ({find.strip().splitlines()[0][:70]!r})")
                break
            text = text.replace(find, new)
        else:
            if MARKERS[name] in text:
                problems.append(f"{name}: Merchant Center is still mentioned after the change")
            else:
                ready.append((name, text, newline))
    if problems:
        print("Nothing changed in any file:")
        for p in problems:
            print("  " + p)
        print("Paste these lines into the chat.")
        return 1
    for name, text, newline in ready:
        p = HERE / name
        shutil.copy2(p, p.with_name(f"{name}.bak-{STAMP}"))
        with open(p, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)
        print(f"{name}: done. The old file is kept as {name}.bak-{STAMP}")
    db = HERE / "data" / "houston.db"
    if db.exists():
        c = sqlite3.connect(str(db), timeout=30)
        try:
            gone = [t for t in TABLES if c.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (t,)).fetchone()]
            with c:
                for t in TABLES:
                    c.execute(f"DROP TABLE IF EXISTS {t}")
                c.execute("DROP INDEX IF EXISTS ix_mc_competitors")
                if c.execute("SELECT 1 FROM sqlite_master WHERE name = 'settings'").fetchone():
                    c.executemany("DELETE FROM settings WHERE key = ?", [(k,) for k in SETTINGS])
        except sqlite3.OperationalError as e:
            print(f"houston.db: couldn't drop the tables ({e}). Close Houston and run this again; the files above "
                  "are already done.")
            return 1
        finally:
            c.close()
        print("houston.db: dropped " + (", ".join(gone) if gone else "nothing (no Merchant Center tables)") + ".")
    for name in DELETE:
        p = HERE / name
        if p.exists():
            p.unlink()
            print(f"{name}: deleted")
    print("Done. Start Houston again: Marketing has no Merchant Center page, and the Comparisons tab holds Check "
          "Google only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
