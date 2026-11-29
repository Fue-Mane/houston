"""Marketing > Instagram and Marketing > Tracked links. Data comes from instagram.py; this file only shows it.

Every time chart is Plotly: hovering draws a vertical line and lists every value at that point, and the buttons
above it (7d, 28d, 3m, 6m, All) or dragging on it pick the timeframe (Stefan, 15 Nov 2026: no fixed charts).

Instagram tabs:
- Account: views and reach per day; who was reached (followers or not); followers with follows and unfollows
  under them; the followers' ages, gender, cities and countries.
- Posts: views per post with each post's cover under its bar; Reels compared (views, average watch time, skipped
  in the first 3 seconds, interactions per 1,000 reached; views since posting); the list of posts, where a click
  opens the post window to set whose it is and which products it shows.
Tracked links: pick a product, the platform and the video, get the tagged link to paste.
"""
import datetime
import re
import unicodedata

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import instagram as ig

GREEN, DARK_GREEN, GREY, RED = "#2fb36b", "#1f7a4d", "#8b8f98", "#e5484d"
PARTS = {"Likes": "#2fb36b", "Comments": "#4c8dff", "Shares": "#f2a93b", "Saves": "#a86bd9"}
NUM = st.column_config.NumberColumn(format="%,.0f")
CONFIG = {"displayModeBar": False}          # drag on a chart to zoom, double-click to go back
RANGES = [dict(count=7, label="7d", step="day", stepmode="backward"),
          dict(count=28, label="28d", step="day", stepmode="backward"),
          dict(count=3, label="3m", step="month", stepmode="backward"),
          dict(count=6, label="6m", step="month", stepmode="backward"),
          dict(label="All", step="all")]
COUNTRIES = {"RO": "Romania", "MD": "Moldova", "DE": "Germany", "IT": "Italy", "GB": "United Kingdom", "ES": "Spain",
             "FR": "France", "AT": "Austria", "US": "United States", "BE": "Belgium", "GR": "Greece", "NL": "Netherlands",
             "HU": "Hungary", "CH": "Switzerland", "IE": "Ireland", "NG": "Nigeria", "IN": "India", "TR": "Turkey"}
GENDERS = {"F": "Women", "M": "Men", "U": "Not given"}
OWNER = f"{ig.CREATOR}'s"


# --- shared chart pieces ------------------------------------------------------------------------------------------
def _time_chart(fig, height, start=None, slider=True):
    """The common look of a time chart: vertical hover line with every value, timeframe buttons, drag to zoom."""
    fig.update_layout(height=height, hovermode="x unified", margin=dict(l=8, r=8, t=56, b=8), bargap=0.15,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None))
    fig.update_xaxes(showspikes=True, spikemode="across", spikesnap="cursor", spikethickness=1, spikedash="solid",
                     spikecolor=GREY, hoverformat="%a %d %b %Y")
    fig.update_yaxes(tickformat=",d")
    fig.update_layout(xaxis=dict(rangeselector=dict(buttons=RANGES, x=0, xanchor="left", y=1.02, yanchor="bottom",
                                                    bgcolor="rgba(127,127,127,0.12)", activecolor="rgba(47,179,107,0.45)",
                                                    font=dict(size=11)),
                                 rangeslider=dict(visible=slider, thickness=0.07), type="date"))
    if start is not None:
        end = ig.today_ro()
        fig.update_xaxes(range=[start.isoformat(), end.isoformat()])
    return fig


def _creator_line(fig, yrefs=("y",)):
    """A thin dashed line on the creator's first day, named at the top. Not part of the hover."""
    start = ig.creator_start()
    if not start:
        return
    for y in yrefs:
        fig.add_shape(type="line", x0=start.isoformat(), x1=start.isoformat(), y0=0, y1=1, xref="x",
                      yref=f"{y} domain", line=dict(color=GREEN, width=1, dash="dot"))
    fig.add_annotation(x=start.isoformat(), y=1, xref="x", yref="y domain", text=ig.CREATOR, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(size=11, color=GREEN))


