"""Install the Google rank table on Product Analysis > Overview (29 Nov 2026, second version: a table with find,
sort, fade and product filters, in place of the first version's Plotly heatmap).

What it does:
1. copies rank_heatmap.py (the data) and views_rank.py (the table) from this folder into the Houston folder,
   replacing the first version where it is installed;
2. in views_analysis.py, imports views_rank and draws the heatmap at the top of the Overview, above the Window
   choice (two lines added; nothing else changes).
All or nothing: every file is checked first, and if anything fails while writing, the files written so far are put
back as they were. Each file that is replaced is kept as <name>.bak-<date-time>. Safe to run twice: the second time
there is nothing to do. The database is not touched.

Run from the Houston folder (or give the Houston folder as the only argument):
    .\\.venv\\Scripts\\python.exe <this folder>\\apply_rank_heatmap_patch.py
Then restart Houston, or press R in the browser.
"""
import datetime
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW_FILES = ("rank_heatmap.py", "views_rank.py")
TARGET = "views_analysis.py"
IMPORT_AFTER = "import views_compare\n"
IMPORT_LINE = "import views_rank\n"
CALL_BEFORE = '    label = _pick("Window", analysis.WINDOWS, "pa_window")\n'
CALL_LINE = "    views_rank.section(prop, _version())\n"


def fail(msg):
    print(f"Stopped: {msg}\nNothing changed.")
    return 1


def read(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    return text, nl


def patched_analysis(text, nl):
    """views_analysis.py with the import and the call, or None when it already has them. Raises on unknown code."""
    imp, after = IMPORT_LINE.replace("\n", nl), IMPORT_AFTER.replace("\n", nl)
    call, before = CALL_LINE.replace("\n", nl), CALL_BEFORE.replace("\n", nl)
    has_imp, has_call = imp in text, call in text
    if has_imp and has_call:
        return None
    if not has_imp:
        if text.count(after) != 1:
            raise ValueError(f"{TARGET}: can't find the line „{IMPORT_AFTER.strip()}” exactly once")
        text = text.replace(after, after + imp, 1)
    if not has_call:
        if text.count(before) != 1:
            raise ValueError(f"{TARGET}: can't find the Window choice in page_overview() exactly once")
        text = text.replace(before, call + before, 1)
    return text


def main():
    home = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    if not (home / "app.py").exists() or not (home / TARGET).exists():
        return fail(f"{home} is not the Houston folder (no app.py or {TARGET}). Run this from the Houston folder.")
    try:
        import plotly  # noqa: F401
    except ImportError:
        return fail("Plotly is not installed in this Python. Run it with Houston's own: .\\.venv\\Scripts\\python.exe")

    # 1. Check everything before writing anything.
    plan = {}                                               # path -> new text
    for name in NEW_FILES:
        src = HERE / name
        if not src.exists():
            return fail(f"{name} is missing from {HERE}. Unpack the whole zip into one folder.")
        new = src.read_bytes().decode("utf-8")
        try:
            compile(new, name, "exec")
        except SyntaxError as e:
            return fail(f"{name} does not compile: {e}")
        dst = home / name
        if not dst.exists() or dst.read_bytes().decode("utf-8") != new:
            plan[dst] = new
    text, nl = read(home / TARGET)
    try:
        new = patched_analysis(text, nl)
    except ValueError as e:
        return fail(f"{e}. {TARGET} has changed since 29 Nov 2026; ask Claude for a new patch.")
    if new is not None:
        try:
            compile(new, TARGET, "exec")
        except SyntaxError as e:
            return fail(f"{TARGET} would not compile after the change: {e}")
        plan[home / TARGET] = new
    if not plan:
        print("Nothing to do: the rank heatmap is already installed.")
        return 0

    # 2. Back up, then write. On any error, put back what was there.
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    done = []                                               # (path, backup or None)
    try:
        for dst, content in plan.items():
            bak = None
            if dst.exists():
                bak = dst.with_name(f"{dst.name}.bak-{stamp}")
                bak.write_bytes(dst.read_bytes())
            tmp = dst.with_name(dst.name + ".tmp")
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(content)
            os.replace(tmp, dst)
            done.append((dst, bak))
    except Exception as e:                                  # noqa: BLE001
        for dst, bak in reversed(done):
            if bak:
                dst.write_bytes(bak.read_bytes())
            else:
                dst.unlink(missing_ok=True)
        return fail(f"writing failed ({e}); the files written so far were put back")
    for dst, bak in done:
        print(f"{'Replaced' if bak else 'Added'}: {dst.name}" + (f" (old copy: {bak.name})" if bak else ""))
    print("Done. Restart Houston (or press R in the browser), then open Product Analysis > Overview.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
