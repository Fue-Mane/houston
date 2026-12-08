"""Phase 1 triage of the product catalogue (Product Page SEO project): the data behind Product Analysis > Overview's
Triage tab, the Product page's triage lines and Data health's Page flags. Read-only, from Houston's database.
views_triage.py draws it.

What it computes, for every live product, over one period (This year by default):
- Type: from the first words of the name (not the shop's category tree), e.g. „Paste”, „Băutură vegetală”, „Șampon”;
  the variant is what people add to the type when they search (ovăz, orez, grâu dur…). Rules agreed 30 Nov 2026.
  Happymais toys, steel bottles and the sesame grinder are left out.
- Demand: Search Console showings of the page per 30 days with figures (gsc_pages_c, anonymised searches included,
  the page matched on url_path). Two lines split it: Point 1 (low demand under; Q1 of all products by default) and
  Point 2 (high demand from; Q3 by default).
- Place: the page's average place in Google over the period, weighted by showings (the rank table's number).
  Page 1 = place up to the „page 1” setting (10).
- Sold: WinMENTOR units in the period's months, every channel (sales_units via health_products.wm_code; samples and
  donations left out; a pack carries its single's units). Sold online: the Website channel. „Sells” = units at or
  above the sells line (the median by default).
- Bucket, one of six: Dead (demand under Point 1, doesn't sell) · Dead, sells · Medium, not page 1 · Medium, page 1 ·
  High, not page 1 · High, page 1. On page 1, clicked = CTR at or above the CTR line (1%).
- Main search: the named search that showed the page most and names the type (gsc_queries_c; searches under 5
  showings per 12 weeks and AI Mode follow-ups, place ≤ 1.5 with neither type nor brand word, are noise).
- Page problems and technical problems: from the catalogue copy, the newest URL Inspection and rules.py.
The settings (period, the two points, the sells line, page 1, the CTR line) live in Houston's settings table under
'triage_settings'; a point left empty means „quartile of this period”.
"""
import datetime
import html
import json
import re
import unicodedata
from contextlib import closing

import pandas as pd

import core
import search_data as sd

try:
    import rules
except Exception:                                          # noqa: BLE001  (rules.py missing: no rule flags)
    rules = None

# --- settings --------------------------------------------------------------------------------------------------
PERIODS = ["This year", "Last 12 months", "Last 12 weeks", "Months…"]
BUCKETS = ["Dead", "Dead, sells", "Medium, not page 1", "Medium, page 1", "High, not page 1", "High, page 1"]
DEFAULTS = {"period": "This year", "from_month": "", "to_month": "", "p1": None, "p2": None, "sells": None,
            "page1": 10, "ctr": 1.0}
SETTING_KEY = "triage_settings"
TWELVE_WEEKS = 84
MIN_SEARCH = 5            # per 12 weeks: a named search counts from this many showings
AI_MODE_POS = 1.5
EXCLUDED = "EXCLUDED"


def load_settings():
    raw = core.setting(SETTING_KEY)
    out = dict(DEFAULTS)
    if raw:
        try:
            got = json.loads(raw)
            out.update({k: v for k, v in got.items() if k in out})
        except (ValueError, TypeError):
            pass
    for k in ("p1", "p2", "sells"):
        if out[k] in ("", "auto"):
            out[k] = None
    return out


def save_settings(settings):
    if core.READ_ONLY:
        return
    core.set_setting(SETTING_KEY, json.dumps(settings, ensure_ascii=False))


def settings_key(settings):
    """A stable text for caching."""
    return json.dumps(settings, sort_keys=True, ensure_ascii=False)


# --- the period ------------------------------------------------------------------------------------------------
def _month_add(d, n):
    y, m = d.year, d.month + n
    while m <= 0:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return datetime.date(y, m, 1)


def _month_end(d):
    return _month_add(d, 1) - datetime.timedelta(days=1)


def months_between(start, end):
    """['yyyy_MM', …] for every month touched by start..end."""
    out, d = [], datetime.date(start.year, start.month, 1)
    while d <= end:
        out.append(f"{d.year}_{d.month:02d}")
        d = _month_add(d, 1)
    return out


def month_label(month):
    d = datetime.date(int(month[:4]), int(month[5:7]), 1)
    return d.strftime("%b %Y")


def months_held():
    """Sales months Houston holds, oldest first."""
    with closing(core.connect()) as c:
        try:
            return [m for (m,) in c.execute("SELECT DISTINCT month FROM sales_units ORDER BY month")]
        except Exception as e:                            # noqa: BLE001  (channels not built yet)
            if not core.missing_table(e):
                raise
            return []


def newest_day(prop):
    with closing(core.connect()) as c:
        row = c.execute("SELECT MAX(date) FROM gsc_pages_c WHERE prop = ?", (sd._prop_id(c, prop),)).fetchone()
    return datetime.date.fromisoformat(row[0]) if row and row[0] else None


def period(prop, settings):
    """{'start', 'end' (dates), 'months' (sales months), 'days' (days with Search Console data), 'label', 'scale'}
    or None when Search Console holds nothing."""
    end = newest_day(prop)
    if not end:
        return None
    label = settings.get("period") or DEFAULTS["period"]
    if label == PERIODS[1]:
        start = _month_add(datetime.date(end.year, end.month, 1), -11)
    elif label == PERIODS[2]:
        start = end - datetime.timedelta(days=TWELVE_WEEKS - 1)
    elif label == PERIODS[3] and settings.get("from_month") and settings.get("to_month"):
        a, b = settings["from_month"], settings["to_month"]
        start = datetime.date(int(a[:4]), int(a[5:7]), 1)
        end = min(end, _month_end(datetime.date(int(b[:4]), int(b[5:7]), 1)))
        if start > end:
            start = datetime.date(end.year, end.month, 1)
    else:
        start = datetime.date(end.year, 1, 1)
    with closing(core.connect()) as c:
        days = c.execute("SELECT COUNT(DISTINCT date) FROM gsc_pages_c WHERE prop = ? AND date BETWEEN ? AND ?",
                         (sd._prop_id(c, prop), start.isoformat(), end.isoformat())).fetchone()[0] or 0
    return {"start": start, "end": end, "months": months_between(start, end), "days": int(days),
            "label": f"{start.day} {start:%b %Y} – {end.day} {end:%b %Y}", "scale": max(int(days), 1) / TWELVE_WEEKS}


