"""Keyword Research (Product Analysis > Keyword Research, 2 Dec 2026): the data behind the page and behind Claude's
tools. No Streamlit code here.

The keyword playbook's steps (A1-A8, P1-P5, B1-B5, C1-C8) are run per product type (the triage's types). Houston
has no fetch buttons: the user asks in the chat, Claude starts each fetch with a tool (mcp_server.py), and the
fetch runs and is stored here.

Storage, in houston.db:
- kw_fetches: every answer exactly as it came (JSON text), with its type, step, endpoint, date and cost. Never shown.
- kw_rows: the rows of each step, per type: key, data (JSON), label, label_by ('claude' or 'user').
- kw_label_log: every label ever set, with who and when.
- kw_steps: the state of each step per type ('done', 'shortened', or no row = not done yet) and a note.
- kw_types: Claude's rule for which Search Console searches belong to the type (a pattern on the folded search).

Search Console numbers are never copied: every table joins the newest ones when it is shown. So an update of Search
Console refreshes them, and searches that are new show with an empty label („not sorted yet”).

A label the user set in Houston is theirs: save_rows() never replaces it.

Two processes use this module: Houston (reads and writes through core.connect()) and the MCP server, whose
core.connect() is read-only. Writes therefore go through _writer(), a plain connection used only for the kw_ tables
and for Check Google's own two tables. DataForSEO is called through serp_check._send (same login file).
"""
import datetime
import json
import re
import sqlite3
import time
import uuid
import gzip
from contextlib import closing
from pathlib import Path

import core
import search_data as sd
import serp_check
import triage

PARTS = {"A": "Searches we don't show up for", "P": "Products", "B": "Searches we show up for", "C": "Decide"}
STEPS = {   # code: (name, what it is for, in plain words)
    "A1": ("Starting words", "The words we and our customers use for the type."),
    "A2": ("Competitors", "Which websites show up on Google for those words."),
    "A3": ("Gap", "Searches where competitors show up and we don't."),
    "A4": ("Winning pages", "Which competitor pages win those searches: a product, a category or an article."),
    "A5": ("More searches", "The other ways people type the same thing, each with a label."),
    "A6": ("Questions", "What people ask about the type. Good material for FAQs and blog posts."),
    "A7": ("Volumes", "How many people make these searches in a month, and when they peak."),
    "A8": ("Google check", "A look at Google's first page for the biggest searches, to see which kind of page wins."),
    "P1": ("What it shows up for", "The searches Google already shows each product page for."),
    "P2": ("Ways to search for it", "The ways people could search for the product, with how many do."),
    "P3": ("Competitors' pages", "Competitors' pages for the same product, and what they show up for."),
    "P4": ("Main search", "The one search each product page is written for."),
    "P5": ("No clash", "Check that it isn't already the main search of the category or another page."),
    "B1": ("Every search and its page", "Every search Google showed us for, and the page it showed."),
    "B2": ("Noise removed", "Searches seen fewer than 5 times and AI Mode follow-up questions are left out."),
    "B3": ("Close to page 1", "Searches where we are at places 8 to 30. The cheapest wins."),
    "B4": ("Rarely clicked", "Searches where we are on page 1 but get far fewer clicks than that place usually brings."),
    "B5": ("Two pages, one search", "Searches where Google switches between two or more of our pages."),
    "C1": ("Score", "What each search is worth to us."),
    "C2": ("Reach", "How hard it is to get to page 1."),
    "C3": ("Kind of page", "The kind of page Google wants, from A8."),
    "C4": ("Seasons", "The month the search peaks."),
    "C5": ("Best sellers first", "Products that sell most come first."),
    "C6": ("Owner page", "One page meant to show up for each search."),
    "C7": ("Keyword map", "The list of main searches and their owner pages."),
    "C8": ("Hand over", "You review the map, then the copy is written."),
}
STATES = ("done", "shortened", "")
STATE_WORDS = {"done": "Done", "shortened": "Shortened", "": "Not done yet"}
ROW_STEPS = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A8R", "P2", "P3", "P4",   # steps that hold rows
             "C1", "C2", "C6", "C7", "CX")
REACH = {"Within reach": 3, "Possible": 6, "Hard": 10}       # C2's label: the place on Google to aim for (playbook C2)
SEASONAL = 1.5                                               # best month / average month from which a search is seasonal (C4)
LEAD_WEEKS = 8                                               # a change is live this long before the month a search peaks (C4)
RARELY_SHOWN = 50 / 84 * 30                                  # C5's bar: under 50 showings in 12 weeks, as showings in 30 days

SEARCH_LABELS = ["Buying", "Question or recipe", "Another shop or brand", "Not this type"]
LABELS = {   # the usual labels per step; Claude may add others, and those show in the dropdown too
    "A2": ["Shop", "Pharmacy", "Supermarket", "Marketplace", "Brand", "Our customer", "Media, recipes, health",
           "Social or video", "Us"],
    "A3": SEARCH_LABELS, "A5": SEARCH_LABELS,
    "A4": ["Product", "Category", "Article"],
    "A6": [],
    "A8": ["Article", "Product page", "Category page", "Mixed", "Not ours"],
    "A8R": ["Article or recipe", "Product", "Shop listing", "Social or video", "Our page", "Something else"],
    "P4": ["To review", "Approved", "Not this search"],
    "C2": list(REACH),
    "C7": ["To review", "Approved", "Not this page"],
}
QUESTION = "Question or recipe"

# DataForSEO: which endpoints a step may call (playbook Part A and P), and the fixed settings (playbook 0.5).
LABS = {"ranked_keywords", "domain_intersection", "page_intersection", "serp_competitors", "relevant_pages",
        "competitors_domain", "keyword_suggestions", "related_keywords", "keyword_ideas", "keyword_overview",
        "search_intent", "bulk_keyword_difficulty"}
ADS = {"search_volume", "keywords_for_keywords"}
STEP_ENDPOINTS = {
    "A2": ["serp_competitors", "competitors_domain"],
    "A3": ["page_intersection", "domain_intersection"],
    "A4": ["relevant_pages", "ranked_keywords"],
    "A5": ["keyword_suggestions", "related_keywords", "keyword_ideas", "keywords_for_keywords"],
    "A6": ["keyword_suggestions"],
    "A7": ["search_volume", "keyword_overview", "search_intent", "bulk_keyword_difficulty"],
    "P2": ["search_volume", "keyword_suggestions", "keyword_overview"],
    "P3": ["ranked_keywords"],
}
LOCATION, LANGUAGE, OK, RATE_LIMIT = 2642, "ro", 20000, 40202
LABS_TASK, LABS_ITEM, ADS_LIVE = 0.012, 0.00012, 0.09        # prices checked 30 Nov 2026 (playbook D2)
PER_KEYWORD = {"keyword_overview", "search_intent", "bulk_keyword_difficulty"}
MAX_KEYWORDS = {"keyword_overview": 700, "search_intent": 1000, "bulk_keyword_difficulty": 1000, "keyword_ideas": 200,
                "serp_competitors": 200, "search_volume": 1000, "keywords_for_keywords": 20}
