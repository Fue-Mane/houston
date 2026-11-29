"""Instagram (Marketing > Instagram): Bio Mania's account, posts and stories, from the Instagram API with Instagram
Login (graph.instagram.com, the token in secrets/instagram_token.txt). No Streamlit code here.
Social section plan, Phase 1 (4 Nov 2026): https://claude.ai/artifact/Hy7JmE9eXztpf9Pc4PXP3P

What one Update reads, in this order:
1. The token: renewed once a week (refresh_access_token, grant_type ig_refresh_token) and written back to the file,
   so it never reaches its 60 days. Days left are shown on the page.
2. The profile: followers, follows, posts. The follower count goes into social_counts with the day.
3. Live stories and their numbers. Meta keeps story numbers for 24 hours only, so a story that no Update reads while
   it is live is lost to the API (Meta's media insights reference, read 4 Nov 2026).
4. Account numbers per day: the last 90 days the first time, then every missing day plus the last 3 again, because
   Meta's numbers can arrive up to 48 hours late.
5. The list of posts, then each post's numbers: posts up to 90 days old once a day, older ones once a month, none
   older than 2 years (Meta keeps 2 years). Each day's reading is kept, so a post's curve builds up.
6. Follower and engaged-audience ages, cities, countries and gender, once a week (Meta sends the top 45).
A rate limit, a refused token or the call budget stops the Update cleanly; the next Update continues where it stopped.

Days are Romanian days (midnight to midnight). Meta's own reports may cut days differently, so one day can differ
a little from the Instagram app; weeks and months add up the same.
Stored but not shown until checked against the Instagram app: the unit of average watch time (as Meta sends it) and
the follow_type split of reach and of follows (ig_account_breakdown, labelled as Meta labels it).
The token is read only to make calls: never logged, stored in the database or shown.

Run from the Houston folder without the app (e.g. from a Windows scheduled task):  .\\.venv\\Scripts\\python.exe instagram.py
"""
import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from pathlib import Path

import core

API = "https://graph.instagram.com"
VERSION = "v26.0"
TOKEN_FILE = Path(__file__).parent / "secrets" / "instagram_token.txt"
TOKEN_FIRST = "2026-10-28"        # the token was made on 28 Oct 2026 (work log); used until Houston renews it once
TOKEN_DAYS = 60
RENEW_AFTER_DAYS = 7
FIRST_DAYS = 90                   # account days read by the first Update
REREAD_DAYS = 3                   # Meta's data can be up to 48 hours late
DAILY_UNTIL_DAYS = 90             # posts this young are read every day
MONTHLY_EVERY_DAYS = 30           # older posts once a month
KEPT_DAYS = 730                   # Meta keeps metrics for up to 2 years
LIST_RECENT_DAYS = 100            # after the first full listing, list posts back to this age only
DEMOGRAPHICS_EVERY_DAYS = 7
MAX_CALLS = 1000                  # per Update; the next Update continues
STOP_USAGE = 90                   # stop when Meta says 90% of the allowance is used
PAGE = 50
RATE_CODES = {4, 17, 32, 613, 80001, 80002}
TOKEN_CODES = {190}
PLATFORM = "instagram"
CREATOR = "Andrada"               # the creator's name on the pages (Stefan, 15 Nov 2026)
COVER_HEIGHT = 240                # covers are kept small: they are only drawn on charts
COVERS_PER_UPDATE = 60

MEDIA_FIELDS = "id,caption,media_type,media_product_type,timestamp,permalink,thumbnail_url,like_count,comments_count"
MEDIA_FIELDS_MIN = "id,caption,media_type,media_product_type,timestamp,permalink"

# Per kind of post, the metrics Meta's media insights reference lists for it (read 4 Nov 2026).
METRICS = {
    "FEED": ["views", "reach", "likes", "comments", "shares", "saved", "reposts", "total_interactions", "follows",
             "profile_visits"],
    "REELS": ["views", "reach", "likes", "comments", "shares", "saved", "reposts", "total_interactions",
              "ig_reels_avg_watch_time", "ig_reels_video_view_total_time", "reels_skip_rate"],
    "STORY": ["views", "reach", "shares", "reposts", "total_interactions", "follows", "profile_visits",
              "link_clicks", "replies", "navigation"],
}
COLUMN = {"views": "views", "reach": "reach", "likes": "likes", "comments": "comments", "shares": "shares",
          "saved": "saved", "reposts": "reposts", "total_interactions": "total_interactions", "follows": "follows",
          "profile_visits": "profile_visits", "ig_reels_avg_watch_time": "avg_watch_time",
          "ig_reels_video_view_total_time": "watch_time_total", "reels_skip_rate": "skip_rate",
          "link_clicks": "link_clicks", "replies": "replies", "navigation": "navigation"}
POST_COLUMNS = list(dict.fromkeys(COLUMN.values()))

ACCOUNT_METRICS = ["views", "reach", "accounts_engaged", "total_interactions", "likes", "comments", "shares", "saves",
                   "replies", "profile_links_taps"]
