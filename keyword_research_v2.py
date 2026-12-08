"""Keyword Research v2 (Product Analysis > Keyword Research v2, 7 Dec 2026): the lean run of the keyword research,
four steps instead of the first page's twenty-six. The data behind the page and behind Claude's two v2 tools.
No Streamlit code here.

The first Keyword Research page (keyword_research.py, views_keywords.py) is not changed and keeps working.
v2 stores nothing of its own except one short note per step (kw_steps, codes S1 to S4, which the first page
ignores). Its tables are drawn from the same kw_rows the first page uses, so a type researched there shows here at
once, and Claude's tools (keyword_fetch, keyword_save, keyword_check_google) fill both pages.

The four steps, and the rows each one reads (the first page's step codes):
  1 Where we stand       A1 starting words; Search Console, read fresh by the page (no rows)
  2 What people search   A5 the search list and its labels, A3 the gap searches, A7 numbers checked again
  3 What Google shows    A8 one row per search looked at, A8R its first-page results, C2 reach, A6 questions
  4 The map              C7 the map, P4 each product's main search, CX searches left out

A step has no state to set: it is worked out from the rows (nothing yet / started / done), so a step can never say
"done" while it shows nothing.
"""
from contextlib import closing

import keyword_research as kw

STEPS = {   # number: (name, what it answers, in plain words)
    1: ("Where we stand", "The words we start from, and every search Google already shows us for."),
    2: ("What people search", "Every way people search for this type: how many do it in a month, and in which month most."),
    3: ("What Google shows", "Google's first page for the biggest searches: the kind of page that wins, who wins, and what people ask."),
    4: ("The map", "Which of our pages answers which search, in what order, and by when it must be live."),
}
CODES = {1: "S1", 2: "S2", 3: "S3", 4: "S4"}            # the note's place in kw_steps
REPLACES = {1: "A1, P1 and B1 to B5", 2: "A3, A5, A7 and P2", 3: "A2, A4, A6, A8, P3, C2 and C3",
            4: "P4, P5 and C4 to C8 (the score, C1, is not used)"}
PAID = {2: ("A3", "A5", "A6", "A7", "P2"), 3: ("A2", "A4", "P3")}     # whose DataForSEO costs count for which step
NOTE_MAX = 400
STATE_WORDS = {"": "Nothing yet", "started": "Started", "done": "Done"}
WANTS = {"Product page": "product", "Category page": "category", "Article": "blog post"}   # Google's kind -> ours
REVIEWED = ("Approved", "Not this page", "Not this search")
QR = kw.QUESTION            # „Question or recipe”: the label as stored, shared with the first page (which keeps it)
WHAT = ("Question", "Recipe")   # v2 shows one of these instead: data {'what'} on the row says which (7 Dec 2026)
EXTRAS = (("AI summary", "Google's AI summary"), ("product grid", "Product cards"), ("people also ask", "People also ask"),
          ("big sites in top results", "Big sites on the page"), ("same page as", "Same first page as"))
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]


def _step(step):
    try:
        n = int(str(step).strip().lstrip("Ss"))
    except ValueError:
        n = 0
    if n not in STEPS:
        raise kw.KwError("Keyword Research v2 has four steps: 1, 2, 3 or 4.")
    return n


# --- the one thing v2 stores: a short note per step ---------------------------------------------------------------------
def set_note(type_, step, note):
    kw.check_type(type_)
    n = _step(step)
    note = " ".join(str(note or "").split())
    if len(note) > NOTE_MAX:
        raise kw.KwError(f"The note has {len(note)} characters; a v2 note stays under {NOTE_MAX}. The user reads it on the "
                         "page: say what the step found in two or three plain sentences. Nothing was saved.")
    with closing(kw._writer()) as c, c:
        c.execute("INSERT OR REPLACE INTO kw_steps VALUES (?, ?, '', ?, ?)", (type_, CODES[n], note, kw.now()))
    return {"step": n, "name": STEPS[n][0], "note": note}