SAVED_ROOT = Path(r"D:\vscode\projects\Product Page SEO\data\dataforseo")   # answers already paid for
PROJECT_ROOT = SAVED_ROOT.parents[1]                         # the Product Page SEO project: rows files are read from it
MAX_CHECKS = 10                                              # searches per Check Google call from the chat

SCHEMA = """
CREATE TABLE IF NOT EXISTS kw_fetches (fetch_id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, step TEXT, api TEXT,
    endpoint TEXT, params TEXT, fetched_at TEXT, status_code INTEGER, status_message TEXT, cost REAL, items INTEGER,
    source TEXT, raw TEXT);
CREATE INDEX IF NOT EXISTS ix_kw_fetches ON kw_fetches (type, step);
CREATE TABLE IF NOT EXISTS kw_rows (type TEXT, step TEXT, key TEXT, data TEXT, label TEXT, label_by TEXT,
    updated_at TEXT, fetch_id INTEGER, PRIMARY KEY (type, step, key));
CREATE TABLE IF NOT EXISTS kw_label_log (type TEXT, step TEXT, key TEXT, label TEXT, who TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS kw_steps (type TEXT, step TEXT, state TEXT, note TEXT, updated_at TEXT,
    PRIMARY KEY (type, step));
CREATE TABLE IF NOT EXISTS kw_types (type TEXT PRIMARY KEY, words TEXT, updated_at TEXT);
"""
TABLE_NOTES = {
    "kw_fetches": "Keyword Research (Product Analysis > Keyword Research): one row per DataForSEO answer, exactly as "
                  "it came. type = the product type (the triage's), step = the playbook step that asked (A2, A3, A5 "
                  "...), raw = the whole answer as JSON text: read it with json_each(raw, '$.tasks[0].result[0].items') "
                  "and json_extract. cost in USD. source = 'fetch' or the saved file it was loaded from.",
    "kw_rows": "Keyword Research: the rows each step shows, per type. key = the folded search (or site, or "
               "sku|search ...), data = JSON with the step's columns, label = the label in force, label_by = 'claude' "
               "or 'user' (a user's label is never replaced by Claude). Steps: A1 starting words, A2 competitors, A3 "
               "gap, A4 winning pages, A5 the search list, A6 question topics, A7 volumes, A8 Google check per search, "
               "A8R one row per result of a check, P2 ways to search for a product, P3 competitors' product pages, P4 "
               "main search per product, C1 the score of each group of searches (key = its main search), C2 how hard "
               "page 1 is for each main search (label = Within reach / Possible / Hard), C6 the owner page of each "
               "main search, C7 the keyword map, CX searches left out. C3, C4 and C5 hold no rows: the page works "
               "them out from A8's labels, the volumes' best month and the products' sales.",
    "kw_label_log": "Keyword Research: every label ever set on a kw_rows row, with who ('claude' or 'user') and when.",
    "kw_steps": "Keyword Research: the state of each playbook step per type: 'done' or 'shortened' (no row = not done "
                "yet), with Claude's note (why it was shortened, what it found).",
    "kw_types": "Keyword Research: per type, Claude's rule for which Search Console searches belong to the type: a "
                "pattern matched on the folded search (lower case, no diacritics).",
}


class KwError(Exception):
    pass


fold = triage.fold


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# --- storage -------------------------------------------------------------------------------------------------------
_ready = set()


def _writer():
    """A read-write connection, with the kw_ tables in place. Used only for the kw_ tables and Check Google's tables."""
    path = str(core.db_path())
    c = sqlite3.connect(path, timeout=30)
    if path not in _ready:
        c.executescript(SCHEMA)
        _ready.add(path)
    return c


def ensure_tables():
    """Called by the page, so the tables exist before anything reads them."""
    with closing(_writer()):
        pass


def _read(sql, params=()):
    try:
        with closing(core.connect()) as c:
            return c.execute(sql, params).fetchall()
    except Exception as e:                                 # noqa: BLE001  (the tables aren't built yet)
        if not core.missing_table(e):
            raise
        return []


def _loads(text, default):
    try:
        v = json.loads(text) if text else default
    except ValueError:
        return default
    return v if isinstance(v, type(default)) else default


def rows(type_, step):
    """The step's rows: [{'key', 'data' (dict), 'label', 'label_by', 'updated_at'}]."""
    return [{"key": k, "data": _loads(d, {}), "label": lab or "", "label_by": by or "", "updated_at": at}
            for k, d, lab, by, at in _read("SELECT key, data, label, label_by, updated_at FROM kw_rows "
                                           "WHERE type = ? AND step = ?", (type_, step))]


def label_options(type_, step):
    """The usual labels of the step plus every other label in use for this type."""
    used = [r[0] for r in _read("SELECT DISTINCT label FROM kw_rows WHERE type = ? AND step = ? AND COALESCE(label, '') <> ''",
                                (type_, step))]
    base = list(LABELS.get(step, []))
    return base + sorted(x for x in used if x not in base)


def _check_step(step, row_step=False):
    if row_step:
        if step not in ROW_STEPS:
            raise KwError(f"Step {step!r} holds no rows. Steps with rows: {', '.join(ROW_STEPS)}.")
    elif step not in STEPS:
        raise KwError(f"Unknown step {step!r}. Steps: {', '.join(STEPS)}.")


def check_type(type_):
    known = all_types()
    if type_ not in known:
        close = [t for t in known if fold(type_) in fold(t) or fold(t) in fold(type_)]
        raise KwError(f"Unknown type {type_!r}." + (f" Did you mean: {', '.join(close[:5])}?" if close else
                                                    " Types are the triage's (Product Analysis > Overview)."))


SPELLING_STEPS = ("A3", "A5", "A7", "P2")            # steps whose rows are one search each, keyed on the folded search
SPELLING_FIELDS = ("search", "volume", "peak", "peak_ratio")


def _spelling(merged, data):
    """Two spellings of one search (naut, năut) fold to the same key. When a fetched row meets a stored one spelled
    differently, the spelling with more searches keeps search, volume, peak and peak ratio, and the other goes under
    'other spellings' with its volume. (Until 3 Dec 2026 the last one fetched won: „naut” showed 1,000 instead of 6,600.)"""
    old_s, new_s = merged.get("search"), data.get("search")
    if not old_s or not new_s or old_s == new_s:
        return data
    old_v, new_v = merged.get("volume"), data.get("volume")
    new_wins = old_v is None or (new_v is not None and new_v > old_v)
    others = dict(merged.get("other spellings") or {})
    if new_wins:
        others[old_s] = old_v
        others.pop(new_s, None)
    else:
        others[new_s] = new_v
        data = {k: v for k, v in data.items() if k not in SPELLING_FIELDS}
    data["other spellings"] = others
    return data


