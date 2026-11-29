"""Check Google (Product Analysis, Phase D, item 15): Google's page 1 for a product's searches, on a phone and on a
computer, in Romania, from DataForSEO's Live Google Organic SERP Advanced endpoint. No Streamlit code here.

- check(): one run for one product: every search, on both devices (Stefan, 4 Nov 2026: always both, to compare).
  Each answer is stored whole (gzip JSON, so it can be read again later without paying again) and as one row per
  element of page 1 (serp_items). Nothing is ever overwritten: each check keeps its date.
- latest() / history() / items(): what the product page shows.
- balance(): the account's balance, from DataForSEO's user_data call, which is free.

Google sent most plain results of the first real check (4 Nov 2026: 37 of 53) as redirect links,
https://google.com/goto?url=..., which DataForSEO reports with the domain google.com. So each result's real site is
looked for in every field of the result (breadcrumb, related_search_url, sitelinks, ...), and which field gave it is
kept in serp_items.site_from. Stored answers read by an older version of these rules are read again, once, from
their stored copy (PARSE_VERSION), so nothing is paid twice.

What is asked, per DataForSEO's docs (read 4 Nov 2026): location Romania (location_code 2642), language Romanian
(ro), page 1 only (depth 10), phone as Android and computer as Windows (DataForSEO's defaults for each device),
and AI Overviews even when Google loads them late (load_async_ai_overview). Pixel positions are optional
(calculate_rectangles). Prices from the same docs: $0.002 a search, +$0.002 for the AI Overview part (refunded
when Google shows none), +$0.002 for pixel positions. Houston stores the cost DataForSEO reports for each search.

Results are not personalised (DataForSEO ignores search history), so Stefan's own browser can show something else.
Credentials: secrets/dataforseo.json = {"login": "...", "password": "..."}, from the API Access page of the
DataForSEO dashboard. Read only when a call is made; never shown, logged or stored anywhere else.
"""
import base64
import datetime
import gzip
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import closing
from pathlib import Path

import core

API = "https://api.dataforseo.com/v3"
SECRET = Path(__file__).parent / "secrets" / "dataforseo.json"
LOCATION, LANGUAGE = 2642, "ro"
DEVICES = [("mobile", "android"), ("desktop", "windows")]
DEVICE_LABEL = {"mobile": "Phone", "desktop": "Computer"}
SCREEN = {"mobile": (360, 800), "desktop": (1920, 1080)}   # screen size asked for when pixel positions are on
BASE_COST, AI_COST, PIXEL_COST = 0.002, 0.002, 0.002
MAX_SEARCHES = 5
OURS = "biomania.ro"
OK = 20000
PARSE_VERSION = 2          # raise when parse() changes: stored answers are read again
ADS = {"paid", "shopping"}  # DataForSEO's types for text ads and the sponsored Shopping box

SCHEMA = """
CREATE TABLE IF NOT EXISTS serp_checks (check_id TEXT PRIMARY KEY, run_id TEXT, checked_at TEXT, sku TEXT,
    query TEXT, device TEXT, os TEXT, location_code INTEGER, language_code TEXT, pixels INTEGER, status_code INTEGER,
    status_message TEXT, cost REAL, results_count INTEGER, item_types TEXT, check_url TEXT, google_time TEXT,
    our_rank INTEGER, our_place INTEGER, our_url TEXT, our_y INTEGER, screen_height INTEGER, ai_overview INTEGER,
    ai_cites_us INTEGER, raw BLOB, error TEXT, parse_version INTEGER, sc_position INTEGER);
CREATE INDEX IF NOT EXISTS ix_serp_checks_sku ON serp_checks (sku, checked_at);
CREATE TABLE IF NOT EXISTS serp_items (check_id TEXT, n INTEGER, rank_absolute INTEGER, rank_group INTEGER,
    side TEXT, type TEXT, domain TEXT, url TEXT, title TEXT, description TEXT, price TEXT, rating REAL,
    votes INTEGER, ours INTEGER, mentions_us INTEGER, inside INTEGER, inside_sites TEXT, y INTEGER, height INTEGER,
    site TEXT, site_from TEXT, breadcrumb TEXT, website_name TEXT, PRIMARY KEY (check_id, n));
"""
_NEW_COLUMNS = {"serp_checks": [("parse_version", "INTEGER"), ("sc_position", "INTEGER")],
                "serp_items": [("site", "TEXT"), ("site_from", "TEXT"), ("breadcrumb", "TEXT"), ("website_name", "TEXT")]}