SPLIT_METRICS = ["reach", "follows_and_unfollows"]          # asked with breakdown=follow_type
DEMOGRAPHICS = ["follower_demographics", "engaged_audience_demographics"]
DEMO_BREAKDOWNS = ["age", "city", "country", "gender"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS ig_posts (media_id TEXT PRIMARY KEY, posted_at TEXT, posted_on TEXT, media_type TEXT,
    product_type TEXT, caption TEXT, permalink TEXT, thumbnail_url TEXT, like_count INTEGER, comments_count INTEGER,
    first_seen TEXT, last_listed TEXT);
CREATE INDEX IF NOT EXISTS ix_ig_posts_day ON ig_posts (posted_on);
CREATE TABLE IF NOT EXISTS ig_post_daily (media_id TEXT, read_on TEXT, read_at TEXT, views INTEGER, reach INTEGER,
    likes INTEGER, comments INTEGER, shares INTEGER, saved INTEGER, reposts INTEGER, total_interactions INTEGER,
    follows INTEGER, profile_visits INTEGER, avg_watch_time REAL, watch_time_total REAL, skip_rate REAL,
    link_clicks INTEGER, replies INTEGER, navigation INTEGER, refused TEXT, PRIMARY KEY (media_id, read_on));
CREATE TABLE IF NOT EXISTS ig_account_daily (day TEXT, metric TEXT, value REAL, read_at TEXT,
    PRIMARY KEY (day, metric));
CREATE TABLE IF NOT EXISTS ig_account_breakdown (day TEXT, metric TEXT, breakdown TEXT, dimension TEXT, value REAL,
    read_at TEXT, PRIMARY KEY (day, metric, breakdown, dimension));
CREATE TABLE IF NOT EXISTS ig_account_insights (read_at TEXT, metric TEXT, timeframe TEXT, breakdown TEXT,
    dimension TEXT, value REAL);
CREATE TABLE IF NOT EXISTS ig_pulls (pulled_at TEXT PRIMARY KEY, finished_at TEXT, username TEXT, followers INTEGER,
    follows INTEGER, media_count INTEGER, calls INTEGER, stories INTEGER, days INTEGER, posts_listed INTEGER,
    posts_read INTEGER, demographics INTEGER, errors INTEGER, usage_pct REAL, stopped TEXT);
CREATE TABLE IF NOT EXISTS ig_pull_errors (pulled_at TEXT, what TEXT, ref TEXT, code INTEGER, message TEXT);
CREATE TABLE IF NOT EXISTS social_counts (day TEXT, platform TEXT, followers INTEGER, source TEXT, note TEXT,
    added_at TEXT, PRIMARY KEY (day, platform, source));
CREATE TABLE IF NOT EXISTS social_content (platform TEXT, media_id TEXT, hers INTEGER, skus TEXT, idea_id TEXT,
    note TEXT, updated_at TEXT, PRIMARY KEY (platform, media_id));
CREATE TABLE IF NOT EXISTS ig_covers (media_id TEXT PRIMARY KEY, image BLOB, mime TEXT, fetched_at TEXT);
CREATE TABLE IF NOT EXISTS ig_reel_length (media_id TEXT PRIMARY KEY, length_s REAL, updated_at TEXT);
CREATE TABLE IF NOT EXISTS ig_retention (media_id TEXT, second REAL, pct REAL, updated_at TEXT,
    PRIMARY KEY (media_id, second));
"""
SEED_COUNTS = [("2026-10-28", "instagram", 2324, "by hand", "Token check of 28 Oct (work log): 2,324 followers, 1,325 posts"),
               ("2026-10-28", "tiktok", 8, "by hand", "Read from the profile by Stefan, 28 Oct (work log)")]

TABLE_NOTES = {
    "ig_posts": "Instagram (Marketing > Instagram): one row per post or story of Bio Mania's account. posted_at is UTC "
                "as Meta sends it; posted_on is the Romanian day. media_type IMAGE / VIDEO / CAROUSEL_ALBUM; "
                "product_type FEED / REELS / STORY. like_count and comments_count are as listed (organic).",
    "ig_post_daily": "Instagram: one reading per post and day (read_on, Romanian day), lifetime totals so far: views, "
                     "reach, likes, comments, shares, saved, reposts, total_interactions; feed posts and stories also "
                     "follows and profile_visits; Reels also avg_watch_time and watch_time_total (unit as Meta sends "
                     "it, not yet checked against the app) and skip_rate; stories also link_clicks, replies (0 for "
                     "replies from Europe, Meta's rule) and navigation. Empty = not asked or refused (refused lists "
                     "the metrics Meta refused). Posts up to 90 days old are read daily, older monthly, none older "
                     "than 2 years. A story can only be read while it is live (24 hours).",
    "ig_account_daily": "Instagram account, one row per Romanian day and metric (long format): views, reach, "
                        "accounts_engaged, total_interactions, likes, comments, shares, saves, replies, "
                        "profile_links_taps (contact buttons, not the bio link), follows_and_unfollows (Meta's total "
                        "of both), follower_count (Meta's daily figure, accounts with 100+ followers).",
    "ig_account_breakdown": "Instagram account per day: reach and follows_and_unfollows split by follow_type. For "
                            "reach, FOLLOWER = accounts that follow us, NON_FOLLOWER = accounts that don't. For "
                            "follows_and_unfollows, FOLLOWER = new follows, NON_FOLLOWER = unfollows (checked 15 Nov "
                            "2026: FOLLOWER matches Meta's daily follower_count one day later).",
    "ig_account_insights": "Instagram audience, read weekly: follower_demographics and engaged_audience_demographics "
                           "by age, city, country, gender (timeframe this_month; Meta sends the top 45).",
    "ig_pulls": "Every Instagram Update: when, the profile at that moment (followers, follows, media_count), calls "
                "made, what was read, usage_pct (the highest share of Meta's allowance it reported) and why it "
                "stopped early, if it did.",
    "ig_pull_errors": "Every Instagram call Meta refused during an Update: what was asked, for which post or day, "
                      "Meta's error code and message.",
    "social_counts": "Follower counts per day and platform (instagram, tiktok): 'api' from each Instagram Update, "
                     "'by hand' as written down (the 28 Oct baselines are seeded).",
    "ig_covers": "Instagram: a small copy of each post's cover image (JPEG), for the charts. Read once per post, "
                 "for posts up to 2 years old.",
    "ig_reel_length": "A Reel's length in seconds, typed in by Stefan in the post window (Meta's API doesn't give it).",
    "ig_retention": "A Reel's retention curve as the Instagram app shows it, typed in by Stefan: per second, the % of "
                    "viewers still watching (Meta's API doesn't give the curve).",
    "social_content": "Content log: per post (platform, media_id), whether it is the creator's (hers 1/0), the SKUs "
                      "it shows (JSON list), the video idea it came from, and a note. A post with no row here is the "
                      "creator's by default when it is a video posted on or after settings.creator_start.",
}


class IgError(Exception):
    pass


class Stop(IgError):
    """Stop the Update cleanly: a rate limit, a refused token or the call budget. The next Update continues."""


class CallError(IgError):
    def __init__(self, message, code=None, subcode=None):
        super().__init__(message)
        self.code, self.subcode = code, subcode


def connect():
    c = core.connect()
    if not core.READ_ONLY:
        c.executescript(SCHEMA)
        c.executemany("INSERT OR IGNORE INTO social_counts VALUES (?, ?, ?, ?, ?, ?)",
                      [(*s, core.now()) for s in SEED_COUNTS])
        c.commit()
    return c


def _ready(c, table="ig_posts"):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone())


# --- Romanian days ------------------------------------------------------------------------------------------------
def _last_sunday(year, month):
    nxt = datetime.date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - datetime.timedelta(days=1)
    return d - datetime.timedelta(days=(d.weekday() + 1) % 7)


def _summer(utc):
    """Romania is on summer time (UTC+3) from the last Sunday of March to the last Sunday of October, 01:00 UTC."""
    start = datetime.datetime.combine(_last_sunday(utc.year, 3), datetime.time(1))
    end = datetime.datetime.combine(_last_sunday(utc.year, 10), datetime.time(1))
    return start <= utc < end


def to_local(utc):
    return utc + datetime.timedelta(hours=3 if _summer(utc) else 2)


def _midnight_ts(day):
    """Unix time of Romanian midnight at the start of day."""
    local = datetime.datetime.combine(day, datetime.time(0))
    for hours in (3, 2):
        utc = local - datetime.timedelta(hours=hours)
        if (3 if _summer(utc) else 2) == hours:
            break
    return int(utc.replace(tzinfo=datetime.timezone.utc).timestamp())


def _utc(stamp):
    """Meta's '2026-10-20T15:30:00+0000' as a naive UTC datetime, or None."""
    try:
        return datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z").astimezone(
            datetime.timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


def today_ro(now=None):
    return to_local(now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)).date()