def _show(fig, key):
    st.plotly_chart(fig, width="stretch", config=CONFIG, key=key)


def _start_default():
    """Charts open on the last 3 months; the buttons and the slider widen or narrow it."""
    return ig.today_ro() - datetime.timedelta(days=90)


# --- top of the page -----------------------------------------------------------------------------------------------
def _top():
    tok = ig.token_status()
    last = ig.last_pull()
    fc = ig.counts("instagram")
    a, b, c, d = st.columns([1, 1, 1, 1.2])
    if not fc.empty:
        a.metric("Followers", f"{int(fc.iloc[-1]['followers']):,}")
    if last:
        when = datetime.datetime.fromisoformat(str(last["pulled_at"]))
        b.metric(f"Last Update · {when:%d %b}", f"{when:%H:%M}")
    else:
        b.metric("Last Update", "never")
    c.metric("Token days left", f"{tok['days_left']}",
             help=f"Houston's key to Instagram. It is valid for 60 days; each Update renews it once it is a week "
                  f"old, so it should never run out. This is how many days are left if it stopped being renewed: "
                  f"it expires on {tok['expires_at']:%d %b %Y}. The key is kept in {ig.TOKEN_FILE.name} and is never "
                  f"shown.")
    if d.button("Update from Instagram", type="primary", width="stretch", key="ig_update"):
        bar = st.progress(0.0, "Starting")
        try:
            res = ig.pull(progress=lambda f, t: bar.progress(min(max(float(f), 0.0), 1.0), t))
        except ig.IgError as e:
            res = {"stopped": str(e), "failed": True}
        st.session_state["ig_result"] = res
        st.rerun()
    if not tok["present"]:
        st.warning(f"No key yet: save the Instagram token as one line in {ig.TOKEN_FILE}.")
    elif tok["days_left"] < 14:
        st.warning(f"Houston's key to Instagram expires on {tok['expires_at']:%d %b %Y}. Press Update to renew it; "
                   "if that fails, generate a new token in the Meta app Houston.")
    res = st.session_state.pop("ig_result", None)
    if res:
        if res.get("failed"):
            st.error(res["stopped"])
        elif res.get("stopped"):
            st.warning(f"Stopped early: {res['stopped']}")
        else:
            st.success("Updated.")


# --- Account -------------------------------------------------------------------------------------------------------
def _views_reach():
    df = ig.account(datetime.date(2000, 1, 1), ig.today_ro())
    if df.empty or "views" not in df:
        st.info("No account numbers yet. Press Update from Instagram.")
        return
    df = df.sort_values("day")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["day"], y=df["views"], name="Views", mode="lines", line=dict(color=GREEN, width=2),
                             hovertemplate="%{y:,.0f}"))
    if "reach" in df:
        fig.add_trace(go.Scatter(x=df["day"], y=df["reach"], name="Reach", mode="lines", line=dict(color=GREY, width=2),
                                 hovertemplate="%{y:,.0f}"))
    _creator_line(fig)
    st.markdown("**Views and reach per day**")
    _show(_time_chart(fig, 360, _start_default()), "ig_views_reach")
    st.caption("**Views:** how many times your content was played or shown. Reels, posts and stories all count, and "
               "the same person counts every time. **Reach:** how many different accounts saw any of your content "
               "that day, ads included. (Meta's definitions.)")


def _who_saw():
    fs = ig.follow_split()
    if fs.empty or not (fs["reach_followers"].sum() + fs["reach_others"].sum()):
        return
    fs = fs.sort_values("day")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=fs["day"], y=fs["reach_others"], name="Don't follow you", marker_color=GREEN,
                         hovertemplate="%{y:,.0f}"))
    fig.add_trace(go.Bar(x=fs["day"], y=fs["reach_followers"], name="Follow you", marker_color=GREY,
                         hovertemplate="%{y:,.0f}"))
    fig.update_layout(barmode="stack")
    _creator_line(fig)
    st.markdown("**Who you reached: followers or new people**")
    _show(_time_chart(fig, 340, _start_default()), "ig_who_saw")
    st.caption("Each day's reach split in two: accounts that follow Bio Mania, and accounts that don't. The second "
               "group are new people: Instagram showed them your content although they don't follow you.")