TABLE_NOTES = {
    "serp_checks": "Check Google (Product Analysis > Product page, tab Comparisons): one row per search and device "
                   "checked with DataForSEO (Google, Romania, Romanian, page 1). device mobile = phone (Android), "
                   "desktop = computer (Windows). our_rank = our first plain (organic) result among the plain "
                   "results, 1 = first; our_place = its place among everything on the page (ads and boxes "
                   "included); both empty when we're not on page 1. sc_position = the topmost element with a link "
                   "to us, counted the way Search Console counts position (ads left out, panels beside the results "
                   "after the results column). ai_overview / ai_cites_us are 0/1. cost in "
                   "USD as DataForSEO reported it. raw = the whole answer, gzip JSON. error is filled when the "
                   "search failed; status_code 20000 = OK.",
    "serp_items": "Check Google: one row per element of page 1 of a check (join serp_checks on check_id), in page "
                  "order (n). site = the result's real site: domain, or, when Google sent a google.com redirect "
                  "link, the address found elsewhere in the result (site_from says which field). "
                  "type is DataForSEO's element type (organic, paid, popular_products, shopping, "
                  "ai_overview, people_also_ask, ...); side left/right (right = beside the results on a "
                  "computer). ours = the element is biomania.ro's; mentions_us = biomania.ro appears anywhere "
                  "inside it (e.g. among an AI Overview's sources or a product box's shops). inside = how many "
                  "sub-elements it has; inside_sites = the sites among them. y / height in pixels, only when the "
                  "check asked for pixel positions.",
}


class CheckError(Exception):
    pass


def connect():
    c = core.connect()
    if not core.READ_ONLY:
        c.executescript(SCHEMA)
        for table, cols in _NEW_COLUMNS.items():          # tables made by version 1 get the new columns
            have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
            for name, kind in cols:
                if name not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
        c.commit()
    return c


def _table_ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name = 'serp_checks'").fetchone())