# --- the token ---------------------------------------------------------------------------------------------------
def _read_token():
    try:
        text = TOKEN_FILE.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        raise Stop(f"No Instagram token yet: {TOKEN_FILE} is missing. Generate one in the Meta app Houston "
                   "(Instagram > API setup with Instagram login) and save it there as one line.") from None
    if text.startswith("{"):
        try:
            text = str(json.loads(text).get("access_token") or "").strip()
        except ValueError:
            text = ""
    if not text:
        raise Stop(f"{TOKEN_FILE.name} is empty. It should hold the token as one line.")
    return text


def _write_token(token):
    """Write the renewed token: to a new file first, then swap it in, so a power cut can't leave a half-written one."""
    tmp = TOKEN_FILE.with_name(TOKEN_FILE.name + ".new")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(token + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, TOKEN_FILE)


def token_status(now=None):
    """{'present', 'renewed_at', 'expires_at' (datetime), 'days_left', 'source'}."""
    now = now or datetime.datetime.now()
    try:
        info = json.loads(core.setting("ig_token") or "null") or {}
    except ValueError:
        info = {}
    if info.get("expires_at"):
        expires = datetime.datetime.fromisoformat(info["expires_at"])
        renewed = datetime.datetime.fromisoformat(info["renewed_at"]) if info.get("renewed_at") else None
        source = "renewed by Houston"
    else:
        renewed = datetime.datetime.fromisoformat(TOKEN_FIRST)
        expires = renewed + datetime.timedelta(days=TOKEN_DAYS)
        source = "made on 28 Oct 2026, not yet renewed by Houston"
    return {"present": TOKEN_FILE.exists(), "renewed_at": renewed, "expires_at": expires,
            "days_left": (expires - now).days, "source": source}


# --- calls -------------------------------------------------------------------------------------------------------
def _usage(headers):
    """The highest share (%) of Meta's allowance its usage headers report, or None."""
    best = None

    def walk(v):
        nonlocal best
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("call_count", "total_time", "total_cputime", "acc_id_util_pct") and isinstance(x, (int, float)):
                    best = x if best is None else max(best, x)
                else:
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    for name in ("x-app-usage", "x-business-use-case-usage", "x-ad-account-usage"):
        raw = headers.get(name) if headers else None
        if raw:
            try:
                walk(json.loads(raw))
            except ValueError:
                pass
    return best


class Client:
    def __init__(self, token, budget=None):
        self.token, self.budget, self.calls, self.usage = token, budget or MAX_CALLS, 0, None

    def _clean(self, text):
        return str(text).replace(self.token, "…") if self.token else str(text)

    def get(self, path, params=None, versioned=True):
        """One GET. path is relative ('me/media') or a paging link Meta sent. Raises Stop or CallError."""
        if self.calls >= self.budget:
            raise Stop(f"Houston's limit of {self.budget} calls per Update was reached. Press Update again to "
                       "continue.")
        if path.startswith("http"):
            if not path.startswith(API + "/"):
                raise CallError("A paging link pointed outside Instagram's API; not followed.")
            url = path
        else:
            q = dict(params or {})
            q["access_token"] = self.token
            url = f"{API}/{VERSION + '/' if versioned else ''}{path}?{urllib.parse.urlencode(q)}"
        self.calls += 1
        headers = {}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}),
                                        timeout=60) as resp:
                body, headers, status = resp.read(), resp.headers, resp.status
        except urllib.error.HTTPError as e:
            body, headers, status = e.read(), e.headers, e.code
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Stop(f"Couldn't reach Instagram ({self._clean(getattr(e, 'reason', e))}). Check the internet "
                       "connection and press Update again.") from None
        use = _usage(headers)
        if use is not None:
            self.usage = use if self.usage is None else max(self.usage, use)
        try:
            j = json.loads(body.decode("utf-8") or "{}")
        except ValueError:
            raise CallError(f"Instagram's answer wasn't readable (HTTP {status}).") from None
        err = j.get("error") if isinstance(j, dict) else None
        if err or status >= 400:
            err = err or {}
            code, sub = err.get("code"), err.get("error_subcode")
            msg = self._clean(err.get("message") or f"HTTP {status}")
            if code in TOKEN_CODES:
                raise Stop(f"Instagram refused the token ({msg}). Generate a new one in the Meta app Houston "
                           f"and save it in {TOKEN_FILE}.")
            if code in RATE_CODES or status == 429:
                raise Stop(f"Instagram's rate limit was reached ({msg}). Press Update again later: Houston "
                           "continues where it stopped.")
            raise CallError(msg, code, sub)
        if self.usage is not None and self.usage >= STOP_USAGE:
            self.stop_after = True
        return j

    stop_after = False


