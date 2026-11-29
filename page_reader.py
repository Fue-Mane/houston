"""Read one web page live and pick out what matters for comparing product pages. Nothing is stored.

Product Analysis, Phase D, item 14: "Reader for resellers' and competitors' product pages" (Comparisons tab). Asked
for by Stefan on 4 Nov 2026 as another source of truth, crawled each time it is asked, not kept in the database.

read(url) fetches the page with Python's own tools (no extra library), after checking the site's robots.txt, and
parse(html, url) reads it:
- head: title, meta description, meta robots, canonical, language, hreflang;
- headings, and the page section by section (each heading with the text under it), menus, header, footer and
  cookie bars left out;
- the description: the text inside the page's description block, found by its class or id;
- structured data: JSON-LD types, the Product (price, availability, rating and review count, images), FAQPage
  questions, breadcrumbs; microdata ratings when there is no JSON-LD;
- FAQ questions on the page, and whether ingredients, how to use, storage, nutrition, allergens and benefits appear
  as a heading or in the text.
Shops that block programs answer 403 or a challenge page; the Comparisons tab then offers to paste the page's source
from the browser (Ctrl+U, select all, copy), which parse() reads the same way.
"""
import datetime
import gzip
import http.client
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import zlib
from html.parser import HTMLParser

AGENT = "Houston"
USER_AGENT = "Mozilla/5.0 (compatible; Houston/1.0; +https://www.biomania.ro/)"
TIMEOUT = 20
MAX_BYTES = 6_000_000
SITE = "https://www.biomania.ro/"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "select"}
BOILER_TAGS = {"header", "nav", "footer", "aside", "dialog"}
BOILER_WORDS = re.compile(r"(^|[-_])(menu|menus|nav|navbar|navigation|footer|header|topbar|cookie|cookies|gdpr|consent|"
                          r"newsletter|breadcrumb|breadcrumbs|modal|popup|sidebar|minicart|offcanvas|megamenu)([-_]|$)")
DESC_WORDS = re.compile(r"(description|descriere|product-?desc|productdesc|tab-?desc|short-?description|"
                        r"product__description|product-details__short|descriere-produs)", re.I)
SECTIONS = [
    ("Ingredients", r"\bingrediente\b"),
    ("How to use or prepare", r"\bmod(alitate)? de (utilizare|preparare|consum|folosire|administrare|servire)\b|"
         r"\butilizare\b|\bpreparare\b|\bconsum\b|\bfolosire\b|\badministrare\b|\bservire\b"),
    ("Storage", r"\b(pastrare|depozitare|a se pastra|se pastreaza)\b"),
    ("Nutrition", r"\b(valori nutritionale|valoare nutritionala|declaratie nutritionala|informatii nutritionale)\b"),
    ("Allergens", r"\balergen"),
    ("Benefits", r"\bbeneficii\b"),
]
FAQ_HEADING = re.compile(r"intrebari frecvente|\bfaq\b|intrebari si raspunsuri", re.I)


class ReadError(Exception):
    pass


def fold(text):
    """Lower case without diacritics, for matching Romanian words however they are typed."""
    t = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in t if not unicodedata.combining(ch)).lower()


def words(text):
    return len(re.findall(r"\w+", text or ""))


def _clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


# --- fetching ----------------------------------------------------------------------------------------------------
_robots = {}


def _get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.5", "Accept-Encoding": "gzip, deflate"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_BYTES + 1)
        enc = (resp.headers.get("Content-Encoding") or "").lower()
        ctype = resp.headers.get("Content-Type") or ""
        return resp.geturl(), resp.status, _decompress(raw, enc), ctype


def _decompress(raw, enc):
    if "gzip" in enc:
        return gzip.decompress(raw)
    if "deflate" in enc:
        try:
            return zlib.decompress(raw)
        except zlib.error:
            return zlib.decompress(raw, -zlib.MAX_WBITS)
    return raw


def _decode(raw, ctype):
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I) or re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000], re.I)
    charset = m.group(1) if m else "utf-8"
    charset = charset.decode() if isinstance(charset, bytes) else charset
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def allowed(url):
    """True if the site's robots.txt lets Houston read this address (no robots.txt, or one Houston can't reach,
    counts as allowed, as for search engines)."""
    parts = urllib.parse.urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    rp = _robots.get(base)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            _, status, raw, ctype = _get(base + "/robots.txt", timeout=10)
            rp.parse(_decode(raw, ctype).splitlines() if status == 200 else [])
        except Exception:  # noqa: BLE001  (unreachable robots.txt: allowed)
            rp.parse([])
        _robots[base] = rp
    return rp.can_fetch(AGENT, url)


