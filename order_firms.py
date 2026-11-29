"""Suppliers (Stock and orders > Suppliers): who each product is ordered from.

Words (Stefan, 6 Nov 2026): brand <- producer <- supplier. The producer is the official one, shown on the website
(Magento's manufacturer). The supplier is the firm that delivers the product, the one Bio Mania orders from.

Rules (Stefan, 28 Oct and 6 Nov 2026, work log):
- A product's supplier is its producer's supplier unless it is set for the product itself. A product can have more
  than one supplier; it is then on each supplier's order list, marked "also from".
- The suppliers to choose from are the firms that delivered live products in WinMENTOR (receptions, every database),
  with Probios and BiotoBio counted as Healtion (Probios renamed itself Healtion in 2026), plus any name typed on the
  page.
- Who delivered last is only a check (Data health), never the rule.

Tables (Houston's own data; nothing is written to the store or to WinMENTOR). They keep the names they were created
with on 6 Nov ("firm" = supplier):
- order_firms: one row per supplier, with the WinMENTOR supplier names that count as it (receptions, column 4).
- order_producer_firms: producer (the manufacturer label, exactly as stored) -> supplier, one row per supplier: the
  suppliers of its products unless a product is set itself.
- order_product_firms: website SKU (exactly as stored) -> supplier, one row per supplier, for products set themselves.
  A single row with an empty supplier = set to no supplier.
The first use fills the suppliers and the producers' suppliers in once, from the map of 28 Oct (SEED_FIRMS,
SEED_PRODUCERS). Every later use adds any firm that delivered a live product and isn't a supplier yet.
"""
import json
import re
from collections import defaultdict
from contextlib import closing

import core
import winmentor as wm

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS order_firms (firm TEXT PRIMARY KEY, suppliers TEXT, note TEXT, saved_at TEXT)",
    """CREATE TABLE IF NOT EXISTS order_producer_firms (producer TEXT, firm TEXT, saved_at TEXT,
        PRIMARY KEY (producer, firm))""",
    """CREATE TABLE IF NOT EXISTS order_product_firms (raw_sku TEXT, firm TEXT, saved_at TEXT,
        PRIMARY KEY (raw_sku, firm))""",
]
TABLE_NOTES = {
    "order_firms": "Ordering: the suppliers Bio Mania orders from (Stock and orders > Suppliers); 'firm' = supplier. "
                   "suppliers = JSON list of the WinMENTOR supplier names (receptions c4) that count as it, e.g. "
                   "Probios and BiotoBio as Healtion. A name typed on the page has an empty list.",
    "order_producer_firms": "Ordering: producer (website manufacturer label, exactly as stored) -> supplier, one row "
                            "per supplier: the suppliers of its products unless a product is set itself.",
    "order_product_firms": "Ordering: products whose suppliers are set themselves (website SKU exactly as stored) -> "
                           "supplier, one row per supplier; one row with an empty supplier = no supplier. Products "
                           "without rows follow their producer.",
}
SEEDED = "order_map_seeded"          # settings key: the map of 28 Oct has been filled in once

# The map of 28 Oct 2026 (work log, "Ordering (step 4): who we order from"): suppliers with words that pick their
# WinMENTOR names; producers by the start of their label (letters and digits only).
SEED_FIRMS = [("Healtion", ("HEALTION", "PROBIOS", "BIOTOBIO")), ("Pierpaoli", ("PIERPAOLI",)),
              ("Abafoods", ("ABAFOODS",)), ("A.S.T.R.A", ("ASTRABIO",)), ("CLECA", ("CLECA",)),
              ("Sysmed", ("SYSMED",))]
SEED_PRODUCERS = [("BV&FdL", "Healtion"), ("La Finestra", "Healtion"), ("Taste of Nature", "Healtion"),
                  ("FZ Organic", "Healtion"), ("Fior di Lot", "Healtion"), ("Gino Girolomoni", "Healtion"),
                  ("Pierpaoli", "Pierpaoli"), ("ABAFOODS", "Abafoods"), ("A.S.T.R.A Bio", "A.S.T.R.A"),
                  ("CLECA", "CLECA"), ("Frenchtop", "Sysmed")]


# --- small helpers ------------------------------------------------------------------------------
def _key(text):
    """Letters and digits only, upper case: 'A.S.T.R.A Bio, Italia' -> 'ASTRABIOITALIA'."""
    return re.sub(r"[^0-9A-Z]", "", (text or "").upper())


def norm_supplier(name):
    """A WinMENTOR supplier name as compared: upper case, single spaces."""
    return " ".join((name or "").upper().split())


def _company_key(name):
    """First word of a company name, letters and digits only (as health._company_key)."""
    words = re.sub(r"[^0-9A-Z ]", "", (name or "").upper()).split()
    return words[0] if words else ""