def _followers():
    df = ig.followers_daily()
    if df.empty:
        return
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["day"], y=df["followers"], name="Followers", mode="lines", yaxis="y",
                             line=dict(color=GREEN, width=2), hovertemplate="%{y:,.0f}"))
    fig.add_trace(go.Bar(x=df["day"], y=df["follows"], name="Follows", marker_color=GREEN, yaxis="y2",
                         hovertemplate="%{y:,.0f}"))
    fig.add_trace(go.Bar(x=df["day"], y=-df["unfollows"], name="Unfollows", marker_color=RED, yaxis="y2",
                         customdata=df["unfollows"], hovertemplate="%{customdata:,.0f}"))
    _time_chart(fig, 460, _start_default(), slider=False)
    fig.update_layout(barmode="relative", hoversubplots="axis",
                      yaxis=dict(domain=[0.40, 1.0], tickformat=",d"),
                      yaxis2=dict(domain=[0.0, 0.33], tickformat=",d", zeroline=True, zerolinecolor=GREY,
                                  zerolinewidth=1))
    fig.update_xaxes(anchor="y2")
    _creator_line(fig, ("y", "y2"))
    st.markdown("**Followers**")
    _show(fig, "ig_followers")
    st.caption(f"The line is worked back day by day from the count read at the last Update "
               f"({int(df['followers'].iloc[-1]):,}) using Meta's daily follows and unfollows. Unfollows include "
               "accounts that left Instagram.")


def _audience():
    df = ig.audience()
    if df.empty:
        return
    df = df[df["metric"] == "follower_demographics"]
    st.markdown("**Who follows you**")
    everyone = df[df["breakdown"] == "age"]["value"].sum()
    cols = st.columns(4)
    pct = st.column_config.ProgressColumn("%", format="%.0f%%", min_value=0, max_value=100, width="small")
    for col, (bd, title, top, label) in zip(cols, [("age", "Age", 7, None), ("gender", "Gender", 3, GENDERS),
                                                    ("city", "City", 8, None), ("country", "Country", 6, COUNTRIES)]):
        part = df[df["breakdown"] == bd].copy()
        if part.empty:
            continue
        total = everyone or part["value"].sum()
        part["share"] = part["value"] / total * 100 if total else 0
        if bd == "age":
            part = part.sort_values("dimension")
        else:
            part = part.sort_values("value", ascending=False)
        part = part.head(top)
        names = [(label or {}).get(x, x) if label else (x.split(",")[0] if bd == "city" else x) for x in part["dimension"]]
        col.dataframe(pd.DataFrame({title: names, "%": part["share"].round(1)}), hide_index=True,
                      width="stretch", column_config={"%": pct}, height=35 * (len(part) + 1) + 3)
    st.caption("Share of all followers, Meta's figures for this month. Only the biggest cities and countries are "
               "shown.")


def _account():
    _views_reach()
    _who_saw()
    _followers()
    _audience()


# --- Posts ---------------------------------------------------------------------------------------------------------
def _label(r):
    title = (r["first_line"] or r["type"]).strip()
    title = title if len(title) <= 34 else title[:33] + "…"
    return f"{datetime.date.fromisoformat(r['posted_on']):%d %b} · {title}"


