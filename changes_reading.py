"""Did our changes work (Product Analysis, brief item 12): one reading per change that touched a product.

- The changes: Houston's pushes and the changes made by hand, whole-site entries included (hand_changes.for_product),
  one event per day.
- The clock starts at Google's first visit after the change (url_inspection), never at the change date: a new name,
  title or description shows in Google only once Google has re-read the page.
- Baseline: the product page's weekly average over the 8 full weeks (Monday to Sunday) before the week of the change.
  Result: its weekly average over the 8 full weeks after the week of Google's first visit. With fewer than 8 so
  far, the reading is provisional and says how many.
- Alongside: the same weeks a year earlier (52 weeks back), for the season.
- Marks (brief, 30 Oct 2026): impressions +1,000 over the 8 weeks (+125 a week) for a big product (more than 75 a
  week before the change: the brief's "more than 150 in two weeks"), doubled for the rest; CTR 2 points better,
  judged only when both periods have 200 impressions or more; position 2 places better on the main search.
- Mixed: another change on the same product, or a site-wide one, inside the reading's weeks.
- Weeks Search Console doesn't hold (23 Jun - 8 Sep 2026) are left out of the averages, and counted.
Accepted (brief): small effects won't show; the A/A test of 30 Oct put the noise at about +33%.
"""
import datetime
from contextlib import closing

import core
import product_blocks as pb
import search_data as sd
import url_inspection as ui

WEEKS = 8
YEAR = datetime.timedelta(days=364)
BIG = 75                 # impressions a week before the change
BIG_GAIN = 125           # +1,000 over 8 weeks
CTR_MIN = 200            # impressions in each period before CTR is judged
CTR_GAIN = 2.0           # points
POSITION_GAIN = 2.0      # places, on the main search


def _monday(d):
    return d - datetime.timedelta(days=d.weekday())


def events(sku):
    """The changes that touched a product, one per day, newest first: [{'day', 'when' (local datetime), 'sources',
    'types', 'what', 'prediction'}]. A push's time is its push time; a change by hand counts from the end of its day,
    because its hour isn't known."""
    import hand_changes
    df = hand_changes.for_product(sku)
    if df.empty:
        return []
    out = []
    with closing(core.connect()) as c:
        has_log = bool(c.execute("SELECT 1 FROM sqlite_master WHERE name = 'change_log'").fetchone())
        for day, g in df.groupby("day", sort=False):
            when = datetime.datetime.fromisoformat(f"{day} 23:59:59")
            if has_log and (g["source"] == "Houston push").all():
                t = c.execute("SELECT MAX(pushed_at) FROM change_log WHERE target = ? AND substr(pushed_at, 1, 10) = ?",
                              (sku, day)).fetchone()[0]
                if t:
                    when = datetime.datetime.fromisoformat(t[:19])
            out.append({"day": datetime.date.fromisoformat(day), "when": when,
                        "sources": ", ".join(dict.fromkeys(g["source"])),
                        "types": ", ".join(dict.fromkeys(x for t in g["types"] for x in str(t).split(", ") if x)),
                        "what": "; ".join(dict.fromkeys(str(w) for w in g["what"] if w)),
                        "prediction": next((p for p in g["prediction"] if p), "")})
    return sorted(out, key=lambda e: e["when"], reverse=True)


def _weeks(c, prop, ids, qid, mondays):
    """Per week: impressions, clicks, main-search impressions and position-weighted sum, held (all 7 days)."""
    if not mondays:
        return []
    a, b = mondays[0], mondays[-1] + datetime.timedelta(days=6)
    held = {d for (d,) in c.execute("SELECT date FROM gsc_totals WHERE property = ? AND date BETWEEN ? AND ?",
                                    (prop, a.isoformat(), b.isoformat()))}
    pid = sd._prop_id(c, prop)
    marks = ",".join("?" * len(ids))
    page = {}
    for day, impr, clicks in c.execute(f"SELECT date, SUM(impressions), SUM(clicks) FROM gsc_pages_c WHERE prop = ? "
                                       f"AND page IN ({marks}) AND date BETWEEN ? AND ? GROUP BY date",
                                       (pid, *ids, a.isoformat(), b.isoformat())):
        w = page.setdefault(_monday(datetime.date.fromisoformat(day)), [0, 0])
        w[0] += impr or 0
        w[1] += clicks or 0
    main = {}
    if qid is not None:
        for day, impr, px in c.execute(f"SELECT date, SUM(impressions), SUM(position * impressions) FROM gsc_queries_c "
                                       f"WHERE prop = ? AND query = ? AND page IN ({marks}) AND date BETWEEN ? AND ? "
                                       f"GROUP BY date", (pid, qid, *ids, a.isoformat(), b.isoformat())):
            w = main.setdefault(_monday(datetime.date.fromisoformat(day)), [0, 0.0])
            w[0] += impr or 0
            w[1] += px or 0.0
    out = []
    for m in mondays:
        days = {(m + datetime.timedelta(days=i)).isoformat() for i in range(7)}
        out.append({"week": m, "held": days <= held, "impressions": page.get(m, [0, 0])[0],
                    "clicks": page.get(m, [0, 0])[1], "main_impr": main.get(m, [0, 0.0])[0],
                    "main_px": main.get(m, [0, 0.0])[1]})
    return out