def notes(type_):
    """{step number: {'note', 'at'}}"""
    out = {n: {"note": "", "at": ""} for n in STEPS}
    back = {code: n for n, code in CODES.items()}
    for step, note, at in kw._read("SELECT step, note, updated_at FROM kw_steps WHERE type = ?", (type_,)):
        if step in back:
            out[back[step]] = {"note": note or "", "at": at or ""}
    return out


def costs(type_):
    """{step number: USD paid to DataForSEO for it}, from the stored answers."""
    out = {n: 0.0 for n in STEPS}
    for step, cost in kw._read("SELECT step, SUM(COALESCE(cost, 0)) FROM kw_fetches WHERE type = ? AND status_code = ? "
                               "GROUP BY step", (type_, kw.OK)):
        for n, old in PAID.items():
            if step in old:
                out[n] += float(cost or 0)
    return out


def started_types():
    return sorted({r[0] for r in kw._read("SELECT DISTINCT type FROM kw_rows")})


# --- small helpers -------------------------------------------------------------------------------------------------------
def _n(count, one, many=None):
    return f"{count:,} {one if count == 1 else (many or one + 's')}"


def whats(type_):
    """{folded search: ('Question' or 'Recipe', 'claude' or 'user')}: the split of „Question or recipe”."""
    out = {}
    for step in ("A3", "A5"):
        for r in kw.rows(type_, step):
            if r["data"].get("what") in WHAT:
                out[r["key"]] = (r["data"]["what"], "user" if r["data"].get("what_by") == "user" else "claude")
    return out


def shown(label, what):
    """The label v2 shows for a search: Question or Recipe where the stored label is „Question or recipe”."""
    return what if label == QR and what in WHAT else label


def search_labels(type_):
    """The labels a search can get on the v2 page: the first page's, with „Question or recipe” as two."""
    out = []
    for lab in kw.label_options(type_, "A5"):
        out += list(WHAT) if lab == QR else [lab]
    return out


def fit(label, kind):
    """Does the kind of page Google shows (A8's label) match the kind of page that owns the search?
    'fits', 'differs', 'either' (a mixed first page), 'none' (not a search for us), or '' when it can't be told."""
    if not label or not kind:
        return ""
    if label == "Mixed":
        return "either"
    if label == "Not ours":
        return "none"
    want = WANTS.get(label)
    if not want or kind not in WANTS.values():
        return ""
    return "fits" if want == kind else "differs"


def season(peak, ratio, today=None):
    """What the monthly numbers say about one search: {'month' (0-11 or None), 'ratio', 'seasonal', 'live_by' (text)}.
    Seasonal = the best month has at least kw.SEASONAL times an average month; then a change must be live
    kw.LEAD_WEEKS before that month starts."""
    peak = str(peak or "")
    month = int(peak[5:7]) - 1 if len(peak) >= 7 and peak[5:7].isdigit() and 1 <= int(peak[5:7]) <= 12 else None
    try:
        ratio = None if ratio in (None, "") or month is None else float(ratio)
    except (TypeError, ValueError):
        ratio = None
    out = {"month": month, "ratio": ratio, "seasonal": ratio is not None and ratio >= kw.SEASONAL, "live_by": ""}
    if ratio is not None and not out["seasonal"]:
        out["live_by"] = "any time"
    if out["seasonal"]:
        day, start, missed = kw.live_by(peak, today)
        if day:
            out["live_by"] = f"{day.day} {MONTHS[day.month - 1]} {day.year}, for {MONTH_NAMES[start.month - 1]} {start.year}"
        if missed:
            out["live_by"] += f" (too late for {MONTH_NAMES[missed.month - 1]} {missed.year})"
    return out


