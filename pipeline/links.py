#!/usr/bin/env python3
"""Verified profile links for college basketball players and coaches.

Order of preference: Sports Reference CBB page (found through its own search, which redirects
straight to a unique match) -> ESPN player page built from an ESPN athlete id we already hold.
Results are cached in links/sref_cache.json so each name is looked up once, ever.

CLI:  python3 pipeline/links.py "Luigi Suigo" ["Villanova"]
      python3 pipeline/links.py --coach "Niko Medved"
      python3 pipeline/links.py --school "High Point"      (prints: current coach | coach URL)
Prints the URL, or NOT_FOUND. Never invent a URL that this script did not print.
"""
import difflib
import html
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, fetch_final_url, load_json, norm, save_json

CACHE = os.path.join(ROOT, "links", "sref_cache.json")
SREF = "https://www.sports-reference.com"
_last = [0.0]
_blocked = [False]


class RateLimited(Exception):
    pass


def _polite():
    # Sports Reference blocks clients for up to an hour past ~20 requests/minute. Stay far under it,
    # and stop entirely for this run after the first 429.
    if _blocked[0]:
        raise RateLimited("Sports Reference rate limit hit earlier in this run")
    wait = 6.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()


def _get(url):
    _polite()
    try:
        return fetch_final_url(url)
    except Exception as e:
        if "429" in str(e):
            _blocked[0] = True
        raise


def _key(name, school, kind):
    return f"{kind}|{name.lower().strip()}|{(school or '').lower().strip()}"


def resolve(name, school=None, kind="player", allow_network=True):
    cache = load_json(CACHE, {}) or {}
    k = _key(name, school, kind)
    for kk in (k, _key(name, None, kind)):
        if cache.get(kk):
            return cache[kk]
    if k in cache:
        return None  # looked up before and not found
    if not allow_network:
        return None
    url = None
    try:
        final, page = _get(f"{SREF}/cbb/search/search.fcgi?search={urllib.parse.quote(name)}")
        want ="/cbb/coaches/" if kind == "coach" else "/cbb/players/"
        if want in final:
            url = final.split("?")[0]
        else:
            # A results page: take the first result of the right kind whose text mentions the school.
            for m in re.finditer(r'<div class="search-item-name">.*?<a href="(' + re.escape(want) + r'[^"]+)">([^<]+)</a>(.*?)</div>\s*</div>',
                                 page, re.S):
                href, label, rest = m.group(1), html.unescape(m.group(2)), html.unescape(re.sub("<[^>]+>", " ", m.group(3)))
                if label.lower().startswith(name.lower().split(" ")[0]) and (not school or school.lower().split(" ")[0] in rest.lower()):
                    url = SREF + href
                    break
    except Exception:
        return None  # network trouble: do not cache, try again another day
    cache[k] = url or ""
    save_json(CACHE, cache)
    return url


SCHOOLS = os.path.join(ROOT, "links", "sref_schools.json")


def school_slug(school):
    """Sports Reference slug for a school name, from its full school index (fetched once, then cached)."""
    idx = load_json(SCHOOLS, {}) or {}
    if not idx:
        _, page = _get(f"{SREF}/cbb/schools/")
        for slug, label in re.findall(r'href="/cbb/schools/([a-z0-9\-]+)/men/">([^<]+)</a>', page):
            idx[norm(html.unescape(label))] = slug
        if idx:
            save_json(SCHOOLS, idx)
    k = norm(school)
    if k in idx:
        return idx[k]
    m = difflib.get_close_matches(k, list(idx), n=1, cutoff=0.86)
    return idx[m[0]] if m else None


def school_coach(school, season):
    """Current head coach of a school, read from its Sports Reference season page. Returns (name, url) or None."""
    cache = load_json(CACHE, {}) or {}
    k = f"school|{school.lower()}|{season}"
    if k in cache:
        return tuple(cache[k]) if cache[k] else None
    try:
        slug = school_slug(school)
        if not slug:
            cache[k] = ""
            save_json(CACHE, cache)
            return None
        _, sp = _get(f"{SREF}/cbb/schools/{slug}/men/{season}.html")
        c = re.search(r'<strong>Coach:</strong>\s*<a href="(/cbb/coaches/[a-z0-9\-]+\.html)">([^<]+)</a>', sp) or \
            re.search(r'href="(/cbb/coaches/[a-z0-9\-]+\.html)">([^<]+)</a>', sp)
        res = (html.unescape(c.group(2)), SREF + c.group(1)) if c else None
    except Exception:
        return None
    cache[k] = list(res) if res else ""
    save_json(CACHE, cache)
    return res


def espn_player(espn_id, name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"https://www.espn.com/mens-college-basketball/player/_/id/{espn_id}/{slug}"


def best(name, school=None, espn_id=None, kind="player", allow_network=True):
    u = resolve(name, school, kind, allow_network)
    if u:
        return u
    if espn_id and kind == "player":
        return espn_player(espn_id, name)
    return None


if __name__ == "__main__":
    args = sys.argv[1:]
    kind = "player"
    if args and args[0] == "--school":
        from common import edition_date, season_year
        r = school_coach(args[1], season_year(edition_date()))
        print(f"{r[0]} | {r[1]}" if r else "NOT_FOUND")
        sys.exit(0)
    if args and args[0] == "--coach":
        kind, args = "coach", args[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    print(resolve(args[0], args[1] if len(args) > 1 else None, kind) or "NOT_FOUND")