def renew_token(client, now=None):
    """Swap the token for a fresh 60-day one (Meta allows it once the token is a day old)."""
    j = client.get("refresh_access_token", {"grant_type": "ig_refresh_token"}, versioned=False)
    token = str(j.get("access_token") or "").strip()
    if not token:
        raise CallError("Instagram sent no new token.")
    _write_token(token)
    now = now or datetime.datetime.now()
    seconds = int(j.get("expires_in") or TOKEN_DAYS * 86400)
    core.set_setting("ig_token", json.dumps({"renewed_at": now.isoformat(timespec="seconds"),
                                             "expires_at": (now + datetime.timedelta(seconds=seconds)).isoformat(
                                                 timespec="seconds")}))
    client.token = token


# --- reading answers ---------------------------------------------------------------------------------------------
def _number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _metric_values(j):
    """{metric: number} from an insights answer, whether values[] or total_value."""
    out = {}
    for item in (j or {}).get("data") or []:
        name = item.get("name")
        if item.get("values"):
            v = _number((item["values"][0] or {}).get("value"))
        else:
            v = _number((item.get("total_value") or {}).get("value"))
        if name and v is not None:
            out[name] = v
    return out


def _breakdowns(j):
    """[(metric, breakdown, dimension, value)] from a total_value answer with breakdowns."""
    rows = []
    for item in (j or {}).get("data") or []:
        for b in ((item.get("total_value") or {}).get("breakdowns") or []):
            keys = b.get("dimension_keys") or []
            for r in b.get("results") or []:
                dims = r.get("dimension_values") or []
                v = _number(r.get("value"))
                if v is not None:
                    rows.append((item.get("name"), ",".join(keys), ",".join(str(d) for d in dims), v))
    return rows


def kind_of(media_type, product_type):
    if (product_type or "").upper() == "STORY":
        return "STORY"
    if (product_type or "").upper() == "REELS":
        return "REELS"
    return "FEED"


def type_label(media_type, product_type):
    k = kind_of(media_type, product_type)
    if k == "STORY":
        return "Story"
    if k == "REELS":
        return "Reel"
    return {"CAROUSEL_ALBUM": "Carousel", "VIDEO": "Video", "IMAGE": "Photo"}.get((media_type or "").upper(), "Post")