# --- step 3: Google's first pages ----------------------------------------------------------------------------------------
def google_rows(type_):
    """One row per search looked at on Google (A8), biggest first. Its first-page results come from a stored paid
    check (Check Google) when there is one, otherwise from the results copied by hand and saved as A8R rows."""
    a8 = {r["key"]: r for r in kw.rows(type_, "A8")}
    c2 = {r["key"]: r for r in kw.rows(type_, "C2")}
    copies = {}
    for r in kw.rows(type_, "A8R"):
        d = r["data"]
        if d.get("search"):
            copies.setdefault(kw.fold(d["search"]), []).append(r)
    out = []
    for t in kw.google_table(type_):
        key, d = t["key"], a8.get(t["key"], {"data": {}})["data"]
        results, paid = [], bool(t["results"])
        for x in t["results"]:
            results.append({"key": x["key"], "on": "phone" if x["device"] == "mobile" else "computer", "rank": x["rank"],
                            "site": x["site"], "title": x["title"], "label": x["label"], "label_by": x["label_by"]})
        if not paid:
            for r in copies.get(key, []):
                x = r["data"]
                place = x.get("place") if isinstance(x.get("place"), (int, float)) else None
                results.append({"key": r["key"], "on": "copy", "rank": place, "site": str(x.get("site") or ""),
                                "title": str(x.get("title") or ""), "label": r["label"], "label_by": r["label_by"]})
            results.sort(key=lambda x: (x["rank"] is None, x["rank"] or 0))
        reach = c2.get(key, {"data": {}, "label": "", "label_by": ""})
        places = [f"{name} {t[k]:g}" for name, k in (("phone", "phone"), ("computer", "computer")) if t.get(k) is not None]
        ours = ", ".join(places) or str(d.get("biomania.ro") or ("not on page 1" if paid else ""))
        out.append({"key": key, "search": t["search"], "volume": t["volume"], "label": t["label"], "label_by": t["label_by"],
                    "small_shops": str(d.get("small shops in top results") or reach["data"].get("small_shops") or ""),
                    "reach": reach["label"], "reach_by": reach["label_by"], "ours": ours,
                    "checked": str(d.get("checked") or "") or (t["checked"] or "")[:10],
                    "results": results, "paid": paid,
                    "extras": [[name, str(d[k])] for k, name in EXTRAS if d.get(k) not in (None, "", "none")]})
    return out


def who_wins(type_, google):
    """The websites that are on the most first pages looked at: [{'site', 'kind', 'searches', 'best', 'with'}]."""
    kinds = {r["key"]: r["label"] for r in kw.rows(type_, "A2")}
    sites = {}
    for g in google:
        for x in g["results"]:
            site = x["site"].lower().removeprefix("www.")
            if not site:
                continue
            s = sites.setdefault(site, {"searches": set(), "best": None, "with": {}})
            s["searches"].add(g["key"])
            if x["rank"] is not None and (s["best"] is None or x["rank"] < s["best"]):
                s["best"] = x["rank"]
            if x["label"]:
                s["with"][x["label"]] = s["with"].get(x["label"], 0) + 1
    out = [{"site": site, "kind": "Us" if "biomania.ro" in site else kinds.get(site, ""), "searches": len(s["searches"]),
            "best": s["best"], "with": max(s["with"], key=s["with"].get) if s["with"] else ""}
           for site, s in sites.items()]
    out.sort(key=lambda r: (-r["searches"], r["best"] if r["best"] is not None else 99, r["site"]))
    return out


def questions(type_):
    """What people ask (A6 rows): [{'key', 'question', 'topic', 'topic_by', 'volume', 'fit', 'source'}], most asked first.
    A row marked data {'what': 'Recipe'} is a recipe idea, not a question: it is left out (recipes have their own list)."""
    vols = kw.volumes(type_)
    out = []
    for r in kw.rows(type_, "A6"):
        d = r["data"]
        if d.get("what") == "Recipe":
            continue
        volume = d.get("volume") if isinstance(d.get("volume"), (int, float)) else vols.get(r["key"], {}).get("volume")
        out.append({"key": r["key"], "question": str(d.get("search") or r["key"]), "topic": r["label"], "topic_by": r["label_by"],
                    "volume": volume, "fit": str(d.get("fit") or ""), "source": str(d.get("source") or d.get("from") or "")})
    out.sort(key=lambda r: (-(r["volume"] or 0), r["question"]))
    return out