def _upsert(c, type_, step, key, data=None, label=None, who="claude", fetch_id=None, fetched=False):
    """Insert or merge one row. Returns 'kept' when a user's label stood in the way of Claude's, else 'saved'.
    fetched = the row comes from a DataForSEO answer: then another spelling of the same search never replaces a
    bigger one (_spelling), and an empty value never replaces a filled one (Google Ads sends no intent)."""
    key = str(key)[:400]
    old = c.execute("SELECT data, label, label_by FROM kw_rows WHERE type = ? AND step = ? AND key = ?",
                    (type_, step, key)).fetchone()
    merged = _loads(old[0], {}) if old else {}
    if fetched and step in SPELLING_STEPS and data:
        data = _spelling(merged, dict(data))
    for k, v in (data or {}).items():
        if k == "sites" and isinstance(v, dict) and isinstance(merged.get("sites"), dict):
            merged["sites"] = {**merged["sites"], **v}
        elif k == "seeds" and isinstance(v, list):
            merged["seeds"] = sorted(set(merged.get("seeds") or []) | set(v))
        elif k in merged and (v is None or (fetched and v == "" and merged[k] not in (None, ""))):
            continue                                        # nothing new: keep what is there
        else:
            merged[k] = v
    new_label, new_by, result = (old[1] or "", old[2] or "") + ("saved",) if old else ("", "", "saved")
    if label is not None and label != new_label:
        if old and (old[2] or "") == "user" and who != "user":
            result = "kept"
        else:
            new_label, new_by = label, who
            c.execute("INSERT INTO kw_label_log VALUES (?, ?, ?, ?, ?, ?)", (type_, step, key, label, who, now()))
    c.execute("INSERT OR REPLACE INTO kw_rows (type, step, key, data, label, label_by, updated_at, fetch_id) "
              "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
              (type_, step, key, json.dumps(merged, ensure_ascii=False), new_label, new_by, now(), fetch_id))
    return result


def row_key(step, data):
    """The key of a row from its data, the same way everywhere."""
    d = data or {}
    if step == "A2":
        return str(d.get("site") or "").lower().removeprefix("www.")
    if step == "A4":
        return f"{fold(d.get('search'))}|{d.get('site') or ''}" if d.get("search") else f"page|{d.get('url') or ''}"
    if step == "A8R":
        return f"{fold(d.get('search'))}|{d.get('site') or ''}|{str(d.get('title') or '')[:80]}"
    if step == "P2":
        return f"{d.get('sku') or ''}|{fold(d.get('search'))}"
    if step == "P3":
        return f"{d.get('sku') or ''}|{d.get('url') or ''}|{fold(d.get('search'))}"
    if step == "P4":
        return str(d.get("sku") or "")
    if step == "A1":
        return fold(d.get("word") or d.get("search"))
    return fold(d.get("search"))


def save_rows(type_, step, new_rows, who="claude"):
    """Claude's (or the user's) rows for a step: [{'key'?, 'data'?, 'label'?}]. Data is merged into what is there;
    a label the user set is never replaced by Claude. Returns counts."""
    check_type(type_)
    _check_step(step, row_step=True)
    saved = kept = 0
    with closing(_writer()) as c, c:
        for r in new_rows or []:
            if not isinstance(r, dict):
                raise KwError("Each row is an object: {'key'?, 'data'?, 'label'?}.")
            data = r.get("data") if isinstance(r.get("data"), dict) else {}
            key = str(r.get("key") or "").strip() or row_key(step, data)
            if not key or key.strip("|") == "":
                raise KwError(f"A row for {step} has no key and none can be made from its data: {json.dumps(r, ensure_ascii=False)[:200]}")
            label = r.get("label")
            got = _upsert(c, type_, step, key, data, None if label is None else str(label), who)
            saved += 1
            kept += got == "kept"
    return {"rows_saved": saved, "labels_kept_because_the_user_set_them": kept}


def rows_from_file(file):
    """Rows for save_rows from a .json file inside the Product Page SEO project: a list of {'key'?, 'data'?, 'label'?}.
    For long lists Claude sorted with a script, so they needn't be sent row by row."""
    root = PROJECT_ROOT.resolve()
    path = (root / str(file)).resolve()
    if root not in path.parents or path.suffix != ".json" or not path.is_file():
        raise KwError(f"Only .json files inside {root} can be loaded; {file!r} isn't one.")
    try:
        got = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise KwError(f"{path.name} isn't valid JSON: {e}") from None
    if not isinstance(got, list):
        raise KwError(f"{path.name} must hold a list of rows: [{{'key'?, 'data'?, 'label'?}}, ...].")
    return got


def set_label(type_, step, key, label, who="user"):
    with closing(_writer()) as c, c:
        _upsert(c, type_, step, key, None, label, who)


def delete_rows(type_, step, keys):
    """Remove rows Claude saved by mistake. A row whose label the user set stays."""
    _check_step(step, row_step=True)
    with closing(_writer()) as c, c:
        n = 0
        for k in keys or []:
            n += c.execute("DELETE FROM kw_rows WHERE type = ? AND step = ? AND key = ? AND COALESCE(label_by, '') <> 'user'",
                           (type_, step, str(k))).rowcount
    return {"rows_removed": n}


def set_step(type_, step, state, note=""):
    check_type(type_)
    _check_step(step)
    state = (state or "").strip().lower()
    state = {"not done": "", "not done yet": "", "not run": ""}.get(state, state)
    if state not in STATES:
        raise KwError("state is 'done', 'shortened' or '' (not done yet).")
    with closing(_writer()) as c, c:
        c.execute("INSERT OR REPLACE INTO kw_steps VALUES (?, ?, ?, ?, ?)", (type_, step, state, str(note or "")[:1000], now()))
    return {"step": step, "state": STATE_WORDS[state]}


def steps(type_):
    """{step: {'state', 'note', 'at', 'cost', 'fetched', 'rows'}} for every step of the playbook."""
    out = {code: {"state": "", "note": "", "at": "", "cost": 0.0, "fetched": "", "rows": 0} for code in STEPS}
    for step, state, note, at in _read("SELECT step, state, note, updated_at FROM kw_steps WHERE type = ?", (type_,)):
        if step in out:
            out[step].update(state=state or "", note=note or "", at=at or "")
    for step, cost, last in _read("SELECT step, SUM(COALESCE(cost, 0)), MAX(fetched_at) FROM kw_fetches "
                                  "WHERE type = ? AND status_code = ? GROUP BY step", (type_, OK)):
        if step in out:
            out[step].update(cost=float(cost or 0), fetched=last or "")
    for step, n in _read("SELECT step, COUNT(*) FROM kw_rows WHERE type = ? GROUP BY step", (type_,)):
        if step in out:
            out[step]["rows"] = n
    return out


def parts_done():
    """{type: {'A': (done, of), 'P': ..., 'B': ..., 'C': ...}} for the Overview's four columns."""
    of = {p: sum(1 for code in STEPS if code[0] == p) for p in PARTS}
    out = {}
    for type_, step, state in _read("SELECT type, step, state FROM kw_steps"):
        if step in STEPS and state == "done":
            d = out.setdefault(type_, {p: 0 for p in PARTS})
            d[step[0]] += 1
    return {t: {p: (n, of[p]) for p, n in d.items()} for t, d in out.items()}, of


# --- types, products, and the type's searches in Search Console -----------------------------------------------------
def _live():
    return _read("SELECT p.sku, p.name, COALESCE((SELECT value FROM product_values WHERE sku = p.sku AND code = 'url_path'), "
                 "p.url_key || '.html') FROM products p WHERE p.status = '1' AND COALESCE(p.read_error, '') = ''")