# --- words ------------------------------------------------------------------------------------------------------
def fold(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.lower()).strip()


def plain(text):
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


# (regex on the folded, lower-case name without diacritics, type). First match wins. Agreed with the user 30 Nov 2026.
TYPE_RULES = [
    (r"^apa de cocos", "Apă de cocos"),
    (r"^bautura .*orz", "Cafea de orz"),
    (r"^bautura (bio )?(din |de |cu )", "Băutură vegetală"),
    (r"^cicoare|^mix instant din cereale", "Cicoare"),
    (r"^cacao|^pudra de cacao", "Cacao pudră"),
    (r"^ceai", "Ceai"),
    (r"^acadele", "Acadele"),
    (r"^bomboane", "Bomboane"),
    (r"^jeleuri", "Jeleuri"),
    (r"^baton|^batoane", "Batoane"),
    (r"^biscuit", "Biscuiți"),
    (r"^napolitane", "Napolitane"),
    (r"^piscoturi", "Pișcoturi"),
    (r"^croissant", "Croissant"),
    (r"^prajituri", "Prăjituri"),
    (r"^ciocolata|^picaturi de ciocolata", "Ciocolată"),
    (r"^pralina", "Praline"),
    (r"^crackers", "Crackers"),
    (r"^(mini )?grisine", "Grisine"),
    (r"^snack", "Snack"),
    (r"^pufuleti", "Pufuleți"),
    (r"^(mini)?rondele", "Rondele de orez și cereale"),
    (r"^chips", "Chips"),
    (r"^paine crocanta", "Pâine crocantă"),
    (r"^pesmet", "Pesmet"),
    (r"^gem ", "Gem"),
    (r"^miere", "Miere"),
    (r"^piure bio de prune umeboshi|^prune umeboshi", "Umeboshi"),
    (r"^piure", "Piure de fructe"),
    (r"^crema (bio )?de arahide", "Cremă de arahide"),
    (r"^tahini", "Tahini"),
    (r"^humus", "Humus"),
    (r"^crema de cocos", "Cremă de cocos"),
    (r"^crema de (orez|ovaz|soia) bio pentru gatit", "Cremă vegetală pentru gătit"),
    (r"^faina", "Făină"),
    (r"^fulgi (mici )?de ovaz", "Fulgi de ovăz"),
    (r"^fulgi de porumb", "Fulgi de porumb"),
    (r"^fulgi de nuca de cocos|^cocos bio pentru gatit", "Cocos ras"),
    (r"^fulgi de drojdie", "Fulgi de drojdie"),
    (r"^mue?sli|^musli", "Musli"),
    (r"^porridge", "Porridge"),
    (r"^amarant", "Amarant"),
    (r"^hrisca", "Hrișcă"),
    (r"^mei ", "Mei"),
    (r"^quinoa", "Quinoa"),
    (r"^sorg", "Sorg"),
    (r"^boulgur", "Bulgur"),
    (r"^orez", "Orez"),
    (r"^cous cous", "Cușcuș"),
    (r"^tapioca", "Tapioca"),
    (r"^gris ", "Griș"),
    (r"^malai", "Mălai"),
    (r"^fasole", "Fasole"),
    (r"^linte", "Linte"),
    (r"^naut", "Năut"),
    (r"^rosii", "Roșii conservate"),
    (r"^sos bio de rosii", "Sos de roșii"),
    (r"^pesto", "Sos de roșii"),
    (r"^sos bio de soia", "Sos de soia"),
    (r"^sos bio teriyaki", "Sos Teriyaki"),
    (r"^supa", "Supă miso"),
    (r"^miso", "Miso"),
    (r"^alge|^salata de alge", "Alge"),
    (r"^agar", "Agar agar"),
    (r"^nigari", "Nigari"),
    (r"^amidon kuzu", "Amidon Kuzu"),
    (r"^amidon", "Amidon"),
    (r"^malt", "Malț"),
    (r"^sirop", "Sirop"),
    (r"^zahar", "Zahăr"),
    (r"^ulei de corp", "Ulei de corp"),
    (r"^ulei", "Ulei"),
    (r"^otet", "Oțet"),
    (r"^turmeric", "Turmeric"),
    (r"^solnita", "Sare"),
    (r"^cuburi", "Cuburi pentru supă"),
    (r"^esenta", "Esențe"),
    (r"^bicarbonat", "Bicarbonat"),
    (r"^praf de copt", "Praf de copt"),
    (r"^drojdie", "Drojdie"),
    (r"^preparat \(gelifiant\)|^preparat pentru gelatina", "Gelifiant"),
    (r"^preparat pentru (budinca|mousse|tiramisu)|^mix pentru panna cotta", "Preparat pentru desert"),
    (r"^mix pentru (pizza|prajitura)", "Mix pentru pizza și prăjituri"),
    (r"^preparat \(mix\) bio pentru vafe|^preparat pentru clatite", "Preparat pentru clătite"),
    (r"^preparat inghetata", "Preparat pentru înghețată"),
    (r"^preparat bio pentru piure", "Preparat pentru piure de cartofi"),
    (r"^risotto", "Orez"),
    (r"^gnocchi", "Gnocchi"),
    (r"^seitan", "Seitan"),
    (r"^tofu", "Tofu"),
    (r"^porumb bio pentru floricele", "Porumb pentru floricele"),
    (r"^seminte|^mix de seminte", "Semințe"),
    (r"^paste bio", "Paste"),
    (r"^sampon", "Șampon"),
    (r"^balsam pentru par|^masca pentru par", "Balsam și mască de păr"),
    (r"^spray de par", "Spray de păr"),
    (r"^vopsea", "Vopsea de păr"),
    (r"^gel de dus", "Gel"),
    (r"^sapun lichid|^rezerva sapun|^sapun eco bio de marsiglia lichid", "Săpun lichid"),
    (r"^sapun solid", "Săpun solid"),
    (r"^crema de fata", "Cremă de față"),
    (r"^crema de maini", "Cremă de mâini"),
    (r"^crema (bio )?pentru iritatia|^crema bio cu oxid de zinc", "Cremă pentru iritația de scutec"),
    (r"^crema (de corp|fluida de corp|hidratanta bio pentru fata si corp)|^lotiune de corp", "Cremă și loțiune de corp"),
    (r"^gel (bio )?pentru igiena intima", "Gel"),
    (r"^apa micelara|^mousse demachiant", "Demachiant"),
    (r"^gel hidratant|^gel pentru picioare", "Gel"),
    (r"^balsam de buze", "Balsam de buze"),
    (r"^pasta de dinti|^gel de dinti", "Pastă de dinți copii"),
    (r"^servetele", "Șervețele umede"),
    (r"^lotiune protectoare", "Loțiune anti-insecte"),
    (r"^set ingrijire", "Set cosmetice"),
    (r"^detergent", "Detergenți"),
    (r"^solutie eco pentru spalat vase|^tablete eco", "Detergenți"),
    (r"^aditiv", "Aditiv pentru rufe"),
    (r"^balsam eco cu lavanda", "Balsam de rufe"),
    (r"^solutie decalcifiant", "Decalcifiant"),
    (r"^solutie|^spuma eco", "Soluție de curățat"),
    (r"^happymais", EXCLUDED),
    (r"^sticla termo", EXCLUDED),
    (r"^rasnita", EXCLUDED),
]
VARIANT = {
    "Băutură vegetală": r"(din |de |cu )(ovaz|migdale|orez|cocos|soia|mei|spelta|3 nuci|orz)",
    "Paste": r"din (100% )?(grau dur|grau khorasan|spelta|orez integral|orez|hrisca|mix de linte|linte|mazare|naut|porumb|ovaz|legume)",
    "Ulei": r"(de |din seminte de )(susan|dovleac|floarea soarelui|in|cocos|masline)",
    "Făină": r"de (naut|orez integral|orez|sorg|tapioca|migdale|porumb|hrisca|quinoa|ovaz|roscove|cocos)",
    "Semințe": r"de (canepa|chia|dovleac|floarea soarelui|in|susan)",
    "Gem": r"de (caise|cirese|portocale|afine|capsune|castane|coacaze|piersici|smochine)|fructe de padure",
    "Oțet": r"(balsamic|de mere|de rodie|de vin alb|de vin rosu)",
    "Orez": r"(basmati|negru|rosu|ribe|amestec|expandat)",
    "Șampon": r"(par gras|par uscat|antimatreata|utilizare frecventa|copii|solid|tonifiant)",
    "Sirop": r"de (agave|artar)",
    "Sos de soia": r"(shoyu|tamari)",
    "Gel": r"(de dus|igiena intima|hidratant|picioare)",
    "Detergenți": r"(rufe|vesela|vase|baie|toaleta)",
    "Soluție de curățat": r"(pardoseli|frigider|geamuri|petelor|cuptoare|jucariilor|multiuz|aer conditionat)",
}
# Words that mean the product type in a search (folded stems; a word in the search may start with them).
TYPE_WORDS = {
    "Paste": ["paste", "spaghete", "penne", "fusilli", "tagliatelle", "lasagn", "macaroane", "maccheron", "farfalle", "fidea", "linguine"],
    "Băutură vegetală": ["lapte", "bautur", "barista"], "Cafea de orz": ["cafea", "orz"],
    "Biscuiți": ["biscuit", "digestiv", "frollin", "cookies"], "Vopsea de păr": ["vopsea", "vopsele"], "Batoane": ["baton"],
    "Făină": ["faina", "fain"], "Musli": ["musli", "muesli", "granola", "cereale"], "Șampon": ["sampon"],
    "Gem": ["gem", "dulceata", "dulceat"], "Semințe": ["seminte", "samburi"],
    "Rondele de orez și cereale": ["rondele", "galete", "galet", "turte"],
    "Soluție de curățat": ["solutie", "curat", "degresant", "spray"], "Săpun solid": ["sapun"], "Săpun lichid": ["sapun"],
    "Orez": ["orez", "risotto"], "Oțet": ["otet"], "Piure de fructe": ["piure"],
    "Roșii conservate": ["rosii", "pasata", "passata", "pulpa"], "Ulei": ["ulei"],
    "Cremă de față": ["crema", "anti-age", "antiage", "antirid"], "Cușcuș": ["cous", "cuscus", "couscous"],
    "Detergenți": ["detergent", "tablete", "solutie"], "Esențe": ["esenta", "esente", "aroma"], "Gel": ["gel"],
    "Preparat pentru desert": ["budinca", "mousse", "tiramisu", "panna", "preparat", "praf"],
    "Sos de soia": ["sos", "soia", "tamari", "shoyu"], "Alge": ["alge", "kombu", "wakame", "dulse", "nori"],
    "Amidon": ["amidon"], "Balsam și mască de păr": ["balsam", "masca"], "Bomboane": ["bomboane", "dropsuri"],
    "Cicoare": ["cicoare", "cafea", "inlocuitor"], "Cremă și loțiune de corp": ["crema", "lotiune", "lapte de corp"],
    "Fasole": ["fasole"], "Grisine": ["grisine"], "Snack": ["snack", "tarallini", "triunghi"],
    "Sos de roșii": ["sos", "pesto", "rosii"], "Acadele": ["acadele", "acadea", "lollipop"], "Amarant": ["amarant"],
    "Balsam de buze": ["balsam", "buze"], "Cacao pudră": ["cacao"], "Ciocolată": ["ciocolat"], "Cocos ras": ["cocos"],
    "Crackers": ["crackers", "cracker", "biscuit"], "Cremă pentru iritația de scutec": ["crema", "scutec", "iritati"],
    "Cremă vegetală pentru gătit": ["crema", "smantana", "frisca"], "Cuburi pentru supă": ["cub", "supa", "baza"],
    "Fulgi de ovăz": ["fulgi", "ovaz"], "Fulgi de porumb": ["fulgi", "cereale", "corn"], "Humus": ["humus", "hummus"],
    "Linte": ["linte"], "Mei": ["mei"], "Miso": ["miso"], "Mălai": ["malai", "mamaliga"],
    "Pastă de dinți copii": ["pasta", "dinti", "gel"], "Praf de copt": ["praf", "copt"], "Quinoa": ["quinoa"],
    "Sirop": ["sirop", "agave", "artar"], "Zahăr": ["zahar"], "Aditiv pentru rufe": ["aditiv", "oxigen", "inalbitor"],
    "Amidon Kuzu": ["kuzu", "kudzu", "amidon"], "Ceai": ["ceai", "sencha"], "Chips": ["chips", "chipsuri"],
    "Cremă de arahide": ["crema", "unt", "arahide"], "Cremă de cocos": ["crema", "lapte", "cocos"],
    "Decalcifiant": ["decalcifiant", "anticalcar", "detartrant"], "Demachiant": ["demachiant", "micelar", "mousse"],
    "Drojdie": ["drojdie"], "Gelifiant": ["gelifiant", "gelatina", "agar", "pectina"], "Gnocchi": ["gnocchi", "gnochi"],
    "Hrișcă": ["hrisca"], "Malț": ["malt"], "Mix pentru pizza și prăjituri": ["mix", "pizza", "prajitur", "blat", "faina"],
    "Porridge": ["porridge", "terci", "ovaz"], "Porumb pentru floricele": ["porumb", "popcorn", "floricele"],
    "Praline": ["pralin", "ciocolat", "bomboane"], "Preparat pentru clătite": ["clatite", "vafe", "preparat", "mix"],
    "Preparat pentru înghețată": ["inghetata"], "Pufuleți": ["pufulet"], "Seitan": ["seitan"], "Sorg": ["sorg"],
    "Supă miso": ["supa", "miso"], "Șervețele umede": ["servetele"], "Umeboshi": ["umeboshi", "prune"], "Agar agar": ["agar"],
    "Apă de cocos": ["apa", "cocos"], "Balsam de rufe": ["balsam", "rufe"], "Bicarbonat": ["bicarbonat"],
    "Bulgur": ["bulgur", "boulgur"], "Cremă de mâini": ["crema", "maini"], "Croissant": ["croissant", "cornuri"],
    "Fulgi de drojdie": ["drojdie", "fulgi"], "Griș": ["gris"], "Jeleuri": ["jeleuri", "jeleu"],
    "Loțiune anti-insecte": ["lotiune", "spray", "insecte", "tantari"], "Miere": ["miere"], "Napolitane": ["napolitan"],
    "Năut": ["naut"], "Nigari": ["nigari", "tofu"], "Pâine crocantă": ["paine", "crocant"], "Pesmet": ["pesmet"],
    "Pișcoturi": ["piscoturi", "savoiardi", "tiramisu"], "Prăjituri": ["prajitur", "muffin", "briose"],
    "Preparat pentru piure de cartofi": ["piure", "cartofi"], "Sare": ["sare", "himalaya"], "Set cosmetice": ["set", "cadou"],
    "Sos Teriyaki": ["sos", "teriyaki"], "Spray de păr": ["spray", "protectie termica", "par"],
    "Tahini": ["tahini", "susan", "pasta"], "Tapioca": ["tapioca"], "Tofu": ["tofu"], "Turmeric": ["turmeric", "curcuma"],
    "Ulei de corp": ["ulei"],
}
BRAND_WORDS = ["fior di loto", "fiordiloto", "loto", "isola bio", "isolabio", "isola", "finestra", "baule volante", "baule",
               "iris", "s.martino", "san martino", "martino", "vivibio", "anthyllis", "bioconte", "pierpaoli", "ekos",
               "colour & care", "colour care", "colour and care", "zer%", "zero glutine", "zer glutine", "taste of nature",
               "ecosi", "biosun", "cent%", "trafo", "girolomoni", "natura bella", "ferioli", "biomania", "onozaki", "oswego",
               "buongiorno", "granomela", "lollypops", "mentosane", "solo da frutta", "hairwonder", "wood way", "ecotoys",
               "cleca", "abafoods", "vivimio", "biocroc", "meridiani", "fior di biscotti", "duosmile", "ryujin", "johsen"]