def read(url):
    """Fetch and parse one page. Raises ReadError with a plain explanation when it can't."""
    url = (url or "").strip()
    if not re.match(r"https?://", url, re.I):
        raise ReadError("Paste a full address, starting with https://")
    if not allowed(url):
        raise ReadError("The site's robots.txt asks programs not to read this address, so Houston didn't. You can "
                        "still open it in your browser and paste its source here.")
    t0 = time.time()
    try:
        final, status, raw, ctype = _get(url)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429, 503):
            raise ReadError(f"The site refused Houston (HTTP {e.code}). Many shops block programs that aren't a "
                            "browser. Open the page in your browser and paste its source here instead.") from None
        if e.code in (404, 410):
            raise ReadError(f"The page doesn't exist any more (HTTP {e.code}).") from None
        raise ReadError(f"The site answered HTTP {e.code}.") from None
    except urllib.error.URLError as e:
        raise ReadError(f"Couldn't reach the site ({e.reason}).") from None
    except TimeoutError:
        raise ReadError(f"The site didn't answer within {TIMEOUT} seconds.") from None
    except (ValueError, http.client.HTTPException) as e:
        raise ReadError(f"That address can't be read ({e}).") from None
    except OSError as e:
        raise ReadError(f"The connection broke off ({e}).") from None
    if len(raw) > MAX_BYTES:
        raise ReadError("The page is larger than 6 MB; Houston stopped reading it.")
    if "html" not in ctype.lower() and not raw.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        raise ReadError(f"That address isn't a web page ({ctype or 'unknown type'}).")
    html = _decode(raw, ctype)
    page = parse(html, final)
    page.update(requested=url, status=status, seconds=round(time.time() - t0, 1), source="read live",
                kb=round(len(raw) / 1024))
    if page["challenge"]:
        raise ReadError("The site answered with a bot check instead of the page. Open it in your browser and paste "
                        "its source here instead.")
    return page


# --- parsing -----------------------------------------------------------------------------------------------------
class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []                  # [(tag, boiler, desc_id)]
        self.title, self.in_title = "", False
        self.lang = ""
        self.meta, self.links = {}, []
        self.jsonld, self._ld = [], None
        self.itemtypes, self.itemprops = [], {}
        self._prop = None
        self.headings = []               # (level, text, boiler)
        self._h = None
        self.sections = [{"level": 0, "heading": "", "text": []}]
        self.desc_blocks, self._desc_n = {}, 0
        self.strong_q = []               # question-like bold / summary / dt text
        self._q = None
        self.images = 0
        self.skip = 0

    # state helpers
    def _boiler(self):
        return any(b for _, b, _ in self.stack)

    def _desc(self):
        return next((d for _, _, d in reversed(self.stack) if d), None)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("itemprop") or "").lower()
            if key and key not in self.meta:
                self.meta[key] = a.get("content", "")
            if a.get("itemprop"):
                self.itemprops.setdefault(a["itemprop"], a.get("content", ""))
            return
        if tag == "link":
            self.links.append(a)
            return
        if tag == "img":
            if not self._boiler():
                self.images += 1
            return
        if tag in VOID:
            return
        if a.get("itemtype"):
            self.itemtypes.append(a["itemtype"])
        if a.get("itemprop") in ("ratingValue", "reviewCount", "ratingCount", "price", "priceCurrency",
                                 "availability"):
            if a.get("content"):
                self.itemprops.setdefault(a["itemprop"], a["content"])
            else:
                self._prop = [a["itemprop"], ""]
        if tag == "script" and "ld+json" in a.get("type", "").lower():
            self._ld = []
        if tag in SKIP:
            self.skip += 1
        cls = " ".join([a.get("class", ""), a.get("id", "")]).lower()
        tokens = cls.split()
        boiler = tag in BOILER_TAGS or (tag not in ("html", "body", "main") and any(BOILER_WORDS.search(t) for t in tokens))
        desc = None
        if not self._desc() and not boiler and DESC_WORDS.search(cls) and tag not in ("meta", "a", "span", "li"):
            self._desc_n += 1
            desc = self._desc_n
            self.desc_blocks[desc] = []
        self.stack.append((tag, boiler, desc))
        if tag == "title" and not self.title:
            self.in_title = True
        if re.fullmatch(r"h[1-6]", tag):
            self._h = [int(tag[1]), []]
        if tag in ("strong", "b", "summary", "dt", "button") and not self._boiler():
            self._q = []

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self.jsonld.append("".join(self._ld))
            self._ld = None
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag == "title":
            self.in_title = False
        if self._h and tag == f"h{self._h[0]}":
            text = _clean("".join(self._h[1]))
            if text:
                boiler = self._boiler()
                self.headings.append((self._h[0], text, boiler))
                if not boiler:
                    self.sections.append({"level": self._h[0], "heading": text, "text": []})
            self._h = None
        if self._q is not None and tag in ("strong", "b", "summary", "dt", "button"):
            q = _clean("".join(self._q))
            if q.endswith("?") and 8 <= len(q) <= 200:
                self.strong_q.append(q)
            self._q = None
        if self._prop and tag:
            self.itemprops.setdefault(self._prop[0], _clean(self._prop[1]))
            self._prop = None
        if any(t == tag for t, _, _ in self.stack):     # close up to the matching open tag
            while self.stack:
                t, _, _ = self.stack.pop()
                if t == tag:
                    break

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
            return
        if self.in_title:
            self.title += data
            return
        if self.skip:
            return
        if self._prop is not None:
            self._prop[1] += data
        if self._h is not None:
            self._h[1].append(data)
            return
        if self._q is not None:
            self._q.append(data)
        if not data.strip() or self._boiler():
            return
        self.sections[-1]["text"].append(data)
        d = self._desc()
        if d:
            self.desc_blocks[d].append(data)