# --- step 4: the map -----------------------------------------------------------------------------------------------------
def _page_name(owner, names):
    if owner in names:
        return names[owner]
    if owner.upper().startswith("NEW:"):
        return owner[4:].strip()
    return kw.page_label(owner)[1] if owner else ""


def the_map(type_, today=None):
    """One row per main search and the page meant to show up for it: the map's rows (C7), then every product's main
    search (P4) that the map doesn't already hold. 'check' says when two pages have the same main search or one
    page has two (one main search per page, and no search on two pages)."""
    names = {p["sku"]: p["name"] for p in kw.products_of(type_)}
    vols = kw.volumes(type_)
    a8 = {r["key"]: r["label"] for r in kw.rows(type_, "A8")}
    reach = {r["key"]: r["label"] for r in kw.rows(type_, "C2")}
    asked = {}                                              # a question's searches a month, from the question list (A6)
    for r in kw.rows(type_, "A6"):
        v = r["data"].get("volume")
        v = v if isinstance(v, (int, float)) else vols.get(r["key"], {}).get("volume")
        asked[r["key"]] = v
        asked[kw.fold(r["data"].get("search") or r["key"])] = v

    def by_searches(questions):
        """[[question, searches a month or None]], most searched first; those without a number keep their order."""
        qs = [[str(q), asked.get(kw.fold(str(q)), vols.get(kw.fold(str(q)), {}).get("volume"))] for q in questions or []]
        return sorted(qs, key=lambda x: -(x[1] or 0))
    out, seen = [], set()
    c7 = kw.rows(type_, "C7")
    c7.sort(key=lambda r: (r["data"].get("order") if isinstance(r["data"].get("order"), (int, float)) else 1e9,
                           -(vols.get(r["key"], {}).get("volume") or 0)))
    for r in c7:
        d = r["data"]
        owner = str(d.get("owner") or "").strip()
        kind = str(d.get("kind") or ("product" if owner in names else "new page" if owner.upper().startswith("NEW:")
                                     else kw.page_label(owner)[0] if owner else "page"))
        out.append({"step": "C7", "key": r["key"], "search": d.get("search") or r["key"], "owner": owner, "kind": kind,
                    "page": _page_name(owner, names), "review": r["label"] or "To review", "review_by": r["label_by"],
                    "reach": reach.get(r["key"]) or str(d.get("reach") or ""), "peak": d.get("peak"),
                    "also": [str(s) for s in (d.get("also") or [])], "questions": by_searches(d.get("questions")),
                    "note": str(d.get("note") or "")})
        seen.add((kw.fold(out[-1]["search"]), owner))
    extra = []
    for r in kw.rows(type_, "P4"):
        d, sku = r["data"], r["key"]
        main = str(d.get("main") or "")
        if not main or r["label"] == "Not this search" or (kw.fold(main), sku) in seen:
            continue
        extra.append({"step": "P4", "key": sku, "search": main, "owner": sku, "kind": "product", "page": names.get(sku, sku),
                      "review": r["label"] or "To review", "review_by": r["label_by"], "reach": reach.get(kw.fold(main), ""),
                      "peak": None, "also": [str(s) for s in (d.get("also") or [])], "questions": [], "note": str(d.get("note") or "")})
    extra.sort(key=lambda a: -(vols.get(kw.fold(a["search"]), {}).get("volume") or 0))
    out += extra
    pages, searches = {}, {}
    for a in out:
        k = kw.fold(a["search"])
        pages.setdefault(a["owner"], set()).add(k)
        searches.setdefault(k, set()).add(a["owner"])
    for a in out:
        k = kw.fold(a["search"])
        v = vols.get(k, {})
        a["volume"] = v.get("volume")
        a["google"] = a8.get(k, "")
        a["fit"] = fit(a["google"], a["kind"])
        a["season"] = season(v.get("peak") or a.pop("peak", None), v.get("peak_ratio"), today)
        a.pop("peak", None)
        a["check"] = ("another page has this main search too" if len(searches[k]) > 1 else
                      "this page has more than one main search" if a["owner"] and len(pages[a["owner"]]) > 1 else "")
    return out


