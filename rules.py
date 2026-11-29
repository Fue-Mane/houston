"""The rules a product's name and meta fields must follow: the naming and meta rules agreed in the 27 and 30 Sep 2026
session logs, the claim rules of work-plan item 5.1, and the checks of Houston's content audit (missing fields,
duplicates, invisible characters). Plant-drink names follow the 7 Oct 2026 names (decided 30 Oct): no "vegetală"
rule. Read-only; check(sku) returns one row per rule.

Status: "Breaks" (the rule is broken), "Check" (Houston can't tell from the data, a person should look), "OK".
"""
import html
import re
import unicodedata
from contextlib import closing

import core

BREAKS, CHECK, OK = "Breaks", "Check", "OK"
ISOLA_END = "Importator unic Isola Bio."
OTHER_END = "Livrare gratuită peste 250 lei."
# words that need their diacritics (written without them in older names); only unambiguous ones
NEEDS_DIACRITICS = {"fara": "fără", "bautura": "băutură", "bauturi": "băuturi", "zahar": "zahăr", "ovaz": "ovăz",
                    "faina": "făină", "otet": "oțet", "smantana": "smântână", "frisca": "frișcă", "adaugat": "adăugat",
                    "naut": "năut", "hrisca": "hrișcă", "seminte": "semințe", "rosii": "roșii", "pura": "pură"}
WEIGHT = re.compile(r"(\d+(?:[.,]\d+)?)\s?(kg|g|gr|ml|l|L|cl)\b\.?", re.I)
WEIGHT_LAST = re.compile(r"\d+(?:[.,]\d+)?(?:\s?x\s?\d+(?:[.,]\d+)?)? (?:kg|g|ml|L)$")
PLANT = ("cocos", "soia", "ovaz", "orez", "migdale", "alune", "spelta", "mei", "vegetal", "vegan", "caju")
BANNED = [("cel mai", "a superlative"), ("cea mai", "a superlative"), ("beneficii", "health wording"),
          ("indice glicemic", "a health claim not authorised in the EU"), ("pentru dieta", "diet wording"),
          ("slabi", "weight-loss wording"), ("usoar", "a regulated 'light' claim"), ("pret ", "price wording"),
          ("ieftin", "price wording")]


def fold(text):
    s = unicodedata.normalize("NFKD", str(text or "")).lower()
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def plain(text):
    """HTML to plain text."""
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def sugar_per_100(nutrition):
    """Sugars per 100 g or 100 ml from the nutrition text ('din care zaharuri: 4,2g'), or None if not found."""
    m = re.search(r"zaharuri[^0-9]{0,25}(\d+(?:[.,]\d+)?)", fold(plain(nutrition)))
    return float(m.group(1).replace(",", ".")) if m else None


def _values(sku):
    with closing(core.connect()) as c:
        row = c.execute("SELECT name, meta_title, meta_description FROM products WHERE sku = ?", (sku,)).fetchone()
        vals = dict(c.execute("SELECT code, value FROM product_values WHERE sku = ?", (sku,)).fetchall())
        names = {}
        descs = {}
        for s, n, d in c.execute("SELECT sku, name, meta_description FROM products"):
            if s == sku:
                continue
            if (n or "").strip():
                names.setdefault(n.strip().lower(), s)
            if (d or "").strip():
                descs.setdefault(d.strip().lower(), s)
    name, title, desc = row or ("", "", "")
    return {"name": name or "", "meta_title": title or "", "meta_description": desc or "",
            "description": vals.get("description", "") or "", "short_description": vals.get("short_description", "") or "",
            "brand": vals.get("c2c_length", "") or "", "nutrition": vals.get("c2c_nutritional_values", "") or "",
            "allergens": vals.get("c2c_poveste", "") or "", "other_names": names, "other_descs": descs}