def _views_per_post(df):
    d = df.dropna(subset=["views"]).sort_values("posted_at").tail(30)
    if d.empty:
        return
    d = d.assign(label=[_label(r) for _, r in d.iterrows()], who=[OWNER if h else "Ours" for h in d["hers"]])
    d["x"] = [f"{datetime.date.fromisoformat(p):%d %b}" + "\u200b" * i for i, p in enumerate(d["posted_on"])]  # unique
    fig = go.Figure()
    for who, colour in [(OWNER, GREEN), ("Ours", GREY)]:
        part = d[d["who"] == who]
        if part.empty:
            continue
        extra = part[["label", "reach", "likes", "comments", "shares", "saved"]].fillna(0).values
        fig.add_trace(go.Bar(
            x=part["x"], y=part["views"], name=who, marker_color=colour, customdata=extra, width=0.5,
            hovertemplate="<b>%{customdata[0]}</b><br>Views %{y:,.0f}<br>Reach %{customdata[1]:,.0f}<br>"
                          "Likes %{customdata[2]:,.0f} · Comments %{customdata[3]:,.0f}<br>"
                          "Shares %{customdata[4]:,.0f} · Saves %{customdata[5]:,.0f}<extra></extra>"))
    images = ig.covers(d["media_id"])
    for x, mid in zip(d["x"], d["media_id"]):
        if mid in images:
            fig.add_layout_image(source=images[mid], xref="x", yref="paper", x=x, y=-0.11, sizex=0.85, sizey=0.42,
                                 xanchor="center", yanchor="top", sizing="contain", layer="above")
    fig.update_layout(height=520, margin=dict(l=8, r=8, t=40, b=170), hovermode="x unified", bargap=0.25,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None))
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=list(d["x"]), showspikes=True,
                     spikemode="across", spikethickness=1, spikecolor=GREY, tickfont=dict(size=10))
    fig.update_yaxes(title=None, tickformat=",d")
    st.markdown("**Views per post**")
    _show(fig, "ig_views_per_post")


def _reels_compared(df):
    r = df[(df["type"] == "Reel") & df["views"].notna()].sort_values("posted_at")
    st.markdown("**Reels compared**")
    if r.empty:
        st.caption("No Reels with numbers in these posts.")
        return
    r = r.assign(label=[_label(x) for _, x in r.iterrows()], who=[OWNER if h else "Ours" for h in r["hers"]])
    r["watch_s"] = r["avg_watch_time"] / 1000.0
    reach = r["reach"].where(r["reach"] > 0)
    fig = go.Figure()
    colours = [GREEN if w == OWNER else GREY for w in r["who"]]
    panels = [("Views", "x", r["views"], ",.0f"), ("Average watch time (s)", "x2", r["watch_s"], ".1f"),
              ("Skipped in the first 3 s (%)", "x3", r["skip_rate"], ".1f")]
    for title, axis, values, fmt in panels:
        fig.add_trace(go.Bar(y=r["label"], x=values, orientation="h", marker_color=colours, showlegend=False,
                             name=title, xaxis=axis, yaxis="y", hovertemplate=f"%{{x:{fmt}}}"))
    for part, column in [("Likes", "likes"), ("Comments", "comments"), ("Shares", "shares"), ("Saves", "saved")]:
        fig.add_trace(go.Bar(y=r["label"], x=r[column].fillna(0) / reach * 1000, orientation="h",
                             name=f"{part} per 1,000 reached", marker_color=PARTS[part], xaxis="x4", yaxis="y",
                             hovertemplate="%{x:.1f}"))
    doms = [(0.0, 0.22), (0.26, 0.48), (0.52, 0.74), (0.78, 1.0)]
    titles = [p[0] for p in panels] + ["Interactions per 1,000 reached"]
    layout = {("xaxis" if i == 0 else f"xaxis{i + 1}"): dict(domain=d, anchor="y", showspikes=False)
              for i, d in enumerate(doms)}
    fig.update_layout(**layout, barmode="stack", height=110 + 46 * len(r), margin=dict(l=8, r=8, t=70, b=8),
                      hovermode="y unified", hoversubplots="axis",
                      yaxis=dict(autorange="reversed", showspikes=True, spikemode="across", spikethickness=1,
                                 spikecolor=GREY),
                      legend=dict(orientation="h", yanchor="bottom", y=1.16, xanchor="right", x=1, title=None,
                                  font=dict(size=11)))
    for (lo, hi), title in zip(doms, titles):
        fig.add_annotation(x=(lo + hi) / 2, y=1.0, xref="paper", yref="paper", text=title, showarrow=False,
                           yanchor="bottom", font=dict(size=12))
    _show(fig, "ig_reels_compared")
    st.caption(f"Green: {OWNER} Reels; grey: ours. **Average watch time:** how long a play lasted on average. "
               "**Skipped in the first 3 s:** the share of views that left within 3 seconds (Meta's skip rate). "
               "**Interactions per 1,000 reached:** likes, comments, shares and saves for every 1,000 accounts reached, "
               "so a small Reel and a big one compare fairly. Meta's API doesn't give the retention curve the "
               "Instagram app shows: type it in on the Reel's window (click it in the list below).")
    _since_posting(r)
    _retention_chart(r)