NON_FOOD = {"Șampon", "Gel", "Detergenți", "Soluție de curățat", "Vopsea de păr", "Săpun solid", "Săpun lichid",
            "Cremă de față", "Cremă de mâini", "Cremă și loțiune de corp", "Cremă pentru iritația de scutec",
            "Balsam și mască de păr", "Spray de păr", "Balsam de buze", "Demachiant", "Pastă de dinți copii",
            "Șervețele umede", "Loțiune anti-insecte", "Set cosmetice", "Aditiv pentru rufe", "Balsam de rufe",
            "Decalcifiant", "Ulei de corp"}


def classify(name):
    """(type, variant) from the product name."""
    f = fold(name)
    for rx, t in TYPE_RULES:
        if re.search(rx, f):
            v = ""
            if t in VARIANT:
                m = re.search(VARIANT[t], f)
                if m:
                    v = m.group(0)
                    for junk in ("din ", "de ", "cu ", "100% ", "seminte "):
                        v = v.replace(junk, "")
                    v = v.strip()
            return t, v
    return "Altele", ""


def has_word(text, words):
    t = fold(text)
    toks = re.findall(r"[a-z0-9%&.]+", t)
    for w in words:
        w = fold(w)
        if " " in w or not w.isalpha():
            if w in t:
                return True
        elif any(tok.startswith(w) for tok in toks):
            return True
    return False