def left_out(type_):
    vols = kw.volumes(type_)
    return sorted(([r["data"].get("search") or r["key"], vols.get(r["key"], {}).get("volume"), str(r["data"].get("why") or "")]
                   for r in kw.rows(type_, "CX")), key=lambda r: -(r[1] or 0))


# --- where each step stands, worked out from the rows ---------------------------------------------------------------------
def states(type_, map_rows=None):
    """{step number: {'state' ('', 'started', 'done'), 'shows' (a few words on what is there)}}"""
    count = {step: (n, blank or 0) for step, n, blank in kw._read(
        "SELECT step, COUNT(*), SUM(CASE WHEN COALESCE(label, '') = '' THEN 1 ELSE 0 END) FROM kw_rows WHERE type = ? "
        "GROUP BY step", (type_,))}
    listed = kw._read(     # per search: its label (the search list's, else the gap's) and whether „Question or recipe” is split
        "SELECT COUNT(*), SUM(CASE WHEN lab = '' THEN 1 ELSE 0 END), SUM(CASE WHEN lab = ? AND what IS NULL THEN 1 ELSE 0 END) "
        "FROM (SELECT key, COALESCE(MAX(CASE WHEN step = 'A5' THEN NULLIF(label, '') END), MAX(COALESCE(label, ''))) AS lab, "
        "MAX(CASE WHEN json_extract(data, '$.what') IN ('Question', 'Recipe') THEN 1 END) AS what "
        "FROM kw_rows WHERE type = ? AND step IN ('A3', 'A5') GROUP BY key)", (QR, type_))
    total, unsorted, unsplit = (listed[0][0] or 0, listed[0][1] or 0, listed[0][2] or 0) if listed else (0, 0, 0)
    out = {}
    words = count.get("A1", (0, 0))[0]
    out[1] = {"state": "done" if words else "", "shows": _n(words, "starting word") if words else ""}
    out[2] = {"state": "" if not total else "started" if unsorted or unsplit else "done",
              "shows": (_n(total, "search", "searches") + (f", {unsorted:,} not sorted yet" if unsorted else "")
                        + (f", {unsplit:,} not split into question or recipe" if unsplit else "")) if total else ""}
    looked, open_ = count.get("A8", (0, 0))
    asked = count.get("A6", (0, 0))[0]
    out[3] = {"state": "" if not looked else "started" if open_ else "done",
              "shows": (_n(looked, "search", "searches") + " looked at on Google" + (f", {open_} without a verdict" if open_ else "")
                        + (f", {_n(asked, 'question')}" if asked else "")) if looked else ""}
    rows = the_map(type_) if map_rows is None else map_rows
    waiting = sum(1 for a in rows if a["review"] not in REVIEWED)
    out[4] = {"state": "" if not rows else "started" if waiting else "done",
              "shows": f"{len(rows) - waiting} of {_n(len(rows), 'row')} reviewed by you" if rows else ""}
    return out