def _retention_chart(r):
    pts, lengths = ig.retention_all(r["media_id"])
    st.markdown("**Retention (typed in from the Instagram app)**")
    if pts.empty:
        st.caption("No curves yet. Click a Reel in the list below and type in its retention from the Instagram app.")
        return
    fig = go.Figure()
    rows = []
    for _, x in r.iterrows():
        p = pts[pts["media_id"] == x["media_id"]]
        length = lengths.get(x["media_id"])
        if length:
            watched = x["avg_watch_time"] / 1000.0 if pd.notna(x["avg_watch_time"]) else None
            rows.append({"Reel": x["label"], "Length (s)": length, "Average watch (s)": watched,
                         "Watched on average (% of length)": watched / length * 100 if watched else None})
        if p.empty:
            continue
        name = x["label"] + (f" ({length:.0f} s)" if length else "")
        fig.add_trace(go.Scatter(x=p["second"], y=p["pct"], name=name, mode="lines+markers",
                                 line=dict(width=2.5 if x["who"] == OWNER else 1.5), hovertemplate="%{y:.0f}%"))
    fig.update_layout(height=380, hovermode="x unified", margin=dict(l=8, r=8, t=30, b=8),
                      legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None))
    fig.update_xaxes(title="Seconds", showspikes=True, spikemode="across", spikethickness=1, spikecolor=GREY,
                     rangemode="tozero")
    fig.update_yaxes(title="Still watching", range=[0, 105], ticksuffix="%")
    _show(fig, "ig_retention")
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True,
                     column_config={"Length (s)": NUM, "Average watch (s)": st.column_config.NumberColumn(format="%.1f"),
                                    "Watched on average (% of length)": st.column_config.NumberColumn(format="%.0f%%")})
    st.caption("As read off each Reel's retention graph in the Instagram app. Average watch is Meta's figure; with "
               "the length it gives how much of the Reel people watched on average.")


def _since_posting(r):
    fig = go.Figure()
    any_line = False
    for _, x in r.iterrows():
        cur = ig.curve(x["media_id"])
        if cur.empty:
            continue
        any_line = True
        fig.add_trace(go.Scatter(x=cur["day"], y=cur["views"], name=x["label"], mode="lines+markers",
                                 line=dict(width=2.5 if x["who"] == OWNER else 1.5), hovertemplate="%{y:,.0f}"))
    if not any_line:
        return
    fig.update_layout(height=360, hovermode="x unified", margin=dict(l=8, r=8, t=30, b=8),
                      legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None))
    longest = max((max(t.x) for t in fig.data if len(t.x)), default=0)
    fig.update_xaxes(title="Days since posting", showspikes=True, spikemode="across", spikethickness=1,
                     spikecolor=GREY, rangemode="tozero", dtick=1 if longest <= 20 else None)
    fig.update_yaxes(title=None, tickformat=",d")
    st.markdown("**Views since posting**")
    _show(fig, "ig_since_posting")
    st.caption("Total views each Reel had on each day Houston was updated. A point exists only for days with an "
               "Update, so update daily to see the whole curve.")


