#!/usr/bin/env python3
"""Verify data/<date>/body.html before it is published.

Checks every link and embed against a source that proves it is real:
  - Sports Reference links must come from links/sref_cache.json (written by links.py) or facts.md
  - ESPN player links must use an athlete id that appears in facts.md
  - YouTube ids must exist (YouTube's oEmbed) and must not be women's games
  - X posts must exist (X's oEmbed)
  - other links must answer with a non-error status
Also checks structure: viewing guide present and last, feedback invitation, no template leftovers.

Exit 0 = clean. Exit 1 = problems (printed). Fix or remove each flagged item, then run again.
"""
import concurrent.futures as cf
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, UA, edition_date, load_json
import media

d = edition_date()
day = os.path.join(ROOT, "data", d.isoformat())
body = open(os.path.join(day, "body.html"), encoding="utf-8").read()
facts = open(os.path.join(day, "facts.md"), encoding="utf-8").read()
for extra in ("cbb_summaries.json", "cbb_tracked.json"):
    try:
        facts += open(os.path.join(day, extra), encoding="utf-8").read()  # every athlete id from last night's box scores
    except FileNotFoundError:
        pass
cache_vals = set(v for v in (load_json(os.path.join(ROOT, "links", "sref_cache.json"), {}) or {}).values() if isinstance(v, str))
cache_vals |= set(v[1] for v in (load_json(os.path.join(ROOT, "links", "sref_cache.json"), {}) or {}).values() if isinstance(v, list))
problems = []

if "{{" in body or "lorem" in body.lower():
    problems.append("template placeholder or filler text left in body")
if "What to watch" not in body:
    problems.append("missing the 'What to watch' viewing guide")
else:
    tail = body[body.rfind("What to watch"):]
    later_heads = " ".join(re.findall(r"<h2[^>]*>(.*?)</h2>", tail, re.S))
    if re.search(r"Mets|Vikings|Islanders|Rockets|Harden|Tottenham|Spurs|Golf", later_heads):
        problems.append("a pro-sports section appears after the viewing guide; the guide must come after all reporting")
if not re.search(r"feedback|how did this edition", body, re.I):
    problems.append("missing the closing feedback invitation")
if d.weekday() == 1 and "AP Top 25" not in body:
    problems.append("Tuesday edition is missing the AP Top 25 breakdown")

hrefs = set(re.findall(r'href="([^"]+)"', body)) | set(re.findall(r'src="(https://www\.youtube(?:-nocookie)?\.com/embed/[^"?]+)', body))
yt_ids = set()
x_urls = set()
other = set()
for h in hrefs:
    if h.startswith("#") or h.startswith("../") or h.startswith("archive"):
        continue
    if "sports-reference.com/cbb/" in h:
        if h not in cache_vals and h not in facts:
            problems.append(f"unverified Sports Reference link (not from links.py or facts): {h}")
    elif "espn.com/mens-college-basketball/player/_/id/" in h:
        pid = re.search(r"/id/(\d+)", h).group(1)
        if pid not in facts and h not in cache_vals:
            problems.append(f"ESPN player link with an id not found in today's data: {h}")
    elif "youtube.com/watch?v=" in h or "youtu.be/" in h or "/embed/" in h:
        m = re.search(r"(?:v=|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})", h)
        if m:
            yt_ids.add(m.group(1))
    elif re.search(r"(x|twitter)\.com/[^/]+/status/\d+", h):
        x_urls.add(re.search(r"https?://(?:www\.)?(?:x|twitter)\.com/[^/]+/status/\d+", h).group(0))
    elif h.startswith("http"):
        other.add(h)


def yt(v):
    try:
        r = media.yt_check(v)
        if re.search(r"\bwomen", (r.get("title") or "").lower()):
            return f"YouTube {v} is a women's game ({r['title']}); remove it"
        return None
    except Exception as e:
        return f"YouTube video {v} could not be verified ({e})"


def xp(u):
    try:
        media.x_check(u)
        return None
    except Exception as e:
        return f"X post could not be verified: {u} ({e})"


def web(u):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA}, method="GET")
        with urllib.request.urlopen(req, timeout=20) as r:
            return None if r.status < 400 else f"link returned {r.status}: {u}"
    except Exception as e:
        code = getattr(e, "code", None)
        if code in (401, 403, 429):
            return None  # site blocks bots; not evidence the link is wrong
        return f"link failed ({e}): {u}"


with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for r in list(ex.map(yt, yt_ids)) + list(ex.map(xp, x_urls)) + list(ex.map(web, other)):
        if r:
            problems.append(r)

print(f"check: {len(hrefs)} links/embeds examined ({len(yt_ids)} YouTube, {len(x_urls)} X posts, {len(other)} other)")
if problems:
    print("PROBLEMS:")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("check: clean")