def _nodes(obj):
    """Every JSON-LD object with an @type, @graph and nesting included."""
    if isinstance(obj, list):
        for x in obj:
            yield from _nodes(x)
    elif isinstance(obj, dict):
        if "@type" in obj:
            yield obj
        for k, v in obj.items():
            if k != "@context":
                yield from _nodes(v)


def _types(node):
    t = node.get("@type")
    return [x for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)]


def _first(v):
    return v[0] if isinstance(v, list) and v else v


def _num(v):
    try:
        return float(str(_first(v)).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _structured(blocks):
    out = {"types": [], "errors": 0, "product": None, "faq": [], "breadcrumb": [], "raw": []}
    for b in blocks:
        try:
            data = json.loads(b.strip().rstrip(";"))
        except (ValueError, TypeError):
            out["errors"] += 1
            continue
        out["raw"].append(data)
        for node in _nodes(data):
            types = _types(node)
            out["types"] += [t for t in types if t not in out["types"]]
            if "Product" in types and out["product"] is None:
                offers = _first(node.get("offers")) or {}
                rating = node.get("aggregateRating") or {}
                reviews = node.get("review")
                images = node.get("image")
                brand = _first(node.get("brand"))
                out["product"] = {
                    "name": _clean(str(node.get("name") or "")),
                    "brand": _clean(str(brand.get("name") if isinstance(brand, dict) else brand or "")),
                    "price": _num(offers.get("price") or offers.get("lowPrice")) if isinstance(offers, dict) else None,
                    "currency": offers.get("priceCurrency", "") if isinstance(offers, dict) else "",
                    "availability": str(offers.get("availability", "")).rsplit("/", 1)[-1] if isinstance(offers, dict)
                    else "",
                    "rating": _num(rating.get("ratingValue")) if isinstance(rating, dict) else None,
                    "rating_count": _num(rating.get("reviewCount") or rating.get("ratingCount"))
                    if isinstance(rating, dict) else None,
                    "reviews": len(reviews) if isinstance(reviews, list) else (1 if isinstance(reviews, dict) else 0),
                    "images": len(images) if isinstance(images, list) else (1 if images else 0),
                    "gtin": str(node.get("gtin13") or node.get("gtin") or node.get("gtin8") or ""),
                    "description_words": words(str(node.get("description") or ""))}
            if "FAQPage" in types:
                for q in node.get("mainEntity") or []:
                    if isinstance(q, dict) and q.get("name"):
                        ans = q.get("acceptedAnswer") or {}
                        out["faq"].append((_clean(str(q["name"])),
                                           _clean(re.sub(r"<[^>]+>", " ", str(_first(ans).get("text", "")
                                                                              if isinstance(_first(ans), dict)
                                                                              else "")))))
            if "BreadcrumbList" in types and not out["breadcrumb"]:
                for el in node.get("itemListElement") or []:
                    if isinstance(el, dict):
                        item = el.get("item")
                        name = el.get("name") or (item.get("name") if isinstance(item, dict) else "")
                        if name:
                            out["breadcrumb"].append(_clean(str(name)))
    return out


def _norm_url(u):
    p = urllib.parse.urlsplit((u or "").strip())
    return f"{p.scheme.lower()}://{p.netloc.lower()}{p.path.rstrip('/')}"


def parse(html, url=""):
    p = _Parser()
    try:
        p.feed(html or "")
        p.close()
    except Exception:  # noqa: BLE001  (a broken page: keep what was read)
        pass
    sd = _structured(p.jsonld)
    canonical = next((l.get("href", "") for l in p.links if "canonical" in l.get("rel", "").lower().split()), "")
    if canonical and url:
        canonical = urllib.parse.urljoin(url, canonical)
    sections = []
    for s in p.sections:
        text = _clean(" ".join(s["text"]))
        if s["heading"] or text:
            sections.append({"level": s["level"], "heading": s["heading"], "text": text})
    main_text = " ".join(s["text"] for s in sections)
    descs = [_clean(" ".join(v)) for v in p.desc_blocks.values()]
    descs = [d for d in dict.fromkeys(descs) if words(d) >= 5]
    description = max(descs, key=words) if descs else ""
    folded_heads = [fold(s["heading"]) for s in sections if s["heading"]]
    folded_text = fold(main_text)
    found = {}
    for name, pattern in SECTIONS:
        rx = re.compile(pattern)
        found[name] = ("heading" if any(rx.search(h) for h in folded_heads)
                       else "in the text" if rx.search(folded_text) else "")
    faq = list(sd["faq"])
    if not faq:
        in_faq, seen = False, set()
        for s in sections:
            h = fold(s["heading"])
            if FAQ_HEADING.search(h):
                in_faq = True
                continue
            if s["heading"].endswith("?") or (in_faq and "?" in s["heading"]):
                if s["heading"] not in seen:
                    faq.append((s["heading"], s["text"][:400]))
                    seen.add(s["heading"])
        for q in p.strong_q:
            if q not in seen:
                faq.append((q, ""))
                seen.add(q)
    rating = (sd["product"] or {}).get("rating")
    rating_count = (sd["product"] or {}).get("rating_count")
    if rating is None and p.itemprops.get("ratingValue"):
        rating, rating_count = _num(p.itemprops.get("ratingValue")), _num(p.itemprops.get("reviewCount")
                                                                         or p.itemprops.get("ratingCount"))
    head_text = fold(p.title + " " + main_text[:3000])
    challenge = bool(re.search(r"just a moment|checking your browser|verify you are human|attention required|"
                               r"enable javascript and cookies|ddos protection", head_text)) and words(main_text) < 200
    return {
        "url": url, "read_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "title": _clean(p.title), "meta_description": _clean(p.meta.get("description", "")),
        "robots": p.meta.get("robots", ""), "canonical": canonical,
        "canonical_is_self": bool(canonical) and _norm_url(canonical) == _norm_url(url),
        "lang": p.lang, "hreflang": sum(1 for l in p.links if l.get("hreflang")),
        "h1": [t for lvl, t, _ in p.headings if lvl == 1],
        "headings": [(lvl, t) for lvl, t, boiler in p.headings if not boiler],
        "sections": sections, "description": description, "description_words": words(description),
        "words": words(main_text), "images": p.images,
        "structured": sd, "itemtypes": list(dict.fromkeys(p.itemtypes)),
        "rating": rating, "rating_count": rating_count, "faq": faq, "found": found, "challenge": challenge,
        "og_title": p.meta.get("og:title", ""),
    }


def our_url(rec):
    path = (rec.get("url_path") or "").strip().strip("/")
    if path:
        return SITE + path
    key = (rec.get("url_key") or "").strip()
    return f"{SITE}{key}.html" if key else ""
