"""Product Analysis, Phase D: the Comparisons tab of each product's page.

Check Google (item 15): Google's page 1 for the product's searches, on a phone and on a computer, side by side, from
DataForSEO (serp_check.py). The searches start as the product's main searches (the same ones as The chain tab) and
can be changed before checking. Each check is kept with its date, so a later check shows what moved.
Each search opens with what the check found, in sentences (4 Nov 2026); the page-1 tables are folded under them.
Read a page (item 14, page_reader.py): any page from the newest check, or any address, read live next to ours, with
nothing stored. Shopping (Merchant Center, item 13) was built and removed on 4 Nov 2026 (Stefan: no product-level
information in it).
"""
import urllib.parse

import pandas as pd
import streamlit as st

import analysis
import core
import page_reader
import product_blocks as pb
import serp_check as sc

TYPE_LABELS = {
    "organic": "Plain result", "paid": "Ad", "shopping": "Shopping ads", "popular_products": "Popular products",
    "ai_overview": "AI Overview", "people_also_ask": "People also ask", "related_searches": "Related searches",
    "people_also_search": "People also search", "images": "Images", "video": "Videos", "short_videos": "Short videos",
    "local_pack": "Places on a map", "map": "Map", "knowledge_graph": "Knowledge panel",
    "featured_snippet": "Featured snippet", "answer_box": "Answer box", "top_stories": "Top stories",
    "discussions_and_forums": "Forums", "perspectives": "Perspectives", "refine_products": "Refine products",
    "product_considerations": "Product considerations", "find_results_on": "Find results on",
    "compare_sites": "Compare sites", "commercial_units": "Product listings", "recipes": "Recipes",
    "carousel": "Carousel", "multi_carousel": "Carousel", "questions_and_answers": "Questions and answers",
    "third_party_reviews": "Reviews", "google_reviews": "Google reviews", "scholarly_articles": "Scholarly articles"}
BOXES = {"popular_products", "shopping", "commercial_units", "refine_products", "product_considerations"}


def _label(t):
    return TYPE_LABELS.get(t) or (t or "element").replace("_", " ").capitalize()