# --- one Update ---------------------------------------------------------------------------------------------------
class _Run:
    def __init__(self, c, client, pulled_at, progress):
        self.c, self.client, self.pulled_at, self.progress = c, client, pulled_at, progress
        self.counts = {"stories": 0, "days": 0, "posts_listed": 0, "posts_read": 0, "demographics": 0, "errors": 0}
        try:
            self.refused = json.loads(core.setting("ig_refused") or "{}")
        except ValueError:
            self.refused = {}
        if self.refused.get("_since", "") < (datetime.date.today() - datetime.timedelta(days=30)).isoformat():
            self.refused = {"_since": datetime.date.today().isoformat()}     # try refused metrics again monthly

    def error(self, what, ref, e):
        self.counts["errors"] += 1
        self.c.execute("INSERT INTO ig_pull_errors VALUES (?, ?, ?, ?, ?)",
                       (self.pulled_at, what, str(ref), getattr(e, "code", None), str(e)[:500]))
        self.c.commit()

    def check_usage(self):
        if self.client.stop_after:
            raise Stop(f"Meta reports {self.client.usage:.0f}% of its allowance used. Press Update again in an hour: "
                       "Houston continues where it stopped.")

    # media numbers ---------------------------------------------------------------------------------------------
    def media_insights(self, media_id, kind):
        known = set(self.refused.get(kind, []))
        want = [m for m in METRICS[kind] if m not in known]
        vals, bad = {}, []
        try:
            vals = _metric_values(self.client.get(f"{media_id}/insights", {"metric": ",".join(want)}))
        except CallError:
            for m in want:                           # one metric refused spoils the call: ask one by one
                try:
                    vals.update(_metric_values(self.client.get(f"{media_id}/insights", {"metric": m})))
                except CallError as e:
                    bad.append((m, e.code))
            if bad and len(bad) == len(want):
                raise CallError("; ".join(f"{m} refused (code {c})" for m, c in bad[:3]), bad[0][1])
            for m, code in bad:                      # remembered only when Meta says the metric doesn't apply
                if code == 100 and m not in known:
                    self.refused.setdefault(kind, []).append(m)
        for m in want:                               # Meta sends nothing instead of 0 (its reference says so)
            if m not in vals and m not in [b[0] for b in bad]:
                vals[m] = 0
        return vals, [b[0] for b in bad]

    def store_reading(self, media_id, vals, bad, day):
        cols = {COLUMN[m]: v for m, v in vals.items() if m in COLUMN}
        names = ["media_id", "read_on", "read_at", *POST_COLUMNS, "refused"]
        row = [media_id, day.isoformat(), core.now(), *[cols.get(k) for k in POST_COLUMNS], ",".join(bad)]
        self.c.execute(f"INSERT OR REPLACE INTO ig_post_daily ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                       row)

    def upsert_posts(self, items):
        now = core.now()
        n = 0
        for m in items:
            mid = str(m.get("id") or "")
            if not mid:
                continue
            utc = _utc(m.get("timestamp"))
            self.c.execute(
                "INSERT INTO ig_posts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(media_id) DO UPDATE SET "
                "caption = excluded.caption, permalink = excluded.permalink, thumbnail_url = excluded.thumbnail_url, "
                "like_count = excluded.like_count, comments_count = excluded.comments_count, "
                "last_listed = excluded.last_listed",
                (mid, utc.isoformat() if utc else "", to_local(utc).date().isoformat() if utc else "",
                 m.get("media_type") or "", m.get("media_product_type") or "", m.get("caption") or "",
                 m.get("permalink") or "", m.get("thumbnail_url") or "", m.get("like_count"),
                 m.get("comments_count"), now, now))
            n += 1
        self.c.commit()
        return n

    # steps -----------------------------------------------------------------------------------------------------
    def profile(self):
        j = self.client.get("me", {"fields": "user_id,username,account_type,followers_count,follows_count,media_count"})
        p = {"username": j.get("username"), "followers": j.get("followers_count"), "follows": j.get("follows_count"),
             "media_count": j.get("media_count")}
        self.c.execute("UPDATE ig_pulls SET username = ?, followers = ?, follows = ?, media_count = ? WHERE pulled_at = ?",
                       (p["username"], p["followers"], p["follows"], p["media_count"], self.pulled_at))
        if isinstance(p["followers"], int):
            self.c.execute("INSERT OR REPLACE INTO social_counts VALUES (?, ?, ?, 'api', ?, ?)",
                           (today_ro().isoformat(), PLATFORM, p["followers"], f"@{p['username']}", core.now()))
        self.c.commit()
        return p

    def stories(self):
        try:
            j = self.client.get("me/stories", {"fields": MEDIA_FIELDS_MIN})
        except CallError as e:
            self.error("stories", "list", e)
            return
        items = j.get("data") or []
        self.upsert_posts([{**m, "media_product_type": m.get("media_product_type") or "STORY"} for m in items])
        for m in items:
            self.progress(0.1, "Live stories")
            try:
                vals, bad = self.media_insights(m["id"], "STORY")
            except CallError as e:
                self.error("story numbers", m.get("id"), e)
                continue
            self.store_reading(m["id"], vals, bad, today_ro())
            self.counts["stories"] += 1
        self.c.commit()

    def account_days(self, today):
        have = {r[0] for r in self.c.execute("SELECT DISTINCT day FROM ig_account_daily WHERE metric <> 'follower_count'")}
        first = today - datetime.timedelta(days=FIRST_DAYS)
        days = [first + datetime.timedelta(days=i) for i in range((today - first).days)]
        recent = today - datetime.timedelta(days=REREAD_DAYS)
        todo = [d for d in days if d.isoformat() not in have or d >= recent]
        for i, d in enumerate(reversed(todo)):                  # newest first: the days that matter most now
            self.progress(0.15 + 0.35 * i / max(len(todo), 1), f"Account, {d:%d %b}")
            self.check_usage()
            base = {"period": "day", "metric_type": "total_value", "since": _midnight_ts(d),
                    "until": _midnight_ts(d + datetime.timedelta(days=1))}
            known = set(self.refused.get("ACCOUNT", []))
            want = [m for m in ACCOUNT_METRICS if m not in known]
            vals = {}
            try:
                vals = _metric_values(self.client.get("me/insights", {**base, "metric": ",".join(want)}))
            except CallError:
                ok = False
                for m in want:
                    try:
                        vals.update(_metric_values(self.client.get("me/insights", {**base, "metric": m})))
                        ok = True
                    except CallError as e:
                        self.error("account numbers", f"{d} {m}", e)
                        if e.code == 100:
                            self.refused.setdefault("ACCOUNT", []).append(m)
                if not ok:
                    continue
            split = []
            try:
                j = self.client.get("me/insights", {**base, "metric": ",".join(SPLIT_METRICS), "breakdown": "follow_type"})
                vals.update({k: v for k, v in _metric_values(j).items() if k not in vals})
                split = _breakdowns(j)
            except CallError as e:
                self.error("account split", str(d), e)
            now = core.now()
            self.c.executemany("INSERT OR REPLACE INTO ig_account_daily VALUES (?, ?, ?, ?)",
                               [(d.isoformat(), k, v, now) for k, v in vals.items()])
            self.c.executemany("INSERT OR REPLACE INTO ig_account_breakdown VALUES (?, ?, ?, ?, ?, ?)",
                               [(d.isoformat(), m, b, dim, v, now) for m, b, dim, v in split])
            self.c.commit()
            self.counts["days"] += 1

    def follower_count(self, today):
        since = today - datetime.timedelta(days=29)
        try:
            j = self.client.get("me/insights", {"metric": "follower_count", "period": "day",
                                                "since": _midnight_ts(since), "until": _midnight_ts(today)})
        except CallError as e:
            self.error("follower_count", "", e)
            return
        now = core.now()
        for item in j.get("data") or []:
            for v in item.get("values") or []:
                end = _utc(v.get("end_time"))
                if end and _number(v.get("value")) is not None:
                    day = (to_local(end) - datetime.timedelta(days=1)).date().isoformat()
                    self.c.execute("INSERT OR REPLACE INTO ig_account_daily VALUES (?, 'follower_count', ?, ?)",
                                   (day, v["value"], now))
        self.c.commit()

    def list_posts(self, today):
        full = core.setting("ig_listed_all") != "1"
        cutoff = (today - datetime.timedelta(days=LIST_RECENT_DAYS)).isoformat()
        path, params = "me/media", {"fields": MEDIA_FIELDS, "limit": PAGE}
        while path:
            self.check_usage()
            self.progress(0.55, f"List of posts ({self.counts['posts_listed']} so far)")
            try:
                j = self.client.get(path, params)
            except CallError as e:
                if params and params.get("fields") == MEDIA_FIELDS and e.code == 100:
                    params = {**params, "fields": MEDIA_FIELDS_MIN}   # a field this login doesn't offer
                    continue
                raise
            items = j.get("data") or []
            self.counts["posts_listed"] += self.upsert_posts(items)
            days = [to_local(_utc(m.get("timestamp"))).date().isoformat() for m in items if _utc(m.get("timestamp"))]
            if not full and days and min(days) < cutoff:
                break
            path, params = (j.get("paging") or {}).get("next"), None
        if full:
            core.set_setting("ig_listed_all", "1")

    def due_posts(self, today):
        rows = self.c.execute(
            "SELECT p.media_id, p.media_type, p.product_type, p.posted_on, MAX(d.read_on) FROM ig_posts p "
            "LEFT JOIN ig_post_daily d ON d.media_id = p.media_id WHERE p.product_type <> 'STORY' AND p.posted_on <> '' "
            "GROUP BY p.media_id ORDER BY p.posted_at DESC").fetchall()
        out = []
        for mid, mtype, ptype, posted, last in rows:
            age = (today - datetime.date.fromisoformat(posted)).days
            if age > KEPT_DAYS:
                continue
            if age <= DAILY_UNTIL_DAYS:
                due = last != today.isoformat()
            else:
                due = not last or last <= (today - datetime.timedelta(days=MONTHLY_EVERY_DAYS)).isoformat()
            if due:
                out.append((mid, kind_of(mtype, ptype)))
        return out

    def read_posts(self, today):
        due = self.due_posts(today)
        for i, (mid, kind) in enumerate(due):
            self.check_usage()
            self.progress(0.6 + 0.35 * i / max(len(due), 1), f"Post numbers, {i + 1} of {len(due)}")
            try:
                vals, bad = self.media_insights(mid, kind)
            except CallError as e:
                self.error("post numbers", mid, e)
                continue
            self.store_reading(mid, vals, bad, today)
            self.c.commit()
            self.counts["posts_read"] += 1

    def covers(self, today):
        """A small copy of each recent post's cover, read once. Meta's image links expire, so the image itself is kept."""
        since = (today - datetime.timedelta(days=KEPT_DAYS)).isoformat()
        todo = [r[0] for r in self.c.execute(
            "SELECT p.media_id FROM ig_posts p LEFT JOIN ig_covers v ON v.media_id = p.media_id WHERE v.media_id IS NULL "
            "AND p.product_type <> 'STORY' AND p.posted_on >= ? ORDER BY p.posted_at DESC LIMIT ?",
            (since, COVERS_PER_UPDATE))]
        for i, mid in enumerate(todo):
            self.check_usage()
            self.progress(0.95, f"Covers, {i + 1} of {len(todo)}")
            try:
                j = self.client.get(mid, {"fields": "media_type,media_url,thumbnail_url"})
                url = j.get("thumbnail_url") or (j.get("media_url") if (j.get("media_type") or "") != "VIDEO" else "")
                if not url and (j.get("media_type") or "") == "CAROUSEL_ALBUM":
                    kids = self.client.get(f"{mid}/children", {"fields": "media_type,media_url,thumbnail_url"})
                    first = (kids.get("data") or [{}])[0]
                    url = first.get("thumbnail_url") or first.get("media_url") or ""
            except CallError as e:
                self.error("cover", mid, e)
                continue
            if not url.startswith("http"):
                continue
            try:
                image = _small_image(_download(url))
            except Exception as e:                       # noqa: BLE001  (a missing cover never stops the Update)
                self.error("cover", mid, e)
                continue
            self.c.execute("INSERT OR REPLACE INTO ig_covers VALUES (?, ?, 'image/jpeg', ?)", (mid, image, core.now()))
            self.c.commit()

    def demographics(self):
        last = self.c.execute("SELECT MAX(read_at) FROM ig_account_insights").fetchone()[0]
        if last and last >= (datetime.datetime.now() - datetime.timedelta(days=DEMOGRAPHICS_EVERY_DAYS)).strftime(
                "%Y-%m-%d %H:%M:%S"):
            return
        now = core.now()
        for metric in DEMOGRAPHICS:
            for bd in DEMO_BREAKDOWNS:
                self.check_usage()
                try:
                    j = self.client.get("me/insights", {"metric": metric, "period": "lifetime", "timeframe": "this_month",
                                                        "metric_type": "total_value", "breakdown": bd})
                except CallError as e:
                    self.error("audience", f"{metric} by {bd}", e)
                    continue
                rows = _breakdowns(j)
                self.c.executemany("INSERT INTO ig_account_insights VALUES (?, ?, 'this_month', ?, ?, ?)",
                                   [(now, m, b, dim, v) for m, b, dim, v in rows])
                self.counts["demographics"] += len(rows)
        self.c.commit()


def pull(progress=lambda f, t: None, now=None):
    """One Update. Returns {'stopped': reason or None, 'calls', 'usage', counts..., 'renewed'}."""
    pulled_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]    # to the millisecond: never twice
    client = Client(_read_token())
    out = {"pulled_at": pulled_at, "renewed": False, "renew_error": None, "stopped": None}
    with closing(connect()) as c:
        c.execute("INSERT INTO ig_pulls (pulled_at) VALUES (?)", (pulled_at,))
        c.commit()
        run = _Run(c, client, pulled_at, progress)
        today = today_ro(now)
        try:
            tok = token_status()
            age = datetime.datetime.now() - (tok["renewed_at"] or datetime.datetime.now())
            if age >= datetime.timedelta(days=RENEW_AFTER_DAYS) or tok["days_left"] < 14:
                progress(0.02, "Renewing the token")
                try:
                    renew_token(client)
                    out["renewed"] = True
                except CallError as e:
                    run.error("token renewal", "", e)
                    out["renew_error"] = str(e)
            progress(0.05, "Profile")
            out.update(run.profile())
            run.stories()
            run.account_days(today)
            run.follower_count(today)
            run.list_posts(today)
            run.read_posts(today)
            run.covers(today)
            run.demographics()
        except Stop as e:
            out["stopped"] = str(e)
        finally:
            core.set_setting("ig_refused", json.dumps(run.refused))
            out.update(run.counts, calls=client.calls, usage=client.usage)
            c.execute("UPDATE ig_pulls SET finished_at = ?, calls = ?, stories = ?, days = ?, posts_listed = ?, "
                      "posts_read = ?, demographics = ?, errors = ?, usage_pct = ?, stopped = ? WHERE pulled_at = ?",
                      (core.now(), client.calls, run.counts["stories"], run.counts["days"], run.counts["posts_listed"],
                       run.counts["posts_read"], run.counts["demographics"], run.counts["errors"], client.usage,
                       out["stopped"], pulled_at))
            c.commit()
    progress(1.0, "Done")
    return out