def all_types():
    """{type: number of live products}, the triage's types."""
    out = {}
    for _, name, _ in _live():
        t = triage.classify(name)[0]
        if t != triage.EXCLUDED:
            out[t] = out.get(t, 0) + 1
    return out


def products_of(type_):
    return [{"sku": sku, "name": name, "page": sd.SITE + (path or "")} for sku, name, path in _live()
            if triage.classify(name)[0] == type_]


def default_rule(type_):
    words = triage.TYPE_WORDS.get(type_) or [fold(type_).split()[0]]
    return r"\b(" + "|".join(re.escape(fold(w)) for w in words) + ")"


def rule(type_):
    """(pattern, 'claude' or 'default'): which searches belong to the type, matched on the folded search."""
    row = _read("SELECT words FROM kw_types WHERE type = ?", (type_,))
    if row and row[0][0]:
        return row[0][0], "claude"
    return default_rule(type_), "default"


def set_rule(type_, pattern):
    check_type(type_)
    try:
        re.compile(pattern)
    except re.error as e:
        raise KwError(f"The rule isn't a valid pattern: {e}") from None
    with closing(_writer()) as c, c:
        c.execute("INSERT OR REPLACE INTO kw_types VALUES (?, ?, ?)", (type_, pattern, now()))
    return {"rule": pattern}


def page_label(page):
    """(kind, short label) of one of our pages, from its address."""
    p = str(page or "").replace(sd.SITE, "").split("?")[0].rstrip("/")
    if p.startswith("blog/"):
        return "blog post", p[5:].replace("-", " ")
    if p.startswith("categorii-produse/brand/"):
        return "brand page", p.split("/")[-1].replace("-", " ")
    if p.startswith("categorii-produse/"):
        return "category", " › ".join(s.replace("-", " ") for s in p.split("/")[1:])
    if p == "":
        return "home page", "biomania.ro"
    return ("product" if p.endswith(".html") else "page"), p.replace(".html", "").replace("-", " ")


def gsc_pairs(prop, start, end, type_):
    """Every search x page pair of the type in Search Console between two days (ISO dates): the search matches the
    type's rule, or the page is one of the type's products. [{'search', 'key', 'page', 'kind', 'label', 'sku',
    'shown', 'clicks', 'place', 'typed'}], most shown first. Read fresh each time: nothing is stored."""
    pattern = re.compile(rule(type_)[0])
    prods = {p["page"]: p for p in products_of(type_)}
    try:
        with closing(core.connect()) as c:
            pid = sd._prop_id(c, prop)
            qids = {i for i, v in c.execute("SELECT id, value FROM dict WHERE kind = 'gsc_query'") if pattern.search(fold(v))}
            pids = set()
            if prods:
                marks = ",".join("?" * len(prods))
                pids = {r[0] for r in c.execute(f"SELECT id FROM dict WHERE kind = 'gsc_page' AND value IN ({marks})", list(prods))}
            if not qids and not pids:
                return []
            cond = []
            if qids:
                cond.append(f"q.query IN ({','.join(map(str, sorted(qids)))})")
            if pids:
                cond.append(f"q.page IN ({','.join(map(str, sorted(pids)))})")
            got = c.execute(
                "WITH agg AS (SELECT q.query, q.page, SUM(q.impressions) AS imp, SUM(q.clicks) AS clk, "
                "SUM(q.position * q.impressions) AS px FROM gsc_queries_c q "
                f"WHERE q.prop = ? AND q.date BETWEEN ? AND ? AND ({' OR '.join(cond)}) GROUP BY q.query, q.page) "
                "SELECT a.query, dq.value, dp.value, a.imp, a.clk, a.px FROM agg a JOIN dict dq ON dq.id = a.query "
                "JOIN dict dp ON dp.id = a.page", (pid, start, end)).fetchall()
    except Exception as e:                                 # noqa: BLE001  (Search Console not loaded yet)
        if not core.missing_table(e):
            raise
        return []
    out = []
    for qid, q, page, imp, clk, px in got:
        if not imp:
            continue
        kind, label = page_label(page)
        prod = prods.get(page)
        out.append({"search": q, "key": fold(q), "page": page, "kind": kind, "label": prod["name"] if prod else label,
                    "sku": prod["sku"] if prod else "", "shown": int(imp), "clicks": int(clk or 0),
                    "place": (px or 0) / imp, "typed": qid in qids})
    out.sort(key=lambda r: -r["shown"])
    return out


def by_search(pairs):
    """{folded search: {'search' (the form shown most), 'shown', 'clicks', 'place', 'pages', 'top' (pair)}}."""
    out = {}
    for p in pairs:
        d = out.setdefault(p["key"], {"search": p["search"], "shown": 0, "clicks": 0, "px": 0.0, "pages": 0, "top": p,
                                      "typed": p["typed"]})
        d["shown"] += p["shown"]
        d["clicks"] += p["clicks"]
        d["px"] += p["place"] * p["shown"]
        d["pages"] += 1
        if p["shown"] > d["top"]["shown"]:
            d["top"], d["search"] = p, p["search"]
    for d in out.values():
        d["place"] = d.pop("px") / d["shown"]
    return out


def click_curve(prop, start, end):
    """Our own click rate by place, pooled over every search x page pair shown 50+ times: [(up to place, rate)]."""
    try:
        with closing(core.connect()) as c:
            pid = sd._prop_id(c, prop)
            got = c.execute(
                "WITH agg AS (SELECT q.query, q.page, SUM(q.impressions) AS imp, SUM(q.clicks) AS clk, "
                "SUM(q.position * q.impressions) AS px FROM gsc_queries_c q WHERE q.prop = ? AND q.date BETWEEN ? AND ? "
                "GROUP BY q.query, q.page HAVING SUM(q.impressions) >= 50) "
                "SELECT dq.value, a.imp, a.clk, a.px FROM agg a JOIN dict dq ON dq.id = a.query", (pid, start, end)).fetchall()
    except Exception as e:                                 # noqa: BLE001
        if not core.missing_table(e):
            raise
        got = []
    edges = [2.5, 4.5, 7.5, 10.5]
    imp, clk = [0] * 4, [0] * 4
    for q, i, k, px in got:
        if "biomania" in fold(q) or not i:
            continue
        pos = px / i
        for n, hi in enumerate(edges):
            if pos < hi:
                imp[n] += i
                clk[n] += k or 0
                break
    rates = [clk[n] / imp[n] if imp[n] else 0.0 for n in range(4)]
    for n in range(2, -1, -1):                              # a better place never has a lower expected rate
        rates[n] = max(rates[n], rates[n + 1])
    return list(zip(edges, rates))


def expected_rate(curve, place):
    return next((rate for hi, rate in curve if place < hi), 0.0)


