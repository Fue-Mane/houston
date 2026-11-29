"""Orders from social media, for Sales > Website. Read-only; no Streamlit code here.

Google Analytics records every purchase with the order number (transaction ID) and where that visit came from.
The Analytics Update pulls two reports for it (google_ga.py):
- ga4_transactions: per day and order, the channel, source, medium and campaign of the visit that bought.
- ga4_transactions_first: per day and order, the channel and source of the buyer's first ever visit.
Here they are matched to the store's real orders (mg_orders, status complete or closed) by order number.

Two ways an order counts as coming from social media (Instagram, Facebook, TikTok, ...):
- Bought in a visit from social: the visit that ended in the order came from a social site or a tagged social link.
- First came from social: the buyer's first visit came from social, and they bought later through another route
  (typed the address, Google, ...).
Limits: Google Analytics misses part of the orders (about 1 in 5 in Jul-Sep 2026), and it can't see people who
watched a video and came to the site without ever clicking a social link. So these counts are a floor.
"""
import datetime
from contextlib import closing

import pandas as pd

import core

SOCIAL_CHANNELS = {"Organic Social", "Paid Social"}
REAL = ("complete", "closed")

TABLE_NOTES = {
    "ga4_transactions": "GA4, one row per day, order (transaction_id = the shop's order number) and the visit that "
                        "bought: channel (sessionDefaultChannelGroup), source, medium, campaign; purchases and "
                        "revenue (lei with VAT). Sales > Website uses it for orders from social media.",
    "ga4_transactions_first": "GA4, one row per day and order with the channel and source of the buyer's first "
                              "ever visit (firstUserDefaultChannelGroup, firstUserSource).",
}


def platform(source):
    s = (source or "").lower()
    if "instagram" in s or s in ("ig", "l.instagram.com"):
        return "Instagram"
    if "facebook" in s or s in ("fb", "m.facebook.com", "lm.facebook.com", "l.facebook.com"):
        return "Facebook"
    if "tiktok" in s:
        return "TikTok"
    if "youtube" in s:
        return "YouTube"
    if "pinterest" in s:
        return "Pinterest"
    return ""


def is_social(channel, source, medium=""):
    return (channel or "") in SOCIAL_CHANNELS or (medium or "").lower() == "social" or bool(platform(source))


def _order_id(t):
    return str(t or "").strip().lstrip("#").strip()


def _read(sql, params=()):
    with closing(core.connect()) as c:
        try:
            return pd.read_sql_query(sql, c, params=params)
        except Exception as e:                       # noqa: BLE001  (a table not pulled yet)
            if not core.missing_table(e) and "no such table" not in str(e):   # pandas wraps sqlite's error
                raise
            return pd.DataFrame()


def status():
    """{'ga4_last': last day of transactions held or None, 'ready': bool}."""
    df = _read("SELECT MAX(date) AS d FROM ga4_transactions")
    last = None if df.empty else df["d"].iloc[0]
    return {"ga4_last": last, "ready": bool(last)}


def load(first_day, last_day):
    """The shop's real website orders placed first_day..last_day (Romanian days), each with what Google Analytics
    says about it. DataFrame: order, placed_on, month, total (lei with VAT), seen, social_visit, first_social,
    platform, came_via, campaign, first_from."""
    a, b = first_day.isoformat(), last_day.isoformat()
    orders = _read("SELECT increment_id AS ord, placed_on, grand_total AS total FROM mg_orders "
                   f"WHERE status IN {REAL} AND placed_on BETWEEN ? AND ? ORDER BY placed_on", (a, b))
    if orders.empty:
        return orders
    pad_a = (first_day - datetime.timedelta(days=3)).isoformat()
    pad_b = (last_day + datetime.timedelta(days=3)).isoformat()
    tx = _read("SELECT transaction_id, channel, source, medium, campaign FROM ga4_transactions "
               "WHERE date BETWEEN ? AND ?", (pad_a, pad_b))
    fx = _read("SELECT transaction_id, first_channel, first_source FROM ga4_transactions_first "
               "WHERE date BETWEEN ? AND ?", (pad_a, pad_b))
    visit, first = {}, {}
    for t, ch, src, med, camp in (tx.itertuples(index=False) if not tx.empty else []):
        key = _order_id(t)
        old = visit.get(key)
        social = is_social(ch, src, med)
        if old is None or (social and not old["social"]):     # one order, several rows: a social one wins
            visit[key] = {"social": social, "platform": platform(src) or ("Social" if social else ""),
                          "via": f"{src} / {med}", "campaign": "" if str(camp).startswith("(") else camp}
    for t, ch, src in (fx.itertuples(index=False) if not fx.empty else []):
        key = _order_id(t)
        if is_social(ch, src) or key not in first:
            first[key] = {"social": is_social(ch, src), "from": platform(src) or src}
    rows = []
    for o, day, total in orders.itertuples(index=False):
        v, f = visit.get(_order_id(o)), first.get(_order_id(o))
        social_visit = bool(v and v["social"])
        first_social = bool(f and f["social"]) and not social_visit
        rows.append({"order": o, "placed_on": day, "month": day[:7].replace("-", "_"), "total": total,
                     "seen": v is not None, "social_visit": social_visit, "first_social": first_social,
                     "platform": (v["platform"] if social_visit else (f["from"] if first_social else "")),
                     "came_via": v["via"] if v else "", "campaign": v["campaign"] if v else "",
                     "first_from": f["from"] if f else ""})
    return pd.DataFrame(rows)


def by_month(df):
    """Per month: website orders, seen by Google Analytics, from social (both ways) and their lei; with a Total."""
    if df.empty:
        return df
    d = df.assign(social_total=df["total"].where(df["social_visit"] | df["first_social"], 0.0))
    g = d.groupby("month")
    out = pd.DataFrame({
        "Website orders": g.size(),
        "Seen by Google Analytics": g["seen"].sum(),
        "Bought in a visit from social": g["social_visit"].sum(),
        "First came from social, bought later": g["first_social"].sum(),
        "Lei from social (with VAT)": g["social_total"].sum()})
    out.loc["Total"] = out.sum()
    out = out.reset_index().rename(columns={"month": "Month"})
    return out


def social_orders(df):
    """The orders that count as coming from social, newest first."""
    if df.empty:
        return df
    d = df[df["social_visit"] | df["first_social"]].sort_values("placed_on", ascending=False)
    return pd.DataFrame({"Day": d["placed_on"], "Order": d["order"], "Lei with VAT": d["total"],
                         "From": d["platform"],
                         "How": ["Bought in a visit from social" if s else "First came from social, bought later"
                                 for s in d["social_visit"]],
                         "Visit that bought": d["came_via"], "Campaign": d["campaign"]})