def _clickable(df, ids, key, **kwargs):
    """A read-only table where a click on a row opens that post's window."""
    n = st.session_state.get(key + "_n", 0)
    k = f"{key}_{n}"

    def picked():
        rows = ((st.session_state.get(k) or {}).get("selection") or {}).get("rows") or []
        if rows and 0 <= rows[0] < len(ids):
            st.session_state[key + "_open"] = ids[rows[0]]
            st.session_state[key + "_n"] = n + 1          # a fresh table next run, so the row isn't left selected
    st.dataframe(df, on_select=picked, selection_mode="single-row", key=k, **kwargs)
    mid = st.session_state.pop(key + "_open", None)
    if mid:
        _post_window(mid)


def _posts():
    all_posts = ig.posts()
    if all_posts.empty:
        st.info("No posts yet. Press Update from Instagram.")
        return
    a, b, _ = st.columns([1, 1, 2])
    period = a.selectbox("Posted", ["Last 90 days", "This year", "Every post with numbers"], key="ig_posts_period")
    who = b.selectbox("Whose", ["All", OWNER, "Ours"], key="ig_posts_who")
    df = all_posts[all_posts["type"] != "Story"]
    today = ig.today_ro()
    if period == "Last 90 days":
        df = df[df["posted_on"] >= (today - datetime.timedelta(days=90)).isoformat()]
    elif period == "This year":
        df = df[df["posted_on"] >= f"{today.year}-01-01"]
    else:
        df = df[df["views"].notna()]
    if who != "All":
        df = df[df["hers"] == (who == OWNER)]
    if df.empty:
        st.caption("No posts match.")
        return
    _views_per_post(df)
    _reels_compared(df)
    st.markdown(f"**Posts ({len(df)})**")
    st.caption("Click a post to set whose it is and which products it shows.")
    show = pd.DataFrame({
        "Posted": df["posted_on"], "Type": df["type"], OWNER: ["✓" if h else "" for h in df["hers"]],
        "Caption": df["first_line"], "Products": [len(s) for s in df["skus"]], "Views": df["views"],
        "Reach": df["reach"], "Likes": df["likes"], "Comments": df["comments"], "Shares": df["shares"],
        "Saves": df["saved"]})
    _clickable(show, df["media_id"].tolist(), "ig_posts", hide_index=True,
               column_config={k: NUM for k in ["Products", "Views", "Reach", "Likes", "Comments", "Shares", "Saves"]})


@st.dialog("Post", width="large")
def _post_window(media_id):
    df = ig.posts()
    hit = df[df["media_id"] == media_id]
    if hit.empty:
        st.write("This post isn't in Houston any more.")
        return
    r = hit.iloc[0]
    link = f" · [Open on Instagram]({r['permalink']})" if r["permalink"] else ""
    st.markdown(f"**{r['type']} · posted {datetime.date.fromisoformat(r['posted_on']):%d %b %Y}**{link}")
    if r["caption"]:
        st.caption(r["caption"][:600] + ("…" if len(r["caption"]) > 600 else ""))
    if pd.isna(r["read_on"]):
        st.info("No numbers yet: older than 2 years, or not read yet (press Update).")
    else:
        figures = [("Views", r["views"], ",.0f"), ("Reach", r["reach"], ",.0f"), ("Likes", r["likes"], ",.0f"),
                   ("Comments", r["comments"], ",.0f"), ("Shares", r["shares"], ",.0f"), ("Saves", r["saved"], ",.0f")]
        if pd.notna(r["avg_watch_time"]):
            figures += [("Avg watch (s)", r["avg_watch_time"] / 1000.0, ",.1f"),
                        ("Skipped 3 s (%)", r["skip_rate"], ",.1f")]
        cols = st.columns(len(figures))
        for col, (label, v, fmt) in zip(cols, figures):
            col.metric(label, "–" if v is None or pd.isna(v) else format(v, fmt))
    with st.form(f"ig_log_{media_id}"):
        choices = ig.products()
        names = {s: n for s, n in choices}
        hers = st.checkbox(f"{OWNER} (posted by {ig.CREATOR})", value=bool(r["hers"]))
        skus = st.multiselect("Products shown", [s for s, _ in choices], default=[s for s in r["skus"] if s in names],
                              format_func=lambda s: f"{names.get(s, s)} · {s}",
                              placeholder="Type to find a product" if choices else "Load the catalogue first")
        note = st.text_input("Note", value=r["note"] if isinstance(r["note"], str) else "")
        if st.form_submit_button("Save", type="primary"):
            ig.save_content(media_id, hers, skus, note)
            st.rerun()
    if r["type"] == "Reel":
        _retention_box(media_id, r)