def part_b(pairs, curve, min_shown=5):
    """B1-B5 from the type's pairs. Noise (B2): pairs seen fewer than min_shown times, and AI Mode follow-ups
    (place up to 1.5 on a search that doesn't match the type's rule)."""
    kept, few, ai = [], [], []
    for p in pairs:
        if p["shown"] < min_shown:
            few.append(p)
        elif p["place"] <= triage.AI_MODE_POS and not p["typed"]:
            ai.append(p)
        else:
            kept.append(p)
    b3 = [dict(p, band="8–12" if p["place"] < 12.5 else "13–20" if p["place"] < 20.5 else "21–30")
          for p in kept if 7.5 <= p["place"] <= 30.5 and p["shown"] >= 30]
    b4 = []
    for p in kept:
        rate = expected_rate(curve, p["place"])
        if p["place"] <= 10.5 and p["shown"] >= 100 and "biomania" not in p["key"] and p["clicks"] / p["shown"] < rate / 2:
            b4.append(dict(p, expected=round(p["shown"] * rate, 1)))
    per = {}
    for p in kept:
        per.setdefault(p["key"], []).append(p)
    b5 = []
    for key, ps in per.items():
        total = sum(p["shown"] for p in ps)
        big = sorted((p for p in ps if p["shown"] / total >= 0.10), key=lambda p: -p["shown"])
        if total >= 20 and len(big) >= 2:
            b5.append({"search": big[0]["search"], "shown": total,
                       "pages": [dict(p, share=round(100 * p["shown"] / total)) for p in big]})
    b5.sort(key=lambda r: -r["shown"])
    return {"b1": kept, "b2": {"kept": len(kept), "shown_kept": sum(p["shown"] for p in kept), "few": len(few),
                               "shown_few": sum(p["shown"] for p in few), "ai": len(ai), "ai_rows": ai},
            "b3": b3, "b4": b4, "b5": b5}


def volumes(type_):
    """{folded search: {'volume', 'peak', 'peak_ratio', 'intent'}}: the A7 figure when there is one, else A5's, else A3's."""
    out = {}
    for step in ("A3", "A5", "A7"):
        for r in rows(type_, step):
            d = r["data"]
            if d.get("volume") is None and r["key"] in out:
                continue
            got = out.setdefault(r["key"], {})
            for k in ("volume", "peak", "peak_ratio", "intent"):
                if d.get(k) not in (None, ""):
                    got[k] = d[k]
    return out


def search_list(type_, pairs):
    """A5's table: every search of the type we know, from the fetched lists (A3, A5, A7) and from Search Console,
    each with its volume, its label (A5's, else A3's; empty = not sorted yet) and our Search Console numbers."""
    vols = volumes(type_)
    ours = by_search([p for p in pairs if p["typed"]])
    lab = {}
    for step in ("A3", "A5"):
        for r in rows(type_, step):
            cur = lab.setdefault(r["key"], {"search": r["data"].get("search") or r["key"], "label": "", "label_by": ""})
            if r["label"]:
                cur["label"], cur["label_by"] = r["label"], r["label_by"]
    out = []
    for key in set(lab) | set(ours):
        o, v, l = ours.get(key), vols.get(key, {}), lab.get(key, {})
        out.append({"key": key, "search": (o or {}).get("search") or l.get("search") or key, "volume": v.get("volume"),
                    "peak": v.get("peak") or "", "peak_ratio": v.get("peak_ratio"), "label": l.get("label", ""),
                    "label_by": l.get("label_by", ""), "shown": o["shown"] if o else 0,
                    "place": o["place"] if o else None, "clicks": o["clicks"] if o else 0})
    out.sort(key=lambda r: (-(r["volume"] or 0), -r["shown"]))
    return out


def peak_of(monthly):
    """(peak 'YYYY-MM', peak / average) from DataForSEO's monthly_searches (newest 12 months)."""
    ms = [m for m in (monthly or []) if isinstance(m, dict) and m.get("search_volume") is not None][:12]
    if not ms:
        return "", None
    avg = sum(m["search_volume"] for m in ms) / len(ms)
    top = max(ms, key=lambda m: m["search_volume"])
    if not avg:
        return "", None
    return f"{int(top['year'])}-{int(top['month']):02d}", round(top["search_volume"] / avg, 2)


def live_by(peak, today=None):
    """C4, for a search whose best month is `peak` ('YYYY-MM' or a month number): (the day a change must be live,
    the first day of the peak it is for, the first day of a nearer peak that is already too close or None).
    A change is live LEAD_WEEKS before the month starts, so the first peak that still leaves that much time is the
    one to aim for. (None, None, None) when the month can't be read."""
    try:
        month = int(str(peak)[5:7]) if len(str(peak)) >= 7 else int(peak)
    except (TypeError, ValueError):
        return None, None, None
    if not 1 <= month <= 12:
        return None, None, None
    today = today or datetime.date.today()
    missed = None
    for year in range(today.year, today.year + 3):
        start = datetime.date(year, month, 1)
        day = start - datetime.timedelta(weeks=LEAD_WEEKS)
        if day >= today:
            return day, start, missed
        if start > today:
            missed = start
    return None, None, missed


# --- Check Google results (serp_checks, serp_items) for A8 ----------------------------------------------------------
def google_checks(searches):
    """{folded search: {'mobile': check, 'desktop': check}}: the newest good check per device. A check is
    {'check_id', 'checked_at', 'place' (Search Console-style place of our first link), 'results': [organic 1-10]}."""
    want = {fold(s) for s in searches}
    if not want:
        return {}
    got = _read("SELECT check_id, checked_at, query, device, sc_position FROM serp_checks "
                "WHERE status_code = ? AND COALESCE(error, '') = '' ORDER BY checked_at", (serp_check.OK,))
    newest = {}
    for check_id, at, q, device, place in got:
        if fold(q) in want:
            newest[(fold(q), device)] = {"check_id": check_id, "checked_at": at, "place": place, "search": q}
    if not newest:
        return {}
    ids = [v["check_id"] for v in newest.values()]
    items = {}
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        for check_id, rank, site, title, url, ours in _read(
                f"SELECT check_id, rank_group, COALESCE(NULLIF(site, ''), domain), title, url, ours FROM serp_items "
                f"WHERE type = 'organic' AND rank_group <= 10 AND check_id IN ({','.join('?' * len(chunk))}) "
                "ORDER BY check_id, rank_group", chunk):
            items.setdefault(check_id, []).append({"rank": rank, "site": (site or "").removeprefix("www."),
                                                   "title": title or "", "url": url or "", "ours": bool(ours)})
    out = {}
    for (key, device), v in newest.items():
        out.setdefault(key, {})[device] = dict(v, results=items.get(v["check_id"], []))
    return out


def google_table(type_):
    """A8: one row per checked search: its label, our place on each device, and the first-page results with
    Claude's label for each (A8R)."""
    a8 = rows(type_, "A8")
    checks = google_checks([r["data"].get("search") or r["key"] for r in a8])
    res_labels = {r["key"]: r for r in rows(type_, "A8R")}
    vols = volumes(type_)
    out = []
    for r in a8:
        ch = checks.get(r["key"], {})
        results = []
        for device in ("mobile", "desktop"):
            for it in (ch.get(device) or {}).get("results", []):
                k = row_key("A8R", {"search": r["key"], "site": it["site"], "title": it["title"]})
                lab = res_labels.get(k, {})
                results.append(dict(it, device=device, key=k, label="Our page" if it["ours"] and not lab.get("label") else lab.get("label", ""),
                                    label_by=lab.get("label_by", "")))
        out.append({"key": r["key"], "search": r["data"].get("search") or r["key"], "label": r["label"],
                    "label_by": r["label_by"], "volume": vols.get(r["key"], {}).get("volume"),
                    "phone": (ch.get("mobile") or {}).get("place"), "computer": (ch.get("desktop") or {}).get("place"),
                    "checked": max(((ch.get(d) or {}).get("checked_at") or "" for d in ("mobile", "desktop")), default=""),
                    "results": results})
    out.sort(key=lambda r: -(r["volume"] or 0))
    return out


