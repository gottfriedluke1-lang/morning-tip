#!/usr/bin/env python3
"""Build quick-look cards for every player and coach linked in data/<date>/body.html.

Writes data/<date>/profiles.json: {link_url: {name, sub, facts: [[label, value], ...]}}.
render.py embeds it, and site_template/peek.js shows the card when a name is tapped,
so the reader gets the key facts without leaving the page. All facts come from ESPN's
athlete data and the morning's box scores; a name with no data simply gets no card.
"""
import concurrent.futures as cf
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, edition_date, fetch, load_json, norm, save_json

d = edition_date()
day = os.path.join(ROOT, "data", d.isoformat())
body_path = os.path.join(day, "body.html")
if not os.path.exists(body_path):
    print("profiles: no body.html; nothing to do")
    sys.exit(0)
body = open(body_path, encoding="utf-8").read()
ATH = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/mens-college-basketball/athletes/"

# Name -> ESPN id and last night's line, from every box score collected this morning.
summ = load_json(os.path.join(day, "cbb_summaries.json"), {}) or {}
by_name = {}
for g in summ.values():
    for team in g.get("box", []):
        for p in team["players"]:
            s = p["stats"]
            line = (f"{s.get('PTS')} pts, {s.get('REB')} reb, {s.get('AST')} ast, {s.get('FG')} FG, "
                    f"{s.get('3PT')} 3PT in {s.get('MIN')} min")
            by_name[p["name"].lower()] = {"id": p["id"], "team": team["team"], "line": line}

# Coach URL -> school, from the link cache's school entries.
cache = load_json(os.path.join(ROOT, "links", "sref_cache.json"), {}) or {}
coach_school = {}
for k, v in cache.items():
    if k.startswith("school|") and isinstance(v, list) and len(v) == 2:
        coach_school[v[1]] = k.split("|")[1]
torvik = {norm(r[1]): r for r in (load_json(os.path.join(day, "raw", "torvik.json"), []) or [])}

links = re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
targets = {}
for href, label in links:
    label = html.unescape(re.sub(r"<[^>]+>", "", label)).strip()
    if "sports-reference.com/cbb/players/" in href or "espn.com/mens-college-basketball/player/" in href:
        targets[href] = ("player", label)
    elif "sports-reference.com/cbb/coaches/" in href:
        targets[href] = ("coach", label)


def player_card(href, label):
    m = re.search(r"/id/(\d+)", href)
    info = by_name.get(label.lower())
    pid = m.group(1) if m else (info or {}).get("id")
    facts, sub, name = [], "", label
    if pid:
        try:
            a = fetch(ATH + pid, tries=2)["athlete"]
            name = a.get("displayName") or label
            pos = (a.get("position") or {}).get("displayName")
            team = (a.get("team") or {}).get("displayName")
            sub = " · ".join(x for x in (pos, a.get("displayExperience"), team) if x)
            hw = " / ".join(x for x in (a.get("displayHeight"), a.get("displayWeight")) if x)
            if hw:
                facts.append(["Size", hw])
            if a.get("displayBirthPlace"):
                facts.append(["From", a["displayBirthPlace"]])
            o = fetch(ATH + pid + "/overview", tries=2)
            st = o.get("statistics") or {}
            lab = st.get("labels") or []
            for sp in (st.get("splits") or [])[:1]:
                v = dict(zip(lab, sp.get("stats") or []))
                facts.append([sp.get("displayName") or "Season",
                              f"{v.get('PTS')} pts · {v.get('REB')} reb · {v.get('AST')} ast · {v.get('FG%')} FG% · {v.get('3P%')} 3P% ({v.get('GP')} gp)"])
        except Exception:
            pass
    if info:
        facts.append(["Last night", info["line"]])
    if not sub and not facts:
        return None
    return {"name": name, "sub": sub, "facts": facts}


def coach_card(href, label):
    school = coach_school.get(href)
    facts = []
    if school:
        r = torvik.get(norm(school))
        if r:
            facts.append(["Record", r[3]])
            facts.append(["Torvik", f"#{r[0]} · offense #{r[5]} · defense #{r[7]}"])
    return {"name": label, "sub": f"Head coach{' · ' + school.title() if school else ''}", "facts": facts}


out = {}
with cf.ThreadPoolExecutor(max_workers=6) as ex:
    futs = {ex.submit(player_card if kind == "player" else coach_card, href, label): href
            for href, (kind, label) in targets.items()}
    for f in cf.as_completed(futs):
        try:
            r = f.result()
        except Exception:
            r = None
        if r:
            out[futs[f]] = r
save_json(os.path.join(day, "profiles.json"), out)
print(f"profiles: {len(out)} cards for {len(targets)} linked names")