# --- what Claude sees at the start of a type (the keyword_v2_status tool) ---------------------------------------------------
HOW = {
    1: "Starting words: keyword_save(type, 'A1', rows=[{data: {word, from}}]). The rule for which Search Console searches "
       "belong to the type: keyword_save(type, 'A1', match=...). The Search Console table is read fresh by the page: "
       "nothing to save for it.",
    2: "Fetch with keyword_fetch (go=False first, then the user's yes): step 'A5' with keyword_suggestions once per "
       "starting word and keywords_for_keywords once; the gap as one call, step 'A3' with page_intersection. Then label "
       "every search: keyword_save(type, 'A5', rows=[{data: {search}, label}]) or file=... for a long list. Labels: "
       "Buying / Question or recipe / Another shop or brand / Not this type. A search labelled 'Question or recipe' also "
       "gets data {what: 'Question'} or {what: 'Recipe'}: the page shows that instead of the label, and the step stays "
       "'started' until each one has it. Recipe = it names a dish or a way of cooking; Question = a fact or a how-to. "
       "Never change a row whose data has what_by 'user': the user set it on the page.",
    3: "Google's first page is copied free in Claude's browser (raw copy to data/google/). Per search looked at: "
       "keyword_save(type, 'A8', rows=[{data: {search, checked, 'small shops in top results', 'AI summary', "
       "'product grid', 'people also ask', 'same page as'}, label}]) with label = the kind of page that wins. Its "
       "results: 'A8R' rows {search, site, title, place, address, from}, label = what the result is. Reach: 'C2' rows "
       "{search, small_shops, note}, label Within reach / Possible / Hard. Questions: 'A6' rows {search (the question), "
       "volume, fit ('FAQ on the product page' or 'Blog post'), source}, label = the topic; the page lists them most "
       "searched first. A recipe idea is not a question: give its A6 row data {what: 'Recipe'} and it leaves the "
       "question list (the recipes list is drawn from step 2's searches marked Recipe). A paid phone-and-computer "
       "check instead of a copy: keyword_check_google.",
    4: "The map: keyword_save(type, 'C7', rows=[{data: {search, owner (a SKU, a page path, or 'NEW: ...'), kind (product "
       "/ category / blog post / new page), also: [...], questions: [...], note, order}, label: 'To review'}]). Each "
       "product's main search: 'P4' rows {sku, main, also, note}, label 'To review'. Searches left out: 'CX' rows "
       "{search, why}. The main search is proposed and discussed with the user first; the user approves each row on the "
       "page. A row's questions show most searched first, with the searches a month in brackets: the number is read "
       "from the A6 row with the same wording, so write each question exactly as its A6 row has it.",
}


def status(type_=""):
    """Without a type: the types that have anything, each with its four steps. With a type: every step's state, what
    it holds, its cost and note, and how each step's rows are saved."""
    if not type_:
        return {"types_started": {t: {f"{n} {STEPS[n][0]}": STATE_WORDS[s["state"]] for n, s in states(t).items()}
                                  for t in started_types()},
                "say": "Call keyword_v2_status with a type (a triage type, e.g. 'Năut') for its four steps."}
    kw.check_type(type_)
    st, nt, paid = states(type_), notes(type_), costs(type_)
    pattern, by = kw.rule(type_)
    try:
        bal = round(kw.balance(), 2)
    except kw.KwError as e:
        bal = str(e)
    return {
        "type": type_, "products": [f"{p['sku']}: {p['name']}" for p in kw.products_of(type_)],
        "rule_for_its_searches": {"pattern": pattern, "set_by": by},
        "steps": {str(n): {"name": name, "what": what, "state": STATE_WORDS[st[n]["state"]], "holds": st[n]["shows"],
                           "paid_usd": round(paid[n], 4), "note": nt[n]["note"], "how_to_fill": HOW[n]}
                  for n, (name, what) in STEPS.items()},
        "labels": {s: kw.label_options(type_, s) for s in ("A5", "A8", "A8R", "C2", "C7", "P4")},
        "labels_shown_for_a_search_on_the_page": search_labels(type_),
        "rules": [f"One step per chat turn; report it to the user in at most five short bullets, then save one note with "
                  f"keyword_v2_note (at most {NOTE_MAX} characters).",
                  "A step's state is worked out from its rows; there is nothing to mark as done.",
                  "How each step is done: playbooks/keyword-research-v2.md in the Product Page SEO project.",
                  "The first Keyword Research page and keyword_status stay as they are; the same rows show on both pages."],
        "balance_usd": bal,
    }
