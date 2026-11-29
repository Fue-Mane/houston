"""URL Analysis: pre-flight checks on what Search Console's URL Inspection says about every product page, in the same
shape as Data health (health.CHECKS): each check has an id, group, title, how, why and who fixes it.

Two kinds of group, kept apart so no page is counted twice for one cause:
- Data Houston holds: whether Houston has a fresh answer from Google for the page at all.
- What Google decided: indexing (with Google's own reason), whether Google has read our latest change, the
  canonical, and rich results split by the field Google says is missing, one row per field.
checklist(prop) returns (checks, issues): the checks, including one per rich-result field found, and
(check id, SKU, product, what's wrong) for every page that fails one. Every check of the second kind reads each
page's newest inspection that Google answered.
"""
import datetime
import json
import re
from contextlib import closing

import core
import url_inspection as ui

GROUPS = ["Data Houston holds", "Google's index", "Canonical", "Rich results"]

STATIC = [
    {"id": "stale", "group": "Data Houston holds", "title": "Inspected in the last 7 days",
     "how": "Each product page needs an inspection from the last 7 days. Red: never inspected, or the newest "
            "inspection is older.",
     "why": "Every other check reads the newest inspection: old data hides what Google sees now.",
     "fixer": "Houston: press Inspect on this page"},
    {"id": "refused", "group": "Data Houston holds", "title": "Google answered",
     "how": "The newest inspection of the page got an answer. Red: Google refused it; the reason is shown.",
     "why": "A refused page has no data at all.",
     "fixer": "Stefan: check Houston's access to the Search Console property; paste the reason in the build chat"},
    {"id": "indexed", "group": "Google's index", "title": "All pages indexed",
     "how": "Google's verdict on the page is Pass, so it can show in search. Red: it isn't, with Google's reason, "
            "for example discovered or crawled but not indexed, unknown to Google, blocked, or excluded by noindex.",
     "why": "A page outside the index gets no impressions at all.",
     "fixer": "Stefan, from Google's reason: Request indexing in Search Console, or fix what the reason names"},
    {"id": "read_change", "group": "Google's index", "title": "Google has read our latest change",
     "how": "For a product we changed (a push from Houston, or a change entered by hand, whole-site entries "
            "included), Google's last visit is after the change. Red: Google hasn't read the page since. A page "
            "with no recorded change is never red here.",
     "why": "A new name, description or design shows in Google only after Google reads the page again, and Did "
            "our changes work starts its clock at that visit.",
     "fixer": "Stefan: Request indexing in Search Console for the pages that matter, or wait for Google"},
    {"id": "fetch", "group": "Google's index", "title": "Indexed pages read without errors",
     "how": "For a page in the index, Google could read it on its last visit (page fetch: Successful).",
     "why": "When Google can't re-read an indexed page, it keeps judging the old copy, or drops the page.",
     "fixer": "Blugento for server errors; Stefan for a disabled or moved product"},
    {"id": "canonical_missing", "group": "Canonical", "title": "Canonical declared",
     "how": "The page names its own canonical address.",
     "why": "Without one, Google guesses which address of the page to show.",
     "fixer": "Blugento (the product-page canonical, added 25 Sep 2026)"},
    {"id": "canonical_other", "group": "Canonical", "title": "Google's canonical is ours",
     "how": "The canonical Google chose is the one the page declares.",
     "why": "When Google picks another address, that one ranks and gets the impressions, not this page.",
     "fixer": "Stefan: see which address Google chose; usually a duplicate product or an old URL"},
    {"id": "rich_none", "group": "Rich results", "title": "Rich results found",
     "how": "Google found at least one rich result on the page (product snippets, merchant listings, breadcrumbs).",
     "why": "Product pages with product data can show price, stock and stars in search.",
     "fixer": "Blugento (the template emits the Product schema)"},
]