def _download(url, limit=5_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Houston/1.0"}), timeout=30) as r:
        return r.read(limit)


def _small_image(data):
    """The cover as a JPEG COVER_HEIGHT pixels tall (Pillow comes with Streamlit); unchanged if Pillow can't read it."""
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(data)).convert("RGB")
        w, h = im.size
        if h > COVER_HEIGHT:
            im = im.resize((max(1, round(w * COVER_HEIGHT / h)), COVER_HEIGHT))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=80)
        return out.getvalue()
    except Exception:                                   # noqa: BLE001
        return data


# --- the content log ---------------------------------------------------------------------------------------------
def creator_start():
    v = core.setting("creator_start") or ""
    try:
        return datetime.date.fromisoformat(v) if v else None
    except ValueError:
        return None


def set_creator_start(day):
    core.set_setting("creator_start", day.isoformat() if day else "")


def default_hers(media_type, posted_on, start):
    """Stefan, 4 Nov 2026: she posts videos, he posts images and other promotional posts. So a video from her first
    day on is pre-ticked as hers, everything else as ours; any post can be changed in its window."""
    return bool(start and posted_on and posted_on >= start.isoformat() and (media_type or "").upper() == "VIDEO")


def save_content(media_id, hers, skus, note, platform=PLATFORM, idea_id=""):
    with closing(connect()) as c, c:
        c.execute("INSERT OR REPLACE INTO social_content VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (platform, str(media_id), 1 if hers else 0, json.dumps(list(skus or [])), idea_id or "",
                   note or "", core.now()))