# --- DataForSEO: one Labs or Google Ads task -------------------------------------------------------------------------
_balance = {"value": None, "at": 0.0}


def balance(fresh=False):
    """The account's balance in USD (a free call, but it counts toward DataForSEO's 6 calls a minute, so it is kept
    for ten minutes and counted down by each cost)."""
    if not fresh and _balance["value"] is not None and time.time() - _balance["at"] < 600:
        return _balance["value"]
    try:
        j = serp_check._send("/appendix/user_data")
    except serp_check.CheckError as e:
        raise KwError(str(e)) from None
    code, message = _status(j)
    if code == RATE_LIMIT:
        raise KwError("DataForSEO allows 6 calls a minute. Wait a minute and ask again. Nothing was charged.")
    if code != OK:
        raise KwError(f"DataForSEO said: {message} (code {code})")
    _balance.update(value=float(j["tasks"][0]["result"][0]["money"]["balance"]), at=time.time())
    return _balance["value"]


def _status(j):
    if j.get("status_code") != OK:
        return j.get("status_code"), j.get("status_message")
    t = (j.get("tasks") or [{}])[0] or {}
    return t.get("status_code"), t.get("status_message")


def prepare(step, endpoint, task):
    """(api, path, task with the fixed settings), or KwError when the task breaks a rule."""
    _check_step(step)
    allowed = STEP_ENDPOINTS.get(step)
    if not allowed:
        raise KwError(f"Step {step} has nothing to fetch from DataForSEO. Steps that do: {', '.join(STEP_ENDPOINTS)}. "
                      "A8 uses Check Google.")
    if endpoint not in allowed:
        raise KwError(f"Step {step} can call: {', '.join(allowed)}. Not {endpoint!r}.")
    if isinstance(task, str):
        try:
            task = json.loads(task)
        except ValueError as e:
            raise KwError(f"The task isn't valid JSON: {e}") from None
    if isinstance(task, list):
        if len(task) != 1:
            raise KwError(f"Send exactly one task per call (got {len(task)}).")
        task = task[0]
    if not isinstance(task, dict):
        raise KwError("The task must be an object, as in the keyword playbook's Appendix A.")
    task = dict(task)
    api = "ads" if endpoint in ADS else "labs"
    path = (f"/keywords_data/google_ads/{endpoint}/live" if api == "ads" else f"/dataforseo_labs/google/{endpoint}/live")
    if task.get("include_clickstream_data"):
        raise KwError("include_clickstream_data doubles the price; leave it off (playbook 0.5).")
    if endpoint != "search_intent":
        for key in ("location_name", "language_name"):
            if key in task:
                raise KwError(f"Use location_code / language_code, not {key}.")
        for key, value in (("location_code", LOCATION), ("language_code", LANGUAGE)):
            if task.setdefault(key, value) != value:
                raise KwError(f"{key} must be {value!r} (playbook 0.5).")
    if endpoint in MAX_KEYWORDS and "keywords" in task:
        n = len(task["keywords"] or [])
        if not n or n > MAX_KEYWORDS[endpoint]:
            raise KwError(f"{endpoint} takes 1-{MAX_KEYWORDS[endpoint]} keywords per call (got {n}).")
    return api, path, task


def ceiling(api, endpoint, task):
    if api == "ads":
        return ADS_LIVE
    items = len(task.get("keywords") or []) if endpoint in PER_KEYWORD else int(task.get("limit") or 100)
    return LABS_TASK + LABS_ITEM * items


def fetch(type_, step, endpoint, task, go=False, about=None):
    """One DataForSEO task for a step of a type. Without go: says what would be sent and the most it can cost, and
    sends nothing. With go: sends it, stores the answer whole, and writes the step's rows from it."""
    check_type(type_)
    api, path, task = prepare(step, endpoint, task)
    most = ceiling(api, endpoint, task)
    left = balance()
    plan = {"type": type_, "step": step, "endpoint": f"{api}/{endpoint}", "task": task,
            "most_it_can_cost_usd": round(most, 4), "balance_usd": round(left, 2)}
    if left < most:
        raise KwError(f"The balance (${left:.2f}) can't cover this call's ceiling (${most:.3f}). Nothing was sent. "
                      "A new account's login goes in Houston's secrets/dataforseo.json.")
    if not go:
        return dict(plan, sent=False, say="Nothing was sent. Tell the user the cost, then call again with go=true.")
    try:
        j = serp_check._send(path, [task])
    except serp_check.CheckError as e:
        raise KwError(f"{e} If this was a paid call, check the DataForSEO dashboard before sending it again.") from None
    code, message = _status(j)
    if code == RATE_LIMIT:
        raise KwError("DataForSEO allows 6 calls a minute. Wait a minute and send it again. Nothing was charged.")
    got = record(type_, step, endpoint, task, j, "fetch", about)
    _balance["value"] = left - (got["cost_usd"] or 0)
    if code != OK:
        raise KwError(f"DataForSEO said: {message} (code {code}). Cost ${got['cost_usd']}. The answer is stored "
                      f"(fetch {got['fetch_id']}); no rows were written.")
    return dict(got, sent=True, balance_usd=round(_balance["value"], 2))


def load_saved(type_, step, endpoint, file, about=None):
    """Store an answer that was already paid for (a file in the Product Page SEO project's data/dataforseo folder),
    exactly as a fetch would. Free."""
    check_type(type_)
    api, _, _ = prepare(step, endpoint, {"keywords": ["x"]} if endpoint in MAX_KEYWORDS else {})
    path = (SAVED_ROOT / str(file)).resolve()
    if SAVED_ROOT.resolve() not in path.parents or path.suffix != ".json" or not path.is_file():
        raise KwError(f"Only .json files inside {SAVED_ROOT} can be loaded; {file!r} isn't one.")
    try:
        answer = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise KwError(f"{path.name} isn't valid JSON: {e}") from None
    task = (_task_of(answer).get("data") or {}) if isinstance(_task_of(answer), dict) else {}
    done = _read("SELECT fetch_id FROM kw_fetches WHERE type = ? AND step = ? AND source = ?", (type_, step, path.name))
    if done:
        raise KwError(f"{path.name} is already loaded for {type_}, step {step} (fetch {done[0][0]}).")
    day = re.match(r"(\d{4}-\d{2}-\d{2})_", path.name)                # the day it was fetched, from the file's name
    return dict(record(type_, step, endpoint, task, answer, path.name, about, day.group(1) + " 00:00:00" if day else None),
                sent=False)


def _task_of(answer):
    if isinstance(answer, dict) and isinstance(answer.get("tasks"), list) and answer["tasks"]:
        return answer["tasks"][0] or {}
    return answer if isinstance(answer, dict) else {}