def check(sku, rec=None):
    """One row per rule: {'status', 'rule', 'detail', 'source'}. rec: the catalogue record, when the page has it
    (its name and meta fields win over the database copy, so a change waiting in Review isn't judged yet)."""
    v = _values(sku)
    for k in ("name", "meta_title", "meta_description"):
        if rec is not None and k in rec:
            v[k] = rec.get(k) or ""
    name, title, desc = v["name"].strip(), v["meta_title"].strip(), v["meta_description"].strip()
    fname, ftitle, fdesc = fold(name), fold(title), fold(desc)
    out = []

    def add(status, rule, detail, source):
        out.append({"status": status, "rule": rule, "detail": detail, "source": source})

    # names
    m = list(WEIGHT.finditer(name))
    if not m:
        add(CHECK, "Weight last, written „500 g”, „250 ml”, „1 L”", "No weight found in the name.", "Session log 27 Sep")
    elif WEIGHT_LAST.search(name):
        add(OK, "Weight last, written „500 g”, „250 ml”, „1 L”", f"Ends with „{m[-1].group(0)}”.", "Session log 27 Sep")
    else:
        add(BREAKS, "Weight last, written „500 g”, „250 ml”, „1 L”",
            f"The name has „{m[-1].group(0)}”: the weight must come last, with a space, and litres as „L”.",
            "Session log 27 Sep")
    cedilla = [ch for ch in name + title + desc if ch in "şţŞŢ"]
    missing = sorted({w for w in re.findall(r"[a-z]+", name.lower()) if w in NEEDS_DIACRITICS})
    if cedilla or missing:
        detail = []
        if cedilla:
            detail.append("cedilla letters (ş ţ) instead of comma-below (ș ț)")
        if missing:
            detail.append("without diacritics: " + ", ".join(f"„{w}” → „{NEEDS_DIACRITICS[w]}”" for w in missing))
        add(BREAKS, "Diacritics, with comma-below ș and ț", "; ".join(detail).capitalize() + ".", "Session log 27 Sep")
    else:
        add(OK, "Diacritics, with comma-below ș and ț", "", "Session log 27 Sep")
    spacing = []
    if "  " in name:
        spacing.append("a double space")
    if name.endswith("."):
        spacing.append("a full stop at the end")
    if v["name"] != v["name"].strip():
        spacing.append("a space at the start or end")
    add(BREAKS if spacing else OK, "No double spaces, no final full stop",
        ("The name has " + " and ".join(spacing) + ".") if spacing else "", "Session log 27 Sep")
    # plant products: legal names
    plant_drink = fname.startswith("bautura")
    plant = plant_drink or any(w in fname for w in PLANT)
    if plant_drink:
        where = [f for f, t in (("name", fname), ("meta title", ftitle), ("meta description", fdesc))
                 if re.search(r"\blapte\b", t)]
        add(BREAKS if where else OK, "No „lapte” on a plant drink",
            ("„lapte” is in the " + ", ".join(where) + ". Law 307/2022: fines of 20,000–50,000 lei.") if where else "",
            "Session log 27 Sep; Law 307/2022")
        claims = [w for w in ("fara lactoza", "vegan") if w in fname]
        add(BREAKS if claims else OK, "No „fără lactoză” or „vegan” on a plant drink",
            ("The name says " + ", ".join(f"„{w}”" for w in claims) + ": every plant drink is, so the claim "
             "misleads (Reg. 1169/2011 Art. 7(1)(c)).") if claims else "", "Session log 27 Sep")
    if plant:
        where = [f for f, t in (("name", fname), ("meta title", ftitle), ("meta description", fdesc))
                 if re.search(r"\b(smantana|frisca)\b", t)]
        add(BREAKS if where else OK, "No „smântână” or „frișcă” on a plant product",
            ("It is in the " + ", ".join(where) + ": those are dairy names.") if where else "", "Session log 30 Sep")
    # claims against the product's own data
    claim = re.search(r"fara zahar(?! adaugat)|0% zahar", " ".join((fname, ftitle, fdesc, fold(plain(v["short_description"])))))
    if claim:
        sugar = sugar_per_100(v["nutrition"])
        if sugar is None:
            add(CHECK, "„Fără zahăr” only at 0.5 g sugars per 100 g or less",
                "The product claims it, and the nutrition text gives no sugars figure.", "Work plan 5.1")
        else:
            add(BREAKS if sugar > 0.5 else OK, "„Fără zahăr” only at 0.5 g sugars per 100 g or less",
                f"Sugars: {sugar:g} g per 100 g/ml." + (" Use „fără zahăr adăugat” if no sugar is added, and say on "
                                                         "the page that the sugars are natural." if sugar > 0.5 else ""),
                "Work plan 5.1")
    if "fara gluten" in fname:
        al = fold(plain(v["allergens"]))
        conflict = re.search(r"contine gluten|urme de gluten|contine: gluten", al)
        add(BREAKS if conflict else OK, "„Fără gluten” never next to „contains gluten”",
            f"The allergens field says: „{plain(v['allergens'])[:120]}”." if conflict else "", "Work plan 5.1")
    # meta fields
    add(BREAKS if title else OK, "Meta title empty, so the name is the title",
        f"The meta title is filled: „{title[:90]}”." if title else "", "Session log 27 Sep")
    if not desc:
        add(BREAKS, "Meta description written", "Empty, so Google writes its own snippet.", "Content audit")
    else:
        add(BREAKS if len(desc) > 160 else OK, "Meta description of 160 characters or fewer",
            f"{len(desc)} characters.", "Session log 27 Sep")
        opening = desc.split("?")[0] if "?" in desc else ""
        add(OK if fdesc.startswith("cauti") and opening and len(opening) < 120 else BREAKS,
            "Meta description opens with „Cauți …?”",
            "" if fdesc.startswith("cauti") else f"It opens with „{desc[:40]}…”.", "Session log 27 Sep")
        isola = "isola" in fold(v["brand"]) or "isola bio" in fname
        end = ISOLA_END if isola else OTHER_END
        add(OK if desc.endswith(end) else BREAKS, f"Meta description ends with „{end}”",
            "" if desc.endswith(end) else f"It ends with „…{desc[-40:]}”.", "Session log 27 Sep")
        bad = [(w, why) for w, why in BANNED if w in fdesc + " "]
        add(BREAKS if bad else OK, "No superlatives, price, health or weight wording in the meta description",
            "; ".join(f"„{w.strip()}”: {why}" for w, why in bad) if bad else "", "Session log 30 Sep")
    # the content audit's checks
    dup = v["other_names"].get(name.lower())
    add(BREAKS if dup else OK, "Name not used by another product", f"Same name as SKU {dup.strip()}." if dup else "",
        "Content audit")
    if desc:
        dup = v["other_descs"].get(desc.lower())
        add(BREAKS if dup else OK, "Meta description not used by another product",
            f"Same meta description as SKU {dup.strip()}." if dup else "", "Content audit")
    hidden = [f for f, t in (("name", v["name"]), ("meta title", v["meta_title"]), ("meta description", v["meta_description"]))
              if core.invisible(t)]
    add(BREAKS if hidden else OK, "No invisible characters",
        ("Invisible characters in the " + ", ".join(hidden) + ".") if hidden else "", "Content audit")
    order = {BREAKS: 0, CHECK: 1, OK: 2}
    return sorted(out, key=lambda r: order[r["status"]])