def retention(media_id):
    """(length in seconds or None, DataFrame second, pct) as typed in for one Reel."""
    ln = _frame("SELECT length_s FROM ig_reel_length WHERE media_id = ?", (str(media_id),))
    pts = _frame("SELECT second, pct FROM ig_retention WHERE media_id = ? ORDER BY second", (str(media_id),))
    return (None if ln.empty else float(ln["length_s"].iloc[0])), pts


def retention_all(media_ids):
    """Every typed-in curve for these Reels: DataFrame media_id, second, pct; and {media_id: length}."""
    ids = [str(m) for m in media_ids]
    if not ids:
        return _frame("SELECT media_id, second, pct FROM ig_retention WHERE 0"), {}
    marks = ",".join("?" * len(ids))
    pts = _frame(f"SELECT media_id, second, pct FROM ig_retention WHERE media_id IN ({marks}) ORDER BY media_id, second",
                 ids)
    ln = _frame(f"SELECT media_id, length_s FROM ig_reel_length WHERE media_id IN ({marks})", ids)
    return pts, ({} if ln.empty else dict(zip(ln["media_id"], ln["length_s"])))


def save_retention(media_id, length_s, points):
    """points: [(second, pct)]; rows with an empty second or % are left out. Replaces what was typed before."""
    clean = sorted({float(sec): max(0.0, min(100.0, float(p))) for sec, p in points
                    if sec is not None and p is not None and sec == sec and p == p and float(sec) >= 0}.items())
    now = core.now()
    with closing(connect()) as c, c:
        c.execute("DELETE FROM ig_retention WHERE media_id = ?", (str(media_id),))
        c.executemany("INSERT INTO ig_retention VALUES (?, ?, ?, ?)", [(str(media_id), sec, p, now) for sec, p in clean])
        if length_s:
            c.execute("INSERT OR REPLACE INTO ig_reel_length VALUES (?, ?, ?)", (str(media_id), float(length_s), now))
        else:
            c.execute("DELETE FROM ig_reel_length WHERE media_id = ?", (str(media_id),))
    return len(clean)


def add_count(day, platform, followers, note=""):
    with closing(connect()) as c, c:
        c.execute("INSERT OR REPLACE INTO social_counts VALUES (?, ?, ?, 'by hand', ?, ?)",
                  (day.isoformat(), platform, int(followers), note or "", core.now()))


# --- what the page shows -------------------------------------------------------------------------------------------
def _frame(sql, params=()):
    import pandas as pd
    with closing(connect()) as c:
        try:
            return pd.read_sql_query(sql, c, params=params)
        except Exception as e:                       # noqa: BLE001  (tables not built yet in a read-only reader)
            if not core.missing_table(e) and "no such table" not in str(e):
                raise
            return pd.DataFrame()


def last_pull():
    df = _frame("SELECT * FROM ig_pulls ORDER BY pulled_at DESC LIMIT 1")
    return None if df.empty else df.iloc[0].to_dict()


def pulls(limit=20):
    return _frame("SELECT * FROM ig_pulls ORDER BY pulled_at DESC LIMIT ?", (limit,))


def errors(limit=100):
    return _frame("SELECT * FROM ig_pull_errors ORDER BY pulled_at DESC LIMIT ?", (limit,))


def counts(platform=None):
    if platform:
        return _frame("SELECT day, platform, followers, source, note FROM social_counts WHERE platform = ? ORDER BY day",
                      (platform,))
    return _frame("SELECT day, platform, followers, source, note FROM social_counts ORDER BY day DESC, platform")


def account(first, last):
    """Account numbers per day, one column per metric (wide), for Romanian days first..last."""
    df = _frame("SELECT day, metric, value FROM ig_account_daily WHERE day BETWEEN ? AND ?",
                (first.isoformat(), last.isoformat()))
    if df.empty:
        return df
    return df.pivot_table(index="day", columns="metric", values="value", aggfunc="sum").reset_index()


def split(first, last):
    return _frame("SELECT day, metric, dimension, value FROM ig_account_breakdown WHERE day BETWEEN ? AND ? "
                  "ORDER BY day", (first.isoformat(), last.isoformat()))