def _items_of(task):
    """The answer's items, whatever the endpoint: Labs keeps them in result[0].items, Google Ads in result."""
    res = task.get("result")
    if isinstance(res, list) and res and isinstance(res[0], dict) and isinstance(res[0].get("items"), list):
        return res[0]["items"]
    if isinstance(res, list) and res and isinstance(res[0], dict) and "keyword" in res[0]:
        return res
    if isinstance(task.get("items"), list):
        return task["items"]
    return []


def _word(item):
    """(search, volume, peak, peak ratio, intent) of one item of any keyword endpoint."""
    kd = item.get("keyword_data") if isinstance(item.get("keyword_data"), dict) else item
    info = kd.get("keyword_info") if isinstance(kd.get("keyword_info"), dict) else kd
    peak, ratio = peak_of(info.get("monthly_searches"))
    intent = (kd.get("search_intent_info") or {}).get("main_intent") or (item.get("keyword_intent") or {}).get("label") or ""
    return kd.get("keyword") or item.get("keyword") or "", info.get("search_volume"), peak, ratio, intent


def _host(text):
    m = re.search(r"https?://([^/]+)", str(text or ""))
    return (m.group(1) if m else str(text or "")).lower().removeprefix("www.").strip("/*")


def parse(step, endpoint, task, items, about=None):
    """The rows an answer gives: [(step, key, data)]. Unknown shapes give no rows (the answer stays stored whole)."""
    about, out = about or {}, []
    for it in items:
        if not isinstance(it, dict):
            continue
        if endpoint in ("serp_competitors", "competitors_domain"):
            site = _host(it.get("domain"))
            if site:
                out.append(("A2", site, {
                    "site": site, "searches": it.get("keywords_count", it.get("intersections")),
                    "typical_place": it.get("median_position"),
                    "avg_place": round(it["avg_position"], 1) if isinstance(it.get("avg_position"), (int, float)) else None,
                    "visibility": round(it["visibility"], 2) if isinstance(it.get("visibility"), (int, float)) else None}))
            continue
        if endpoint == "relevant_pages":
            url = it.get("page_address") or ""
            org = ((it.get("metrics") or {}).get("organic") or {})
            if url:
                out.append(("A4", f"page|{url}", {"site": _host(url), "url": url, "searches": org.get("count"),
                                                   "traffic": round(org["etv"]) if isinstance(org.get("etv"), (int, float)) else None}))
            continue
        search, volume, peak, ratio, intent = _word(it)
        if not search:
            continue
        key = fold(search)
        base = {"search": search, "volume": volume, "peak": peak, "peak_ratio": ratio, "intent": intent}
        if endpoint in ("page_intersection", "domain_intersection"):
            hits = {}
            if endpoint == "page_intersection":
                found = [v for v in (it.get("intersection_result") or {}).values() if isinstance(v, dict)]
            else:
                found = [it["first_domain_serp_element"]] if isinstance(it.get("first_domain_serp_element"), dict) else []
            for v in found:
                site = _host(v.get("domain") or v.get("url") or task.get("target1"))
                place = v.get("rank_group")
                if not site or not place:
                    continue
                hits[site] = place
                if place <= 20:
                    out.append(("A4", f"{key}|{site}", {"search": search, "volume": volume, "site": site,
                                                        "url": v.get("url") or "", "title": v.get("title") or "", "place": place}))
            out.append(("A3", key, dict(base, sites=hits)))
        elif endpoint == "ranked_keywords":
            el = ((it.get("ranked_serp_element") or {}).get("serp_item") or {})
            target = str(task.get("target") or "")
            if step == "P3":
                out.append(("P3", f"{about.get('sku', '')}|{target}|{key}", {
                    "sku": str(about.get("sku", "")), "url": target, "search": search, "volume": volume, "place": el.get("rank_group")}))
            else:
                out.append(("A4", f"{key}|{_host(target)}", {"search": search, "volume": volume, "site": _host(target),
                                                             "url": el.get("url") or target, "title": el.get("title") or "",
                                                             "place": el.get("rank_group")}))
        elif endpoint in ("search_volume", "keyword_overview", "search_intent", "bulk_keyword_difficulty"):
            out.append(("A7", key, dict(base, source="Google Ads" if endpoint == "search_volume" else "DataForSEO",
                                        difficulty=it.get("keyword_difficulty"))))
        else:                                               # keyword_suggestions, related_keywords, keyword_ideas, keywords_for_keywords
            seed = task.get("keyword") if isinstance(task.get("keyword"), str) else ""
            out.append(("A5", key, dict(base, seeds=[seed] if seed else [])))
    return out


def record(type_, step, endpoint, task, answer, source, about=None, when=None):
    """Store one answer whole and write its rows. Returns a short summary."""
    t = _task_of(answer)
    code, message = _status(answer) if isinstance(answer, dict) and "tasks" in answer else (t.get("status_code"), t.get("status_message"))
    cost = float(t.get("cost") or 0)                       # a loaded file keeps the cost it had when it was fetched
    items = _items_of(t) if code == OK else []
    parsed = parse(step, endpoint, {**(t.get("data") or {}), **(task or {})}, items, about) if items else []
    with closing(_writer()) as c, c:
        cur = c.execute(
            "INSERT INTO kw_fetches (type, step, api, endpoint, params, fetched_at, status_code, status_message, cost, "
            "items, source, raw) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (type_, step, "ads" if endpoint in ADS else "labs", endpoint,
             json.dumps({"task": task, "about": about or {}}, ensure_ascii=False), when or now(), code, message, cost, len(items),
             source, json.dumps(answer, ensure_ascii=False)))
        fetch_id = cur.lastrowid
        counts = {}
        for row_step, key, data in parsed:
            _upsert(c, type_, row_step, key, data, None, "claude", fetch_id, fetched=True)
            counts[row_step] = counts.get(row_step, 0) + 1
        if code == OK and not c.execute("SELECT 1 FROM kw_steps WHERE type = ? AND step = ?", (type_, step)).fetchone():
            c.execute("INSERT INTO kw_steps VALUES (?, ?, 'done', '', ?)", (type_, step, now()))
    first = (t.get("result") or [{}])[0] if isinstance(t.get("result"), list) and t.get("result") else {}
    return {"fetch_id": fetch_id, "status": f"{message} (code {code})", "cost_usd": cost, "items_in_the_answer": len(items),
            "more_available": first.get("total_count") if isinstance(first, dict) else None,
            "rows_written": counts or "none: read the answer with run_sql on kw_fetches.raw and save rows yourself",
            "sample": [f"{k}: {json.dumps(d, ensure_ascii=False)[:160]}" for _, k, d in parsed[:5]]}


