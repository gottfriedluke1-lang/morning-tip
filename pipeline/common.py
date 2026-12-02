"""Shared helpers for The Morning Tip pipeline. Python 3.9+, standard library only."""
import datetime
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _USEastern(datetime.tzinfo):
    """Fallback when the system has no tz database: US Eastern with current DST rules."""

    def _dst_bounds(self, year):
        mar = datetime.datetime(year, 3, 8)  # second Sunday in March, 2 AM local
        start = mar + datetime.timedelta(days=(6 - mar.weekday()) % 7, hours=2)
        nov = datetime.datetime(year, 11, 1)  # first Sunday in November, 2 AM local
        end = nov + datetime.timedelta(days=(6 - nov.weekday()) % 7, hours=2)
        return start, end

    def utcoffset(self, dt):
        return datetime.timedelta(hours=-5) + self.dst(dt)

    def dst(self, dt):
        if dt is None:
            return datetime.timedelta(0)
        start, end = self._dst_bounds(dt.year)
        naive = dt.replace(tzinfo=None)
        return datetime.timedelta(hours=1) if start <= naive < end else datetime.timedelta(0)

    def tzname(self, dt):
        return "EDT" if self.dst(dt) else "EST"

    def fromutc(self, dt):
        std = dt.replace(tzinfo=None) - datetime.timedelta(hours=5)
        start, end = self._dst_bounds(std.year)
        local = std + datetime.timedelta(hours=1) if start <= std + datetime.timedelta(hours=1) and std < end - datetime.timedelta(hours=1) else std
        return local.replace(tzinfo=self)


try:
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York")
except Exception:
    NY = _USEastern()
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
ESPN2 = "https://site.api.espn.com/apis/v2/sports"
CBB = ESPN + "/basketball/mens-college-basketball"


ALIASES = {
    "uconn": "connecticut", "olemiss": "mississippi", "miami": "miamifl",
    "ulmonroe": "louisianamonroe", "umass": "massachusetts", "appst": "appalachianst",
    "sfaustin": "stephenfaustin", "seattleu": "seattle", "louisianalafayette": "louisiana",
    "omaha": "nebraskaomaha", "kansascity": "umkc", "southerncalifornia": "usc", "pitt": "pittsburgh",
    "louisianast": "lsu", "brighamyoung": "byu", "virginiacommonwealth": "vcu", "centralflorida": "ucf",
    "southernmethodist": "smu", "nevadalasvegas": "unlv", "texaschristian": "tcu",
    "lsuneworleans": "neworleans", "longislanduniversity": "liu", "uic": "illinoischicago",
    "utmartin": "tennesseemartin",
}


def norm(name):
    """Normalize a school name so ESPN, Torvik and Sports Reference spellings meet."""
    s = name.lower().replace("&", "and").replace("é", "e").replace("'", "").replace("’", "")
    if not s.startswith("miami"):
        s = re.sub(r"\([^)]*\)", "", s)  # "St. John's (NY)" -> "St. John's"; keep Miami (FL)/(OH)
    s = re.sub(r"\bstate\b", "st", s)
    s = re.sub(r"\bsaint\b", "st", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return ALIASES.get(s, s)


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def edition_date():
    """The edition's date in New York. EDITION_DATE=YYYY-MM-DD overrides (for tests and reruns)."""
    env = os.environ.get("EDITION_DATE")
    if env:
        return datetime.date.fromisoformat(env)
    return datetime.datetime.now(NY).date()


def season_year(d):
    """College basketball season label used by Torvik and Sports Reference (2026-27 -> 2027)."""
    return d.year + 1 if d.month >= 8 else d.year


def day_dir(d=None):
    d = d or edition_date()
    p = os.path.join(ROOT, "data", d.isoformat())
    os.makedirs(os.path.join(p, "raw"), exist_ok=True)
    return p


def fetch(url, as_json=True, tries=3, timeout=30, headers=None, method="GET", data=None):
    """GET with retries and backoff. Raises the last error if every attempt fails."""
    last = None
    for attempt in range(tries):
        try:
            h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
            if headers:
                h.update(headers)
            req = urllib.request.Request(url, headers=h, method=method, data=data)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                final = r.geturl()
            if as_json:
                return json.loads(body)
            text = body.decode("utf-8", "replace")
            return (text, final) if as_json is None else text
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):
                break  # not worth retrying
            time.sleep(3 * (attempt + 1))
        except Exception as e:  # network hiccup, timeout, bad JSON
            last = e
            time.sleep(3 * (attempt + 1))
    raise last


def fetch_final_url(url, timeout=30):
    """Return (final_url, html) after redirects."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.read().decode("utf-8", "replace")


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')
    return re.sub(r"\s+", " ", s).strip()


def to_et(iso):
    """ESPN ISO timestamp (UTC, e.g. 2026-12-02T23:30Z) -> aware datetime in New York."""
    iso = iso.replace("Z", "+00:00")
    if re.match(r".*T\d\d:\d\d\+", iso):
        iso = iso.replace("+", ":00+", 1)
    return datetime.datetime.fromisoformat(iso).astimezone(NY)


def fmt_time(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


class Status:
    """Records which collection steps succeeded, so a run's gaps are visible later."""

    def __init__(self, path):
        self.path = path
        self.steps = load_json(path, {}) or {}

    def ok(self, name, detail=""):
        self.steps[name] = {"ok": True, "detail": detail}
        self.save()

    def fail(self, name, err):
        self.steps[name] = {"ok": False, "detail": f"{type(err).__name__}: {err}"[:300]}
        self.save()

    def save(self):
        save_json(self.path, self.steps)