# --- credentials and calls ---------------------------------------------------------------------------------------
def credentials():
    try:
        d = json.loads(SECRET.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise CheckError(f"No DataForSEO file yet. Create {SECRET} with one line, "
                         '{"login": "your API login", "password": "your API password"} '
                         "(Setup guides, guide 1).") from None
    except ValueError:
        raise CheckError(f"{SECRET.name} isn't valid JSON. It should hold exactly one line: "
                         '{"login": "your API login", "password": "your API password"}.') from None
    login = str((d or {}).get("login") or "").strip()
    password = str((d or {}).get("password") or "").strip()
    if not login or not password:
        raise CheckError(f"{SECRET.name} needs both a login and a password.")
    return login, password


def ready():
    """(True, '') when the credentials file is in place, else (False, what to do)."""
    try:
        credentials()
        return True, ""
    except CheckError as e:
        return False, str(e)


def _send(path, payload=None, timeout=120):
    """One call to DataForSEO's API. Returns its JSON answer, also when the HTTP status is an error."""
    login, password = credentials()
    token = base64.b64encode(f"{login}:{password}".encode("utf-8")).decode("ascii")
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(API + path, data=data, method="GET" if payload is None else "POST",
                                 headers={"Authorization": "Basic " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        body = e.read()
        try:
            return json.loads(body.decode("utf-8"))
        except ValueError:
            raise CheckError(f"DataForSEO answered with HTTP error {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise CheckError(f"Couldn't reach DataForSEO ({getattr(e, 'reason', e)}). Check the internet "
                         "connection and press again.") from None
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        raise CheckError("DataForSEO's answer wasn't readable.") from None


def _said(j):
    return f"DataForSEO said: {j.get('status_message') or 'no message'} (code {j.get('status_code')})"


def balance():
    """The account's balance in USD (free call). Also kept in settings, with the time it was read."""
    j = _send("/appendix/user_data")
    if j.get("status_code") != OK:
        raise CheckError(_said(j))
    task = (j.get("tasks") or [{}])[0]
    if task.get("status_code") not in (None, OK):
        raise CheckError(_said(task))
    money = ((task.get("result") or [{}])[0] or {}).get("money") or {}
    value = money.get("balance")
    core.set_setting("dataforseo_balance", json.dumps({"balance": value, "at": core.now()}))
    return value


def last_balance():
    """{'balance', 'at'} as last read, or None."""
    try:
        d = json.loads(core.setting("dataforseo_balance") or "null")
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


# --- what a check costs ---------------------------------------------------------------------------------------------
def clean_queries(text_or_list):
    """Searches as typed, one per line: spaces tidied, the same search once, at most MAX_SEARCHES."""
    lines = text_or_list.splitlines() if isinstance(text_or_list, str) else list(text_or_list or [])
    out, seen = [], set()
    for q in lines:
        q = " ".join(str(q or "").split())[:200]
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out[:MAX_SEARCHES]


def cost_range(n_searches, pixels=False):
    """(least, most) in USD for n searches on both devices: the AI Overview part is refunded where there is none."""
    base = BASE_COST + (PIXEL_COST if pixels else 0)
    n = n_searches * len(DEVICES)
    return n * base, n * (base + AI_COST)


# --- reading one answer --------------------------------------------------------------------------------------------
_HOST = re.compile(r"https?://([a-z0-9][a-z0-9.-]*\.[a-z]{2,})", re.I)
_GOOGLE = re.compile(r"(^|\.)(google(\.[a-z]{2,3}){1,2}|gstatic\.com|googleusercontent\.com|googleapis\.com)$", re.I)
_SITE_FIELDS = ("breadcrumb", "url", "related_search_url", "cache_url", "website_name")


def _is_google(host):
    return bool(_GOOGLE.search((host or "").strip()))


def _hosts(text):
    """Every web address's host in a piece of text, also when it is percent-encoded inside another address."""
    t = urllib.parse.unquote(urllib.parse.unquote(str(text or "")))
    return [h.lower().rstrip(".") for h in _HOST.findall(t)]


def _site(item):
    """(the element's real site, the field it came from). A result Google sent as a google.com redirect link is
    looked for in its other fields, then anywhere inside it. Boxes with elements of their own (a knowledge panel,
    a product box) have no site of their own: their sites are in inside_sites."""
    d = (item.get("domain") or "").lower().strip()
    if d and not _is_google(d):
        return d, "domain"
    if [s for s in (item.get("items") or []) if isinstance(s, dict)]:
        return d, "domain"
    for field in _SITE_FIELDS:
        for h in _hosts(item.get(field)):
            if not _is_google(h):
                return h, field
    found = []

    def walk(v, path):
        if found:
            return
        if isinstance(v, dict):
            for k, x in v.items():
                if k not in _SITE_FIELDS or path:
                    walk(x, path + [k])
        elif isinstance(v, list):
            for x in v:
                walk(x, path)
        elif isinstance(v, str) and path and path[-1] not in ("title", "description", "pre_snippet",
                                                               "extended_snippet", "text"):
            for h in _hosts(v):
                if not _is_google(h):
                    found.append((h, ".".join(path)))
                    return
    walk(item, [])
    return found[0] if found else (d, "domain")


def sc_position(rows):
    """The topmost element with a link to us, counted the way Search Console counts position: every element of
    the results column in order, ads left out (text ads and the sponsored Shopping box), then panels beside the
    results. None when nothing links to us.
    Google's rule: the topmost position occupied by a link to the site; all links in a knowledge panel or a
    carousel share its position (Search Console Help, 'What are impressions, position, and clicks?')."""
    pos = 0
    for r in [r for r in rows if r["side"] != "right"] + [r for r in rows if r["side"] == "right"]:
        if r["type"] in ADS:
            continue
        pos += 1
        if r["ours"] or r["mentions_us"]:
            return pos
    return None


def _is_ours(domain):
    d = (domain or "").lower().strip()
    return d == OURS or d.endswith("." + OURS)


def _mentions_us(obj):
    return OURS in json.dumps(obj, ensure_ascii=False).lower()


def _sites_inside(item):
    """The sites named inside an element (shops in a product box, sources of an AI Overview, ...), in page order."""
    found = []

    def walk(v, top):
        if isinstance(v, dict):
            if not top:
                site = v.get("domain") or v.get("seller") or v.get("source") or ""
                if isinstance(site, str) and site.strip() and site.strip() not in found:
                    found.append(site.strip())
            for k, x in v.items():
                if isinstance(x, (dict, list)) and k not in ("rectangle", "price", "rating"):
                    walk(x, False)
        elif isinstance(v, list):
            for x in v:
                walk(x, False)
    walk(item, True)
    return found


def _text_inside(item, limit=600):
    """The words of an element with no description of its own (an AI Overview's text, a list of questions)."""
    parts = []
    for sub in item.get("items") or []:
        if isinstance(sub, dict):
            t = sub.get("text") or sub.get("title") or ""
            if isinstance(t, str) and t.strip():
                parts.append(" ".join(t.split()))
        elif isinstance(sub, str) and sub.strip():
            parts.append(sub.strip())
        if sum(len(p) for p in parts) > limit:
            break
    if not parts and isinstance(item.get("text"), list):
        parts = [str(t) for t in item["text"] if t]
    return " · ".join(parts)[:limit]


def _price(item):
    p = item.get("price") or {}
    if not isinstance(p, dict):
        return ""
    if p.get("displayed_price"):
        return str(p["displayed_price"])
    if p.get("current") is not None:
        return f"{p['current']} {p.get('currency') or ''}".strip()
    return ""


def parse(result):
    """One answer (a task's result[0]) as (summary, rows). Rows: one per element of page 1, in page order."""
    rows = []
    for n, it in enumerate([i for i in (result.get("items") or []) if isinstance(i, dict)], 1):
        rating = it.get("rating") or {}
        rect = it.get("rectangle") or {}
        subs = [s for s in (it.get("items") or []) if isinstance(s, (dict, str))]
        site, site_from = _site(it)
        rows.append({
            "n": n, "rank_absolute": it.get("rank_absolute"), "rank_group": it.get("rank_group"),
            "side": it.get("position") or "", "type": it.get("type") or "", "domain": it.get("domain") or "",
            "url": it.get("url") or "", "title": str(it.get("title") or it.get("featured_title") or "")[:500],
            "description": str(it.get("description") or _text_inside(it) or "")[:1000], "price": _price(it),
            "rating": rating.get("value") if isinstance(rating, dict) else None,
            "votes": rating.get("votes_count") if isinstance(rating, dict) else None,
            "ours": int(_is_ours(site)), "mentions_us": int(_mentions_us(it)), "inside": len(subs),
            "inside_sites": ", ".join(_sites_inside(it)[:15]),
            "y": rect.get("y") if isinstance(rect, dict) else None,
            "height": rect.get("height") if isinstance(rect, dict) else None,
            "site": site, "site_from": site_from, "breadcrumb": str(it.get("breadcrumb") or "")[:300],
            "website_name": str(it.get("website_name") or "")[:200]})
    ours = next((r for r in rows if r["type"] == "organic" and r["ours"]), None)
    ai = [r for r in rows if r["type"] == "ai_overview"]
    summary = {"results_count": result.get("se_results_count"),
               "item_types": json.dumps(result.get("item_types") or [], ensure_ascii=False),
               "check_url": result.get("check_url") or "", "google_time": result.get("datetime") or "",
               "our_rank": ours["rank_group"] if ours else None, "our_place": ours["rank_absolute"] if ours else None,
               "our_url": ours["url"] if ours else "", "our_y": ours["y"] if ours else None,
               "ai_overview": int(bool(ai)), "ai_cites_us": int(any(r["mentions_us"] for r in ai)),
               "sc_position": sc_position(rows), "parse_version": PARSE_VERSION}
    return summary, rows


# --- storing ------------------------------------------------------------------------------------------------------
_CHECK_COLS = ["check_id", "run_id", "checked_at", "sku", "query", "device", "os", "location_code", "language_code",
               "pixels", "status_code", "status_message", "cost", "results_count", "item_types", "check_url",
               "google_time", "our_rank", "our_place", "our_url", "our_y", "screen_height", "ai_overview",
               "ai_cites_us", "raw", "error", "parse_version", "sc_position"]
_ITEM_COLS = ["check_id", "n", "rank_absolute", "rank_group", "side", "type", "domain", "url", "title", "description",
              "price", "rating", "votes", "ours", "mentions_us", "inside", "inside_sites", "y", "height", "site",
              "site_from", "breadcrumb", "website_name"]


def _stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:23]   # milliseconds: two checks never clash


def _save(base, summary=None, rows=(), raw=None, error=""):
    row = dict.fromkeys(_CHECK_COLS)
    row.update(base)
    row.update(summary or {})
    row["check_id"] = uuid.uuid4().hex
    row["checked_at"] = _stamp()
    row["error"] = error
    row["raw"] = gzip.compress(json.dumps(raw, ensure_ascii=False).encode("utf-8")) if raw is not None else None
    with closing(connect()) as c, c:
        c.execute(f"INSERT INTO serp_checks ({','.join(_CHECK_COLS)}) VALUES ({','.join('?' * len(_CHECK_COLS))})",
                  [row[k] for k in _CHECK_COLS])
        for r in rows:
            c.execute(f"INSERT INTO serp_items ({','.join(_ITEM_COLS)}) VALUES ({','.join('?' * len(_ITEM_COLS))})",
                      [row["check_id"] if k == "check_id" else r.get(k) for k in _ITEM_COLS])
    return row["check_id"]


def _task(query, device, os_, pixels, tag):
    t = {"keyword": query.replace("%", "%25").replace("+", "%2B"), "location_code": LOCATION,
         "language_code": LANGUAGE, "device": device, "os": os_, "depth": 10, "load_async_ai_overview": True,
         "tag": tag[:255]}
    if pixels:
        w, h = SCREEN[device]
        t.update({"calculate_rectangles": True, "browser_screen_width": w, "browser_screen_height": h})
    return [t]


def check(sku, queries, pixels=False, progress=lambda f, t: None):
    """Check every search on a phone and on a computer, and store each answer. Returns {'checked', 'errors',
    'cost', 'stopped', 'run_id'}; 'stopped' says why the run ended early, else None."""
    queries = clean_queries(queries)
    if not queries:
        raise CheckError("No search to check: type at least one.")
    credentials()                                          # a missing file stops before anything is asked
    sku = (sku or "").strip()
    run_id = uuid.uuid4().hex
    jobs = [(q, d, o) for q in queries for d, o in DEVICES]
    done = errors = in_a_row = 0
    cost, stopped = 0.0, None
    for i, (q, device, os_) in enumerate(jobs):
        progress(i / len(jobs), f"{DEVICE_LABEL[device]}: „{q}” ({i + 1} of {len(jobs)})")
        base = {"run_id": run_id, "sku": sku, "query": q, "device": device, "os": os_, "location_code": LOCATION,
                "language_code": LANGUAGE, "pixels": int(bool(pixels)),
                "screen_height": SCREEN[device][1] if pixels else None}
        try:
            j = _send("/serp/google/organic/live/advanced", _task(q, device, os_, pixels, f"houston|{sku}|{device}"))
        except CheckError as e:
            _save(base, error=str(e)[:500])
            errors += 1
            stopped = str(e)
            break
        if j.get("status_code") != OK:                     # the whole call refused: login, balance, limits
            _save({**base, "status_code": j.get("status_code"), "status_message": j.get("status_message")},
                  error=_said(j)[:500])
            errors += 1
            stopped = _said(j)
            break
        task = (j.get("tasks") or [{}])[0] or {}
        if task.get("status_code") is None:                # an answer with no search in it: keep it whole
            _save(base, raw=j, error=(f"DataForSEO's answer had no search result in it ({_said(j)}; searches in "
                                      f"the answer: {j.get('tasks_count', 0)}). Press again later.")[:500])
            errors += 1
            in_a_row += 1
            if in_a_row >= 2:
                stopped = "Two searches in a row came back empty, so the check stopped. " + _said(j)
                break
            continue
        cost += float(task.get("cost") or 0)
        base.update({"status_code": task.get("status_code"), "status_message": task.get("status_message"),
                     "cost": task.get("cost")})
        result = (task.get("result") or [None])[0]
        if task.get("status_code") != OK or not isinstance(result, dict):
            _save(base, raw=task, error=(_said(task) if task.get("status_code") != OK
                                         else "DataForSEO sent no result for this search.")[:500])
            errors += 1
            in_a_row += 1
            if in_a_row >= 2:                              # the same refusal twice: stop and say why
                stopped = "Two searches in a row failed, so the check stopped. " + _said(task)
                break
            continue
        summary, rows = parse(result)
        _save(base, summary, rows, raw=task)
        done += 1
        in_a_row = 0
    progress(1.0, "Done")
    try:
        balance()
    except CheckError:
        pass
    return {"checked": done, "errors": errors, "cost": cost, "stopped": stopped, "run_id": run_id}


# --- reading what's stored ------------------------------------------------------------------------------------------
def _dicts(c, sql, args):
    cur = c.execute(sql, args)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


_LIGHT = ", ".join(k for k in _CHECK_COLS if k != "raw")


_upgraded = set()
_SUMMARY_COLS = ["results_count", "item_types", "check_url", "google_time", "our_rank", "our_place", "our_url", "our_y",
                 "ai_overview", "ai_cites_us", "sc_position", "parse_version"]


def upgrade():
    """Read again, from their stored copy, the answers read by older rules (PARSE_VERSION). Once per run of Houston;
    never from the read-only connection. Returns how many answers were read again."""
    key = str(core.db_path())
    if core.READ_ONLY or key in _upgraded:
        return 0
    done = 0
    with closing(connect()) as c:
        old = c.execute("SELECT check_id, raw FROM serp_checks WHERE COALESCE(parse_version, 0) < ? AND error = '' "
                        "AND raw IS NOT NULL", (PARSE_VERSION,)).fetchall()
        for cid, blob in old:
            try:
                task = json.loads(gzip.decompress(blob).decode("utf-8"))
            except (OSError, ValueError):
                continue
            result = ((task or {}).get("result") or [None])[0]
            if not isinstance(result, dict):
                continue
            summary, rows = parse(result)
            with c:
                c.execute("DELETE FROM serp_items WHERE check_id = ?", (cid,))
                for r in rows:
                    c.execute(f"INSERT INTO serp_items ({','.join(_ITEM_COLS)}) VALUES "
                              f"({','.join('?' * len(_ITEM_COLS))})", [cid if k == "check_id" else r.get(k)
                                                                       for k in _ITEM_COLS])
                c.execute(f"UPDATE serp_checks SET {', '.join(k + ' = ?' for k in _SUMMARY_COLS)} WHERE check_id = ?",
                          [summary[k] for k in _SUMMARY_COLS] + [cid])
            done += 1
    _upgraded.add(key)
    return done


def history(sku):
    """Every check of a product, newest first, without the raw answers."""
    upgrade()
    with closing(core.connect()) as c:
        if not _table_ready(c):
            return []
        return _dicts(c, f"SELECT {_LIGHT} FROM serp_checks WHERE TRIM(sku) = ? ORDER BY checked_at DESC",
                      ((sku or "").strip(),))


def latest(sku):
    """The searches of the product's newest run, each with its newest successful check per device:
    [(query, {'mobile': check or None, 'desktop': check or None})], in the order they were checked."""
    rows = history(sku)
    if not rows:
        return []
    newest_run = rows[0]["run_id"]
    order = []
    for r in reversed([r for r in rows if r["run_id"] == newest_run]):
        if r["query"] not in order:
            order.append(r["query"])
    out = []
    for q in order:
        per = {}
        for device, _ in DEVICES:
            per[device] = next((r for r in rows if r["query"] == q and r["device"] == device and not r["error"]),
                               None)
        out.append((q, per))
    return out


def failed_in_newest_run(sku):
    """The checks of the newest run that failed, newest first."""
    rows = history(sku)
    return [r for r in rows if rows and r["run_id"] == rows[0]["run_id"] and r["error"]]


def items(check_id):
    """The elements of page 1 of one check, in page order."""
    upgrade()
    with closing(core.connect()) as c:
        if not _table_ready(c):
            return []
        return _dicts(c, "SELECT * FROM serp_items WHERE check_id = ? ORDER BY n", (check_id,))


def raw(check_id):
    """The whole answer DataForSEO sent for one check, as stored."""
    with closing(core.connect()) as c:
        row = c.execute("SELECT raw FROM serp_checks WHERE check_id = ?", (check_id,)).fetchone()
    return json.loads(gzip.decompress(row[0]).decode("utf-8")) if row and row[0] else None


def above_us(rows, place):
    """[(type, how many)] of what Google shows before our first plain result, in the results column. With
    place None (we're not on page 1), everything on page 1 in that column."""
    out = []
    for r in rows:
        if r["side"] == "right":
            continue
        if place is not None and (r["rank_absolute"] or 0) >= place:
            break
        if out and out[-1][0] == r["type"]:
            out[-1] = (r["type"], out[-1][1] + 1)
        else:
            out.append((r["type"], 1))
    return out