def _has(c, name):
    return c.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone() is not None


def _names(text):
    try:
        names = json.loads(text or "[]")
    except ValueError:
        return []
    return [n for n in names if isinstance(n, str) and n.strip()]


# --- tables, the first fill, new delivery firms --------------------------------------------------------
def ensure(c):
    """Create (or bring up to date) the tables, fill in the map of 28 Oct once, and add any firm that delivered a live
    product and isn't a supplier yet. Runs on the caller's connection and inside its transaction."""
    for sql in SCHEMA:
        c.execute(sql)
    pk = [r[1] for r in c.execute("PRAGMA table_info(order_producer_firms)") if r[5]]
    if pk == ["producer"]:                  # 6 Nov first version: one supplier per producer -> one row per supplier
        c.execute("ALTER TABLE order_producer_firms RENAME TO order_producer_firms_v1")
        c.execute(SCHEMA[1])
        c.execute("INSERT INTO order_producer_firms SELECT producer, firm, saved_at FROM order_producer_firms_v1 "
                  "WHERE COALESCE(firm, '') <> ''")
        c.execute("DROP TABLE order_producer_firms_v1")
    c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    if not (c.execute("SELECT 1 FROM settings WHERE key = ?", (SEEDED,)).fetchone() or
            c.execute("SELECT 1 FROM order_firms LIMIT 1").fetchone()):
        _seed(c)
        c.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (SEEDED, core.now()))
    _add_delivery_firms(c)


def _seed(c):
    now = core.now()
    names = sorted({(n or "").strip() for (n,) in c.execute("SELECT DISTINCT c4 FROM wm_receptions")} - {""}) \
        if _has(c, "wm_receptions") else []
    for firm, words in SEED_FIRMS:
        mine = [n for n in names if any(w in _key(n) for w in words)]
        c.execute("INSERT OR IGNORE INTO order_firms VALUES (?, ?, ?, ?)",
                  (firm, json.dumps(mine, ensure_ascii=False), "", now))
    labels = set()
    if _has(c, "attribute_options"):
        labels |= {lab for (lab,) in c.execute("SELECT label FROM attribute_options WHERE code = 'manufacturer'")
                   if lab}
    if _has(c, "health_products"):
        labels |= {p for (p,) in c.execute("SELECT DISTINCT producer FROM health_products") if p}
    for label in sorted(labels):
        firm = next((f for start, f in SEED_PRODUCERS if _key(label).startswith(_key(start))), None)
        if firm:
            c.execute("INSERT OR IGNORE INTO order_producer_firms VALUES (?, ?, ?)", (label, firm, now))


def _add_delivery_firms(c):
    """Every WinMENTOR supplier that delivered a product now live on the website, in any database, is a supplier to
    choose from: its own name unless it already counts as one (Probios and BiotoBio as Healtion)."""
    if not (_has(c, "wm_receptions") and _has(c, "health_products")):
        return
    covered = {norm_supplier(s) for (sup,) in c.execute("SELECT suppliers FROM order_firms") for s in _names(sup)}
    taken = {norm_supplier(f) for (f,) in c.execute("SELECT firm FROM order_firms")}
    found = c.execute("SELECT DISTINCT TRIM(c4) FROM wm_receptions WHERE TRIM(c8) IN "
                      "(SELECT wm_code FROM health_products WHERE COALESCE(wm_code, '') <> '')").fetchall()
    for (name,) in found:
        if name and norm_supplier(name) not in covered and norm_supplier(name) not in taken:
            c.execute("INSERT INTO order_firms VALUES (?, ?, '', ?)", (name, json.dumps([name], ensure_ascii=False),
                                                                      core.now()))
            covered.add(norm_supplier(name))


def connect():
    """Houston's database with the supplier tables ready. The MCP server (read-only) gets them only if they exist."""
    c = wm.connect()
    if not core.READ_ONLY:
        ensure(c)
        c.commit()
    return c


# --- the map -----------------------------------------------------------------------------------------
class FirmMap:
    """firms: {supplier: WinMENTOR names}; producers: {producer label: [suppliers]};
    products: {website SKU as stored: [suppliers]} for products set themselves ('' = set to none)."""

    def __init__(self, firms, producers, products):
        self.firms = firms
        self.producers = producers
        self.products = products
        self._by_supplier = {norm_supplier(s): f for f, names in firms.items() for s in names}

    def producer_suppliers(self, producer):
        return list(self.producers.get(producer or "", []))

    def firms_for(self, raw_sku, producer):
        """A website product's suppliers: set for the product itself, else its producer's; [] when neither."""
        if raw_sku in self.products:
            return [f for f in self.products[raw_sku] if f]
        return self.producer_suppliers(producer)

    def firm_of(self, supplier):
        """The supplier a WinMENTOR supplier name counts as, or None."""
        return self._by_supplier.get(norm_supplier(supplier))

    def names(self):
        """Every supplier, alphabetically."""
        return sorted(self.firms, key=str.lower)


