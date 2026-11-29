"""How Google showed a product page, by Search Console result type (search_types.py): one sentence in The chain tab,
under the cards, for the same weeks as the cards (moved there from SEO quality on 4 Nov 2026, Stefan). The
Overview list of pages shown in product boxes was dropped the same day: product boxes showed the whole site 97 times
from 9 Sep to 1 Nov 2026."""
import streamlit as st

import analysis
import search_types as stypes


def _share(part, whole):
    return part / whole * 100 if whole else 0.0


def _pct(v):
    return "0%" if v == 0 else "under 1%" if v < 1 else f"{v:.0f}%"


def _shares(res):
    t = res["total"]["impressions"]
    b = _share(res["types"].get(stypes.BOXES, {}).get("impressions", 0), t)
    s = _share(res["types"].get(stypes.SNIPPETS, {}).get("impressions", 0), t)
    return t, b, s


def sentence(now, before):
    """The sentence for The chain, or None when there is nothing to say."""
    t, b, s = _shares(now)
    if not t:
        return None
    rest = max(0.0, 100 - b - s)          # one showing can count in both types, so "no type" is at least this
    text = (f"**How Google showed the page in these weeks:** {_pct(b)} of the {t:,} showings in product boxes, "
            f"{_pct(s)} as a result with price or rating, and at least {_pct(rest)} with no result type: plain "
            "results, or links inside a panel such as the knowledge panel.")
    t0, b0, s0 = _shares(before)
    if before["held"] and t0:
        text += f" A year earlier: {_pct(b0)} in product boxes, {_pct(s0)} with price or rating."
    return text


def in_chain(rec, notes):
    """Under the chain's cards: the share of the page's showings by result type, for the chain's weeks."""
    prop = analysis.default_property()
    if not prop:
        return
    now = stypes.for_page(prop, rec, notes["from"], notes["to"])
    if not now["held"]:
        st.caption("How Google showed the page comes with the Update on Google → Google Search Console.")
        return
    before = stypes.for_page(prop, rec, notes["from_before"], notes["to_before"])
    text = sentence(now, before)
    if text:
        st.markdown(text)
        st.caption("Search Console result types. Search Console gives a link inside a panel or box the panel's place "
                   "on the page, which is how a page can have a good average position and few clicks.")


def shown_as(sku, rec):
    """Moved to The chain (in_chain). Kept so an older views_blocks.py still runs."""
    return


def boxes_list(prop, start, end):
    """Dropped from the Overview on 4 Nov 2026. Kept so an older views_analysis.py still runs."""
    return