# --- Check Google from the chat (A8) ---------------------------------------------------------------------------------
def check_google(type_, sku, searches, go=False):
    """Check Google's first page for the searches, on a phone and on a computer, and keep the answers in Check
    Google's own tables (the product's Comparisons tab shows them too). Without go: only the cost."""
    check_type(type_)
    qs, seen = [], set()
    for q in searches or []:
        q = " ".join(str(q or "").split())[:200]
        if q and q.lower() not in seen:
            seen.add(q.lower())
            qs.append(q)
    if not qs:
        raise KwError("No search to check: give at least one.")
    if len(qs) > MAX_CHECKS:
        raise KwError(f"At most {MAX_CHECKS} searches per call (got {len(qs)}).")
    sku = str(sku or "").strip()
    if sku and not _read("SELECT 1 FROM products WHERE sku = ?", (sku,)):
        raise KwError(f"No product with SKU {sku!r}. Give the SKU of the product the searches are checked for, or ''.")
    least, most = serp_check.cost_range(len(qs))
    left = balance()
    plan = {"type": type_, "sku": sku, "searches": qs, "devices": "phone and computer",
            "cost_usd": f"{least:.3f} to {most:.3f}", "balance_usd": round(left, 2)}
    if left < most:
        raise KwError(f"The balance (${left:.2f}) can't cover this check (up to ${most:.3f}). Nothing was sent.")
    if not go:
        return dict(plan, sent=False, say="Nothing was sent. Tell the user the cost, then call again with go=true.")
    run_id, done, errors, cost, stopped = uuid.uuid4().hex, 0, 0, 0.0, None
    for q in qs:
        for device, os_ in serp_check.DEVICES:
            base = {"run_id": run_id, "sku": sku, "query": q, "device": device, "os": os_,
                    "location_code": serp_check.LOCATION, "language_code": serp_check.LANGUAGE, "pixels": 0}
            try:
                j = serp_check._send("/serp/google/organic/live/advanced",
                                     serp_check._task(q, device, os_, False, f"houston|{sku}|{device}"))
            except serp_check.CheckError as e:
                _save_check(base, error=str(e)[:500])
                errors, stopped = errors + 1, str(e)
                break
            task = (j.get("tasks") or [{}])[0] or {}
            result = (task.get("result") or [None])[0]
            if j.get("status_code") != OK or task.get("status_code") != OK or not isinstance(result, dict):
                said = serp_check._said(j if j.get("status_code") != OK else task)
                _save_check({**base, "status_code": task.get("status_code") or j.get("status_code"),
                             "status_message": task.get("status_message") or j.get("status_message"),
                             "cost": task.get("cost")}, raw=task or None, error=said[:500])
                errors, stopped = errors + 1, said
                break
            cost += float(task.get("cost") or 0)
            summary, item_rows = serp_check.parse(result)
            _save_check({**base, "status_code": task.get("status_code"), "status_message": task.get("status_message"),
                         "cost": task.get("cost")}, summary, item_rows, raw=task)
            done += 1
        if stopped:
            break
    with closing(_writer()) as c, c:
        for q in qs:
            _upsert(c, type_, "A8", fold(q), {"search": q, "sku": sku})
        if done and not c.execute("SELECT 1 FROM kw_steps WHERE type = ? AND step = 'A8'", (type_,)).fetchone():
            c.execute("INSERT INTO kw_steps VALUES (?, 'A8', 'done', '', ?)", (type_, now()))
    _balance["value"] = left - cost
    return dict(plan, sent=True, checks_done=done, errors=errors, stopped=stopped, cost_usd=round(cost, 4),
                balance_usd=round(_balance["value"], 2),
                say="Read the results with run_sql (serp_checks, serp_items), then label each search (A8) and each "
                    "result (A8R) with keyword_save.")


def _save_check(base, summary=None, item_rows=(), raw=None, error=""):
    """serp_check._save with this module's writer (the MCP server's own connection is read-only)."""
    row = dict.fromkeys(serp_check._CHECK_COLS)
    row.update(base)
    row.update(summary or {})
    row["check_id"] = uuid.uuid4().hex
    row["checked_at"] = serp_check._stamp()
    row["error"] = error
    row["raw"] = gzip.compress(json.dumps(raw, ensure_ascii=False).encode("utf-8")) if raw is not None else None
    cols, icols = serp_check._CHECK_COLS, serp_check._ITEM_COLS
    with closing(_writer()) as c, c:
        c.execute(f"INSERT INTO serp_checks ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [row[k] for k in cols])
        for r in item_rows:
            c.execute(f"INSERT INTO serp_items ({','.join(icols)}) VALUES ({','.join('?' * len(icols))})",
                      [row["check_id"] if k == "check_id" else r.get(k) for k in icols])
    return row["check_id"]


# --- what Claude sees at the start of a type --------------------------------------------------------------------------
def status(type_=""):
    """Without a type: the types that have anything, and the balance. With a type: every step's state, what each
    step can fetch, the labels in use and the type's rule."""
    if not type_:
        done, of = parts_done()
        touched = sorted({r[0] for r in _read("SELECT DISTINCT type FROM kw_rows")} | set(done))
        return {"types_started": {t: {p: f"{n} of {of[p]}" for p, (n, _) in done.get(t, {p: (0, 0) for p in PARTS}).items()}
                                  for t in touched},
                "types_in_all": len(all_types()),
                "say": "Call keyword_status with a type for its steps. Types are the triage's (e.g. 'Năut')."}
    check_type(type_)
    st = steps(type_)
    pattern, by = rule(type_)
    try:
        bal = round(balance(), 2)
    except KwError as e:
        bal = str(e)
    return {
        "type": type_, "products": [f"{p['sku']}: {p['name']}" for p in products_of(type_)],
        "rule_for_its_searches": {"pattern": pattern, "set_by": by,
                                  "note": "Matched on the folded search (lower case, no diacritics). Set it in A1 with keyword_save(match=...)."},
        "steps": {code: {"name": STEPS[code][0], "state": STATE_WORDS[s["state"]], "note": s["note"], "rows": s["rows"],
                         "cost_usd": round(s["cost"], 4), "last_fetch": s["fetched"],
                         "can_fetch": STEP_ENDPOINTS.get(code, ["Check Google (keyword_check_google)"] if code == "A8" else [])}
                  for code, s in st.items()},
        "labels": {s: label_options(type_, s) for s in LABELS},
        "row_steps": {"A1": "data {word, from}", "A2": "data {site}; label = kind of site", "A3": "data {search}; label",
                      "A4": "data {search, site, url, title, place}; label = kind of page", "A5": "data {search}; label",
                      "A6": "data {search}; label = the question's topic", "A7": "data {search, volume}",
                      "A8": "data {search}; label = kind of page that wins", "A8R": "data {search, site, title}; label = what the result is",
                      "P2": "data {sku, search}", "P3": "data {sku, url, search, place}",
                      "P4": "data {sku, main, also: [...], note}; label = review",
                      "C1": "one row per group of searches, keyed on its main search: data {search, group, searches "
                            "(the group's searches with their numbers, as text), volume, intent, fit, gain, demand, "
                            "effort, score, extra_clicks, idea, note}",
                      "C2": "data {search, small_shops, our_place, note}; label = reach: " + " / ".join(REACH),
                      "C6": "data {search, owner (a SKU, a page path, or 'NEW: ...'), kind (product / category / "
                            "blog post / new page), why}",
                      "C3, C4, C5": "no rows: the page works them out (A8's labels; the best month in A3, A5, A7; "
                                    "the products' sales)",
                      "C7":"data {search, owner, kind, reach, peak, also: [...], questions: [...], note, order}; label = review",
                      "CX": "data {search, why}: searches the map leaves out"},
        "balance_usd": bal,
    }