def load(c):
    firms = {f: _names(s) for f, s in c.execute("SELECT firm, suppliers FROM order_firms")}
    producers, products = defaultdict(list), defaultdict(list)
    for producer, firm in c.execute("SELECT producer, firm FROM order_producer_firms ORDER BY producer, rowid"):
        if firm and firm not in producers[producer]:
            producers[producer].append(firm)
    for sku, firm in c.execute("SELECT raw_sku, firm FROM order_product_firms ORDER BY raw_sku, rowid"):
        if (firm or "") not in products[sku]:
            products[sku].append(firm or "")
    return FirmMap(firms, dict(producers), dict(products))


def load_quietly(c):
    """The map for Data health, read on health's own connection inside its run (filled in first if needed).
    None when it can't be read: the check then compares producer and last delivery by name, as before."""
    if not _has(c, "order_firms") and core.READ_ONLY:
        return None
    try:
        c.execute("SAVEPOINT order_firms_map")
    except Exception:                                    # noqa: BLE001
        return None
    try:
        if not core.READ_ONLY:
            ensure(c)
        m = load(c)
    except Exception:                                    # noqa: BLE001  (Data health must still run)
        c.execute("ROLLBACK TO order_firms_map")
        c.execute("RELEASE order_firms_map")
        return None
    c.execute("RELEASE order_firms_map")
    return m


def mismatch(m, r):
    """Data health's check 'Supplier isn't who delivered last': the problem text for one product, or None.
    r is a health_products row (raw_sku, producer, supplier = who delivered last, last_delivery)."""
    supplier, day = r.get("supplier") or "", r.get("last_delivery") or ""
    if not supplier:
        return None                                  # 'No delivery found' covers it
    if m is None:                                    # the map couldn't be read: the old comparison by first word
        if r.get("producer") and _company_key(r["producer"]) != _company_key(supplier):
            return f"Producer on the website: {r['producer']}; last delivered by {supplier} on {day}"
        return None
    firms = m.firms_for(r.get("raw_sku"), r.get("producer"))
    if not firms:
        return f"No supplier set; last delivered by {supplier} on {day}"
    got = m.firm_of(supplier)
    if got in firms:
        return None
    return (f"Supplier: {' and '.join(firms)}; last delivered by {supplier}" +
            (f" ({got})" if got and got != supplier else "") + f" on {day}")


# --- changes from the Suppliers page --------------------------------------------------------------------
def _known(c, names, now):
    """The suppliers as named in Houston: a typed name that matches one (any case) takes its spelling; a new one is
    added."""
    by_norm = {norm_supplier(f): f for (f,) in c.execute("SELECT firm FROM order_firms")}
    out = []
    for n in names:
        n = " ".join((n or "").split())
        if not n:
            continue
        if norm_supplier(n) not in by_norm:
            c.execute("INSERT INTO order_firms VALUES (?, '[]', '', ?)", (n, now))
            by_norm[norm_supplier(n)] = n
        if by_norm[norm_supplier(n)] not in out:
            out.append(by_norm[norm_supplier(n)])
    return out


def set_product_suppliers(changes):
    """{website SKU as stored: (suppliers, producer)}. The same suppliers as its producer's = it follows the producer
    again; none = set to no supplier."""
    now = core.now()
    with closing(connect()) as c, c:
        m = load(c)
        for raw_sku, (names, producer) in changes.items():
            names = _known(c, names, now)
            c.execute("DELETE FROM order_product_firms WHERE raw_sku = ?", (raw_sku,))
            if sorted(names) == sorted(m.producer_suppliers(producer)):
                continue
            for f in names or [""]:
                c.execute("INSERT INTO order_product_firms VALUES (?, ?, ?)", (raw_sku, f, now))


def set_producer_suppliers(changes, products):
    """Bulk edit: {producer label: suppliers}. Each producer gets those suppliers, and so does every one of its live
    products (products: health_products rows), including ones set before. Returns how many products changed hands."""
    now = core.now()
    moved = 0
    with closing(connect()) as c, c:
        for producer, names in changes.items():
            names = _known(c, names, now)
            c.execute("DELETE FROM order_producer_firms WHERE producer = ?", (producer,))
            for f in names:
                c.execute("INSERT INTO order_producer_firms VALUES (?, ?, ?)", (producer, f, now))
            skus = [p["raw_sku"] for p in products if (p.get("producer") or "") == producer]
            for sku in skus:
                c.execute("DELETE FROM order_product_firms WHERE raw_sku = ?", (sku,))
            moved += len(skus)
    return moved
