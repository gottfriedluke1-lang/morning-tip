#!/usr/bin/env python3
"""Find and verify highlight videos and social posts.

  python3 pipeline/media.py yt "Villanova vs Temple highlights" [--teams Villanova Temple]
      Lists YouTube uploads from the last 24 hours: id | title | channel | age | length | MATCH/no-match
  python3 pipeline/media.py ytcheck VIDEO_ID
      Confirms a video exists and prints its real title and channel.
  python3 pipeline/media.py x https://x.com/user/status/123
      Confirms a post exists and prints its exact text, author and date (X's public embed service).
  python3 pipeline/media.py xfind https://some-article-url
      Lists the X posts an article embeds or links, each verified the same way. Good for discovery:
      recaps, columns and roundups (CBS, The Field of 68, school sites, blogs) often embed the day's best posts.
"""
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import fetch, strip_html

OFFICIAL_HINTS = ("espn", "acc digital", "big east", "big ten", "sec network", "fox", "cbs", "nbc", "nhl", "nba",
                  "nfl", "conference", "athletics", "tiger tv", "pac-12", "mountain west", "the field of 68", "march madness",
                  "ncaa", "sportsnet", "premier league", "tottenham", "pga tour", "golf channel")


def yt_search(query, teams=None, past_day=True, n=6):
    sp = "&sp=EgIIAg%253D%253D" if past_day else ""
    page = fetch("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query) + sp, as_json=False)
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    out = []
    try:
        sections = data["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]["contents"]
    except KeyError:
        return []
    for sec in sections:
        for it in (sec.get("itemSectionRenderer") or {}).get("contents", []):
            v = it.get("videoRenderer")
            if not v:
                continue
            title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
            chan = "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", []))
            t = title.lower()
            if re.search(r"\bwomen'?s?\b|\bwbb\b|\bwcbb\b|\bncaaw\b|lady ", t):
                continue  # the reader wants men's college basketball only
            match =all(any(w.lower() in t for w in team.split(" ")[:2] if len(w) > 2) for team in (teams or []))
            out.append({"id": v.get("videoId"), "title": title, "channel": chan,
                        "age": (v.get("publishedTimeText") or {}).get("simpleText", ""),
                        "length": (v.get("lengthText") or {}).get("simpleText", ""),
                        "teams_in_title": bool(teams) and match,
                        "official_channel": any(h in chan.lower() for h in OFFICIAL_HINTS),
                        "url": f"https://www.youtube.com/watch?v={v.get('videoId')}",
                        "thumb": f"https://i.ytimg.com/vi/{v.get('videoId')}/mqdefault.jpg"})
            if len(out) >= n:
                return out
    return out


def yt_check(vid):
    j = fetch("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"))
    return {"id": vid, "title": j.get("title"), "channel": j.get("author_name")}


def x_check(url):
    url = url.replace("twitter.com", "x.com")
    j = fetch("https://publish.twitter.com/oembed?omit_script=1&dnt=1&url=" + urllib.parse.quote(url))
    html = j.get("html", "")
    text = strip_html(html.split("&mdash;")[0]) if "&mdash;" in html else strip_html(html)
    date = strip_html(html.split("&mdash;")[-1]) if "&mdash;" in html else ""
    return {"url": url, "author": j.get("author_name"), "text": text, "byline": date, "embed_html": html}


POST_RE = re.compile(r"https?://(?:www\.)?(?:twitter|x)\.com/(\w+)/status/(\d+)")


def x_find(url):
    """Posts embedded or linked in an article page, each verified through X's embed service."""
    page = fetch(url, as_json=False)
    seen, out = set(), []
    for m in POST_RE.finditer(page):
        key = m.group(2)
        if key in seen or m.group(1).lower() in ("i", "intent", "share"):
            continue
        seen.add(key)
        try:
            out.append(x_check(f"https://x.com/{m.group(1)}/status/{key}"))
        except Exception:
            pass
        if len(out) >= 12:
            break
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(1)
    try:
        if a[0] == "yt":
            teams = a[a.index("--teams") + 1:] if "--teams" in a else None
            q = a[1]
            for v in yt_search(q, teams):
                flag = "MATCH" if v["teams_in_title"] else "no-match"
                off = "official" if v["official_channel"] else "unofficial"
                print(f'{v["id"]} | {v["title"]} | {v["channel"]} ({off}) | {v["age"]} | {v["length"]} | {flag}')
        elif a[0] == "ytcheck":
            print(json.dumps(yt_check(a[1]), ensure_ascii=False))
        elif a[0] == "x":
            r = x_check(a[1])
            print(json.dumps({k: r[k] for k in ("url", "author", "text", "byline")}, ensure_ascii=False))
        elif a[0] == "xfind":
            for r in x_find(a[1]):
                print(json.dumps({k: r[k] for k in ("url", "author", "text", "byline")}, ensure_ascii=False))
        else:
            print(__doc__)
    except Exception as e:
        print(f"FAILED: {type(e).__name__}: {e}")
        sys.exit(2)