# --- reading the database --------------------------------------------------------------------------------------
_LIVE = """
SELECT p.sku, p.name, p.meta_title, p.meta_description, p.url_key, p.is_in_stock, p.qty,
       COALESCE((SELECT value FROM product_values WHERE sku = p.sku AND code = 'url_path'), p.url_key || '.html') AS url_path,
       (SELECT value FROM product_values WHERE sku = p.sku AND code = 'short_description') AS short_description,
       (SELECT value FROM product_values WHERE sku = p.sku AND code = 'description') AS description,
       (SELECT value FROM product_values WHERE sku = p.sku AND code = 'brand_logo') AS brand_logo,
       (SELECT value FROM product_values WHERE sku = p.sku AND code = 'c2c_cod_ean') AS ean,
       (SELECT value FROM product_values WHERE sku = p.sku AND code = 'image_label') AS image_label,
       (SELECT LENGTH(value) FROM product_values WHERE sku = p.sku AND code = 'c2c_ingredients') AS ingredients_len,
       (SELECT LENGTH(value) FROM product_values WHERE sku = p.sku AND code = 'c2c_nutritional_values') AS nutrition_len,
       (SELECT COALESCE(o.label, v.value) FROM product_values v LEFT JOIN attribute_options o ON o.code = v.code AND o.value = v.value
         WHERE v.sku = p.sku AND v.code = 'c2c_length') AS brand,
       (SELECT GROUP_CONCAT(replace(c.path, 'Categorii Produse › Categorii Produse › ', ''), ' | ')
          FROM product_categories pc JOIN categories c ON c.category_id = pc.category_id
         WHERE pc.sku = p.sku AND c.depth >= 4 AND c.path NOT LIKE 'Categorii Produse › Categorii Produse › Brand%') AS site_categories,
       (SELECT COUNT(*) FROM product_categories pc JOIN categories c ON c.category_id = pc.category_id
         WHERE pc.sku = p.sku AND c.depth >= 4 AND c.path NOT LIKE 'Categorii Produse › Categorii Produse › Brand%') AS site_categories_n
FROM products p WHERE p.status = '1' AND COALESCE(p.read_error, '') = ''
"""
_PAGES = """
WITH pg AS MATERIALIZED (
  SELECT p.sku, d.id AS page FROM products p
  JOIN product_values v ON v.sku = p.sku AND v.code = 'url_path'
  JOIN dict d ON d.kind = 'gsc_page' AND d.value = ? || v.value
  WHERE p.status = '1' AND COALESCE(p.read_error, '') = '')
SELECT pg.sku, SUM(t.impressions), SUM(t.clicks), SUM(t.position * t.impressions), COUNT(DISTINCT t.date)
FROM gsc_pages_c t JOIN pg ON pg.page = t.page
WHERE t.prop = ? AND t.date BETWEEN ? AND ?
GROUP BY pg.sku
"""
_SEARCHES = """
WITH pg AS MATERIALIZED (
  SELECT p.sku, d.id AS page FROM products p
  JOIN product_values v ON v.sku = p.sku AND v.code = 'url_path'
  JOIN dict d ON d.kind = 'gsc_page' AND d.value = ? || v.value
  WHERE p.status = '1' AND COALESCE(p.read_error, '') = ''),
agg AS (
  SELECT pg.sku, q.query, SUM(q.impressions) AS imp, SUM(q.clicks) AS clk, SUM(q.position * q.impressions) AS px
  FROM gsc_queries_c q JOIN pg ON pg.page = q.page
  WHERE q.prop = ? AND q.date BETWEEN ? AND ?
  GROUP BY pg.sku, q.query
  HAVING SUM(q.impressions) >= ?)
SELECT a.sku, d.value, a.imp, a.clk, a.px FROM agg a JOIN dict d ON d.id = a.query
"""
_UNITS = """
SELECT h.sku, h.wm_code, h.match, h.pack_of, h.stock, h.online_in_stock, u.channel, SUM(u.qty)
FROM health_products h LEFT JOIN sales_units u ON u.code = h.wm_code AND u.month IN ({marks})
GROUP BY h.sku, u.channel
"""
_INSPECTIONS = """
WITH latest AS (SELECT sku, MAX(inspected_at) AS at FROM url_inspections GROUP BY sku)
SELECT u.sku, u.inspected_at, u.url, u.verdict, u.coverage_state, u.last_crawl, u.google_canonical, u.rich_items
FROM url_inspections u JOIN latest l ON l.sku = u.sku AND l.at = u.inspected_at
"""