def audience():
    """The newest weekly reading of the audience: metric, breakdown, dimension, value."""
    return _frame("SELECT metric, breakdown, dimension, value FROM ig_account_insights WHERE read_at = "
                  "(SELECT MAX(read_at) FROM ig_account_insights) ORDER BY metric, breakdown, value DESC")


def posts():
    """One row per post or story with its newest reading and its content-log entry; 'hers' applies the default."""
    import pandas as pd
    cols = ", ".join(f"d.{k}" for k in POST_COLUMNS)
    df = _frame(
        f"SELECT p.media_id, p.posted_at, p.posted_on, p.media_type, p.product_type, p.caption, p.permalink, "
        f"p.like_count, p.comments_count, d.read_on, {cols}, d.refused, s.hers AS hers_set, s.skus, s.note "
        f"FROM ig_posts p LEFT JOIN (SELECT x.* FROM ig_post_daily x JOIN (SELECT media_id, MAX(read_on) AS r "
        f"FROM ig_post_daily GROUP BY media_id) y ON y.media_id = x.media_id AND y.r = x.read_on) d "
        f"ON d.media_id = p.media_id LEFT JOIN social_content s ON s.platform = 'instagram' AND s.media_id = p.media_id "
        f"ORDER BY p.posted_at DESC")
    if df.empty:
        return df
    start = creator_start()
    df["type"] = [type_label(m, p) for m, p in zip(df["media_type"], df["product_type"])]
    df["hers"] = [bool(h) if pd.notna(h) else default_hers(m, d, start)
                  for h, m, d in zip(df["hers_set"], df["media_type"], df["posted_on"])]
    df["skus"] = [json.loads(s) if isinstance(s, str) and s else [] for s in df["skus"]]
    df["first_line"] = [((c or "").strip().splitlines() or [""])[0][:80] for c in df["caption"]]
    return df


def curve(media_id):
    """Every reading of one post: read_on, days since posting, views, reach, ..."""
    df = _frame(f"SELECT d.read_on, p.posted_on, {', '.join('d.' + k for k in POST_COLUMNS)} FROM ig_post_daily d "
                "JOIN ig_posts p ON p.media_id = d.media_id WHERE d.media_id = ? ORDER BY d.read_on", (str(media_id),))
    if not df.empty:
        df["day"] = [(datetime.date.fromisoformat(r) - datetime.date.fromisoformat(p)).days
                     for r, p in zip(df["read_on"], df["posted_on"])]
    return df


def products():
    """[(sku, name)] of live products, for the content log."""
    df = _frame("SELECT sku, name FROM products WHERE status = '1' ORDER BY name")
    return [] if df.empty else list(zip(df["sku"], df["name"]))


def product_pages():
    """Live products with the address the shop serves them at: DataFrame sku, name, url_path."""
    return _frame("SELECT p.sku, p.name, v.value AS url_path FROM products p JOIN product_values v ON v.sku = p.sku "
                  "AND v.code = 'url_path' WHERE p.status = '1' AND v.value <> '' ORDER BY p.name")


def covers(media_ids):
    """{media_id: data URI} of the stored covers."""
    import base64
    ids = [str(m) for m in media_ids]
    if not ids:
        return {}
    df = _frame(f"SELECT media_id, image, mime FROM ig_covers WHERE media_id IN ({','.join('?' * len(ids))})", ids)
    return {} if df.empty else {m: f"data:{t};base64,{base64.b64encode(b).decode('ascii')}"
                                for m, b, t in zip(df["media_id"], df["image"], df["mime"]) if b}


def follow_split(first=None, last=None):
    """Per day: follows and unfollows (Meta's follow_type split of follows_and_unfollows), and reach from followers
    and from accounts that don't follow us. DataFrame day, follows, unfollows, reach_followers, reach_others."""
    import pandas as pd
    df = _frame("SELECT day, metric, dimension, value FROM ig_account_breakdown WHERE day BETWEEN ? AND ?",
                ((first or datetime.date(2000, 1, 1)).isoformat(), (last or datetime.date(2100, 1, 1)).isoformat()))
    if df.empty:
        return pd.DataFrame(columns=["day", "follows", "unfollows", "reach_followers", "reach_others"])
    names = {("follows_and_unfollows", "FOLLOWER"): "follows", ("follows_and_unfollows", "NON_FOLLOWER"): "unfollows",
             ("reach", "FOLLOWER"): "reach_followers", ("reach", "NON_FOLLOWER"): "reach_others"}
    df["what"] = [names.get((m, d)) for m, d in zip(df["metric"], df["dimension"])]
    df = df.dropna(subset=["what"]).pivot_table(index="day", columns="what", values="value", aggfunc="sum")
    for col in names.values():
        if col not in df:
            df[col] = 0.0
    return df.fillna(0.0).reset_index()[["day", "follows", "unfollows", "reach_followers", "reach_others"]]


def followers_daily():
    """Followers per day, worked back from the count read at the newest Update with Meta's daily follows and
    unfollows. DataFrame day, followers, follows, unfollows; empty before the first Update."""
    import pandas as pd
    api = _frame("SELECT day, followers FROM social_counts WHERE platform = 'instagram' AND source = 'api' "
                 "ORDER BY day DESC LIMIT 1")
    fs = follow_split()
    if api.empty:
        return pd.DataFrame(columns=["day", "followers", "follows", "unfollows"])
    anchor_day, anchor = api["day"].iloc[0], int(api["followers"].iloc[0])
    fs = fs[fs["day"] <= anchor_day].sort_values("day")
    days = pd.DataFrame({"day": sorted(set(fs["day"]) | {anchor_day})})
    df = days.merge(fs[["day", "follows", "unfollows"]], on="day", how="left").fillna(0.0)
    net = (df["follows"] - df["unfollows"]).tolist()
    after = [sum(net[i + 1:]) for i in range(len(net))]          # what happened after each day, up to the anchor
    df["followers"] = [anchor - a for a in after]
    return df[["day", "followers", "follows", "unfollows"]]


if __name__ == "__main__":
    result = pull(progress=lambda f, t: None)
    print(json.dumps({k: v for k, v in result.items()}, indent=1, default=str))