def _summary(weeks):
    held = [w for w in weeks if w["held"]]
    n = len(held)
    impr = sum(w["impressions"] for w in held)
    clicks = sum(w["clicks"] for w in held)
    mi = sum(w["main_impr"] for w in held)
    return {"weeks": n, "impressions_total": impr, "impressions": impr / n if n else None,
            "clicks": clicks / n if n else None, "ctr": clicks / impr * 100 if impr else None,
            "position": sum(w["main_px"] for w in held) / mi if mi else None}


def _marks(before, after, full):
    """{'impressions' | 'ctr' | 'position': 'Win' | 'No win' | 'Not judged'}; 'provisional' when under 8 weeks."""
    out = {}
    b, a = before.get("impressions"), after.get("impressions")
    if b is None or a is None:
        out["impressions"] = "Not judged"
    elif b > BIG:
        out["impressions"] = "Win" if a - b >= BIG_GAIN else "No win"
    else:
        out["impressions"] = "Win" if a >= 2 * b and a - b >= 1 else "No win"
    if before.get("impressions_total", 0) >= CTR_MIN and after.get("impressions_total", 0) >= CTR_MIN \
            and before.get("ctr") is not None and after.get("ctr") is not None:
        out["ctr"] = "Win" if after["ctr"] - before["ctr"] >= CTR_GAIN else "No win"
    else:
        out["ctr"] = "Not judged"
    if before.get("position") is not None and after.get("position") is not None:
        out["position"] = "Win" if before["position"] - after["position"] >= POSITION_GAIN else "No win"
    else:
        out["position"] = "Not judged"
    out["provisional"] = not full
    return out


def reading(prop, sku, event, all_events, today=None):
    """The reading of one change. Returns a dict: visit (local datetime or None), main search, before / after /
    before_year / after_year summaries, weeks, marks, mixed (the other changes inside the weeks)."""
    today = today or datetime.date.today()
    f = pb.product_facts(sku)
    change_week = _monday(event["day"])
    base = [change_week - datetime.timedelta(days=7 * (WEEKS - i)) for i in range(WEEKS)]
    visit = ui.first_visit_after(sku, event["when"])
    after = []
    if visit:
        first = _monday(visit.date()) + datetime.timedelta(days=7)
        last_full = _monday(today) - datetime.timedelta(days=7)      # the newest week that has ended
        after = [first + datetime.timedelta(days=7 * i) for i in range(WEEKS)
                 if first + datetime.timedelta(days=7 * i) <= last_full]
    end = (after[-1] + datetime.timedelta(days=6)) if after else (today if visit else event["day"])
    mains = pb.main_searches(prop, sku, base[0], max(end, base[-1] + datetime.timedelta(days=6)), n=1)
    main = mains[0][0] if mains else None
    with closing(core.connect()) as c:
        ids = sd._page_ids(c, sd.page_urls(f["url_key"])) or [-1]
        qid = None
        if main:
            row = c.execute("SELECT id FROM dict WHERE kind = 'gsc_query' AND value = ?", (main,)).fetchone()
            qid = row[0] if row else None
        before_s = _summary(_weeks(c, prop, ids, qid, base))
        after_s = _summary(_weeks(c, prop, ids, qid, after))
        before_y = _summary(_weeks(c, prop, ids, qid, [w - YEAR for w in base]))
        after_y = _summary(_weeks(c, prop, ids, qid, [w - YEAR for w in after]))
    window_end = (after[-1] + datetime.timedelta(days=6)) if after else today
    mixed = [e for e in all_events if e is not event and base[0] <= e["day"] <= window_end]
    return {"visit": visit, "main": main, "base_weeks": base, "after_weeks": after, "before": before_s,
            "after": after_s, "before_year": before_y, "after_year": after_y,
            "marks": _marks(before_s, after_s, len(after) >= WEEKS) if after else None, "mixed": mixed}