def _nth(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _when(stamp):
    return f"{stamp[8:10].lstrip('0')} {pd.Timestamp(stamp[:10]):%b %Y}, {stamp[11:16]}" if stamp else ""


@st.cache_data(show_spinner=False, ttl=900, max_entries=32)
def _mains(prop, sku, end):
    return pb.main_searches(prop, sku, pb.WEEKS_FROM, end)


# --- what the cells say ------------------------------------------------------------------------------------------
def _ai_text(chk):
    if not chk:
        return ""
    if not chk["ai_overview"]:
        return "No"
    return "Yes, cites us" if chk["ai_cites_us"] else "Yes, doesn't cite us"


def _site(r):
    return (r.get("site") or r.get("domain") or "").removeprefix("www.")


def findings(chk, rows):
    """What one check found, as sentences: where we are, who is above us, who shows stars, whom the AI Overview
    cites, and the place Search Console would count."""
    if not chk:
        return ["No answer stored for this device."]
    out = []
    place = chk["our_place"]
    inside = [r for r in rows if r["mentions_us"] and not r["ours"] and r["type"] != "organic"]
    if chk["our_rank"]:
        s = (f"Our page is the **{_nth(place)}** thing on the page, the {_nth(chk['our_rank'])} plain result"
             + (f", about {chk['our_y'] / chk['screen_height']:.1f} screens down" if chk["our_y"] is not None
                and chk["screen_height"] else ""))
    else:
        s = "Our page **isn't on page 1** as a plain result"
    if inside:
        s += "; " + "; ".join(dict.fromkeys(f"Google's {_label(r['type']).lower()} links to us "
                                            f"({_nth(r['rank_absolute'] or r['n'])} thing on the page)" for r in inside))
    out.append(s + ".")
    left = [r for r in rows if r["side"] != "right"]
    organic = [r for r in left if r["type"] == "organic" and not r["ours"]
               and (place is None or (r["rank_absolute"] or 0) < place)]
    if organic:
        counts = {}
        for r in organic:
            counts[_site(r)] = counts.get(_site(r), 0) + 1
        sites = ", ".join(f"{k} ×{n}" if n > 1 else k for k, n in counts.items())
        out.append((f"{len(organic)} plain result{'s' if len(organic) > 1 else ''} above ours, from "
                    if chk["our_rank"] else f"Page 1 has {len(organic)} plain results, from ")
                   + f"{len(counts)} site{'s' if len(counts) > 1 else ''}: {sites}.")
    elif chk["our_rank"]:
        out.append("No plain result above ours.")
    boxes = [t for t, _ in sc.above_us(rows, place) if t not in ("organic", "paid")]
    ads = sum(n for t, n in sc.above_us(rows, place) if t == "paid")
    if boxes or ads:
        out.append(("Also above ours: " if chk["our_rank"] else "Also on page 1: ")
                   + ", ".join(list(dict.fromkeys(_label(t) for t in boxes))
                               + ([f"{ads} ad{'s' if ads > 1 else ''}"] if ads else [])) + ".")
    starred = [r for r in organic if r.get("rating")]
    ours_row = next((r for r in rows if r["ours"] and r["type"] == "organic"), None)
    if starred:
        out.append("Stars in Google: " + ", ".join(
            f"{_site(r)} {r['rating']:.1f}" + (f" from {int(r['votes'])} reviews" if r.get("votes") else "")
            for r in starred) + ("; ours shows none" if ours_row and not ours_row.get("rating") else "")
            + (f"; ours shows {ours_row['rating']:.1f}" if ours_row and ours_row.get("rating") else "") + ".")
    elif organic:
        out.append("None of them shows stars" + (f"; ours shows {ours_row['rating']:.1f}" if ours_row
                                                   and ours_row.get("rating") else "") + ".")
    if chk["ai_overview"]:
        ai = next((r for r in rows if r["type"] == "ai_overview"), None)
        cited = [x.strip().removeprefix("www.") for x in (ai.get("inside_sites") or "").split(",") if x.strip()] if ai else []
        s = "Google shows an AI Overview; it " + ("cites us" if chk["ai_cites_us"] else "doesn't cite us")
        if cited:
            s += (f", and cites {len(cited)} site{'s' if len(cited) != 1 else ''}: {', '.join(cited[:8])}"
                  + (f" and {len(cited) - 8} more" if len(cited) > 8 else ""))
        out.append(s + ".")
    if chk.get("sc_position"):
        out.append(f"Counted the way Search Console counts, our topmost link is at position **{chk['sc_position']}**.")
    return out


def _page_table(rows):
    out = []
    for r in rows:
        site = r.get("site") or r["domain"]
        if r["type"] in BOXES or r["type"] == "ai_overview" or (not site and r["inside_sites"]):
            site = (f"{r['inside']} inside: " if r["inside"] else "") + (r["inside_sites"] or "")
        out.append({"#": r["n"], "What": _label(r["type"]) + (" (beside the results)" if r["side"] == "right" else ""),
                    "Site": site, "Title": r["title"], "Snippet": r["description"], "Price": r["price"],
                    "Us": "● ours" if r["ours"] else ("we're in it" if r["mentions_us"] else "")})
    return pd.DataFrame(out, columns=["#", "What", "Site", "Title", "Snippet", "Price", "Us"])


def _device_column(col, device, chk):
    with col:
        st.markdown(f"**{sc.DEVICE_LABEL[device]}**")
        if not chk:
            st.caption("No answer stored for this device: see the check's errors above.")
            return
        rows = sc.items(chk["check_id"])
        st.markdown("\n".join(f"- {s}" for s in findings(chk, rows)))
        with st.expander("Page 1 in full"):
            st.dataframe(_page_table(rows), hide_index=True, height=min(38 + 35 * max(len(rows), 1), 560),
                         column_config={"#": st.column_config.NumberColumn(width="small"),
                                        "Title": st.column_config.TextColumn(width="medium"),
                                        "Snippet": st.column_config.TextColumn(width="large")})
        st.caption(f"Checked {_when(chk['checked_at'])}"
                   + (f", cost ${chk['cost']:.4f}" if chk["cost"] is not None else "")
                   + (f". [The same search in Google]({chk['check_url']})" if chk["check_url"] else "") + ".")


# --- the block ------------------------------------------------------------------------------------------------------
def _balance_line():
    b = sc.last_balance()
    left, right = st.columns([4, 1])
    with right:
        if not core.READ_ONLY and st.button("Read balance", key="cg_balance", help="Free: no search is made."):
            try:
                sc.balance()
                b = sc.last_balance()
            except sc.CheckError as e:
                st.error(str(e))
    with left:
        if b and b.get("balance") is not None:
            st.caption(f"DataForSEO balance: **${b['balance']:.3f}**, read {_when(b['at'])}.")
        else:
            st.caption("DataForSEO balance not read yet.")


def _run_box(sku, mains):
    default = "\n".join(q for q, _ in mains)
    st.markdown("**Searches to check, one per line**")
    text = st.text_area("Searches to check", value=default, key=f"cg_q_{sku}", height=110,
                        label_visibility="collapsed")
    st.caption("They start as the main searches of The chain tab: this page's top 3 Google searches since 14 Sep, "
               "those made of the product's own words first. Change them or add others, up to "
               f"{sc.MAX_SEARCHES}." if mains else
               "No Google search showed this page since 14 Sep, so there's nothing to start from: type the searches "
               f"to check, up to {sc.MAX_SEARCHES}.")
    pixels = st.checkbox("Also measure where each result sits on the screen (+$0.002 a search)",
                         key=f"cg_px_{sku}")
    queries = sc.clean_queries(text)
    least, most = sc.cost_range(len(queries), pixels)
    n = len(queries) * len(sc.DEVICES)
    if queries:
        st.caption(f"This check: {len(queries)} search{'es' if len(queries) != 1 else ''} × phone and computer = "
                   f"{n} searches, ${least:.3f} to ${most:.3f}. The AI Overview part ($0.002 a search) is refunded "
                   "where Google shows none.")
    ok, why = sc.ready()
    if not ok:
        st.warning(why)
    pressed = st.button("Check Google", type="primary", key=f"cg_go_{sku}",
                        disabled=core.READ_ONLY or not ok or not queries)
    if not pressed:
        return
    bar = st.progress(0.0, text="Asking Google")
    try:
        res = sc.check(sku, queries, pixels=pixels, progress=lambda f, t: bar.progress(min(max(f, 0.0), 1.0), text=t))
    except sc.CheckError as e:
        bar.empty()
        st.error(str(e))
        return
    bar.empty()
    msg = f"Checked {res['checked']} of {n} searches, ${res['cost']:.4f}."
    if res["stopped"]:
        st.warning(msg + " Stopped early: " + res["stopped"])
    elif res["errors"]:
        st.warning(msg + f" {res['errors']} failed: see below.")
    else:
        st.success(msg)


def _earlier(sku, newest_run):
    old = [h for h in sc.history(sku) if h["run_id"] != newest_run]
    if not old:
        return
    with st.expander(f"Earlier checks ({len(old)})"):
        st.dataframe(pd.DataFrame([{
            "Checked": _when(h["checked_at"]), "Search": h["query"], "Device": sc.DEVICE_LABEL.get(h["device"], ""),
            "Our result": (f"{_nth(h['our_rank'])} plain, {_nth(h['our_place'])} on the page" if h["our_rank"] else
                           "Not on page 1") if not h["error"] else "",
            "AI Overview": _ai_text(h) if not h["error"] else "", "Cost $": h["cost"], "Error": h["error"] or ""}
            for h in old]), hide_index=True, column_config={"Cost $": st.column_config.NumberColumn(format="%.4f")})


def check_google(sku, rec, r):
    st.markdown("#### Check Google: page 1 on a phone and on a computer, in Romania")
    prop = analysis.default_property()
    end = analysis.latest_day(prop) if prop else None
    mains = _mains(prop, sku, end) if prop and end else []
    _run_box(sku, mains)
    _balance_line()
    failed = sc.failed_in_newest_run(sku)
    if failed:
        st.error("Some searches of the newest check failed: " + "; ".join(
            f"{sc.DEVICE_LABEL.get(f['device'], '')} „{f['query']}”: {f['error']}" for f in failed[:4]))
    newest = sc.latest(sku)
    if not newest:
        st.info("Not checked yet. Press Check Google: Houston asks Google on a phone and on a computer, and keeps "
                "the answer with its date.")
        return
    hist = sc.history(sku)
    st.markdown(f"#### Newest check, {_when(hist[0]['checked_at'])}")
    for q, per in newest:
        st.markdown(f"##### „{q}”")
        cols = st.columns(2)
        for col, (device, _) in zip(cols, sc.DEVICES):
            _device_column(col, device, per[device])
    _earlier(sku, hist[0]["run_id"])
    st.caption("DataForSEO's live Google search: location Romania, language Romanian, page 1; the phone is Android "
               "and the computer Windows. Results aren't personalised, so your own browser can show something else. "
               "Plain result: Google's ordinary results, 1 = the first. Thing on the page: its place among "
               "everything Google shows, ads and boxes included. Above our plain result: what comes before it in "
               "the results column; on a computer, panels beside the results don't count. Like Search Console: "
               "the topmost element with a link to us, counted as Search Console counts position (ads left out, "
               "and every link inside a knowledge panel or a box takes the box's place); Search Console then "
               "averages this over every search that showed us, so one check won't equal its figure. Site: when "
               "Google sent a result as a google.com link, the site is read from the result's other fields. "
               "Each check is kept with its date.")


# --- Read a page (item 14): theirs next to ours, read live, nothing stored ---------------------------------------
def _host(url):
    return urllib.parse.urlsplit(url).netloc.removeprefix("www.")


def _candidates(sku):
    """Plain results of the newest check, other sites only: [(url, label)], best place first."""
    best = {}
    for q, per in sc.latest(sku):
        for device, _ in sc.DEVICES:
            chk = per[device]
            if not chk:
                continue
            for r in sc.items(chk["check_id"]):
                if r["type"] != "organic" or r["ours"] or not r.get("url") or "google." in _host(r["url"]):
                    continue
                key = (r["rank_absolute"] or 99, sc.DEVICE_LABEL[device])
                if r["url"] not in best or key < best[r["url"]][0]:
                    best[r["url"]] = (key, f"{_site(r)}: {(r['title'] or '')[:70]} ({sc.DEVICE_LABEL[device].lower()}, "
                                           f"{_nth(r['rank_absolute'] or r['n'])} on the page for „{q}”)")
    return [(u, lab) for u, (_, lab) in sorted(best.items(), key=lambda kv: kv[1][0])]


def _yes(v, none="none"):
    return v if v else none


def _facts(page):
    """One column of the side-by-side table."""
    if page.get("error"):
        return {"Read": "couldn't read: " + page["error"]}
    sd, prod = page["structured"], page["structured"].get("product") or {}
    canon = ("points to itself" if page["canonical_is_self"] else
             f"points elsewhere: {page['canonical']}" if page["canonical"] else "none")
    rating = (f"{page['rating']:.1f}" + (f" from {int(page['rating_count'])} reviews" if page.get("rating_count") else "")
              if page.get("rating") is not None else "none")
    faq_src = " (in structured data)" if sd.get("faq") else ""
    out = {
        "Read": f"{page['read_at']}, {page.get('source', '')}" + (f", {page['kb']} kB" if page.get("kb") else ""),
        "Title": f"{page['title']} ({len(page['title'])} characters)" if page["title"] else "none",
        "Meta description": (f"{page['meta_description']} ({len(page['meta_description'])} characters)"
                             if page["meta_description"] else "none"),
        "H1": "; ".join(page["h1"]) if page["h1"] else "none",
        "Canonical": canon,
        "Meta robots": _yes(page["robots"], "not set"),
        "Structured data": ", ".join(sd["types"]) + (" (+ microdata)" if page["itemtypes"] else "") if sd["types"]
        else ("microdata only: " + ", ".join(t.rsplit("/", 1)[-1] for t in page["itemtypes"]) if page["itemtypes"]
              else "none"),
        "Rating in structured data": rating,
        "Reviews in structured data": str(prod.get("reviews", 0)) if prod else "no Product",
        "Price and availability in structured data": (
            (f"{prod['price']:g} {prod['currency']}".strip() if prod.get("price") is not None else "no price")
            + (f", {prod['availability']}" if prod.get("availability") else "")) if prod else "no Product",
        "Product images in structured data": str(prod.get("images", 0)) if prod else "no Product",
        "Description": f"{page['description_words']:,} words" if page["description_words"] else "no description block found",
        "Questions and answers": f"{len(page['faq'])}{faq_src}" if page["faq"] else "none",
    }
    for name, _ in page_reader.SECTIONS:
        out[name] = {"heading": "as a heading", "in the text": "in the text"}.get(page["found"].get(name), "—")
    out["Headings outside menus and footer"] = str(len(page["headings"]))
    out["Words outside menus and footer"] = f"{page['words']:,}"
    out["Breadcrumb"] = " › ".join(page["structured"].get("breadcrumb") or []) or "none in structured data"
    return out


def _read_all(urls):
    out = {}
    for u in urls:
        try:
            out[u] = page_reader.read(u)
        except page_reader.ReadError as e:
            out[u] = {"error": str(e), "url": u}
        except Exception as e:  # noqa: BLE001  (one bad page must not stop the others)
            out[u] = {"error": f"unexpected problem ({e})", "url": u}
    return out


def _details(name, page):
    with st.expander(f"{name}: the page section by section"):
        for sec in page["sections"]:
            if sec["heading"]:
                st.markdown(f"**{'#' * max(sec['level'], 1)} {sec['heading']}**")
            if sec["text"]:
                st.markdown(sec["text"][:1500] + ("…" if len(sec["text"]) > 1500 else ""))
    if page["description"]:
        with st.expander(f"{name}: the description ({page['description_words']:,} words)"):
            st.markdown(page["description"])
    if page["faq"]:
        with st.expander(f"{name}: questions and answers ({len(page['faq'])})"):
            for q, a in page["faq"]:
                st.markdown(f"**{q}**" + (f"  \n{a}" if a else ""))
    if page["structured"]["raw"]:
        with st.expander(f"{name}: structured data as the page sends it"):
            st.json(page["structured"]["raw"], expanded=False)


def reader(sku, rec):
    st.markdown("#### Read a page: theirs next to ours")
    key = f"rd_{sku}"
    cands = _candidates(sku)
    labels = dict(cands)
    picked = st.multiselect("Pages from the newest check", [u for u, _ in cands], key=f"{key}_pick",
                            format_func=lambda u: labels.get(u, u), max_selections=4,
                            placeholder="Choose up to 4" if cands else "Run Check Google first, or paste an address")
    typed = st.text_input("Or paste any address (a reseller's page for this product, say)", key=f"{key}_url",
                          placeholder="https://")
    ours = page_reader.our_url(rec)
    if st.button("Read the pages", type="primary", key=f"{key}_go", disabled=not (picked or typed.strip())):
        urls = list(dict.fromkeys([u for u in [ours] + picked + [typed.strip()] if u]))
        with st.spinner(f"Reading {len(urls)} page{'s' if len(urls) > 1 else ''}"):
            st.session_state[key] = {"ours": ours, "pages": _read_all(urls)}
    got = st.session_state.get(key)
    if not got:
        st.caption("Houston reads the chosen pages and ours live, each time you press the button; nothing is stored. "
                   "It checks each site's robots.txt first.")
        return
    pages = got["pages"]
    for u, page in list(pages.items()):
        if page.get("error"):
            st.warning(f"{_host(u)}: {page['error']}")
            with st.expander(f"Paste {_host(u)}'s page source instead"):
                st.caption("In Chrome: open the page, press Ctrl+U, then Ctrl+A and Ctrl+C, and paste here.")
                html = st.text_area("Page source", key=f"{key}_paste_{u}", height=120, label_visibility="collapsed")
                if st.button("Read the pasted source", key=f"{key}_pgo_{u}", disabled=not html.strip()):
                    page = page_reader.parse(html, u)
                    page.update(source="pasted from the browser", requested=u)
                    pages[u] = page
                    st.rerun()
    names = {u: ("Ours" if u == got["ours"] else _host(u)) for u in pages}
    table = pd.DataFrame({names[u]: _facts(p) for u, p in pages.items()}).fillna("")
    st.table(table)
    for u, page in pages.items():
        if not page.get("error"):
            _details(names[u], page)
    st.caption("Read live just now, not stored: press the button again to read the pages again. Description: the "
               "text inside the page's description block, found by its name in the page's code, so a shop with "
               "an unusual layout can show none. Questions and answers: from FAQ structured data, else headings "
               "and bold lines ending in a question mark. \"As a heading\" means a heading on the page says it "
               "(Ingrediente, Mod de utilizare, Păstrare, Valori nutriționale, Alergeni, Beneficii); \"in the "
               "text\" means the words appear only in the text. Menus, header, footer and cookie bars are left out "
               "of the words and headings.")


def comparisons(sku, rec, r):
    """The Comparisons tab: Check Google, then Read a page."""
    check_google(sku, rec, r)
    reader(sku, rec)