# Rich-result fields Google reports as missing: plain name, why it matters, who fixes it.
FIELDS = {
    "review": ("reviews", "Stars and reviews in the result need reviews on the page.",
               "Customers' reviews on the product page; Blugento if reviews exist but aren't in the schema"),
    "aggregateRating": ("star rating", "The star rating in the result is built from it.",
                        "Customers' reviews on the product page; Blugento if reviews exist but aren't in the schema"),
    "hasMerchantReturnPolicy": ("return policy", "Merchant listings can show the return terms.",
                                "Blugento (the template's Product schema)"),
    "shippingDetails": ("shipping details", "Merchant listings can show the delivery cost and time.",
                        "Blugento (the template's Product schema)"),
    "validFrom": ("validFrom date", "Google asks for the date an offer or price starts.",
                  "Blugento (the template's Product schema)"),
    "priceValidUntil": ("priceValidUntil date", "Google asks for the date a price ends.",
                        "Blugento (the template's Product schema)"),
    "brand": ("brand", "The brand is part of the product data Google shows.", "Stefan: the product's brand field"),
    "gtin": ("barcode (GTIN)", "Google matches products by barcode.", "Stefan: the product's EAN"),
    "image": ("image", "The result's picture.", "Stefan: the product's images"),
    "description": ("description", "Part of the product data Google reads.", "Stefan: the product's description"),
}
_QUOTED = re.compile(r"[\"“”„«»']([A-Za-z][A-Za-z0-9_.]*)[\"“”„«»']")
_MISSING = ("missing", "lipse")          # Google's English and Romanian wording


def _category(message):
    """(key, title, field) for one of Google's rich-result messages."""
    m = _QUOTED.search(message or "")
    field = m.group(1) if m else ""
    if field and any(w in (message or "").lower() for w in _MISSING):
        name = FIELDS.get(field, (field,))[0]
        return f"missing:{field}", f"Missing {name} ({field})" if name != field else f"Missing {field}", field
    return f"issue:{message}", message or "Rich result issue", field


def _latest_rows(prop):
    """{url: (newest row of any kind, newest row Google answered)} for the property."""
    with closing(ui.connect()) as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(url_inspections)")]
        rows = [dict(zip(cols, r)) for r in c.execute(
            "SELECT * FROM url_inspections WHERE property = ? ORDER BY inspected_at", (prop,))]
    newest, answered = {}, {}
    for r in rows:
        newest[r["url"]] = r
        if not r["error"]:
            answered[r["url"]] = r
    return newest, answered


def latest_changes():
    """{trimmed SKU: (when, what)}: each product's latest recorded change. A push counts from its push time, a
    change by hand from the end of its day; a whole-site entry counts for every product."""
    import hand_changes
    out = {}

    def keep(sku, when, what):
        if sku not in out or when > out[sku][0]:
            out[sku] = (when, what)

    with closing(hand_changes.connect()) as c:
        marks = ",".join("?" * len(hand_changes.PRODUCT_KINDS))
        if c.execute("SELECT 1 FROM sqlite_master WHERE name = 'change_log'").fetchone():
            for sku, at, field in c.execute(
                    f"SELECT TRIM(target), MAX(pushed_at), field FROM change_log WHERE kind IN ({marks}) AND status "
                    f"IN ('Done', 'Check') GROUP BY TRIM(target)", hand_changes.PRODUCT_KINDS):
                if at:
                    keep(sku, datetime.datetime.fromisoformat(at[:19]), f"Houston push ({field or 'product'})")
        for sku, day, types in c.execute(
                "SELECT TRIM(p.sku), h.day, h.types FROM hand_changes h JOIN hand_change_products p "
                "ON p.change_id = h.id"):
            keep(sku, datetime.datetime.fromisoformat(f"{day} 23:59:59"), f"by hand ({types})")
        site = c.execute("SELECT day, types FROM hand_changes WHERE scope = 'site' ORDER BY day DESC LIMIT 1").fetchone()
    if site:
        when = datetime.datetime.fromisoformat(f"{site[0]} 23:59:59")
        for sku, _ in ui.product_pages():
            keep(sku.strip(), when, f"whole site ({site[1]})")
    return out