def _retention_box(media_id, r):
    """The Reel's length and its retention curve, typed in from the Instagram app (Meta's API gives neither)."""
    length, pts = ig.retention(media_id)
    st.markdown("**Retention, from the Instagram app**")
    if pts.empty:
        grid = pd.DataFrame({"Second": [0.0, 1, 2, 3, 5, 10, 15, 20, 30],
                             "% still watching": pd.Series([None] * 9, dtype="float")})
    else:
        grid = pts.rename(columns={"second": "Second", "pct": "% still watching"})
    with st.form(f"ig_ret_{media_id}"):
        a, b = st.columns([1, 3])
        ln = a.number_input("Length (s)", min_value=0.0, step=1.0, value=length, format="%.0f")
        a.caption("Read the % off the Reel's retention graph in the app, for the seconds you want. Add or delete "
                  "rows as needed; empty rows are left out.")
        edited = b.data_editor(
            grid, num_rows="dynamic", hide_index=True, key=f"ig_ret_grid_{media_id}",
            column_config={"Second": st.column_config.NumberColumn(min_value=0, step=1, format="%g"),
                           "% still watching": st.column_config.NumberColumn(min_value=0, max_value=100, step=1,
                                                                             format="%g")})
        if st.form_submit_button("Save retention"):
            ig.save_retention(media_id, ln or None, zip(edited["Second"], edited["% still watching"]))
            st.rerun()
    if length and pd.notna(r["avg_watch_time"]):
        watched = r["avg_watch_time"] / 1000.0
        st.caption(f"On average people watched {watched:.1f} s of {length:.0f} s ({watched / length * 100:.0f}%).")


def page_instagram():
    st.header("Instagram")
    _top()
    t_account, t_posts = st.tabs(["Account", "Posts"])
    with t_account:
        _account()
    with t_posts:
        _posts()


# --- Tracked links -------------------------------------------------------------------------------------------------
SITE = "https://www.biomania.ro/"


def slug(text):
    """'Citim etichete ep. 2' -> 'citim-etichete-ep-2' (no diacritics, lower case, dashes)."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", plain)).strip("-")[:60]


def tracked_link(url_path, platform, video):
    path = (url_path or "").lstrip("/")
    return (f"{SITE}{path}?utm_source={platform}&utm_medium=social&utm_campaign=creator"
            f"&utm_content={slug(video)}")


def page_links():
    st.header("Tracked links")
    st.caption("Pick the product, the platform and the video; copy the link into the story link sticker or the bio. "
               "Visits through it show in Google Analytics as campaign creator, under the video's name.")
    pages = ig.product_pages()
    options = [""] + pages["sku"].tolist() if not pages.empty else [""]
    names = dict(zip(pages["sku"], pages["name"])) if not pages.empty else {}
    paths = dict(zip(pages["sku"], pages["url_path"])) if not pages.empty else {}
    a, b = st.columns([3, 1])
    sku = a.selectbox("Product", options, format_func=lambda s: "Homepage" if s == "" else f"{names.get(s, s)} · {s}",
                      key="tl_product")
    platform = b.radio("Platform", ["instagram", "tiktok"], format_func=lambda p: "Instagram" if p == "instagram"
                       else "TikTok", horizontal=True, key="tl_platform")
    video = st.text_input("Video", placeholder="e.g. Citim etichete ep 2", key="tl_video")
    if not video.strip() or not slug(video):
        st.caption("Type the video's name to get the link.")
        return
    st.code(tracked_link(paths.get(sku, "") if sku else "", platform, video), language=None)
    st.caption(f"Video name in the link: {slug(video)}. Use the same name for the same video on every link.")