def _rows(c, sql, params=()):
    try:
        return c.execute(sql, params).fetchall()
    except Exception as e:                                # noqa: BLE001  (a table not built yet)
        if not core.missing_table(e):
            raise
        return []


def _rules_breaks(skus):
    """{sku: [broken rule texts]} from rules.py; the „no lapte” rule is left out (the plan wants „lapte”)."""
    out = {}
    if rules is None:
        return out
    for sku in skus:
        try:
            rows = rules.check(sku)
        except Exception:                                 # noqa: BLE001  (a rule that fails on odd data)
            continue
        out[sku] = [r["rule"] for r in rows if r["status"] == rules.BREAKS and "lapte" not in r["rule"]]
    return out


def _quantile(values, q):
    s = sorted(values)
    if not s:
        return 0.0
    i = (len(s) - 1) * q
    lo = int(i)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


# --- the build ---------------------------------------------------------------------------------------------------
def build(prop, settings, with_rules=True):
    """Everything the pages need, as a dict:
    period: see period(); thresholds: the lines in force (p1, p2, sells, page1, ctr, and which were quartiles);
    products: one row per live product; types: one row per type, in work order, with a product count per bucket;
    flags: one row per flag (group, flag, count, skus). None when Search Console holds nothing."""
    per = period(prop, settings)
    if not per:
        return None
    scale = per["scale"]
    thr_search = MIN_SEARCH * scale
    a, b = per["start"].isoformat(), per["end"].isoformat()
    with closing(core.connect()) as c:
        pid = sd._prop_id(c, prop)
        live = pd.DataFrame(_rows(c, _LIVE), columns=[
            "sku", "name", "meta_title", "meta_description", "url_key", "is_in_stock", "qty", "url_path",
            "short_description", "description", "brand_logo", "ean", "image_label", "ingredients_len", "nutrition_len",
            "brand", "site_categories", "site_categories_n"])
        pages = {r[0]: r[1:] for r in _rows(c, _PAGES, (sd.SITE, pid, a, b))}
        pairs = _rows(c, _SEARCHES, (sd.SITE, pid, a, b, max(1, int(thr_search // 1))))
        months = per["months"]
        units_rows = _rows(c, _UNITS.format(marks=",".join("?" * len(months))), months) if months else []
        insp = {r[0]: r[1:] for r in _rows(c, _INSPECTIONS)}
    if live.empty:
        return None
    live["type_variant"] = live["name"].map(classify)
    live["type"] = live["type_variant"].map(lambda tv: tv[0])
    live["variant"] = live["type_variant"].map(lambda tv: tv[1])
    live = live[live["type"] != EXCLUDED].drop(columns="type_variant").reset_index(drop=True)
    skus = set(live["sku"])

    # the main search per product: named searches, noise left out
    by_sku = {}
    for sku, q, imp, clk, px in pairs:
        if sku in skus:
            by_sku.setdefault(sku, []).append({"q": q, "impr": imp or 0, "clicks": clk or 0,
                                               "pos": (px or 0) / imp if imp else 0.0})
    types = dict(zip(live["sku"], live["type"]))
    variants = dict(zip(live["sku"], live["variant"]))
    brands = dict(zip(live["sku"], live["brand"].fillna("")))
    for sku, rows in by_sku.items():
        words = TYPE_WORDS.get(types[sku], [fold(types[sku]).split()[0]]) + ([fold(variants[sku])] if variants[sku] else [])
        bwords = BRAND_WORDS + ([fold(brands[sku])] if brands[sku] else [])
        for r in rows:
            r["type_word"] = has_word(r["q"], words)
            r["brand_word"] = has_word(r["q"], bwords)
            r["ai_mode"] = r["pos"] <= AI_MODE_POS and not r["type_word"] and not r["brand_word"]
            r["real"] = r["impr"] >= thr_search and not r["ai_mode"]

    # units and stock
    units = {}
    for sku, wm, match, pack, stock, online, channel, qty in units_rows:
        u = units.setdefault(sku, {"wm_code": wm, "match": match, "pack": pack or 1, "stock": stock, "online": online,
                                   "all": 0.0, "Website": 0.0, "eMAG": 0.0, "BEBETEI": 0.0, "B2B": 0.0})
        if channel is None:
            continue
        q = qty or 0.0
        u["all"] += q
        if channel == "Website":
            u["Website"] += q
        elif channel.startswith("eMAG"):
            u["eMAG"] += q
        elif channel in u:
            u[channel] += q

    # the lines: quartiles of this period unless set by hand
    per_month = {sku: (pages.get(sku, (0,))[0] or 0) / max(per["days"], 1) * 30 for sku in live["sku"]}
    sold = {sku: (units.get(sku) or {}).get("all", 0.0) or 0.0 for sku in live["sku"]}
    auto = {"p1": settings.get("p1") is None, "p2": settings.get("p2") is None, "sells": settings.get("sells") is None}
    p1 = round(_quantile(list(per_month.values()), 0.25), 1) if auto["p1"] else float(settings["p1"])
    p2 = round(_quantile(list(per_month.values()), 0.75), 1) if auto["p2"] else float(settings["p2"])
    sells = round(_quantile(list(sold.values()), 0.5)) if auto["sells"] else float(settings["sells"])
    page1 = float(settings.get("page1") or DEFAULTS["page1"])
    ctr_line = float(settings.get("ctr") if settings.get("ctr") is not None else DEFAULTS["ctr"])

    # duplicates for the flags
    md_groups, desc_groups = {}, {}
    for sku, md, d in zip(live["sku"], live["meta_description"].fillna(""), live["description"].fillna("")):
        if md.strip():
            md_groups.setdefault(md.strip().lower(), []).append(sku)
        pd_ = plain(d).lower()
        if len(pd_) > 100:
            desc_groups.setdefault(pd_, []).append(sku)
    breaks = _rules_breaks(list(live["sku"])) if with_rules else {}
    today = per["end"]

    out = []
    for r in live.itertuples(index=False):
        sku, t = r.sku, r.type
        impr, clicks, px, days_shown = pages.get(sku, (0, 0, 0.0, 0))
        impr, clicks = impr or 0, clicks or 0
        place = px / impr if impr else None
        rows = by_sku.get(sku, [])
        real = sorted([x for x in rows if x["real"]], key=lambda x: -x["impr"])
        typed = [x for x in real if x["type_word"]]
        main = typed[0] if typed else (real[0] if real else None)
        ctr = 100.0 * clicks / impr if impr else 0.0
        pm = per_month[sku]
        u = units.get(sku) or {}
        s_all = sold[sku]
        on_page1 = place is not None and place <= page1
        if pm < p1:
            bucket = 1 if s_all >= sells else 0
        else:
            bucket = (4 if pm >= p2 else 2) + (1 if on_page1 else 0)
        clicked = on_page1 and ctr >= ctr_line
        state = BUCKETS[bucket] + ((", clicked" if clicked else ", not clicked") if bucket in (3, 5) else "")

        # page problems
        md = (r.meta_description or "").strip()
        sd_plain = plain(r.short_description)
        d_html = r.description or ""
        d_plain = plain(d_html)
        tw = TYPE_WORDS.get(t, []) + ([fold(r.variant)] if r.variant else [])
        in_search = [w for w in tw if main and has_word(main["q"], [w])] if main else []
        name_missing = in_search and not any(has_word(r.name, [w]) for w in in_search)
        content = []
        if name_missing:
            content.append("main search word not in name: " + " ".join(in_search))
        if (r.meta_title or "").strip():
            content.append("meta title filled")
        if not md:
            content.append("meta description empty")
        elif len(md_groups.get(md.lower(), [])) > 1:
            content.append("meta description shared with " + ", ".join(s for s in md_groups[md.lower()] if s != sku))
        if not sd_plain:
            content.append("short description empty")
        elif fold(sd_plain) == fold(r.name):
            content.append("short description equals the name")
        if len(d_plain) < 600:
            content.append(f"description {len(d_plain)} characters")
        twins = [s for s in desc_groups.get(d_plain.lower(), []) if s != sku]
        if twins:
            content.append("description identical to " + ", ".join(twins))
        if "bm-faq" not in d_html:
            content.append("no FAQ")
        if not (r.image_label or "").strip():
            content.append("image label empty")
        if not (r.brand_logo or "").strip():
            content.append("brand logo empty")
        if not (r.ean or "").strip():
            content.append("EAN empty")
        if not r.ingredients_len:
            content.append("ingredients empty")
        if not r.nutrition_len and t not in NON_FOOD:
            content.append("nutrition empty")
        # technical problems
        tech = []
        ins = insp.get(sku)
        indexing, crawl_age, canonical = "not inspected", None, ""
        if ins:
            inspected_at, url, verdict, coverage, last_crawl, g_canon, rich = ins
            indexing = "indexed" if verdict == "PASS" else (coverage or verdict or "not indexed")
            if last_crawl:
                try:
                    crawl_age = (today - datetime.date.fromisoformat(last_crawl[:10])).days
                except ValueError:
                    crawl_age = None
            canonical = "ok" if (g_canon or "") == url else ("none reported" if not g_canon else f"Google chose {g_canon}")
            missing = []
            try:
                for blk in json.loads(rich or "[]"):
                    for it in blk.get("items", []):
                        for iss in it.get("issues", []):
                            m = re.search(r'Missing field "(.*)"', iss.get("message", ""))
                            if m and m.group(1) not in ("hasMerchantReturnPolicy", "shippingDetails"):
                                missing.append(m.group(1))
            except ValueError:
                pass
            if missing:
                tech.append("structured data missing: " + ", ".join(sorted(set(missing))))
        if indexing == "not inspected":
            tech.insert(0, "not inspected")
        elif indexing != "indexed":
            tech.insert(0, f"not indexed ({indexing})")
        if canonical not in ("ok", ""):
            tech.append("canonical " + canonical)
        in_stock = str(r.is_in_stock).strip() == "1"
        if not r.site_categories_n:
            tech.append("in no category page")
        if (r.url_path or "") != (r.url_key or "") + ".html":
            tech.append("address differs from the URL key")
        if crawl_age is not None and crawl_age > 60:
            tech.append(f"last crawl {crawl_age} days ago")
        broken = breaks.get(sku, [])
        out.append({
            "sku": sku, "name": (r.name or "").strip(), "type": t, "variant": r.variant, "brand": r.brand or "",
            "site_categories": r.site_categories or "",
            "bucket": bucket, "state": state, "clicked": bool(clicked),
            "times_shown": int(impr), "per_month": round(pm, 1), "clicks": int(clicks), "ctr": round(ctr, 2),
            "place": round(place, 1) if place is not None else None, "days_shown": int(days_shown or 0),
            "main_search": main["q"] if main else "", "main_times_shown": int(main["impr"]) if main else None,
            "main_place": round(main["pos"], 1) if main else None,
            "sold": s_all, "sold_online": u.get("Website", 0.0), "sold_emag": u.get("eMAG", 0.0),
            "sold_bebetei": u.get("BEBETEI", 0.0), "sold_b2b": u.get("B2B", 0.0),
            "per_100_shown": round(100.0 * s_all / impr, 1) if impr else None,
            "stock": u.get("stock"), "in_stock_online": in_stock, "wm_match": u.get("match", "not found"),
            "page_problems": "; ".join(content), "page_problems_n": len(content),
            "technical_problems": "; ".join(tech), "technical_problems_n": len(tech),
            "rules_broken": "; ".join(broken), "rules_broken_n": len(broken),
            "meta_description_len": len(md), "description_chars": len(d_plain), "indexing": indexing,
            "crawl_age_days": crawl_age,
        })
    df = pd.DataFrame(out)
    # types in work order: units sold outside page 1 first
    df["_bad"] = df["sold"].where(~df["bucket"].isin([3, 5]), 0.0)
    g = df.groupby("type")
    types_df = pd.DataFrame({
        "products": g.size(),
        "sold": g["sold"].sum().round(0),
        "sold_outside_page1": g["_bad"].sum().round(0),
        "sold_online": g["sold_online"].sum().round(0),
        "times_shown": g["times_shown"].sum(),
        "variants": g["variant"].apply(lambda s: ", ".join(f"{k} {v}" for k, v in s[s != ""].value_counts().items())),
        "site_categories": g["site_categories"].apply(_categories_text),
    })
    for i, name in enumerate(BUCKETS):
        types_df[name] = g["bucket"].apply(lambda x, i=i: int((x == i).sum()))
    types_df = types_df.sort_values(["sold_outside_page1", "sold"], ascending=False).reset_index()
    types_df.insert(0, "order", range(1, len(types_df) + 1))
    order = dict(zip(types_df["type"], types_df["order"]))
    df["type_order"] = df["type"].map(order)
    df = df.sort_values(["type_order", "sold"], ascending=[True, False]).drop(columns="_bad").reset_index(drop=True)
    df["rank_in_type"] = df.groupby("type").cumcount() + 1
    return {"period": per, "settings": settings,
            "thresholds": {"p1": p1, "p2": p2, "sells": sells, "page1": page1, "ctr": ctr_line, "auto": auto},
            "products": df, "types": types_df, "flags": flag_table(df)}


_SKIP_CATS = ("Produse Vegan", "Produse bio de post", "Produse dietetice", "Idei de cadouri", "Produse promo",
              "Produse bio noi", "Produse bio pentru Mic dejun", "Produse bio pentru Copii", "Bio Gourmet", "Produse cu 50%")


def _categories_text(series):
    counts = {}
    for cell in series:
        for c in (cell or "").split(" | "):
            if c and not c.startswith(_SKIP_CATS):
                counts[c] = counts.get(c, 0) + 1
    return "; ".join(f"{c} ({n})" for c, n in sorted(counts.items(), key=lambda kv: -kv[1]))


FLAG_GROUPS = [
    ("Page text", ["meta description empty", "meta description shared", "meta title filled", "short description empty",
                   "short description equals the name", "description under 600 characters", "description identical",
                   "no FAQ", "main search word not in name", "nutrition empty", "ingredients empty"]),
    ("Page extras", ["image label empty", "brand logo empty", "EAN empty"]),
    ("Technical", ["not indexed", "not inspected", "last crawl over 60 days ago",
                   "address differs from the URL key", "in no category page", "canonical", "structured data missing"]),
]
FLAG_TEXT = {
    "meta description empty": "Magento then shows the first 200–250 characters of the description, cut mid-word.",
    "meta description shared": "The same meta description on two or more products.",
    "meta title filled": "A filled meta title replaces the product name in the title tag.",
    "short description empty": "", "short description equals the name": "",
    "description under 600 characters": "Plain text, HTML removed.",
    "description identical": "Word for word the same description as another product.",
    "no FAQ": "No bm-faq block in the description.",
    "main search word not in name": "People search with a word for the type (e.g. „lapte”) that the name doesn't use.",
    "nutrition empty": "Food products only.", "ingredients empty": "",
    "image label empty": "", "brand logo empty": "", "EAN empty": "",
    "not indexed": "Google's URL Inspection: the page is not in the index.",
    "not inspected": "Never inspected: run Product Analysis > URL Analysis.",
    "last crawl over 60 days ago": "", "address differs from the URL key": "url_path is not url_key + .html.",
    "in no category page": "", "canonical": "Google chose another canonical, or reported none.",
    "structured data missing": "Fields Google's URL Inspection reports as missing (shipping and return policy left out: parked).",
}


def _flag_key(text):
    t = text.lower()
    if t.startswith("description ") and "characters" in t:
        return "description under 600 characters"
    if t.startswith("description identical"):
        return "description identical"
    if t.startswith("meta description shared"):
        return "meta description shared"
    if t.startswith("main search word"):
        return "main search word not in name"
    if t.startswith("last crawl"):
        return "last crawl over 60 days ago"
    if t.startswith("canonical"):
        return "canonical"
    if t.startswith("structured data"):
        return "structured data missing"
    if t.startswith("not inspected"):
        return "not inspected"
    if t.startswith("not indexed"):
        return "not indexed"
    for grp, keys in FLAG_GROUPS:
        for k in keys:
            if t == k.lower():
                return k
    return text


def flag_table(df):
    """One row per flag: group, flag, products (count), skus, details ({sku: text})."""
    found = {}
    for r in df.itertuples(index=False):
        for col in ("page_problems", "technical_problems"):
            for f in (getattr(r, col) or "").split("; "):
                if f:
                    k = _flag_key(f)
                    if k:
                        found.setdefault(k, {})[r.sku] = f
        for rule in (r.rules_broken or "").split("; "):
            if rule:
                found.setdefault("rule: " + rule, {})[r.sku] = rule
    rows = []
    for grp, keys in FLAG_GROUPS:
        for k in keys:
            if k in found:
                rows.append({"group": grp, "flag": k, "products": len(found[k]), "skus": sorted(found[k]), "details": found[k]})
    for k in sorted(found):
        if k.startswith("rule: "):
            rows.append({"group": "Text rules (rules.py)", "flag": k[6:], "products": len(found[k]), "skus": sorted(found[k]),
                         "details": found[k]})
    return pd.DataFrame(rows, columns=["group", "flag", "products", "skus", "details"])


def product_summary(data, sku):
    """The one product's row as a dict, or None."""
    if data is None:
        return None
    hit = data["products"][data["products"]["sku"].str.strip() == (sku or "").strip()]
    return hit.iloc[0].to_dict() if not hit.empty else None