def _day(dt):
    return f"{dt.day} {dt:%b %Y}"


def checklist(prop):
    """(checks, issues). checks: STATIC plus one 'Rich results' check per field Google reports; issues:
    [(check id, SKU, product, what's wrong)]."""
    pages = ui.product_pages()
    with closing(core.connect()) as c:
        names = dict(c.execute("SELECT sku, name FROM products"))
    newest, answered = _latest_rows(prop)
    changes = latest_changes()
    cut = (datetime.datetime.now() - datetime.timedelta(days=ui.EVERY_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    found, rich = [], {}
    for sku, url in pages:
        name = names.get(sku, "") or ""
        s = sku.strip()
        n = newest.get(url)
        if not n:
            found.append(("stale", s, name, "Never inspected."))
        elif n["inspected_at"] < cut:
            found.append(("stale", s, name, f"Last inspected {n['inspected_at'][:10]}."))
        if n and n["error"]:
            found.append(("refused", s, name, n["error"][:200]))
        a = answered.get(url)
        if not a:
            continue
        visit = ui.crawl_local(a["last_crawl"])
        indexed = a["verdict"] == "PASS"
        if not indexed:
            found.append(("indexed", s, name, a["coverage_state"] or f"Verdict: {a['verdict'] or 'none'}"))
        if indexed and a["page_fetch_state"] and a["page_fetch_state"] != "SUCCESSFUL":
            found.append(("fetch", s, name, a["page_fetch_state"].replace("_", " ").capitalize()))
        change = changes.get(s)
        if visit and change and visit < change[0]:
            found.append(("read_change", s, name, f"Changed {_day(change[0])}, {change[1]}; Google's last visit "
                                                  f"{_day(visit)}."))
        if not indexed:
            continue                                       # canonical and rich results: indexed pages only
        if not a["user_canonical"]:
            found.append(("canonical_missing", s, name, "The page declares no canonical."))
        elif a["google_canonical"] and a["google_canonical"].rstrip("/") != a["user_canonical"].rstrip("/"):
            found.append(("canonical_other", s, name, f"Google chose {a['google_canonical']}"))
        try:
            items = json.loads(a["rich_items"] or "[]")
        except ValueError:
            items = []
        if not items:
            found.append(("rich_none", s, name, "No rich result found on the page."))
        per_page = {}
        for i in items:
            for it in i.get("items", []):
                for x in it.get("issues", []):
                    key, title, field = _category(x.get("message", ""))
                    severity = (x.get("severity") or "").upper()
                    cat = rich.setdefault(key, {"title": title, "field": field, "error": False, "types": set()})
                    cat["error"] = cat["error"] or severity == "ERROR"
                    cat["types"].add(i.get("type", ""))
                    per_page.setdefault(key, set()).add(i.get("type", ""))
        for key, types in per_page.items():
            found.append((f"rich:{key}", s, name, "Reported in: " + ", ".join(sorted(t for t in types if t))))
    checks = list(STATIC)
    for key, cat in sorted(rich.items(), key=lambda kv: (not kv[1]["error"], kv[1]["title"].lower())):
        name, why, fixer = FIELDS.get(cat["field"], (cat["field"], "Google reports it on the page's rich results.",
                                                     "Blugento (the template's Product schema)"))
        kind = "an error: the result can't show" if cat["error"] else "a warning: the result still shows"
        checks.append({"id": f"rich:{key}", "group": "Rich results",
                       "title": f"{cat['title']} · {'error' if cat['error'] else 'warning'}",
                       "how": f"Google reports {kind}, in " + ", ".join(sorted(t for t in cat["types"] if t)) + ".",
                       "why": why, "fixer": fixer})
    return checks, found


def counts(checks, found):
    tally = {k["id"]: 0 for k in checks}
    for cid, *_ in found:
        tally[cid] = tally.get(cid, 0) + 1
    return tally
