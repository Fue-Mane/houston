"""Sales > Website: the section "Orders from social media". Data from social_orders.py."""
import datetime

import streamlit as st

import social_orders as so

LEI = st.column_config.NumberColumn(format="%,.2f")
NUM = st.column_config.NumberColumn(format="%,.0f")


def _days(first, last):
    """Months 'yyyy_MM' -> first and last day."""
    a = datetime.date(int(first[:4]), int(first[5:]), 1)
    b = datetime.date(int(last[:4]), int(last[5:]), 1)
    b = (b.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
    return a, b


def section(first, last):
    st.markdown("**Orders from social media**")
    info = so.status()
    if not info["ready"]:
        st.caption("Not pulled yet: press Update from Google on Google Analytics → Data and pulls. It fills this "
                   "from about 16 months back.")
        return
    a, b = _days(first, last)
    df = so.load(a, b)
    if df.empty:
        st.caption("No website orders in these months. Update the website orders in the sidebar.")
        return
    st.dataframe(so.by_month(df), hide_index=True,
                 column_config={"Website orders": NUM, "Seen by Google Analytics": NUM,
                                "Bought in a visit from social": NUM, "First came from social, bought later": NUM,
                                "Lei from social (with VAT)": LEI})
    orders = so.social_orders(df)
    if not orders.empty:
        st.dataframe(orders, hide_index=True, column_config={"Lei with VAT": LEI})
    st.caption(f"Website orders (complete or closed) matched by order number to Google Analytics, which holds orders "
               f"up to {datetime.date.fromisoformat(info['ga4_last']):%d %b %Y}. **Bought in a visit from social:** "
               "the visit that ended in the order came from Instagram, Facebook, TikTok or a tagged social link. "
               "**First came from social, bought later:** the buyer's first visit came from social, the order came "
               "another way (typed the address, Google...). A floor: Google Analytics misses some orders, and it "
               "can't see people who never clicked a social link.")
